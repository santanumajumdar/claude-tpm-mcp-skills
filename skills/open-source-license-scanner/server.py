"""Open Source License Scanner MCP Server."""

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
    "OpenSourceLicenseScanner",
    instructions="Classifies SPDX dependency licenses into Permissive, Weak Copyleft, and Strong Copyleft legal risks.",
)

PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "0BSD"}
WEAK_COPYLEFT = {"LGPL-2.1", "LGPL-3.0", "MPL-2.0", "EPL-2.0"}
STRONG_COPYLEFT = {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "SSPL-1.0"}


@mcp.tool()
def audit_dependency_licenses(repo_name: str, dependencies_json: str, allow_weak_copyleft: bool = True) -> str:
    """Evaluate a dependency SBOM JSON list (`[{"name": "...", "license": "MIT"}]`) for copyleft contamination."""
    try:
        deps: List[Dict[str, Any]] = json.loads(dependencies_json)
    except json.JSONDecodeError as exc:
        return build_error_response("open-source-license-scanner", f"Invalid JSON: {exc}")

    blocked: List[Dict[str, str]] = []
    review_needed: List[Dict[str, str]] = []
    permissive_count = 0

    for d in deps:
        name = str(d.get("name", "unknown"))
        lic = str(d.get("license", "UNKNOWN")).strip()
        if lic in PERMISSIVE:
            permissive_count += 1
        elif lic in STRONG_COPYLEFT:
            blocked.append({"package": name, "license": lic, "reason": "Strong copyleft requires derivative source disclosure."})
        elif lic in WEAK_COPYLEFT:
            target = review_needed if allow_weak_copyleft else blocked
            target.append({"package": name, "license": lic, "reason": "Weak copyleft requires Legal check on dynamic vs static linking."})
        else:
            review_needed.append({"package": name, "license": lic, "reason": "Unknown or non-standard SPDX identifier."})

    compliant = len(blocked) == 0
    return build_tool_response(
        "open-source-license-scanner",
        f"License scan '{repo_name}': {'COMPLIANT' if compliant else 'BLOCKED'} ({permissive_count} permissive, {len(blocked)} blocked)",
        {"repo_name": repo_name, "compliant": compliant, "blocked_packages": blocked, "legal_review_needed": review_needed},
        recommendations=[f"Replace strong-copyleft dependency '{b['package']}' ({b['license']}) before commercial distribution." for b in blocked] or ["No strong-copyleft blockers detected."],
    )


@mcp.resource("legal://spdx-tiers")
def get_spdx_tiers() -> str:
    """Enterprise SPDX license classification tiers."""
    return json.dumps({"permissive": sorted(PERMISSIVE), "weak_copyleft": sorted(WEAK_COPYLEFT), "strong_copyleft": sorted(STRONG_COPYLEFT)}, indent=2)


@mcp.prompt()
def sbom_license_gate_prompt(repo_name: str) -> str:
    """Prompt for IP/Open-Source Legal release gate checks."""
    return f"Run `audit_dependency_licenses` for '{repo_name}' and escalate any GPL/AGPL/SSPL hits to IP Legal."


if __name__ == "__main__":
    mcp.run()
