# Accelerator V9 — Autonomous Revision candidate

## Priority: cost per accepted result

V9 connects V8's guarded revision data to native working-copy scene edits,
existing storyboard rendering, inspection and concise results. The objective
is to avoid having a model rewrite production code or regenerate a complete
environment for routine camera changes. No additional paid services,
dependencies or automatic AI calls. The broader target remains at least
fivefold improvement in actual accepted production work, not a verified
achievement. Preserve existing resolution, samples, cadence and review gates.

This first native adapter is deliberately narrow: existing perspective lens,
aperture (only where DOF already exists), horizontal shift and vertical shift.
All changes must refer to existing fields and exact current values, and can
be batched across shots. No arbitrary scripts, camera movement changes, asset
placement, new geometry, material/lighting changes, creature edits, timing
changes, Sona integrations or automatic artistic approval. Those require
separate adapters and qualification. No full environment rebuild is invoked
by this route.

## Local workflow

Start from the latest reviewed Cinema board, not a raw FBX or unreviewed
blend file. Use an existing preview or final non-blockout stage with
matching plan, single scene, supported timeline and camera markers.
The source must have passed technical review. The operator must establish
that this is a normal stage, without camera-dependent lighting or custom
profile requirements. Plans declaring lighting_mode, art_direction or audio
are rejected in this initial adapter. V3's native restrictions apply:
unsupported procedural/stateful modifiers, unpinned external resources and
other unsupported scene configurations stop execution. This may exclude
some real Lakstin stages. Use the established full route when ineligible.

Obtain the canonical plan digest locally:
 
    .venv/Scripts/python -m production.accelerator_v8 pin build/REVIEWED_BOARD/plan.json

Prepare a private request (replace IDs, values and budgets with the actual
reviewed plan, and obtain creative approval for the requested edits):
 
    {
      "expected_plan": "REPLACE_WITH_CANONICAL_DIGEST",
      "edits": [
        {"shot": "shot-001", "field": "lens", "before": 35, "after": 50}
      ],
      "max_panels": 2,
      "max_frames": 240
    }

The before/after numeric types must match the source JSON type.
The example is not a proposed change to Lakstin's artistic direction.
Maximum 32 edits, 80 panels and 7,200 timeline frames; the requested
budgets must cover the whole existing board and timeline. These are not
time, memory or provider-usage guarantees. All shots are re-reviewed,
including unchanged shots. No partial board is promoted.

    .venv/Scripts/python -m production.accelerator_v9 plan build/REVIEWED_BOARD build/revision-request.json --runtime HOST_GPU_DRIVER

Inspect the compiled summary and exact approval digest. Execute the
same request and runtime (repeat the same --dependency arguments if
external resource paths were declared):

    .venv/Scripts/python -m production.accelerator_v9 run build/REVIEWED_BOARD build/revision-request.json --runtime HOST_GPU_DRIVER --approve DIGEST --out build/lakstin-v9-candidate

The runner verifies the existing review evidence, stage and director
timeline; checks actual evaluated optics over affected shot ranges;
updates only the approved camera properties on an in-memory working
copy; writes a new candidate stage and plan; reopens and verifies persisted
values and external dependencies; renders all board panels at the existing
stage raster/settings; generates pixel delta diagnostics and the existing
inspection/board records; rechecks source pins and provenance sidecars;
and emits revision-result.json. Source assets and the original stage are
not overwritten. The resulting full board is still an artistic review
candidate, not a delivery authorization.

A failed run exits nonzero with a bounded blocker message, does not
automatically retry or regenerate assets, and may leave partial candidate
files. Treat any folder lacking a successful revision-result.json as
incomplete; do not use its files for production. Record actual failures
with V8's gate and avoid repeating the same unmodified request. Do not
bypass the V3 stage checks. A source/sidecar change prevents a valid final
receipt. Source/model dependency declarations must be complete; the runtime
label is operator supplied. Native scene safety and file-remapping behavior
remain to be qualified locally.

The result reports changed shots, panel count, exact pixel-change counts
and bounding boxes, technical blockers and elapsed wall time. It does not
measure subjective quality; review actual images and affected motion.
Use the usual normal technical/artistic delivery approval and renderer for
final footage. No final frame cache or edit evidence is promoted by V9.

## Tests and qualification

Eleven isolated V9 tests and thirteen V8 regression tests passed in a
Python container. New native adapter syntax compiled. Tested source blob
hashes were verified before commit. Tests cover source preservation,
batched edits, stale/wrong values, budgets, unsupported fields, duplicates,
nonfinite/out-of-range values, unknown shots, orthographic lens rejection
and compact reports. Blender/bpy was not available. No native scene,
actual rendering, whole repository regression, paid allowance measurement
or live Codex integration has been verified.

    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v9.py"
    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v8.py"

Run a paired local Lakstin comparison for the same approved edits:
existing full rebuild plus board/inspection vs V9 working-copy revision
plus board/inspection. Include planning, failures, review, corrections
and all human/model intervention. Compare intended camera values,
scene/asset preservation, full image and motion review, accepted output,
actual wall time, actual available usage observations and provider cost
(where reported). Record unavailable figures as unknown. Do not present
zero requested native asset rebuilds or no API calls inside the runner
as a measured percentage reduction in the overall Codex allowance.

For the five-iteration target, start with a qualified source, combine
coherent optics changes into a single request when appropriate, and use
V8's explicit observed-usage stop gate. Escalate other changes to the
existing production route. Keep the same quality standard. Once a native
adapter passes local tests, extend this approach to approved lighting,
materials, transforms and other revision categories separately.
