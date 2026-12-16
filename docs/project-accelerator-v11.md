# Accelerator V11 — Procedure Engine candidate

## Mission

Reduce repeated AI-assisted preparation work per accepted revision. V11 turns
reusable, parameterized local procedures into one canonical V10 directive.
It is not an unrestricted autonomous agent or a new native renderer.
Preserve full artistic quality, review settings, source assets, canon,
technical validation and delivery approval. No automatic paid API calls,
new mandatory paid dependencies, or asset regeneration.

## Catalog

| Procedure | Property |
|---|---|
| lens | Perspective camera focal length |
| aperture | Existing enabled camera depth-of-field aperture |
| horizontal_shift | Camera horizontal lens shift |
| vertical_shift | Camera vertical lens shift |
| light_balance | Existing static light energy |
| soften_local_light | Point/spot light radius |
| soften_sun | Sun light angular diameter in radians |
| surface_roughness | Existing Principled BSDF roughness |
| surface_metallic | Existing Principled BSDF metallic |
| surface_specular | Existing Principled BSDF Specular IOR Level |

The four newly supported properties extend V10's fixed binding catalog.
Lights must be existing, local, static, unshared and non-node-driven;
materials must be existing, local, static, in use and have a single
Principled BSDF with the selected socket unlinked. A material edit may
affect every object using it. These candidate bindings have not been
qualified in Blender. All V10 restrictions apply; no support for custom
lighting/profile/audio stages, complex procedural/stateful scenes, new
geometry, transforms, placement repair, automatic creative judgment,
arbitrary scripts or USS/Sona generation.

## Reusable procedure batches

Author a private JSON request. Each procedure names exact existing targets,
a set or scale mode, and an artist/operator-approved numeric value. No
wildcards or name guessing. The same template can be reused on another
source only after pinning its current plan and choosing its targets.
For camera integer fields, results must be mathematically integral; no
silent rounding. Scale factors are limited to 0..4, and all source/result
values must remain inside the existing property bounds. Angles use radians.
Maximum 32 expanded properties; budgets must cover the complete timeline
and review board. Duplicate/conflicting edits are rejected before execution.

For example, with actual named objects and a verified source:

    {
      "version": "atelier.procedure/1",
      "expected_plan": "REPLACE_WITH_CURRENT_CANONICAL_PLAN_DIGEST",
      "procedures": [
        {"procedure":"lens","targets":["shot-001","shot-002"],"mode":"set","value":45},
        {"procedure":"light_balance","targets":["Sun"],"mode":"scale","value":1.2}
      ],
      "max_operations": 3,
      "max_panels": 2,
      "max_frames": 240
    }

Illustrative values only, not proposed Lakstin artistic changes.

    .venv/Scripts/python -m production.accelerator_v11 catalog
    .venv/Scripts/python -m production.accelerator_v8 pin build/REVIEWED_BOARD/plan.json
    .venv/Scripts/python -m production.accelerator_v11 plan build/REVIEWED_BOARD build/procedures.json --runtime HOST_GPU_DRIVER --out build/procedure-plan.json

Plan reads exact camera values from the reviewed plan. For static light
and material properties it opens the reviewed native stage and reads only
the named bindings; it does not render or regenerate assets. It checks
source review, plan, provenance sidecars, declared external dependencies,
runtime label and implementation digest. The runtime label is supplied
by the operator and must reflect actual Blender, packages, hardware and
driver. Repeat the same external dependency flags on plan/run.

The compiler sorts operations deterministically, calculates exact
before/after values, removes requested no-op edits, and expands the
remaining edits into one V10 directive. Review the exact values and
approval digest before execution.

    .venv/Scripts/python -m production.accelerator_v11 run build/REVIEWED_BOARD build/procedure-plan.json --runtime HOST_GPU_DRIVER --approve DIGEST --cache build/frugal-cache

Run verifies the saved procedure body and source pins, reconstructs the
expansion from recorded before values and delegates at most one batch to
V10. Native V10 independently checks actual edited values. No-change
requests skip mutation and rendering: this means no change was requested
relative to the pinned plan/captured values, not new artistic or technical
verification of the scene. Identical normalized expanded directives and
source/runtime/budget pins can reuse V10's exact verified result. Existing
V10 cache entries may be invalidated by the changed implementation digest.
Every executed batch still renders the complete board and runs normal
inspection. Unsupported or failed work escalates once; no automatic retry.
Preserve the original and all candidate provenance, full visual review,
motion checks and standard delivery gates. Do not treat a procedure's
success as artistic approval. Static edit metadata still requires explicit
reconciliation if rebuilding from original briefs.

## Qualification and measured scope

    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v1*.py"

14 new V11 tests and 17 V10 regression tests passed in an isolated Python
fixture (31 total), syntax compilation and CLI catalog smoke passed.
Source/test blobs match the actual tested hashes. Tests exercise batch
expansion, exact static-value sets, no-op filtering, conflicts, budgets,
stale revisions, fractional camera rejection, invalid procedures,
canonical target ordering, mocked one-call delegation, tamper/source
change rejection and no-op bypass. The mocked delegation is not native
Blender qualification. No native render, actual cost or provider-usage
measurement, full repository regression, or live Lakstin result exists.

V11 removes manual current-value lookup and repetitive per-target code
generation from the supported workflow. It does not measure Codex
allowance savings. Full-stage verification, hashing, and review still
have cost. For meaningful qualification compare five distinct matched
accepted Lakstin revisions against the existing workflow, including
planning, failures, review, actual allowance observations and total
wall time. Use V8 attempt gates and V4 economics receipts. Report unknown
billing/tokens as unknown. Target 80–90% overall allowance reduction
(19% or 9.5% of the same allowance compared with the reported 95% baseline),
not a measured claim. Do not multiply independent synthetic speedups.

## Next work

Qualify the existing native adapters on actual reviewed Lakstin stages.
Extend fixed procedures to approved DraftWire placement repairs, then
USS/Sona interfaces after their integration contracts are stable. A
general procedure registry, native scene assembly, cross-task artifact
reuse and adaptive routing by measured accepted-task cost remain future
work; this candidate implements ten bounded parameterized controls.
