"""Database Migration Reviewer MCP Server."""

from __future__ import annotations

import json
import re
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
    "DatabaseMigrationReviewer",
    instructions="Reviews SQL DDL migrations for table locks, destructive drops, and zero-downtime deployment hazards.",
)


@mcp.tool()
def review_sql_migration(migration_name: str, sql_ddl: str) -> str:
    """Scan SQL DDL statements for table-locking and destructive migration anti-patterns."""
    if not sql_ddl.strip():
        return build_error_response("database-migration-reviewer", "sql_ddl cannot be empty.")

    hazards: List[Dict[str, str]] = []
    if re.search(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY)", sql_ddl, re.IGNORECASE):
        hazards.append({"severity": "high", "rule": "MISSING_CONCURRENTLY", "detail": "CREATE INDEX without CONCURRENTLY acquires a SHARE lock blocking writes."})
    if re.search(r"ALTER\s+TABLE\s+.*\s+ADD\s+COLUMN\s+.*\s+NOT\s+NULL(?!.*DEFAULT)", sql_ddl, re.IGNORECASE | re.DOTALL):
        hazards.append({"severity": "critical", "rule": "NOT_NULL_NO_DEFAULT", "detail": "Adding NOT NULL without a DEFAULT fails or forces table rewrite."})
    if re.search(r"DROP\s+(?:TABLE|COLUMN)\b", sql_ddl, re.IGNORECASE):
        hazards.append({"severity": "critical", "rule": "DESTRUCTIVE_DROP", "detail": "Dropping columns/tables breaks active rolling-deploy app pods; use expand-and-contract."})
    if re.search(r"ALTER\s+TABLE\s+.*\s+ALTER\s+COLUMN\s+.*\s+TYPE\b", sql_ddl, re.IGNORECASE):
        hazards.append({"severity": "high", "rule": "COLUMN_TYPE_REWRITE", "detail": "Changing column TYPE acquires ACCESS EXCLUSIVE lock."})

    safe = not any(h["severity"] == "critical" for h in hazards)
    return build_tool_response(
        "database-migration-reviewer",
        f"Migration '{migration_name}': {'PASS_WITH_WARNINGS' if (safe and hazards) else ('SAFE' if safe else 'BLOCKED')} ({len(hazards)} hazards)",
        {"migration_name": migration_name, "safe_for_zero_downtime": len(hazards) == 0, "hazards": hazards},
        recommendations=["Use expand-and-contract pattern and CREATE INDEX CONCURRENTLY with lock_timeout set."] if hazards else ["Migration follows zero-downtime DDL practices."],
    )


@mcp.resource("db://zero-downtime-ddl")
def get_ddl_rules() -> str:
    """Zero-downtime PostgreSQL migration rules."""
    return json.dumps(["Set lock_timeout = '2s'", "Always CREATE INDEX CONCURRENTLY", "Use expand-and-contract for drops"], indent=2)


@mcp.prompt()
def migration_safety_gate_prompt(migration_name: str) -> str:
    """Prompt for reviewing PR SQL migration scripts."""
    return f"Inspect '{migration_name}' via `review_sql_migration` and list safe expand-and-contract steps for any hazards."


if __name__ == "__main__":
    mcp.run()
