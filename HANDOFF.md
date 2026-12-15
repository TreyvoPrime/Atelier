# Phase 1 architecture

The host runs Python 3.11 with the Blender 4.5.3 Python module. This is the local Blender engine with EEVEE, glTF, FBX, OBJ and native library support. The desktop UI is optional.

| Directory | Responsibility |
|---|---|
| engine | JSON and license-record validation, scene lifetime, render settings, transparent PNG rendering and final plate composition |
| assets/characters | Immutable identities, source pins, import bindings and rights |
| geometry | File-format adapters, armature/mesh selection and model-space measurements |
| animation | Pose convention and future motion data |
| expressions | Named shape-key weights |
| materials | Cel node conversion that reuses imported base-color, UV and alpha networks |
| cinematography | Cameras relative to character height and declared forward direction |
| lighting | Key and bounce lights, exposure, atmospheric palette and plate settings |
| styles | Ordered shadow thresholds, face control, eye light floor, edge colors and glossy hair lobe |
| production | Source preparation, import staging, shot jobs, caching, contact sheets and FFmpeg assembly |
| benchmarks | Scene specification and reviewed PNG outputs |
| tests, docs | Technical checks, visual checks, setup and dependency/license records |

## Import path

A reviewed manifest resolves to pinned source bytes. The benchmark uses embedded glTF 2.0 inside VRM 0.x. The adapter promotes legacy per-primitive morph labels and removes the unlit material flag in a derived copy so Blender exposes base color and opacity to the cel shader. It leaves the original bytes intact. Blender imports the skeleton, skin weights, textures and material slots. The character binding selects a head bone and skinned meshes, applies configured arm rotations and sets expression weights. Static props may take the same import path up to staging and skip character binding. Each import starts in a clean scene.

## Rendering and cache boundaries

A scene chooses a character, style, camera, light and quality. The reference material multiplies painted albedo by a constant color ramp driven by EEVEE diffuse lighting. The face role mixes a broad horizontal light plane around the head anchor with a small amount of geometric diffuse lighting. Eyes preserve authored catchlights. Hair adds a thresholded glossy lobe. Silhouette accents use grazing-angle shading on selected material roles. Studio lights give quantized direct illumination, a preset tint carries the palette, and view settings control exposure and gamma. A deterministic camera-space plate sits behind the transparent character.

Cache keys incorporate the manifest and sidecar hashes, expression, camera, lighting, selected rendering settings, code, Pillow and Blender versions. Render to a temporary PNG and rename after validation. Identical three-quarter/daylight shots reuse one cached frame. Reference images in Git survive deletion of the disposable cache. Hardware or driver changes can alter EEVEE sampling; use a fresh frame cache when changing GPU or driver.

## Extension points

Register original work with its own manifest, rig bindings and material-role rules. Add cameras, lighting rigs and styles as JSON. Use native Blender/Rigify for authored control rigs or import baked FBX poses later. Keep paired tests for topology, bindings and appearance. A future Goo Engine experiment should load the same immutable source, camera and lighting and generate comparison images in a separate build. Its extra shader nodes require a dedicated material adapter.

## Character performance

The shared scene builder prepares the same EEVEE portrait rig once per shot. The still renderer uses the archived settings unchanged. The motion runner applies the sunset finish overrides only for this benchmark. The cloth uses eased band transitions and the face, eye floor, grazing edges and hair accents use restrained overrides.

The animation JSON stores time/value curves with eased interpolation and optional holds. A separate character binding maps channels to pose-bone axes, gains and facial morph names. Gaze is authored eye rotation with a lead before the neck and head follow. Breathing is a low-amplitude chest rotation with head compensation. Hair and cloth follow-through use delayed rig controls. On this sample cloth movement comes from weighted sleeve and shoulder deformation. The lens creeps in by 4.5 percent against a static sunset plate. The runner evaluates each exposure at 12 fps and writes numbered PNGs and H.264.

Run the preview before final from the repository root.

    .venv/Scripts/python -m production.performance build/sunset-preview
    .venv/Scripts/python -m production.performance build/sunset-delivery --final

Use a fresh output directory each time. Review the approved still and angle matrix alongside the timecoded performance sheet.

