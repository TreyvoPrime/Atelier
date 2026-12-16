# Project Synapse — research implementation v1

Synapse is an opt-in intelligence and evidence layer over Core 3.0, not an alternate world database, renderer or autonomous AI director. The creator reported the predecessor's local tests passed; the remote author did not receive those logs. Main and approved productions are not changed.

## Implemented architecture

- `studio.synapse`: typed input domains, explicitly declared reads and dependencies, immutable alternatives pinned to baseline digest, choices/range restrictions, mandatory global and exact-scope canon/constraints, dependency-closure context capsules, optional lexical capability retrieval, measured discrepancy records and cost/risk/information prioritization.
- `studio.synapse_evidence`: project explicit entity references from an existing Core SQLite snapshot, verify the pinned snapshot hash, compare real image hashes and matched observation metadata, preserve explicit human reviews as content-addressed records and adapt RGB preferences to the existing Ascension pairwise ranker. No automatic canon commit or artistic promotion.
- `production.synapse` and `production.synapse_departments`: eight fixed planning handlers registered with the existing Core artifact runtime: camera proposals, camera diagnostics, effect envelopes, authored audio windows, world schedules, rig-binding qualification, motion timing and workload estimates.
- `production.synapse_perception`: local working-copy Blender capture of evaluated transforms, bounding boxes, projected corner counts, camera, joints and optional beauty PNG; explicit entity/asset bindings and stage hash. No source blend saved. No private files uploaded. Depth, normal, semantic-mask and motion-vector pixels and occlusion measurement are explicitly unavailable in this version.
- `production.synapse_review`: bind, compare, record, learn and prioritize CLI; paired actual-image HTML workspace, toggleable projected bounds, measured image differences and provenance. Rectangles are geometric approximations, not segmentation masks.
- `production.remote_review`: four added fixed Synapse test jobs.

All executable adapters call reviewed Python functions, never command strings from a manifest. The compiler's declared reads must be complete. Unknown stages remain unsupported; a successful planning artifact is not a successful Blender render. The spec's code and world pins are supplied by the operator; world binding checks the actual ledger, while arbitrary external asset/model provenance remains operator-attested. Canon input projection is not a new authority.

## Quick start

