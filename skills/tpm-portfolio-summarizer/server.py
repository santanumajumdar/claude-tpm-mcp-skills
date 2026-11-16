"""TPM Portfolio Summarizer MCP Server."""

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
    "TPMPortfolioSummarizer",
    instructions="Aggregates cross-program RAG statuses, schedule slippage, and blockers into a VP portfolio dashboard.",
)


@mcp.tool()
def summarize_program_portfolio(portfolio_name: str, programs_json: str) -> str:
    """Roll up status across multiple initiatives into overall RAG health, slippage count, and executive asks.

    Expects JSON list of `{"name": "...", "rag": "GREEN|AMBER|RED", "completion_pct": 75, "days_slipped": 0, "blocker": "..."}`.
    """
    try:
        programs: List[Dict[str, Any]] = json.loads(programs_json)
    except json.JSONDecodeError as exc:
        return build_error_response("tpm-portfolio-summarizer", f"Invalid JSON: {exc}")
    if not programs:
        return build_error_response("tpm-portfolio-summarizer", "programs_json cannot be empty.")

    counts = {"GREEN": 0, "AMBER": 0, "RED": 0}
    escalations: List[Dict[str, Any]] = []
    total_comp = 0.0

    for p in programs:
        rag = str(p.get("rag", "GREEN")).upper()
        if rag not in counts:
            rag = "AMBER"
        counts[rag] += 1
        total_comp += float(p.get("completion_pct", 0.0))
        if rag in {"RED", "AMBER"} or int(p.get("days_slipped", 0)) > 7:
            escalations.append(p)

    overall = "RED" if counts["RED"] > 0 else ("AMBER" if counts["AMBER"] > 0 else "GREEN")
    avg_comp = round(total_comp / len(programs), 1)

    return build_tool_response(
        "tpm-portfolio-summarizer",
        f"Portfolio '{portfolio_name}': {overall} ({counts['GREEN']}G / {counts['AMBER']}A / {counts['RED']}R, {avg_comp}% avg completion)",
        {
            "portfolio_name": portfolio_name,
            "overall_rag": overall,
            "rag_breakdown": counts,
            "avg_completion_pct": avg_comp,
            "programs_needing_attention": escalations,
        },
        missing_env=get_missing_env_vars(["JIRA_API_TOKEN", "GITHUB_TOKEN"]),
    )


@mcp.resource("portfolio://rag-definitions")
def get_rag_definitions() -> str:
    """Standard executive RAG status definitions."""
    return json.dumps({"GREEN": "On schedule & scope", "AMBER": "Mitigable risk or <=1 sprint slip", "RED": "Missed commit or unmitigated P0 blocker"}, indent=2)


@mcp.prompt()
def weekly_exec_rollup_prompt(portfolio_name: str) -> str:
    """Prompt for drafting a weekly VP engineering portfolio readout."""
    return f"Run `summarize_program_portfolio` for '{portfolio_name}' and draft a 5-bullet BLUF executive email."


if __name__ == "__main__":
    mcp.run()
