"""Tier 4: Agent-First Skill Discovery MCP Meta-Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
)

mcp = create_mcp_server(
    "SkillDiscoveryServer",
    instructions="Discovers and hot-loads skills across all 5 tiers (Native Prompts, MCP Servers, CLI Harnesses, Meta-Server, Swarms).",
)

BUNDLE_PATH = REPO_ROOT / "claude-native-skills" / "skills_bundle.json"
FULL_REGISTRY_PATH = REPO_ROOT / "docs" / "full_registry.json"


def _load_bundle() -> List[Dict[str, Any]]:
    if not BUNDLE_PATH.exists():
        return []
    return json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))


def _load_full_registry() -> List[Dict[str, Any]]:
    if not FULL_REGISTRY_PATH.exists():
        return []
    data = json.loads(FULL_REGISTRY_PATH.read_text(encoding="utf-8"))
    return data.get("skills", []) if isinstance(data, dict) else []


@mcp.tool()
def search_catalog(
    query: str,
    role_filter: Optional[str] = None,
    tier_filter: Optional[int] = None,
    limit: int = 5,
) -> str:
    """Search across all 500+ skills (Tier 1 prompts, Tier 2 MCP servers, Tier 3 harnesses, Tier 5 swarms)."""
    query_terms = [t for t in query.lower().split() if t]
    if not query_terms:
        return build_error_response("skill-discovery-server", "Search query cannot be empty.")

    scored: List[Tuple[int, Dict[str, Any]]] = []
    registry_items = _load_full_registry()

    if registry_items and not role_filter:
        for item in registry_items:
            if tier_filter and item.get("tier") != tier_filter:
                continue
            haystack = f"{item.get('name', '')} {item.get('description', '')} {item.get('path', '')}".lower()
            score = sum(2 if term in str(item.get("name", "")).lower() else (1 if term in haystack else 0) for term in query_terms)
            if score > 0:
                scored.append((score, item))
    else:
        for skill in _load_bundle():
            if role_filter and skill.get("role_category") != role_filter:
                continue
            sid = str(skill.get("skill_id", ""))
            content = str(skill.get("prompt_content", ""))
            haystack = f"{sid} {content[:1200]}".lower()
            score = sum(2 if term in sid.lower() else (1 if term in haystack else 0) for term in query_terms)
            if score > 0:
                scored.append(
                    (
                        score,
                        {
                            "name": sid,
                            "tier": 1,
                            "role_category": skill.get("role_category"),
                            "type": "Markdown Prompt",
                            "path": f"claude-native-skills/{skill.get('role_category')}/{sid}.md",
                            "prompt_preview": content[:600],
                        },
                    )
                )

    scored.sort(key=lambda x: x[0], reverse=True)
    top = [entry for _, entry in scored[: max(1, min(20, limit))]]
    return build_tool_response(
        "skill-discovery-server",
        f"Found {len(scored)} matches for '{query}'; returning top {len(top)}",
        {"query": query, "total_matches": len(scored), "results": top},
    )


@mcp.tool()
def get_mcp_config(skill_slug: str) -> str:
    """Return ready-to-paste `.mcp.json` / `claude_desktop_config.json` snippet for a Tier 2 MCP skill."""
    skill_dir = REPO_ROOT / "skills" / skill_slug
    server_file = skill_dir / "server.py"
    if not server_file.exists():
        return build_error_response("skill-discovery-server", f"MCP server '{skill_slug}' not found under skills/.")

    config = {
        "mcpServers": {
            skill_slug: {
                "command": "python3",
                "args": [str(server_file)],
            }
        }
    }
    return build_tool_response(
        "skill-discovery-server",
        f"Generated MCP client config for '{skill_slug}'",
        {"skill": skill_slug, "mcp_config": config},
    )


@mcp.tool()
def recommend_tpm_workflow(scenario: str) -> str:
    """Recommend a multi-skill TPM execution chain (Tier 1 + Tier 2 + Tier 3) for a given engineering scenario."""
    low = scenario.lower()
    if any(w in low for w in ("outage", "sev", "incident", "down", "pager")):
        chain = ["root-cause-analyzer", "incident-timeline-extractor", "incident-postmortem-generator", "Santanu-Sev1-Incident-Commander"]
    elif any(w in low for w in ("launch", "release", "ga", "orr", "go/no-go")):
        chain = ["launch-readiness-gatekeeper", "release-confidence-scorer", "api-breaking-change-detector", "Santanu-Launch-Readiness-ORR"]
    elif any(w in low for w in ("ai", "llm", "eval", "agent", "token", "cost")):
        chain = ["ai-agent-eval-tracker", "llm-token-budget-governor", "prompt-guardrail-redteamer", "ai-compliance-eu-ai-act-auditor"]
    else:
        chain = ["program-raid-log-manager", "cross-org-dependency-resolver", "capacity-monte-carlo-forecaster", "executive-qbr-deck-generator"]

    return build_tool_response(
        "skill-discovery-server",
        f"Recommended {len(chain)}-step TPM skill pipeline for scenario",
        {"scenario": scenario, "recommended_skills": chain},
    )


@mcp.resource("registry://stats")
def get_registry_stats() -> str:
    """Return live skill counts grouped by Architecture Tier."""
    items = _load_full_registry()
    by_tier: Dict[str, int] = {}
    for item in items:
        key = f"tier_{item.get('tier', 'unknown')}"
        by_tier[key] = by_tier.get(key, 0) + 1
    return json.dumps({"total_registry_skills": len(items), "by_tier": by_tier}, indent=2)


@mcp.prompt()
def tpm_copilot(objective: str) -> str:
    """Meta-prompt that discovers and chains the right TPM skills before answering."""
    return (
        f"Objective: {objective}\n"
        "1. Call `recommend_tpm_workflow` or `search_catalog` to discover the best MCP tools.\n"
        "2. Inspect `registry://stats` if scope covers multiple tiers.\n"
        "3. Execute an evidence-backed, MECE Technical Program Manager plan."
    )


if __name__ == "__main__":
    mcp.run()
