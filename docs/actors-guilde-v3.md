# Actors Guilde V3 — Embodied Performance candidate

Base: V2 ec94ca7368c437dce95a07049114b23e7372ff02. V1/V2 and main remain intact. V3 introduces deterministic motion-target planning, a guarded native walk route and technical target diagnostics. No paid dependencies.

## Implemented
- director/actors_guilde_v3.py: straight-line walk and stand timelines, alternating world-space planted foot targets, smooth swing clearance, lateral root weight-shift intentions, reach/hold/recover timing, analytic two-bone elbow targets and explicit reach/degeneracy rejection. Origin is a ground reference, not a physical center of mass; arm calibration and pole are world-aligned offsets. Root path is a simple support-midpoint proxy, not a physics solver. Walks have fixed heading and flat ground. Stride controls landing progression, not maximum individual swing travel. No turn, stair, terrain, collision, finger grasp or prop ownership solver.
- V2 plan pairing validates digest, FPS, frame count and actor IDs and stores its fingerprint. It does not retarget expression/gaze to moving rigs or apply layers together.
- inspect reports consecutive planted-target drift, support flags, intended hand contact duration, root path and peak sampled root speed. Target diagnostics only, not actual mesh contact.
- director/actors_guilde_motion_blender.py: preflight checks FPS, explicit root location calibration, unique unanimated/unparented armatures and at most one walk per actor. Routes the existing studio.contact_motion.bake command format, preserving its terrain and IK implementation. Native baker computes its own motion targets; it does not consume exact V3 samples. Hand tracks are explicitly rejected unless --walk-only is selected, and omitted hands are reported. Expressions are not applied. Saves only a fresh review .blend and receipt. No Blender/bpy runtime available, so native execution, stage reopening and appearance remain unverified. Tests use injected mock baker, not Blender. No safe additive layering over existing actions yet.

## Local evidence
44 focused tests passed (22 V2 + 22 new V3, including six mock adapter tests). Full repository regression not run. All five committed code/test/example blobs match the local source hashes. Six-second illustrative single-actor rehearsal: 144 frames at 24 fps; 1.2 m forward endpoint, 0 m consecutive planted-target drift, no unsupported target frames, 0.06 m peak left foot swing clearance, 21 hand contact-intent frames, 1.300804 m sampled root path, 0.767899 m/s peak sampled root speed. Plan compilation 0.00268 s in local sample, compact plan 33,507 bytes. These are not render, real biomechanics, visual quality or Codex allowance measurements. Plan fingerprint acaf325f90b99c47215eae59ae0531ea5d09a0ce93a563abdff852dc7c7e178c. Rehearsal is synthetic and non-canonical, not approved Kordian rig calibration.

## Reproduce
From repo root, create build/ and use new output files:
```
python -m unittest discover -s tests -p 'test_actors_guilde*.py' -v
python -m director.actors_guilde_v3 examples/actors_guilde/embodied_rehearsal.json --out build/embodied-v3.json
```
The first command also picks up V1 tests in a full checkout; only 44 V2/V3 tests were run here. Optional --expression takes a standalone V2 plan with matching timeline/cast.
Native operator example, not executed:
```
blender --background --python-expr "import director.actors_guilde_motion_blender as m; m.main()" -- --stage build/static-review.blend --plan build/embodied-v3.json --bindings build/walk-bindings.json --out build/embodied-walk.blend --walk-only
```
Bindings example: {"Kordian":{"rig":"CALIBRATED_ARMATURE_NAME","expected_location":[0,0,0],"tolerance_m":0.005}}. Use actual measured world location, calibrated feet and terrain on disposable stage. Existing contact_motion bake requires proper foot chains, supported landings and attainable targets. No hand animation will be executed. Do not bypass native failures.

## Next / blockers
1. Run both V2 and V3 native adapters on approved rigs and inspect matched previews. Verify actual feet, wrists, contact shadows, face and pose continuity and save/reopen.
2. Implement evaluated hand/prop constraints and finger poses, turning, uneven-ground motion, center-of-mass and joint-limit checks. Reuse contact_motion, calibrated score and performance_layers instead of duplicating them.
3. Build explicit channel ownership and safe additive composition with native body actions, gaze and facial tracks; verify on actual rig data.
4. Qualify multi-character Lakstin rehearsal, walking and farewell interaction, and recorded dialogue; connect real USS/Accelerator contracts and measure revision costs.
5. Extend gesture library, species-aware motion and persistent cross-scene state only after native qualification.
No Adventorous code copied; the pose/action and micro-behavior concepts remain inherited via V1/V2. Not production approved.
