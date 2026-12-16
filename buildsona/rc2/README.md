# Buildsona 7.0.0-rc2

RC2 patches gable spring-line geometry so wall coping no longer protrudes through the eaves, preserves door hierarchy in instanced districts, and moves the north hall doorway out of the courtyard column path. Retains V5/V6 material and architecture system.

## Reproduce

From this directory, install the pinned Python dependencies: `python -m pip install -r requirements.txt`. Run `python v7.py` to regenerate the 4 source recipes, 8 GLBs, instanced district and generation validation. Run `python preview_export.py` for previews from exports (separate from generation). `python acceptance.py` executes 100 distinct single-story recipes plus proxy clearance checks on the 4 named recipes; the 100-case run timed out in the authoring environment and must be completed before certification. The named clearance results are in `clearance.json` (nine doors, three stair centerlines checked). The test uses conservative mesh AABBs and sampled 0.5 m wide × 1.8 m tall proxy; it does not establish general navigation, full collision, or real rig motion. `validation.json` records the completed local export tests, with the asset hashes and metadata from the RC2 package. Generated GLBs and rendered previews are not checked into this source branch; regenerate them locally. All source assets have Y-up GLB coordinates and use meters; source metadata is Z-up.

## Blender 4.5

`blender --background --factory-startup --python-exit-code 1 --python blender_import.py -- --asset assets/radawn_district.glb --output buildsona_district.blend`

Use a clean scene. The adapter is still untested without Blender. Verify all 12 district hinges, materials, import bounds, camera and EEVEE lighting. Actual Persona rigs must be tested walking through doors and climbing stairs. Accelerator must consume the source revision and file SHA256 cache manifest; no verified Accelerator integration is included. The LOD files are discrete assets, not automatic camera switching. No production certification until these gates and the 100-case suite pass. This source branch is isolated from the active Atelier production pipeline.
