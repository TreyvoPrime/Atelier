# Accelerator V6 — Overdrive candidate

## Scope and compatibility

The current development branch ended at V4; V6 incorporates the previously
proposed V5 work rather than assuming a separate V5 implementation. Preserve
the V4 Unity Graph, V3 native rendering, original review gates, and current
asset/scene defaults. Same development branch, not main. No paid APIs or new
mandatory dependencies.

V6 accelerates local deterministic JSON preparation. It is not a GPU
renderer, a native scene builder or a new Sona implementation.

## Eight requested capabilities

| Capability | Actual V6 implementation and qualification |
|---|---|
| Adaptive compute | CPU worker limits from allocation/affinity and available-memory observation. Existing device inventory/probes are available; GPU/NPU graph handlers are not qualified or enabled. |
| Parallel execution | Dependency-aware process pool, 1–8 workers, ready-node scheduling, in-flight deduplication and one coordinator publishing verified V4-compatible results. One-worker inline route avoids process startup. |
| Predictive asset loading | Authored shot/frame lookahead, pinned byte sizes/digests, duplicate-byte elimination and concurrent local staging under a byte budget. Not Blender importing, OS read-ahead guarantees or GPU residency. |
| Persistent workers | Spawned processes reuse their trusted registry during the graph run. No cross-run daemon or persistent Blender sessions. |
| Memory intelligence | Available CPU memory check, serialized payload/reservation admission, capped retained values. Estimates, not hard OS RAM caps or VRAM management. |
| Geometry acceleration | Adaptive three-axis AABB sweep using heap counts, exact original X-check count, preserved original budget and pair semantics. The original DraftWire kernel remains available. Not native BVH or renderer acceleration. |
| Asynchronous production | Prepare overlaps independent CPU graph work and local file staging. Neither operation depends on the other; no render/encode/audio overlap yet. |
| Performance autotuning | Compare 2–3 worker configurations over 2–3 cold trials, count startup, compare all node/target hashes, select lowest median wall time. Workload-specific CPU tuning; full registry/CLI tuning needs local qualification. |

V6 uses V4 keys for unchanged existing handlers and runtime. New operations
have distinct implementation pins. The parent holds the cache lock and
workers only return canonical values. The admission limit is an approximation
for serialized arguments, values and explicit per-worker reserves, not a
guarantee against OS memory pressure. Keep source code and inputs immutable
throughout a run; don't clear locks without confirming no worker is active.
No arbitrary recipe code, hidden network work or approval bypass. A failed
or budget-stopped run retains successfully published valid results.

## Lakstin preparation

The original productions/roses/lakstin.json is unchanged. Its existing
layout is an agricultural village with locked seed, layout fields, one/two
storeys and the Commons well. Generate a planning graph directly from that
file, rather than duplicating canon. Envelope heights are explicitly
provisional review inputs, not changes to the town's canon or actual meshes.

In a current local checkout (Windows PowerShell):

    .venv/Scripts/python -m production.accelerator_v6 hardware
    .venv/Scripts/python -m production.accelerator_v6 lakstin-spec --floor-height 3 --roof-height 1.5 --out build/lakstin-v6-graph.json
    .venv/Scripts/python -m production.accelerator_v6 plan build/lakstin-v6-graph.json --workers 1 --payload-mb 128 --worker-mb 64 --out build/lakstin-v6-plan.json

Inspect the exact digest. Then use the same limits and graph:

    .venv/Scripts/python -m production.accelerator_v6 run build/lakstin-v6-graph.json --workers 1 --payload-mb 128 --worker-mb 64 --cache build/v6-cache --approve DIGEST --max-new 4 --out build/lakstin-v6-review.json

The graph builds the existing layout, derives provisional flat parcel
envelopes, runs fast broadphase and emits a review handoff. The local
isolated test used exact repo source blobs and confirmed 16 parcels, no
provisional envelope overlaps and unchanged layout fingerprint. This is
not actual terrain, building placement, rig, material or artistic validation.

Use the existing local scene pipeline after reviewing the graph. Review the
existing lakstin-assets.json, lakstin-cinematic-assets.json and
lakstin-cinematic-demo.json; the latter is a pre-existing study with its own
authored look, not a new episode scene or final Lakstin asset. Preserve
actual licenses, original asset files and creator-approved appearance.
The original native preview path remains available:

    .venv/Scripts/python -m studio.cinema productions/roses/lakstin-cinematic-demo.json build/lakstin-study --quality preview

