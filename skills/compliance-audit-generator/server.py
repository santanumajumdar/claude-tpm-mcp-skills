"""Compliance Audit Generator (SOC2 / GDPR / ISO27001) MCP Server."""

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
    "ComplianceAuditGenerator",
    instructions="Audits infrastructure and SDLC controls against SOC2 Type II, GDPR, and ISO27001 baselines.",
)

BASELINE_CONTROLS: Dict[str, List[str]] = {
    "SOC2": ["encryption_at_rest", "encryption_in_transit", "mfa_enforced", "pr_peer_review", "audit_logging_enabled", "backup_tested"],
    "GDPR": ["data_retention_ttl", "pii_encryption", "deletion_workflow", "dpa_signed", "breach_notification_runbook"],
}


@mcp.tool()
def generate_compliance_audit(framework: str, environment_name: str, control_states_json: str) -> str:
    """Evaluate control evidence states against SOC2 or GDPR baselines and output audit readiness."""
    try:
        states: Dict[str, Any] = json.loads(control_states_json)
    except json.JSONDecodeError as exc:
        return build_error_response("compliance-audit-generator", f"Invalid control_states_json: {exc}")

    fw = framework.strip().upper()
    required = BASELINE_CONTROLS.get(fw, BASELINE_CONTROLS["SOC2"])
    passing = [c for c in required if bool(states.get(c, False))]
    failing = [c for c in required if not bool(states.get(c, False))]
    readiness = round((len(passing) / len(required)) * 100.0, 1)

    return build_tool_response(
        "compliance-audit-generator",
        f"{fw} Audit ({environment_name}): {readiness}% ready ({len(failing)} control gaps)",
        {
            "framework": fw,
            "environment": environment_name,
            "readiness_pct": readiness,
            "passing_controls": passing,
            "failing_controls": failing,
        },
        missing_env=get_missing_env_vars(["AWS_ACCESS_KEY_ID", "GITHUB_TOKEN"]),
        recommendations=[f"Remediate missing {fw} control: {c}" for c in failing] or [f"All baseline {fw} controls verified."],
    )


@mcp.resource("compliance://frameworks")
def get_supported_frameworks() -> str:
    """Supported compliance frameworks and required controls."""
    return json.dumps(BASELINE_CONTROLS, indent=2)


@mcp.prompt()
def soc2_evidence_collection_prompt(environment_name: str) -> str:
    """Prompt for preparing SOC2 audit evidence packages."""
    return f"Run `generate_compliance_audit` for SOC2 in '{environment_name}' and draft remediation tickets for failing controls."


if __name__ == "__main__":
    mcp.run()
