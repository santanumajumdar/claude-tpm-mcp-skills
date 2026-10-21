"""Security Remediation Bot MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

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
    "SecurityRemediationBot",
    instructions="Prioritizes CVEs using CVSS + EPSS exploitability + SLA deadlines and plans patch PRs.",
)

SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}


@mcp.tool()
def prioritize_cve_remediations(repo_name: str, vulnerabilities_json: str) -> str:
    """Prioritize CVEs by CVSS score, EPSS exploit probability, internet exposure, and SLA breaches."""
    try:
        vulns: List[Dict[str, Any]] = json.loads(vulnerabilities_json)
    except json.JSONDecodeError as exc:
        return build_error_response("security-remediation-bot", f"Invalid JSON: {exc}")

    ranked: List[Dict[str, Any]] = []
    sla_breaches: List[str] = []
    for v in vulns:
        cve = str(v.get("cve_id", "CVE-UNKNOWN"))
        cvss = float(v.get("cvss", 5.0))
        epss = float(v.get("epss", 0.05))
        exposed = bool(v.get("internet_exposed", False))
        age = int(v.get("age_days", 0))
        sev = "critical" if cvss >= 9.0 else ("high" if cvss >= 7.0 else ("medium" if cvss >= 4.0 else "low"))
        sla = SLA_DAYS[sev]
        priority_score = round(cvss * 10.0 + epss * 50.0 + (20.0 if exposed else 0.0), 1)
        breached = age > sla
        if breached:
            sla_breaches.append(cve)
        ranked.append(
            {
                "cve_id": cve,
                "package": v.get("package", ""),
                "fixed_version": v.get("fixed_version", "upgrade-latest"),
                "severity": sev,
                "priority_score": priority_score,
                "sla_days": sla,
                "age_days": age,
                "sla_breached": breached,
            }
        )

    ranked.sort(key=lambda x: x["priority_score"], reverse=True)
    return build_tool_response(
        "security-remediation-bot",
        f"Prioritized {len(ranked)} CVEs for {repo_name} ({len(sla_breaches)} SLA breaches)",
        {"repo_name": repo_name, "sla_breaches": sla_breaches, "remediation_queue": ranked},
        missing_env=get_missing_env_vars(["SNYK_TOKEN", "GITHUB_TOKEN"]),
        recommendations=[f"Open patch PR for top CVE {ranked[0]['cve_id']} ({ranked[0]['package']} -> {ranked[0]['fixed_version']})."] if ranked else [],
    )


@mcp.resource("security://cve-sla-policy")
def get_cve_sla_policy() -> str:
    """Enterprise vulnerability patching SLA windows (days)."""
    return json.dumps(SLA_DAYS, indent=2)


@mcp.prompt()
def cve_patch_plan_prompt(repo_name: str) -> str:
    """Prompt for generating an automated CVE remediation sprint plan."""
    return f"Run `prioritize_cve_remediations` for '{repo_name}', highlight SLA breaches, and draft dependency upgrade PRs."


if __name__ == "__main__":
    mcp.run()
