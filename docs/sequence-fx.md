# Sequence FX — local decorative action-cinema cues

Part 9 preparation. Use existing creature animations, world assets, cameras
and voice profiles. The new cue compiler supplements Effects Forge, rather
than replacing it. Four reusable effects: horizontal stylized ripple rings,
vertical magical halos, drifting glimmers, and partial light ribbons. All
are decorative geometry, not fluid, physics or creature behavior simulation.
No provider calls or asset downloads. Explicit shot/world labels let artists
reuse recipes across sets; actual worlds must already exist and be staged by
the operator. This does not build or switch worlds, retarget rigs, add camera
motion, or generate character action.

Copy benchmarks/sequence-fx-example.json and replace illustrative timings,
shot IDs and world coordinates with actual authored stage values. All shots
must cover the timeline exactly and cues remain inside one shot. 24 or 30 fps,
maximum 160 effect objects and 24,000 frame-samples per recipe; no new
renderer settings. World labels are metadata, not collection visibility.

From a reviewed checkout:
    $stage = "build/reserve-part9/prepared.blend"
    $hash = (Get-FileHash $stage -Algorithm SHA256).Hash.ToLower()
    .venv/Scripts/python -m production.sequence_fx $stage --expected $hash --recipe build/my-fx.json --out build/reserve-fx

Review the returned digest. Repeat with --approve DIGEST to bake an editable
candidate.blend into the new output directory. The source is untouched.
Requires existing packed EEVEE stage, exact timeline and no linked libraries.
The adapter checks director shot ranges when present; otherwise the authored
recipe is the only shot-boundary source. Use the candidate as the prepared
stage for reserve_board, with a new source hash and fresh board review.
Check effects at opening, midpoint, end and on adjacent cuts; inspect actual
motion, occlusion, line visibility, intensity and character readability before
full render. Use existing Effects Forge for authored weather and water where
already qualified. No automatically approved result or measured speedup.

Seven isolated cue compiler tests passed, including deterministic repeat,
cut boundaries, timeline coverage, count budget, smooth glimmer size
envelope, nonfinite input and duplicate cue IDs. Blender adapter not tested
natively; no real Reserve assets or footage available in development.
