"""DORA & SPACE Flow Metrics Analyzer MCP Server."""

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
    compute_percentile,
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "DORAFlowMetricsAnalyzer",
    instructions="Computes DORA 4-key metrics, PR cycle time percentiles, and DevEx flow efficiency.",
)


def _classify_dora(deploys_per_day: float, lead_time_hours: float, cfr_pct: float, mttr_hours: float) -> str:
    if deploys_per_day >= 1.0 and lead_time_hours <= 24 and cfr_pct <= 5.0 and mttr_hours <= 1.0:
        return "ELITE"
    if deploys_per_day >= 0.14 and lead_time_hours <= 168 and cfr_pct <= 10.0 and mttr_hours <= 24.0:
        return "HIGH"
    if deploys_per_day >= 0.03 and lead_time_hours <= 720 and cfr_pct <= 15.0:
        return "MEDIUM"
    return "LOW"


@mcp.tool()
def analyze_dora_and_flow(
    team_name: str,
    deployments_30d: int,
    failed_deployments_30d: int,
    lead_time_hours_json: str,
    mttr_hours_json: str,
    active_coding_hours: float = 12.0,
    total_cycle_hours: float = 48.0,
) -> str:
    """Compute DORA 4 keys, Change Failure Rate, P50/P90 cycle times, and flow efficiency."""
    try:
        lead_times: List[float] = [float(x) for x in json.loads(lead_time_hours_json)]
        mttrs: List[float] = [float(x) for x in json.loads(mttr_hours_json)]
    except (json.JSONDecodeError, ValueError) as exc:
        return build_error_response("dora-flow-metrics-analyzer", f"Invalid numeric JSON list: {exc}")

    if deployments_30d < 0 or failed_deployments_30d < 0 or total_cycle_hours <= 0:
        return build_error_response("dora-flow-metrics-analyzer", "Invalid non-negative counts or cycle hours.")

    deploys_per_day = deployments_30d / 30.0
    cfr_pct = (failed_deployments_30d / float(deployments_30d) * 100.0) if deployments_30d else 0.0
    p50_lt = compute_percentile(lead_times, 50)
    p90_lt = compute_percentile(lead_times, 90)
    p50_mttr = compute_percentile(mttrs, 50)
    flow_efficiency = min(100.0, (active_coding_hours / total_cycle_hours) * 100.0)
    tier = _classify_dora(deploys_per_day, p50_lt, cfr_pct, p50_mttr)

    recs = []
    if flow_efficiency < 25.0:
        recs.append("Flow efficiency < 25%: inspect PR review queue wait times and CI bottlenecks.")
    if cfr_pct > 10.0:
        recs.append("Change Failure Rate > 10%: tighten canary rollbacks and pre-merge E2E gates.")
    if not recs:
        recs.append(f"Team '{team_name}' operates at {tier} DORA velocity.")

    return build_tool_response(
        "dora-flow-metrics-analyzer",
        f"Team '{team_name}' DORA tier: {tier} (CFR {cfr_pct:.1f}%, P50 LT {p50_lt:.1f}h)",
        {
            "team_name": team_name,
            "dora_tier": tier,
            "deployment_frequency_per_day": round(deploys_per_day, 2),
            "change_failure_rate_pct": round(cfr_pct, 2),
            "lead_time_p50_hours": round(p50_lt, 2),
            "lead_time_p90_hours": round(p90_lt, 2),
            "mttr_p50_hours": round(p50_mttr, 2),
            "flow_efficiency_pct": round(flow_efficiency, 1),
        },
        missing_env=get_missing_env_vars(["GITHUB_TOKEN", "DATADOG_API_KEY"]),
        recommendations=recs,
    )


@mcp.resource("dora://benchmarks-2026")
def get_dora_benchmarks() -> str:
    """DORA 4-key performance benchmark thresholds."""
    return json.dumps(
        {
            "ELITE": {"deploy_freq": ">=1/day", "lead_time": "<24h", "cfr": "<=5%", "mttr": "<1h"},
            "HIGH": {"deploy_freq": ">=1/week", "lead_time": "<1 week", "cfr": "<=10%", "mttr": "<24h"},
        },
        indent=2,
    )


@mcp.prompt()
def devex_quarterly_diagnosis(team_name: str) -> str:
    """Prompt for diagnosing engineering delivery bottlenecks using DORA + SPACE."""
    return (
        f"Run `analyze_dora_and_flow` for '{team_name}', compare against `dora://benchmarks-2026`, "
        "and recommend the top 2 DevEx interventions to improve flow efficiency."
    )


if __name__ == "__main__":
    mcp.run()
