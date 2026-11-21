"""Tier 5: Autonomous Multi-Agent SaaS Factory Swarm.

Chains CPO, Principal TPM, and Principal Architect agents using real Tier 2 MCP
tools (`epic-breakdown-assistant`, `prd-to-system-design`, `launch-readiness-gatekeeper`)
to produce structured program & architecture artifacts.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_server_module(skill_slug: str) -> Any:
    server_path = REPO_ROOT / "skills" / skill_slug / "server.py"
    spec = importlib.util.spec_from_file_location(f"swarm_{skill_slug.replace('-', '_')}", server_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load skill '{skill_slug}' from {server_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_saas_factory_swarm(objective: str, output_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Execute the 3-stage CPO -> TPM -> Principal Architect swarm pipeline."""
    # Stage 1: CPO Persona - Vision & Core Scope
    vision_prd = (
        f"# Product Vision & PRD: {objective}\n"
        "## Actors\nEnd User, Admin, TPM / Operator\n"
        "## Core Requirements\n"
        "- Expose REST/GraphQL API backed by PostgreSQL persistence and Redis cache.\n"
        "- Async worker queue for background jobs, Slack notifications, and GitHub integration.\n"
        "- Include AI Orchestrator for automated workflows and Datadog telemetry.\n"
    )

    # Stage 2: Principal TPM Persona - Epic Breakdown
    epic_mod = _load_server_module("epic-breakdown-assistant")
    backlog_raw = epic_mod.decompose_epic_to_stories(objective, vision_prd)
    backlog = json.loads(backlog_raw)

    # Stage 3: Principal Architect Persona - C4 Architecture & Pre-Launch ORR Gate
    design_mod = _load_server_module("prd-to-system-design")
    arch = json.loads(design_mod.convert_prd_to_c4(objective, vision_prd))

    orr_mod = _load_server_module("launch-readiness-gatekeeper")
    initial_orr = json.loads(
        orr_mod.evaluate_orr_readiness(
            objective,
            "tier-1",
            json.dumps({"slos_defined": True, "dashboards_live": False, "oncall_runbooks_linked": False}),
        )
    )

    bundle = {
        "objective": objective,
        "stages": {
            "1_cpo_prd_markdown": vision_prd,
            "2_tpm_backlog": backlog.get("data", {}),
            "3_architect_c4": arch.get("data", {}),
            "4_initial_orr_baseline": initial_orr.get("data", {}),
        },
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "swarm_output.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
        (output_dir / "architecture.mmd").write_text(
            arch.get("data", {}).get("mermaid_c4_diagram", ""), encoding="utf-8"
        )

    return bundle


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tier 5 SaaS Factory Swarm")
    parser.add_argument("--objective", type=str, required=True, help="Product or platform objective")
    parser.add_argument("--out", type=str, default="", help="Optional directory to write artifacts")
    args = parser.parse_args()

    out_dir = Path(args.out) if args.out else None
    result = run_saas_factory_swarm(args.objective, output_dir=out_dir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
