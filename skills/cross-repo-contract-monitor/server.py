"""Cross-Repo Contract Monitor MCP Server."""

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
    "CrossRepoContractMonitor",
    instructions="Detects breaking JSON Schema / payload contract changes between producer and consumer services.",
)


@mcp.tool()
def check_contract_compatibility(
    producer_service: str,
    consumer_services_json: str,
    old_schema_json: str,
    new_schema_json: str,
) -> str:
    """Check whether a schema change breaks downstream consumers via field removals or type changes."""
    try:
        consumers: List[str] = json.loads(consumer_services_json)
        old_s: Dict[str, Any] = json.loads(old_schema_json)
        new_s: Dict[str, Any] = json.loads(new_schema_json)
    except json.JSONDecodeError as exc:
        return build_error_response("cross-repo-contract-monitor", f"Invalid JSON: {exc}")

    old_props = old_s.get("properties", old_s)
    new_props = new_s.get("properties", new_s)
    old_req = set(old_s.get("required", []))
    new_req = set(new_s.get("required", []))

    violations: List[Dict[str, str]] = []
    for field, meta in old_props.items():
        if field not in new_props:
            violations.append({"field": field, "issue": "REMOVED_FIELD"})
        elif isinstance(meta, dict) and isinstance(new_props[field], dict):
            if meta.get("type") != new_props[field].get("type"):
                violations.append({"field": field, "issue": f"TYPE_CHANGED ({meta.get('type')} -> {new_props[field].get('type')})"})

    for newly_req in sorted(new_req - old_req):
        violations.append({"field": newly_req, "issue": "NEW_REQUIRED_FIELD"})

    compatible = len(violations) == 0
    return build_tool_response(
        "cross-repo-contract-monitor",
        f"Contract {producer_service}: {'COMPATIBLE' if compatible else f'BREAKING ({len(violations)} issues)'}",
        {
            "producer_service": producer_service,
            "impacted_consumers": consumers if not compatible else [],
            "is_compatible": compatible,
            "violations": violations,
        },
        missing_env=get_missing_env_vars(["GITHUB_TOKEN"]),
        recommendations=(
            [f"Notify consumer teams ({', '.join(consumers)}) and deploy dual-write/versioned contract."]
            if not compatible
            else ["Schema evolution is backward compatible."]
        ),
    )


@mcp.resource("contracts://versioning-rules")
def get_versioning_rules() -> str:
    """Consumer-driven contract testing rules."""
    return "Never remove fields or narrow types in-place without a deprecation window and Pact/OpenAPI gate."


@mcp.prompt()
def contract_review_prompt(producer_service: str) -> str:
    """Prompt for reviewing producer PR schema diffs."""
    return f"Validate contract compatibility for '{producer_service}' using `check_contract_compatibility` before merge."


if __name__ == "__main__":
    mcp.run()
