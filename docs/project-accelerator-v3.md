# Accelerator V3 — full-quality reuse, first slice

## Objective

Use existing approved stages and persistent models. Keep the established edit
approval and native EEVEE quality preset. Avoid generation services, model
calls, frame interpolation, frame dropping, new character generation and
automatic quality changes. First optimize repeat work; do not claim an
initial-render improvement before a matched native benchmark.

## Local operation

Use the reviewed branch and the existing Blender Python environment. Keep
one operator per cache and inputs immutable throughout each run. Obtain the
existing board approval with studio.edit. Use the same approved folder and
mode throughout the benchmark. The folder contains stage.blend, plan.json
and the usual review evidence. The runtime label must identify the actual
host, GPU and driver; change it after environment changes. Add --dependency
for every external Blender file (repeat the flag as needed). Packed data
should be part of the stage. The native path inventory is conservative;
unrecognized paths stop the job rather than falling back silently.

    .venv/Scripts/python -m studio.edit build/my-board --mode 1080p

    .venv/Scripts/python -m production.accelerator_v3 run build/my-board --mode 1080p --approved APPROVAL --cache build/accelerator-v3-cache --report build/v3-plan.json --runtime HOST_GPU_DRIVER

Planning returns exact missing and reusable frame counts, and never renders.
Inspect it and authorize the maximum number of new renders explicitly:

    .venv/Scripts/python -m production.accelerator_v3 run build/my-board --mode 1080p --approved APPROVAL --cache build/accelerator-v3-cache --report build/v3-run.json --runtime HOST_GPU_DRIVER --execute --max-renders 96

The number 96 is only illustrative; use the missing count in the plan.
On interruption use a fresh report path with the same inputs/cache. Completed
frame and clip artifacts remain valid. A zero render budget is suitable for
a fully cached repeat (an uncached clip may still require encoding).
If a worker dies holding a lock, verify it is gone before removing its lock.
Corrupt entries fail closed; inspect and quarantine them manually. A changed
stage, approval, declared external dependency, render preset, adapter or
runtime identity creates a new frame namespace. Do not edit cache receipts.
An observed change during execution invalidates the job; quarantine its
cache or choose a fresh cache root. Never mutate inputs during a render.

## Output and evidence

The stage is loaded once, and every frame is advanced in order. Only
missing frames call the renderer. Each full-size RGB/RGBA PNG is decoded,
hashed and atomically published with an integrity receipt. Original sample
count, cadence, output depth, camera and artistic stage are maintained as
in studio.edit. Shot clips use libx264 CRF17 and the usual yuv420p output;
they are cached by ordered PNG file hashes and encoder identity. The
adapter validates codec, dimensions, decoded frame count and cadence.
The report includes frame/clip cache hits, render/encode/setup and wall
times, and exact decoded PNG signatures in order.

    .venv/Scripts/python -m production.accelerator_v3 compare build/v3-run.json build/v3-repeat.json

Compare independently generated full-frame signatures as well as the warm
repeat. A separate cache root forces fresh renders. Optional --compression
changes only PNG lossless compression and gets its own job key: measure both
time and disk size, then require exact decoded pixels before considering a
change. Keep existing AUREL look applied and approved in the saved stage;
this adapter does not apply experimental AUREL recipes itself.

Reports and silent MP4 shots are review candidates only. Do not substitute
these for the existing edit/render evidence or bypass approval. Use the
normal sequencer for audio, fades and dissolves; Accelerator's existing
verified straight-cut assembler remains a separate candidate path.

## Measured local fixture

10 tests passed (9 cache/logic tests, 1 real FFmpeg encode/decode-count
test). In a single synthetic 96-frame, 640x360, 24 fps run (two 48-frame
shots, Pillow-generated frames, real FFmpeg), first execution took 1.34435 s,
repeat 0.01043 s, 96 -> 0 frame generator calls and 2 -> 0 encode calls,
identical cached decoded PNG signatures and identical encoded clip file
hashes. Timing excludes native Blender, scene load, encoder identity setup
and final assembly. This does not demonstrate a first-time Blender speedup
or actual monetary savings. Reproduce with tests/test_accelerator_v3*.py.

## Limits and next qualification

Native Blender is not available in the development environment. The adapter
is syntax/import tested, not run with bpy or private assets. Stateful
simulation/procedural modifiers, linked libraries, external volumes, dynamic
textures, multiview, borders, and sequencer stages are rejected in this first
slice. Dependency inventory is not proof of every transitive dependency;
use trusted immutable assets and qualify runtime/driver changes. Reports
contain local paths and are intended for private local use. Stage changes
conservatively invalidate all frame keys: cross-stage selective geometry
reuse, depth-correct layer reuse, GPU scheduling and first-render batching
are not implemented here. Keep the 60% model-token reduction goal separate;
these local runs invoke no model APIs, but actual token savings require
matched provider logs. Evaluate the same approved Letter stage with full
quality, cold/warm/restart timing, visual comparison and original renderer
qualification before promotion. No main-branch or production change.
