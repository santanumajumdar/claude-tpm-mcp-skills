"""Vendor Contract Analyzer MCP Server."""

from __future__ import annotations

import re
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
)

mcp = create_mcp_server(
    "VendorContractAnalyzer",
    instructions="Extracts SLA uptime commitments, auto-renewal notice windows, and liability caps from vendor contract text.",
)


@mcp.tool()
def analyze_vendor_contract(vendor_name: str, contract_text: str) -> str:
    """Scan MSA/SOW text for SLA targets, auto-renewal traps, notice days, and indemnification/liability risks."""
    if not contract_text.strip():
        return build_error_response("vendor-contract-analyzer", "contract_text cannot be empty.")

    slas = re.findall(r"99\.\d+%", contract_text)
    notice_days = [int(m) for m in re.findall(r"(\d+)\s*days?\s*(?:prior\s+)?(?:written\s+)?notice", contract_text, re.IGNORECASE)]
    auto_renew = bool(re.search(r"auto(?:matic(?:ally)?)?[\s-]+renew", contract_text, re.IGNORECASE))
    price_uplift = re.findall(r"(\d+(?:\.\d+)?%)\s*(?:annual\s+)?(?:increase|uplift|cap)", contract_text, re.IGNORECASE)
    uncapped_liability = bool(re.search(r"unlimited\s+liability", contract_text, re.IGNORECASE))

    risk_flags: List[str] = []
    if auto_renew and max(notice_days or [0]) >= 60:
        risk_flags.append(f"Auto-renewal trap with {max(notice_days)}-day notice window.")
    if not slas:
        risk_flags.append("No explicit 99.x% SLA uptime guarantee found.")
    if uncapped_liability:
        risk_flags.append("Contains unlimited liability language requiring Legal review.")

    findings: Dict[str, Any] = {
        "vendor_name": vendor_name,
        "detected_slas": slas,
        "auto_renewal_clause": auto_renew,
        "notice_window_days": notice_days,
        "price_uplift_mentions": price_uplift,
        "risk_flags": risk_flags,
    }
    return build_tool_response(
        "vendor-contract-analyzer",
        f"Contract '{vendor_name}': {len(risk_flags)} commercial/SLA risks flagged",
        findings,
        recommendations=risk_flags or ["Standard SLA and renewal terms detected."],
    )


@mcp.resource("procurement://redline-checklist")
def get_redline_checklist() -> str:
    """Enterprise SaaS procurement redline defaults."""
    return "Require >=99.9% SLA with fee credits, <=30-day non-renewal notice, <=5% annual uplift cap, and mutual liability cap."


@mcp.prompt()
def vendor_sow_review_prompt(vendor_name: str) -> str:
    """Prompt for pre-signature SaaS vendor contract analysis."""
    return f"Run `analyze_vendor_contract` on '{vendor_name}' and produce Procurement/Legal redline recommendations."


if __name__ == "__main__":
    mcp.run()
