# Project Ascension — first integrated planning slice

This is an opt-in extension of Atelier, based on the experimental animation branch. It does not replace Director Forge, Visual DNA, Effects Forge, audio, the existing Academies or the production renderer. No approved stage or existing preset is changed. It is a production **planning and review** layer, not an autonomous screenplay-to-video system.

## Interfaces

- `studio.ascension.camera_candidates`: 12 candidates per supplied crop bound, horizontal sensor, geometric frame coverage, focal length, focus distance, approximate obstacle occlusion, and optional dialogue-axis side. The crop bounds must represent the intended subject or region. Cameras are proposals only. Use `studio.cinema` for existing animated camera workflows.
- `production.ascension_camera_review`: opens a local working-copy stage with scripts disabled, qualifies selected visible meshes, evaluates camera projection and conservative occlusion rays, and optionally renders 1–12 candidate stills. No source stage is saved. Not yet exercised with Blender by the remote developer.
- `visual_metrics`, `compare_visual`, `frame_sequence`: CPU RGB sample metrics, optional explicit subject mask, histogram and adjacent-frame differences. No semantic recognition, depth estimate, AI embeddings or aesthetic judgment. Resize can obscure small defects. Intentional stillness is not a defect.
- `compile_production`: explicit director-authored JSON; stable inclusive frame ranges, known asset IDs, speech cues, per-shot camera proposals, optional existing `director.score.compile_score` validation, art-profile identity hash, task dependencies and content keys. Uses existing score compiler when provided; does not invent actions or parse arbitrary prose. No task execution. An asset marked approved must still be qualified by a human/operator and receive evidence. Use the existing production scene renderer for real assets and stages.
- `ready_jobs`: reports dependencies with matching approved receipts; outdated keys and blocked assets cannot release dependent jobs. Receipt records are operator-supplied claims, not authenticated proof. Final render depends on explicit creator review. Recompile after resolving blockers. Changing a shot invalidates its dependent keys, not other shot keys.
- `remember`/`recall`: append-only content-addressed records separated by status, with operator/provenance/evidence. No automatic promotion. Use a private local build directory; it supplements the existing knowledge library rather than migrating its registry.
- `world_state`, `rig_qualification`, `effect_envelope`, `audio_cues`, `render_budget`: deterministic absolute-frame background schedule and wind, explicit semantic binding/morph checks, bounded effect envelopes, frame-to-sample dialogue ducking and silence windows, measured-rate disk/time estimates. These are data adapters, not finished crowd simulation, physical rig repair, particle simulation, audio mixing or a render scheduler. Use existing semantic world, rigging, Effects Forge, audio and jobs modules to execute approved plans.
- `fit_preferences`, `freeze_predictions`, `production.ascension.grade`: local pairwise regularized linear ranking with separate train and held-out groups. Camera Academy supplies geometric proposals across 2 training groups and 1 held-out group. It does not render candidates or generate labels. Compare actual rendered frames before providing labels. No DINOv2/DirectML dependency or neural fine-tuning. Fit only with five distinct comparisons from at least two training groups. CLI uses exclusive output creation; preserve prediction files before examining held-out choices. No automatic supervisor migration.

## Local operation

From a reviewed checkout, use the original Atelier Python environment. Create new output directories/files. NumPy and Pillow are required by the planning layer and already used in Atelier.

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m unittest discover -s tests -p test_ascension.py -v
& $py -m production.ascension compile benchmarks/ascension-study.json --out build/ascension-study-plan.json
```

Create `build` first if needed. The included fixture is synthetic, not Even Roses Die canon. Inspect its plan before use. For real Part 01, create a private copy of this structure, use the exact approved script and dialogue, bind the actual characters/location/props/effects and approved recording revisions, set frame counts from recorded speech and director-approved pacing, and attach the existing art profile. Do not run the rejected old Part 01 builder. Keep 1920x1080 at 24 fps. No private screenplay, voice cache or assets are included in this branch.

Optional actual camera review (substitute approved local working-copy stage and real mesh names):

```powershell
& $py -m production.ascension_camera_review --blend 'C:\path\work-copy.blend' --subject 'ActualMesh' --frame 24 --scale medium --count 4 --render --output build/camera-review-01
```

Omit `--render` for projection/rays only. Add `--subject` for each mesh in the intended subject. Camera collision along animated paths and depth-of-field art direction still require existing camera tools and real visual review. The adapter sets focus distance, but does not enable DOF automatically.

Camera Academy:

```powershell
& $py -m production.ascension academy-generate --out build/camera-catalog.json
& $py -m production.ascension academy-fit build/camera-catalog.json build/camera-training-labels.json --out build/camera-model.json
& $py -m production.ascension academy-predict build/camera-catalog.json build/camera-model.json --out build/camera-frozen-predictions.json
& $py -m production.ascension academy-grade build/camera-catalog.json build/camera-frozen-predictions.json build/camera-exam-labels.json
```

Labels are a JSON array of objects with `group`, `winner`, `loser` using exact IDs from the catalog. Store training and exam feedback separately. Use actual human comparisons only. The commands do not launch background services, paid API calls or external uploads.

## Verification and continuation

Ten pure Python test cases passed in the remote container (Python 3.13, NumPy and Pillow). Syntax compilation passed for the new modules. No Blender executable or bpy is installed there; the new Blender projection test and camera rendering must be run locally. The optional existing score compiler integration has not been exercised in the isolated remote test. Existing animation branch Blender tests have not been rerun remotely. No actual Part 01 production or artistic upgrade is approved.

Next: use a detached checkout and the existing approval-based local review bridge. Test actual skinned rigs, camera projection/render comparisons, authored profile/score input, and preserve review artifacts. Extend the new planning layer to execute only explicitly reviewed fixed adapters after local validation. Add real image embeddings and camera motion, complete world/effects/audio integration, and migrate Academy learning only after matched evidence. Do not promote experiments to main by default.
