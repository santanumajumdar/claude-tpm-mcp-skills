# 🚦 Operational Readiness Review (ORR) Walkthrough

Example multi-skill workflow using `launch-readiness-gatekeeper`, `slo-violation-detector`, and `release-confidence-scorer`:

1. Check SLO error budget burn rate:
   - Tool: `slo-violation-detector.fetch_error_budgets(service="checkout-api", slo_target_pct=99.9)`
2. Score Release Candidate quality:
   - Tool: `release-confidence-scorer.score_release_candidate(release_tag="v2.14.0", e2e_pass_rate_pct=99.4, open_p0_count=0, open_p1_count=1, canary_soak_clean=True, rollback_tested=True)`
3. Issue Launch ORR Verdict:
   - Tool: `launch-readiness-gatekeeper.evaluate_orr_readiness(service_name="checkout-api", tier="tier-0", checklist_json='{"slos_defined":true,"dashboards_live":true,"oncall_runbooks_linked":true,"load_test_passed":true,"rollback_verified":true,"security_signoff":true}')`
