"""Tech Debt Quantifier MCP Server."""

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
    "TechDebtQuantifier",
    instructions="Translates code smells, complexity, and test gaps into engineering hours and dollar ROI.",
)

SEVERITY_HOURS = {"blocker": 16.0, "critical": 8.0, "major": 4.0, "minor": 1.0}


@mcp.tool()
def quantify_tech_debt_roi(
    repo_name: str,
    issues_json: str,
    blended_hourly_rate_usd: float = 125.0,
    monthly_drag_pct: float = 0.15,
) -> str:
    """Calculate remediation principal, monthly velocity tax, and payback period across tech debt items."""
    try:
        issues: List[Dict[str, Any]] = json.loads(issues_json)
    except json.JSONDecodeError as exc:
        return build_error_response("tech-debt-quantifier", f"Invalid JSON: {exc}")

    if not issues:
        return build_error_response("tech-debt-quantifier", "issues_json cannot be empty.")

    total_hours = 0.0
    prioritized: List[Dict[str, Any]] = []
    for item in issues:
        sev = str(item.get("severity", "major")).lower()
        count = int(item.get("count", 1))
        hrs = float(item.get("estimated_hours", SEVERITY_HOURS.get(sev, 4.0))) * count
        cost = hrs * blended_hourly_rate_usd
        monthly_interest = cost * monthly_drag_pct
        total_hours += hrs
        prioritized.append(
            {
                "module": item.get("module", "core"),
                "severity": sev,
                "remediation_hours": round(hrs, 1),
                "remediation_cost_usd": round(cost, 2),
                "monthly_drag_usd": round(monthly_interest, 2),
            }
        )

    prioritized.sort(key=lambda x: x["monthly_drag_usd"], reverse=True)
    principal = total_hours * blended_hourly_rate_usd
    monthly_tax = principal * monthly_drag_pct
    payback_months = round(principal / monthly_tax, 1) if monthly_tax > 0 else 0.0

    return build_tool_response(
        "tech-debt-quantifier",
        f"{repo_name}: {total_hours:.1f}h debt (${principal:,.0f} principal, ${monthly_tax:,.0f}/mo drag)",
        {
            "repo_name": repo_name,
            "total_remediation_hours": round(total_hours, 1),
            "total_principal_usd": round(principal, 2),
            "monthly_velocity_tax_usd": round(monthly_tax, 2),
            "payback_period_months": payback_months,
            "top_debt_hotspots": prioritized[:10],
        },
        missing_env=get_missing_env_vars(["SONARQUBE_TOKEN"]),
        recommendations=[f"Allocate 20% sprint capacity to top hotspot '{prioritized[0]['module']}' ({payback_months}-month payback)."],
    )


@mcp.resource("debt://sqale-weights")
def get_sqale_weights() -> str:
    """Default SQALE-inspired engineering hour weights per severity."""
    return json.dumps(SEVERITY_HOURS, indent=2)


@mcp.prompt()
def pitch_tech_debt_to_execs(repo_name: str) -> str:
    """Translate technical debt metrics into a business case for product leadership."""
    return f"Run `quantify_tech_debt_roi` on '{repo_name}' and present dollar velocity tax and payback months."


if __name__ == "__main__":
    mcp.run()
