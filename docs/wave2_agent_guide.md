# Atelier Wave 2 Upgrades — AI Agent & Systems Integration Guide

Wave 2 extends `TreyvoPrime/Atelier` (`main` post-PR #27) with three pure-Python/NumPy, Blender-optional subsystems engineered for fast-paced anime battle production (*Even Roses Die* & vertical 9:16 Reels delivery) without overlapping existing `TerrainForge`, `DirectorForge`, `UniversalSceneCompiler`, or `studio.cinema` baselines.

## 1. Procedural Anime Battle Terrain (`terrain/anime_battle.py`)
- **Primary API**: `AnimeBattleTerrainSpec`, `generate_battle_terrain(spec)`, `decimate_to_stylized_grid(heightfield, width, length, step)`, `apply_impact_crater(...)`, `compute_depth_fog_layers(...)`.
- **Integration**:
  - `generate_battle_terrain` produces terraced low-to-mid poly cliff silhouettes, a flattened combat `arena_mask`, `cliff_mask`, `erosion_wear_mask`, and `scorch_eligibility_mask`.
  - `apply_impact_crater` carves radial craters with uplifted ejecta rims and emits `decal_hooks` (`surface_discoloration`, `cracks`, `dirt_stain`) formatted directly for `terrain.decals.place_ground_decals(...)`.
  - `compute_depth_fog_layers` outputs multi-band aerial perspective weights plus an `atmosphere_recipe` compatible with `studio.atmosphere.resolve(...)`.

## 2. Dynamic Action Cinema & 9:16 Safe-Zone Tracking (`studio/action_cinema.py`, `director/core.py`)
- **Primary API**: `ACTION_CAMERA_MOVES` (`whip_pan`, `crash_zoom`, `dutch_tilt`, `impact_shake`, `snap_orbit`, `match_cut_push`), `evaluate_action_camera(...)`, `compute_beat_dutch_tilt(beat, profile)`, `validate_180_axis(shots, line_of_action)`, `suggest_axis_safe_eye(...)`, `compute_match_cut_frame(...)`, `VerticalSafeZoneTracker`.
- **Integration**:
  - `director.core.discover_studio_forges()` now discovers `"action_cinema"`, `"combat_motion"`, and `"anime_battle_terrain"`.
  - `director.core.evaluate_beat_camera_grammar(beat, profile)` maps `EmotionalBeat` + `ProductionDirectionProfile` (respecting `max_camera_shake` and `camera_style`) to Wave 2 camera grammar.
  - `VerticalSafeZoneTracker` uses `storyforge.hierarchy.DELIVERY_FORMATS["vertical_social"]` (`9:16`, top/bottom Reels UI safe margins) to project 3D rig points and compute automatic pullback/aim corrections.

## 3. Combat Animation & Motion Sculpting (`animation/combat_motion.py`, `director/genesis.py`)
- **Primary API**: `CombatTimingSpec`, `evaluate_combat_timing_curve(t_norm, spec)`, `quantize_to_stepped_cadence(frames, values, step_mode, hold_frames)`, `sample_combat_curve(...)`, `compute_smear_vectors(...)`.
- **Integration**:
  - Supports **stepped-twos** (`12fps` feel at `24fps`), **stepped-threes**, and **adaptive** (`on-ones` during high-velocity strikes, `on-twos` elsewhere) while preserving `hold_frames`.
  - `director.genesis.WAVE2_COMBAT_ACTIONS` and `director.genesis.expand_combat_intent(intent_row, fps)` expand high-level combat intents (`strike`, `dodge`, `clash`, `impact_hold`) into `UniversalCue` sequences without altering `GENESIS_ACTIONS`.

## 4. Blender `bpy` Adapters (Non-Overlapping Pipeline Hooks)
1. **Battle Terrain Adapter (`terrain/anime_battle_bpy.py` -> `terrain/engine.py`, `terrain/decals.py`)**:
   - `build_anime_battle_mesh_bpy(scene, spec, ...)`: builds flat-faceted (`smooth=False`) cel-shaded battle arena meshes in Blender.
   - `apply_crater_and_decals_bpy(...)`: deforms terrain vertices with `apply_impact_crater(...)` and places decals via `terrain.decals.place_crater_decals(...)`.
   - `apply_depth_fog_to_scene_bpy(scene, ...)`: configures `world.mist_settings` and attaches `atelier_wave2_depth_fog` metadata + `atmosphere_recipe`.
   - `TerrainForge.build_anime_battle_arena(...)` & `TerrainForge.apply_battle_crater(...)` expose these directly on `TerrainForge`.
2. **Action Cinema Adapter (`studio/action_cinema_bpy.py` -> `studio/cinema.py`)**:
   - `apply_action_camera_rig_bpy(stage, shot, offset, fps, ...)`: keyframes `location`, `rotation_euler` (with beat-driven dutch roll), `data.lens`, and `data.dof.focus_distance`, applies `VerticalSafeZoneTracker` pullback, and tags `wave2_motion_blur_hint`.
   - `studio.cinema.camera_for(...)` automatically dispatches to `action_camera_for(...)` when `shot.get("movement") in ACTION_CAMERA_MOVES`, preserving all standard camera movements.
3. **Combat Motion Adapter (`animation/combat_motion_bpy.py` -> `production/performance.py`)**:
   - `apply_stepped_combat_curve_bpy(...)`: keyframes pose-bone quaternions with `CONSTANT` F-curve interpolation for stepped twos/threes.
   - `apply_hitstop_plateau_bpy(...)`: locks bone transforms across `hold_frames` at impact.
   - `apply_smear_vectors_bpy(...)`: applies volume-preserving (`sx * sy * sz == 1.0`) squash-and-stretch along velocity vectors.
   - `production.performance.apply_combat_performance_pass(...)` evaluates `Performance` channels along stepped sakuga timing curves without altering `production/performance.py:main()`.

## 5. Render Bridge V5 Showcase & One-Step Render Preset (`build_scene.py`, `studio/wave2_render_bridge.py`)
- **Fixed Entry Point (`build_scene.py`)**: Implements the Render Bridge V5 (`atelier-python-v1`) contract:
  ```bash
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python build_scene.py -- --out <output_dir> [--preset wave2_action_showcase|wave2_vertical_reel]
  ```
- **What `build_wave2_showcase_scene` Wires**:
  1. Stylized low-to-mid poly battle arena, impact crater decals, and depth fog (`terrain/anime_battle_bpy.py`).
  2. 3-shot action sequence (`whip_pan`, `crash_zoom` with `EmotionalBeat` dutch tilt + optional 9:16 `VerticalSafeZoneTracker`, `impact_shake`) dispatched via `studio.cinema.camera_for(...)` with `timeline_markers` bound for Render Bridge `render_scene.py`.
  3. Stepped-twos combat motion, impact hitstop plateau, and volume-preserving smear vectors (`animation/combat_motion_bpy.py`).
  4. Wave 1 sakuga VFX (`EffectsForge.build_non_ribbon_sakuga_clash`) + MultiLayer EXR compositor passes (`engine.render.configure_exr_passes`).
  5. Writes `scene.blend` + `qualification.json` satisfying Render Bridge V5 reopen validation.

## 6. Verification
Run all pure-Python, mock-`bpy` adapter, and Render Bridge verification suites from repo root:
```bash
python -m unittest tests/test_wave2_upgrades.py tests/test_wave2_bpy_adapters.py tests/test_wave2_render_bridge.py -v
```
