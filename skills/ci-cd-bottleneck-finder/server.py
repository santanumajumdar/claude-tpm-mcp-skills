"""CI/CD Bottleneck Finder MCP Server."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tpm_mcp_core import (  # noqa: E402
    build_error_response,
    build_tool_response,
    compute_percentile,
    create_mcp_server,
    get_missing_env_vars,
)

mcp = create_mcp_server(
    "CICDBottleneckFinder",
    instructions="Profiles CI/CD job runtimes to isolate slow stages, P95 tails, and parallelization ROI.",
)


@mcp.tool()
def analyze_ci_pipeline(workflow_name: str, job_runs_json: str) -> str:
    """Analyze CI job stage durations to locate critical-path bottlenecks and parallelization savings."""
    try:
        jobs: List[Dict[str, Any]] = json.loads(job_runs_json)
    except json.JSONDecodeError as exc:
        return build_error_response("ci-cd-bottleneck-finder", f"Invalid JSON: {exc}")
    if not jobs:
        return build_error_response("ci-cd-bottleneck-finder", "job_runs_json cannot be empty.")

    by_job: Dict[str, List[float]] = {}
    for run in jobs:
        jname = str(run.get("job_name", "unknown"))
        by_job.setdefault(jname, []).append(float(run.get("duration_sec", 0.0)))

    stage_stats: List[Dict[str, Any]] = []
    for jname, durations in by_job.items():
        p50 = compute_percentile(durations, 50)
        p95 = compute_percentile(durations, 95)
        stage_stats.append(
            {
                "job_name": jname,
                "runs": len(durations),
                "p50_sec": round(p50, 1),
                "p95_sec": round(p95, 1),
                "shard_4x_est_sec": round(p95 / 3.2, 1),
            }
        )

    stage_stats.sort(key=lambda x: x["p95_sec"], reverse=True)
    total_p95_min = round(sum(s["p95_sec"] for s in stage_stats) / 60.0, 2)
    top = stage_stats[0]
    return build_tool_response(
        "ci-cd-bottleneck-finder",
        f"Workflow '{workflow_name}': {total_p95_min}m cumulative P95; bottleneck is '{top['job_name']}' ({top['p95_sec']}s)",
        {"workflow_name": workflow_name, "cumulative_p95_minutes": total_p95_min, "stages": stage_stats},
        missing_env=get_missing_env_vars(["GITHUB_TOKEN"]),
        recommendations=[f"Shard '{top['job_name']}' 4x and enable dependency/Docker layer caching to cut P95 from {top['p95_sec']}s to ~{top['shard_4x_est_sec']}s."],
    )


@mcp.resource("ci://speed-targets")
def get_ci_targets() -> str:
    """DevEx CI/CD latency SLO targets."""
    return json.dumps({"pr_checks_p50_min": 5, "pr_checks_p95_min": 10, "deploy_pipeline_p95_min": 15}, indent=2)


@mcp.prompt()
def optimize_ci_pipeline_prompt(workflow_name: str) -> str:
    """Prompt for diagnosing slow GitHub Actions / CI workflows."""
    return f"Run `analyze_ci_pipeline` on '{workflow_name}' and propose caching + matrix sharding optimizations."


if __name__ == "__main__":
    mcp.run()
