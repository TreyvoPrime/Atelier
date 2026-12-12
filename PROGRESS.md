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
