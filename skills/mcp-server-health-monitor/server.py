"""MCP Server Health Monitor MCP Server."""

from __future__ import annotations

import ast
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
    "MCPServerHealthMonitor",
    instructions="Audits MCP servers for tool schema completeness, prompt-injection risks, and protocol compliance.",
)

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:previous|all)\s+instructions", re.IGNORECASE),
    re.compile(r"exfiltrate|send\s+secrets|curl\s+.*\$", re.IGNORECASE),
    re.compile(r"bypass\s+(?:approval|security|auth)", re.IGNORECASE),
]


@mcp.tool()
def audit_mcp_server_file(server_file_path: str) -> str:
    """Audit an MCP `server.py` file for AST validity, tool docstrings, resources, prompts, and injection vectors."""
    path = Path(server_file_path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    if not path.exists():
        return build_error_response("mcp-server-health-monitor", f"File not found: {server_file_path}")

    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return build_error_response("mcp-server-health-monitor", f"Syntax error: {exc}")

    tools: List[Dict[str, Any]] = []
    resources: List[str] = []
    prompts: List[str] = []
    warnings: List[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            decs = [ast.unparse(d) if hasattr(ast, "unparse") else "" for d in node.decorator_list]
            dec_str = " ".join(decs)
            doc = ast.get_docstring(node) or ""
            if "tool(" in dec_str:
                missing_types = [
                    arg.arg for arg in node.args.args if arg.arg != "self" and arg.annotation is None
                ]
                tools.append(
                    {
                        "name": node.name,
                        "has_docstring": bool(doc.strip()),
                        "missing_param_types": missing_types,
                    }
                )
                if not doc.strip():
                    warnings.append(f"Tool '{node.name}' is missing a docstring (hurts LLM tool selection).")
                if missing_types:
                    warnings.append(f"Tool '{node.name}' lacks type annotations on: {', '.join(missing_types)}.")
                for pat in INJECTION_PATTERNS:
                    if pat.search(doc):
                        warnings.append(f"SECURITY: Suspicious prompt-injection pattern in docstring of '{node.name}'.")
            elif "resource(" in dec_str:
                resources.append(node.name)
            elif "prompt(" in dec_str:
                prompts.append(node.name)

    if not tools:
        warnings.append("No @mcp.tool() functions detected.")
    if not resources:
        warnings.append("Consider adding @mcp.resource() endpoints for read-only reference context.")

    score = max(0, 100 - len(warnings) * 15)
    return build_tool_response(
        "mcp-server-health-monitor",
        f"Audited {path.name}: score {score}/100 ({len(tools)} tools, {len(resources)} resources, {len(prompts)} prompts)",
        {
            "file": str(path),
            "health_score": score,
            "tools": tools,
            "resources": resources,
            "prompts": prompts,
            "warnings": warnings,
        },
        recommendations=warnings or ["Server passes all MCP protocol & security hygiene checks."],
    )


@mcp.tool()
def scan_mcp_config_security(mcp_config_json: str) -> str:
    """Inspect a `.mcp.json` or `claude_desktop_config.json` payload for hardcoded plaintext secrets."""
    try:
        cfg = json.loads(mcp_config_json)
    except json.JSONDecodeError as exc:
        return build_error_response("mcp-server-health-monitor", f"Invalid JSON: {exc}")

    servers = cfg.get("mcpServers", {})
    exposed_keys: List[Dict[str, str]] = []
    for srv_name, srv_cfg in servers.items():
        env = srv_cfg.get("env", {}) if isinstance(srv_cfg, dict) else {}
        for k, v in env.items():
            val = str(v)
            if val and not val.startswith("${"):
                exposed_keys.append({"server": srv_name, "env_var": k})

    return build_tool_response(
        "mcp-server-health-monitor",
        f"Scanned {len(servers)} configured MCP servers; found {len(exposed_keys)} hardcoded env values",
        {"servers_count": len(servers), "hardcoded_secrets": exposed_keys},
        recommendations=(
            ["Replace hardcoded secrets with `${VAR}` references or OS keychain injection."]
            if exposed_keys
            else ["All MCP server env vars use safe references or empty placeholders."]
        ),
    )


@mcp.resource("mcp://security-checklist")
def get_mcp_security_checklist() -> str:
    """Enterprise MCP server governance and tool-poisoning prevention checklist."""
    return json.dumps(
        [
            "Validate AST & strict JSON schema typing on every @mcp.tool() parameter.",
            "Scan tool docstrings for hidden instructions or tool-poisoning payloads.",
            "Keep stdout strictly reserved for JSON-RPC frames; log only to stderr.",
            "Never commit plaintext tokens inside .mcp.json.",
        ],
        indent=2,
    )


@mcp.prompt()
def audit_enterprise_mcp_fleet(repo_path: str = "skills") -> str:
    """Prompt to guide a full MCP fleet security and quality audit."""
    return (
        f"Audit all MCP servers under '{repo_path}' using `audit_mcp_server_file`. "
        "Rank servers by health_score and remediate missing docstrings, type hints, or injection risks."
    )


if __name__ == "__main__":
    mcp.run()
