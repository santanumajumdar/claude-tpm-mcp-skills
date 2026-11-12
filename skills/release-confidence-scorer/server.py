"""Release Confidence Scorer MCP Server."""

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
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "ReleaseConfidenceScorer",
    instructions="Computes a 0-100 Release Candidate confidence score across CI tests, bug bars, canary soak, and rollback health.",
)


@mcp.tool()
def score_release_candidate(
    release_tag: str,
    e2e_pass_rate_pct: float,
    open_p0_count: int,
    open_p1_count: int,
    canary_soak_clean: bool,
    rollback_tested: bool,
) -> str:
    """Compute weighted Release Candidate confidence score and Go/Hold verdict."""
    if not (0.0 <= e2e_pass_rate_pct <= 100.0):
        return build_error_response("release-confidence-scorer", "e2e_pass_rate_pct must be between 0 and 100.")

    score = 0.0
    score += (e2e_pass_rate_pct / 100.0) * 40.0
    score += 25.0 if open_p0_count == 0 else 0.0
    score += max(0.0, 15.0 - open_p1_count * 5.0)
    score += 10.0 if canary_soak_clean else 0.0
    score += 10.0 if rollback_tested else 0.0
    score = round(score, 1)

    blockers: List[str] = []
    if open_p0_count > 0:
        blockers.append(f"{open_p0_count} open P0 blocker(s)")
    if e2e_pass_rate_pct < 98.0:
        blockers.append(f"E2E pass rate {e2e_pass_rate_pct}% < 98%")
    if not canary_soak_clean:
        blockers.append("Canary soak not clean")

    verdict = "SHIP" if (score >= 85.0 and open_p0_count == 0) else "HOLD"
    return build_tool_response(
        "release-confidence-scorer",
        f"RC '{release_tag}': {score}/100 ({verdict})",
        {"release_tag": release_tag, "confidence_score": score, "verdict": verdict, "blockers": blockers},
        missing_env=get_missing_env_vars(["GITHUB_TOKEN", "JIRA_API_TOKEN"]),
        recommendations=blockers or ["Release candidate clears all automated quality gates."],
    )


@mcp.resource("release://confidence-weights")
def get_confidence_weights() -> str:
    """Weighted scoring rubric for RC Go/Hold decisions."""
    return json.dumps({"e2e_pass_rate": 40, "zero_p0s": 25, "p1_budget": 15, "canary_soak": 10, "rollback_tested": 10}, indent=2)


@mcp.prompt()
def release_train_go_nogo_prompt(release_tag: str) -> str:
    """Prompt for release train captain Go/Hold evaluation."""
    return f"Run `score_release_candidate` for '{release_tag}' and present the verdict with explicit blocker owners."


if __name__ == "__main__":
    mcp.run()
