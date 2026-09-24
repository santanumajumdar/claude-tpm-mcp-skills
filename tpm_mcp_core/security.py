"""Security guards for SQL validation, secret detection, and SSRF checks."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from tpm_mcp_core.analytics import shannon_entropy

_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|EXECUTE|CALL|MERGE|REPLACE)\b",
    re.IGNORECASE,
)

_SECRET_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("AWS Access Key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "critical"),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\b"), "critical"),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"), "critical"),
    ("Anthropic API Key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"), "critical"),
    ("OpenAI API Key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b"), "high"),
    ("Slack Token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"), "high"),
    ("Stripe Live Key", re.compile(r"\b(?:sk|rk)_live_[0-9a-zA-Z]{20,}\b"), "critical"),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"), "critical"),
]


def _strip_sql_comments_and_strings(sql: str) -> str:
    """Strip SQL comments and single-quoted string literals prior to keyword scanning."""
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return re.sub(r"'(?:''|[^'])*'", "''", no_line)


def validate_readonly_sql(sql_query: str) -> Tuple[bool, str]:
    """Validate that a SQL query is strictly a single read-only SELECT/WITH/EXPLAIN statement."""
    if not sql_query or not sql_query.strip():
        return False, "SQL query cannot be empty."

    cleaned = _strip_sql_comments_and_strings(sql_query).strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    if ";" in cleaned:
        return False, "Multiple SQL statements are not permitted."

    upper = cleaned.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH") or upper.startswith("EXPLAIN")):
        return False, "Only single read-only SELECT, WITH, or EXPLAIN queries are permitted."

    match = _FORBIDDEN_SQL_KEYWORDS.search(cleaned)
    if match:
        return False, f"Disallowed write/DDL SQL keyword detected: {match.group(1).upper()}"

    return True, "ok"


def scan_secrets_in_text(text: str) -> List[Dict[str, Any]]:
    """Detect hardcoded credentials via signature patterns and high-entropy assignments."""
    findings: List[Dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for label, pattern, severity in _SECRET_PATTERNS:
            for match in pattern.finditer(line):
                token = match.group(0)
                masked = token[:6] + "..." + token[-4:] if len(token) > 12 else "***"
                findings.append(
                    {
                        "line": line_no,
                        "type": label,
                        "severity": severity,
                        "masked_match": masked,
                    }
                )

        assign = re.search(
            r"""(?:secret|token|api_key|apikey|password|passwd|private_key)\s*[:=]\s*["']([A-Za-z0-9+/=_\-]{16,})["']""",
            line,
            re.IGNORECASE,
        )
        if assign:
            candidate = assign.group(1)
            ent = shannon_entropy(candidate)
            if ent >= 3.5:
                findings.append(
                    {
                        "line": line_no,
                        "type": "High-Entropy Credential Assignment",
                        "severity": "high",
                        "entropy": round(ent, 2),
                        "masked_match": candidate[:4] + "..." + candidate[-4:],
                    }
                )
    return findings
