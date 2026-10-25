"""Resource Allocation Matrix MCP Server."""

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
    "ResourceAllocationMatrix",
    instructions="Computes net engineering capacity accounting for PTO, KTLO overhead, and focus factor.",
)


@mcp.tool()
def compute_sprint_capacity(
    sprint_name: str,
    sprint_working_days: int,
    engineers_json: str,
    planned_story_days: float,
    ktlo_reserve_pct: float = 15.0,
    focus_factor: float = 0.80,
) -> str:
    """Calculate net available engineering days vs planned scope after PTO, KTLO, and focus adjustments."""
    try:
        engineers: List[Dict[str, Any]] = json.loads(engineers_json)
    except json.JSONDecodeError as exc:
        return build_error_response("resource-allocation-matrix", f"Invalid engineers_json: {exc}")

    if sprint_working_days <= 0 or not engineers:
        return build_error_response("resource-allocation-matrix", "Provide positive sprint_working_days and >=1 engineer.")

    gross_days = 0.0
    net_days = 0.0
    roster: List[Dict[str, Any]] = []
    for eng in engineers:
        pto = float(eng.get("pto_days", 0.0))
        avail = max(0.0, sprint_working_days - pto)
        eff = avail * (1.0 - ktlo_reserve_pct / 100.0) * focus_factor
        gross_days += avail
        net_days += eff
        roster.append({"name": eng.get("name", "engineer"), "pto_days": pto, "net_capacity_days": round(eff, 2)})

    utilization_pct = (planned_story_days / net_days * 100.0) if net_days > 0 else 999.0
    overcommitted = planned_story_days > net_days
    return build_tool_response(
        "resource-allocation-matrix",
        f"Sprint '{sprint_name}': {planned_story_days:.1f}d planned vs {net_days:.1f}d net capacity ({utilization_pct:.1f}%)",
        {
            "sprint_name": sprint_name,
            "gross_available_days": round(gross_days, 2),
            "net_capacity_days": round(net_days, 2),
            "planned_story_days": planned_story_days,
            "utilization_pct": round(utilization_pct, 1),
            "overcommitted": overcommitted,
            "roster_breakdown": roster,
        },
        missing_env=get_missing_env_vars(["BAMBOOHR_API_KEY", "JIRA_API_TOKEN"]),
        recommendations=[f"Descope {planned_story_days - net_days:.1f} person-days of P2 work to hit sustainable 100% capacity."] if overcommitted else ["Sprint commitment fits within net PTO-adjusted capacity."],
    )


@mcp.resource("capacity://planning-constants")
def get_planning_constants() -> str:
    """Default Big Tech sprint capacity multipliers."""
    return json.dumps({"default_focus_factor": 0.80, "default_ktlo_reserve_pct": 15.0}, indent=2)


@mcp.prompt()
def quarterly_capacity_plan_prompt(sprint_name: str) -> str:
    """Prompt for validating sprint commitment against PTO & KTLO reserves."""
    return f"Run `compute_sprint_capacity` for '{sprint_name}' and identify whether scope must be trimmed."


if __name__ == "__main__":
    mcp.run()
