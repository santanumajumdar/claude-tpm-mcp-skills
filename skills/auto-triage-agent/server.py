"""Auto Triage Agent MCP Server."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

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
    "AutoTriageAgent",
    instructions="Deduplicates incoming bug reports via token similarity, assesses severity, and routes to owning squads.",
)

SQUAD_ROUTES = {
    "auth": ("identity-squad", ["oauth", "login", "jwt", "sso", "401", "403", "token"]),
    "payments": ("checkout-payments-squad", ["stripe", "payment", "invoice", "refund", "billing", "card"]),
    "infra": ("platform-sre-squad", ["kubernetes", "timeout", "502", "504", "oom", "redis", "postgres"]),
    "ui": ("frontend-core-squad", ["css", "modal", "safari", "hydration", "button", "render"]),
}


def _tokens(text: str) -> Set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", text.lower()) if t not in {"the", "and", "for", "with", "error"}}


@mcp.tool()
def triage_bug_report(
    title: str,
    description: str,
    existing_tickets_json: str = "[]",
    similarity_threshold: float = 0.45,
) -> str:
    """Deduplicate a bug against existing tickets, assign severity (P0-P3), and route to an engineering squad."""
    if not title.strip():
        return build_error_response("auto-triage-agent", "Bug title cannot be empty.")

    try:
        existing: List[Dict[str, Any]] = json.loads(existing_tickets_json)
    except json.JSONDecodeError as exc:
        return build_error_response("auto-triage-agent", f"Invalid existing_tickets_json: {exc}")

    incoming_tokens = _tokens(f"{title} {description}")
    duplicates: List[Dict[str, Any]] = []
    for ticket in existing:
        cand_tokens = _tokens(f"{ticket.get('title', '')} {ticket.get('description', '')}")
        union = incoming_tokens | cand_tokens
        sim = (len(incoming_tokens & cand_tokens) / float(len(union))) if union else 0.0
        if sim >= similarity_threshold:
            duplicates.append({"ticket_id": ticket.get("id"), "title": ticket.get("title"), "similarity": round(sim, 2)})

    duplicates.sort(key=lambda x: x["similarity"], reverse=True)
    text_low = f"{title} {description}".lower()

    if any(w in text_low for w in ("outage", "data loss", "p0", "down", "security breach", "500")):
        severity = "P0"
    elif any(w in text_low for w in ("crash", "payment", "timeout", "blocked", "regression")):
        severity = "P1"
    elif any(w in text_low for w in ("slow", "intermittent", "ui", "warning")):
        severity = "P2"
    else:
        severity = "P3"

    routed_squad = "core-triage-squad"
    for _, (squad, keywords) in SQUAD_ROUTES.items():
        if any(kw in text_low for kw in keywords):
            routed_squad = squad
            break

    return build_tool_response(
        "auto-triage-agent",
        f"Triaged as {severity} -> {routed_squad} ({len(duplicates)} duplicate candidates)",
        {
            "severity": severity,
            "assigned_squad": routed_squad,
            "is_likely_duplicate": len(duplicates) > 0,
            "duplicate_candidates": duplicates[:5],
        },
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN", "OPENAI_API_KEY"]),
    )


@mcp.resource("triage://routing-table")
def get_routing_table() -> str:
    """Squad ownership routing keywords."""
    return json.dumps({k: v[0] for k, v in SQUAD_ROUTES.items()}, indent=2)


@mcp.prompt()
def batch_triage_prompt() -> str:
    """Prompt to deduplicate and route incoming Jira bugs."""
    return "Run `triage_bug_report` against open backlog tickets, merge duplicates, and notify owning squad Slack channels for P0/P1s."


if __name__ == "__main__":
    mcp.run()
