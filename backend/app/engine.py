"""Runs a pipeline graph in dependency order."""
from __future__ import annotations

import asyncio
import re
from collections import defaultdict
from typing import Any

from .fabric_client import FabricClient
from .models import NodeRun, Pipeline, RunState
from .tasks import TASKS

TEMPLATE = re.compile(r"\{\{\s*([\w-]+)\.(\w+)\s*\}\}")


class ValidationError(Exception):
    pass


def topo_levels(pipeline: Pipeline) -> list[list[str]]:
    """Group nodes into levels; nodes in the same level have no dependency on each other."""
    ids = {n.id for n in pipeline.nodes}
    indeg = {i: 0 for i in ids}
    children: dict[str, list[str]] = defaultdict(list)
    for e in pipeline.edges:
        if e.source not in ids or e.target not in ids:
            raise ValidationError(f"Edge {e.source} -> {e.target} points at a missing node")
        children[e.source].append(e.target)
        indeg[e.target] += 1
    level = sorted(i for i, d in indeg.items() if d == 0)
    levels, seen = [], 0
    while level:
        levels.append(level)
        seen += len(level)
        nxt = []
        for n in level:
            for c in children[n]:
                indeg[c] -= 1
                if indeg[c] == 0:
                    nxt.append(c)
        level = sorted(nxt)
    if seen != len(ids):
        raise ValidationError("The pipeline has a cycle; remove a connection to break it")
    return levels


def ancestors(pipeline: Pipeline, node_id: str) -> list[str]:
    """Upstream nodes, nearest first."""
    parents: dict[str, list[str]] = defaultdict(list)
    for e in pipeline.edges:
        parents[e.target].append(e.source)
    out, frontier = [], list(parents[node_id])
    while frontier:
        nxt = []
        for p in frontier:
            if p not in out:
                out.append(p)
                nxt.extend(parents[p])
        frontier = nxt
    return out


def resolve_params(pipeline: Pipeline, node_id: str, outputs: dict[str, dict]) -> dict[str, Any]:
    node = next(n for n in pipeline.nodes if n.id == node_id)
    task = TASKS[node.type]
    resolved: dict[str, Any] = {}
    for p in task.params:
        val = node.params.get(p.name, p.default)
        if isinstance(val, str):
            def sub(m):
                src, key = m.group(1), m.group(2)
                if key not in outputs.get(src, {}):
                    raise ValidationError(f"{node_id}: '{m.group(0)}' has no value (is {src} upstream?)")
                return str(outputs[src][key])
            val = TEMPLATE.sub(sub, val).strip()
        if (val in (None, "")) and p.inherit:
            for anc in ancestors(pipeline, node_id):
                if p.name in outputs.get(anc, {}):
                    val = outputs[anc][p.name]
                    break
        if val in (None, "") and p.required:
            raise ValidationError(f"{node_id}: '{p.label}' is required")
        resolved[p.name] = val
    return resolved


def validate(pipeline: Pipeline) -> None:
    for n in pipeline.nodes:
        if n.type not in TASKS:
            raise ValidationError(f"{n.id}: unknown task type '{n.type}'")
    topo_levels(pipeline)


async def run_pipeline(
    pipeline: Pipeline, client: FabricClient, state: RunState, dry_run: bool = False
) -> RunState:
    for n in pipeline.nodes:
        state.nodes[n.id] = NodeRun()
    try:
        validate(pipeline)
        levels = topo_levels(pipeline)
    except ValidationError as e:
        state.status = "failed"
        for nr in state.nodes.values():
            nr.status, nr.error = "skipped", str(e)
        return state

    outputs: dict[str, dict] = {}
    failed: set[str] = set()

    async def run_node(node_id: str):
        nr = state.nodes[node_id]
        if any(a in failed for a in ancestors(pipeline, node_id)):
            nr.status = "skipped"
            nr.logs.append("Skipped because an upstream task failed")
            failed.add(node_id)
            return
        node = next(n for n in pipeline.nodes if n.id == node_id)
        task = TASKS[node.type]
        nr.status = "running"
        try:
            params = resolve_params(pipeline, node_id, outputs)
            if dry_run:
                nr.logs.append(f"[dry run] {task.plan(params)}")
                # placeholder outputs so downstream templates resolve
                outputs[node_id] = {o: params.get(o) or f"<{node_id}.{o}>" for o in task.outputs}
            else:
                outputs[node_id] = await task.run(client, params, nr.logs.append)
            nr.outputs = outputs[node_id]
            nr.status = "succeeded"
        except Exception as e:  # noqa: BLE001 - report any failure on the node
            nr.status, nr.error = "failed", str(e)
            nr.logs.append(f"Error: {e}")
            failed.add(node_id)

    for level in levels:
        await asyncio.gather(*(run_node(n) for n in level))

    state.status = "failed" if failed else "succeeded"
    return state
