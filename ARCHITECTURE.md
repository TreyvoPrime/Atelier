# Phase 1 handoff · 2026-12-12

## Delivered and exercised

A new independent Atelier repository runs a stock EEVEE still-image lab. One pinned CC0 VRoid asset supplied three skinned meshes, 119 bones, 14 materials and 42 shape-key entries including Basis. The pipeline applied a subtle smile and relaxed shoulder pose. A staged packed Blender library was saved locally. The original file is fetched by hash and excluded from Git.

Verified on Windows with CPython 3.11.9, bpy 4.5.3 LTS, Pillow 11.3.0, FFmpeg 9.0.2 and a host reporting Radeon RX 6600. The existing Blender installation folder lacked an executable. Installed the official bpy wheel in the project environment. An initial environment inherited unrelated host libraries and produced NumPy conflict warnings. Disabled inheritance, installed the pinned dependencies and verified pip check passes. Blender's background GPU-query API did not return the active rendering device. EEVEE rendered successfully.

- Eight automated tests pass. Coverage includes bad thresholds, missing license metadata, source-sidecar mismatch, scene references, actual VRM rig/shape binding, triangle transport through FBX/glTF/GLB/OBJ/.blend and output-image checks.
- Rendered and inspected a 480 × 300 preview, a 1280 × 800 sunset portrait and a labeled 2240 × 696 contact sheet. Seven named cases × two shader variants use twelve distinct renders because the comparison groups share a control. The repeat suite used fourteen cache hits.
- Verified FFmpeg assembly with a two-frame H.264 file at 480 × 300. This checks encoding only.
- Reviewed nine external technologies in docs/registry.md. Goo Engine was source-reviewed only. No optional backend, remote service or marketplace is required by the reference path.

## Visual review

The final portrait retains the iris highlights, fine mouth line, dark twin-tail silhouette and subdued sunset palette. Facial identity holds across the camera studies. The profile view loses the near eye beneath the fringe. At delivery size the white garment shows angular shadow boundaries over baked folds, and shoulder deformations look stiff. The full-body pose reads as a model study and lacks a contact shadow. The atmosphere uses a fixed painted-style 2D plate. It supplies neither parallax nor a reusable 3D set.

The first import exposed an unlit glTF graph and a bone-display mesh affecting bounds. Normalized the graph and measured skinned meshes. The first shader pass produced a broad gray hair cap. A thresholded glossy lobe preserved the dark hair. The initial hero frame showed an uneven cheek shadow; a configurable light plane around the head produced a cleaner face. This simplifies facial modeling and still needs evaluation across harder key angles and head rotation.

## Next focused milestone

Art-direct one original bust with approved turnaround, a painted facial shadow mask, deliberate hair highlights and cleaner cloth values. Run the same camera/light matrix and compare the stock shader against the artist's target. Tune the fringe and outline thickness at final delivery size. Only consider a pinned Goo Engine A/B if a specific visual requirement remains unmet. Motion consistency, other characters, VRM 1.0-specific behaviors, secondary physics and native custom shader conversion remain unverified.

## Sunset performance benchmark

Rendered a 384 × 240 preview before the 768 × 480 delivery. Corrected the turn direction after inspecting the preview. FFprobe confirmed six seconds, 72 frames and 12 fps. Ten tests pass. A fresh full-resolution still render matched the approved PNG byte-for-byte. The original seven-case angle and lighting matrix remains available.

Inspected the timecoded sheet including blink closure and reopening and sampled the turn and smile hold. Measured every adjacent frame difference. The largest differences clustered around the intended head turn, with a maximum mean RGB change of 2.91 levels out of 255. No obvious lid penetration or silhouette pop was visible in sampled frames. A frame-wide average can miss local temporal shimmer.

The opening reads as an offscreen gaze and the turn reveals more of the far eye. The slight smile is readable in the hold. The collar keeps some baked fold contrast, and fringe occludes part of the face in the opening. Shoulder and cloth motion remain understated. The plate is fixed and has no parallax. Gaze uses authored rotations rather than arbitrary world-point tracking. Rig bindings, blink shapes and secondary motion remain verified on this character only. Next, inspect eye convergence and local hair-edge shimmer on a second rig, then author cloth controls with independent deformation where the asset supports them.

