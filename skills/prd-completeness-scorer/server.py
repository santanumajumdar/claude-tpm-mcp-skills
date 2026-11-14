"""PRD Completeness Scorer MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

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
    "PRDCompletenessScorer",
    instructions="Scores Product Requirements Documents across 8 critical dimensions including NFRs, edge cases, and rollout.",
)

PRD_DIMENSIONS: Dict[str, List[str]] = {
    "problem_and_why": ["problem", "customer pain", "why now", "opportunity"],
    "success_metrics": ["kpi", "metric", "north star", "guardrail metric", "target"],
    "user_stories_acceptance": ["acceptance criteria", "user story", "given", "when", "then"],
    "edge_cases": ["edge case", "error state", "empty state", "rate limit", "timeout"],
    "nfrs_scale": ["latency", "availability", "sla", "slo", "throughput", "p99"],
    "security_privacy": ["pii", "gdpr", "auth", "permission", "rbac", "audit"],
    "rollout_experimentation": ["feature flag", "a/b test", "canary", "rollout", "rollback"],
    "analytics_telemetry": ["telemetry", "event tracking", "funnel", "mixpanel", "amplitude"],
}


@mcp.tool()
def score_prd_document(prd_title: str, prd_markdown: str) -> str:
    """Evaluate a PRD across 8 engineering/product dimensions and return missing acceptance gaps."""
    if not prd_markdown.strip():
        return build_error_response("prd-completeness-scorer", "prd_markdown cannot be empty.")

    low = prd_markdown.lower()
    covered: List[str] = []
    missing: List[str] = []
    for dim, keywords in PRD_DIMENSIONS.items():
        if any(kw in low for kw in keywords):
            covered.append(dim)
        else:
            missing.append(dim)

    score = round((len(covered) / len(PRD_DIMENSIONS)) * 100.0, 1)
    status = "READY_FOR_ENG_GROOMING" if score >= 75.0 else "NEEDS_PM_REVISION"
    return build_tool_response(
        "prd-completeness-scorer",
        f"PRD '{prd_title}': {score}/100 ({status})",
        {"prd_title": prd_title, "completeness_score": score, "status": status, "covered": covered, "missing_dimensions": missing},
        missing_env=get_missing_env_vars(["CONFLUENCE_API_TOKEN"]),
        recommendations=[f"Add explicit '{m.replace('_', ' ')}' section before sprint grooming." for m in missing] or ["PRD meets engineering handoff quality bar."],
    )


@mcp.resource("prd://handoff-rubric")
def get_prd_rubric() -> str:
    """8-point PRD engineering readiness rubric."""
    return json.dumps(list(PRD_DIMENSIONS.keys()), indent=2)


@mcp.prompt()
def prd_gate_review_prompt(prd_title: str) -> str:
    """Prompt for pre-grooming PRD readiness inspection."""
    return f"Run `score_prd_document` for '{prd_title}' and draft clarifying questions for every missing dimension."


if __name__ == "__main__":
    mcp.run()
