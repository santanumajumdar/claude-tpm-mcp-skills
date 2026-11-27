# 🤖 2026 AI TPM End-to-End Playbook

How Staff/Principal Technical Program Managers combine the 2026 AI MCP servers to govern an LLM agent launch from prototype to GA:

1. **Design & Threat Model (`rfc-design-review-facilitator` + `threat-model-assistant`)**
   - Score the RFC for NFR completeness (`score_rfc_completeness`).
   - Generate a STRIDE threat matrix (`generate_stride_threat_model`).
2. **Evaluation & Safety Gating (`ai-agent-eval-tracker` + `prompt-guardrail-redteamer`)**
   - Verify `pass@k` and zero baseline regressions (`evaluate_eval_suite`).
   - Run adversarial prompt-injection and PII scans (`evaluate_prompt_safety`).
3. **AI FinOps & Regulatory Readiness (`llm-token-budget-governor` + `ai-compliance-eu-ai-act-auditor`)**
   - Audit prompt cache hit ratio and monthly token burn (`audit_token_spend`).
   - Classify EU AI Act risk tier and verify Model Card completeness (`classify_ai_system_risk`).
4. **Launch ORR (`launch-readiness-gatekeeper`)**
   - Issue a formal Go/No-Go decision across all 6 mandatory Tier-0 production gates.