Published evidence lives in benchmarks/sunset-performance.mp4 and benchmarks/performance-sheet.jpg.

## Declarative production milestone

Gemini Hydrogen can validate and render catalog-driven scenes through production.scene. Two recipes cover the sunset portrait and full-body arrival. The scene runner supports loaded assets, approved backdrop IDs, separate lighting and camera presets, expression presets, clip sequences, duration, timed pose blending and preview/final output.

The arrival used the existing CC0 character and rig. A 384 × 240 preview exposed floating feet. Added a foreground plane cue and foot-projected soft shadows in the full-body compositor. Delivered 72 frames at 768 × 480 over six seconds and inspected the approach, gait extremes, turn and hold. The character progresses across frame, settles and changes expression. Foot locking remains absent, the walking cadence and planted turn are still stylized and stiff, and the full-body framing makes the smile subtle. Hair and clothing move through rig deformation. The shot has no terrain collision or contact physics.

Thirteen tests pass, including malformed recipe and catalog timing checks. The original still and sunset artifacts remain in the repository. The first final run stopped at the idle cut because a single-key curve had been flattened while writing JSON. Restored the key-pair array and rerendered the complete sequence.

Next assignment: implement and validate stance-foot locking or ingest a cleared authored walk and stop, then retest the same arrival scene. Treat object-target gaze, more varied weight shifts and independently skinned cloth as follow-up work. Keep shader experiments scoped to the existing visual baselines.

Atmosphere milestone added ten Eevee recipes, weather and sky effects, fixtures, timeline transitions and a standalone stage tool. Inspected Lakstin rain and fog and Radawn winter and moonlight stills. Night visibility, subtle precipitation, HDRI proof renders, physical snow and rain interactions, and OmniBook profiling remain open.

### Director Forge 2.0 checkpoint
Audit. studio.direction and cinema cover proposals, validation, blocking and Blender stages. bridge, jobs, edit, references and inspector provide operator, queue, cut, reference and review infrastructure. geometry.character, production.assets and animation/production performance modules provide rig import, asset preparation and acting code. graphics_engine and lighting_director support stage lighting. Audio has mixer/spatial modules and edit has cue placement. forge, terrain and interior have engines and libraries. These are source findings, not verified cross-system integrations. No dedicated Intensity Forge or separate Scene Director entry point located.

Implemented and tested in studio/direction.py, cinema.py, edit.py and tests/test_director.py. Draft revision, duplication, reorder, timing, renamed camera lookup, animated root tracking, orthographic projection, animated focus and save/reopen. Blender timeline_markers, frame_set, evaluated_get, pose bones, camera data and keyframe_insert. Eight director/cinema tests passed in 3.185 s. Partial phases 2-6 and 15-16. Local build/director-rosery-04/study.blend uses the protected Rosery rig with headfront binding, four cuts over 288 frames at 24 fps, static/push/orbit/track. Source hash unchanged. Load, bind, save and reopen checks took 0.149 s. Cycles area key and ambient world. wide.png and follow.png are diagnostic frames (960x540 close-up 2.03 s). T-pose, indistinct eyes, no acting or audio. No visual approval or full suite. No acceptance benchmark complete.

