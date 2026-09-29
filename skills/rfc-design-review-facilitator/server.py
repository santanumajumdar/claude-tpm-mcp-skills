"""RFC Design Review Facilitator MCP Server."""

from __future__ import annotations

import json
import re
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
)

mcp = create_mcp_server(
    "RFCDesignReviewFacilitator",
    instructions="Reviews engineering RFCs for NFR rigor, failure modes, security, and cross-team sign-off.",
)

RFC_RUBRIC: Dict[str, Dict[str, Any]] = {
    "problem_statement": {"weight": 15, "keywords": ["problem", "context", "motivation", "goal"]},
    "non_goals": {"weight": 10, "keywords": ["non-goal", "out of scope", "explicitly excluded"]},
    "architecture_data_flow": {"weight": 20, "keywords": ["architecture", "api", "schema", "sequence", "data flow"]},
    "slos_and_scaling": {"weight": 15, "keywords": ["slo", "sla", "latency", "throughput", "qps", "scaling"]},
    "failure_modes_rollback": {"weight": 15, "keywords": ["failure", "fallback", "rollback", "circuit breaker", "retry"]},
    "security_privacy": {"weight": 15, "keywords": ["auth", "pii", "encryption", "threat", "rbac", "iam"]},
    "observability_testing": {"weight": 10, "keywords": ["metrics", "alert", "logging", "tracing", "load test"]},
}


@mcp.tool()
def score_rfc_completeness(rfc_title: str, rfc_markdown: str) -> str:
    """Evaluate an engineering RFC markdown document against a 100-point Big Tech review rubric."""
    if not rfc_markdown or not rfc_markdown.strip():
        return build_error_response("rfc-design-review-facilitator", "RFC markdown cannot be empty.")

    lower = rfc_markdown.lower()
    total_score = 0
    section_results: Dict[str, Dict[str, Any]] = {}
    gaps: List[str] = []

    for section, cfg in RFC_RUBRIC.items():
        hits = [kw for kw in cfg["keywords"] if re.search(r"\b" + re.escape(kw), lower)]
        passed = len(hits) > 0
        earned = cfg["weight"] if passed else 0
        total_score += earned
        section_results[section] = {
            "passed": passed,
            "points_earned": earned,
            "max_points": cfg["weight"],
            "matched_terms": hits,
        }
        if not passed:
            gaps.append(f"Missing '{section.replace('_', ' ')}' coverage ({cfg['weight']} pts).")

    verdict = "READY_FOR_REVIEW" if total_score >= 80 else ("NEEDS_REFINEMENT" if total_score >= 55 else "DRAFT_INCOMPLETE")
    return build_tool_response(
        "rfc-design-review-facilitator",
        f"RFC '{rfc_title}' scored {total_score}/100 ({verdict})",
        {
            "rfc_title": rfc_title,
            "score": total_score,
            "verdict": verdict,
            "sections": section_results,
            "missing_sections": gaps,
        },
        recommendations=gaps or ["RFC covers all core architectural and operational dimensions."],
    )


@mcp.tool()
def track_rfc_signoffs(rfc_title: str, signoffs_json: str) -> str:
    """Analyze required domain approvers (Security, SRE, Data, Partner Teams) and block status."""
    try:
        signoffs: List[Dict[str, str]] = json.loads(signoffs_json)
    except json.JSONDecodeError as exc:
        return build_error_response("rfc-design-review-facilitator", f"Invalid JSON: {exc}")

    pending = [s for s in signoffs if str(s.get("status", "")).lower() not in {"approved", "lgtm"}]
    blocked = [s for s in signoffs if str(s.get("status", "")).lower() in {"changes_requested", "blocked"}]
    return build_tool_response(
        "rfc-design-review-facilitator",
        f"RFC '{rfc_title}': {len(signoffs) - len(pending)}/{len(signoffs)} approvals complete",
        {
            "rfc_title": rfc_title,
            "approved_count": len(signoffs) - len(pending),
            "total_required": len(signoffs),
            "blocked_by": blocked,
            "pending_approvers": pending,
            "can_proceed_to_build": len(pending) == 0,
        },
    )


@mcp.resource("rfc://design-review-template")
def get_rfc_template() -> str:
    """Standard Staff+ RFC markdown skeleton."""
    return (
        "# RFC: <Title>\n## 1. Context & Problem Statement\n## 2. Non-Goals\n"
        "## 3. Architecture & Data Flow\n## 4. SLOs & Scaling Targets\n"
        "## 5. Failure Modes & Rollback Plan\n## 6. Security & Privacy\n## 7. Observability & Rollout\n"
    )


@mcp.prompt()
def facilitate_architecture_review(rfc_title: str) -> str:
    """Prompt for running a structured asynchronous RFC design review."""
    return (
        f"Review RFC '{rfc_title}' by running `score_rfc_completeness` first. "
        "Identify missing NFRs, rollback hazards, or security questions before scheduling the Architecture Review Board."
    )


if __name__ == "__main__":
    mcp.run()
