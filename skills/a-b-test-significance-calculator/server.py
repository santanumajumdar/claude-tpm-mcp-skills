"""A/B Test Statistical Significance Calculator MCP Server."""

from __future__ import annotations

import math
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
    two_proportion_z_test,
)

mcp = create_mcp_server(
    "ABTestSignificanceCalculator",
    instructions="Computes two-proportion Z-tests, p-values, 95% confidence intervals, and required sample sizes.",
)


@mcp.tool()
def evaluate_ab_experiment(
    experiment_name: str,
    control_visitors: int,
    control_conversions: int,
    variant_visitors: int,
    variant_conversions: int,
    alpha: float = 0.05,
) -> str:
    """Run a two-sided two-proportion Z-test and return p-value, lift, CI, and ship decision."""
    try:
        stats = two_proportion_z_test(
            control_visitors,
            control_conversions,
            variant_visitors,
            variant_conversions,
            alpha=alpha,
        )
    except ValueError as exc:
        return build_error_response("a-b-test-significance-calculator", str(exc))

    sig = stats["statistically_significant"]
    lift = stats["relative_lift_pct"]
    decision = "SHIP_VARIANT" if (sig and lift > 0) else ("KEEP_CONTROL" if sig and lift < 0 else "CONTINUE_TEST_OR_INCONCLUSIVE")

    return build_tool_response(
        "a-b-test-significance-calculator",
        f"Experiment '{experiment_name}': {decision} (lift {lift:+.2f}%, p={stats['p_value']})",
        {"experiment_name": experiment_name, "decision": decision, **stats},
        missing_env=get_missing_env_vars(["MIXPANEL_SECRET"]),
    )


@mcp.tool()
def calculate_required_sample_size(
    baseline_conversion_rate: float,
    minimum_detectable_relative_lift: float,
) -> str:
    """Estimate per-variant sample size needed for 80% statistical power at alpha=0.05."""
    if not (0 < baseline_conversion_rate < 1) or minimum_detectable_relative_lift <= 0:
        return build_error_response("a-b-test-significance-calculator", "Baseline rate must be in (0, 1) and lift > 0.")

    p1 = baseline_conversion_rate
    p2 = min(0.999, p1 * (1.0 + minimum_detectable_relative_lift))
    p_bar = (p1 + p2) / 2.0
    z_alpha = 1.96
    z_beta = 0.8416
    num = (z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    n_per_variant = int(math.ceil(num / ((p2 - p1) ** 2)))
    return build_tool_response(
        "a-b-test-significance-calculator",
        f"Need {n_per_variant:,} users per variant ({n_per_variant * 2:,} total) for 80% power",
        {"per_variant_sample_size": n_per_variant, "total_sample_size": n_per_variant * 2},
    )


@mcp.resource("experimentation://stats-policy")
def get_stats_policy() -> str:
    """Experimentation statistical guardrails."""
    return "Alpha=0.05, Power=80%, avoid peeking prior to reaching calculate_required_sample_size."


@mcp.prompt()
def experiment_readout_prompt(experiment_name: str) -> str:
    """Prompt for an A/B experiment launch decision."""
    return f"Evaluate '{experiment_name}' via `evaluate_ab_experiment` and report lift, 95% CI, p-value, and ship call."


if __name__ == "__main__":
    mcp.run()
