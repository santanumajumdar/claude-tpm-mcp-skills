"""AI Agent Eval Tracker MCP Server."""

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
    compute_percentile,
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "AIAgentEvalTracker",
    instructions="Tracks LLM agent evaluation pass@k rates, prompt regression diffs, and release readiness.",
)


@mcp.tool()
def evaluate_eval_suite(
    suite_name: str,
    baseline_results_json: str,
    candidate_results_json: str,
    min_pass_rate_pct: float = 85.0,
) -> str:
    """Compare baseline vs candidate agent eval runs to detect regressions and gate releases.

    Each JSON argument should be a list of objects with: `task_id`, `passed` (bool),
    `latency_ms` (number), and `cost_usd` (number).
    """
    try:
        baseline: List[Dict[str, Any]] = json.loads(baseline_results_json)
        candidate: List[Dict[str, Any]] = json.loads(candidate_results_json)
    except json.JSONDecodeError as exc:
        return build_error_response("ai-agent-eval-tracker", f"Invalid JSON input: {exc}")

    if not candidate:
        return build_error_response("ai-agent-eval-tracker", "Candidate eval results cannot be empty.")

    base_map = {str(r["task_id"]): bool(r.get("passed")) for r in baseline}
    cand_pass = sum(1 for r in candidate if r.get("passed"))
    base_pass = sum(1 for r in baseline if r.get("passed"))
    cand_rate = (cand_pass / len(candidate)) * 100.0
    base_rate = (base_pass / len(baseline)) * 100.0 if baseline else 0.0

    regressions = [
        str(r["task_id"])
        for r in candidate
        if not r.get("passed") and base_map.get(str(r["task_id"]), False)
    ]
    improvements = [
        str(r["task_id"])
        for r in candidate
        if r.get("passed") and not base_map.get(str(r["task_id"]), True)
    ]

    latencies = [float(r.get("latency_ms", 0.0)) for r in candidate]
    total_cost = sum(float(r.get("cost_usd", 0.0)) for r in candidate)
    p95_latency = compute_percentile(latencies, 95)

    gate_passed = cand_rate >= min_pass_rate_pct and len(regressions) == 0
    recs = []
    if regressions:
        recs.append(f"Investigate {len(regressions)} regressed tasks before shipping: {', '.join(regressions[:5])}.")
    if cand_rate < min_pass_rate_pct:
        recs.append(f"Pass rate {cand_rate:.1f}% is below threshold {min_pass_rate_pct:.1f}%.")
    if not recs:
        recs.append("Candidate eval suite meets pass-rate and zero-regression release gates.")

    return build_tool_response(
        "ai-agent-eval-tracker",
        f"Suite '{suite_name}': {cand_rate:.1f}% pass rate ({'GO' if gate_passed else 'NO-GO'})",
        {
            "suite_name": suite_name,
            "baseline_pass_rate_pct": round(base_rate, 2),
            "candidate_pass_rate_pct": round(cand_rate, 2),
            "delta_pct": round(cand_rate - base_rate, 2),
            "regressions": regressions,
            "improvements": improvements,
            "p95_latency_ms": round(p95_latency, 1),
            "total_eval_cost_usd": round(total_cost, 4),
            "release_gate_passed": gate_passed,
        },
        mode="analytical",
        missing_env=get_missing_env_vars(["ANTHROPIC_API_KEY"]),
        recommendations=recs,
    )


@mcp.tool()
def compute_pass_at_k(total_samples: int, correct_samples: int, k: int = 1) -> str:
    """Compute the unbiased pass@k estimator for stochastic AI agent coding/reasoning benchmarks."""
    if total_samples <= 0 or k <= 0 or k > total_samples:
        return build_error_response("ai-agent-eval-tracker", "Require 0 < k <= total_samples and total_samples > 0.")
    if correct_samples < 0 or correct_samples > total_samples:
        return build_error_response("ai-agent-eval-tracker", "correct_samples must be in [0, total_samples].")

    if total_samples - correct_samples < k:
        score = 1.0
    else:
        product = 1.0
        for i in range(k):
            product *= (total_samples - correct_samples - i) / float(total_samples - i)
        score = 1.0 - product

    return build_tool_response(
        "ai-agent-eval-tracker",
        f"pass@{k} = {score * 100:.2f}% ({correct_samples}/{total_samples} correct)",
        {"n": total_samples, "c": correct_samples, "k": k, "pass_at_k": round(score, 4)},
    )


@mcp.resource("eval://release-gate-policy")
def get_eval_gate_policy() -> str:
    """Standard Big Tech release-gate rubric for AI agent eval suites."""
    return json.dumps(
        {
            "tier_0_agent": {"min_pass_rate_pct": 92.0, "max_regressions": 0, "max_p95_latency_ms": 8000},
            "tier_1_copilot": {"min_pass_rate_pct": 85.0, "max_regressions": 1, "max_p95_latency_ms": 12000},
        },
        indent=2,
    )


@mcp.prompt()
def eval_regression_triage_prompt(suite_name: str) -> str:
    """Generate a structured TPM eval regression triage prompt."""
    return (
        f"Act as a Principal AI TPM reviewing eval suite '{suite_name}'. "
        "Call `evaluate_eval_suite`, isolate regressed task IDs, classify failures into prompt drift, "
        "tool-schema mismatch, or model variance, and propose a Go/No-Go recommendation."
    )


if __name__ == "__main__":
    mcp.run()
