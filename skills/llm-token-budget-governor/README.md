# 💰 LLM Token Budget Governor (MCP Server)

AI FinOps MCP server for tracking LLM token burn across Claude, GPT, and Gemini models, measuring prompt-caching efficiency, and projecting squad monthly spend.

## 🛠️ Exposed MCP Primitives
- **Tools**: `audit_token_spend`, `recommend_model_routing`
- **Resource**: `finops://model-pricing`
- **Prompt**: `ai_finops_review_prompt`

## ⚙️ Configuration (`.mcp.json`)
```json
{
  "mcpServers": {
    "llm-token-budget-governor": {
      "command": "python3",
      "args": ["/path/to/claude-tpm-mcp-skills/skills/llm-token-budget-governor/server.py"]
    }
  }
}
```