Next verify animated head and gesture visibility on approved acting data, including occlusion and costume boundaries. Test selective cache retention, lighting/audio recovery and animated obstacles. Plan path controls, staging, per-shot lighting, dialogue, intensity and full productions. Current camera cuts require a fresh stage. No live retarget after manual animation edits.
Rosery portrait draft. Rendered front and angled Cycles previews and reopened build/rosery-portrait/Rosery.blend. Arm-only test showed zero displacement on 8,993 lower-skirt vertices. New eye, lip, flower and brooch geometry needs expression controls and movement review. Cheek seams, hair and costume texture fidelity remain open. No master or approval change.
Cast study review-3pr1w61l. Four front views under two light setups and one archived Astera reference. Soft fill exposes missing iris detail and washes out skin. Creator confirmed AstreaCharacter is Astera, Kordian’s mother. The four-person review links her archived artwork. Starler is a former name. No character approved.
Rosery style study nvfz59bm reduces facial emission, eye size and head width. Cast review-wezzjwdu. Lower skirt test passed on 8993 vertices. Facial deformation and costume detail still need review.
Radawn 30-second animatic uses an establishing push, civic arcade, market and two-copper insert. ElevenLabs custom narrator, separate vendor, temporary local underscore and separate ambience and effects stems. The approved opening music, rigged crowd and tax scene are outstanding. Rebuild with python -m productions.roses.radawn_opening and python -m productions.roses.radawn_audio, then run productions/roses/radawn_mix.ps1. Pass -OpeningMusic with the actual track to replace the temporary score.
Asset fetch verification. Classified the local Even Roses Die pack and found all three wagon formats. Rebuilt the Radawn storyboard with five imported pack assets and 27 packed files. Four targeted tests passed. Full metadata registry and automatic assembly remain open.

### Atelier Terrain Overhaul
- **Root-Cause Findings:** Audited existing Even Roses Die / Demo / Terrain Acceptance renders and identified: (1) 10/15 entries in `Atelier_Medieval_Materials/manifest.json` had missing map folders causing `build_pbr_material` to emit empty flat gray materials, (2) old `terrain/surfaces.py` used coarse `Scale=0.3..0.5` procedural noise + unshaded `Emission` that blew hills to pale white and triggered false alpine snow above 16m relief, (3) coarse ribbons in `terrain/roads.py` used flat 2-vert strips hovering above ground, and (4) `studio/architecture.py` used solid-color boxes (`Meadow`, `Avenue`) while `studio/atmosphere.py` ignored `TerrainMat_*` and `Road_*` shaders.
- **Delivered:** Asset-first resolver & tileable PBR synthesis cache (`terrain/assets.py`), 16 stylized/PBR ground surfaces with anti-tiling & anime cel wrap (`terrain/materials.py`), multilayer height-lerp + building/canopy masks (`terrain/surfaces.py`), animated puddle/rain/snow/frost/crack weather (`terrain/weather.py` + `studio/atmosphere.py`), 4 quality tiers with hero foreground adaptive displacement (`terrain/tiling.py`), 7 additional landform helpers (`terrain/landforms.py`), 15 reusable presets (`terrain/presets.py`), 3D curbed/rutted Catmull-Rom roads (`terrain/roads.py`), 13 instanced scatter profiles (`terrain/scatter.py`), 11 AO-safe conformal decals (`terrain/decals.py`), foundation aprons/steps (`terrain/integration.py`, `forge/modular_kitbash.py`), character-terrain walk/foley/VFX/footprints (`terrain/interaction.py`, `studio/character_importer.py`, `audio/sfx_foley.py`), extended ground/render inspection (`terrain/inspector.py`), 8-scene Before/After benchmark suite (`terrain/benchmarks.py`), and production upgrades across `production/even_roses_die_opening.py`, `studio/architecture.py` (`Kit`), and `studio/cinema.py`.
- **Benchmarks (`build/terrain-benchmarks` at `640x360`, 8 samples, `production` tier):** All 8 controlled scenes passed inspection (`0` blocking defects) in `0.71s–4.02s` per frame at `1,519–1,971 MB` working set RAM; foreground detail gradient increased across every scene (e.g. `0.0022 -> 0.0333` mountain, `0.0075 -> 0.0535` lower market, `0.0095 -> 0.0411` close-up walk).
ECIS milestone. Run python -m studio.integration_review build/radawn-opening/stage.blend build/new-review with the local modular packs. Fourteen focused tests passed. Paved stage showed 13.52 mm penetration within the default 35 mm warning tolerance. Prioritize per-foot support and animated IK, then wind response and multi-frame lighting validation. Shared character shader callers outside the cinema path remain opt-in.
ECIS contact revision supersedes the initial penetration result. Both soles measured zero gap on Radawn paving. A fogged forest clearing test reached 0.001 mm absolute error. A 48 mm step reached 0.515 mm. Verified garment bone motion and a separate 14-frame pinned cloth collision test. Fifteen focused tests passed. Placement solves initial stance. Continuous gait locking, prop manipulation and production-specific garment tuning remain open.

