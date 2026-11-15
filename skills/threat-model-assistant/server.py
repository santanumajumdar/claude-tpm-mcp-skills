"""Threat Model Assistant (STRIDE) MCP Server."""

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
)

mcp = create_mcp_server(
    "ThreatModelAssistant",
    instructions="Generates STRIDE threat matrices and prioritized security mitigations from system architecture inputs.",
)

STRIDE_CATALOG: Dict[str, Dict[str, str]] = {
    "Spoofing": {"trigger": "auth", "threat": "Forged JWT / session hijacking on public ingress", "mitigation": "Enforce short-lived signed JWTs + mTLS service-to-service"},
    "Tampering": {"trigger": "api", "threat": "Payload manipulation or SQL/NoSQL injection", "mitigation": "Strict Pydantic/JSON schema validation + parameterized queries"},
    "Repudiation": {"trigger": "audit", "threat": "Unattributed state-changing mutations", "mitigation": "Emit immutable append-only audit logs with actor_id and request_id"},
    "Information Disclosure": {"trigger": "pii", "threat": "Sensitive PII or secret exposure in logs/responses", "mitigation": "Envelope encryption (KMS) + field redaction in telemetry"},
    "Denial of Service": {"trigger": "public", "threat": "Resource exhaustion via unbounded payloads or loops", "mitigation": "Per-tenant token-bucket rate limits + request size caps"},
    "Elevation of Privilege": {"trigger": "admin", "threat": "IDOR / missing RBAC check on privileged routes", "mitigation": "Centralized policy enforcement (OPA/RBAC) on every resource fetch"},
}


@mcp.tool()
def generate_stride_threat_model(system_name: str, architecture_summary: str, handles_pii: bool = True, internet_facing: bool = True) -> str:
    """Generate a tailored STRIDE threat matrix and security controls for a technical design."""
    if not architecture_summary.strip():
        return build_error_response("threat-model-assistant", "architecture_summary cannot be empty.")

    threats: List[Dict[str, str]] = []
    for category, details in STRIDE_CATALOG.items():
        severity = "critical" if (category in {"Elevation of Privilege", "Information Disclosure"} and handles_pii) or (category == "Denial of Service" and internet_facing) else "high"
        threats.append(
            {
                "stride_category": category,
                "severity": severity,
                "threat_scenario": details["threat"],
                "recommended_mitigation": details["mitigation"],
            }
        )

    return build_tool_response(
        "threat-model-assistant",
        f"Generated {len(threats)} STRIDE threat scenarios for '{system_name}'",
        {"system_name": system_name, "handles_pii": handles_pii, "internet_facing": internet_facing, "stride_matrix": threats},
        recommendations=["Attach STRIDE matrix to AppSec review ticket and verify mitigations during ORR."],
    )


@mcp.resource("security://stride-framework")
def get_stride_framework() -> str:
    """STRIDE threat modeling taxonomy."""
    return json.dumps(list(STRIDE_CATALOG.keys()), indent=2)


@mcp.prompt()
def appsec_threat_model_prompt(system_name: str) -> str:
    """Prompt for creating an AppSec-ready STRIDE review."""
    return f"Call `generate_stride_threat_model` for '{system_name}' and prioritize mitigations for critical findings."


if __name__ == "__main__":
    mcp.run()
