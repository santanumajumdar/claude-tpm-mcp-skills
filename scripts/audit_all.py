#!/usr/bin/env python3
"""Full 5-tier repository syntax, markdown, and structural audit."""

from __future__ import annotations

import glob
import os
import py_compile
import re
import sys
from typing import List, Tuple


def check_python(dir_path: str) -> Tuple[int, List[str]]:
    broken: List[str] = []
    py_files = glob.glob(os.path.join(dir_path, "**", "*.py"), recursive=True)
    for pf in py_files:
        try:
            py_compile.compile(pf, doraise=True)
        except Exception as exc:
            broken.append(f"Syntax error in {pf}: {exc}")
    return len(py_files), broken


def check_markdown(dir_path: str) -> Tuple[int, List[str]]:
    broken: List[str] = []
    md_files = glob.glob(os.path.join(dir_path, "**", "*.md"), recursive=True)
    for md in md_files:
        with open(md, "r", encoding="utf-8") as f:
            content = f.read()
            if re.search(r"\[[^\]]+\]\([^\)]+$", content):
                broken.append(f"Malformed link in {md}")
    return len(md_files), broken


def main() -> int:
    total_broken: List[str] = []

    print("--- AUDITING CORE SDK (tpm_mcp_core) ---")
    c_count, c_broken = check_python("tpm_mcp_core")
    print(f"Checked {c_count} core python files. Broken: {len(c_broken)}")
    total_broken.extend(c_broken)

    print("\n--- AUDITING TIER 1 (Native Skills) ---")
    md_count, md_broken = check_markdown("claude-native-skills")
    print(f"Checked {md_count} markdown skills. Broken: {len(md_broken)}")
    total_broken.extend(md_broken)

    print("\n--- AUDITING TIER 2 & TIER 4 (MCP Servers) ---")
    py2_count, py2_broken = check_python("skills")
    print(f"Checked {py2_count} python files. Broken: {len(py2_broken)}")
    total_broken.extend(py2_broken)

    print("\n--- AUDITING TIER 3 (Harnesses) ---")
    md3_count, md3_broken = check_markdown("claude-code-terminal-harnesses")
    print(f"Checked {md3_count} harness markdown files. Broken: {len(md3_broken)}")
    total_broken.extend(md3_broken)

    print("\n--- AUDITING TIER 5 (Swarms) ---")
    py5_count, py5_broken = check_python("swarms")
    print(f"Checked {py5_count} swarm python files. Broken: {len(py5_broken)}")
    total_broken.extend(py5_broken)

    print("\n--- AUDITING SCRIPTS & TESTS ---")
    s_count, s_broken = check_python("scripts")
    t_count, t_broken = check_python("tests")
    print(f"Checked {s_count} script files and {t_count} test files. Broken: {len(s_broken) + len(t_broken)}")
    total_broken.extend(s_broken)
    total_broken.extend(t_broken)

    for err in total_broken:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1 if total_broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
