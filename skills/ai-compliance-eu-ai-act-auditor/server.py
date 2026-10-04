"""AI Compliance & EU AI Act Auditor MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
)

mcp = create_mcp_server(
    "AIComplianceEUAIActAuditor",
    instructions="Classifies AI systems under EU AI Act risk tiers and audits NIST AI RMF readiness.",
)

HIGH_RISK_DOMAINS = {"hiring", "recruitment", "credit", "scoring", "healthcare", "biometric", "law_enforcement", "education"}
PROHIBITED_DOMAINS = {"social_scoring", "subliminal_manipulation", "emotion_recognition_workplace"}


@mcp.tool()
def classify_ai_system_risk(
    system_name: str,
    domain: str,
    uses_foundation_model: bool = True,
    human_in_the_loop: bool = True,
    model_card_url: str = "",
) -> str:
    """Classify an AI feature under EU AI Act risk categories and return mandatory TPM compliance gates."""
    dom = domain.strip().lower().replace(" ", "_")
    if dom in PROHIBITED_DOMAINS:
        tier = "UNACCEPTABLE_RISK"
    elif dom in HIGH_RISK_DOMAINS:
        tier = "HIGH_RISK"
    elif uses_foundation_model:
        tier = "LIMITED_TRANSPARENCY_RISK"
    else:
        tier = "MINIMAL_RISK"

    controls: List[str] = []
    if tier in {"UNACCEPTABLE_RISK", "HIGH_RISK"}:
        controls.extend(
            [
                "Conformity assessment & EU database registration required.",
                "Risk management system & training data governance logs required.",
                "Human oversight controls & automated audit trail logging required.",
            ]
        )
    if uses_foundation_model:
        controls.append("Disclose AI-generated interactions and publish GPAI transparency summary.")
    if not human_in_the_loop and tier == "HIGH_RISK":
        controls.append("BLOCKER: High-risk AI system lacks mandatory human-in-the-loop override.")
    if not model_card_url.strip():
        controls.append("Publish an up-to-date Model Card with eval benchmarks and known limitations.")

    return build_tool_response(
        "ai-compliance-eu-ai-act-auditor",
        f"AI System '{system_name}' classified as {tier}",
        {
            "system_name": system_name,
            "domain": dom,
            "eu_ai_act_tier": tier,
            "human_in_the_loop": human_in_the_loop,
            "has_model_card": bool(model_card_url.strip()),
            "required_controls": controls,
        },
        recommendations=controls or ["Minimal risk tier: maintain standard logging and model versioning."],
    )


@mcp.tool()
def audit_model_card(model_card_markdown: str) -> str:
    """Check whether a Model Card includes NIST AI RMF & transparency sections."""
    if not model_card_markdown.strip():
        return build_error_response("ai-compliance-eu-ai-act-auditor", "Model card markdown cannot be empty.")
    lower = model_card_markdown.lower()
    required = ["intended use", "limitations", "training data", "evaluation", "bias", "safety"]
    present = [sec for sec in required if sec in lower]
    missing = [sec for sec in required if sec not in lower]
    score = round((len(present) / len(required)) * 100.0, 1)
    return build_tool_response(
        "ai-compliance-eu-ai-act-auditor",
        f"Model Card completeness: {score}% ({len(present)}/{len(required)} sections)",
        {"score_pct": score, "present_sections": present, "missing_sections": missing},
        recommendations=[f"Add missing Model Card section: {m}" for m in missing] or ["Model Card complete."],
    )


@mcp.resource("compliance://nist-ai-rmf")
def get_nist_ai_rmf() -> str:
    """NIST AI Risk Management Framework 4 core functions."""
    return json.dumps({"GOVERN": "Policies & accountability", "MAP": "Context & risk tiering", "MEASURE": "Eval & bias metrics", "MANAGE": "Mitigation & monitoring"}, indent=2)


@mcp.prompt()
def ai_governance_launch_check(system_name: str, domain: str) -> str:
    """Prompt for pre-launch EU AI Act & NIST AI RMF review."""
    return f"Run `classify_ai_system_risk` for '{system_name}' in '{domain}' and verify Model Card completeness."


if __name__ == "__main__":
    mcp.run()
