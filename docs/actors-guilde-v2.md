# Actors Guilde V2 — Living Expression candidate

## Scope and baseline
Branched from Actors Guilde V1 at 39d55d1b6321488e6d0b46bab068fb1ca4ab6f6b. V1 and the approved production systems are not replaced. This is a substantial performance-planning increment and an unqualified Blender review adapter, not a production-ready animation engine. No paid dependency was added.

## Implemented
- `director/actors_guilde_v2.py`: 16 authored emotional dimensions, 13 expression/posture mappings, separate internal and external emotion state, four preset acting profiles, continuous state transitions, seeded blinking and breathing, delayed reaction events, stillness, 8 viseme states, 4 speech controls, speech/expression composition, 6 angular gaze controls, deterministic fingerprint. Emotion state persists through beats within one scene timeline; terminal internal state is exported. No actual cross-scene external state, attention state or clock continuity is implemented.
- World-coordinate target tracks and authored head tracks produce approximate yaw/pitch intentions with two eye offsets, eye lead, head compensation, angular clamps and velocity limits (120 degrees/s head, 240 degrees/s eyes). These are artistic default controls, not calibrated anatomy or actual rig-space gaze accuracy. The coordinate contract is +Y forward, +Z up; headings are degrees clockwise toward +X. Eye offsets are supplied in world coordinates, not dynamically rotated with the head. Rotational coupling and rear-target wrap remain limitations.
- `director/actors_guilde_blender.py`: explicit morph and Euler-bone binding mappings, collision checks, unsupported channel reporting, fingerprint validation, key insertion, output review copy and receipt. Does not synthesize shape keys or guess axes. Rejects pre-existing animation on bound owners and constrained/non-XYZ bones. It does not provide additive NLA composition or live scene targeting; it is intended only for static diagnostic copies. No Blender or bpy available in this execution environment, so runtime behavior, saved file reopening and visual results are unverified.
- `director/actors_guilde_review.py`: plan completeness checks, normalized/angle bounds, gaze velocity flags, articulation/intent counts, constant channels, exact actor/frame changed ranges. These are data diagnostics, not evaluated mesh, actual lip-sync or visual plausibility tests.
- `examples/actors_guilde/lakstin_v2_silent.json`: illustrative 12-second three-person emotional rehearsal, not canon or approved rig positions. No audio assets available. Speech tests use authored synthetic intervals only; no phoneme aligner or recorded-audio validation.
- 22 focused standalone tests pass. Final code, test and example Git blob hashes were compared against the local files. Full repository regression was not run.

## Local rehearsal measurements
24 fps, 288 frames, 3 actors, 864 actor-frame samples, 26 control channels per sample, no dialogue. Final sample compilation 0.0589 seconds; compact plan 701,042 bytes. Repeat compilation identical. Initial run flagged 4 Kordian gaze steps; per-second velocity bounds eliminated all four under the revised threshold. Final data inspection showed 0 limit violations and 0 gaze-step flags. Changing Astrea's final external sadness from 0.3 to 0.5 altered only her frames 193–288. This is not a render or a Codex usage measurement. Plan fingerprint: 9afb124b1c2eb53bdc0af593c49456f5bf1e783ee78f2401453a81e3629b2cf8.

## Run
From repository root with Python 3.11+:
```
python -m unittest discover -s tests -p "test_actors_guilde*.py" -v
python -m director.actors_guilde_v2 examples/actors_guilde/lakstin_v2_silent.json --out build/lakstin-v2-plan.json
python -m director.actors_guilde_review build/lakstin-v2-plan.json --out build/lakstin-v2-review.json
```
Create build/ first. Output paths must be fresh. The first command includes V1 tests in a full checkout; only the 22 new tests were exercised in this environment.

Blender adapter invocation, from a checkout importable by Blender Python:
```
blender --background --python-expr "import director.actors_guilde_blender as a; a.main()" -- --stage build/static-review.blend --plan build/lakstin-v2-plan.json --bindings build/approved-bindings.json --out build/lakstin-v2-review.blend
```
This command is an unexecuted operator example. Bindings map each actor to {"morphs": {...}, "bones": {...}}. Morph rows are {"object":"mesh","key":"approvedShapeKey","gain":1}; bone rows are {"object":"armature","bone":"approvedBone","axis":0,"gain":1}. For normalized body channels gain is degrees per unit; for gaze it is a degree multiplier. Use calibrated values and explicit mapping; no approved bindings are shipped. If a morph or bone is unavailable, omit that mapping and inspect the receipt. Do not apply to production until tested on a disposable rig.

## Inheritance and ownership
Adventorous documented emotional states, pose interpolation, gaze intent, micro-actions and individual idle behavior informed V1/V2. No original Adventorous source was available or copied. Atelier V1 score and rigging architecture are preserved. The V2 compiler and adapter are opt-in and use semantic controls; no verified direct Persona, Fursona, USS, Director Forge or Accelerator API integration is present. The change-range function is a candidate Accelerator interface only.

## Next priorities / acceptance blockers
1. Exercise the adapter on actual approved rigs; verify eye axes, morph capability and per-rig limits, mesh integrity, shape key conflicts, Blender save/reopen and frame evaluation.
2. Implement evaluated world-space eye solving, robust angular wrap, head/neck/torso distribution and existing animation-safe layered composition; add native tests on multiple rigs.
3. Implement explicit persisted complete performance state across scenes, richer individual acting profiles and bounded revisions; integrate with actual USS and Accelerator contracts after auditing them.
4. Import real audio alignment with provenance, test speech visemes on approved faces and evaluate against recordings.
5. Render matched baseline and V2 12-second silent/dialogue rehearsals, close-up studies and contact sheets. Obtain human approval. Data diagnostics do not prove emotional readability.
6. Expand upper-body gestures, movement/contact and facial inspection against actual evaluated geometry.

Current candidate is not approved for episode production and must not be merged into main without creator approval.
