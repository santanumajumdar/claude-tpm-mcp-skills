"""Standardized JSON response envelopes for TPM MCP tools."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_tool_response(
    skill: str,
    summary: str,
    data: Dict[str, Any],
    *,
    mode: str = "analytical",
    missing_env: Optional[List[str]] = None,
    recommendations: Optional[List[str]] = None,
) -> str:
    """Serialize a structured, machine- and LLM-friendly MCP tool response."""
    payload: Dict[str, Any] = {
        "status": "ok",
        "skill": skill,
        "mode": mode,
        "timestamp": utc_now_iso(),
        "summary": summary,
        "data": data,
    }
    if missing_env:
        payload["missing_env"] = missing_env
    if recommendations:
        payload["recommendations"] = recommendations
    return json.dumps(payload, indent=2, default=str)


def build_error_response(
    skill: str,
    error: str,
    *,
    hint: Optional[str] = None,
) -> str:
    """Serialize a structured error payload without crashing the MCP server."""
    payload: Dict[str, Any] = {
        "status": "error",
        "skill": skill,
        "timestamp": utc_now_iso(),
        "error": error,
    }
    if hint:
        payload["hint"] = hint
    return json.dumps(payload, indent=2, default=str)
