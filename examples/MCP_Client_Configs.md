# 🔌 MCP Client Configuration Guide (Claude Code, Claude Desktop, Cursor & Docker)

Use the CLI wizard to generate exact client configurations for any of the 120 Tier 2 MCP servers:

```bash
python3 scripts/mcp_cli.py config skill-discovery-server ai-agent-eval-tracker launch-readiness-gatekeeper
```

## 1. Claude Code CLI (`.mcp.json` at project root)
Claude Code automatically discovers `.mcp.json` in this repository root! Just open `claude` in the repo directory.

## 2. Claude Desktop (`claude_desktop_config.json`)
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

Paste the output of `python3 scripts/mcp_cli.py config <skill-slug>` into your config file.

## 3. Running via Docker
```bash
docker compose run --rm -i skill-discovery
```