## Production scenes

production.scene validates a versioned recipe using standard Python before importing Blender. The recipe selects catalog IDs for the asset, background plate, lighting, camera, expression and sequence. Preview and delivery use the same execution path. Clips are time-scaled to their assigned duration and can ease from the previous terminal pose. Asset bindings map semantic channels to bones and morphs. The full-body composer projects optional foot contacts into the background plate. The existing still lab and sunset benchmark remain reference entry points.

The optional atmosphere layer in studio/atmosphere.py accepts presets and keyframed scene-wide conditions. It can transform an existing cinematic stage or work from the cinematic brief alongside the modular world kit. See docs/atmosphere.md.

### Director Forge camera checkpoint
Studio retains one shot order. studio.direction.shot_ranges derives inclusive Blender frames from seconds and fps. revise(plan, key, changes={"lens": 65}, duplicate="alternate", index=0) returns an independent draft with parent digest. Keep the parent JSON for undo. Global audio cues stay on the source. studio.cinema.bind_shots targets fresh stages. It embeds the plan as director_plan and keys editable cameras to evaluated root or head positions. Head-relative eye and aim are world-axis offsets from the manifest head bone. Tracking is baked. Rebuild after performance changes. studio.edit resolves shot_id before legacy object names. Stage and plan hashes still gate review.
Rosery portrait experiments run separately via .venv/Scripts/python.exe productions/roses/rosery_portrait.py. Bind-space placement is specific to the SHA-256-pinned protected local mesh. Face patches inherit triangle weights. Outputs stay in fresh build folders.
Cast review uses python -m productions.roses.cast_review with private GLBs in build/cast-look, the local Rosery portrait, and the Astera evidence archive. The four review identities remain separate from the existing reference checkout registry.
Cast review accepts --rosery PATH to compare a candidate Blender file without replacing the baseline.
Radawn opening uses the existing Kit layout, Director Forge shot binding and Quaternius importer. The pack placements live in productions/roses/radawn_opening_assets.json. The Blender stage, asset digests, shots and audio stems are local build outputs.
The local asset inventory is shared by model lookup and texture indexing. Search with python -m studio.asset_inventory ROOT QUERY --kind model. Recipes accept exact relative paths and unique filenames or stems. Ambiguous matches require an explicit path.
For cinematic briefs, medieval_materials: true opts into the local manifest-backed architecture palette. An object mapping palette roles to manifest names selects custom finishes. Kit pieces get meter-scaled UVs while imported assets keep their own material slots and UVs. Incomplete sets retain the existing Kit material.

## Atelier Terrain subsystem (`terrain/`)
Atelier Terrain provides studio-wide asset-first ground rendering, multilayer height-lerp shaders, 3D roads, environmental scatter, conformal ground decals, weather responses, character-terrain interaction, and visual quality inspection across all productions. See [docs/terrain.md](docs/terrain.md).
- **Assets & Ground Material Library (`terrain/assets.py`, `terrain/materials.py`):** Recursive asset discovery across packs, Quaternius texture wiring, wood-plank and Height/AO non-destructive derivation, deterministic tileable map synthesis/caching (`build/.terrain_textures/`), 16 ground surface profiles, domain-warped anti-tiling, specular restraint, and anime cel-hybrid shading.
- **Multilayer Blending & Weather (`terrain/surfaces.py`, `terrain/weather.py`, `studio/atmosphere.py`):** Height-aware splat + detail blending (`moss`, `mud`, `fallen_leaves`, `foundation_wear`), artist-defined `surface_regions`, and keyframed wetness/puddles/mud/snow/frost/dry-cracks/rain-ripples synchronized with `studio.atmosphere`.
- **Geometry, Presets, Roads, Scatter & Decals (`terrain/tiling.py`, `terrain/landforms.py`, `terrain/presets.py`, `terrain/roads.py`, `terrain/scatter.py`, `terrain/decals.py`):** 4 quality tiers (`draft`, `preview`, `production`, `cinematic`) with camera-dependent foreground subdivision & displacement, 24 landforms, 15 editable presets (`TerrainSpec.from_preset`), 9 3D curbed/rutted Catmull-Rom road styles with junction curb suppression, 13 instanced scatter classes, and 11 AO-safe conformal decal types.
- **Grounding, Character Interaction & Inspection (`terrain/integration.py`, `terrain/interaction.py`, `terrain/inspector.py`, `terrain/benchmarks.py`):** Building foundation aprons/steps, `TerrainSurfaceResolver`, dense path elevation sampling, footstep foley extraction (`audio/sfx_foley.py`), dust/water VFX bursts, footprints, extended material/frame ground inspection, and an 8-scene Before/After benchmark suite.
ECIS uses cinematography/integration.json, overridden by integration in a world and then its scene plan. The studio.cinema character path binds existing cel shaders to Eevee diffuse illumination, AO and the imported BSDF. Wetness drives hair and cloth coat. Local ground rays and evaluated mesh contact checks operate at placement. The inspector flags missing bindings and support. Storyboard audit includes a coarse torso/background brightness check.
Character entries support ground, feet (L/R bone names), cloth_bones and cloth_motion. The stance solver uses evaluated per-foot sole samples and solves the knee from hip, knee and ankle joint heads. Wind uses additive local rotation constraints. For separate garments use garments entries containing mesh, pin_group and colliders (mesh names). Blender Cloth runs after skinning. Simulate sequentially from frame one and bake before random-access rendering. Mark non-supporting scenery with walkable=false.