### Universal Asset Harmonization, Procedural World Construction & Acquisition Engine
- **Delivered (`docs/master_engine.md`):** `VisualDNA` 20-facet production identity (`studio/visual_dna.py`), approved-only `ProductionReferenceLibrary` & SHA-256 `StudioAssetVault` with 7-tier `request_asset` hierarchy (`studio/vault.py`), 25-family permanent PBR material variants & rig-safe non-destructive `harmonize_imported_asset` (`studio/material_studio.py`, `studio/pbr_library.py`, `studio/harmonizer.py`), 12-criterion compatibility scorer, manual community queue & idempotent credit budget guard (`studio/acquisition.py`), typed architectural socket validator, loose-island component extractor (with honest fused-shell flagging), 16+ architectural archetypes, and organic road/plaza settlement builder (`forge/modular.py`, `forge/styles.py`, `forge/settlement.py`), multi-branch `Procedural Vegetation Forge` & seasonal harmonization (`terrain/vegetation.py`), multi-lighting `AssetInspectionChamber` + 3-level auto-repair (`studio/inspection_chamber.py`), and cross-engine Effects/Intensity/Director/Post/Character bridges (`studio/pipeline_integration.py`).
- **Verification:** `77` tests passed in `35.723 s` (`python -m unittest discover -s tests -v`), and all 6 Part XIII acceptance scenarios rendered & inspected cleanly in `build/master-acceptance/` (`0.75 s`–`12.65 s` per scenario, `24`-frame H.264/AAC MP4 muxed in `4.38 s`, `0.0` paid credits spent). See [docs/master_engine.md](docs/master_engine.md) for audited external Meshy API constraints and verified boundaries.

### Structural Integrity & Architectural Construction Engine (SIACE)
- **Delivered ([docs/siace.md](docs/siace.md)):** Exact 2D scanline Boolean coverage & wavefront straight-skeleton hip roof kernel + BVH proximity/mesh integrity checks (`forge/geometry_2d.py`), schema-enforced `BuildingBlueprint` + AI raw-coordinate rejection + `StructuralDependencyGraph` + 10 non-building structural category rules (`forge/blueprint.py`), mitered walls, interior partitions & doorways, negative-terrain foundation fix, multi-wing/courtyard/polygonal/sealed-curved roofs (`forge/components.py`), 14-step deterministic `ArchitectureForge.compile_blueprint` compiler (`forge/engine.py`), mathematical polygon+raycast `validate_roof_coverage`, BVH floating-geometry detector, asset acceptance classifier, quality gate & bounded subsystem repair (`forge/building_inspector.py`), 12-socket modular schema (`forge/modular.py`), and `inspect_stage` final render gate (`studio/inspector.py`).
- **Verification:** `81` repository tests passed in `41.200 s` (`tests/test_siace.py` covers `150` randomized blueprints, `9` full 3D footprint/roof/slope compiles, adversarial fault injection, and category grammars) plus 4 rendered visual verification sheets (`01_turnaround_house.png`, `02_complex_footprints_coverage.png`, `03_exploded_diagnostics.png`, `04_siace_medieval_street.png` in `build/siace-verification/`) at `100.0%` roof coverage.

