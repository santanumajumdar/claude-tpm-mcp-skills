"""Incident Postmortem Generator (COE / 5-Whys) MCP Server."""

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
)

mcp = create_mcp_server(
    "IncidentPostmortemGenerator",
    instructions="Builds blameless Sev-1/Sev-2 Correction-of-Error (COE) postmortems with 5-Whys and CAPAs.",
)


@mcp.tool()
def generate_blameless_postmortem(
    incident_id: str,
    title: str,
    severity: str,
    customer_impact_minutes: int,
    timeline_events_json: str,
    root_cause_chain_json: str,
    action_items_json: str,
) -> str:
    """Synthesize an Amazon COE / Google blameless postmortem markdown document & CAPA audit."""
    try:
        timeline: List[Dict[str, str]] = json.loads(timeline_events_json)
        whys: List[str] = json.loads(root_cause_chain_json)
        actions: List[Dict[str, Any]] = json.loads(action_items_json)
    except json.JSONDecodeError as exc:
        return build_error_response("incident-postmortem-generator", f"Invalid JSON: {exc}")

    unowned_actions = [str(a.get("title", "unnamed")) for a in actions if not str(a.get("owner", "")).strip()]
    missing_due = [str(a.get("title", "unnamed")) for a in actions if not str(a.get("due_date", "")).strip()]

    md = [
        f"# Blameless Postmortem: {incident_id} — {title}",
        f"- **Severity:** {severity.upper()}",
        f"- **Customer Impact Duration:** {customer_impact_minutes} minutes",
        "",
        "## Timeline",
        *[f"- **{ev.get('time', 'TBD')}** — {ev.get('event', '')}" for ev in timeline],
        "",
        "## 5-Whys Root Cause Analysis",
        *[f"{idx}. **Why?** {why}" for idx, why in enumerate(whys, start=1)],
        "",
        "## Corrective & Preventive Actions (CAPAs)",
        "| Action | Priority | Owner | Due Date |",
        "|---|---|---|---|",
        *[
            f"| {a.get('title', '')} | {a.get('priority', 'P1')} | {a.get('owner', 'TBD')} | {a.get('due_date', 'TBD')} |"
            for a in actions
        ],
    ]

    recs: List[str] = []
    if len(whys) < 3:
        recs.append("Deepen 5-Whys chain to at least 3-5 causal layers beyond human error.")
    if unowned_actions:
        recs.append(f"Assign single-threaded owners to CAPAs: {', '.join(unowned_actions)}.")
    if missing_due:
        recs.append(f"Add target SLA due dates to CAPAs: {', '.join(missing_due)}.")
    if not recs:
        recs.append("COE meets blameless rigor and CAPA ownership standards.")

    return build_tool_response(
        "incident-postmortem-generator",
        f"Generated COE for {incident_id} ({len(whys)} Whys, {len(actions)} CAPAs)",
        {
            "incident_id": incident_id,
            "why_depth": len(whys),
            "capa_count": len(actions),
            "unowned_capas": unowned_actions,
            "markdown": "\n".join(md),
        },
        recommendations=recs,
    )


@mcp.resource("coe://blameless-principles")
def get_blameless_principles() -> str:
    """Blameless postmortem writing standards."""
    return "Focus on systemic defenses, missing guardrails, and observability gaps—never individual blame."


@mcp.prompt()
def write_coe_prompt(incident_id: str) -> str:
    """Prompt for drafting an executive-ready COE document."""
    return f"Gather timeline, 5-Whys, and SMART CAPAs for {incident_id} using `generate_blameless_postmortem`."


if __name__ == "__main__":
    mcp.run()
