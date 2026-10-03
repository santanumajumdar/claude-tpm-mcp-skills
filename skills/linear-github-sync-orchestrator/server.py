"""Linear & GitHub Sync Orchestrator MCP Server."""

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
    "LinearGitHubSyncOrchestrator",
    instructions="Detects status drift between Linear cycles/issues and GitHub PRs.",
)


@mcp.tool()
def reconcile_linear_and_github(linear_issues_json: str, github_prs_json: str) -> str:
    """Compare Linear issue states against linked GitHub PR states to catch status drift and orphan PRs.

    Linear items: `{"identifier": "ENG-101", "state": "In Progress"}`
    GitHub PRs: `{"number": 42, "title": "[ENG-101] Add auth", "state": "merged"}`
    """
    try:
        issues: List[Dict[str, Any]] = json.loads(linear_issues_json)
        prs: List[Dict[str, Any]] = json.loads(github_prs_json)
    except json.JSONDecodeError as exc:
        return build_error_response("linear-github-sync-orchestrator", f"Invalid JSON: {exc}")

    issue_map = {str(i["identifier"]).upper(): i for i in issues if "identifier" in i}
    drifts: List[Dict[str, str]] = []
    orphan_prs: List[int] = []

    for pr in prs:
        text = f"{pr.get('title', '')} {pr.get('branch', '')}".upper()
        matched_id = next((iid for iid in issue_map if iid in text), None)
        if not matched_id:
            orphan_prs.append(int(pr.get("number", 0)))
            continue
        pr_state = str(pr.get("state", "")).lower()
        lin_state = str(issue_map[matched_id].get("state", "")).lower()
        if pr_state == "merged" and lin_state not in {"done", "completed", "released"}:
            drifts.append(
                {
                    "issue": matched_id,
                    "linear_state": issue_map[matched_id].get("state", ""),
                    "github_pr": f"#{pr.get('number')} (merged)",
                    "suggested_action": "Transition Linear issue to Done",
                }
            )
        elif pr_state == "open" and lin_state in {"backlog", "todo"}:
            drifts.append(
                {
                    "issue": matched_id,
                    "linear_state": issue_map[matched_id].get("state", ""),
                    "github_pr": f"#{pr.get('number')} (open)",
                    "suggested_action": "Transition Linear issue to In Progress",
                }
            )

    return build_tool_response(
        "linear-github-sync-orchestrator",
        f"Reconciled {len(issues)} Linear issues vs {len(prs)} PRs: {len(drifts)} status drifts, {len(orphan_prs)} orphan PRs",
        {
            "status_drifts": drifts,
            "orphan_pr_numbers": orphan_prs,
            "sync_health_pct": round((1.0 - (len(drifts) / max(1, len(prs)))) * 100.0, 1),
        },
        missing_env=get_missing_env_vars(["LINEAR_API_KEY", "GITHUB_TOKEN"]),
        recommendations=[
            f"Auto-sync {len(drifts)} drifted Linear tickets." if drifts else "Linear and GitHub states are aligned.",
        ],
    )


@mcp.resource("sync://state-mapping")
def get_state_mapping() -> str:
    """Canonical Linear-to-GitHub PR lifecycle state mapping."""
    return json.dumps({"pr_open": "In Progress", "pr_review": "In Review", "pr_merged": "Done"}, indent=2)


@mcp.prompt()
def cycle_hygiene_sync_prompt() -> str:
    """Prompt to run an end-of-sprint Linear/GitHub hygiene sweep."""
    return "Call `reconcile_linear_and_github` and output a table of drifted issues and unlinked PRs."


if __name__ == "__main__":
    mcp.run()
