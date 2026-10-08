"""Capacity Monte Carlo Forecaster MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
    monte_carlo_throughput,
)

mcp = create_mcp_server(
    "CapacityMonteCarloForecaster",
    instructions="Forecasts probabilistic P50/P80/P95 delivery sprint dates using Monte Carlo simulation.",
)


@mcp.tool()
def forecast_delivery_sprints(
    epic_name: str,
    remaining_stories: int,
    historical_throughputs_json: str,
    sprint_length_days: int = 14,
    trials: int = 5000,
) -> str:
    """Run a Monte Carlo throughput simulation to estimate P50, P80, and P95 delivery timelines."""
    try:
        throughputs: List[int] = [int(x) for x in json.loads(historical_throughputs_json)]
    except (json.JSONDecodeError, ValueError) as exc:
        return build_error_response("capacity-monte-carlo-forecaster", f"Invalid throughput list: {exc}")

    try:
        sim = monte_carlo_throughput(remaining_stories, throughputs, trials=trials)
    except ValueError as exc:
        return build_error_response("capacity-monte-carlo-forecaster", str(exc))

    p80_days = sim["p80_sprints"] * sprint_length_days
    p95_days = sim["p95_sprints"] * sprint_length_days
    return build_tool_response(
        "capacity-monte-carlo-forecaster",
        f"Epic '{epic_name}': P50={sim['p50_sprints']} sprints, P80={sim['p80_sprints']} sprints ({p80_days}d), P95={sim['p95_sprints']} sprints ({p95_days}d)",
        {
            "epic_name": epic_name,
            "sprint_length_days": sprint_length_days,
            **sim,
            "p80_calendar_days": p80_days,
            "p95_calendar_days": p95_days,
        },
        recommendations=[
            f"Commit externally to P80 ({sim['p80_sprints']} sprints) or P95 ({sim['p95_sprints']} sprints) rather than mean velocity.",
        ],
    )


@mcp.resource("forecast://confidence-guide")
def get_confidence_guide() -> str:
    """TPM guidance on probabilistic P50 vs P80 vs P95 commitment levels."""
    return json.dumps(
        {
            "P50": "Internal sprint target (coin flip).",
            "P80": "Recommended cross-team dependency commitment.",
            "P95": "Recommended external/executive launch date commitment.",
        },
        indent=2,
    )


@mcp.prompt()
def probabilistic_roadmap_commit_prompt(epic_name: str) -> str:
    """Prompt for communicating probabilistic roadmap dates to executives."""
    return f"Run `forecast_delivery_sprints` for '{epic_name}' and present P50/P80/P95 sprint ranges with scope levers."


if __name__ == "__main__":
    mcp.run()
