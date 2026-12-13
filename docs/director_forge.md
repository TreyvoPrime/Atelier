# Director Forge — Central Cinematic Intelligence & Production Direction

**Director Forge** ([director/](../director/__init__.py)) acts as the central creative orchestrator for StoryForge, translating narrative intent into capability-negotiated requests across World, Rigging, Character, Effects, Intensity, Lighting, Audio, Camera, Continuity, and Post systems.

## Modules & Capabilities

1. **Core, Capability Discovery, Narrative Intelligence, Scene Intent & Arbitration ([director/core.py](../director/core.py)):**
   - `discover_studio_forges`: Probes actual runtime modules so Director Forge never assumes planned/missing systems are available.
   - `ProductionDirectionProfile` & `BUILTIN_DIRECTION_PROFILES`: Multi-genre profiles (`dark_political_fantasy`, `lighthearted_animal_adventure`, `supernatural_mystery_drama`, `action_short`) regulating stillness, shake limits, music/effects restraint, shadow contrast, and motifs.
   - `analyze_narrative_script` & `build_scene_intent`: Parses scripts into multi-beat `EmotionalBeat` arcs + `SceneIntentManifest`, tracking audience vs. character knowledge states without altering approved dialogue or canon facts.
   - `ForgeRequest`, `ForgeResponse`, and `resolve_creative_conflict`: Schema envelopes and deterministic 7-tier priority arbitration (`technical_validity > approved_canon > narrative_clarity > character_performance > visual_continuity > artistic_quality > resource_efficiency`).

2. **Acting, Camera Candidates, Artistic Restraint, Review & Workbench ([director/orchestrator.py](../director/orchestrator.py)):**
   - `direct_scene_acting`: Translates beats + subtext cues into live Rigging Forge performance calls or logs `rig_capability_mismatch` fallbacks when a model lacks morphs.
   - `CameraCandidateEvaluator` & `plan_shots_with_direction`: Scores candidate framings (including `institutional_power` wide scale), generates portrait/widescreen reframings, plans J-cut/L-cut overlaps, and checks 180-degree screen direction.
   - `apply_artistic_restraint`: Blocks excessive camera shake, constant fog, heavy effects spam, and unmotivated dramatic music.
   - `DirectorForge`, `review_against_intent`, `DirectionMemory` (per-production rule learning requiring >= 2 repeated corrections), and `director_workbench_snapshot`.

3. **Benchmarks A–F ([director/benchmarks.py](../director/benchmarks.py)):**
   - Validates populated capital city scale, rural family farewell restraint, interior dialogue J/L-cuts & eyelines, moonlit supernatural creature reveal, quiet institutional rejection scale, and multipart continuity across `build/director-forge-benchmarks/01_director_benchmarks.png`.