## Universal Asset Harmonization & World Construction Engine (`studio/`, `forge/`, `terrain/`)
See [docs/master_engine.md](docs/master_engine.md) for the complete architecture covering `VisualDNA` ([studio/visual_dna.py](studio/visual_dna.py)), versioned reference & asset vaults with 7-tier resolution ([studio/vault.py](studio/vault.py)), 25-family permanent PBR material variants & non-destructive harmonizer ([studio/pbr_library.py](studio/pbr_library.py), [studio/harmonizer.py](studio/harmonizer.py)), multi-provider candidate scoring & credit conservation ([studio/acquisition.py](studio/acquisition.py)), socket-based modular extraction, 16+ architectural archetypes, organic settlement construction ([forge/modular.py](forge/modular.py), [forge/styles.py](forge/styles.py), [forge/settlement.py](forge/settlement.py)), procedural branching vegetation ([terrain/vegetation.py](terrain/vegetation.py)), 3-level Inspection Chamber validation/auto-repair ([studio/inspection_chamber.py](studio/inspection_chamber.py)), and cross-engine integration bridges ([studio/pipeline_integration.py](studio/pipeline_integration.py)).

## Structural Integrity & Architectural Construction Engine (SIACE)
See [docs/siace.md](docs/siace.md) for the deterministic architectural construction compiler (`BuildingBlueprint`, `ai_intent_to_blueprint`, `StructuralDependencyGraph` in [forge/blueprint.py](forge/blueprint.py)), 2D scanline Boolean coverage & straight-skeleton wavefront hip solver ([forge/geometry_2d.py](forge/geometry_2d.py)), multi-wing/courtyard/polygonal/curved roof geometry & corner mitering ([forge/components.py](forge/components.py), [forge/engine.py](forge/engine.py)), BVH floating-component detection & bounded subsystem repair ([forge/building_inspector.py](forge/building_inspector.py)), 12-socket modular interface contracts ([forge/modular.py](forge/modular.py)), and production render gating ([studio/inspector.py](studio/inspector.py)).

## Effects Forge & Intensity Forge
See [docs/effects_intensity.md](docs/effects_intensity.md) for unified Visual DNA-aware visual effects (`EFFECT_CATEGORIES`, `EFFECT_MATERIAL_FAMILIES`, `SharedSceneState`, `GlobalWindField`, `EffectsVault`, `select_scene_effects`, `EffectsForge`, `inspect_effects_stage`, `repair_effects_stage` in [studio/effects_forge.py](studio/effects_forge.py)), 17-dimensional narrative/emotional coordination (`INTENSITY_DIMENSIONS`, `IntensityTimeline`, `CharacterEmotionalState`, `analyze_narrative_beats`, `IntensityForge`, `inspect_intensity_timeline` in [studio/intensity_forge.py](studio/intensity_forge.py)), and render-gate integration in [studio/inspector.py](studio/inspector.py).

