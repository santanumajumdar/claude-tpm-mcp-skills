"""Sprint Retro Summarizer MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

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
    "SprintRetroSummarizer",
    instructions="Clusters team retrospective feedback into Start/Stop/Continue themes with action-item owners.",
)


@mcp.tool()
def summarize_sprint_retro(sprint_name: str, feedback_notes_json: str) -> str:
    """Cluster raw Slack/Miro retro notes into themes, sentiment counts, and concrete action items."""
    try:
        notes: List[str] = json.loads(feedback_notes_json)
    except json.JSONDecodeError as exc:
        return build_error_response("sprint-retro-summarizer", f"Invalid JSON list: {exc}")

    clusters: Dict[str, List[str]] = {"wins_continue": [], "friction_stop": [], "experiments_start": []}
    for note in notes:
        s = str(note).strip()
        low = s.lower()
        if any(w in low for w in ("great", "smooth", "love", "helped", "win", "kudos", "fast")):
            clusters["wins_continue"].append(s)
        elif any(w in low for w in ("try", "should", "automate", "start", "proposal", "experiment")):
            clusters["experiments_start"].append(s)
        else:
            clusters["friction_stop"].append(s)

    actions = [
        {"action": f"Address friction: {item}", "owner": "TPM / EM", "target_sprint": "Next Sprint"}
        for item in clusters["friction_stop"][:5]
    ]
    return build_tool_response(
        "sprint-retro-summarizer",
        f"Retro '{sprint_name}': {len(clusters['wins_continue'])} wins, {len(clusters['friction_stop'])} friction items, {len(actions)} actions",
        {"sprint_name": sprint_name, "clusters": clusters, "action_items": actions},
        missing_env=get_missing_env_vars(["SLACK_BOT_TOKEN"]),
    )


@mcp.resource("retro://formats")
def get_retro_formats() -> str:
    """Supported agile retrospective structures."""
    return json.dumps(["Start / Stop / Continue", "4Ls (Liked, Learned, Lacked, Longed For)", "Sailboat"], indent=2)


@mcp.prompt()
def retro_action_plan_prompt(sprint_name: str) -> str:
    """Prompt for turning retro notes into owned Jira follow-ups."""
    return f"Run `summarize_sprint_retro` for '{sprint_name}' and limit top action items to 3 concrete experiments."


if __name__ == "__main__":
    mcp.run()