Use DraftWire for actual geometry, contact and camera checks. Native
Blender and local asset availability still require qualification. Use
Accelerator V3 for the reviewed stage and final frame cache; V6 does not
replace its native production approval. Never rerender based on a guessed
cost reduction.

## Asset staging and independent preparation

Make a private JSON array with one record per real locally approved file,
each containing path (relative to the explicitly supplied root), sha256
(actual SHA-256), bytes (actual file size), needed_at (authored frame).
Use the existing provenance/licensing manifest separately. Staging does not
establish rights. Prefer self-contained packed assets; a byte copy does not
resolve external textures, linked libraries or path-relative dependencies.
Entries are ordered by needed_at. Only selected distinct byte blobs are
copied/verified; skipped entries need separate review. Cache uses hash names
and should be outside the source root. There is no automatic eviction.

    .venv/Scripts/python -m production.accelerator_v6 asset-plan build/local-asset-pins.json --root LOCAL_ASSET_ROOT --frame 1 --horizon 120 --max-bytes 500000000 --out build/asset-plan.json
    .venv/Scripts/python -m production.accelerator_v6 asset-stage build/asset-plan.json --cache build/v6-asset-cache --approve ASSET_DIGEST --workers 2 --out build/asset-stage.json

Alternatively run the graph and independent I/O concurrently with both
approved digests:

    .venv/Scripts/python -m production.accelerator_v6 prepare build/lakstin-v6-graph.json --workers 1 --payload-mb 128 --worker-mb 64 --cache build/v6-cache --approve GRAPH_DIGEST --max-new 4 --asset-plan build/asset-plan.json --asset-cache build/v6-asset-cache --asset-approve ASSET_DIGEST --io-workers 2 --out build/lakstin-preparation.json

A result is not automatic permission to import or promote assets. Use
reviewed source/import routes and independently verify all native inputs.
No renderer/encoder/audio native scheduling has been added.

## Tuning and measured results

Run the fixed test suites and reproducible benchmark:

    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v6.py"
    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v4*.py"
    .venv/Scripts/python -m benchmarks.accelerator_v6_benchmark

18 isolated new tests and 25 V4 regression tests passed (43 total).
Tests exercised real spawned processes with trusted fixture dispatch, V4
cache compatibility, deduplication, output cutoff, budget/resume,
corruption, memory admission, 120 randomized geometry comparisons,
touching/degenerate cases, original budget preservation, pinned byte
staging, overlapping independent operations, and Lakstin's exact
existing layout with a restricted fixture registry. New adapter syntax
compiled. The entire CLI registry and tuning path have not been exercised
on a complete native checkout; actual Blender, GPU/NPU and asset imports
are unavailable in the development container.

See benchmarks/accelerator-v6-measured.json: five actual DraftWire kernel
trials on 1,000 deliberately axis-separated synthetic boxes, preserving
499,500 original X-checks as a reported count and identical empty pair
lists. Median paired speedup 414.27x on this favorable sparse workload;
not representative of dense scenes or full geometry processing.

Three trials of four independent 950-box original-kernel graph jobs,
including process startup/cache writes: median paired parallel speedup
0.978x (slightly slower). All exact outputs match. This is why the
one-worker inline route exists and measurement determines the setting.
No claim of a 5x first-render, general parallel or studio-wide speedup.

Use a representative local graph and only configurations that fit your
hardware. For example, if hardware reports at least two workers:

    .venv/Scripts/python -m production.accelerator_v6 tune build/lakstin-v6-graph.json --configs 1 2 --payload-mb 512 --worker-mb 64 --max-new 4 --scratch build/v6-tuning --repeats 2 --out build/v6-tuning-report.json

Tuning uses separate temporary caches, never changes production quality
and never selects an unqualified GPU/NPU route. Rerun the approved plan
with the selected setting. If a larger worker pool is slower, prefer one
worker. Keep V4's per-domain matched accepted-task qualification and
actual cost ledger for any claims of broad 5x improvement.

## Release boundary

This is additive CPU and preparation infrastructure. Native Blender
scene construction and rendering, true persistent native workers, GPU
and NPU compute dispatch, VRAM-aware residency and full asynchronous
production pipeline remain separate qualification and implementation
work. No Lakstin 3D scene or final video has been created by this update.
