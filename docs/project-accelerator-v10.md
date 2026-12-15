# Accelerator V10 — Project Frugal (engineering candidate)

## Cost-first operating contract

Prefer verified exact result reuse, then a bounded local production directive,
then an explicit operator escalation. Do not make autonomous AI requests or
regenerate assets. Keep final quality and existing review gates unchanged.
Target an 80–90% reduction in actual model allowance consumption per matched
accepted task; not demonstrated. No new mandatory dependencies or paid APIs.

This candidate adds a small native production language (JSON), batched
working-copy edits, persistent candidate/attempt receipts and exact artifact
reuse. It extends V9's camera operations with restricted static light energy
and material roughness edits. A directive is a reusable *format*, not a
natural-language interpreter, a trained creative agent or a general-purpose
procedure library. Exact prior values and source revision must be supplied.

## Operation catalog

- camera.lens, camera.aperture, camera.shift, camera.shift_y: existing shot
  properties, exact plan value/type and evaluated native value required.
- light.energy: exact existing light object name; unshared, local, static,
  non-node-driven light data.
- material.roughness: exact existing material name, assigned to a scene mesh;
  single Principled BSDF with an unlinked roughness input, local and static
  material and node tree. May affect every object using that material.
- Unsupported operations (placement, new models, Sona generation, custom
  lighting rigs, procedural edits) return operator_required for the entire
  request. No partial mutation, automatic model fallback or arbitrary code.

Up to 32 changes per request; 80 storyboard panels and 7,200 frames maximum.
Budgets must cover the entire board/timeline; these are not time, RAM or
provider quota guarantees. Light/material changes conservatively affect all
shots; every panel is re-rendered and the existing inspector runs again.
The runner does not modify resolution, samples, cadence or assets. Actual
artistic quality and native behavior must be checked on the workstation.

## Local workflow

Use the latest technically reviewed Cinema board with matching director plan.
This route currently rejects blockouts, custom profile/lighting declarations,
audio plans, multi-scene stages, and the unsupported scene configurations
identified by V3's native checks. Some real Lakstin scenes may be ineligible.
Preserve the normal production fallback rather than weakening validation.

From the local trusted checkout (PowerShell):

    .venv/Scripts/python -m production.accelerator_v10 catalog
    .venv/Scripts/python -m production.accelerator_v8 pin build/REVIEWED_BOARD/plan.json

Write an operator-approved private directive; the numbers/targets below are
illustrative, not an instruction to change Lakstin's actual appearance.

    {
      "version": "atelier.frugal/1",
      "objective": "Review approved optics and static lighting adjustment",
      "expected_plan": "REPLACE_WITH_CANONICAL_PLAN_DIGEST",
      "quality": "preserve",
      "asset_regeneration": false,
      "operations": [
        {"op":"camera.lens","target":"shot-001","before":35,"after":45},
        {"op":"light.energy","target":"Sun","before":2.0,"after":2.5}
      ],
      "max_panels": 2,
      "max_frames": 240
    }

Use actual values and names, correct camera numeric types, actual budgets,
and all external dependencies. Operator authorizes the exact approved
directive; do not use the example blindly.

    .venv/Scripts/python -m production.accelerator_v10 plan build/REVIEWED_BOARD build/frugal.json --runtime HOST_GPU_DRIVER

Review the returned summary/digest. Keep the runtime label accurate,
including Blender build, relevant packages, GPU driver and hardware; the
label is operator supplied. Repeat the same --dependency flags on plan/run.

    .venv/Scripts/python -m production.accelerator_v10 run build/REVIEWED_BOARD build/frugal.json --runtime HOST_GPU_DRIVER --approve DIGEST --cache build/frugal-cache

The result lives in the new cache folder named by the exact approved digest.
It verifies the source review evidence, source plan bytes, relevant sidecars,
declared external dependency bytes, conservative implementation digest and
runtime. Loads the reviewed stage, checks all supported native bindings
before changing them, verifies optics at affected frames and static values,
saves and reopens a separate candidate, renders every original panel, runs
existing inspection, checks dependency/source pins and records compact pixel
changes, blockers, elapsed wall time and artifact hashes. There is no asset
import or environment rebuilding requested by the runner.

Native light/material operations are appended as explicit metadata to the
candidate plan. This metadata is not interpreted by the legacy full-build
Cinema route. Preserve the candidate .blend and its receipt; a full rebuild
requires separately reconciling these authored revisions into the underlying
brief/asset recipes. Do not assume plan-only reconstruction restores them.

## Exact reuse and attempt memory

A repeated identical approved request may reuse the exact existing
technically passing candidate. Verify every artifact against its immutable
receipt and recheck source pins; no new native run, no automatic AI call.
This is not an approval to deliver. No cross-source, semantic approximate
or changed-request reuse. Cache keys are conservative and include the full
directive, objective, review and runtime pins. Keep local caches trusted
and immutable; file hashes detect accidental corruption, not malicious
forgery by a trusted workspace writer. No automatic cache eviction.

Exclusive directory creation provides an attempt record; incomplete,
blocked or corrupt candidate folders reject identical reruns. Exceptions
write a concise failure record where possible. Change the approved request
or fix the source/runtime issue explicitly; quarantine interrupted/corrupt
artifacts only after confirming no worker is active. Do not bypass the
failure gate through arbitrary cache-root changes. Record attempt costs
with the V8 gate and V4 economics ledger. No automatic provider-limit
tracking or enforced allowance ceiling is added.

## Qualification

    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v10.py"

17 isolated tests actually passed; all three uploaded source/test blobs
match the local tested hashes. Syntax compilation and the catalog command
passed. Tests exercise batched directives, exact preconditions, regeneration
and quality guards, unsupported-operation atomicity, cache integrity,
blocked/incomplete candidates, and mocked local orchestration: five
identical requests invoke the mocked native handler once; a failed request
is not automatically executed again. The fixture is not five distinct
artistic revisions and is not a measured production speedup. Blender/bpy
was unavailable; native bindings, full actual rendering, whole-repository
regression, and live Codex usage remain unqualified.

Compare five *distinct*, matched, accepted Lakstin revision objectives on
the real machine. Track all failures, review, human/model intervention,
elapsed wall time and actual observed usage. Use 95% previously reported
allowance as a provisional baseline, not an independently audited measure.
The target is at most 19% (80% reduction), ambitious target 9.5% (90%).
Never claim these savings from a cache test or zero runner API calls.

## Remaining work

Native placement/support correction needs a separately qualified DraftWire
repair procedure with explicit geometry/approval bounds. Broad lighting,
material/asset generation, independent Sona/USS execution, procedure
library, semantic retrieval and adaptive cost estimation based on actual
receipts remain pending. This release provides the conservative local
routing mechanism; it does not implement the full proposed V10 vision.
