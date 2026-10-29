"""Chaos Engineering Planner MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "ChaosEngineeringPlanner",
    instructions="Designs bounded GameDay chaos experiments with steady-state hypotheses and automatic abort triggers.",
)

ATTACK_PROFILES: Dict[str, Dict[str, str]] = {
    "network_latency": {"attack": "latency-250ms", "metric": "p99_latency_ms", "abort_condition": "p99 > 2000ms for 60s"},
    "pod_kill": {"attack": "pod-failure-1-replica", "metric": "http_5xx_rate_pct", "abort_condition": "5xx > 1.0% for 30s"},
    "dependency_blackhole": {"attack": "blackhole-downstream-dns", "metric": "circuit_breaker_open", "abort_condition": "checkout_success_pct < 99.0%"},
}


@mcp.tool()
def propose_chaos_experiment(
    service_name: str,
    failure_domain: str = "pod_kill",
    environment: str = "staging",
    blast_radius_pct: int = 10,
) -> str:
    """Design a safe GameDay chaos experiment with blast-radius guardrails and abort triggers."""
    if environment.lower() == "production" and blast_radius_pct > 5:
        return build_error_response(
            "chaos-engineering-planner",
            "Production chaos experiments cannot exceed 5% blast radius.",
            hint="Reduce blast_radius_pct <= 5 or run in staging first.",
        )

    profile = ATTACK_PROFILES.get(failure_domain.lower(), ATTACK_PROFILES["pod_kill"])
    plan = {
        "service_name": service_name,
        "environment": environment,
        "failure_domain": failure_domain,
        "blast_radius_pct": blast_radius_pct,
        "attack_vector": profile["attack"],
        "steady_state_hypothesis": f"{service_name} maintains >=99.9% success rate during {profile['attack']}.",
        "abort_trigger": profile["abort_condition"],
        "rollback_command": f"gremlin halt --service {service_name} --env {environment}",
    }
    return build_tool_response(
        "chaos-engineering-planner",
        f"Chaos GameDay plan for {service_name} ({environment}, {blast_radius_pct}% blast radius)",
        plan,
        missing_env=get_missing_env_vars(["DATADOG_API_KEY", "GREMLIN_API_KEY"]),
    )


@mcp.resource("chaos://safety-guardrails")
def get_chaos_guardrails() -> str:
    """Production GameDay safety limits."""
    return json.dumps({"max_prod_blast_radius_pct": 5, "require_stop_button": True, "require_business_hours": True}, indent=2)


@mcp.prompt()
def gameday_runbook_prompt(service_name: str) -> str:
    """Prompt for creating a bounded GameDay chaos test plan."""
    return f"Call `propose_chaos_experiment` for '{service_name}' and define explicit abort triggers before execution."


if __name__ == "__main__":
    mcp.run()
