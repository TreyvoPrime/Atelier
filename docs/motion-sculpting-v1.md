# Motion Sculpting V1 — isolated research prototype

Base: project-actors-guilde-v3. Existing Actors Guild files and approved assets are untouched. Not production approved.

## Architecture

Sampled local wxyz unit quaternions, fixed parent-relative offsets and root translation define a clip. Forward kinematics and finite differences yield joint position, velocity, acceleration and relative angular velocity. A speed-envelope heuristic labels phases; centroid is a joint average, not physical centre of mass.

The pose enhancement residual is d(t,j) = -sum(w(k) log(q(t,j)^-1 q(t+k,j)))/sum(w(k)), with w(k)=1/(1+|k|). Apply editable genome intensity, gesture, per-joint permission and source-relative angular limits, then q'=q exp(d). Symmetric kernel is offline and noncausal. Preserve root, zero-weight local rotations and endpoints. Zero-weight descendants can still move in world space.

Detected stationary ground-height contacts freeze ancestor chains with a two-sample transition band. Whole-clip backtracking rejects new contact displacement, ground penetration and optional joint-sphere overlap above tolerance. This is not anatomical joint limits, IK, actual mesh collision or physical balance. Existing defects remain. Camera diagnostic projects joints orthographically, not raster silhouette.

Complexity O(TJR) for temporal residual, O(TJ) for FK, O(TJ²) with optional sphere proxies. NumPy only, no paid APIs. No Accelerator or Draftwire connector yet.

## Research lineage

- Wang et al., The Cartoon Animation Filter (2006): https://www.microsoft.com/en-us/research/publication/the-cartoon-animation-filter/ — signal filtering motivates bounded quaternion residual.
- Staggered Poses: https://www.research.autodesk.com/publications/staggered-poses-a-character-motion-representation-for-detail-preserving-editing-of-pose-and-coordinated-timing/ — future per-region timing.
- SMEAR (SIGGRAPH 2024): https://mostyle.github.io/blog/sig2024/ — future transient mesh deformation.
- Velocity/Dynamic Skinning: https://velocityskinning.com/ — future kinematic secondary deformation.

Original implementation of a modest adaptation of established ideas; no world-first claim. Remaining literature (motion ribbons, footskate correction, squash-and-stretch, spacetime constraints, guided time warping, viewpoint warping, anime staging) needs deeper review before implementing those features.

## Local evidence

15 focused tests passed including adversarial moving contact chain and collision backtracking. 121 synthetic samples at 30 fps, six joints, 20 repeats per profile. Measured median processing times: Kordian 2.951 ms, Rosery 3.119 ms, Flamora 3.908 ms. Maximum rotational deviations 4.04, 2.48, 22.11 degrees respectively. All preserved 121 detected contacts with 0 m sampled drift. Profiles are experimental settings, not calibrated character assets. No real production render or artistic score.

From repository root with Python, NumPy, optional Pillow:

    python -m unittest discover -s tests -p "test_motion_sculpting*.py" -v
    python examples/actors_guilde/motion_sculpting_benchmark.py build/motion-sculpting-v1-benchmark

The benchmark emits a synthetic joint-projection GIF and JSON. Output directory must be new.

## Blender adapter (syntax-checked, not runtime-qualified)

Blender 4.5.x, run with repository root on PYTHONPATH. Use a disposable review stage. Rejects parented/animated world transforms, nonidentity world matrix, NLA, constraints, drivers, multiple roots, non-quaternion rotation, non-root translation, nonunit scale. Requires exact calibrated names and per-bone settings. Copies action, preserves original via fake user, saves fresh .blend. Dense integer-frame keys do not guarantee subframe behavior.

    blender --background --python-expr "import director.motion_sculpting_blender as m; m.main()" -- --source build/review.blend --out build/sculpt-review.blend --rig Rig --bindings build/sculpt-bindings.json --start 1 --end 121

Bindings JSON: bones maps EVERY exact bone name to {"weight":0.0,"limit_deg":0.0}; contacts lists calibrated foot-joint bone names; ground in metres; optional genome {intensity,radius,gesture}. Real rigs may require a baked clean proxy. This is not a Render Bridge job. Never use uncalibrated production bindings.

## Next gates

Actual Blender execution, reopen and compare FK, contact and source preservation; real Persona rigs and matched previews; subframe, anatomical and mesh validation; genuine region mesh deformation, silhouette occlusion, cache and spatial connectors. Full repo regression and real hardware benchmarks remain open.
