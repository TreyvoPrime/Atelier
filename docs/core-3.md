# Atelier Core 3.0 — consolidation slice

This branch extends the tested Ascension planning branch. It does not replace the approved renderer, migrate private productions, or introduce a new external service. The long-term architecture is four pillars: persistent world, compiler, runtime and verification.

## Canonical state

`studio.core_state.WorldLedger` stores a local production timeline in SQLite (WAL, append-only API, optimistic revision checks, transaction rollback and snapshots every 16 revisions). Each commit has an absolute story tick, parent hash, events, operator and evidence reference. `read(tick)` projects historical state. Keep one database per production/version; use a reviewed copy for alternate story timelines. The ledger is not an authenticated approval system, tamper-proof log, full ECS or distributed database.

Register stable entity IDs and asset revisions before actions. Explicit component events carry previous and proposed values. Relations separate legal ownership, physical possession, support and location. Physical support/possession are exclusive and support cycles are rejected. No inferred story facts, multi-party relationship graph or automatic Blender state ingestion. A director must explicitly approve the proposed events and inspect execution evidence before committing canon.

`compile_timeline` produces a completion-time narrative IR with overlapping state-write detection, initial and final state digests and explicit event times. `state_at` returns discrete narrative state, not intermediate physical poses. The legacy Genesis and Performance Score formats remain available; migration to a single IR is incomplete.

## Execution

`studio.core_runtime.compile_jobs` adapts existing Ascension plans into a dependency graph with code/world revisions, explicit topological order, global audio/assembly context and input keys. `Runtime` runs registered trusted Python handlers only; unknown stages are unsupported, failed stages do not release their dependents, and manual review requires an explicit operator and evidence artifact. Artifacts are content-addressed and rehashed on reuse. Dependency artifact digests participate in execution keys; unrelated jobs can resume independently. The API is for one local operator and byte-sized artifacts; large-media streaming, parallel workers, persistent failure status, resource enforcement, authenticated approval and OS sandboxing are not implemented. It does not automatically launch Blender or execute arbitrary manifest commands.

## Existing engine corrections

- SemanticWorld routes now use exact segment/AABB intersection against inflated static obstacles and bounded local visibility-graph search. No unsafe corner fallback. Explicit authored approach points remain authoritative; invalid endpoints now block rather than silently pass. This is not a terrain navmesh or dynamic crowd avoidance solver. Existing scenes with invalid approach points may require recalibration.
- Genesis no longer moves an actor to its final destination at movement start. It samples the planned arc-length trajectory at gaze-cue start and materializes completed movement before later cues. Conflicting movement/posture intervals reject. The plan hash includes initial world inputs, transitions and unsupported records. Attachment and seating temporal semantics still require full migration to the new IR; runtime gaze must eventually be evaluated against actual animated poses.
- Genesis performer distinguishes baked proxy cues, blocked bindings and unsupported actions; missing actor, path, seat, gaze/head, prop, hand, arm chain, receiver hand or facial shapes cannot silently count as successful. Strict mode raises on known incomplete cues; partial keys may remain, so use work copies. Baked proxies are not verified motion, and not every missing skeletal control is detected yet. Legacy carry, seating, turn, speech and physical contact need further work.
- Director candidate occlusion is unknown (null) until evaluated, not falsely guaranteed clear.

## Local CLI

From a reviewed detached checkout, use the existing Atelier Python environment. No provider credits are needed.

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m unittest discover -s tests -p "test_core*.py" -v
New-Item -ItemType Directory -Force build | Out-Null
& $py -m production.core world build/canon.sqlite
& $py -m production.core compile benchmarks/ascension-study.json build/canon.sqlite --code-revision (git rev-parse HEAD) --out build/core-plan.json
& $py -m production.core status build/core-plan.json build/core-cache
```

The fixture uses draft assets; blocked or unsupported jobs are expected. For actual production, bind approved assets, explicit world events and stage handlers. The CLI does not fabricate completion receipts. `production.core commit` takes a reviewed local events JSON array, explicit expected revision, story tick, operator and evidence; do not run against real canon until the event schema and evidence are approved.

## Evidence

Fourteen pure Python core tests passed remotely: nine state/runtime tests and five local-navigation tests. Exact Git blobs matched the tested files. Three additional Genesis integration tests are authored for local execution, not claimed passed. Existing Blender and production benchmarks have not run in the remote environment. The local review bridge adds fixed core jobs; inspect all test failures before promoting anything.

## Next consolidation milestones

1. Run the review bridge and Genesis integration checks, qualify existing fixtures, repair remaining attachment/posture semantics, and integrate evaluated per-channel animation receipts.
2. Use the ledger as the approved persistent source for scene extraction, identity variants, story/edit time and state migration.
3. Migrate Genesis, Score and Ascension through typed IR adapters and a single action registry. Keep presentation state outside canon.
4. Register actual fixed local stage handlers, stream large media, persist failures and enforce measured disk/time budgets. Retain creator approval.
5. Qualify locomotion on actual rigs; add motion matching and specialized inference only after matched evidence.
6. Optimize camera sequences using rendered previews and real preferences; replace unsupported heuristic claims.
7. Evaluate USD/OTIO interchange and future renderer/model adapters without rewriting the stable Blender backend.

No approved production or main branch is changed. No claim of artistic improvement or completed Core 3.0 migration.
