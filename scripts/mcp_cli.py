#!/usr/bin/env python3
"""Interactive and scriptable CLI wizard for Claude TPM MCP Skills."""

from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"
FULL_REGISTRY = REPO_ROOT / "docs" / "full_registry.json"


def list_tier2_skills() -> List[Dict[str, Any]]:
    """Return metadata for all Tier 2 MCP server directories."""
    items: List[Dict[str, Any]] = []
    if not SKILLS_DIR.exists():
        return items
    for d in sorted(SKILLS_DIR.iterdir()):
        if not d.is_dir() or d.name.startswith("_"):
            continue
        server_py = d / "server.py"
        if not server_py.exists():
            continue
        readme = d / "README.md"
        desc = ""
        if readme.exists():
            for line in readme.read_text(encoding="utf-8", errors="ignore").splitlines():
                clean = line.strip()
                if clean and not clean.startswith("#") and not clean.startswith("---"):
                    desc = clean
                    break
        items.append({"slug": d.name, "path": str(d), "server": str(server_py), "description": desc})
    return items


def inspect_server_primitives(server_path: Path) -> Dict[str, List[str]]:
    """Inspect @mcp.tool(), @mcp.resource(), and @mcp.prompt() definitions via AST."""
    tree = ast.parse(server_path.read_text(encoding="utf-8"))
    primitives: Dict[str, List[str]] = {"tools": [], "resources": [], "prompts": []}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            decs = " ".join(ast.unparse(d) if hasattr(ast, "unparse") else "" for d in node.decorator_list)
            if "tool(" in decs:
                primitives["tools"].append(node.name)
            elif "resource(" in decs:
                primitives["resources"].append(node.name)
            elif "prompt(" in decs:
                primitives["prompts"].append(node.name)
    return primitives


def generate_mcp_config(skill_slugs: List[str], python_bin: str = "python3") -> Dict[str, Any]:
    """Generate a `.mcp.json` / `claude_desktop_config.json` payload for chosen skills."""
    servers: Dict[str, Any] = {}
    for slug in skill_slugs:
        server_py = SKILLS_DIR / slug / "server.py"
        if not server_py.exists():
            raise FileNotFoundError(f"Skill '{slug}' does not exist under skills/.")
        servers[slug] = {"command": python_bin, "args": [str(server_py)]}
    return {"mcpServers": servers}


def run_doctor() -> Dict[str, Any]:
    """Check Python version, optional MCP dependency, core SDK, and skill count."""
    mcp_installed = True
    try:
        __import__("mcp")
    except ImportError:
        mcp_installed = False

    core_ok = True
    try:
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        __import__("tpm_mcp_core")
    except ImportError:
        core_ok = False

    return {
        "python_version": sys.version.split()[0],
        "mcp_package_installed": mcp_installed,
        "tpm_mcp_core_importable": core_ok,
        "tier2_mcp_servers": len(list_tier2_skills()),
        "full_registry_present": FULL_REGISTRY.exists(),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Claude TPM MCP Skills CLI Wizard")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("list", help="List all Tier 2 MCP servers")

    p_search = sub.add_parser("search", help="Search skills across all tiers")
    p_search.add_argument("query", help="Search keyword")
    p_search.add_argument("--tier", type=int, default=0, help="Filter by tier (1-5)")

    p_inspect = sub.add_parser("inspect", help="Inspect tools/resources/prompts of a Tier 2 skill")
    p_inspect.add_argument("slug", help="Skill directory name (e.g. ai-agent-eval-tracker)")

    p_cfg = sub.add_parser("config", help="Generate .mcp.json snippet for one or more skills")
    p_cfg.add_argument("slugs", nargs="+", help="One or more skill slugs")
    p_cfg.add_argument("--python", default=sys.executable, help="Python executable path")

    p_run = sub.add_parser("run", help="Launch an MCP server over stdio")
    p_run.add_argument("slug", help="Skill directory name")

    sub.add_parser("doctor", help="Check environment health and MCP readiness")

    args = parser.parse_args(argv)

    if args.command == "list":
        for item in list_tier2_skills():
            print(f"{item['slug']:38s} | {item['description'][:72]}")
        return 0

    if args.command == "search":
        q = args.query.lower()
        if FULL_REGISTRY.exists():
            data = json.loads(FULL_REGISTRY.read_text(encoding="utf-8")).get("skills", [])
            matches = [
                s for s in data
                if (args.tier == 0 or s.get("tier") == args.tier)
                and (q in str(s.get("name", "")).lower() or q in str(s.get("description", "")).lower())
            ]
        else:
            matches = [s for s in list_tier2_skills() if q in s["slug"] or q in s["description"].lower()]
        print(json.dumps(matches[:20], indent=2))
        return 0

    if args.command == "inspect":
        sp = SKILLS_DIR / args.slug / "server.py"
        if not sp.exists():
            print(f"Error: Skill '{args.slug}' not found.", file=sys.stderr)
            return 1
        print(json.dumps({"slug": args.slug, **inspect_server_primitives(sp)}, indent=2))
        return 0

    if args.command == "config":
        try:
            cfg = generate_mcp_config(args.slugs, python_bin=args.python)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(cfg, indent=2))
        return 0

    if args.command == "run":
        sp = SKILLS_DIR / args.slug / "server.py"
        if not sp.exists():
            print(f"Error: Skill '{args.slug}' not found.", file=sys.stderr)
            return 1
        return subprocess.call([sys.executable, str(sp)], env={**os.environ, "PYTHONPATH": str(REPO_ROOT)})

    if args.command == "doctor":
        print(json.dumps(run_doctor(), indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
