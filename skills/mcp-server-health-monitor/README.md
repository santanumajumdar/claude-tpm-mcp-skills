# 🛡️ MCP Server Health Monitor (MCP Server)

Audits enterprise MCP servers for tool schema completeness, missing type hints/docstrings, tool-poisoning prompt injections, and `.mcp.json` secret hygiene.

## 🛠️ Exposed MCP Primitives
- **Tools**: `audit_mcp_server_file`, `scan_mcp_config_security`
- **Resource**: `mcp://security-checklist`
- **Prompt**: `audit_enterprise_mcp_fleet`

## ⚙️ Configuration (`.mcp.json`)
```json
{
  "mcpServers": {
    "mcp-server-health-monitor": {
      "command": "python3",
      "args": ["/path/to/claude-tpm-mcp-skills/skills/mcp-server-health-monitor/server.py"]
    }
  }
}
```
