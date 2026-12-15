# Atelier Production Qualification V1 — recovery candidate

Status: implementation candidate; not native-qualified. Based on Unity 1 rather than a paused project branch. No full episode is approved by this change.

## Incident and lessons

The operator's report for Rue's Reserve finale revisions describes prioritizing completion, sliding/floating creatures, weak physical acting, camera movement substituted for choreography, reliance on the legacy Three.js pipeline, visually inconsistent models, bypassed quality gates and wasted model allowance. These are reported symptoms, not a verified diagnosis of each component. Preserve the rejected work and all creator assets; do not resume the finale in this assignment.

## Qualification ladder

| Stage | Evidence and owner |
| --- | --- |
| 1: locomotion (5 s) | Actors Guilde + Fursona/Persona: native rig, grounded movement, stop and turn, full-motion review |
| 2: interaction (5–10 s) | Actors Guilde + Director Forge: expressive gaze, gestures, reactions, stable scale and space |
| 3: effects (5–10 s) | Intensity Forge + lighting: readable non-graphic fantasy spectacle, coherent lighting and motion |
| 4: ensemble (10–15 s) | USS + Areasona + terrain/vegetation: diverse movement, consistent identity, ground contact, inhabited composition |
| 5: continuity (15–30 s) | All relevant systems: multi-shot visual and spatial continuity, purposeful pacing, stable art direction |
| 6: complete animatic | Every planned shot present and reviewed in motion, no blocking defects; check intended mobile framing where applicable |
| 7: final render | Only after creator approval of the complete animatic and shot evidence; reuse unchanged dependencies |
| 8: delivery | Inspect the actual delivered video and technical specification; no silent approval |

Use the appropriate production aspect ratio, exact reproducible settings and matched before/after evidence. Short clips are review-only, not canon. Creator approval is explicit and applies to exact evidence, never inferred from numeric scores, unit tests or operator self-review.

## How the failures map to development

- Actors Guilde: evaluate native motion through actual consecutive frames and playback; test contact, weight, turn/stop, gaze and reaction timing on multiple rigs. Separate intentional stillness from glitches.
- Fursona / Persona / Wardrobe: shared Visual DNA and art-direction board under the same camera and light; approved rigged hero and supporting assets; verify profile, rear, deformation and materials before staging.
- Director Forge / Intensity Forge: maintain spatial blocking and readable non-graphic fantasy staging; use motivated cameras, not camera movement to hide poor performance; show multiple characters responding to the same event.
- Graphics & Lighting Forge / Texture Forge: shared palette, shader behavior and interactive effects illumination; inspect final pixels for clipping, flicker and readability.
- Areasona / Terrasona / Vegasona: organic composition, grounding, depth and placement contracts; reject duplicated or floating actors.
- USS: validate actual compatible revisions and adapter execution, persistent IDs, units, rig bindings, state transitions and source provenance. Branch pins alone are not an integrated runtime.
- Accelerator: plan short previews before expensive renders; keep immutable accepted assets, use native deterministic operations and exact cache keys; rerender only affected work when qualified. Stop repeated failures and maintain an explicit attempt budget; measure cost per accepted result rather than generated frames.

## Gate command

From repository root, run the standard-library-only checker before a long-form production advances:

    .venv/Scripts/python -m studio.production_qualification build/qualification/manifest.json animatic
    .venv/Scripts/python -m studio.production_qualification build/qualification/manifest.json final-render
    .venv/Scripts/python -m studio.production_qualification build/qualification/manifest.json delivery

Exit 0 means the supplied review records passed the structural and evidence checks; exit 1 means stop and resolve blockers. Use the checker as a preflight in the approved native scheduler; existing runners are not automatically intercepted by this V1. A bypassed checker is not production approval. Do not use it to certify technical or artistic truth, actual backend use, or creator identity; those require real native evidence and human review. This is not an OS/security sandbox.

## Manifest contract

Keep the evidence directory local (under build/), with files relative to manifest.json. Every file record is an object with path and sha256 (hex SHA-256 of exact bytes). Files outside the evidence directory are rejected. Copy or package reviewed evidence locally; do not commit private or large media.

Required root fields:
- version: 1; backend: "blender-native"; unresolved_blockers: [] after genuine resolution.
- inputs: mapping of names to file records. Required names: release_lock, asset_manifest, timeline, render_settings. Include all scene recipes, assets/asset provenance, adapter source revision records and other relevant dependencies as appropriate. Release lock must be an actual qualified USS lock; the gate only validates its file bytes, not its semantic contents.
- Pinned timeline JSON: {"total_frames":150,"shots":[{"id":"shot-01","start":1,"end":150}]}. Ranges are inclusive, ordered, contiguous and begin at frame 1.
- benchmarks: mapping locomotion, interaction, effects, ensemble, continuity to reviews.
- budget: attempts (non-negative integer), attempt_limit (positive integer), repeated_failure (false only when resolved), usage_state ("within-budget" or "unknown"). Unknown requires unknown_usage_acknowledged: true from the operator. Exhausted or repeated unchanged work blocks further progression; make a new bounded revision plan rather than resetting a counter to conceal waste.
- final-render / delivery also require animatic review, total_frames, shots array of id/start/end/review, roster_required boolean. If required, roster_review of kind ledger with coverage pass.
- delivery requires final review including delivery_spec pass.

For each motion review supply:
- kind: "motion"; artifact and technical_report file records (actual motion clip and inspection report).
- input_digest: SHA-256 of UTF-8 compact sorted-key JSON mapping each input name to its actual hex SHA-256. Python: hashlib.sha256(json.dumps(pins,sort_keys=True,separators=(",",":")).encode()).hexdigest().
- reviewed_sha256: exact artifact hash.
- decision: "approved"; reviewer_role: "creator"; reviewer: actual reviewer name or ID; notes: actual review observations.
- checks: grounding, deformation, intersections, acting, style, pacing, spatial_continuity, camera, effects, asset_identity, each "pass" only after review. Delivery adds delivery_spec. Roster uses coverage instead. If a check is inapplicable, explain and resolve scope with creator before approval; no silent omission.

This first gate is conservative: a changed input fingerprint invalidates all linked approvals. More granular dependency-scoped reviews and scheduler enforcement require future integration; do not weaken provenance to save compute.

## Regression and next qualification

    .venv/Scripts/python -m unittest discover -s tests -p test_production_qualification.py

Fixtures exercise structural acceptance and rejection paths, not actual animation. Keep failed footage and approved baselines separate. Do not mark Unity 1 or any component production-ready until real Blender motion clips, cross-system tests, cost measurements and creator review are available. Integrate the checker into the actual production scheduler in a subsequent targeted change and test rejection before render scheduling; do not promote legacy paths.

Next native milestone: a five-second locomotion study on a real approved rig using a pinned Fursona/Actors Guilde adapter. Do not spend allowance on long-form rendering until the five short studies and the complete animatic meet the gate.
