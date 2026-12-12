# Phase 1 handoff · 2026-12-12

## Delivered and exercised

A new independent Atelier repository runs a stock EEVEE still-image lab. One pinned CC0 VRoid asset supplied three skinned meshes, 119 bones, 14 materials and 42 shape-key entries including Basis. The pipeline applied a subtle smile and relaxed shoulder pose. A staged packed Blender library was saved locally. The original file is fetched by hash and excluded from Git.

Verified on Windows with CPython 3.11.9, bpy 4.5.3 LTS, Pillow 11.3.0, FFmpeg 9.0.2 and a host reporting Radeon RX 6600. The existing Blender installation folder lacked an executable. Installed the official bpy wheel in the project environment. An initial environment inherited unrelated host libraries and produced NumPy conflict warnings. Disabled inheritance, installed the pinned dependencies and verified pip check passes. Blender's background GPU-query API did not return the active rendering device. EEVEE rendered successfully.

- Eight automated tests pass. Coverage includes bad thresholds, missing license metadata, source-sidecar mismatch, scene references, actual VRM rig/shape binding, triangle transport through FBX/glTF/GLB/OBJ/.blend and output-image checks.
- Rendered and inspected a 480 × 300 preview, a 1280 × 800 sunset portrait and a labeled 2240 × 696 contact sheet. Seven named cases × two shader variants use twelve distinct renders because the comparison groups share a control. The repeat suite used fourteen cache hits.
- Verified FFmpeg assembly with a two-frame H.264 file at 480 × 300. This checks encoding only.
- Reviewed nine external technologies in docs/registry.md. Goo Engine was source-reviewed only. No optional backend, remote service or marketplace is required by the reference path.

## Visual review

The final portrait retains the iris highlights, fine mouth line, dark twin-tail silhouette and subdued sunset palette. Facial identity holds across the camera studies. The profile view loses the near eye beneath the fringe. At delivery size the white garment shows angular shadow boundaries over baked folds, and shoulder deformations look stiff. The full-body pose reads as a model study and lacks a contact shadow. The atmosphere uses a fixed painted-style 2D plate. It supplies neither parallax nor a reusable 3D set.

The first import exposed an unlit glTF graph and a bone-display mesh affecting bounds. Normalized the graph and measured skinned meshes. The first shader pass produced a broad gray hair cap. A thresholded glossy lobe preserved the dark hair. The initial hero frame showed an uneven cheek shadow; a configurable light plane around the head produced a cleaner face. This simplifies facial modeling and still needs evaluation across harder key angles and head rotation.

## Next focused milestone

Art-direct one original bust with approved turnaround, a painted facial shadow mask, deliberate hair highlights and cleaner cloth values. Run the same camera/light matrix and compare the stock shader against the artist's target. Tune the fringe and outline thickness at final delivery size. Only consider a pinned Goo Engine A/B if a specific visual requirement remains unmet. Motion consistency, other characters, VRM 1.0-specific behaviors, secondary physics and native custom shader conversion remain unverified.

## Sunset performance benchmark

Rendered a 384 × 240 preview before the 768 × 480 delivery. Corrected the turn direction after inspecting the preview. FFprobe confirmed six seconds, 72 frames and 12 fps. Ten tests pass. A fresh full-resolution still render matched the approved PNG byte-for-byte. The original seven-case angle and lighting matrix remains available.

Inspected the timecoded sheet including blink closure and reopening and sampled the turn and smile hold. Measured every adjacent frame difference. The largest differences clustered around the intended head turn, with a maximum mean RGB change of 2.91 levels out of 255. No obvious lid penetration or silhouette pop was visible in sampled frames. A frame-wide average can miss local temporal shimmer.

The opening reads as an offscreen gaze and the turn reveals more of the far eye. The slight smile is readable in the hold. The collar keeps some baked fold contrast, and fringe occludes part of the face in the opening. Shoulder and cloth motion remain understated. The plate is fixed and has no parallax. Gaze uses authored rotations rather than arbitrary world-point tracking. Rig bindings, blink shapes and secondary motion remain verified on this character only. Next, inspect eye convergence and local hair-edge shimmer on a second rig, then author cloth controls with independent deformation where the asset supports them.

Published evidence lives in benchmarks/sunset-performance.mp4 and benchmarks/performance-sheet.jpg.

## Declarative production milestone

Gemini Hydrogen can validate and render catalog-driven scenes through production.scene. Two recipes cover the sunset portrait and full-body arrival. The scene runner supports loaded assets, approved backdrop IDs, separate lighting and camera presets, expression presets, clip sequences, duration, timed pose blending and preview/final output.

The arrival used the existing CC0 character and rig. A 384 × 240 preview exposed floating feet. Added a foreground plane cue and foot-projected soft shadows in the full-body compositor. Delivered 72 frames at 768 × 480 over six seconds and inspected the approach, gait extremes, turn and hold. The character progresses across frame, settles and changes expression. Foot locking remains absent, the walking cadence and planted turn are still stylized and stiff, and the full-body framing makes the smile subtle. Hair and clothing move through rig deformation. The shot has no terrain collision or contact physics.

Thirteen tests pass, including malformed recipe and catalog timing checks. The original still and sunset artifacts remain in the repository. The first final run stopped at the idle cut because a single-key curve had been flattened while writing JSON. Restored the key-pair array and rerendered the complete sequence.

Next assignment: implement and validate stance-foot locking or ingest a cleared authored walk and stop, then retest the same arrival scene. Treat object-target gaze, more varied weight shifts and independently skinned cloth as follow-up work. Keep shader experiments scoped to the existing visual baselines.

Atmosphere milestone added ten Eevee recipes, weather and sky effects, fixtures, timeline transitions and a standalone stage tool. Inspected Lakstin rain and fog and Radawn winter and moonlight stills. Night visibility, subtle precipitation, HDRI proof renders, physical snow and rain interactions, and OmniBook profiling remain open.
