"""Epic Dependency Grapher MCP Server."""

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
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "EpicDependencyGrapher",
    instructions="Builds Mermaid dependency diagrams and identifies blocking chains across Jira/Linear epics.",
)


@mcp.tool()
def build_epic_dependency_graph(program_name: str, epics_json: str) -> str:
    """Render a Mermaid blocking dependency graph and critical-path chain from epic metadata."""
    try:
        epics: List[Dict[str, Any]] = json.loads(epics_json)
    except json.JSONDecodeError as exc:
        return build_error_response("epic-dependency-grapher", f"Invalid JSON: {exc}")

    tasks = [
        {"id": str(e.get("id", "")), "duration_days": float(e.get("duration_days", 5)), "depends_on": e.get("blocked_by", [])}
        for e in epics
        if e.get("id")
    ]
    edges: List[Tuple[str, str]] = [(str(b), str(t["id"])) for t in tasks for b in t["depends_on"]]
    cpm = critical_path_schedule(tasks) if tasks else {"critical_path": [], "has_cycle": False, "project_duration_days": 0}
    diagram = build_dependency_flowchart(edges, critical_nodes=cpm["critical_path"]) if edges else "flowchart LR\n    NoDependencies[\"No cross-epic blockers\"]"

    return build_tool_response(
        "epic-dependency-grapher",
        f"Mapped {len(tasks)} epics and {len(edges)} dependency edges for '{program_name}'",
        {"program_name": program_name, "mermaid_diagram": diagram, **cpm},
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN"]),
    )


@mcp.resource("epics://graph-legend")
def get_graph_legend() -> str:
    """Mermaid dependency diagram visual conventions."""
    return "Red-highlighted nodes indicate zero-slack critical-path blocking epics."


@mcp.prompt()
def map_cross_team_epics_prompt(program_name: str) -> str:
    """Prompt for generating a cross-team dependency map."""
    return f"Run `build_epic_dependency_graph` for '{program_name}' and call out cycles or longest blocker chains."


if __name__ == "__main__":
    mcp.run()
