"""Engineering KPI Dashboarder MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path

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
    "EngineeringKpiDashboarder",
    instructions="Aggregates DORA delivery velocity, quality, and PR hygiene into an executive KPI scorecard.",
)


@mcp.tool()
def fetch_dora_metrics(
    org_name: str = "Engineering",
    deploys_per_week: float = 14.0,
    median_lead_time_hours: float = 18.0,
    change_failure_rate_pct: float = 4.2,
    mttr_minutes: float = 45.0,
    unit_test_coverage_pct: float = 84.0,
) -> str:
    """Compute an executive engineering KPI scorecard comparing current metrics to elite DORA baselines."""
    if deploys_per_week < 0 or median_lead_time_hours < 0 or change_failure_rate_pct < 0:
        return build_error_response("engineering-kpi-dashboarder", "KPI metrics cannot be negative.")

    tier = "ELITE" if (deploys_per_week >= 7 and median_lead_time_hours <= 24 and change_failure_rate_pct <= 5 and mttr_minutes <= 60) else "HIGH"
    return build_tool_response(
        "engineering-kpi-dashboarder",
        f"{org_name} Engineering KPIs: {tier} tier ({deploys_per_week}/wk deploys, {change_failure_rate_pct}% CFR)",
        {
            "org_name": org_name,
            "dora_tier": tier,
            "deployment_frequency_per_week": deploys_per_week,
            "median_lead_time_hours": median_lead_time_hours,
            "change_failure_rate_pct": change_failure_rate_pct,
            "mttr_minutes": mttr_minutes,
            "unit_test_coverage_pct": unit_test_coverage_pct,
        },
        missing_env=get_missing_env_vars(["GITHUB_TOKEN", "DATADOG_API_KEY"]),
    )


@mcp.resource("kpi://scorecard-targets")
def get_kpi_targets() -> str:
    """Executive engineering KPI target thresholds."""
    return json.dumps({"deploys_per_week": ">=7", "lead_time_hours": "<=24", "cfr_pct": "<=5", "mttr_minutes": "<=60"}, indent=2)


@mcp.prompt()
def monthly_kpi_readout_prompt(org_name: str) -> str:
    """Prompt for generating a monthly engineering KPI scorecard."""
    return f"Run `fetch_dora_metrics` for '{org_name}' and present trends against `kpi://scorecard-targets`."


if __name__ == "__main__":
    mcp.run()
