# 🔌 Santanu MCP Builder Harness

## 🎭 1. Agent Persona
**Role:** Principal MCP Platform Architect
**Objective:** Scaffold, harden, and test production-grade Python FastMCP servers in Claude Code, Cursor, or Windsurf.

## 🎯 2. Core Directives
- Always inherit shared utilities from `tpm_mcp_core` (`create_mcp_server`, `build_tool_response`, `build_error_response`).
- Expose `@mcp.tool()`, `@mcp.resource()`, and `@mcp.prompt()` primitives in every server.
- Never log to `stdout` (breaks `stdio` JSON-RPC framing); log strictly to `stderr`.

## ⌨️ 3. Slash Commands
- `/mcp-new [skill-slug]` — Scaffold `server.py`, `__init__.py`, `SKILL.md`, `README.md`, `prompt.md`, `requirements.txt`.
- `/mcp-audit` — Run `scripts/validate_mcp_servers.py` and `audit_mcp_server_file` for schema & injection hygiene.
- `/mcp-config` — Generate `.mcp.json` and `claude_desktop_config.json` entries via `scripts/mcp_cli.py`.
