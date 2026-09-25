# 🧪 AI Agent Eval Tracker (MCP Server)

Evaluates AI agent and LLM benchmark runs (`pass@k`, baseline-vs-candidate regression diffs, P95 latency, and eval cost) to automate Go/No-Go prompt and model release gates.

## 🛠️ Exposed MCP Primitives
- **Tools**: `evaluate_eval_suite`, `compute_pass_at_k`
- **Resource**: `eval://release-gate-policy`
- **Prompt**: `eval_regression_triage_prompt`

## ⚙️ Configuration (`.mcp.json` / `claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "ai-agent-eval-tracker": {
      "command": "python3",
      "args": ["/path/to/claude-tpm-mcp-skills/skills/ai-agent-eval-tracker/server.py"]
    }
  }
}
```