### Effects Forge & Intensity Forge
- **Delivered ([docs/effects_intensity.md](docs/effects_intensity.md)):** Unified 11-category, 14-material-family Visual DNA-aware effects engine with `SharedSceneState`, architectural-shelter `GlobalWindField`, animated water/fountain, fire/smoke, seeded particle emitters, surface-material interactions & decals, `EffectsVault`, quiet-scene-aware `select_scene_effects`, and `inspect_effects_stage` / `repair_effects_stage` (`studio/effects_forge.py`); 17-dimensional `IntensityForge` with 5 profiles, 10 editable presets, `analyze_narrative_beats`, smoothstep `IntensityTimeline` with saturation detection, `CharacterEmotionalState`, conflict-resolved cross-engine coordination, and `inspect_intensity_timeline` (`studio/intensity_forge.py`); plus Step 5c render-gate integration (`studio/inspector.py`).
- **Verification:** `83` repository tests passed (`tests/test_effects_intensity.py` covers wind shelter, 14 material families, vault persistence, quiet-scene restraint, animated FX builders, inspector/repair, 17 intensity dimensions, timeline smoothing, saturation detection, and conflict resolution) plus 4 rendered validation outputs (`01_env_sim_wind_water_smoke.png`, `02_weather_continuity_clear_to_rain.png`, `03_visual_dna_effects_compatibility.png`, `04_sequence_contact_sheet.png` + `04_coordinated_sequence.mp4` in `build/effects-intensity-validation/`).

### Rigging Forge 2.0
- **Delivered ([docs/rigging_forge.md](docs/rigging_forge.md)):** Non-destructive asset loader, topology/skinning readiness inspector, and 33-class semantic mesh classifier (`rigging/inspection.py`); standardized humanoid skeletons (Deform vs Control collections, fingers, twist helpers, IK poles, limits), anatomy/garment-aware weight isolation (`<= 4` influences), garment/hair chains, collision proxies, baked secondary motion, accessory sockets & species-appropriate creature skeletons (`rigging/skeleton.py`); 14 anime-safe facial morphs, WAV lip-sync, gaze controller, personality movement profiles, masked layer blender, hand poses, animation retargeting, locomotion & prop interaction (`rigging/performance_rig.py`); and `RigManifest`, pose/leak inspection, bounded repair, GLB round-trip, Iteration Forge hook & Step 5d render gate (`rigging/validation.py`, `studio/inspector.py`).

### StoryForge — Cinematic Anime Production Architecture
- **Delivered ([docs/storyforge_architecture.md](docs/storyforge_architecture.md)):** Persistent `Studio -> Series -> Season -> Episode -> Part -> Scene -> Shot -> Frame` hierarchy, dual vertical/widescreen episode planning & reframing, review canon locks, dependency invalidation & resource tracking (`storyforge/hierarchy.py`); script-to-plan parser preserving intentional stillness, pronunciation dictionary, speaker+listener performance direction & 180-deg screen direction auditor (`storyforge/narrative.py`); persistent cross-part/revisit `ContinuityTracker` & `audit_continuity` (`storyforge/continuity.py`); 4-view reference consistency & `CharacterCanonRegistry`, socio-economic `WorldCivilizationEngine` with staggered NPCs, separated `SupernaturalCreatureDirector`, `PostDeliveryConfig` & scene-aware `IterationPipelineRunner` (`storyforge/canon_world_creatures.py`).

### Director Forge — Central Cinematic Intelligence
- **Delivered ([docs/director_forge.md](docs/director_forge.md)):** Capability discovery (`discover_studio_forges`), 4 genre `ProductionDirectionProfile` presets, script/knowledge-state analyzer, `SceneIntentManifest` + `EmotionalBeat` modeling, and 7-tier `resolve_creative_conflict` arbiter (`director/core.py`); rig-negotiated `direct_scene_acting`, `CameraCandidateEvaluator` with J/L-cut timing, `apply_artistic_restraint`, multipart boundary director, `DirectionMemory`, `review_against_intent`, and `director_workbench_snapshot` (`director/orchestrator.py`); plus 6 cinematic benchmarks (`director/benchmarks.py`).

### Even Roses Die — Episode 01, Part 01 ("Beneath the Light")
- **Archived (Rejected Regression Benchmark):** Moved the v1 `1080×1920` Slavic World render to `build/rejected-benchmarks/erd-ep01-part01-v1/` (`rejection_postmortem.json`) after frame inspection exposed camera wall obstruction (`rej_75s.png`), blocky Slavic props (`rej_5s.png`), flat shader stripping, and unrigged officer translation.

