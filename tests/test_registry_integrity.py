"""Repository-wide registry, validator, and packaging integrity tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.validate_mcp_servers import validate_all_mcp_servers

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestRegistryIntegrity(unittest.TestCase):
    def test_all_tier2_mcp_servers_valid(self) -> None:
        errors = validate_all_mcp_servers()
        self.assertEqual(errors, [], f"Tier 2 validation errors: {errors}")

    def test_registries_synchronized(self) -> None:
        tier2_reg = json.loads((REPO_ROOT / "skills_registry.json").read_text(encoding="utf-8"))
        docs_tier2 = json.loads((REPO_ROOT / "docs" / "skills_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(tier2_reg["total_skills"], docs_tier2["total_skills"])
        self.assertGreaterEqual(tier2_reg["total_skills"], 120)

        full_reg = json.loads((REPO_ROOT / "docs" / "full_registry.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(full_reg["total_skills"], 530)
        self.assertEqual(full_reg["total_skills"], len(full_reg["skills"]))

    def test_tier1_bundle_valid(self) -> None:
        bundle = json.loads((REPO_ROOT / "claude-native-skills" / "skills_bundle.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(bundle), 405)

    def test_project_mcp_json_valid(self) -> None:
        cfg = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        for slug, entry in cfg["mcpServers"].items():
            target = REPO_ROOT / entry["args"][0]
            self.assertTrue(target.exists(), f".mcp.json points to missing {slug}: {target}")


if __name__ == "__main__":
    unittest.main()
