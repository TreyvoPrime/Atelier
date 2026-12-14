# Fursona V8 — Unity candidate study / Technical Alpha

V8 is not production-ready. It preserves V7 and adds a versioned draft shared asset contract, deterministic recipe keys, palette/scale/owner metadata, a placement planner, spatially continuous skinning, six review motion clips (three per species), two detail levels, an elemental palette selector, and an **unexecuted** native Blender adapter. The artistic changes are intentionally modest: shorter attached fur locks and directional color relief, slightly adjusted feather curvature and palette. No paid services.

## Reproduce
Use the V7 environment (NumPy, SciPy, scikit-image, VTK, Pillow; optional Numba). From the repository root:

    python -m studio.fursona_v8_review --out build/v8
    python -m studio.fursona_v8_integration --root build/v8 --out build/v8/Fursona_V8_Integration_Study.jpg
    python -m unittest discover -s tests -p test_fursona_v8.py -v

Optional `--baseline` points to the V6 PLY directories, as used for the local review. The new tests also generate the V7 base from code. Native adapter **not qualified**: in a separate Blender-enabled Python environment with the above dependencies, try `python -m studio.fursona_v8_native --bundle build/v8/black_wolf --out build/v8/wolf-review.blend`. It resets the Blender scene; do not invoke on a live stage. It writes vertex colors, a mesh/armature, prototype actions and static aura curves. It does not implement native cel shading, animated FX binding, GLB, UVs, IK or scene lighting validation.

## Measured local evidence
- Hero triangles wolf 28,304, phoenix 31,980; standard 18,946 and 23,658. Closed per-component checks passed; exact self-intersection and attachment-under-motion qualification not established.
- Matched V7 sample maximum edge-length ratios wolf 3.004 -> 1.083, phoenix 2.958 -> 1.321. Across 9 phases of review clips, max wolf walk 1.370, phoenix flight 1.465; min ratios 0.736 and 0.593 respectively. These are not production locomotion results; no foot locks, flight trajectory, collision or contact validation. First smoothing approach failed (phoenix 91x stretch); replaced with continuous spatial weighting.
- 5 V6 and 6 V7 tests reported OK before the combined run timed out during V8 setup. Separate V8 run: 7 passed in 10.135 s. Native module syntax checked only.
- 111 planned instances reference two recipe keys, ~0.003 s to construct placement metadata; not a native instancing/render/memory benchmark. The integration JPG uses two actual meshes and original block fixtures, not approved Persona/Buildsona assets. No cross-system adapter execution or production scene demonstrated.
- 3840x1920 CPU review plus matched comparison, face crops, sample pose, aura-material preview, LOD and placement fixture. V5 renderer and aura states preserved; six color profiles are data only, not six distinct qualified effect implementations. No animated MP4 or native renders.

## Unity contract and gates
`asset.json` uses `atelier.asset/0.1` with recipe digest, file hashes, bounds, units, coordinate convention, rig and clip metadata, LOD links, provenance and approval false. The placement fixture checks the pinned geometry hash. This is a proposed contract, not a merged Persona/Buildsona/Accelerator/Virtuoso interface. No approved assets modified. Rights and creator approval remain pending. Native Blender unavailable, artistic parity unproven (wolf still reads like a simplified dog, feathers more legible but stiff), motion quality and material/FX qualification remain open. Production Ready and Release Candidate classification denied.
