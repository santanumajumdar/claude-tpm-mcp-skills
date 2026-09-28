# 🚨 Program RAID Log Manager (MCP Server)

Quantitatively scores program Risks, Assumptions, Issues, and Dependencies (RAID), detects aging or unowned blockers, and builds Steering Committee Markdown reports.

## 🛠️ Exposed MCP Primitives
- **Tools**: `evaluate_raid_log`, `generate_raid_markdown_table`
- **Resource**: `raid://escalation-matrix`
- **Prompt**: `weekly_raid_review_prompt`

## ⚙️ Configuration (`.mcp.json`)
```json
{
  "mcpServers": {
    "program-raid-log-manager": {
      "command": "python3",
      "args": ["/path/to/claude-tpm-mcp-skills/skills/program-raid-log-manager/server.py"]
    }
  }
}
```
