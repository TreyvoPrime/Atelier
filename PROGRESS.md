# Atelier handoff for Gemini Hydrogen

## Operate the engine

From the Atelier root in PowerShell, use the existing .venv. For a fresh Windows checkout, create it with Python 3.11 and install the verified dependencies. FFmpeg with libx264 must be on PATH.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r docs/windows-lock.txt
```

Copy a committed template, edit the copy, validate, preview, and inspect the preview before rendering final. Use new output directories for each render.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
Copy-Item benchmarks/scene-arrival.json build/my-scene.json
notepad build/my-scene.json
.venv/Scripts/python -m production.scene build/my-scene.json --validate
.venv/Scripts/python -m production.scene build/my-scene.json --output build/my-preview --quality preview
.venv/Scripts/python -m production.scene build/my-scene.json --output build/my-final --quality final
```

Each render writes numbered PNGs and scene.mp4. Use benchmarks/scene-sunset.json for a portrait template. The default is 12 fps. Use whole-second durations and make the sequence total equal the shot duration. See [production fields](docs/production.md) and the IDs in production/catalog.json. The licensed VRoid benchmark is fetched by its pinned SHA-256 and cached under .cache/assets.

## What exists

The scene CLI validates JSON before loading Blender. The catalog resolves characters, background plates, cameras, lights, expressions and clips. Asset manifests bind the persistent mesh, skeleton and morphs. The performance layer samples timed curves, eases between clip poses and applies rig controls. Stock Blender 4.5.3 EEVEE renders the cel-shaded character against a composited plate. FFmpeg assembles the output. Preview is 384 × 240 and final is 768 × 480.

The approved hero still, angle matrix, six-second sunset portrait and six-second arrival are in benchmarks/. The last development session passed 13 tests and reproduced the approved still byte-for-byte.

## Edit boundaries

Hydrogen can create scene copies, select registered IDs, adjust timing within the schema and render to build/. For assigned development, add reviewed clips, bindings and presets as new data entries. Treat engine/, materials/, geometry/, import and licensing logic, the scene contract, asset pins and approved media as protected baselines. Change them only for an assigned engine task with focused regression evidence. Archive new outputs under a new name until reviewed.

## Known limitations

The arrival has no stance-foot lock or collision. Feet can slide and the planted turn is stiff. Projected contact shadows are a 2D approximation. The smile is subtle at full-body scale. Gaze uses authored rotations, the fringe can hide the near eye, and collar shadows retain some baked contrast. Backgrounds have no parallax. Hair and cloth use mapped bone motion. The pipeline has exercised one character rig. Render retries require a fresh directory.

## Next development session

1. Add stance-foot locking or integrate a cleared walk-and-stop clip. Compare the existing arrival under the same camera.
2. Improve stop and turn weight transfer and validate transitions around foot contact.
3. Add bound object-target gaze with coordinated head and eye limits.
4. Validate the binding and expression pipeline on a second licensed or original rig.
5. Refine projected contacts and local cloth, fringe and outline stability against the approved renders.

## The Letter • December 13

See [reproduction steps and limitations](docs/letter.md). The working copy uses the creator's private library. Start from build/letter/stage.blend or the numbered checkpoints. Use the contact sheet, inspection, sequence diagnostics and technical review together. Keep this non-canonical study out of Part 01 and preserve creator review before promotion.

## Performance score v1

Use docs/performance-score.md for the cached-stage compiler, limitations, reproduction steps and latest checkpoint. The original movie is pinned and backed up. Keep the new clips review-only. The capital study is separate from the original Radawn draft.


## Experimental Core 3.0 review

Read docs/core-3.md before using the atelier-core-3 branch. Run the approved local review bridge in a detached checkout. Canonical event commits require explicit creator review; compiled job graphs do not imply actual Blender stage handlers are registered. Preserve existing production baselines.


## Synapse experimental review

Use the project-synapse branch in a reviewed detached checkout. Read docs/project-synapse.md, run the fixed review bridge, then `python -m production.synapse benchmark --out build/synapse-benchmark-01`. The local workspace shows measured planning results. For real scenes, bind a pinned Core world snapshot and use explicit working-copy Blender observations before recording real preferences. Planning receipts do not authorize delivery.


## Experimental ward generation

Read docs/architecture-generation-v2.md on architecture-generation-v2. Review actual native Forge stage and diagnostics before using layout_version=2 in a private production. Do not bypass validation or reuse approved output paths.


## Genesis V3 review

Read docs/environment-v3.md and run the new tests before using experimental city plans.


Review docs/environment-v3-expansion.md and run the fixed environment test suites before rendering the synthetic monumental fixture. No artistic approval yet.


## Genesis IV local review

Use a reviewed detached project-genesis-v4 checkout. Read docs/environment-v4.md, execute the fixed tests, then run the bounded synthetic three-view benchmark. Review native failures, matched images and actual triangle/render metrics before promoting. Preserve approved media and private production state.

