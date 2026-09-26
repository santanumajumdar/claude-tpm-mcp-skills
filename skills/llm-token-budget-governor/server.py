"""LLM Token Budget Governor MCP Server."""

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
    "LLMTokenBudgetGovernor",
    instructions="Tracks LLM token burn, prompt cache efficiency, and AI FinOps budget governance.",
)

MODEL_RATES_PER_1M: Dict[str, Dict[str, float]] = {
    "claude-sonnet-4": {"input": 3.0, "output": 15.0, "cached_input": 0.30},
    "claude-opus-4": {"input": 15.0, "output": 75.0, "cached_input": 1.50},
    "claude-haiku-4": {"input": 0.80, "output": 4.0, "cached_input": 0.08},
    "gpt-4o": {"input": 2.50, "output": 10.0, "cached_input": 1.25},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.0, "cached_input": 0.31},
}


@mcp.tool()
def audit_token_spend(
    team_name: str,
    monthly_budget_usd: float,
    usage_records_json: str,
    days_elapsed: int = 15,
) -> str:
    """Analyze squad LLM token usage, projected monthly burn, and prompt caching savings.

    `usage_records_json` expects a JSON array of objects with: `model`, `input_tokens`,
    `cached_input_tokens`, and `output_tokens`.
    """
    try:
        records: List[Dict[str, Any]] = json.loads(usage_records_json)
    except json.JSONDecodeError as exc:
        return build_error_response("llm-token-budget-governor", f"Invalid JSON: {exc}")

    if monthly_budget_usd <= 0 or days_elapsed <= 0:
        return build_error_response("llm-token-budget-governor", "monthly_budget_usd and days_elapsed must be positive.")

    total_cost = 0.0
    total_input = 0
    total_cached = 0
    breakdown: Dict[str, float] = {}

    for rec in records:
        model = str(rec.get("model", "claude-sonnet-4"))
        rates = MODEL_RATES_PER_1M.get(model, MODEL_RATES_PER_1M["claude-sonnet-4"])
        inp = int(rec.get("input_tokens", 0))
        cached = int(rec.get("cached_input_tokens", 0))
        out = int(rec.get("output_tokens", 0))
        uncached = max(0, inp - cached)

        cost = (
            (uncached / 1_000_000.0) * rates["input"]
            + (cached / 1_000_000.0) * rates["cached_input"]
            + (out / 1_000_000.0) * rates["output"]
        )
        total_cost += cost
        total_input += inp
        total_cached += cached
        breakdown[model] = round(breakdown.get(model, 0.0) + cost, 4)

    projected = (total_cost / float(days_elapsed)) * 30.0
    cache_hit_pct = (total_cached / float(total_input) * 100.0) if total_input else 0.0
    utilization_pct = (projected / monthly_budget_usd) * 100.0

    recs: List[str] = []
    if cache_hit_pct < 40.0:
        recs.append("Enable Anthropic/OpenAI prompt caching on system prompts & RAG context (cache hit < 40%).")
    if utilization_pct > 100.0:
        recs.append(f"Projected burn (${projected:.2f}) exceeds ${monthly_budget_usd:.2f} cap; route triage tasks to Haiku.")
    if not recs:
        recs.append("Token spend and prompt caching efficiency are within AI FinOps guardrails.")

    return build_tool_response(
        "llm-token-budget-governor",
        f"Team '{team_name}': ${total_cost:.2f} spent ({utilization_pct:.1f}% projected budget)",
        {
            "team_name": team_name,
            "spend_to_date_usd": round(total_cost, 2),
            "projected_monthly_usd": round(projected, 2),
            "monthly_budget_usd": monthly_budget_usd,
            "projected_utilization_pct": round(utilization_pct, 1),
            "prompt_cache_hit_pct": round(cache_hit_pct, 1),
            "model_cost_breakdown_usd": breakdown,
        },
        missing_env=get_missing_env_vars(["ANTHROPIC_API_KEY", "OPENAI_API_KEY"]),
        recommendations=recs,
    )


@mcp.tool()
def recommend_model_routing(monthly_requests: int, avg_input_tokens: int, avg_output_tokens: int) -> str:
    """Compare monthly costs across frontier vs fast models for high-volume agent routing."""
    if monthly_requests <= 0:
        return build_error_response("llm-token-budget-governor", "monthly_requests must be positive.")
    comparisons: Dict[str, float] = {}
    for model, rates in MODEL_RATES_PER_1M.items():
        cost = monthly_requests * (
            (avg_input_tokens / 1_000_000.0) * rates["input"]
            + (avg_output_tokens / 1_000_000.0) * rates["output"]
        )
        comparisons[model] = round(cost, 2)
    return build_tool_response(
        "llm-token-budget-governor",
        f"Cost comparison across {len(comparisons)} models for {monthly_requests:,} req/mo",
        {"monthly_cost_by_model_usd": comparisons},
    )


@mcp.resource("finops://model-pricing")
def get_model_pricing_table() -> str:
    """Reference per-1M token pricing table used by AI FinOps calculations."""
    return json.dumps(MODEL_RATES_PER_1M, indent=2)


@mcp.prompt()
def ai_finops_review_prompt(team_name: str) -> str:
    """Draft a monthly AI FinOps cost review prompt for engineering leaders."""
    return (
        f"Review LLM token consumption for '{team_name}' using `audit_token_spend` and `recommend_model_routing`. "
        "Highlight prompt caching opportunities and model tiering savings."
    )


if __name__ == "__main__":
    mcp.run()
