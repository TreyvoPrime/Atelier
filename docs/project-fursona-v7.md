# Project Fursona V7 — artistic component review

This review branch preserves the recovered V6 implementation and adds V7 as an independent module. No approved assets or production branches are replaced. No paid service calls. Use a separate Python environment with NumPy, SciPy, scikit-image, Pillow and VTK (V6 decimation); Numba is optional for the CPU renderer.

Run from repository root:

    python -m studio.fursona_v7_review --out build/fursona-v7
    python -m unittest discover -s tests -p test_fursona_v7.py -v
    python -c "from studio.fursona_v7_review import detail_sheet; detail_sheet('build/fursona-v7','build/fursona-v7/details.jpg')"

Optional --baseline points to exported V6 wolf and phoenix PLY/manifest folders. The local showcase used recovered V6 exported meshes for same-camera comparison, and the V6 wolf PLY as the starting mesh. The test suite also builds from fresh V6 code.

## Actual local review

Wolf: 28,304 triangles, 17 closed components, 20 prototype bones. Phoenix: 31,980 triangles, 85 closed components, 16 prototype bones; 20 primary, 18 secondary, 24 covert feathers. Both pass per-part finite, connected, nondegenerate and edge-incidence checks and the approximate root proximity screen. Separate eye globes, directional fur leaves, narrow phoenix wing support, ordered feathers and tail plumes. The V5 aura remains independent, with no newly qualified elemental profiles. CPU preview preserves the V6 lighting and supersampling. 3840x1920 showcase, matched-camera natural comparison, multi-view and pose sheet, face crops and visible-edge inspection. PLY, named vertex-color OBJ, aura JSON, rig JSON and manifest are review-only.

Six V7 tests passed (12.521 s) in the local environment: geometry, feather families, rig identity and finite sample pose, aura repeatability, deterministic geometry and exports. Sample skin weights sum to one (max error ~3.33e-16). Sample edge stretch 95th percentile: wolf 1.021x, phoenix 1.030x; maxima 3.004x and 2.958x respectively. Localized stretching fails production quality; no claim of animation readiness. The part attachment screen measures vertex proximity, not exact surface intersections or deforming attachments. Eye shading is vertex color, not a native optical material. The prototype uses rigid feather binding to wing segments and approximate nearest-segment body weights; no IK, validated walk/flight, secondary physics, expression presets, UV, true volumetric effects, environment lighting or production catalog registration. Blender was unavailable locally, so no native shader or rig execution. No fresh Persona/Buildsona comparison evidence was available. Artistic gate remains open: wing shape improved, wolf fur still reads as plates, face needs further refinement, and wing leading edge looks bulky. Higher resolution and passing geometry tests are not proof of artistic parity.
