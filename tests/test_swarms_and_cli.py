"""Integration tests for Tier 5 multi-agent swarms and Phase 3 MCP CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.mcp_cli import generate_mcp_config, inspect_server_primitives, list_tier2_skills, run_doctor
from swarms.incident_command_swarm import run_incident_command_swarm
from swarms.saas_factory_swarm import run_saas_factory_swarm


class TestSwarmsAndCli(unittest.TestCase):
    def test_mcp_cli_helpers(self) -> None:
        skills = list_tier2_skills()
        self.assertGreaterEqual(len(skills), 120)

        prims = inspect_server_primitives(Path("skills/ai-agent-eval-tracker/server.py"))
        self.assertIn("evaluate_eval_suite", prims["tools"])
        self.assertIn("get_eval_gate_policy", prims["resources"])

        cfg = generate_mcp_config(["ai-agent-eval-tracker", "launch-readiness-gatekeeper"])
        self.assertEqual(len(cfg["mcpServers"]), 2)

        doc = run_doctor()
        self.assertTrue(doc["tpm_mcp_core_importable"])
        self.assertGreaterEqual(doc["tier2_mcp_servers"], 120)

    def test_saas_factory_swarm_writes_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "artifacts"
            res = run_saas_factory_swarm("AI FinOps Portal", output_dir=out)
            self.assertIn("2_tpm_backlog", res["stages"])
            self.assertTrue((out / "swarm_output.json").exists())
            self.assertTrue((out / "architecture.mmd").exists())
            loaded = json.loads((out / "swarm_output.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["objective"], "AI FinOps Portal")

    def test_incident_command_swarm(self) -> None:
        res = run_incident_command_swarm(
            "INC-99",
            "billing-api",
            "500 internal error spike",
            "ERROR billing.py: stripe timeout",
            [{"sha": "deadbeef", "author": "sre", "message": "billing retry change", "files": ["billing.py"]}],
        )
        self.assertEqual(res["triage"]["severity"], "P0")
        self.assertIn("Blameless Postmortem: INC-99", res["coe"]["markdown"])


if __name__ == "__main__":
    unittest.main()
