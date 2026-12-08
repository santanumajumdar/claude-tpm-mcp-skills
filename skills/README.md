# 🔌 Tier 2: Model Context Protocol (MCP) Servers

Welcome to Tier 2. This directory contains **120 local FastMCP servers** powered by `tpm_mcp_core` (exposing `@mcp.tool()`, `@mcp.resource()`, and `@mcp.prompt()` primitives).

While Tier 1 skills are pure text prompts, Tier 2 MCP servers **execute locally** over `stdio`—performing quantitative analysis, security scanning, FinOps optimization, Monte Carlo forecasting, and live API orchestration (AWS, GitHub, Linear, Jira, Datadog, PagerDuty, PostgreSQL).

## 🚀 Quick Start (CLI Wizard & `.mcp.json`)

```bash
# Inspect environment & registry health
python3 scripts/mcp_cli.py doctor

# Search for AI / TPM skills
python3 scripts/mcp_cli.py search eval

# Generate ready-to-paste .mcp.json / claude_desktop_config.json config
python3 scripts/mcp_cli.py config ai-agent-eval-tracker llm-token-budget-governor launch-readiness-gatekeeper
```

*To enable Agent-First Discovery across all 534+ skills across all 5 tiers, attach [skill-discovery-server](./skill-discovery-server).*