### Atelier Genesis — Universal Production Engine
- **Delivered:** `SemanticWorld` / `SemanticObject` / `SemanticCharacter` spatial, anchor, obstacle-routing, and 3D gaze solver (`studio/semantic_world.py`); `atelier.genesis/2` intent-to-plan `UniversalSceneCompiler` with 17 generalized actions & full `atelier.performance/1` v1 backward compatibility (`director/genesis.py`); `GenesisPerformer` procedural eye/head/asymmetric-expression/blink/breath/dynamic-prop executor (`studio/genesis_performer.py`); mesh-aware BVH/vertex `PhysicalValidator` (`studio/physical_validator.py`); versioned `ProductionKnowledgeLibrary` (`studio/knowledge_library.py`); reusable layered `Radawn` urban ward assembler (`forge/radawn_urban.py`); `Astra`/`Hydrogen` model equalization & 7-gate separation (`director/equalization.py`); and 5 unseen generalization benchmarks (`production/genesis_benchmarks.py`).
- **Verification:** `127` repository tests passed (`python -m unittest discover -s tests -v`, `57.151 s`, `0` failures) including `11` new tests in `tests/test_genesis.py`. Executed all 5 generalization benchmarks (`build/genesis-benchmarks/benchmarks_sheet.png`, `bench_02_exchange.mp4`, `benchmarks_report.json`) with `0` manual interventions; benchmarks 3–5 passed physical grounding while benchmarks 1–2 honestly exposed T-pose/seating/hand-offset polish items (resting arms and `view_layer.update()` hand tracking added in `studio/genesis_performer.py`); cross-model trial comparison marked `pending` awaiting independent `Astra` execution.
- **Delivered ([docs/quality_overhaul.md](docs/quality_overhaul.md)):** Revoked Slavic World from active asset discovery (`terrain/assets.py`, `forge/modular_kitbash.py`, `studio/shading.py`); flipped primary delivery defaults to `1920×1080` 16:9 @ `24 FPS` (`storyforge/hierarchy.py`, `storyforge/canon_world_creatures.py`, `studio/art_direction.py`); updated `stylize_material` to non-destructively preserve `Principled BSDF` PBR maps; fixed `repair_rig` world elevation preservation (`rigging/validation.py`); added timeline `inspect_camera_path_obstructions`, `unrigged_principal_motion`, `deprecated_pack_dependency`, and `severe_underexposure` blocking gates (`studio/inspector.py`); and built `production/erd_quality_showcase_10s.py`.
- **Verification:** `EvenRosesDie_QualityShowcase_10s_1920x1080.mp4` verified via `ffprobe` (`h264`, `1920×1080`, `24 FPS`, `10.0 s`, `48 kHz` stereo `aac`, `15.1 MB`), passed `inspect_stage` with `0` camera obstructions / `0` unrigged moving principals / `0` missing textures, and passed visual frame checks on extracted MP4 frames.


Production Engine 2.0 execution reliability. A two-shot Radawn preview in build/engine2-radawn passed inspection, yielded an animatic review token and correctly failed the 1080p delivery check. Nineteen focused tests passed including four rejection and invalidation tests and Blender timeline export. Open work includes the separate scene queue, character and environment qualification, full dependency tracking, rendered performance analysis and six cinematic benchmarks. Creator approval remains required before rebuilding Even Roses Die Part 01.

## December 13 • Production Engine / The Letter

Built the non-canonical 480-frame review cut with private actor revisions, the three requested cached ElevenLabs takes and modular scenery. The capital, market and woodland each have 96-frame motion studies. The dialogue, walk and 13-second continuity cuts are extracts from the tavern render. The six studies are review material.

- Qualified 42 distinct FBX components across the four sets. The tavern has 658 placements. The local production copies retain source materials, rig inputs and asset digests.
- Corrected marker-camera inspection, blank preview rejection, armature rotation, chair direction, letter pivot and capital mist. The verified grip proxy improved from 76 mm to 0.18 mm peak separation.
- The final technical check found no camera obstruction or missing image. The five named test modules in docs/letter.md exercise the supporting gates. Artistic review remains blocked for facial performance, finger contact, seat and garment behavior. Full district continuity and city-wide art direction are still in development.
- See docs/letter.md and build/letter/index.html. Do not promote this as a finished episode or an approved benchmark.

