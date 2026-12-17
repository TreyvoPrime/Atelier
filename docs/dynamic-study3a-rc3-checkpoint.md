# Dynamic Study 3A — RC3 engine checkpoint

Base: atelier-dynamic-cinematic-study3. Existing Qualification-R3 Drive output and active Render Bridge manifest are preserved. This branch is not a published Render Bridge release.

## Baseline findings
- RC2 pose interpolation stops the derivative at every key even when the channel should continue moving.
- RC2 selects a fixed walk or run cycle from a style; distance-driven motion can stop mid-swing.
- Authored movement did not expose terrain height, although the underlying gait sampler can sample it.
- Track is one-dimensional; world-space footfall planning and a curved path adapter are missing.
- Existing performance, secondary motion and rigging modules should remain authoritative; do not introduce duplicate solvers.

## Implemented
- Periodic slope-limited cubic interpolation in pose_first.py, preserving key values and the legacy call signature.
- Optional ground callback for authored foot targets.
- New locomotion_rc3.py: explicit alternating swing intervals, fixed world-space stance targets, leg-length/pace-dependent cadence, artist-authored path and terrain callbacks, terminal settling and target-level contact reports.
- Regression suite: exact key values, bounds, periodic derivative, ground offset, missing evidence, idle, and 12 combinations of body proportions, pace and paths.

## Open qualification gates
The contact timeline is opt-in and has not been wired into the private Study 3A scene builder. It does not solve skeletal reach, body balance, obstacle navigation, exact collision, foot orientation or garment motion. Target checks cannot certify evaluated meshes. Curved paths require a supplied arc-length path. Real character rig, Actors Guild, Motion Sculpting V3, Temporal Sculpting, Draftwire, USS and Accelerator integrations remain unqualified. No native render or matched artistic comparison was executed for this branch. Existing Drive R3 build/reopen logs are separate evidence, not evidence of this code.

## Required native handoff
Obtain the exact existing R3 source bundle and scene adapter, preserve the approved Kordian asset and camera, wire ContactTimeline as an opt-in control provider, solve reach and pelvis using the existing rig, compare evaluated soles and joints against the actual terrain at every frame, bake motion and secondary dynamics in physical time, and rerender the same RC2 shots. Test three actual rigs and record measured timing and memory. Publish a new immutable bundle only after verifying its hash, contents and Render Bridge builder contract; do not overwrite an existing R3 artifact or claim approval from target-only reports.

Run: python -m pytest tests/test_locomotion_rc3.py

Status: implementation checkpoint; native qualification pending.
