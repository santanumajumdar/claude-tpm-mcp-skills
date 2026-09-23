"""Statistical, program-scheduling, and Monte Carlo analytics helpers."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict, deque
from typing import Any, Dict, List, Optional, Sequence, Tuple


def compute_percentile(values: Sequence[float], pct: float) -> float:
    """Compute a linear-interpolated percentile (0-100) for a sequence of numbers."""
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (max(0.0, min(100.0, pct)) / 100.0) * (len(ordered) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def shannon_entropy(text: str) -> float:
    """Calculate Shannon entropy in bits per character."""
    if not text:
        return 0.0
    counts = Counter(text)
    length = float(len(text))
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def two_proportion_z_test(
    control_visitors: int,
    control_conversions: int,
    variant_visitors: int,
    variant_conversions: int,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Run a two-sided two-proportion Z-test with 95% confidence interval."""
    if control_visitors <= 0 or variant_visitors <= 0:
        raise ValueError("Visitor counts must be positive integers.")
    if not (0 <= control_conversions <= control_visitors) or not (
        0 <= variant_conversions <= variant_visitors
    ):
        raise ValueError("Conversions cannot exceed visitors or be negative.")

    p_ctrl = control_conversions / float(control_visitors)
    p_var = variant_conversions / float(variant_visitors)
    p_pool = (control_conversions + variant_conversions) / float(
        control_visitors + variant_visitors
    )
    se_pool = math.sqrt(
        max(1e-12, p_pool * (1.0 - p_pool) * (1.0 / control_visitors + 1.0 / variant_visitors))
    )
    z_score = (p_var - p_ctrl) / se_pool
    p_value = math.erfc(abs(z_score) / math.sqrt(2.0))

    se_unpooled = math.sqrt(
        max(
            1e-12,
            (p_ctrl * (1.0 - p_ctrl) / control_visitors)
            + (p_var * (1.0 - p_var) / variant_visitors),
        )
    )
    z_crit = 1.959963984540054 if abs(alpha - 0.05) < 1e-6 else 2.5758293035489004
    diff = p_var - p_ctrl
    relative_lift = (diff / p_ctrl * 100.0) if p_ctrl > 0 else 0.0

    return {
        "control_rate": round(p_ctrl, 6),
        "variant_rate": round(p_var, 6),
        "absolute_lift": round(diff, 6),
        "relative_lift_pct": round(relative_lift, 2),
        "z_score": round(z_score, 4),
        "p_value": round(p_value, 6),
        "statistically_significant": p_value < alpha,
        "confidence_interval_95": [
            round(diff - z_crit * se_unpooled, 6),
            round(diff + z_crit * se_unpooled, 6),
        ],
    }


def critical_path_schedule(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute topological order, cycles, slack, and critical path for program tasks.

    Each task dict expects: `id` (str), `duration_days` (float/int), `depends_on` (list[str]).
    """
    task_map: Dict[str, Dict[str, Any]] = {str(t["id"]): t for t in tasks}
    indegree: Dict[str, int] = {tid: 0 for tid in task_map}
    children: Dict[str, List[str]] = defaultdict(list)

    for tid, task in task_map.items():
        for dep in task.get("depends_on", []):
            dep_id = str(dep)
            if dep_id in task_map:
                children[dep_id].append(tid)
                indegree[tid] += 1

    queue = deque([tid for tid, deg in indegree.items() if deg == 0])
    topo_order: List[str] = []
    while queue:
        node = queue.popleft()
        topo_order.append(node)
        for nxt in children[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    if len(topo_order) != len(task_map):
        cycle_nodes = sorted(set(task_map.keys()) - set(topo_order))
        return {
            "has_cycle": True,
            "cycle_nodes": cycle_nodes,
            "project_duration_days": None,
            "critical_path": [],
            "schedule": {},
        }

    earliest_start: Dict[str, float] = {}
    earliest_finish: Dict[str, float] = {}
    for tid in topo_order:
        deps = [str(d) for d in task_map[tid].get("depends_on", []) if str(d) in task_map]
        es = max((earliest_finish[d] for d in deps), default=0.0)
        dur = float(task_map[tid].get("duration_days", 1.0))
        earliest_start[tid] = es
        earliest_finish[tid] = es + dur

    project_duration = max(earliest_finish.values(), default=0.0)
    latest_start: Dict[str, float] = {}
    latest_finish: Dict[str, float] = {}

    for tid in reversed(topo_order):
        lf = min((latest_start[c] for c in children[tid]), default=project_duration)
        dur = float(task_map[tid].get("duration_days", 1.0))
        latest_finish[tid] = lf
        latest_start[tid] = lf - dur

    schedule: Dict[str, Dict[str, float]] = {}
    critical_path: List[str] = []
    for tid in topo_order:
        slack = round(latest_start[tid] - earliest_start[tid], 4)
        schedule[tid] = {
            "duration_days": float(task_map[tid].get("duration_days", 1.0)),
            "earliest_start": round(earliest_start[tid], 2),
            "earliest_finish": round(earliest_finish[tid], 2),
            "latest_start": round(latest_start[tid], 2),
            "latest_finish": round(latest_finish[tid], 2),
            "slack_days": slack,
        }
        if abs(slack) < 1e-6:
            critical_path.append(tid)

    return {
        "has_cycle": False,
        "cycle_nodes": [],
        "project_duration_days": round(project_duration, 2),
        "critical_path": critical_path,
        "schedule": schedule,
    }


def monte_carlo_throughput(
    remaining_items: int,
    historical_sprint_throughputs: Sequence[int],
    trials: int = 5000,
    seed: Optional[int] = 42,
) -> Dict[str, Any]:
    """Run Monte Carlo simulation to estimate P50/P80/P95 sprint counts for remaining work."""
    if remaining_items <= 0:
        return {"p50_sprints": 0, "p80_sprints": 0, "p95_sprints": 0, "trials": trials}
    valid_samples = [int(x) for x in historical_sprint_throughputs if int(x) > 0]
    if not valid_samples:
        raise ValueError("Provide at least one positive historical sprint throughput value.")

    rng = random.Random(seed)
    results: List[int] = []
    for _ in range(trials):
        done = 0
        sprints = 0
        while done < remaining_items and sprints < 500:
            done += rng.choice(valid_samples)
            sprints += 1
        results.append(sprints)

    return {
        "remaining_items": remaining_items,
        "trials": trials,
        "mean_sprints": round(sum(results) / float(len(results)), 2),
        "p50_sprints": int(round(compute_percentile(results, 50))),
        "p80_sprints": int(round(compute_percentile(results, 80))),
        "p95_sprints": int(round(compute_percentile(results, 95))),
    }