## Rigging Forge 2.0
See [docs/rigging_forge.md](docs/rigging_forge.md) for non-destructive model inspection & semantic region classification ([rigging/inspection.py](rigging/inspection.py)), standardized humanoid/creature skeletons, anatomy-aware skin weighting (`<= 4` influences), garment/hair chains, collision proxies & baked secondary motion ([rigging/skeleton.py](rigging/skeleton.py)), anime-safe facial morphs, voice lip-sync, gaze, layered performance, retargeting, locomotion & prop interaction ([rigging/performance_rig.py](rigging/performance_rig.py)), and versioned `RigManifest`, automated pose/leak validation, bounded repair, GLB round-trip & Step 5d render gating ([rigging/validation.py](rigging/validation.py), [studio/inspector.py](studio/inspector.py)).

## StoryForge — Cinematic Anime Production Architecture
See [docs/storyforge_architecture.md](docs/storyforge_architecture.md) for the unified serialized hierarchy (`ProductionHierarchy`, `ReviewCanonRegistry`, `reframe_camera_for_aspect` in [storyforge/hierarchy.py](storyforge/hierarchy.py)), script/pacing/pronunciation/listening performance & 180-deg direction ([storyforge/narrative.py](storyforge/narrative.py)), cross-part/cross-episode `ContinuityTracker` & `audit_continuity` ([storyforge/continuity.py](storyforge/continuity.py)), and `CharacterCanonRegistry`, `WorldCivilizationEngine`, `SupernaturalCreatureDirector`, `PostDeliveryConfig`, `IterationPipelineRunner` & `inspect_scene_aware_quality` ([storyforge/canon_world_creatures.py](storyforge/canon_world_creatures.py)).

## Director Forge — Central Cinematic Intelligence
See [docs/director_forge.md](docs/director_forge.md) for capability discovery, genre `ProductionDirectionProfile` presets, script/knowledge analysis, `SceneIntentManifest` + `EmotionalBeat` planning & 7-tier conflict arbitration ([director/core.py](director/core.py)), plus rig-aware `direct_scene_acting`, `CameraCandidateEvaluator` with J/L-cuts, `apply_artistic_restraint`, multi-part boundaries, `DirectionMemory`, `review_against_intent` & `director_workbench_snapshot` ([director/orchestrator.py](director/orchestrator.py)).

### Production Engine 2.0 execution milestone

Studio cinema writes review.json after the existing inspector runs. The review binds the plan, stage, audit, inspection, board and every shot panel. Studio edit checks this evidence before issuing a token and again on export. A failed inspection requires correction. An eligible board still needs creator review. Delivery presets require a final-quality board. Rebuild older boards with studio.cinema before requesting a token. Use python -m studio.edit FOLDER --mode animatic to check preview eligibility. Pass the reviewed token with --approved for rendering.

The complete timeline records hashes of the Blender edit and source movies. Export checks the hashes and probes the temporary video for expected frames, frame rate, dimensions and requested audio before publishing. Standalone timeline helpers and the independent production.scene queue remain separate paths.

## Library sets and performance review

studio.kit_stage validates finite metre placements, material slots, texture availability and UV presence. It uses studio.rose_assets and links repeated mesh data through base-centred anchors. Pinned actor revisions live in productions/roses/letter/models.json. rigging.portrait_skin requires a frontal stance and a supplied joint map. rigging.dialogue fits landmark controls and delegates recorded speech to rigging.performance_rig. studio.performance_review supplies reusable provenance, joint motion, timing, prop, stance and rendered-frame checks. studio.inspector follows marker camera cuts across the timeline and rejects entirely clipped images even during preview.

The Letter uses production recipes to assemble those modules with studio.cinema, studio.contact_motion, studio.shading, audio.core and studio.execution. No alternate renderer or automatic artistic approval path is introduced. The [operator notes](docs/letter.md) describe build checkpoints and authoring limitations.

## Operator intent

director.score validates typed actions against production-owned bindings. studio.table_performance and studio.performance_layers execute calibrated poses and deformations. production.letter_score is the first cached-stage adapter. director.comparison checks benchmark input equivalence and routes per-shot defects for bounded review. See docs/performance-score.md for scope and constraints.


