"""Dependency Confusion Preventer MCP Server."""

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
    "DependencyConfusionPreventer",
    instructions="Audits package.json and requirements.txt for unscoped internal packages vulnerable to public registry hijacking.",
)


@mcp.tool()
def audit_manifest_supply_chain(
    manifest_type: str,
    manifest_content: str,
    internal_prefixes_json: str = '["corp-", "internal-", "acme-"]',
) -> str:
    """Check `package.json` or `requirements.txt` for unscoped internal package names and unpinned versions."""
    try:
        prefixes: List[str] = json.loads(internal_prefixes_json)
    except json.JSONDecodeError as exc:
        return build_error_response("dependency-confusion-preventer", f"Invalid internal_prefixes_json: {exc}")

    risks: List[Dict[str, str]] = []
    mtype = manifest_type.strip().lower()

    if mtype == "package.json":
        try:
            pkg = json.loads(manifest_content)
        except json.JSONDecodeError as exc:
            return build_error_response("dependency-confusion-preventer", f"Invalid package.json: {exc}")
        deps: Dict[str, Any] = {}
        deps.update(pkg.get("dependencies", {}) or {})
        deps.update(pkg.get("devDependencies", {}) or {})
        for name, ver in deps.items():
            if not name.startswith("@") and any(name.startswith(p) for p in prefixes):
                risks.append({"package": name, "severity": "critical", "issue": "UNSCOPED_INTERNAL_NPM_PACKAGE"})
            if str(ver).strip() in {"*", "latest"}:
                risks.append({"package": name, "severity": "high", "issue": f"UNPINNED_VERSION ({ver})"})
    else:
        for line in manifest_content.splitlines():
            clean = line.strip()
            if not clean or clean.startswith("#"):
                continue
            pkg_name = re.split(r"[=<>!~]", clean, maxsplit=1)[0].strip()
            if any(pkg_name.startswith(p) for p in prefixes):
                risks.append({"package": pkg_name, "severity": "critical", "issue": "INTERNAL_PYPI_NAME_COLLISION_RISK"})
            if "==" not in clean:
                risks.append({"package": pkg_name, "severity": "medium", "issue": "UNPINNED_PYTHON_REQUIREMENT"})

    return build_tool_response(
        "dependency-confusion-preventer",
        f"Supply-chain audit ({mtype}): {len(risks)} risk(s) detected",
        {"manifest_type": mtype, "risks": risks, "safe": len(risks) == 0},
        recommendations=["Scope npm internal packages under `@org/`, use `.npmrc` registry pinning, and pin exact lockfile hashes."] if risks else ["Manifest follows dependency confusion defenses."],
    )


@mcp.resource("supplychain://npm-pypi-hardening")
def get_supply_chain_rules() -> str:
    """Supply chain defense guidelines."""
    return "Always reserve internal package names on public registries, enforce @org scopes, and verify lockfiles in CI."


@mcp.prompt()
def supply_chain_audit_prompt() -> str:
    """Prompt for pre-release dependency confusion auditing."""
    return "Run `audit_manifest_supply_chain` on package.json and requirements.txt to flag unscoped internal names."


if __name__ == "__main__":
    mcp.run()
