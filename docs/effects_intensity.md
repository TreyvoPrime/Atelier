# Effects Forge & Intensity Forge

**Effects Forge** ([studio/effects_forge.py](../studio/effects_forge.py)) and **Intensity Forge** ([studio/intensity_forge.py](../studio/intensity_forge.py)) provide Atelier Studio's unified, Visual DNA-aware visual effects, environmental simulation, and multi-dimensional narrative/emotional coordination layers.

## 1. Effects Forge Architecture

- **11 Structured Effect Categories (`EFFECT_CATEGORIES`):** `environmental`, `atmospheric`, `weather`, `particle`, `character`, `material`, `physical_interaction`, `magical`, `cinematic`, `anime_stylized`, and `symbolic`.
- **14 Unified Material Families (`EFFECT_MATERIAL_FAMILIES`):** `smoke`, `fog`, `clouds`, `fire`, `water`, `rain`, `snow`, `dust`, `leaves`, `petals`, `magical_energy`, `light_trails`, `decals`, and `emissive_particles`, managed via `get_effect_material(...)` with **Visual DNA** (`studio/visual_dna.py`) color/roughness/emission adaptation.
- **4 Quality Profiles (`EFFECT_QUALITY_PROFILES`):** `draft`, `preview`, `production`, and `cinematic`, scaling particle counts, subdivisions, and weather density without breaking determinism.
- **Shared Scene State & Global Wind (`SharedSceneState`, `GlobalWindField`):** Single source of truth for wind direction, strength, gusts, turbulence, weather type, wetness, and snow accumulation across foliage, particles, water, and smoke, including architectural shelter attenuation (`shelter_factor_at`).
- **Animated Water, Fire/Smoke, Surface Interactions & Decals (`EffectsForge`):**
  - `build_animated_water_surface`: Multi-wave animated water planes and fountain jets with wind-coupled directional ripples.
  - `build_fire_or_smoke_effect`: Emissive flame cones with optional point-light contribution and wind-drifted smoke plumes.
  - `spawn_particle_emitter`: Seeded continuous or burst emitters (`dust`, `leaves`, `petals`, `sparkles`, `embers`, `rain_splashes`).
  - `trigger_surface_interaction`: Material-aware footstep/contact responses (`stone` -> subtle dust puff, `mud`/`water` -> ripple + splash, `grass`/`leaves` -> disturbed blades/leaves) plus persistent surface decals.
- **Intelligent Effects Director (`select_scene_effects`) & Effects Vault (`EffectsVault`):** Selects context-appropriate effects while enforcing quiet-scene restraint (e.g., an intimate conversation omits heavy particles/fog in favor of subtle dust motes or a single symbolic petal) and persists reusable definitions in JSON.
- **Automated Effects Inspector & Bounded Repair (`inspect_effects_stage`, `repair_effects_stage`):** Integrated into [studio/inspector.py](../studio/inspector.py) (Step 5c) to flag missing materials, non-positive scales, unshielded outdoor wind drift, or excessive particle clutter during `Atelier EffectsForge` renders.

## 2. Intensity Forge Architecture

- **17-Dimensional Intensity Model (`INTENSITY_DIMENSIONS`):** Independently tracks `emotional_intensity`, `narrative_tension`, `physical_activity`, `environmental_activity`, `character_expression`, `cinematic_energy`, `musical_intensity`, `sound_design_intensity`, `visual_effects_intensity`, `atmospheric_intensity`, `suspense`, `urgency`, `wonder`, `melancholy`, `hope`, `emotional_intimacy`, and `narrative_importance`.
- **5 Profiles & 10 Editable Production Presets (`INTENSITY_PROFILES`, `PRODUCTION_PRESETS`):** Supports `intimate_drama`, `action_climax`, `atmospheric_mystery`, `wonder_exploration`, `quiet_reflection`, and 10 genre/mood presets with director overrides.
- **Narrative Beat Analysis & Smooth Timeline Curves (`analyze_narrative_beats`, `IntensityTimeline`):** Converts script/scene beats into inspectable timelines with smoothstep interpolation and saturation/fatigue detection (`analyze_saturation`) so quiet moments and emotional peaks contrast cleanly.
- **Character Emotional State (`CharacterEmotionalState`) & Cross-Engine Coordination (`IntensityForge.coordinate_scene`):** Outputs synchronized directives for **Director Forge** (camera stillness on quiet emotional highs vs dynamic movement on physical peaks), **Performance Forge**, **Motion Forge**, **Audio Forge**, **Effects Forge**, and **Lighting** using explicit conflict-priority rules.
- **Timeline Inspector (`inspect_intensity_timeline`):** Flags flat/monotonous curves, unmotivated saturation, and contradictory emotional/physical clamping.

## 3. Verification & Capability Status

- **Automated Tests:** `tests/test_effects_intensity.py` verifies `GlobalWindField` shelter attenuation, all 14 Visual DNA effect material families, `EffectsVault` persistence, quiet-scene restraint, animated water/fire/smoke/interaction builders, `inspect_effects_stage` / `repair_effects_stage`, all 17 intensity dimensions, `IntensityTimeline` smoothstep interpolation, saturation detection, conflict resolution, and `inspect_intensity_timeline`.
- **Visual & Sequence Validation (`studio/effects_intensity_validation.py`):**
  - `build/effects-intensity-validation/01_env_sim_wind_water_smoke.png` — Cottage, wind-drifted chimney smoke, falling autumn leaves, animated fountain water jet, vegetation, and character.
  - `build/effects-intensity-validation/02_weather_continuity_clear_to_rain.png` — Side-by-side clear daylight vs rain-darkened cobblestone, puddle, and rain streaks.
  - `build/effects-intensity-validation/03_visual_dna_effects_compatibility.png` — Cinematic Anime vs Illustrative Toon Visual DNA material adaptation across water, petals, and ember/fire tones.
  - `build/effects-intensity-validation/04_sequence_contact_sheet.png` & `04_coordinated_sequence.mp4` — 24-frame coordinated push-in with symbolic petal, pond ripples, and muxed audio.
- **Capability Classification:**
  - *Implemented & Verified:* Unified effects/material library, Visual DNA material adaptation, shared wind & weather state, animated water/fire/smoke/particles/surface interactions, `EffectsVault`, `inspect_effects_stage` render gate in `studio/inspector.py`, 17-dimension `IntensityForge`, beat analyzer, smoothstep timeline & saturation check, and cross-engine coordination directives.
  - *Partial / External Integration Boundary:* The validation harness (`_write_scene_audio`) synthesizes a deterministic tonal/wind WAV pad for sequence muxing rather than calling external ElevenLabs dialogue or full multi-stem orchestral scoring; full-episode voice synthesis and orchestral stems remain handled by the studio's dedicated `audio/` pipeline when enabled.
