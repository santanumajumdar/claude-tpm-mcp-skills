#!/usr/bin/env python3
"""Generates unified docs/full_registry.json across all 5 Architecture Tiers."""

from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List


def _clean_markdown_line(text: str) -> str:
    return re.sub(r"[`*]+", "", re.sub(r"\s+", " ", text)).strip()


def get_tier1_skills() -> List[Dict[str, Any]]:
    skills: List[Dict[str, Any]] = []
    base_dir = "claude-native-skills"
    for root, _, files in os.walk(base_dir):
        for file in sorted(files):
            if file.endswith(".md") and file != "README.md":
                name = file.replace(".md", "").replace("-", " ").title()
                role = os.path.basename(root)
                desc = f"A native Claude prompt skill for {role}."
                fpath = os.path.join(root, file)
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read(800)
                    match = re.search(r"\*\*Objective:\*\*\s*(.+)", content)
                    if match:
                        desc = _clean_markdown_line(match.group(1))
                skills.append(
                    {
                        "name": name,
                        "slug": file.replace(".md", ""),
                        "description": desc,
                        "tier": 1,
                        "role": role,
                        "type": "Markdown Prompt",
                        "path": fpath.replace("\\", "/"),
                    }
                )
    return skills


def _inspect_primitives(server_path: str) -> Dict[str, List[str]]:
    res: Dict[str, List[str]] = {"tools": [], "resources": [], "prompts": []}
    try:
        tree = ast.parse(Path(server_path).read_text(encoding="utf-8"))
    except Exception:
        return res
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            decs = " ".join(ast.unparse(d) if hasattr(ast, "unparse") else "" for d in node.decorator_list)
            if "tool(" in decs:
                res["tools"].append(node.name)
            elif "resource(" in decs:
                res["resources"].append(node.name)
            elif "prompt(" in decs:
                res["prompts"].append(node.name)
    return res


def get_tier2_skills() -> List[Dict[str, Any]]:
    skills: List[Dict[str, Any]] = []
    base_dir = "skills"
    for item in sorted(os.listdir(base_dir)):
        if item.startswith("_") or item == "skill-discovery-server":
            continue
        item_path = os.path.join(base_dir, item)
        if os.path.isdir(item_path):
            readme_path = os.path.join(item_path, "README.md")
            server_path = os.path.join(item_path, "server.py")
            desc = "An MCP server for technical program management."
            if os.path.exists(readme_path):
                with open(readme_path, "r", encoding="utf-8") as f:
                    for line in f.read(1200).splitlines():
                        clean = line.strip()
                        if clean and not clean.startswith("#") and not clean.startswith("---"):
                            desc = _clean_markdown_line(clean)
                            break
            prims = _inspect_primitives(server_path) if os.path.exists(server_path) else {"tools": [], "resources": [], "prompts": []}
            skills.append(
                {
                    "name": item.replace("-", " ").title(),
                    "slug": item,
                    "description": desc,
                    "tier": 2,
                    "type": "MCP / Python",
                    "tools": prims["tools"],
                    "resources": prims["resources"],
                    "prompts": prims["prompts"],
                    "path": item_path.replace("\\", "/"),
                }
            )
    return skills


def get_tier3_skills() -> List[Dict[str, Any]]:
    skills: List[Dict[str, Any]] = []
    base_dir = "claude-code-terminal-harnesses"
    for item in sorted(os.listdir(base_dir)):
        if item.endswith(".md") and item != "README.md":
            fpath = os.path.join(base_dir, item)
            desc = "An advanced Claude Code terminal harness."
            with open(fpath, "r", encoding="utf-8") as f:
                match = re.search(r"\*\*Objective:\*\*\s*(.+)", f.read(800))
                if match:
                    desc = _clean_markdown_line(match.group(1))
            skills.append(
                {
                    "name": item.replace(".md", "").replace("-", " ").title(),
                    "slug": item.replace(".md", ""),
                    "description": desc,
                    "tier": 3,
                    "type": "CLI Harness",
                    "path": fpath.replace("\\", "/"),
                }
            )
    return skills


def get_tier4_skills() -> List[Dict[str, Any]]:
    prims = _inspect_primitives("skills/skill-discovery-server/server.py")
    return [
        {
            "name": "Skill Discovery Server",
            "slug": "skill-discovery-server",
            "description": "MCP Meta-Server that searches all 500+ skills across 5 tiers, recommends TPM chains, and generates .mcp.json configs.",
            "tier": 4,
            "type": "MCP Meta-Server",
            "tools": prims["tools"],
            "resources": prims["resources"],
            "prompts": prims["prompts"],
            "path": "skills/skill-discovery-server",
        }
    ]


def get_tier5_skills() -> List[Dict[str, Any]]:
    skills: List[Dict[str, Any]] = []
    base_dir = "swarms"
    if os.path.exists(base_dir):
        for item in sorted(os.listdir(base_dir)):
            item_path = os.path.join(base_dir, item)
            if item.endswith(".py") and not item.startswith("__"):
                name = item.replace(".py", "").replace("-", " ").replace("_", " ").title()
                skills.append(
                    {
                        "name": name,
                        "slug": item.replace(".py", ""),
                        "description": "Autonomous multi-agent swarm orchestrator chaining Tier 2 MCP tools.",
                        "tier": 5,
                        "type": "Multi-Agent Swarm",
                        "path": item_path.replace("\\", "/"),
                    }
                )
    return skills


def main() -> None:
    all_skills: List[Dict[str, Any]] = []
    all_skills.extend(get_tier1_skills())
    all_skills.extend(get_tier2_skills())
    all_skills.extend(get_tier3_skills())
    all_skills.extend(get_tier4_skills())
    all_skills.extend(get_tier5_skills())

    tier_counts: Dict[str, int] = {}
    for s in all_skills:
        k = f"tier_{s['tier']}"
        tier_counts[k] = tier_counts.get(k, 0) + 1

    registry = {
        "total_skills": len(all_skills),
        "tier_counts": tier_counts,
        "skills": all_skills,
    }

    os.makedirs("docs", exist_ok=True)
    with open("docs/full_registry.json", "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)
    print(f"Generated docs/full_registry.json with {len(all_skills)} skills ({tier_counts})")


if __name__ == "__main__":
    main()
