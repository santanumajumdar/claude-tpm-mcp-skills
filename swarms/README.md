# 🐝 Tier 5: Autonomous Multi-Agent Swarms

Production multi-agent orchestrators chaining Tier 2 MCP servers end-to-end:

1. **`saas_factory_swarm.py`** — Chains CPO Vision -> Principal TPM Epic Breakdown (`epic-breakdown-assistant`) -> Principal Architect C4 Design (`prd-to-system-design`) -> Pre-Launch ORR (`launch-readiness-gatekeeper`).
   ```bash
   python3 swarms/saas_factory_swarm.py --objective "AI FinOps Portal" --out ./artifacts
   ```
2. **`incident_command_swarm.py`** — Chains Sev-1 Triage (`auto-triage-agent`) -> Log/Commit Triangulation (`root-cause-analyzer`) -> Blameless COE Generation (`incident-postmortem-generator`).
   ```bash
   python3 swarms/incident_command_swarm.py --incident-id INC-2026-001 --service checkout-api --symptom "502 timeout spike"
   ```
