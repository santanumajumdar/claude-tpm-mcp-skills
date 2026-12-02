"""Unit tests for upgraded existing Tier 2 TPM MCP servers."""

from __future__ import annotations

import json
import unittest

from tests.helpers import load_skill_server


class TestUpgradedTpmSkills(unittest.TestCase):
    def test_ab_test_calculator(self) -> None:
        mod = load_skill_server("a-b-test-significance-calculator")
        res = json.loads(mod.evaluate_ab_experiment("checkout_btn", 2000, 200, 2000, 290))
        self.assertEqual(res["data"]["decision"], "SHIP_VARIANT")
        sz = json.loads(mod.calculate_required_sample_size(0.10, 0.15))
        self.assertGreater(sz["data"]["per_variant_sample_size"], 1000)

    def test_database_migration_reviewer(self) -> None:
        mod = load_skill_server("database-migration-reviewer")
        res = json.loads(mod.review_sql_migration("001_bad", "CREATE INDEX idx_u ON users(email); DROP TABLE legacy;"))
        self.assertFalse(res["data"]["safe_for_zero_downtime"])
        self.assertGreaterEqual(len(res["data"]["hazards"]), 2)

    def test_security_scanners_and_licenses(self) -> None:
        sec = load_skill_server("secrets-in-code-remediator")
        s_res = json.loads(sec.scan_source_for_secrets("cfg.py", 'TOKEN = "ghp_1234567890abcdef1234567890"'))
        self.assertFalse(s_res["data"]["clean"])

        ssrf = load_skill_server("ssrf-vulnerability-scanner")
        u_res = json.loads(ssrf.scan_code_for_ssrf("fetch.py", 'requests.get("http://169.254.169.254/latest/meta-data")'))
        self.assertFalse(u_res["data"]["clean"])

        lic = load_skill_server("open-source-license-scanner")
        l_res = json.loads(lic.audit_dependency_licenses("web", '[{"name":"foo","license":"AGPL-3.0"}]'))
        self.assertFalse(l_res["data"]["compliant"])

    def test_slo_cost_triage_rca_and_spillover(self) -> None:
        slo = load_skill_server("slo-violation-detector")
        b_res = json.loads(slo.fetch_error_budgets("auth", 99.9, 1_000_000, 1500, 2.0))
        self.assertEqual(b_res["data"]["recommendation"], "INITIATE_FEATURE_FREEZE")

        cost = load_skill_server("cloud-cost-optimizer")
        c_res = json.loads(cost.analyze_aws_costs("us-east-1"))
        self.assertGreater(c_res["data"]["estimated_monthly_savings_usd"], 0)

        triage = load_skill_server("auto-triage-agent")
        t_res = json.loads(triage.triage_bug_report("OAuth 401 outage on login", "Users blocked at login", '[{"id":"BUG-1","title":"OAuth 401 outage on login","description":"blocked"}]'))
        self.assertEqual(t_res["data"]["severity"], "P0")
        self.assertTrue(t_res["data"]["is_likely_duplicate"])

        rca = load_skill_server("root-cause-analyzer")
        r_res = json.loads(rca.analyze_incident_logs("pay", "ERROR pay.py: timeout", '[{"sha":"abc","author":"a","message":"pay timeout","files":["pay.py"]}]'))
        self.assertEqual(r_res["data"]["error_event_count"], 1)

        sp = load_skill_server("sprint-spillover-analyzer")
        sp_res = json.loads(sp.analyze_spillover('[{"ticket_id":"JIRA-9","title":"Big epic","sprints_active":3,"story_points":8}]'))
        self.assertEqual(sp_res["data"]["chronic_spillover_tickets"], ["JIRA-9"])


if __name__ == "__main__":
    unittest.main()
