"""PostgreSQL Secure Read-Only Client MCP Server."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    create_mcp_server,
    get_missing_env_vars,
    validate_readonly_sql,
)

mcp = create_mcp_server(
    "PostgreSQL Secure Client",
    instructions="Executes strictly read-only SELECT/WITH/EXPLAIN PostgreSQL queries with multi-statement protection.",
)


@mcp.tool()
def query_database(sql_query: str, max_rows: int = 100) -> str:
    """Execute a strictly read-only SELECT/WITH/EXPLAIN query against PostgreSQL."""
    is_valid, reason = validate_readonly_sql(sql_query)
    if not is_valid:
        return build_error_response("postgres-database-server", reason)

    db_url = os.environ.get("DATABASE_URL", "").strip()
    if not db_url:
        return build_error_response(
            "postgres-database-server",
            "DATABASE_URL environment variable is not set.",
            hint="Set DATABASE_URL=postgresql://user:pass@host:5432/dbname",
        )

    try:
        import psycopg2  # type: ignore

        conn = psycopg2.connect(db_url)
        conn.set_session(readonly=True)
        cur = conn.cursor()
        cur.execute(sql_query)
        rows = cur.fetchmany(max(1, min(1000, max_rows)))
        colnames = [desc[0] for desc in (cur.description or [])]
        cur.close()
        conn.close()
        records = [dict(zip(colnames, row)) for row in rows]
        return build_tool_response(
            "postgres-database-server",
            f"Returned {len(records)} rows",
            {"columns": colnames, "row_count": len(records), "rows": records},
            mode="live",
        )
    except Exception as exc:
        return build_error_response("postgres-database-server", f"Database error: {exc}")


@mcp.tool()
def validate_sql_safety(sql_query: str) -> str:
    """Dry-run validate a SQL query against read-only MCP security guardrails."""
    is_valid, reason = validate_readonly_sql(sql_query)
    return build_tool_response(
        "postgres-database-server",
        f"SQL validation: {'SAFE' if is_valid else 'BLOCKED'}",
        {"is_safe_readonly": is_valid, "reason": reason},
        missing_env=get_missing_env_vars(["DATABASE_URL"]),
    )


@mcp.resource("postgres://readonly-policy")
def get_readonly_policy() -> str:
    """Security policy enforced on all MCP SQL queries."""
    return "Single-statement SELECT, WITH, or EXPLAIN only; blocklist rejects DDL/DML and stacked queries."


@mcp.prompt()
def safe_metrics_query_prompt(table_name: str) -> str:
    """Prompt for querying product telemetry safely."""
    return f"Write a bounded SELECT query with LIMIT 100 on '{table_name}' and run `query_database`."


if __name__ == "__main__":
    mcp.run()
