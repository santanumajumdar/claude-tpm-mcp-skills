"""SLO Violation Detector MCP Server."""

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
    "SLOViolationDetector",
    instructions="Computes Google SRE error budget consumption and burn rates to recommend feature freezes.",
)


@mcp.tool()
def fetch_error_budgets(
    service: str,
    slo_target_pct: float = 99.9,
    total_requests_30d: int = 10_000_000,
    failed_requests_30d: int = 12_000,
    recent_1h_error_rate_pct: float = 0.5,
) -> str:
    """Calculate remaining 30-day error budget, current availability, 1h burn rate, and freeze policy."""
    if not (90.0 <= slo_target_pct < 100.0) or total_requests_30d <= 0:
        return build_error_response("slo-violation-detector", "Require 90.0 <= slo_target_pct < 100.0 and total_requests_30d > 0.")

    allowed_error_rate = (100.0 - slo_target_pct) / 100.0
    allowed_bad_requests = total_requests_30d * allowed_error_rate
    actual_error_rate = failed_requests_30d / float(total_requests_30d)
    current_avail = (1.0 - actual_error_rate) * 100.0
    consumed_pct = (failed_requests_30d / allowed_bad_requests) * 100.0
    remaining_pct = 100.0 - consumed_pct
    burn_rate_1h = (recent_1h_error_rate_pct / 100.0) / allowed_error_rate

    if remaining_pct <= 0.0 or burn_rate_1h >= 14.4:
        action = "INITIATE_FEATURE_FREEZE"
    elif remaining_pct < 25.0 or burn_rate_1h >= 6.0:
        action = "RELIABILITY_SPRINT_PRIORITY"
    else:
        action = "NORMAL_VELOCITY"

    return build_tool_response(
        "slo-violation-detector",
        f"SLO '{service}': {remaining_pct:.1f}% budget left, {burn_rate_1h:.1f}x burn -> {action}",
        {
            "service": service,
            "slo_target_pct": slo_target_pct,
            "current_availability_pct": round(current_avail, 4),
            "budget_consumed_pct": round(consumed_pct, 2),
            "remaining_error_budget_pct": round(remaining_pct, 2),
            "hourly_burn_rate": round(burn_rate_1h, 2),
            "recommendation": action,
        },
        missing_env=get_missing_env_vars(["DATADOG_API_KEY"]),
    )


@mcp.resource("sre://burn-rate-alerts")
def get_burn_rate_alerts() -> str:
    """Google SRE Workbook multi-window burn-rate thresholds."""
    return json.dumps({"page_critical_1h": "14.4x (2% budget/hr)", "page_high_6h": "6.0x (5% budget/6h)", "ticket_3d": "1.0x"}, indent=2)


@mcp.prompt()
def error_budget_policy_prompt(service: str) -> str:
    """Prompt for executing an SLO error budget review."""
    return f"Run `fetch_error_budgets` for '{service}' and state clearly whether non-reliability deploys must freeze."


if __name__ == "__main__":
    mcp.run()
