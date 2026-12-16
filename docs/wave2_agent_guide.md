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

## 4. Verification
Run the pure-Python verification suite from repo root:
```bash
python -m unittest tests/test_wave2_upgrades.py -v
```