From a reviewed detached checkout using the existing Atelier Python environment:

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force build | Out-Null
& $py -m production.synapse benchmark --out build/synapse-benchmark-01
Start-Process build/synapse-benchmark-01/workspace.html
& $py -m production.synapse context build/synapse-benchmark-01/spec.json shot-00:camera --budget 12000 --out build/camera-context.json
```

Use fresh output paths. Benchmark contains synthetic camera/effect/audio planning, not a private production. Context can also load the existing knowledge library via `--registry PATH`, reading the registry JSON's capabilities. Capsule byte budget covers canonical payload, not the enclosing metrics fields or model tokens.

For a real manifest, define named inputs with domain, scope, value and optional explicitly reviewed edit rule (`choices` or numeric `min`/`max`). Define each job with scope, stage, reads and deps; add manual:true for a human review gate. Bind approved world state with `production.synapse_review bind SPEC DATABASE REFERENCES --out BOUND`, where references JSON maps scopes to lists of ledger entity IDs. Set the spec world_revision to the ledger snapshot hash first. Do not place real canonical data in Git. Use `production.synapse branch SPEC CHANGES --expected BASELINE_HASH --out ALTERNATIVE`; changes JSON maps input IDs to replacement values. The resulting object contains the candidate spec and compiled plan. Run a reviewed candidate spec via `production.synapse run SPEC --cache CACHE --max-jobs 20`; no arbitrary handlers are loaded. Core review gates remain explicit.

## Actual local visual evidence

Use working copies of stages, not an approved original. The bindings JSON maps stable entity IDs to objects and revisions, e.g. {"subject":{"object":"ActualMeshName","asset_revision":"approved-r1"}}. Use the actual baseline and alternative spec digests as --revision, and the bound ledger hash as --world-revision. Capture the same shot and frame on both working copies:

```powershell
& $py -m production.synapse_perception --blend "C:\path\baseline-copy.blend" --bindings build/bindings.json --output build/before --revision BASELINE_HASH --world-revision WORLD_HASH --shot shot-00 --frame 24 --percent 30 --render
& $py -m production.synapse_perception --blend "C:\path\candidate-copy.blend" --bindings build/bindings.json --output build/after --revision CANDIDATE_HASH --world-revision WORLD_HASH --shot shot-00 --frame 24 --percent 30 --render
& $py -m production.synapse_review compare build/before build/after --out build/comparison.json --html build/comparison.html
Start-Process build/comparison.html
```

Substitute real paths and hashes. Omit --render for geometry-only inspection. Camera/lens and light changes must actually be applied on the work copy by the existing studio workflow; the Synapse proposal does not itself alter the Blender stage. Compare enforces matching world, shot, frame, bindings, dimensions and captured render-settings fields. It does not prove the changed stage contains only the declared intervention. Review actual footage and maintain local stage provenance. The paired workspace embeds downsampled real images: keep it private unless explicitly sharing it.

Record genuine feedback only after inspection:
```powershell
& $py -m production.synapse_review record build/reviews build/bound-spec.json build/alternative.json build/before build/after --operator Creator --choice candidate --note "Actual review rationale" --group shot-00-study --split train
& $py -m production.synapse_review learn build/reviews --out build/preference-model.json
```
The example choice is illustrative, not a suggested label. Learning requires at least five distinct training comparisons across two groups through the existing Ascension ranker. Holdout records are excluded from fitting, but a full prospective examination workflow is not yet implemented; reserve independent unseen scenes before recording exam preferences. Only RGB measurements are features here, not semantic or aesthetic understanding. The preference record is not an authenticated signature or final production approval. Preserve source evidence folders; saved records retain digests and metrics but fitting does not reopen media.

## Controlled research result

Final local run with Python, NumPy and Pillow on the synthetic 12-shot fixture:

| Measurement | Observed |
|---|---:|
| Initial planning jobs | 48 |
| Fresh candidate rebuild | 48 |
| Selective candidate execution | 2 |
| Coarse per-shot declared reads invalidated | 4 |
| Full graph serialized bytes | 23,165 |
| Context capsule payload bytes | 1,521 |
| Fresh rebuild wall time (one run) | 0.0941 s |
| Selective execution wall time (one run) | 0.00865 s |

All final artifact hashes matched the fresh candidate execution. This is 24x fewer executed jobs against a fresh cache, 2x fewer invalidated jobs against the coarse-read variant, about 15.2x smaller context payload versus the full graph, and about 10.9x observed wall-time ratio for this tiny planning workload. The full graph is an artificial unfiltered baseline, not measured operator context. These results are not estimates of render performance, token consumption or artistic quality; timings are noisy and depend on machine and filesystem. Coarse variant counts invalidations only. No visual or long-form quality improvement is claimed.

Fifteen new pure Python tests passed remotely across kernel, evidence and department suites. Synthetic Blender projection test authored, syntax-compiled, not executed because bpy is unavailable remotely. Existing local review bridge now includes all four suites; existing animation and Genesis regression status is creator-reported, not independently reviewed. No new paid calls or dependencies.

## Remaining research gates

Unify production-specific handlers for actual animation, world construction, materials, lighting, rendering and audio assembly. Expose synchronized native depth/normal/motion/instance passes with validated channel evidence, temporal perception, inference/embedding adapters, richer audience chronology, automatic capability extraction and real rendered sequence evaluation. Add durable experiment indexes, prospective holdout tests, compatibility-aware cross-department learning and real bounded scheduling; current prioritization is a transparent estimate, not MPC or enforced resource limits. Core currently keys the whole world revision, so unrelated world changes conservatively invalidate work. Verify declared reads and dependency closure in production before trusting reuse. Run a matched private Part 01 representative shot benchmark, then blind artistic comparisons; do not promote to main or re-enable rejected assets before approval.
