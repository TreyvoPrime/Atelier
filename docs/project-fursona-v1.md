# Project Fursona V1 — experimental anatomy foundation

Fursona is Atelier's native creature-authoring initiative for natural animals,
Veridian Spirits and original fantasy creatures. This first engineering checkpoint
supports **canine and avian review geometry**. It does not replace approved animal
assets, call Meshy, change a production catalog or authorize delivery.

## Build
Use the existing Atelier Python environment (NumPy required; Blender is optional for
native output). Run from the checkout root, with fresh output directories:

    python -m production.fursona --preset black_wolf --out build/fursona/wolf --resolution 64
    python -m production.fursona --preset phoenix --out build/fursona/phoenix --resolution 64
    python -m production.fursona --preset black_wolf --out build/fursona/wolf-native --native
    python -m unittest discover -s tests -p test_fursona.py

A custom JSON recipe can replace --preset with --spec path.json. Fields: id, family
(canine or avian), length, height, width (metres; design scaling axes, not exact
final bounding-box extents), coat and accent (linear RGB triples), spirit (boolean).
The wolf width is torso scale and phoenix width is wingspan scale. +Y forward,
+Z up. Resolution controls grid density, not guaranteed triangle count.

## Implemented in source
- Explicit anatomical landmarks, smooth-union scalar fields and surface nets.
- Distinct legs, ears, neck and tail for canines; wings, primary feather guides,
  legs, beak, crest and tail for birds. Shared landmarks drive the rest skeleton.
- Deterministic recipe digest, OBJ export, rig/weight JSON, mesh structural checks,
  unapproved manifest. Optional Blender armature and base coat adapter.
- No external asset downloads or provider calls.

## Open qualifications
This is a review cage, not an approved artist mesh. Eyes, separate feathers, fur
grooms, face shapes, IK, foot contact, pose-dependent feather motion, spirit shaders,
animation clips, UVs, deformability review, approved source/rights manifests,
catalog and Accelerator integration are not implemented. Accent is metadata only.
Distance weights may cross nearby limbs. Surface nets can produce poor topology
at narrow features or ambiguous cells; the structural gate rejects detected
invalid output but cannot prove anatomy, manifold vertices or visual quality.
Native output resets the Blender scene, so use only in an isolated process.
No final render or production approval is implied. Run the test suite, inspect
front/side/rear/three-quarter views, inspect deformation under sampled poses, and
obtain creator approval before adding any asset to a protected catalog.

Next: anatomically refined silhouettes and separate eye/beak/feather regions,
four-angle native previews, supervised deformation and weight correction,
canine walk/trot and avian wingbeat cycles, spirit materials and asset provenance,
then reusable approved collection staging.