## Experimental contact-aware locomotion timing

`studio/motion_timing.py` is a pure timing layer used by the optional `motion_timing` contact bake setting. `LocomotionSolver.bake_grounded_walk` exposes the existing IK solver for calibrated work-copy rigs. Legacy production paths remain unchanged. See [phase 1](docs/animation-engine-v2.md) for constraints and verification.


## Experimental animation systems v2

See [animation systems](docs/animation-engine-v2-systems.md). Pure gait and performance planning, explicit Blender IK/retarget/acting adapters, local pairwise preference learning and synthetic-rig diagnostics are opt-in; no approved production defaults changed.


## Ascension planning and evidence layer (experimental)

`studio.ascension` compiles explicit shot manifests into content-keyed dependency plans, generates geometric camera proposals, measures RGB preview pixels, and stores versioned operator evidence and pairwise preferences. It uses the existing performance score compiler when provided. Optional `production.ascension_camera_review` evaluates and renders cameras on a local work copy; it does not replace the production renderer. The fixed local review bridge adds pure and Blender camera jobs. See [Project Ascension](docs/project-ascension.md).


## Core 3.0 consolidation (experimental)

See [Core 3.0](docs/core-3.md). Canonical state is separated from Blender presentation by the SQLite event ledger and completion-time narrative IR. The Core runtime adapts Ascension plans to artifact-verified fixed handlers with review gates. Legacy Genesis now uses fail-closed local navigation, sampled movement state and explicit proxy/blocked/unsupported cue reports. Full IR and production-handler migration remain outstanding.


## Synapse v1 (experimental)

Synapse projects Core canon and explicit input/job relationships into task-local context, constructs protected presentation alternatives and executes eight fixed planning adapters through Core's artifact runtime. Local Blender observations, paired evidence and human preference records feed the existing Ascension ranker without writing canon. See [Project Synapse](docs/project-synapse.md). Native render-pass capture, full production handlers and artistic validation remain pending.


## Experimental urban architecture v2

Constraint-checked ward grammar and native Forge placement with rotated terrain sampling, parcel reservations, rhythmic facade windows and actual mesh envelope checks. Opt-in Radawn layout_version=2; legacy unchanged. Synapse planning adapters and local benchmark. See docs/architecture-generation-v2.md.


## Genesis V3 experimental hierarchy

See docs/environment-v3.md for inherited architecture profiles, connected street graphs and cross-ward reservations.


Genesis V3 expansion: opening-aware masonry, contextual pigments, monumental reservations and native rendered studies; see docs/environment-v3-expansion.md.


## Genesis IV experimental environmental synthesis

Surface fields and optional native layered facade materials, exterior civic composition, urban field selection, public spaces and sequence-stable native quality tiers extend the existing environment and Synapse contracts. See docs/environment-v4.md. Native validation and artistic review pending.

Use the new environment_v4_compare command on the same manifest in fixed/adaptive and pigment/adaptive modes. Do not substitute synthetic evidence for actual renders.


## Virtuoso I review

Read docs/project-virtuoso.md. Run the fixed test suite and planning benchmark, then the explicitly authorized research-only native review. Report missing capabilities rather than bypassing the route. No final video or artistic approval established.

- Virtuoso planning expansion: 12 planning routes plus the research-only native review; 22 isolated tests passed, including selective camera changes and fail-closed technical diagnostics. Full repository and Blender qualification remain local gates.

Virtuoso approval pin and native evidence verification: 29 isolated tests passed. Use the reviewed compile approval_digest with --expected and --execute; no native qualification or artistic approval yet.


## Accelerator I initial checkpoint

Incremental Core queue and measured Virtuoso runs; explicit optional device/encoder qualification, pinned per-session DINOv2 feature cache, accepted-minute economics and verified-camera local diagnostics. 24 isolated tests passed. Synthetic 48-job verification: 1176 to 48 reads, identical receipt hashes, 8.33x median runtime speedup. Actual GPU/NPU, model, Blender, complete repository and cost-per-accepted-minute validation pending. See docs/project-accelerator.md.
