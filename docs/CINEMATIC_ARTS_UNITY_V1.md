# Cinematic Arts Unity V1 — engineering checkpoint

Status: native numerical compiler implemented and tested; Blender and visual qualification pending. No production release or activation.

## Ownership

- Cinematic Montage uses existing studio.direction.validate/shot_ranges and mirrors studio.edit cut, fade and dissolve overlap rules. It does not introduce a competing timeline authority or a new transition compositor.
- Kinetic Lens handles focal length, perspective-plane scale, rack focus, aperture and horizontal sensor-fit projection. Dolly-zoom invariance applies to the subject plane, not arbitrary deforming geometry.
- Kinetic Cinematography handles relative waypoints, profiled smooth interpolation, tracked evaluated object/bone anchors and native quaternion camera keys. Waypoints ease to a stop. Automatic candidate search and continuous freeform spline optimization remain outstanding.
- Native adapter preserves actors, geometry, lighting and camera actions; requires a fresh unmarked review stage. Segment rays, six-axis clearance probes and single anchor occlusion are partial checks, not continuous swept-volume collision guarantees.
- Input and output digests govern shot cache reuse; no external inference. Full Accelerator, USS, Director Forge, Draftwire and Quality Forge integration is outstanding.

## Evidence

18/18 regression tests passed locally in 0.080 s. Kernel, Blender adapter, studies and tests verified against Git blob hashes b7ec67703ebcaeaafaa66655b22276bf26d36ae6, 598b5c660545256d51156a38e4a00209d3d6e1b8, 6e10f6b76f3eb39296f497d657fd56f9931ee1cd and 3bec1cc3539638b1fd4e39b3ba0b9d9f01d60925. Native adapter syntax compiled; Blender unavailable. Five numerical studies (744 camera samples) compiled successfully using synthetic anchor tracks, not substitute scene assets. Dolly zoom plane scale relative drift 3.43e-16; zero offscreen anchor samples. Sixth study: 312 source frames, 304 edit frames. Flagship recipe: 480 frames at 24 fps. Unresolved bindings are explicitly marked. No actual baseline comparison, audio, artistic score or visual approval.

Compiler timings (ms, cold / reused): aerial 7.48 / 1.94; close-up 4.83 / 1.50; dolly 3.60 / 1.26; rack focus 4.35 / 1.40; tracking 4.76 / 2.07. These are single-run CPU timings, not Blender/rendering performance.

Run from repo root:
    python -m unittest discover -s tests -p test_arts_unity.py -v
    python -m cinematography.arts_studies --out new-evidence

## Render Bridge V5 candidate

Use a self-contained approved stage at 24 fps without camera-bound markers. Provide JSON bindings for city, street, character, background and reveal. Each binding has object, optional bone and optional visible_meshes. Calibrate path offsets to the actual stage. Existing character animation is not retimed.

    python -m cinematography.arts_flagship --stage APPROVED.blend --bindings bindings.json --out spec.json
    python -m cinematography.arts_bridge --stage APPROVED.blend --spec spec.json --out source.zip

Candidate packager verifies stage SHA-256, source size and ZIP integrity, and supplies fixed build_scene.py producing scene.blend and qualification.json. It uses the existing direction module. Native build/reopen and visual review remain unexecuted. The active Render Bridge channel is untouched; do not publish private stage assets in a public repository.

## Research

Blender 4.5 camera documentation: https://docs.blender.org/manual/en/4.5/render/cameras.html
Lino and Christie, Efficient Composition for Virtual Camera Control: https://diglib.cgv.tugraz.at/items/2f2245ae-6676-493c-a66c-3dca435bd786
The perceptual basis of common photographic practice: https://pmc.ncbi.nlm.nih.gov/articles/PMC3440305/

Established techniques, not industry-first inventions. Broader anime research, candidate search, match/occlusion transitions, rendered comparisons and cross-system native qualification remain outstanding.
