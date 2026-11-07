"""Secrets in Code Remediator MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
    get_missing_env_vars,
    scan_secrets_in_text,
)

mcp = create_mcp_server(
    "SecretsInCodeRemediator",
    instructions="Detects leaked API keys, tokens, and high-entropy credentials in source files and generates rotation steps.",
)


@mcp.tool()
def scan_source_for_secrets(file_path_label: str, source_content: str) -> str:
    """Scan code or config text for leaked AWS/GitHub/Anthropic/OpenAI/Stripe/Slack keys and high-entropy tokens."""
    if not source_content.strip():
        return build_error_response("secrets-in-code-remediator", "source_content cannot be empty.")

    findings = scan_secrets_in_text(source_content)
    return build_tool_response(
        "secrets-in-code-remediator",
        f"Scanned '{file_path_label}': {len(findings)} potential secret(s) detected",
        {"file": file_path_label, "clean": len(findings) == 0, "findings": findings},
        missing_env=get_missing_env_vars(["GITHUB_TOKEN"]),
        recommendations=(
            ["1. Revoke/rotate exposed credentials immediately. 2. Move secrets to KMS/Vault env vars. 3. Scrub git history if committed."]
            if findings
            else ["No hardcoded secrets or high-entropy credential leaks detected."]
        ),
    )


@mcp.resource("security://rotation-playbook")
def get_rotation_playbook() -> str:
    """Incident playbook when a secret leaks into git."""
    return json.dumps(["1. Revoke key at provider", "2. Audit access logs", "3. Replace with env var", "4. Rewrite git history with git-filter-repo"], indent=2)


@mcp.prompt()
def secret_leak_response_prompt(file_path_label: str) -> str:
    """Prompt for triaging and remediating a leaked credential."""
    return f"Run `scan_source_for_secrets` on '{file_path_label}' and provide immediate rotation + cleanup instructions."


if __name__ == "__main__":
    mcp.run()