Genesis IV matched evidence gate: three additional synthetic comparison tests passed (32 total isolated tests). Native reports now pin plan, stage and images and capture settings. Actual comparison renders still pending.


## Virtuoso I first slice

Five planning routes and one experimental native review adapter implemented. Fifteen isolated tests passed; surface edit reused four of five operations with matching fresh artifact hashes. Full native render and approval pending.

- Virtuoso planning expansion: 12 planning routes plus the research-only native review; 22 isolated tests passed, including selective camera changes and fail-closed technical diagnostics. Full repository and Blender qualification remain local gates.

Virtuoso approval pin and native evidence verification: 29 isolated tests passed. Use the reviewed compile approval_digest with --expected and --execute; no native qualification or artistic approval yet.


## Accelerator I initial checkpoint

Incremental Core queue and measured Virtuoso runs; explicit optional device/encoder qualification, pinned per-session DINOv2 feature cache, accepted-minute economics and verified-camera local diagnostics. 24 isolated tests passed. Synthetic 48-job verification: 1176 to 48 reads, identical receipt hashes, 8.33x median runtime speedup. Actual GPU/NPU, model, Blender, complete repository and cost-per-accepted-minute validation pending. See docs/project-accelerator.md.

## Project AUREL — experimental anime look

See docs/project-aurel.md. Opt-in matched still comparisons with explicit material roles, optional authored face threshold maps and selective Freestyle contours. Five pure-Python tests passed; native Blender and visual qualification remain outstanding. No baseline or final renderer changed. Keep Accelerator token and cost targets in force.

## AUREL 2 — cinematic look review

See docs/project-aurel-2.md. Opt-in head-relative face light, authored hair mask, pigment, light mood gains, mist compositing, native bounded scattering, expression corrective blending, exposure authoring and stationary-mask flicker repair. Five isolated math/NumPy tests passed. Blender adapters and visual comparisons remain unqualified; preserve existing production and Accelerator targets.


## DraftWire V1 — structural review

See docs/project-draftwire.md. CPU SVG feature/silhouette X-ray views, world-space evaluated geometry, bounded BVH collision candidates, declared support probes and clearance lower bounds. Six isolated pure tests passed; native Blender smoke and private stage review pending. No change to final renderer, assets or approved stages; no claimed speedup yet.


## DraftWire V2 — Structural Intelligence

See docs/project-draftwire-v2.md. Opt-in observed support graph, authored surface anchors, swept actor bounds and sampled route support, near/planar intersection candidates, structural SVG overlay and advisory repair/shot triage. Eight isolated algorithm tests passed. Native synthetic and private-stage qualification pending. No automatic edits, final renderer change, production approval or measured speedup.


## DraftWire V3 — Autonomous Correction first slice

See docs/project-draftwire-v3.md. Discover candidate supports for authorized static props, compile hash-pinned bounded drop proposals, and trial one repair on a separate candidate stage with before/after mesh and V1/V2 audit gates. Advisory stage invalidation receipt, no automatic render reuse. Eight isolated pure tests passed; native smoke and private-stage qualification pending. No approved stage or final renderer modified.


## Accelerator V3 — resumable full-quality review

See docs/project-accelerator-v3.md. Approval-pinned stage, frame and encoded shot content cache, explicit render-call budgets, interruption recovery, media integrity and pixel-signature comparison. Ten isolated tests passed including real FFmpeg. Synthetic 96-frame repeat 1.344 s to .010 s with identical cached frames/clips. Native Blender qualification, first-render acceleration and cross-stage reuse remain pending. No delivery or main promotion.


## Reserve portrait production intake

See docs/reserve-migration.md. Opt-in 9:16 30-fps format, local pinned asset/audio preflight, separate review-board adapter for a prepared native stage and portrait Accelerator V3 presets. Seven isolated format/intake tests passed. Native execution, old project asset transfer, animal rig/animation qualification and real Part 9 production remain pending. Existing production approval gates and legacy format defaults preserved.


## Sequence FX — Reserve action-cinema preparation

See docs/sequence-fx.md. Shot-bounded decorative ripples, halos, glimmers and ribbons, deterministic local cue compilation, explicit budgets and pinned candidate stage bake. Seven isolated compiler tests passed. Blender adapter, creature animation, world staging and Part 9 footage remain unqualified. No final production changes or measured speedup.


## Reserve RC1 — Part 9 candidate

See docs/reserve-rc1.md. Draft 32-shot/2940-frame timing, pinned reusable world/performance/crowd collections, boundary visibility, bounded footprint validation, SRT/ASS presentation and decorative canopy geometry. Ten isolated pure tests passed; native stage adapter syntax compiled. Native instance/FX behavior and actual production still require local qualification. No final renderer or approved media modified, no measured first-render speedup.


## Accelerator V4 — Unity Graph candidate

