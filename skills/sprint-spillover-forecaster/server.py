"""Sprint Spillover Forecaster MCP Server."""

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
    "SprintSpilloverForecaster",
    instructions="Predicts sprint spillover risk per ticket based on remaining sprint days, WIP age, and blocker status.",
)


@mcp.tool()
def forecast_sprint_spillover(
    sprint_name: str,
    days_remaining: int,
    tickets_json: str,
) -> str:
    """Score each active sprint ticket for spillover probability given remaining days and blockers."""
    try:
        tickets: List[Dict[str, Any]] = json.loads(tickets_json)
    except json.JSONDecodeError as exc:
        return build_error_response("sprint-spillover-forecaster", f"Invalid JSON: {exc}")

    at_risk: List[Dict[str, Any]] = []
    committed_pts = 0.0
    at_risk_pts = 0.0

    for t in tickets:
        pts = float(t.get("story_points", 3))
        status = str(t.get("status", "todo")).lower()
        blocked = bool(t.get("is_blocked", False))
        est_days_left = float(t.get("remaining_days_estimate", pts * 0.8))
        committed_pts += pts
        if status in {"done", "closed", "resolved"}:
            continue

        prob = 0.15
        if blocked:
            prob += 0.45
        if est_days_left > max(0, days_remaining):
            prob += 0.35
        if status in {"todo", "backlog"} and days_remaining <= 4:
            prob += 0.25
        prob = min(0.95, prob)

        if prob >= 0.50:
            at_risk_pts += pts
            at_risk.append(
                {
                    "key": t.get("key", ""),
                    "title": t.get("title", ""),
                    "story_points": pts,
                    "spillover_probability": round(prob, 2),
                    "reason": "blocked" if blocked else "remaining_effort_exceeds_days_left",
                }
            )

    at_risk.sort(key=lambda x: x["spillover_probability"], reverse=True)
    return build_tool_response(
        "sprint-spillover-forecaster",
        f"Sprint '{sprint_name}' ({days_remaining}d left): {at_risk_pts:.0f}/{committed_pts:.0f} pts at spillover risk",
        {"sprint_name": sprint_name, "days_remaining": days_remaining, "at_risk_points": at_risk_pts, "at_risk_tickets": at_risk},
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN"]),
    )


@mcp.resource("sprint://spillover-signals")
def get_spillover_signals() -> str:
    """Early warning indicators for sprint spillover."""
    return json.dumps(["Ticket blocked > 48h", "Not started with <= 4 days left", "PR waiting in review > 2 days"], indent=2)


@mcp.prompt()
def mid_sprint_intervention_prompt(sprint_name: str) -> str:
    """Prompt for mid-sprint standup spillover intervention."""
    return f"Run `forecast_sprint_spillover` for '{sprint_name}' and propose scope swaps or pairing to save priority commitments."


if __name__ == "__main__":
    mcp.run()
