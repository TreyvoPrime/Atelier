# Animation Engine 2.0 — experimental systems

This branch extends phase 1 and the local review bridge. All new motion systems are opt-in; the legacy renderer, approved media, private assets and existing Academy data are not overwritten.

## Implemented, with local validation still required

- **Motion planning**: arc-length rounded paths, eased speed, human walk/run duty cycles, fixed world-space contact targets, swing arcs, and separate wolf/horse walk/trot phases. No dynamic force/balance or collision simulation.
- **Blender gait baking**: explicit foot/lower/upper chains and local bend vectors, existing two-bone IK, evaluated tracking and stance drift. Calibrated unparented, unit-scale rigs only, facing initial direction. No automatic universal rig repair, toe roll, skinned mesh deformation checks or imported animation library.
- **Retargeting**: explicit bone mapping, rest-axis quaternion conversion and root translation scale for already-imported source actions. Use licensed clips, aligned armature coordinate systems and clean target copies. No mocap capture, automatic bone mapping, foot correction or generalized IK retargeting.
- **Acting**: deterministic body cues, personality presets, breathing, head/shoulder motion and blinks; explicit additive local-axis bindings. Use work copies and check interactions with existing Euler/NLA animation. Gesture, gaze and expression channels require authored controls.
- **Facial motion**: externally aligned viseme intervals and bounded coarticulation with explicit shape-key bindings. No new speech aligner or automatic creation of missing morphs.
- **Secondary motion**: damped bounded angular response for mapped bones (hair, sleeves, tails); not cloth mesh physics, collisions or hair simulation.
- **Quadrupeds**: separate gait planner and explicit four-leg IK bindings. Requires species-calibrated rig, anatomy and ground checks. Gallop, spine flexion, fur and creature character performance remain open.
- **Animation Academy**: 36 deterministic synthetic gait plans across four training and two held-out groups; pairwise human labels, regularized six-feature model, frozen held-out predictions and grading. It learns only after real labels. No generated labels, automatic rendered comparisons, neural fine tuning or integration with the existing lighting supervisor yet.
- **Review bridge**: five fixed test jobs; evaluates synthetic armature coordinates, packages reports and a local HTML ankle replay when samples exist. This is not a rendered playback or mesh review. Inspect actual character video before approval.

## Local verification

Use the pinned commit and manually approved one-shot review bridge. From the detached checkout:

```powershell
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.remote_review --revision (git rev-parse HEAD) --output "$HOME\Atelier-review-results\v2-first"
```

Choose a fresh output directory. Inspect report.json and logs even if tests fail. Open motion-replay.html if present. Share review.zip manually after inspecting for private information. No automatic upload. These new tests were authored but not executed by the remote author; actual Blender success, rig performance and artistic approval are outstanding.

## Try the Academy

```powershell
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.animation_academy generate --out build/animation-academy-v1
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.motion_replay build/animation-academy-v1/straight-take-01.json build/animation-academy-v1/straight-take-01.html
```

Repeat replay for another candidate, or use planned settings on an approved calibrated rig and compare actual videos before choosing. For example, only after you prefer take-02 to take-01:

```powershell
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.animation_academy choose --out build/animation-academy-v1 --group straight --winner take-02 --loser take-01
```

Need five distinct training comparisons from at least two training groups before fit. Training groups: straight, turn, run, wolf. Then fit, predict, review unseen-turn and unseen-trot, record held-out comparisons and grade. All commands accept the same --out. Predictions freeze once per directory. Holdout labels never enter fitting. Use fresh groups for additional exams. This is small preference learning, not an autonomous animation artist.

## Promotion gates

Run mathematical tests and synthetic Blender tests first. Resolve failures; compare two distinct licensed/approved skinned humanoid rigs and a suitable quadruped rig in the same camera/lighting. Review feet, silhouette, contacts, facial acting, weight shifts, deformation, collisions and full-speed playback. Verify separately on private working copies locally. Do not mark Part 01 or any approved scene migrated until creator review and regression evidence.

## Additional local tools

`studio.motion_assets.import_motion_clip` accepts approved local BVH, FBX or glTF with SHA-256 and source/rights note. It imports one active-action armature for explicit retargeting. No source downloads, motion-capture recording or automatic clearance. Work on a disposable scene.

`studio.motion_assets.configure_cloth` configures native Blender cloth with authored pin weights, explicit colliders and a bounded frame cache. It does not bake, tune or validate the simulation. Bone-based damped hair motion remains separate from mesh cloth. Both require calibrated models.

For a selected private **working-copy** stage, the following performs an evaluated skinned-mesh audit, optionally renders a 24 fps review if the stage is 24 fps, and saves a local MP4. Substitute actual blend path and armature object name. Inspect output locally before sharing anything.

```powershell
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.animation_visual_review --blend "C:\path\to\working-copy.blend" --rig "ActualArmatureName" --start 1 --stop 96 --scale 30 --render --output "$HOME\Atelier-review-results\character-preview"
```

Omit --render for coordinates and evaluated mesh bounds only. Optional --stance-file accepts JSON arrays [bone,start,end] for authored stance intervals. No original stage is saved or uploaded. Rendering is limited to 240 frames per invocation. No production asset is required for the default bridge jobs. These local tools are authored but not exercised in Blender here.