## Performance score v1 checkpoint

33 targeted tests passed. Executed a two-actor plan on a pinned copy, rendered five matched samples, a 34-frame nonverbal clip and a 96-frame reference-guided Radawn market study. No new voice requests. Mesh contact, phonetic timing, world continuity and real cross-model studies remain open. See docs/performance-score.md.


## Animation Engine 2.0 — phase 1

Added opt-in smooth gait timing, swing/root easing and a guarded grounded-walk adapter. Six pure timing tests passed locally; Blender rig and render checks are pending. Existing approved media and default score paths remain unchanged. See docs/animation-engine-v2.md. No visual approval claimed.


## Animation Engine 2.0 experimental systems

Added rounded walk/run and quadruped paths, explicit retarget/acting/viseme adapters, bounded secondary-motion response, preference experiments and extended review jobs. New tests authored, not executed by remote author; local Blender evaluation and artistic review pending. No production promotion.

Additional opt-in local skinned-rig render review, digest-pinned BVH/FBX/glTF import, and native cloth setup added; not yet executed or approved in Blender.


## Project Ascension — first integrated slice

Added deterministic planning, geometric camera candidates, CPU visual metrics, evidence-gated dependency readiness, immutable production knowledge, camera preference ranking and world/rig/effects/audio/budget data helpers. Ten pure Python test cases passed in the remote container; the synthetic example compiled 120 frames and 23 jobs, and the camera catalog produced 36 candidates. Blender projection and all private-rig/production review remain pending. The existing score compiler integration has not been executed in the isolated test environment. No art approval or default migration claimed.


## Core 3.0 consolidation

Fourteen pure state/runtime/navigation tests passed remotely; three Genesis integration tests authored for local verification. Added SQLite event ledger, completion-time IR, artifact-verified runtime, fail-closed local navigation and truthful Genesis/Director diagnostics. Core CLI and review jobs added. Blender and full production regression tests pending; no approved production migration or visual claim.


## Project Synapse v1

Fifteen new pure Python tests passed remotely. Synthetic 12-shot experiment: 48 fresh jobs, 2 selective jobs, 4 coarse-read invalidations, identical final artifact hashes, 23,165-byte graph and 1,521-byte capsule payload. One run took 0.0941 s fresh and 0.00865 s selective. These are planning results, not rendered-video quality or performance. Blender projection smoke test authored but not executed remotely. Creator reported predecessor tests passed; logs not reviewed. No main promotion or private production modifications.


## Architecture generation v2

Six pure ward tests passed across 60 layout combinations (470 accepted parcels, 112 rejected, four roof families). Native Blender adapter and local still benchmark authored; Blender validation and visual quality pending. Legacy defaults and approved production untouched.

Façade and profiled roof pure geometry tests also passed: 13 new tests total. Native Forge integration and actual rendering still require local verification.


## Genesis V3 first slice

Implemented profile inheritance, connected city planning and global parcel reservations. Tests authored; execution and native visual validation pending.


Genesis V3 expansion: five additional pure tests authored, native benchmark available; execution and visual review pending.


## Genesis IV first integrated checkpoint

18 new pure Python tests and 10 inherited V3 tests passed in an isolated source subset matching repository blob hashes. Synthetic fixture: 52 V3 versus 49 V4 ordinary parcels, 16 rejected, 24 preview/13 production/12 cinematic, no reservation conflicts. Native material and civic assembly tests and three-camera render harness authored; not executed remotely. No measured render/quality gain or main promotion. See docs/environment-v4.md.

Genesis IV arch correction: continuous closed ring with positive capital bearing margin across three landmark widths; 29 isolated pure tests passed. Native assembly and rendering remain pending.

Genesis IV native comparison reports bind plans, saved stage hashes, matching camera images and render settings. See docs/environment-v4.md for reproduction and limits.


## Virtuoso I

Declarative capability qualification and beat-to-Core compilation over Synapse, fixed native research route and receipt audit. See docs/project-virtuoso.md; no alternate runtime or automatic approval.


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
