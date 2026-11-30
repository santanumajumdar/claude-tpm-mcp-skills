"""Unit tests for tpm_mcp_core shared SDK."""

from __future__ import annotations

import json
import unittest

from tpm_mcp_core import (
    build_c4_diagram,
    build_dependency_flowchart,
    build_error_response,
    build_tool_response,
    compute_percentile,
    create_mcp_server,
    critical_path_schedule,
    monte_carlo_throughput,
    scan_secrets_in_text,
    two_proportion_z_test,
    validate_readonly_sql,
)


class TestTpmMcpCore(unittest.TestCase):
    def test_create_server_and_envelopes(self) -> None:
        srv = create_mcp_server("TestServer")
        self.assertEqual(srv.name, "TestServer")

        ok = json.loads(build_tool_response("demo", "All good", {"x": 1}, recommendations=["Do Y"]))
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(ok["data"]["x"], 1)

        err = json.loads(build_error_response("demo", "Bad input", hint="Fix Z"))
        self.assertEqual(err["status"], "error")
        self.assertEqual(err["hint"], "Fix Z")

    def test_validate_readonly_sql(self) -> None:
        self.assertTrue(validate_readonly_sql("SELECT id, name FROM users LIMIT 10;")[0])
        self.assertTrue(validate_readonly_sql("WITH cte AS (SELECT 1) SELECT * FROM cte")[0])
        self.assertFalse(validate_readonly_sql("SELECT 1; DROP TABLE users;")[0])
        self.assertFalse(validate_readonly_sql("DELETE FROM users WHERE id = 1")[0])
        self.assertFalse(validate_readonly_sql("UPDATE accounts SET balance = 0")[0])

    def test_scan_secrets(self) -> None:
        sample = 'AWS_KEY="AKIAIOSFODNN7EXAMPLE"\nSAFE="hello"\n'
        findings = scan_secrets_in_text(sample)
        self.assertTrue(any(f["type"] == "AWS Access Key ID" for f in findings))

    def test_analytics_and_mermaid(self) -> None:
        self.assertEqual(compute_percentile([10, 20, 30, 40, 50], 50), 30.0)
        z = two_proportion_z_test(1000, 100, 1000, 150)
        self.assertTrue(z["statistically_significant"])
        self.assertGreater(z["relative_lift_pct"], 40.0)

        tasks = [
            {"id": "A", "duration_days": 3, "depends_on": []},
            {"id": "B", "duration_days": 5, "depends_on": ["A"]},
            {"id": "C", "duration_days": 2, "depends_on": ["A"]},
            {"id": "D", "duration_days": 4, "depends_on": ["B", "C"]},
        ]
        cpm = critical_path_schedule(tasks)
        self.assertFalse(cpm["has_cycle"])
        self.assertEqual(cpm["project_duration_days"], 12.0)
        self.assertEqual(cpm["critical_path"], ["A", "B", "D"])

        mc = monte_carlo_throughput(30, [8, 10, 12], trials=500, seed=7)
        self.assertGreaterEqual(mc["p95_sprints"], mc["p50_sprints"])

        flow = build_dependency_flowchart([("A", "B")], critical_nodes=["A", "B"])
        self.assertIn("flowchart LR", flow)
        c4 = build_c4_diagram("App", ["User"], [("API", "FastAPI")], ["Stripe"])
        self.assertIn("API", c4)


if __name__ == "__main__":
    unittest.main()
