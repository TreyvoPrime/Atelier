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


## Project Fursona V1 (experimental)

See [Fursona V1](docs/project-fursona-v1.md). Added independent canine and avian review geometry, anatomical rest-bone plans, prototype skin weights, structural audit and optional isolated Blender export. No existing production assets or catalog entries changed. Native rendering, deformation qualification and artistic approval remain open. Test suite added; execution status is not established by this commit.


## Fursona V2 (experimental)

See [Fursona V2](docs/project-fursona-v2.md). Added separate regional loft construction and CPU geometry preview for the two benchmark creatures, with named OBJ/MTL exports and structural review. V1 and approved production assets remain unchanged; native rigging, mesh fusion, animation and visual approval remain outstanding.


## Fursona V3 (experimental)

See [Fursona V3](docs/project-fursona-v3.md). Added cohesive implicit creature sculpts, vertex-colored PLY exports, depth-buffered CPU review and local tests. V1/V2 and production assets remain untouched. Local checks pass; native Blender, rigging, motion and artistic qualification remain open.


## Fursona V4 (experimental)

See [Fursona V4](docs/project-fursona-v4.md). Added directional sculpted ruff and wing relief, revised anatomy, five tail plumes, vertex-color palettes and a three-band CPU preview. Four local regression tests passed; both default meshes passed connectivity and edge-incidence checks. Native rigging, visual refinement, retopology and production qualification remain open. Earlier releases and approved assets are unchanged.


## Fursona V5 (experimental)

See [Fursona V5](docs/project-fursona-v5.md). Added independent time-sampled spirit layers, emission weights, creature-local trails and particles, four intensity levels, modest sculpt refinements and CPU review previews. Six local regression tests passed; both default meshes retain one connected component and zero non-manifold edges. Wolf triangle count reduced; coarser phoenix rejected. Blender integration, rigging and production qualification remain open. Earlier releases and approved assets unchanged.


## Fursona V7 (experimental)

See [Fursona V7](docs/project-fursona-v7.md). Recovered V6 source and tests; added independently layered creature anatomy, per-component geometry checks, prototype skeletal skinning, pose diagnostics, and 4K review tools. Six local tests passed. Native Blender, intersection and deformation qualification, artistic approval and production integration remain open. Earlier releases and production assets unchanged.


## Fursona V8 — Unity candidate study (Technical Alpha)

See [Fursona V8](docs/project-fursona-v8.md). Added spatially continuous skinning, review motion clips, LODs, draft shared asset manifests, recipe-based placement and an unqualified Blender adapter. Seven V8 tests passed separately; eleven previous tests reported OK before combined run timeout. Native Blender, production motion, artistic approval and actual cross-system integration remain open. Earlier releases and production assets unchanged.
