"""Cross-Org Dependency Resolver MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_dependency_flowchart,
    build_error_response,
    build_tool_response,
    create_mcp_server,
    critical_path_schedule,
)

mcp = create_mcp_server(
    "CrossOrgDependencyResolver",
    instructions="Resolves cross-team dependency DAGs using Critical Path Method (CPM) and Mermaid visualization.",
)


@mcp.tool()
def analyze_program_critical_path(program_name: str, tasks_json: str) -> str:
    """Calculate critical path, task slack, circular dependencies, and Mermaid graph.

    `tasks_json` expects a JSON array of objects with: `id`, `duration_days`, and `depends_on` (list[str]).
    """
    try:
        tasks: List[Dict[str, Any]] = json.loads(tasks_json)
    except json.JSONDecodeError as exc:
        return build_error_response("cross-org-dependency-resolver", f"Invalid JSON: {exc}")

    if not tasks:
        return build_error_response("cross-org-dependency-resolver", "Task list cannot be empty.")

    cpm = critical_path_schedule(tasks)
    edges: List[Tuple[str, str]] = []
    for t in tasks:
        tid = str(t["id"])
        for dep in t.get("depends_on", []):
            edges.append((str(dep), tid))

    mermaid = build_dependency_flowchart(edges, critical_nodes=cpm["critical_path"]) if edges else ""
    if cpm["has_cycle"]:
        return build_tool_response(
            "cross-org-dependency-resolver",
            f"CYCLE DETECTED in '{program_name}' involving {len(cpm['cycle_nodes'])} workstreams",
            {"program_name": program_name, **cpm, "mermaid_diagram": mermaid},
            recommendations=[f"Break circular dependency between: {', '.join(cpm['cycle_nodes'])}."],
        )

    return build_tool_response(
        "cross-org-dependency-resolver",
        f"Program '{program_name}' critical path is {cpm['project_duration_days']} days ({len(cpm['critical_path'])} zero-slack tasks)",
        {"program_name": program_name, **cpm, "mermaid_diagram": mermaid},
        recommendations=[
            f"Focus TPM de-risking on zero-slack critical path: {' -> '.join(cpm['critical_path'])}.",
        ],
    )


@mcp.resource("cpm://methodology")
def get_cpm_methodology() -> str:
    """Reference guide on Critical Path Method (CPM) slack & cycle detection."""
    return "Critical tasks have 0 days of float/slack. Any delay on a critical task shifts the program launch date 1:1."


@mcp.prompt()
def program_unblock_plan(program_name: str) -> str:
    """Prompt to generate a critical-path unblocking plan."""
    return (
        f"Run `analyze_program_critical_path` for '{program_name}'. "
        "Include the Mermaid diagram and propose parallelization for the longest zero-slack chain."
    )


if __name__ == "__main__":
    mcp.run()
