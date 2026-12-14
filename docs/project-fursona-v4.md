# Fursona V4 — directional surface sculpt review

This experimental release refines V3 without replacing V3 or any approved
production asset. It adds embedded ruff and cheek volumes, brow and jaw
definition, defined paw toes, curved wings, geometry and color feather relief,
five root-connected tail plumes, slab-bounded field sampling and a three-band
CPU cel preview. No provider calls or new dependencies beyond V3.

## Reproduce

    python -m studio.fursona_v4 --out build/fursona-v4-review
    python -m studio.fursona_v4_review --out build/fursona-v4-review/showcase.jpg
    python -m unittest discover -s tests -p test_fursona_v4.py

Use a fresh output directory. NumPy, scikit-image and Pillow are required,
Numba is optional for preview speed.

## Local results

Default sample spacing .024 m. Wolf: 15,712 vertices / 31,420 triangles.
Phoenix: 40,795 vertices / 81,586 triangles. Both have one connected component
and no edges with incidence other than two, finite positions and no detected
degenerate triangles. Four automated tests passed in 21.247 seconds, including
wolf determinism, geometric integrity, feather pattern bounds and rejection of
invalid recipes. Initial phoenix output contained a six-vertex isolated toe
fragment; the revised toe tip radius corrected that defect at the default
resolution. Different resolutions still require independent audits.

PLY SHA256:
wolf 9be9e2dddfcde8762498e80077fec9d845b223de7e843f8d577ef0e0a50e897f
phoenix 4f1dde22c8b4d4ea61d97df1509635c8740d77487b531064b7285fb47ec3e845

## Review limitations

The generated JPG is an actual CPU raster preview, not concept art or a Blender
render. The wolf still needs more convincing fur contours, sharper eyes and
paws. The phoenix wing relief reads as a connected membrane in some angles;
the feather structure and head need further refinement. Both meshes are static
vertex-colored sculpt studies, not rigged production models. There is no UV,
deformation or animation test, native Blender qualification, production
catalog registration, or proof of parity with Persona and Buildsona. Higher
triangle counts are not evidence of better art or performance. Future work
should prioritize purposeful silhouette detail, low/medium-poly retopology
and deformation validation before production approval.
