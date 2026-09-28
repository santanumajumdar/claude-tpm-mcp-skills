"""Program RAID Log Manager MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "ProgramRAIDLogManager",
    instructions="Scores and prioritizes Risks, Assumptions, Issues, and Dependencies (RAID) across programs.",
)


@mcp.tool()
def evaluate_raid_log(program_name: str, raid_items_json: str) -> str:
    """Score RAID items by impact x likelihood, detect unowned aging items, and produce escalations.

    Expects JSON array with: `id`, `category` (Risk/Assumption/Issue/Dependency), `title`,
    `impact` (1-5), `likelihood` (1-5), `age_days` (int), `owner` (str), `mitigation` (str).
    """
    try:
        items: List[Dict[str, Any]] = json.loads(raid_items_json)
    except json.JSONDecodeError as exc:
        return build_error_response("program-raid-log-manager", f"Invalid JSON: {exc}")

    scored: List[Dict[str, Any]] = []
    escalations: List[Dict[str, Any]] = []
    unowned: List[str] = []

    for item in items:
        iid = str(item.get("id", "RAID-?"))
        impact = max(1, min(5, int(item.get("impact", 3))))
        likelihood = max(1, min(5, int(item.get("likelihood", 3))))
        score = impact * likelihood
        age_days = int(item.get("age_days", 0))
        owner = str(item.get("owner", "")).strip()
        mitigation = str(item.get("mitigation", "")).strip()

        severity = "CRITICAL" if score >= 15 else ("HIGH" if score >= 9 else "MEDIUM")
        entry = {
            "id": iid,
            "category": item.get("category", "Risk"),
            "title": item.get("title", ""),
            "risk_score": score,
            "severity": severity,
            "age_days": age_days,
            "owner": owner or "UNASSIGNED",
            "has_mitigation": bool(mitigation),
        }
        scored.append(entry)
        if not owner:
            unowned.append(iid)
        if severity == "CRITICAL" or (severity == "HIGH" and age_days > 14):
            escalations.append(entry)

    scored.sort(key=lambda x: x["risk_score"], reverse=True)
    rag = "RED" if any(s["severity"] == "CRITICAL" for s in scored) else ("AMBER" if escalations or unowned else "GREEN")
    recs: List[str] = []
    if unowned:
        recs.append(f"Assign single-threaded owners immediately to unowned RAID items: {', '.join(unowned)}.")
    if escalations:
        recs.append(f"Escalate {len(escalations)} critical/aging RAID items in weekly Steering Committee review.")
    if not recs:
        recs.append("Program RAID log is healthy with clear ownership and active mitigations.")

    return build_tool_response(
        "program-raid-log-manager",
        f"Program '{program_name}' RAID status: {rag} ({len(scored)} items, {len(escalations)} escalations)",
        {
            "program_name": program_name,
            "program_rag": rag,
            "total_items": len(scored),
            "unowned_items": unowned,
            "escalations": escalations,
            "prioritized_raid_log": scored,
        },
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN", "SLACK_BOT_TOKEN"]),
        recommendations=recs,
    )


@mcp.tool()
def generate_raid_markdown_table(raid_items_json: str) -> str:
    """Format a scored RAID JSON array into an executive-ready Confluence/Markdown table."""
    try:
        items: List[Dict[str, Any]] = json.loads(raid_items_json)
    except json.JSONDecodeError as exc:
        return build_error_response("program-raid-log-manager", f"Invalid JSON: {exc}")

    lines = [
        "| ID | Type | Title | Score | Owner | Mitigation |",
        "|---|---|---|---|---|---|",
    ]
    for it in items:
        score = int(it.get("impact", 3)) * int(it.get("likelihood", 3))
        lines.append(
            f"| {it.get('id', 'N/A')} | {it.get('category', 'Risk')} | {it.get('title', '')} | "
            f"{score}/25 | {it.get('owner', 'TBD')} | {it.get('mitigation', 'Pending')} |"
        )
    return "\n".join(lines)


@mcp.resource("raid://escalation-matrix")
def get_raid_escalation_matrix() -> str:
    """Standard TPM RAID scoring thresholds and SLA escalation rules."""
    return json.dumps(
        {
            "CRITICAL (15-25)": "Escalate within 24h to VP/Sponsor; daily mitigation check-ins.",
            "HIGH (9-14)": "Escalate at weekly program sync; require named owner & target date.",
            "MEDIUM (1-8)": "Track in sprint backlog; review bi-weekly.",
        },
        indent=2,
    )


@mcp.prompt()
def weekly_raid_review_prompt(program_name: str) -> str:
    """Create a weekly Steering Committee RAID triage prompt."""
    return (
        f"Run `evaluate_raid_log` for '{program_name}', render the top risks using `generate_raid_markdown_table`, "
        "and draft executive escalation asks for any RED or unowned items."
    )


if __name__ == "__main__":
    mcp.run()
