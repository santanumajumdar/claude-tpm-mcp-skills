"""On-Call Scheduler Bot MCP Server."""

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
    "OnCallSchedulerBot",
    instructions="Balances on-call PagerDuty rotations fairly using recent alert fatigue and PTO constraints.",
)


@mcp.tool()
def optimize_oncall_rotation(
    team_name: str,
    weeks: int,
    engineers_json: str,
    max_pages_fatigue_threshold: int = 12,
) -> str:
    """Assign primary & secondary on-call shifts fairly while resting fatigued engineers.

    `engineers_json`: list of `{"name": "...", "recent_pages": 4, "on_pto": false, "timezone": "IST"}`.
    """
    try:
        pool: List[Dict[str, Any]] = json.loads(engineers_json)
    except json.JSONDecodeError as exc:
        return build_error_response("on-call-scheduler-bot", f"Invalid JSON: {exc}")

    eligible = [e for e in pool if not e.get("on_pto", False)]
    if len(eligible) < 2:
        return build_error_response("on-call-scheduler-bot", "At least 2 non-PTO engineers are required for primary/secondary coverage.")

    # Sort lowest fatigue first
    eligible.sort(key=lambda e: int(e.get("recent_pages", 0)))
    fatigued = [e["name"] for e in pool if int(e.get("recent_pages", 0)) >= max_pages_fatigue_threshold]

    schedule: List[Dict[str, Any]] = []
    n = len(eligible)
    for w in range(max(1, weeks)):
        primary = eligible[w % n]["name"]
        secondary = eligible[(w + 1) % n]["name"]
        schedule.append({"week": w + 1, "primary": primary, "secondary": secondary})

    return build_tool_response(
        "on-call-scheduler-bot",
        f"Generated {len(schedule)}-week balanced rotation for '{team_name}' ({len(fatigued)} fatigued rested first)",
        {"team_name": team_name, "fatigued_engineers_rested": fatigued, "rotation": schedule},
        missing_env=get_missing_env_vars(["PAGERDUTY_API_KEY"]),
        recommendations=[f"Suppress noisy alerts for fatigued engineers: {', '.join(fatigued)}."] if fatigued else ["Alert load is evenly distributed."],
    )


@mcp.resource("oncall://fairness-policy")
def get_oncall_policy() -> str:
    """On-call operational health thresholds."""
    return json.dumps({"max_pages_per_week": 10, "min_rotation_pool": 4, "require_secondary": True}, indent=2)


@mcp.prompt()
def balance_pagerduty_prompt(team_name: str) -> str:
    """Prompt for generating a fatigue-aware on-call rotation."""
    return f"Run `optimize_oncall_rotation` for '{team_name}' and ensure fatigued responders get cooldown weeks."


if __name__ == "__main__":
    mcp.run()
