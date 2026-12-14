# Fursona V5 — Veridian spirit review

Experimental V5 adds independent time-sampled spirit effects and modest anatomy
and palette refinements to V4. Four intensity levels: natural (disabled),
dormant, awakened and ascended. Per-vertex emission weights and creature-local
energy curves and particles are exported separately as aura.json. The CPU
preview composites depth-tested effect samples and a screen-space halo.

## Reproduce

    python -m studio.fursona_v5 --out build/fursona-v5-review
    python -m studio.fursona_v5_review --out build/fursona-v5-showcase
    python -m unittest discover -s tests -p test_fursona_v5.py

Use fresh directories. Existing V3/V4 dependencies apply. The review generator
exports both meshes and effect data plus a six-panel JPEG. Use --time to sample
a different phase. The standalone exporter supports --level and --step.

## Local evidence

Six V5 tests passed in 15.589 seconds. Wolf: 9,992 vertices / 19,980 triangles
at .030 m spacing (36.4% fewer triangles than V4). Phoenix: 40,795 vertices /
81,586 triangles at .024 m spacing. Both have one connected component, zero
edges with incidence other than two, finite coordinates and no detected
degenerate triangles. Phoenix .030 m produced four components and was rejected;
retain the .024 m default for this creature.

The effect generator is deterministic for a fixed seed/time and does not mutate
the mesh. Natural mode disables effects. Tests verify effect intensity, time
variation, repeatability, nonmutation, invalid parameters and a preview change.

## Limits

The showcase is CPU-rendered actual geometry, not concept art. The exported PLY
is static; aura.json contains effect samples at time zero and emission weights,
not a native Blender shader/particle rig. There is no validated Blender
integration, volumetric aura, rigging, creature animation, dynamic environment
lighting, production registration, or art approval. The wolf face and phoenix
feather anatomy need further work. No production assets are replaced and no
paid provider calls were used.
