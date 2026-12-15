# Atelier Unity — coordinated development cycles

Status: adopted development policy; Unity 1 is a planning/integration candidate, not an integrated release.

## Authority and versioning

Unity is the studio-wide development cycle. USS remains the technical orchestration layer, responsible for compatibility contracts, capability discovery and the eventual release lock. It does not replace the Sona engines. Individual Sonas, Forges, Actors Guilde and Accelerator retain independent versions; a version need not change in every cycle. An independently developed fix may be prepared on its own branch but cannot be promoted into a qualified Unity release without the relevant shared gates.

`studio/unity/cycle-01.json` inventories observed source branch heads and outstanding qualification work. Do not interpret a branch pin as a runtime dependency or a tested integration. Resolve null pins with source inspection; record exact commits and contract versions in the final USS release lock. Do not blindly merge entire divergent histories. Preserve main and prior reviewed baselines, reconcile shared-file changes deliberately, and isolate adapters and tests on the Unity integration branch. 

## Cycle workflow

1. Inventory: compare source trees, dependencies, licenses, API versions, baseline images and outstanding issues. Record the last approved integrated release (if any), exact pins, toolchain and scene recipes.
2. Plan: select two or more cross-system improvements driven by a cinematic scene. Prioritize measured bottlenecks rather than increasing every version. Record unchanged systems and known gaps. Assign an owner/module to each change.
3. Integrate: define adapter boundaries and preserve existing public contracts. Test deterministic asset IDs, units, coordinate frames, material slots, rig bindings, capabilities, seed/revision provenance and error handling. Test old callers, missing optional systems, and rollback. Avoid duplicate implementations of shared contracts.
4. Refine: inspect final pixels at identical camera, lighting, seed, resolution and render settings. Include front, three-quarter, profile and rear views where relevant, closeups, background assets, motion, deformation, contact, silhouettes and scene-scale coherence. Preserve approved reference renders; no silent baseline replacement. Revert or isolate visually worse changes even when unit tests pass.
5. Benchmark: produce the same reference scenes before/after using local Blender, fixed hardware and equivalent delivery settings. Record wall time, CPU/GPU peak memory where measurable, cache hits/misses, render and revision time, actual paid calls/credits and dollars where available, and operator effort. Report cold and warm runs separately. Do not equate estimated token counts with billed usage or claim cost savings without a measured denominator.
6. Qualify: all impacted automated tests and cross-system contracts pass; no unresolved blocking visual defects; no unapproved quality or cost regressions; benchmark evidence and rollback instructions available. Creator reviews the visual evidence and approves promotion. Mark evidence missing as pending, never pass. Publish a versioned USS compatibility lock and notes; retain old source pins and reviewed outputs.

## Unity 1 — Foundation

- Persona: fix profile silhouette and facial depth regressions against the best approved iteration; main and supporting cast must meet the same art-direction standard, with distance-appropriate geometry.
- Wardrobe + Persona + Actors Guilde: fit and material continuity across characters; expression, motion and garment intersection checks.
- Buildsona + Areasona + Terasona + Vegasona: shared terrain placement, modular architecture, paths, vegetation and deterministic environment composition; distinguish generation ownership and avoid duplicate geometry.
- Fursona + Actors Guilde: creature locomotion and terrain contact, consistent creature proportions and material/rig contracts.
- Texture Forge and lighting: coherent palette, stylized material behavior, final-pixel checks across generated assets.
- Intensity Forge: stylized non-graphic cinematic effects, timeline and camera continuity, bounded compute usage.
- Accelerator: native-first preview and incremental rerender, per-stage cache invalidation, local reusable assets, cost accounting, avoid new mandatory paid services.
- USS: discover implementations and capabilities, coordinate adapters and failures, reconcile Buildsona interfaces with the USS design, and publish the compatible lock only after evidence exists.

## Reference cinematic benchmarks

Lakstin: character/environment dialogue and walking shot, with visible profile, garment motion, terrain, modular buildings and lighting.
Radawn: wide-to-medium city shot with architecture, varied supporting cast, animated movement and consistent scene lighting.
Reserve: creature ensemble in a vegetated environment, terrain contact and non-graphic atmospheric effects.

Begin with short previews and representative stills; only render longer shots after the targeted preview gates pass. Store scene recipes and lightweight evidence; avoid committing bulky or unlicensed production media. Record missing inputs rather than fabricating output.

## Initial targets (not measured results)

Zero unapproved visual regressions. All required cross-system tests pass. No mandatory paid dependency added. Aim for at least 25% lower paid generation/revision cost on an equivalent baseline where paid usage exists; if baseline paid usage is zero, maintain zero and measure local compute separately. Treat this as an improvement target, not a guarantee or a reason to reduce quality.

## Release record

For each cycle record: scope, exact integrated source revisions, contract versions, visual baseline and comparison evidence, benchmark settings and measurements, known gaps, test outcomes, rollback plan, creator approval and next cycle backlog. Unity 1 is not production-ready until these records are complete. Future Unity cycles repeat these gates rather than racing independent version numbers.
