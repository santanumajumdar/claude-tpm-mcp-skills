"""OKR Alignment Checker MCP Server."""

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
    "OKRAlignmentChecker",
    instructions="Maps engineering epics to quarterly Key Results and detects unaligned orphan investments.",
)


@mcp.tool()
def audit_okr_alignment(quarter: str, okrs_json: str, epics_json: str) -> str:
    """Verify every active epic maps to a valid Key Result and compute investment mix by OKR."""
    try:
        okrs: List[Dict[str, Any]] = json.loads(okrs_json)
        epics: List[Dict[str, Any]] = json.loads(epics_json)
    except json.JSONDecodeError as exc:
        return build_error_response("okr-alignment-checker", f"Invalid JSON: {exc}")

    valid_krs = {str(o.get("kr_id")): o for o in okrs if o.get("kr_id")}
    orphans: List[Dict[str, Any]] = []
    points_by_kr: Dict[str, float] = {kid: 0.0 for kid in valid_krs}
    total_points = 0.0

    for ep in epics:
        pts = float(ep.get("story_points", 0.0))
        kr_id = str(ep.get("kr_id", "")).strip()
        total_points += pts
        if kr_id in valid_krs:
            points_by_kr[kr_id] += pts
        else:
            orphans.append({"epic_id": ep.get("epic_id"), "title": ep.get("title"), "story_points": pts})

    orphan_pts = sum(o["story_points"] for o in orphans)
    aligned_pct = round(((total_points - orphan_pts) / total_points) * 100.0, 1) if total_points > 0 else 100.0
    zero_investment_krs = [kid for kid, pts in points_by_kr.items() if pts == 0]

    return build_tool_response(
        "okr-alignment-checker",
        f"{quarter} OKR alignment: {aligned_pct}% aligned ({len(orphans)} orphan epics, {len(zero_investment_krs)} unstaffed KRs)",
        {
            "quarter": quarter,
            "alignment_pct": aligned_pct,
            "orphan_epics": orphans,
            "unstaffed_krs": zero_investment_krs,
            "story_points_by_kr": points_by_kr,
        },
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN"]),
        recommendations=[
            *(["Re-map or pause orphan epics lacking KR linkage."] if orphans else []),
            *(["Assign engineering epics to unstaffed KRs: " + ", ".join(zero_investment_krs)] if zero_investment_krs else []),
        ] or ["100% of engineering epics map cleanly to staffed Key Results."],
    )


@mcp.resource("okr://alignment-policy")
def get_okr_policy() -> str:
    """TPM OKR governance threshold."""
    return "Target >= 85% sprint capacity mapped directly to quarterly KRs; <= 15% untracked KTLO."


@mcp.prompt()
def quarterly_okr_audit_prompt(quarter: str) -> str:
    """Prompt for running a mid-quarter OKR vs Jira alignment review."""
    return f"Run `audit_okr_alignment` for '{quarter}' and highlight orphan epics and unstaffed Key Results."


if __name__ == "__main__":
    mcp.run()
