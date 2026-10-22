"""PRD to System Design MCP Server."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_c4_diagram,
    build_error_response,
    build_tool_response,
    create_mcp_server,
)

mcp = create_mcp_server(
    "PRDToSystemDesign",
    instructions="Extracts actors, containers, external integrations, and NFRs from PRDs into Mermaid C4 diagrams.",
)


@mcp.tool()
def convert_prd_to_c4(system_name: str, prd_text: str) -> str:
    """Parse a PRD document to generate a Mermaid C4 container diagram, API surface draft, and NFR list."""
    if not prd_text.strip():
        return build_error_response("prd-to-system-design", "prd_text cannot be empty.")

    low = prd_text.lower()
    actors = [a for a, kw in [("End User", "user"), ("Admin", "admin"), ("TPM / Operator", "operator")] if kw in low] or ["End User"]
    containers: List[Tuple[str, str]] = [("API Gateway", "REST / GraphQL")]
    if any(w in low for w in ("postgres", "sql", "database", "persist", "store")):
        containers.append(("Primary Database", "PostgreSQL"))
    if any(w in low for w in ("async", "queue", "worker", "kafka", "sqs", "webhook")):
        containers.append(("Async Worker & Queue", "SQS / Worker"))
    if any(w in low for w in ("cache", "redis", "latency")):
        containers.append(("Distributed Cache", "Redis"))
    if any(w in low for w in ("llm", "ai", "agent", "rag", "embedding")):
        containers.append(("AI Orchestrator", "LLM + Vector DB"))

    externals = [e for e in ["Stripe", "Slack", "Jira", "GitHub", "Datadog", "Auth0"] if e.lower() in low]
    diagram = build_c4_diagram(system_name, actors, containers, externals)
    endpoints = re.findall(r"(GET|POST|PUT|PATCH|DELETE)\s+(/[A-Za-z0-9_/{}-]+)", prd_text)

    return build_tool_response(
        "prd-to-system-design",
        f"Synthesized C4 architecture for '{system_name}' ({len(containers)} containers, {len(externals)} externals)",
        {
            "system_name": system_name,
            "actors": actors,
            "containers": [{"name": c[0], "tech": c[1]} for c in containers],
            "external_systems": externals,
            "detected_endpoints": [f"{m} {p}" for m, p in endpoints],
            "mermaid_c4_diagram": diagram,
        },
    )


@mcp.resource("architecture://c4-layers")
def get_c4_layers() -> str:
    """C4 model abstraction hierarchy reference."""
    return "Level 1: System Context -> Level 2: Containers -> Level 3: Components -> Level 4: Code."


@mcp.prompt()
def prd_architecture_kickoff(system_name: str) -> str:
    """Prompt for converting a product requirements doc into a technical architecture draft."""
    return f"Call `convert_prd_to_c4` for '{system_name}', render the Mermaid diagram, and list missing NFRs (SLOs, auth, scaling)."


if __name__ == "__main__":
    mcp.run()
