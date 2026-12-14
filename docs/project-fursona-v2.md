# Fursona V2 — regional geometry review

V2 adds an independent regional loft prototype to V1. Run with NumPy and Pillow (no paid calls, no Blender required for this review):
    
    python -m studio.fursona_v2 --out build/fursona-v2-review
    python -m unittest discover -s tests -p test_fursona_v2.py

The output contains a 1700x1150 JPEG with two views per animal, named-region OBJ and MTL files and unapproved JSON manifests. Native models are still experimental and must not replace approved assets. V1 remains unchanged.

Black wolf: 36 closed regions, 1,884 vertices, 1,582 polygon faces. Phoenix: 68 closed regions, 2,606 vertices, 2,092 polygon faces. Local execution of the prototype generated both models and the JPG; both passed region edge-incidence, finite-coordinate, nondegenerate-face, deterministic geometry and repeat export checks. OBJ sha256: wolf c3fa9d550e304840db919070efce11ada38c2acc536720b44fef436511036a8c; phoenix 3ec36e6410c9658d4ed211d699a1082d6cfaed04b5a8b688288ab27237ab70fe.

The individual regions are deliberately separate overlapping lofts, not a unified watertight skin. Region bone tags are design labels, not validated weights or rig mappings. The CPU painter preview has potential depth-order artifacts, particularly at eyes and intersecting regions; it is not Blender lighting. V2 still needs a joined deformation mesh, actual rigs, refined proportions, UVs, spirit shaders, expressions and motion. No production eligibility or verified native Blender import is claimed. Explicitly inspect the silhouettes before approval.
