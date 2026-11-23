"""Sprint Spillover Analyzer MCP Server."""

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
    "SprintSpilloverAnalyzer",
    instructions="Analyzes historical sprint spillover tickets, chronic carry-overs, and story-splitting targets.",
)


@mcp.tool()
def analyze_spillover(tickets_json: str) -> str:
    """Analyze carried-over sprint tickets (`ticket_id`, `title`, `sprints_active`, `story_points`)."""
    try:
        tickets: List[Dict[str, Any]] = json.loads(tickets_json)
    except json.JSONDecodeError as exc:
        return build_error_response("sprint-spillover-analyzer", f"Invalid tickets_json: {exc}")

    spillover_points = sum(int(t.get("story_points", 0)) for t in tickets)
    chronic = [str(t.get("ticket_id", "")) for t in tickets if int(t.get("sprints_active", 1)) > 1]

    return build_tool_response(
        "sprint-spillover-analyzer",
        f"Analyzed {len(tickets)} carried-over tickets ({spillover_points} pts, {len(chronic)} chronic)",
        {
            "total_spillover_points": spillover_points,
            "chronic_spillover_tickets": chronic,
            "chronic_ratio_pct": round((len(chronic) / len(tickets)) * 100.0, 1) if tickets else 0.0,
        },
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN"]),
        recommendations=["Break down chronic carry-over tickets (>1 sprint) into <=3-point vertical slices."] if chronic else ["Zero chronic multi-sprint carry-overs detected."],
    )


@mcp.resource("sprint://carryover-policy")
def get_carryover_policy() -> str:
    """Agile sprint spillover threshold guidelines."""
    return json.dumps({"max_healthy_spillover_pct": 15, "chronic_threshold_sprints": 2}, indent=2)


@mcp.prompt()
def analyze_spillover_prompt() -> str:
    """Prompt for diagnosing sprint carry-over trends."""
    return "Call `analyze_spillover` with carried-over tickets and highlight chronic blockers requiring re-scoping."


if __name__ == "__main__":
    mcp.run()
