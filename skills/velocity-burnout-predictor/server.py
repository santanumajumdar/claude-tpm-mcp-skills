"""Velocity & Burnout Predictor MCP Server."""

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
    "VelocityBurnoutPredictor",
    instructions="Detects engineering burnout and sprint failure risk from after-hours commits, WIP load, and PR review latency.",
)


@mcp.tool()
def predict_team_burnout(team_name: str, engineer_telemetry_json: str) -> str:
    """Score per-engineer and squad burnout risk (0-100) from telemetry metrics.

    Expects JSON array with: `engineer`, `after_hours_commit_pct`, `active_wip_tickets`, `avg_pr_review_hours`, `oncall_pages_7d`.
    """
    try:
        rows: List[Dict[str, Any]] = json.loads(engineer_telemetry_json)
    except json.JSONDecodeError as exc:
        return build_error_response("velocity-burnout-predictor", f"Invalid JSON: {exc}")
    if not rows:
        return build_error_response("velocity-burnout-predictor", "engineer_telemetry_json cannot be empty.")

    flagged: List[Dict[str, Any]] = []
    scores: List[float] = []
    for r in rows:
        after_hrs = float(r.get("after_hours_commit_pct", 0.0))
        wip = int(r.get("active_wip_tickets", 1))
        pr_hrs = float(r.get("avg_pr_review_hours", 8.0))
        pages = int(r.get("oncall_pages_7d", 0))
        risk = min(100.0, after_hrs * 1.4 + max(0, wip - 2) * 12.0 + max(0.0, pr_hrs - 24.0) * 0.5 + pages * 6.0)
        scores.append(risk)
        if risk >= 55.0:
            flagged.append({"engineer": r.get("engineer", "unknown"), "risk_score": round(risk, 1), "wip": wip, "after_hours_pct": after_hrs})

    avg_risk = round(sum(scores) / len(scores), 1)
    level = "HIGH" if avg_risk >= 60 else ("ELEVATED" if avg_risk >= 35 else "HEALTHY")
    return build_tool_response(
        "velocity-burnout-predictor",
        f"Team '{team_name}' burnout index: {avg_risk}/100 ({level}, {len(flagged)} engineers flagged)",
        {"team_name": team_name, "team_burnout_index": avg_risk, "risk_level": level, "at_risk_engineers": flagged},
        missing_env=get_missing_env_vars(["GITHUB_TOKEN", "JIRA_API_TOKEN"]),
        recommendations=["Cap active WIP at 2 tickets/engineer and rotate high-alert on-call duty."] if flagged else ["Workload indicators look sustainable."],
    )


@mcp.resource("wellness://burnout-signals")
def get_burnout_signals() -> str:
    """Thresholds indicating unsustainable sprint load."""
    return json.dumps({"after_hours_commit_pct": ">20%", "active_wip": ">3", "oncall_pages_7d": ">5"}, indent=2)


@mcp.prompt()
def sprint_health_check_prompt(team_name: str) -> str:
    """Prompt for assessing sustainable engineering pace."""
    return f"Run `predict_team_burnout` for '{team_name}' and recommend WIP caps or scope cuts before burnout causes attrition."


if __name__ == "__main__":
    mcp.run()
