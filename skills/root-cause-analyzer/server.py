"""Root Cause Analyzer MCP Server."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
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
    "RootCauseAnalyzer",
    instructions="Triangulates Sev-1 incidents by extracting log exceptions and correlating suspect commits.",
)


@mcp.tool()
def analyze_incident_logs(
    service_name: str,
    raw_logs: str,
    recent_commits_json: str = "[]",
) -> str:
    """Parse error signatures from logs and score suspect commits by file/service overlap."""
    if not raw_logs.strip():
        return build_error_response("root-cause-analyzer", "raw_logs cannot be empty.")

    try:
        commits: List[Dict[str, Any]] = json.loads(recent_commits_json)
    except json.JSONDecodeError as exc:
        return build_error_response("root-cause-analyzer", f"Invalid recent_commits_json: {exc}")

    error_lines = [ln.strip() for ln in raw_logs.splitlines() if re.search(r"\b(ERROR|FATAL|CRITICAL|Exception|Traceback|502|503|504|OOM)\b", ln)]
    signatures = Counter(re.sub(r"\b\d+\b", "<N>", ln)[:120] for ln in error_lines)

    file_refs = set(re.findall(r"([A-Za-z0-9_/-]+\.(?:py|ts|js|go|java))", raw_logs))
    suspects: List[Dict[str, Any]] = []
    for c in commits:
        changed = set(str(f) for f in c.get("files", []))
        overlap = sorted(file_refs & changed)
        msg = str(c.get("message", ""))
        score = len(overlap) * 40 + (20 if service_name.lower() in msg.lower() else 0)
        if score > 0 or commits:
            suspects.append(
                {
                    "sha": c.get("sha", ""),
                    "author": c.get("author", ""),
                    "message": msg,
                    "suspicion_score": min(100, score + 10),
                    "matched_files": overlap,
                }
            )
    suspects.sort(key=lambda x: x["suspicion_score"], reverse=True)

    return build_tool_response(
        "root-cause-analyzer",
        f"Analyzed {len(raw_logs.splitlines())} log lines for {service_name}: {len(error_lines)} error events",
        {
            "service_name": service_name,
            "error_event_count": len(error_lines),
            "top_error_signatures": signatures.most_common(5),
            "referenced_files": sorted(file_refs),
            "suspect_commits": suspects[:5],
        },
        missing_env=get_missing_env_vars(["DATADOG_API_KEY", "GITHUB_TOKEN"]),
    )


@mcp.resource("rca://triage-playbook")
def get_rca_playbook() -> str:
    """Sev-1 triangulation playbook."""
    return "1. Isolate top error signatures -> 2. Correlate deployment SHAs in last 2h -> 3. Verify rollback safety."


@mcp.prompt()
def sev1_triangulation_prompt(service_name: str) -> str:
    """Prompt for live Sev-1 root-cause triangulation."""
    return f"Call `analyze_incident_logs` for '{service_name}' and identify the highest-probability culprit commit and rollback command."


if __name__ == "__main__":
    mcp.run()
