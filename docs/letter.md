# The Letter • review workflow

This non-canonical benchmark uses the local Even Roses Die library and Atelier's Blender environment. It does not replace Part 01. The stage, speech, and renders stay in build/letter. Keep the folder layout when opening the editable Blender file. Existing scene outputs are working copies. Archive a revision before rebuilding in the same directory.

## Reproduce the working scene

Run from the repository root using the Atelier virtual environment, with FFmpeg and ffprobe on PATH. EVEN_ROSES_ASSETS defaults to Desktop/Even Roses Die. Production-specific source hashes in productions/roses/letter/models.json prevent silent actor substitution. These identify the inputs used in review and do not establish approval or redistribution rights.

1. Run `python -m production.letter_audio` to resolve the three cached takes. Only pass `--record` if authorized to purchase missing takes. Existing WAV takes in the output folder can be reused directly.
2. Run `python -m production.letter_mix` to assemble the dialogue, ambience and two synthesized foley gestures.
3. Run `python -m production.letter`, `python -m production.letter_cast`, then `python -m production.letter_finish`. This writes ward.blend, cast.blend and stage.blend. Each step starts at its preceding editable checkpoint.
4. Run `python -m production.letter_review --board` for five stills and the technical report. Inspect the shots before spending time on animation. The operator can render review media while delivery remains blocked.
5. Run `python -m production.letter_review --preview` to generate all 480 frames. A resumed job checks the stage hash. Archive the frames folder before changing the stage. Remove individual damaged frames from the active review copy before resuming.
6. Run `python -m production.letter_evidence` and then `python -m production.letter_review --audit`. The first measures frame changes, extracts the board and C/D/F trims, verifies both streams and decodes the review file. The second includes joint, timing, plant, contact, provenance, camera and image checks. Performance review remains a delivery blocker on this benchmark.

## Exterior studies

Run `python -m production.ward_studies build crown market grove`, then use the same invocation with `render` in place of `build`. Each district gets an independent scene, inventory, camera, and three stills. After inspection use `preview` for four seconds of half-size motion. Substitute one study name to iterate on that scene alone.

## Limits

These studies exercise shared kit placement, camera binding, rig controls, material treatment and review. The staging, actor landmarks and shot choices are production-specific. The shots are directed from the written brief. No approved visual comparison baseline has been established. Dialogue shapes use recorded energy and estimated visemes. The landmark controls are approximations on textured meshes. Rig tip distance is a proxy for grip contact. Material and timing checks cannot establish physical finger contact, emotional acting or creator approval. No episode reconstruction is authorized by a successful test.

Run the targeted regression suite with `python -m unittest tests.test_execution tests.test_performance_review tests.test_asset_inventory tests.test_cinema tests.test_rigging_forge`. The current 21 tests cover pin changes, malformed placements, silent faces, timing mismatches, failed renders, camera cuts, rig checks and review state.
