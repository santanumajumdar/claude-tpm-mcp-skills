"""Mermaid.js diagram builders for architecture and dependency graphs."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence, Tuple


def _safe_id(raw: str) -> str:
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in raw)


def build_dependency_flowchart(
    edges: Sequence[Tuple[str, str]],
    critical_nodes: Optional[Iterable[str]] = None,
    direction: str = "LR",
) -> str:
    """Render a Mermaid flowchart highlighting critical-path nodes."""
    crit_set = set(critical_nodes or [])
    lines: List[str] = [f"flowchart {direction}"]
    seen_nodes: Dict[str, str] = {}

    for src, dst in edges:
        s_id = _safe_id(src)
        d_id = _safe_id(dst)
        seen_nodes[src] = s_id
        seen_nodes[dst] = d_id
        lines.append(f'    {s_id}["{src}"] --> {d_id}["{dst}"]')

    if crit_set:
        lines.append("    classDef critical fill:#dc2626,stroke:#991b1b,color:#fff,stroke-width:2px;")
        for node in sorted(crit_set):
            nid = seen_nodes.get(node, _safe_id(node))
            lines.append(f"    class {nid} critical;")

    return "\n".join(lines)


def build_c4_diagram(
    system_name: str,
    actors: Sequence[str],
    containers: Sequence[Tuple[str, str]],
    external_systems: Sequence[str],
) -> str:
    """Render a clean Mermaid C4-style container flowchart from parsed PRD entities."""
    lines: List[str] = ["flowchart TB", f'    subgraph System["{system_name}"]']
    for cname, tech in containers:
        cid = _safe_id(cname)
        lines.append(f'        {cid}["{cname}\\n({tech})"]')
    lines.append("    end")

    primary_cid = _safe_id(containers[0][0]) if containers else "api_gateway"
    for actor in actors:
        aid = _safe_id(actor)
        lines.append(f'    {aid}(("{actor}")) --> {primary_cid}')

    for ext in external_systems:
        eid = _safe_id(ext)
        lines.append(f'    {primary_cid} --> {eid}["{ext} (External)"]')

    return "\n".join(lines)
