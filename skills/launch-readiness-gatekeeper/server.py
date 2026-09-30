"""Launch Readiness Gatekeeper (ORR) MCP Server."""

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
)

mcp = create_mcp_server(
    "LaunchReadinessGatekeeper",
    instructions="Evaluates Operational Readiness Review (ORR) checklists for production Go/No-Go decisions.",
)

MANDATORY_ORR_GATES = [
    "slos_defined",
    "dashboards_live",
    "oncall_runbooks_linked",
    "load_test_passed",
    "rollback_verified",
    "security_signoff",
]


@mcp.tool()
def evaluate_orr_readiness(
    service_name: str,
    tier: str,
    checklist_json: str,
    open_p0_bugs: int = 0,
    open_p1_bugs: int = 0,
) -> str:
    """Evaluate production launch readiness across mandatory ORR gates and bug bars.

    `tier` should be 'tier-0', 'tier-1', or 'tier-2'. `checklist_json` maps gate names to booleans.
    """
    try:
        checks: Dict[str, bool] = json.loads(checklist_json)
    except json.JSONDecodeError as exc:
        return build_error_response("launch-readiness-gatekeeper", f"Invalid JSON: {exc}")

    failed_gates = [g for g in MANDATORY_ORR_GATES if not bool(checks.get(g, False))]
    tier_norm = tier.strip().lower()
    p1_limit = 0 if tier_norm == "tier-0" else 2
    bug_blockers: List[str] = []
    if open_p0_bugs > 0:
        bug_blockers.append(f"{open_p0_bugs} open P0 blocker(s)")
    if open_p1_bugs > p1_limit:
        bug_blockers.append(f"{open_p1_bugs} open P1 bug(s) exceed {tier_norm} limit ({p1_limit})")

    decision = "GO" if not failed_gates and not bug_blockers else "NO-GO"
    passed_count = len(MANDATORY_ORR_GATES) - len(failed_gates)
    readiness_pct = round((passed_count / len(MANDATORY_ORR_GATES)) * 100.0, 1)

    recs = []
    if failed_gates:
        recs.append(f"Complete missing ORR gates before launch: {', '.join(failed_gates)}.")
    if bug_blockers:
        recs.append("Resolve release-blocking defects: " + "; ".join(bug_blockers) + ".")
    if not recs:
        recs.append(f"{service_name} satisfies all {tier_norm} Operational Readiness Review criteria.")

    return build_tool_response(
        "launch-readiness-gatekeeper",
        f"ORR for {service_name} ({tier_norm}): {decision} ({readiness_pct}% gates passed)",
        {
            "service_name": service_name,
            "tier": tier_norm,
            "decision": decision,
            "readiness_pct": readiness_pct,
            "failed_gates": failed_gates,
            "bug_blockers": bug_blockers,
        },
        recommendations=recs,
    )


@mcp.resource("orr://tier0-gates")
def get_orr_gates() -> str:
    """Mandatory Amazon/Big-Tech Operational Readiness Review gate definitions."""
    return json.dumps(
        {
            "mandatory_gates": MANDATORY_ORR_GATES,
            "tier_0_bug_bar": {"max_p0": 0, "max_p1": 0},
            "tier_1_bug_bar": {"max_p0": 0, "max_p1": 2},
        },
        indent=2,
    )


@mcp.prompt()
def go_nogo_meeting_prompt(service_name: str, tier: str = "tier-0") -> str:
    """Facilitate an executive Go/No-Go launch readiness review."""
    return (
        f"Run `evaluate_orr_readiness` for '{service_name}' at '{tier}'. "
        "State the Go/No-Go decision upfront, list any failed ORR gates with owners, and provide rollback verification steps."
    )


if __name__ == "__main__":
    mcp.run()
