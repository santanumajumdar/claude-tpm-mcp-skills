"""Test helpers for dynamically loading Tier 2 MCP skill server modules."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def load_skill_server(skill_slug: str) -> Any:
    """Import `skills/<skill_slug>/server.py` cleanly as a module."""
    server_path = REPO_ROOT / "skills" / skill_slug / "server.py"
    if not server_path.exists():
        raise FileNotFoundError(f"Missing server.py for skill '{skill_slug}'")
    mod_name = f"test_skill_{skill_slug.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, server_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {server_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
