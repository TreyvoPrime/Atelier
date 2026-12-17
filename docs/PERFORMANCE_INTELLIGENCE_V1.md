# Performance Intelligence V1 — development checkpoint

## Architecture and evidence

Base: Motion Sculpting V3 branch, commit 458636f30338cc927bfa18752e4a64f0a99fa509. It contains the Actors Guilde V2/V3 implementations. V1 adds an opt-in compiler; it does not replace existing production code.

- `director/performance_intelligence.py`: schema-validated narrative graph, immutable cached DNA profiles, continuous internal and authored visible emotional states, asymmetric rise/recovery, emotional restraint and leakage, competing intent weights, distance-weighted attention with hysteresis and individual reaction delays, eye/head rate limiting, speech-responsive social attention, asymmetrical gesture envelopes, breathing and posture, explicit channel ownership, deterministic sampled outputs, fingerprints and actor-level dependency reuse.
- Reuses existing V2 facial control map, world-angle functions, validation, viseme interpolation and digest. The V2 speech compiler executes for each newly compiled actor. Existing speech alignment retains exclusive ownership of its four channels.
- `director/performance_intelligence_blender.py`: opt-in calibrated binding adapter via actual Actors Guilde V2 preflight/bake. It writes keys only when all required channels resolve unless the caller explicitly opts into a partial review. It requires isolated, unanimated rigs and does not replace an original scene.
- `director/__init__.py`: lazy exports, removing eager Blender dependency for native compilation. Existing public names are preserved; full repository regression not executed.
- `examples/actors_guilde/performance_intelligence_studies.py`: five 8-second numerical studies, actual prior V2 compiler baseline, full output plans, diagnostics and cold/reuse timings.
- `tests/test_performance_intelligence.py`: 17 regression tests.

## Research rationale

FACS is a descriptive facial movement vocabulary, not a generative emotion model; use explicit calibrated rig controls and authored state instead of claiming emotion inference. Reference: Ekman/Friesen discussion in *Computer Animation*, https://www.sciencedirect.com/topics/computer-science/facial-action-coding-system and https://pmc.ncbi.nlm.nih.gov/articles/PMC3008166/.

Head/eye contributions can be individualized and coordinated with environmental targets; reference: Andrist et al., https://www.microsoft.com/en-us/research/publication/a-head-eye-coordination-model-for-animating-gaze-shifts-of-virtual-characters/.

Behavior planning and multimodal realization are separable; SAIBA/BML background: https://ict.usc.edu/pubs/Gesture%20with%20Meaning.pdf. Motion matching depends on source motion and is not a substitute for all gestures: https://www.ubisoft.com/en-us/studio/laforge/news/6xXL85Q3bF2vEj76xmnmIu/introducing-learned-motion-matching. These are established inspirations, not a claim of an industry-first invention.

## Graph contract

`version` = atelier.performance-intelligence/1; fps 12..60; frames 2..120 seconds; up to 32 actors; head/target tracks cover the entire frame range. +Y forward, +Z up, world metres, clockwise yaw toward +X in degrees. Eye offsets are world-space, explicitly calibrated. Each actor has DNA parameters, head and eye tracks, heading, initial state, ordered authored beats, speech interval/viseme alignment. Beat fields: frame, internal, visible, intents, attention, react, overrides. Emotional dimensions are artistic values, not diagnoses. States default unspecified dimensions to neutral at each beat; signed valence is stored but is not yet independently mapped to controls. DNA is JSON data associated by actor ID; Persona registry persistence is not wired. Intention changes and director overrides are authored; overrides may be abrupt. Continuous state is maintained within a graph across camera cuts, not across independently compiled graphs.

## Reproduce

From the repository root:

    python -m unittest discover -s tests -p test_performance_intelligence.py -v
    python -m examples.actors_guilde.performance_intelligence_studies --out build/pi-v1-studies

Use a new output folder. To bake an existing approved isolated stage in Blender with explicit calibrated mappings:

    blender --background --python-exit-code 1 --python director/performance_intelligence_blender.py -- --stage APPROVED_STAGE.blend --graph build/pi-v1-studies/A-emotional-transition/graph.json --bindings CALIBRATED_BINDINGS.json --out REVIEW.blend

Run with repository root on Blender Python's import path. Bindings follow existing Actors Guilde V2 contract: actor -> morphs/bones; morph binding has object, key, gain; bone binding has object, bone, axis (0..2), gain (degrees per control unit). No rig name or bone axis guessing. New channels require calibrated mappings. Use identical source stage and appropriate mappings for V2 baseline via its existing adapter; no visual comparison is claimed here.

## Executed results (local Linux, Python 3.13.5, AMD EPYC 9V74)

Verified source blobs:
- compiler 87b4458140e42951c0d7dd55b41f1711f425ae76
- V2 dependency d03e17f8cbc5ae8466e4b516fe646a414f57cc7c
- legacy baker d9fcde34907b2ac8d46e830b1122e773fcc2c2cd
- lazy init fc72f0ee5c930c7f0b0dd0197f58acaeb16e865b
- tests cfcbde276409fa2b75d454b2bdd73097aaa6789c
- studies 6390f61d1bfe783621fc49f055f673794ce88795

17/17 new tests passed in 0.437s. Five numerical studies completed, 3456 actor-frame samples per variant, with identical results on verified actor-cache reuse. Single-run timings in milliseconds (baseline / intelligence / reuse): A 11.25 / 31.07 / 8.72; B 19.64 / 53.89 / 19.19; C 18.67 / 47.32 / 17.86; D 9.49 / 29.48 / 9.92; E 154.39 / 336.34 / 115.11. Not a desktop/GPU or memory benchmark. In B, peak frown control 0.083587 reserved vs 0.266920 expressive; end sadness state 0.171610 reserved vs 0.001806 expressive. In E, 10 distinct first-blink peak frames among 12 civilians. These are normalized authored controls, not artistic scores.

GitHub Actions runs 49976096982, 49976351748 and 49976422433 reported failure without accessible job steps/logs. Local tests are independent, not a CI pass.

## Outstanding qualification

No Blender runtime or approved production rigs available in local environment. The adapter is unexecuted in Blender. No rendered comparison, approved Kordian Study F, evaluated mesh/contact diagnostics, verified Render Bridge archive or active release. Motion Sculpting V3 and Actors Guild V3 are present on base branch but not invoked by this compiler; locomotion and vocal cues are data, not native motion or voice outputs. Temporal Sculpting, Draftwire occlusion, Persona registry, full NLA layering, Director Forge and USS integration are incomplete. Native inspection measures sampled controls, not joints or rendered deformation. No actual spatial movement or collision solution from social-space preference. No lip audio or semantic speech synthesis. No complete production or industry-first claim. Preserve active releases.
