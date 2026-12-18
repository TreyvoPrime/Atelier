"""Pure-Python Universal Scene Compiler (USC) DAG scheduler & cache invalidator.

Orders Atelier build stages across all 5 pillars into deterministic parallel waves,
detects dependency cycles, and computes transitive cache invalidation sets.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Mapping, Sequence


@dataclass(frozen=True)
class StageNode:
    stage_id: str
    pillar: str
    depends_on: tuple[str, ...] = ()
    inputs_hash: str = ""


def compute_stage_cache_key(
    stage: StageNode,
    upstream_keys: Mapping[str, str] = (),
) -> str:
    """Compute a deterministic SHA-256 cache key incorporating upstream stage keys."""
    dep_map = {}
    if isinstance(upstream_keys, Mapping):
        dep_map = {dep: str(upstream_keys.get(dep, "")) for dep in sorted(stage.depends_on)}
    payload = {
        "stage_id": stage.stage_id,
        "pillar": stage.pillar,
        "inputs_hash": stage.inputs_hash,
        "upstream": dep_map,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def plan_execution_waves(stages: Sequence[StageNode]) -> list[tuple[str, ...]]:
    """Topologically sort USC stages into deterministic parallel execution waves."""
    stage_map: dict[str, StageNode] = {}
    for stage in stages:
        if stage.stage_id in stage_map:
            raise ValueError(f"Duplicate stage_id: {stage.stage_id}")
        stage_map[stage.stage_id] = stage

    for stage in stages:
        for dep in stage.depends_on:
            if dep not in stage_map:
                raise ValueError(f"Stage '{stage.stage_id}' depends on unknown stage '{dep}'")

    remaining = set(stage_map.keys())
    completed: set[str] = set()
    waves: list[tuple[str, ...]] = []

    while remaining:
        ready = sorted(
            sid
            for sid in remaining
            if all(dep in completed for dep in stage_map[sid].depends_on)
        )
        if not ready:
            cycle_members = sorted(remaining)
            raise ValueError(f"Dependency cycle detected among stages: {cycle_members}")
        waves.append(tuple(ready))
        completed.update(ready)
        remaining.difference_update(ready)

    return waves


def find_invalidated_stages(
    stages: Sequence[StageNode],
    changed_stage_ids: Sequence[str],
) -> tuple[str, ...]:
    """Return the sorted transitive set of stages invalidated by upstream changes."""
    waves = plan_execution_waves(stages)
    dependents: dict[str, list[str]] = {s.stage_id: [] for s in stages}
    for s in stages:
        for dep in s.depends_on:
            dependents[dep].append(s.stage_id)

    invalidated = set(changed_stage_ids)
    # Propagate forward in topological order
    for wave in waves:
        for sid in wave:
            if sid in invalidated:
                for child in dependents[sid]:
                    invalidated.add(child)

    return tuple(sorted(invalidated))
