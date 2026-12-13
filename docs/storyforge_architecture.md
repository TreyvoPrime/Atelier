# StoryForge — Code-Driven 3D Cinematic Anime Production Architecture

**StoryForge** ([storyforge/](../storyforge/__init__.py)) unifies Atelier's specialized engines (`forge/`, `terrain/`, `interior/`, `rigging/`, `studio/effects_forge.py`, `studio/intensity_forge.py`, `audio/`, `studio/lighting_director.py`, `studio/post_process.py`, and `studio/inspector.py`) into a serialized, studio-wide animated production pipeline.

## Architecture Modules

1. **Production Hierarchy, Format Reframing & Canon Locks ([storyforge/hierarchy.py](../storyforge/hierarchy.py)):**
   - Models `Studio -> Series -> Season -> Episode -> Part -> Scene -> Shot -> Frame` (`ProductionHierarchy`, `SeriesSpec`, `SeasonSpec`, `EpisodeSpec`, `PartSpec`, `SceneSpec`, `ShotSpec`, `FrameSpec`).
   - Supports dual distribution from one unified canon: e.g. serialized vertical `9:16` social parts AND an uninterrupted `16:9` full episode inheriting the same Visual DNA, characters, voices, locations, pronunciation dictionary, and continuity state.
   - `reframe_camera_for_aspect` intentionally adapts camera pullback, lens, and safe zones for portrait vs. widescreen instead of center-cropping.
   - `ReviewCanonRegistry` enforces `draft -> in_review -> approved_canon -> locked` workflows and dependency-based shot invalidation (`dependency_invalidate`).

2. **Narrative, Pronunciation, Performance & 180-Degree Cinematography ([storyforge/narrative.py](../storyforge/narrative.py)):**
   - `parse_script_to_plan` maps script beats (`dialogue`, `environmental`, `emotional`, `fantasy_action`) with deliberate pauses and silence without mutating approved lines.
   - `PronunciationDictionary` normalizes fictional names and locations for consistent TTS delivery.
   - `CinematographyDirector.audit_screen_direction` flags 180-degree axis crossings across speaker/listener shots.
   - `direct_character_performance` coordinates **Rigging Forge 2.0** (`generate_lipsync_tracks`, `GazeController`, `PerformanceLayerBlender`, `MovementProfile`, `HandPoseLibrary`) across speaking and listening characters simultaneously.

3. **Continuity Forge ([storyforge/continuity.py](../storyforge/continuity.py)):**
   - `ContinuityTracker` and `audit_continuity` track and audit cross-shot, cross-part, and revisit state for architectural identity (`architecture_digest`), delivered dialogue IDs, weather jumps, lighting direction flips, costumes, hairstyles, missing accessories, character teleportation, voice changes, and creature scale consistency.

4. **Character Canon, World Civilizations, Supernatural Creatures & Post/Iteration ([storyforge/canon_world_creatures.py](../storyforge/canon_world_creatures.py)):**
   - `CanonicalCharacter`, `CharacterCanonRegistry`, and `check_reference_views_consistency` manage versioned 4-angle character identities, embroidery/accessory lists, voice IDs, and rig manifests.
   - `WorldCivilizationEngine` builds socio-economically differentiated settlements (`capital_prosperous`, `lower_district`, `rural_hamlet`, `wilderness_ruins`) with staggered non-synchronized NPC schedules.
   - `SupernaturalCreatureDirector` separates creature anatomy/rigging (`generate_creature_skeleton`) from **Effects Forge** aura emitters and motivated light sources (`CreatureEntity`).
   - `PostDeliveryConfig`, `prepare_post_delivery`, `inspect_scene_aware_quality` (protecting intentional stillness in dialogue/emotional scenes), and `IterationPipelineRunner` (3-stage gate without auto-approval).

5. **Validation Benchmarks ([storyforge/benchmarks.py](../storyforge/benchmarks.py)):**
   - Exercises all 6 acceptance scenarios (§22): Capital vs. Hamlet settlements, Multi-part hierarchy & continuity, Interior dialogue & garment/hair animation (`rosery_rigged.glb`), Nighttime scene + supernatural winged creature, and scene-aware Iteration Forge gating.
