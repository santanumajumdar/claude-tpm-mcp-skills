"""Cloud Cost Optimizer MCP Server."""

from __future__ import annotations

import json
import os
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
    "CloudCostOptimizer",
    instructions="Identifies idle AWS EC2/EBS/NAT resources, computes monthly savings, and generates cleanup commands.",
)


@mcp.tool()
def analyze_aws_costs(
    region: str = "us-east-1",
    resources_json: str = "[]",
    protected_tag_key: str = "DoNotDelete",
) -> str:
    """Analyze EC2, EBS, and NAT Gateway telemetry to identify waste and draft CLI cleanup commands.

    `resources_json` accepts objects with: `id`, `type` (ec2/ebs/nat), `avg_cpu_pct`,
    `attached` (bool), `monthly_cost_usd`, and `tags` (dict).
    """
    try:
        items: List[Dict[str, Any]] = json.loads(resources_json) if resources_json.strip() else []
    except json.JSONDecodeError as exc:
        return build_error_response("cloud-cost-optimizer", f"Invalid resources_json: {exc}")

    missing = get_missing_env_vars(["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"])
    mode = "analytical"

    if not items and not missing:
        try:
            import boto3  # type: ignore

            ec2 = boto3.client("ec2", region_name=region)
            vols = ec2.describe_volumes(Filters=[{"Name": "status", "Values": ["available"]}]).get("Volumes", [])
            for v in vols:
                items.append(
                    {
                        "id": v["VolumeId"],
                        "type": "ebs",
                        "attached": False,
                        "monthly_cost_usd": round(float(v.get("Size", 50)) * 0.10, 2),
                        "tags": {t["Key"]: t["Value"] for t in v.get("Tags", [])},
                    }
                )
            mode = "live"
        except Exception as exc:
            return build_error_response("cloud-cost-optimizer", f"AWS scan failed: {exc}")

    if not items:
        items = [
            {"id": "i-0abcd1234efgh5678", "type": "ec2", "avg_cpu_pct": 2.1, "attached": True, "monthly_cost_usd": 148.0, "tags": {}},
            {"id": "vol-0123456789abcdef0", "type": "ebs", "avg_cpu_pct": 0.0, "attached": False, "monthly_cost_usd": 45.0, "tags": {}},
        ]

    candidates: List[Dict[str, Any]] = []
    skipped_protected: List[str] = []
    total_savings = 0.0

    for res in items:
        tags = res.get("tags", {}) or {}
        rid = str(res.get("id", "unknown"))
        if protected_tag_key in tags:
            skipped_protected.append(rid)
            continue
        rtype = str(res.get("type", "ec2")).lower()
        cost = float(res.get("monthly_cost_usd", 0.0))
        is_idle = (
            (rtype == "ec2" and float(res.get("avg_cpu_pct", 100.0)) < 5.0)
            or (rtype == "ebs" and not bool(res.get("attached", True)))
            or (rtype == "nat" and float(res.get("avg_cpu_pct", 100.0)) < 1.0)
        )
        if is_idle:
            cli = (
                f"aws ec2 delete-volume --volume-id {rid} --region {region}"
                if rtype == "ebs"
                else f"aws ec2 stop-instances --instance-ids {rid} --region {region}"
            )
            candidates.append({"id": rid, "type": rtype, "monthly_savings_usd": cost, "cli_command": cli})
            total_savings += cost

    return build_tool_response(
        "cloud-cost-optimizer",
        f"Identified {len(candidates)} idle resources in {region} (${total_savings:.2f}/mo savings)",
        {
            "region": region,
            "idle_resources": candidates,
            "skipped_protected": skipped_protected,
            "estimated_monthly_savings_usd": round(total_savings, 2),
            "estimated_annual_savings_usd": round(total_savings * 12.0, 2),
        },
        mode=mode,
        missing_env=missing if mode != "live" else None,
        recommendations=["Create FinOps Jira ticket attaching verified AWS CLI commands and snapshot backup steps."],
    )


@mcp.resource("finops://aws-waste-rules")
def get_aws_waste_rules() -> str:
    """Idle resource thresholds for automated FinOps recommendations."""
    return json.dumps({"ec2_idle_cpu_pct": 5.0, "ebs_unattached_days": 14, "protected_tag": "DoNotDelete"}, indent=2)


@mcp.prompt()
def finops_cleanup_ticket_prompt(region: str = "us-east-1") -> str:
    """Draft a FinOps remediation ticket with AWS CLI steps."""
    return f"Run `analyze_aws_costs` for {region}, exclude protected tags, and draft a Jira ticket with rollback snapshots."


if __name__ == "__main__":
    mcp.run()
