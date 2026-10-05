"""Executive QBR Deck Generator MCP Server."""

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
)

mcp = create_mcp_server(
    "ExecutiveQBRDeckGenerator",
    instructions="Synthesizes OKRs, milestones, KPI deltas, and asks into structured QBR narratives.",
)


@mcp.tool()
def synthesize_qbr_brief(
    org_name: str,
    quarter: str,
    okrs_json: str,
    wins_json: str,
    risks_json: str,
) -> str:
    """Generate an executive QBR slide-by-slide outline and OKR attainment rollup.

    `okrs_json`: list of `{"kr": "...", "target": 100, "actual": 85}`.
    """
    try:
        okrs: List[Dict[str, Any]] = json.loads(okrs_json)
        wins: List[str] = json.loads(wins_json)
        risks: List[str] = json.loads(risks_json)
    except json.JSONDecodeError as exc:
        return build_error_response("executive-qbr-deck-generator", f"Invalid JSON: {exc}")

    attainments: List[float] = []
    for kr in okrs:
        target = float(kr.get("target", 100)) or 1.0
        actual = float(kr.get("actual", 0))
        attainments.append(min(120.0, (actual / target) * 100.0))

    avg_attainment = round(sum(attainments) / len(attainments), 1) if attainments else 0.0
    health = "ON_TRACK" if avg_attainment >= 80.0 else ("AT_RISK" if avg_attainment >= 60.0 else "OFF_TRACK")

    slides = [
        {"slide": 1, "title": f"{org_name} — {quarter} QBR Executive Summary", "bullets": [f"Overall OKR Attainment: {avg_attainment}% ({health})"]},
        {"slide": 2, "title": "Key Shipped Milestones & Business Impact", "bullets": wins[:5]},
        {"slide": 3, "title": "OKR Scorecard & Variance Analysis", "bullets": [f"{k.get('kr')}: {k.get('actual')}/{k.get('target')}" for k in okrs]},
        {"slide": 4, "title": "Top Program Risks & Executive Asks", "bullets": risks[:5]},
    ]

    return build_tool_response(
        "executive-qbr-deck-generator",
        f"{org_name} {quarter} QBR: {avg_attainment}% OKR attainment ({health})",
        {"org_name": org_name, "quarter": quarter, "avg_okr_attainment_pct": avg_attainment, "health": health, "slides": slides},
    )


@mcp.resource("qbr://executive-structure")
def get_qbr_structure() -> str:
    """FAANG-style 6-slide QBR narrative template."""
    return "1. Exec Summary -> 2. Customer/Business Wins -> 3. OKR Scorecard -> 4. Reliability/DORA -> 5. Top Risks & Asks -> 6. Next-Quarter Bets"


@mcp.prompt()
def draft_vp_qbr_narrative(org_name: str, quarter: str) -> str:
    """Prompt to draft a concise VP-level QBR readout."""
    return f"Call `synthesize_qbr_brief` for {org_name} ({quarter}) and turn the slides into a crisp 1-page narrative."


if __name__ == "__main__":
    mcp.run()
