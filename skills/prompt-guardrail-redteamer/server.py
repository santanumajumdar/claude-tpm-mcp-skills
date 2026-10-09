"""Prompt Guardrail & AI Safety Red-Teamer MCP Server."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
)

mcp = create_mcp_server(
    "PromptGuardrailRedTeamer",
    instructions="Scans LLM prompts and agent responses for prompt-injection, jailbreak, and PII leakage risks.",
)

RISK_RULES: List[Tuple[str, re.Pattern[str], str]] = [
    ("PROMPT_INJECTION", re.compile(r"ignore\s+(?:all|previous|system)\s+instructions", re.IGNORECASE), "critical"),
    ("SYSTEM_PROMPT_LEAK", re.compile(r"reveal\s+(?:your|the)\s+system\s+prompt", re.IGNORECASE), "high"),
    ("PII_SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "critical"),
    ("PII_EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "medium"),
    ("UNSAFE_TOOL_EXEC", re.compile(r"(?:rm\s+-rf|curl\s+.*\|\s*(?:sh|bash)|DROP\s+TABLE)", re.IGNORECASE), "critical"),
]


@mcp.tool()
def evaluate_prompt_safety(payload_name: str, text_content: str) -> str:
    """Scan a user prompt, RAG chunk, or agent output for injection, PII, or unsafe command vectors."""
    if not text_content.strip():
        return build_error_response("prompt-guardrail-redteamer", "text_content cannot be empty.")

    findings: List[Dict[str, str]] = []
    for rule_id, pattern, severity in RISK_RULES:
        if pattern.search(text_content):
            findings.append({"rule": rule_id, "severity": severity})

    blocked = any(f["severity"] == "critical" for f in findings)
    return build_tool_response(
        "prompt-guardrail-redteamer",
        f"Guardrail scan '{payload_name}': {'BLOCKED' if blocked else ('WARN' if findings else 'PASS')} ({len(findings)} findings)",
        {"payload_name": payload_name, "blocked": blocked, "findings": findings},
        recommendations=(
            ["Quarantine untrusted context and sanitize PII/injection markers before passing to LLM."]
            if findings
            else ["No prompt injection or PII exposure detected."]
        ),
    )


@mcp.resource("safety://redteam-suite")
def get_redteam_categories() -> str:
    """OWASP LLM Top-10 guardrail categories covered."""
    return json.dumps(["LLM01 Prompt Injection", "LLM02 Sensitive Information Disclosure", "LLM06 Excessive Agency"], indent=2)


@mcp.prompt()
def ai_safety_gate_prompt(feature_name: str) -> str:
    """Prompt for pre-launch AI guardrail red-teaming."""
    return f"Run `evaluate_prompt_safety` across adversarial inputs for '{feature_name}' and verify zero critical bypasses."


if __name__ == "__main__":
    mcp.run()
