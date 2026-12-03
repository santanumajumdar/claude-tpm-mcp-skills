"""Tests for PostgreSQL security guard and Tier 4 Skill Discovery Meta-Server."""

from __future__ import annotations

import json
import unittest

from tests.helpers import load_skill_server


class TestPostgresAndDiscovery(unittest.TestCase):
    def test_postgres_blocks_stacked_and_write_sql(self) -> None:
        pg = load_skill_server("postgres-database-server")
        blocked = json.loads(pg.validate_sql_safety("SELECT * FROM users; DROP TABLE users;"))
        self.assertFalse(blocked["data"]["is_safe_readonly"])

        write_query = json.loads(pg.query_database("DELETE FROM users WHERE id=1"))
        self.assertEqual(write_query["status"], "error")

    def test_tier4_skill_discovery_multi_tier(self) -> None:
        sd = load_skill_server("skill-discovery-server")
        search = json.loads(sd.search_catalog("eval regression", tier_filter=2))
        self.assertGreaterEqual(search["data"]["total_matches"], 1)

        cfg = json.loads(sd.get_mcp_config("ai-agent-eval-tracker"))
        self.assertIn("ai-agent-eval-tracker", cfg["data"]["mcp_config"]["mcpServers"])

        wf = json.loads(sd.recommend_tpm_workflow("Prepare a Tier-0 AI launch ORR"))
        self.assertGreaterEqual(len(wf["data"]["recommended_skills"]), 3)

        stats = json.loads(sd.get_registry_stats())
        self.assertGreater(stats["total_registry_skills"], 500)


if __name__ == "__main__":
    unittest.main()
