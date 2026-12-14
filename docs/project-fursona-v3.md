# Project Fursona V3 — cohesive sculpt review

Experimental V3 replaces overlapping V2 review regions with a single implicit
surface per creature, using smooth unions, marching cubes, two Taubin smoothing
pairs, and vertex-color materials. Each phoenix wing is defined by a single
scalloped, cambered outline rather than overlapping feathers. The CPU review
renderer uses a depth buffer. No external model generation or provider calls.

## Reproduce

Use a separate local environment; V1 and V2 are unchanged. V3 requires NumPy,
scikit-image and Pillow; Numba is optional to accelerate the CPU preview.

    python -m pip install numpy scikit-image Pillow
    python -m studio.fursona_v3 --out build/fursona-v3-review
    python -m studio.fursona_v3_review --out build/fursona-v3-review/showcase.jpg
    python -m unittest discover -s tests -p test_fursona_v3.py

## Local evidence

At the default 0.032 m sample spacing, wolf: 9,054 vertices, 18,104 triangles;
phoenix: 20,258 vertices, 40,512 triangles. Each has one connected component and
zero edges with incidence other than two. Four local tests passed (connected
closed mesh, nondegenerate faces, repeatability, export and invalid-step rejection).
Generated review PLY SHA256: wolf cd4c3892620c8121025b998e0d2b99be7f5c0a81e3a9c2f34a55f785ad8d47b5;
phoenix 0e03b186f897de82d3b50cf4326677f879ca02c06120eec9979faf31e449b179.
The JPEG depicts the generated geometry, not external concept artwork.

## Limitations

Connected topology is not proof of deformation readiness or absence of geometric
self-intersection. V3 exports vertex-colored PLY, not an animated or skinned asset.
Eye color is painted, wing feather seams are painted rather than individually
articulated, and the wing leading edge still has sampling artifacts. Wolf muzzle,
fur silhouette and paw anatomy and the phoenix crest, beak, wing curvature and
tail need further artistic refinement. No native Blender execution, catalog
integration, approved production materials, UVs, rigging, animation or final
production approval is claimed. Use separate review output directories.
