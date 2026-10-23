"""Release Notes Intelligence MCP Server."""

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
    "ReleaseNotesIntelligence",
    instructions="Classifies conventional commits and PRs into tailored Engineering, Customer, and Executive release notes.",
)


@mcp.tool()
def synthesize_release_notes(version: str, pr_titles_json: str) -> str:
    """Categorize PR titles/commits into Features, Fixes, Breaking Changes, and Audience Summaries."""
    try:
        items: List[str] = json.loads(pr_titles_json)
    except json.JSONDecodeError as exc:
        return build_error_response("release-notes-intelligence", f"Invalid JSON list: {exc}")

    buckets: Dict[str, List[str]] = {"breaking": [], "features": [], "fixes": [], "chore_perf": []}
    for raw in items:
        s = str(raw).strip()
        low = s.lower()
        if "breaking" in low or "!:" in low:
            buckets["breaking"].append(s)
        elif low.startswith(("feat", "add", "launch", "new")):
            buckets["features"].append(s)
        elif low.startswith(("fix", "bug", "hotfix", "patch")):
            buckets["fixes"].append(s)
        else:
            buckets["chore_perf"].append(s)

    exec_summary = (
        f"Release {version} ships {len(buckets['features'])} new capabilities, "
        f"{len(buckets['fixes'])} stability fixes, and {len(buckets['breaking'])} breaking changes."
    )
    return build_tool_response(
        "release-notes-intelligence",
        exec_summary,
        {"version": version, "executive_summary": exec_summary, "categorized_changes": buckets},
        missing_env=get_missing_env_vars(["GITHUB_TOKEN"]),
    )


@mcp.resource("release://conventional-commits")
def get_conventional_commit_spec() -> str:
    """Supported commit prefix classification rules."""
    return json.dumps({"feat": "Features", "fix": "Bug Fixes", "perf": "Performance", "!:": "Breaking Changes"}, indent=2)


@mcp.prompt()
def draft_multi_audience_release_notes(version: str) -> str:
    """Prompt for generating customer-facing and engineering release changelogs."""
    return f"Run `synthesize_release_notes` for {version} and produce both an executive summary and a customer changelog."


if __name__ == "__main__":
    mcp.run()
