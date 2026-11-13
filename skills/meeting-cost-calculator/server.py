"""Meeting Cost Calculator MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict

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
    "MeetingCostCalculator",
    instructions="Calculates the loaded dollar cost of engineering meetings and estimates async conversion savings.",
)

ROLE_HOURLY_RATES: Dict[str, float] = {
    "ic_engineer": 135.0,
    "staff_principal": 210.0,
    "em_tpm_pm": 185.0,
    "vp_exec": 325.0,
}


@mcp.tool()
def calculate_meeting_cost(
    meeting_title: str,
    duration_minutes: int,
    ic_engineers: int = 4,
    staff_principals: int = 1,
    managers_tpms: int = 1,
    executives: int = 0,
    occurrences_per_year: int = 52,
) -> str:
    """Calculate single-session cost, annualized run-rate, and maker-time tax for a meeting."""
    if duration_minutes <= 0:
        return build_error_response("meeting-cost-calculator", "duration_minutes must be positive.")

    hours = duration_minutes / 60.0
    hourly_burn = (
        ic_engineers * ROLE_HOURLY_RATES["ic_engineer"]
        + staff_principals * ROLE_HOURLY_RATES["staff_principal"]
        + managers_tpms * ROLE_HOURLY_RATES["em_tpm_pm"]
        + executives * ROLE_HOURLY_RATES["vp_exec"]
    )
    single_cost = hourly_burn * hours
    annual_cost = single_cost * max(1, occurrences_per_year)
    total_attendees = ic_engineers + staff_principals + managers_tpms + executives

    recs = []
    if total_attendees > 6:
        recs.append("Trim attendee list using Amazon two-pizza rule or convert status readout to async Slack/Doc.")
    if duration_minutes >= 60:
        recs.append("Adopt 25/50-minute defaults with pre-read silent reading for first 10 minutes.")

    return build_tool_response(
        "meeting-cost-calculator",
        f"'{meeting_title}' ({total_attendees} people, {duration_minutes}m): ${single_cost:,.2f}/session (${annual_cost:,.2f}/yr)",
        {
            "meeting_title": meeting_title,
            "attendees": total_attendees,
            "single_session_cost_usd": round(single_cost, 2),
            "annualized_cost_usd": round(annual_cost, 2),
            "engineering_person_hours_consumed": round(total_attendees * hours, 2),
        },
        missing_env=get_missing_env_vars(["GOOGLE_CALENDAR_API"]),
        recommendations=recs or ["Meeting size and cadence are within lean operational norms."],
    )


@mcp.resource("productivity://hourly-rates")
def get_role_rates() -> str:
    """Loaded Big Tech engineering hourly rates used in meeting ROI estimates."""
    return json.dumps(ROLE_HOURLY_RATES, indent=2)


@mcp.prompt()
def calendar_audit_prompt() -> str:
    """Prompt for identifying high-cost recurring meetings eligible for async replacement."""
    return "Run `calculate_meeting_cost` on recurring calendar syncs and propose converting status meetings to async memos."


if __name__ == "__main__":
    mcp.run()