See docs/project-accelerator-v4.md. Demand-selected JSON dependency graph, exact operation deduplication, output-hash change cutoff, persistent verified local receipts, approval/new-call budgets, 13 fixed catalog operations, V3 byte replay without native evaluation, matched attempt economics and advisory test impact. 25 isolated tests passed; on 16 identical DraftWire requests over 600 synthetic boxes, median paired wall speedup 13.01x cold deduplicated / 63.02x warm, identical results (3 trials; no native or AI cost inference). Full catalog/CLI integration, private native rendering, Sona generator adapters and per-domain 5x qualification remain pending. No main promotion, paid dependencies or final-render changes.


## Accelerator V6 — Overdrive and Lakstin preparation candidate

See docs/project-accelerator-v6.md. V4-compatible bounded CPU scheduler, per-run persistent process workers, inline fallback, explicit payload admission, pinned shot-ordered asset byte staging, overlapping independent preparation, workload-specific tuning and adaptive exact DraftWire broadphase. Lakstin graph derives its original 16 lots and verifies provisional envelopes without changing the source spec. 18 new tests + 25 V4 regressions passed. Five synthetic sparse geometry trials: median 414.27x exact kernel speedup; three independent four-worker cold trials: median 0.978x, no parallel speedup claim. Full CLI registry/tuning and native Blender/GPU/NPU remain unqualified; no VRAM control or native render/audio overlap, no native scene created, no paid dependencies or main promotion.


## Accelerator V7 — cold native construction/render candidate

See docs/project-accelerator-v7.md. Opt-in bulk terrain topology/smoothing/UV construction in the existing Kit/Cinema path, separate build timing, identical-plan board comparison, approved-stage cold batch render qualification with exact sample pixels and qualification-overhead gate, full-shot candidate receipt using V3 encoder/technical checks. Nine isolated pure tests passed and new native adapter syntax compiled; no Blender/bpy available, native mesh and render speed/quality/cost unverified. No reduced samples or frame cadence, new paid dependencies, main promotion, or existing production approval changes. Default native routes remain unchanged.


## Accelerator V8 — Revision Intelligence candidate

See docs/project-accelerator-v8.md. Bounded dependency-closed revision capsules, explicit acknowledged record references with exact reconstruction, precondition/allowlist scalar data patches, advisory attempt/usage stop gate and local exact pixel change diagnostics. 13 isolated tests passed; syntax and CLI pin/patch smoke passed. Synthetic five-revision context traffic 2,066,085 -> 55,435 bytes (self-contained required records) -> 12,691 bytes (verified receiver-held records). Serialized byte proxies only, no measured Codex allowance, tokens, spend or native production savings. Preserve source/rights/locked canon, established validation and native approval. Full live Lakstin and regression qualification pending; no new paid dependencies or main promotion.


## Accelerator V9 — autonomous native optics revision candidate

See docs/project-accelerator-v9.md. Approval-pinned local working-copy optics edit runner batches existing lens/aperture/shift changes, verifies evaluated values, saves/reopens a candidate, renders a complete same-settings board, runs normal inspection, and returns concise pixel deltas/blockers without automatic AI calls or retries. 11 isolated V9 + 13 V8 tests passed, adapter syntax compiled. No native Blender qualification or actual production cost/speed/quality measurements; restricted non-blockout Cinema stages only, no arbitrary scene rebuild, asset regeneration, automatic artistic approval or main promotion. Preserve normal fallback and full delivery gates.


## Accelerator V10 — Project Frugal candidate

See docs/project-accelerator-v10.md. Strict JSON directives batch six existing camera/static light/material property operations, preserve source and stage quality settings, request no asset regeneration, perform full board review and inspection, record native edits and exact artifact receipts, reuse identical technically passing candidates, and block unsupported/failed repeated requests without automatic AI calls. 17 isolated tests passed, syntax/catalog smoke passed; mocked five identical requests invoke native handler once, not a measured native or quota result. Native Blender and full regressions pending; custom stage restrictions apply. Static edit metadata requires reconciliation on full rebuild. DraftWire repair, broader native generation, USS/Sona adapters and real usage qualification remain pending. No new mandatory paid dependencies or main promotion.


## Accelerator V11 — Procedure Engine candidate

See docs/project-accelerator-v11.md. Ten fixed parameterized controls (including four new static light/material bindings in V10), bounded explicit target sets, set/scale expansion from reviewed plan or locally captured native values, canonical batching, no-op filtering and one approval-pinned V10 delegation with its verified reuse/failure gates. 14 isolated V11 + 17 V10 tests passed; syntax/catalog smoke passed; native delegation mocked. Native Blender, full repository regression, actual Codex cost/speed/quality and Lakstin qualification pending. Existing full review and quality preserved, no automatic AI/paid calls, new paid dependencies or main promotion. Placement correction and USS/Sona adapters remain pending.
