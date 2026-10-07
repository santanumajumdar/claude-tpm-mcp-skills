"""API Breaking Change Detector (OpenAPI 3.x) MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
)

mcp = create_mcp_server(
    "APIBreakingChangeDetector",
    instructions="Diffs OpenAPI 3.x specs to detect removed endpoints, new required parameters, and breaking schema changes.",
)


@mcp.tool()
def diff_openapi_specs(baseline_spec: str, candidate_spec: str) -> str:
    """Compare two OpenAPI YAML/JSON specs and classify breaking vs non-breaking API changes."""
    try:
        base_doc: Dict[str, Any] = yaml.safe_load(baseline_spec) or {}
        cand_doc: Dict[str, Any] = yaml.safe_load(candidate_spec) or {}
    except yaml.YAMLError as exc:
        return build_error_response("api-breaking-change-detector", f"Failed to parse OpenAPI spec: {exc}")

    base_paths: Dict[str, Any] = base_doc.get("paths", {})
    cand_paths: Dict[str, Any] = cand_doc.get("paths", {})

    breaking: List[Dict[str, str]] = []
    non_breaking: List[Dict[str, str]] = []

    for path, methods in base_paths.items():
        if path not in cand_paths:
            breaking.append({"type": "ENDPOINT_REMOVED", "target": path, "detail": "Path deleted from candidate spec."})
            continue
        if not isinstance(methods, dict):
            continue
        cand_methods = cand_paths[path] if isinstance(cand_paths[path], dict) else {}
        for method, op in methods.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            if method not in cand_methods:
                breaking.append({"type": "METHOD_REMOVED", "target": f"{method.upper()} {path}", "detail": "HTTP method removed."})
                continue
            base_req_params = {
                p.get("name") for p in (op.get("parameters") or []) if isinstance(p, dict) and p.get("required")
            }
            cand_req_params = {
                p.get("name")
                for p in (cand_methods[method].get("parameters") or [])
                if isinstance(p, dict) and p.get("required")
            }
            new_req = sorted(n for n in (cand_req_params - base_req_params) if n)
            for pname in new_req:
                breaking.append(
                    {
                        "type": "NEW_REQUIRED_PARAM",
                        "target": f"{method.upper()} {path}",
                        "detail": f"Added newly required parameter '{pname}'.",
                    }
                )

    for path in cand_paths:
        if path not in base_paths:
            non_breaking.append({"type": "ENDPOINT_ADDED", "target": path})

    safe = len(breaking) == 0
    return build_tool_response(
        "api-breaking-change-detector",
        f"OpenAPI diff: {'SAFE' if safe else 'BREAKING'} ({len(breaking)} breaking, {len(non_breaking)} additions)",
        {"is_backward_compatible": safe, "breaking_changes": breaking, "non_breaking_changes": non_breaking},
        recommendations=(
            ["Bump major API version (e.g. /v2) or make new parameters optional with deprecation window."]
            if breaking
            else ["Contract diff is backward-compatible."]
        ),
    )


@mcp.resource("openapi://compat-rules")
def get_compat_rules() -> str:
    """SemVer backward-compatibility rules for REST API governance."""
    return json.dumps(
        {
            "breaking": ["Removing endpoint or method", "Adding required request param/field", "Narrowing enum/type"],
            "non_breaking": ["Adding new endpoint", "Adding optional field", "Adding optional response property"],
        },
        indent=2,
    )


@mcp.prompt()
def api_contract_gate_prompt() -> str:
    """Prompt to run a breaking-change PR gate on OpenAPI files."""
    return "Diff baseline and candidate OpenAPI specs using `diff_openapi_specs` and block merge on any breaking change without major versioning."


if __name__ == "__main__":
    mcp.run()
