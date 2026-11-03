"""Feature Flag Manager MCP Server."""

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
    "FeatureFlagManager",
    instructions="Detects stale LaunchDarkly/Split feature flags rolled out to 100% and generates cleanup PR checklists.",
)


@mcp.tool()
def audit_stale_feature_flags(
    project_key: str,
    flags_json: str,
    stale_threshold_days: int = 45,
) -> str:
    """Identify temporary feature flags eligible for dead-code removal based on age and 100% rollout status."""
    try:
        flags: List[Dict[str, Any]] = json.loads(flags_json)
    except json.JSONDecodeError as exc:
        return build_error_response("feature-flag-manager", f"Invalid flags_json: {exc}")

    cleanup_candidates: List[Dict[str, Any]] = []
    for flag in flags:
        if flag.get("permanent", False):
            continue
        age = int(flag.get("days_since_modified", 0))
        rollout = float(flag.get("prod_rollout_pct", 0.0))
        if age >= stale_threshold_days and rollout in {0.0, 100.0}:
            cleanup_candidates.append(
                {
                    "flag_key": flag.get("key", ""),
                    "age_days": age,
                    "prod_rollout_pct": rollout,
                    "winning_branch": "ON" if rollout == 100.0 else "OFF",
                    "owner": flag.get("owner", "unassigned"),
                }
            )

    return build_tool_response(
        "feature-flag-manager",
        f"Project '{project_key}': {len(cleanup_candidates)}/{len(flags)} flags eligible for cleanup",
        {"project_key": project_key, "cleanup_candidates": cleanup_candidates},
        missing_env=get_missing_env_vars(["LAUNCHDARKLY_API_KEY", "JIRA_API_TOKEN"]),
        recommendations=[f"Open cleanup Jira tickets to inline winning branch for {len(cleanup_candidates)} stale flags."] if cleanup_candidates else ["No stale temporary flags detected."],
    )


@mcp.resource("flags://hygiene-policy")
def get_flag_policy() -> str:
    """Release flag lifecycle rules."""
    return "Temporary release flags must be removed within 45 days of reaching 100% GA rollout; mark kill-switches permanent=true."


@mcp.prompt()
def flag_cleanup_sprint_prompt(project_key: str) -> str:
    """Prompt to organize a feature-flag tech debt sweep."""
    return f"Run `audit_stale_feature_flags` for '{project_key}' and group cleanup tickets by code owner."


if __name__ == "__main__":
    mcp.run()
