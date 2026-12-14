# Buildsona V1 — native architectural assets

Buildsona is the architectural counterpart to Persona, targeting Atelier's stylized low-to-medium-poly cinematic direction. This first milestone is an isolated Blender 4.5 asset generator, not a replacement for the existing environment pipeline.

## Run from the repository root

Use the same Blender 4.5 executable as Atelier:

```sh
blender --background --factory-startup --python-exit-code 1 --python buildsona/v1.py -- --output build/buildsona --render
```

Omit `--render` to generate the library and review scene without a PNG render. The script starts a fresh Blender scene; do not run it in an unsaved production scene.

Outputs:
- `buildsona_library.blend`: 11 marked collection assets with root empties and sockets; use as an asset library or append individual collections.
- `manifest.json`: version, nominal dimensions in meters, socket locations and outward normals, component counts and basic validation results.
- `buildsona_review.blend`: gallery and a facade with matching door/window inserts.
- `review.png`: optional EEVEE review render.

## V1 kit

| Asset ID | Nominal size (m, X/Y/Z) |
|---|---|
| wall_stone_3m | 3 / .39 / 3 |
| wall_timber_3m | 3 / .45 / 3 |
| wall_window_3m | 3 / .39 / 3 |
| wall_door_3m | 3 / .39 / 3 |
| floor_3m | 3 / 3 / .22 |
| fence_3m | 3 / .21 / 1.27 |
| window_1p2x1p35 | 1.28 / .44 / 1.35 |
| door_1p2x2p2 | 1.2 / .32 / 2.2 |
| column_3m | .66 / .66 / 3 |
| roof_gable_3m | 3 / 3 / 1.37 |
| stairs_6 | 1.5 / 1.8 / 1.08 |

X is width, Y is depth, Z is up. Root origin is centered horizontally at the nominal base. Dimensions are nominal module envelopes, not measured evaluated bounds; decorative trim may protrude. Socket normals face outward. Matching wall openings are 1.2 x 1.35 m (sill 0.9 m) and 1.2 x 2.2 m (ground level). Window sill trim intentionally extends outside the aperture.

## Design decisions

- Geometry is authored by code, with no paid model-generation service or external textures.
- Seeded masonry variation, bevel modifiers, weighted normals, a shared stylized palette and physical component layering.
- Real openings are constructed from separate wall sections; inserts are not simply placed over solid walls.
- Assets are modular collection instances; source meshes remain editable.
- No animation or door hinges, physical glass transmission, automatic snapping, collision generation, LOD generation, or full-building grammar in V1. Colored glass is opaque stylized geometry. The library has a fixed starter palette and sizes, not yet a configurable architecture generator.

## Acceptance checklist

The generator validates unique asset IDs, positive nominal dimensions, nonempty meshes, material assignment, finite vertices and unit socket normals before saving. On the Blender production workstation, additionally verify:
1. Command exits with code 0, manifest reports 11 assets, and both .blend files reopen.
2. Asset Browser lists all 11 collection assets after registering the library directory.
3. Door/window align correctly with the facade; apertures are open when inserts are removed.
4. Inspect bevels, masonry, roofs, plank seams and silhouettes from front, back and close-up.
5. Check evaluated mesh counts, render time, shadows, gaps, overlaps and style consistency with Persona.
6. Generate twice and compare manifest geometry metadata (not binary .blend hashes).

The generator was authored without an available Blender runtime in the chat environment. The above runtime and visual checks are pending, and V1 is not yet certified for production.
