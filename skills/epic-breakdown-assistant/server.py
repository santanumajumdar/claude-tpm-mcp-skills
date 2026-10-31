"""Epic Breakdown Assistant MCP Server."""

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
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "EpicBreakdownAssistant",
    instructions="Decomposes high-level Epics into INVEST-compliant Jira/Linear stories with Fibonacci points.",
)

SLICE_TEMPLATES = [
    ("Data & Schema Migration", 3, "backend"),
    ("Core API / Service Logic", 5, "backend"),
    ("Auth, Validation & Rate Limiting", 3, "security"),
    ("UI Integration & Accessibility", 5, "frontend"),
    ("Observability, Alerts & E2E Tests", 3, "qa-sre"),
]


@mcp.tool()
def decompose_epic_to_stories(epic_title: str, epic_scope: str, target_sprint_cap_points: int = 8) -> str:
    """Break an Epic into vertical/INVEST-compliant stories capped to fit within single sprints."""
    if not epic_title.strip():
        return build_error_response("epic-breakdown-assistant", "epic_title cannot be empty.")

    stories: List[Dict[str, Any]] = []
    low = epic_scope.lower()
    for idx, (label, pts, layer) in enumerate(SLICE_TEMPLATES, start=1):
        if layer == "frontend" and "api only" in low:
            continue
        stories.append(
            {
                "story_key": f"STORY-{idx}",
                "title": f"[{epic_title}] {label}",
                "layer": layer,
                "story_points": min(pts, target_sprint_cap_points),
                "acceptance_criteria": [
                    f"Unit and integration tests cover {label.lower()}.",
                    "Feature flagged for progressive rollout.",
                ],
            }
        )

    total_pts = sum(s["story_points"] for s in stories)
    return build_tool_response(
        "epic-breakdown-assistant",
        f"Decomposed '{epic_title}' into {len(stories)} INVEST stories ({total_pts} total points)",
        {"epic_title": epic_title, "total_story_points": total_pts, "stories": stories},
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN"]),
    )


@mcp.resource("agile://invest-rubric")
def get_invest_rubric() -> str:
    """INVEST story quality criteria."""
    return json.dumps(["Independent", "Negotiable", "Valuable", "Estimable", "Small (<=8 pts)", "Testable"], indent=2)


@mcp.prompt()
def slice_epic_prompt(epic_title: str) -> str:
    """Prompt for slicing large epics into shippable sprint stories."""
    return f"Call `decompose_epic_to_stories` on '{epic_title}' and ensure every story satisfies `agile://invest-rubric`."


if __name__ == "__main__":
    mcp.run()
