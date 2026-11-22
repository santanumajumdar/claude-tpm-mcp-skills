"""Tier 5: Autonomous Multi-Agent Sev-1 Incident Command Swarm.

Chains:
1. Triage Agent (`auto-triage-agent`)
2. Root-Cause Triangulation Agent (`root-cause-analyzer`)
3. Blameless COE Agent (`incident-postmortem-generator`)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_server_module(skill_slug: str) -> Any:
    server_path = REPO_ROOT / "skills" / skill_slug / "server.py"
    spec = importlib.util.spec_from_file_location(f"ic_{skill_slug.replace('-', '_')}", server_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load skill '{skill_slug}'")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_incident_command_swarm(
    incident_id: str,
    service_name: str,
    symptom: str,
    raw_logs: str,
    recent_commits: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Orchestrate Sev-1 triage, log/commit correlation, and draft blameless COE."""
    triage_mod = _load_server_module("auto-triage-agent")
    rca_mod = _load_server_module("root-cause-analyzer")
    coe_mod = _load_server_module("incident-postmortem-generator")

    triage = json.loads(triage_mod.triage_bug_report(f"[{service_name}] {symptom}", raw_logs))
    rca = json.loads(rca_mod.analyze_incident_logs(service_name, raw_logs, json.dumps(recent_commits)))

    suspects = rca.get("data", {}).get("suspect_commits", [])
    top_suspect = suspects[0]["sha"] if suspects else "unknown"
    timeline = [
        {"time": "T+00m", "event": f"Alert fired on {service_name}: {symptom}"},
        {"time": "T+05m", "event": f"Root Cause Swarm flagged suspect commit {top_suspect}"},
    ]
    whys = [
        f"{service_name} emitted elevated errors matching {symptom}.",
        f"Recent change ({top_suspect}) modified referenced execution path.",
        "Canary automated rollback threshold was not triggered early enough.",
    ]
    actions = [
        {"title": f"Add canary rollback gate for {service_name}", "priority": "P0", "owner": "SRE Lead", "due_date": "2026-12-15"}
    ]
    coe = json.loads(
        coe_mod.generate_blameless_postmortem(
            incident_id,
            symptom,
            triage.get("data", {}).get("severity", "P1"),
            15,
            json.dumps(timeline),
            json.dumps(whys),
            json.dumps(actions),
        )
    )

    return {
        "incident_id": incident_id,
        "service_name": service_name,
        "triage": triage.get("data", {}),
        "rca": rca.get("data", {}),
        "coe": coe.get("data", {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tier 5 Sev-1 Incident Command Swarm")
    parser.add_argument("--incident-id", default="INC-2026-001")
    parser.add_argument("--service", default="checkout-api")
    parser.add_argument("--symptom", default="502 outage spike")
    args = parser.parse_args()

    sample_logs = "ERROR checkout_handler.py: upstream timeout 502\nFATAL payment_client.py: connection reset"
    sample_commits = [{"sha": "a1b2c3d", "author": "dev", "message": "checkout timeout tuning", "files": ["checkout_handler.py"]}]
    res = run_incident_command_swarm(args.incident_id, args.service, args.symptom, sample_logs, sample_commits)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
