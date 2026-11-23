#!/usr/bin/env python3
"""Validates structural, AST, and packaging integrity of all Tier 2 MCP servers."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"
REQUIRED_FILES = ("__init__.py", "README.md", "prompt.md", "requirements.txt", "server.py")


def validate_all_mcp_servers() -> List[str]:
    """Return a list of validation error strings across all Tier 2 skill directories."""
    errors: List[str] = []
    if not SKILLS_DIR.exists():
        return [f"Missing skills directory: {SKILLS_DIR}"]

    skill_dirs = sorted(d for d in SKILLS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_"))
    for skill_dir in skill_dirs:
        for req in REQUIRED_FILES:
            fpath = skill_dir / req
            if not fpath.exists():
                errors.append(f"[{skill_dir.name}] Missing required file: {req}")
                continue
            if req in ("README.md", "prompt.md", "requirements.txt"):
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                if "\\n" in txt:
                    errors.append(f"[{skill_dir.name}] Escaped literal \\n found in {req}")

        server_py = skill_dir / "server.py"
        if server_py.exists():
            src = server_py.read_text(encoding="utf-8")
            try:
                tree = ast.parse(src)
            except SyntaxError as exc:
                errors.append(f"[{skill_dir.name}] SyntaxError in server.py: {exc}")
                continue

            has_tool = False
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    decs = " ".join(ast.unparse(d) if hasattr(ast, "unparse") else "" for d in node.decorator_list)
                    if "tool(" in decs:
                        has_tool = True
            if not has_tool:
                errors.append(f"[{skill_dir.name}] server.py defines zero @mcp.tool() functions")

    return errors


def main() -> int:
    errors = validate_all_mcp_servers()
    total = len([d for d in SKILLS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_")])
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Failed Tier 2 validation with {len(errors)} errors across {total} servers.", file=sys.stderr)
        return 1
    print(f"All {total} Tier 2 MCP servers passed structural and AST validation!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
