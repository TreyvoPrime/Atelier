# Atelier Terrain System Guide

Atelier Terrain is Atelier Studio's reusable ground, landscape, road, environmental scatter, weather, and character-interaction pipeline. It integrates cleanly with `studio.art_direction`, `studio.pbr_library`, `studio.medieval_materials`, `studio.atmosphere`, `studio.character_importer`, `studio.architecture`, `audio.sfx_foley`, `forge.engine`, and `terrain.inspector`.

---

## Architecture & Module Map

| Module | Purpose |
|---|---|
| `terrain/assets.py` | Recursive project asset indexing (`discover_terrain_assets`), Quaternius texture wiring, Height/AO & wood-plank non-destructive derivation, deterministic tileable PBR map generation/caching (`build/.terrain_textures/`). |
| `terrain/materials.py` | 16 canonical ground surfaces (`GROUND_SURFACE_TYPES`), alias resolution, domain anti-tiling mapping, specular restraint, weather value nodes, and anime cel-hybrid output (`build_ground_material`). |
| `terrain/surfaces.py` | Multilayer splat & environmental detail masks (`compute_multilayer_terrain_masks`: slope, elevation, moisture/mud, tree canopy fallen leaves, building foundation wear/moss, artist `surface_regions`) and height-lerp `build_terrain_material`. |
| `terrain/weather.py` | 10 weather presets (`WEATHER_PRESETS`), keyframed transitions, height-basin puddles, animated raindrop ripples (`install_puddle_ripples`), snow/frost/dry-crack controls synchronized with `studio.atmosphere`. |
| `terrain/tiling.py` | 4 scalable quality tiers (`draft`, `preview`, `production`, `cinematic`), camera/hero-zone adaptive `SUBSURF` + `DISPLACE` foreground depth, and distant LOD strides for 16 GB RAM compatibility. |
| `terrain/landforms.py` | 24 landform generators (`LANDFORM_TYPES`) including `depression`, `sloped_street`, `raised_sidewalk`, `terraced_landscape`, `riverbank`, `agricultural_land`, and `coastal_settlement`. |
| `terrain/presets.py` | 15 production-agnostic, editable terrain presets (`TERRAIN_PRESETS`, `TerrainSpec.from_preset`). |
| `terrain/roads.py` | Smooth Catmull-Rom road curves, 9 3D road cross-section styles (cambered crowns, stone curbs, sidewalks, wheel ruts, buried terrain skirts), intersection curb suppression, and curved metric UVs. |
| `terrain/scatter.py` | 13 deterministic, instanced environmental scatter classes (`SCATTER_PROFILES`) prioritizing project FBX assets and wall/curb/canopy placement logic. |
| `terrain/decals.py` | 11 cached PBR alpha decal types (`DECAL_TYPES`) projected onto terrain/road raycasts with `visible_diffuse=False` so EEVEE AO never darkens decal quads. |
| `terrain/integration.py` | Buried stone foundation aprons, entrance steps, and threshold decals (`integrate_architecture_grounding`) plus `TerrainFieldSource` & building pads. |
| `terrain/interaction.py` | `TerrainSurfaceResolver`, `ground_character_root_on_terrain`, dense `animate_terrain_aware_walk` (footsteps, slope lean, dust/water VFX, footprints), and prop grounding. |
| `terrain/inspector.py` | Extended `inspect_ground_materials`, `inspect_rendered_ground_frame`, and `inspect_terrain` audits (missing textures/normals, plastic roughness, repetition, glare, flicker, grounding). |
| `terrain/benchmarks.py` | 8-scene Before/After controlled visual and performance benchmark suite (`run_benchmark_suite`). |

---

## 16 Supported Ground Surfaces & 15 Presets

**Ground Surfaces (`GROUND_SURFACE_TYPES`):** `cobblestone`, `flagstone`, `marble_flooring`, `gravel`, `packed_dirt`, `loose_soil`, `mud`, `grass`, `moss`, `sand`, `snow`, `forest_floor`, `rocky_terrain`, `wooden_flooring`, `brick_pavement`, `agricultural_field`.

**Presets (`TERRAIN_PRESET_NAMES`):** `medieval_capital_streets`, `royal_palace_courtyard`, `weathered_lower_district`, `rural_village`, `countryside_dirt_road`, `mountain_landscape`, `enchanted_forest`, `grassy_meadow`, `rainy_marketplace`, `snow_covered_village`, `ancient_ruins`, `riverbank`, `coastal_settlement`, `agricultural_countryside`, `interior_stone_flooring`.

---

## Quick Usage for Production Operators

### Build a Terrain from a Preset
```python
import bpy
from terrain import TerrainForge, TerrainSpec
from terrain.weather import apply_weather_to_terrain_materials

spec = TerrainSpec.from_preset("medieval_capital_streets", {
    "production": {"art_direction": "cinematic_anime", "terrain_quality": "production"},
    "hero_zones": [{"center_x": 0.0, "center_y": 0.0, "radius": 24.0}],
    "decals": [{"type": "cracks", "x": -1.5, "y": 0.0, "width": 2.4, "length": 2.4}],
})
forge = TerrainForge(bpy.context.scene)
result = forge.generate(spec, building_placements=[{"id": "inn", "origin": (0, 10), "width": 8, "length": 6}], camera_pos=(0, -14, 3.5))
apply_weather_to_terrain_materials("rain", keyframe=48)
```

### Walk Characters Over Uneven Terrain with Footstep Audio
```python
from terrain.interaction import animate_terrain_aware_walk
from audio.sfx_foley import synthesize_footstep_sequence

resolver = forge.surface_resolver()
walk = animate_terrain_aware_walk(char_dict, [(-10, 0), (0, 1.5), (10, 0)], 1, 72, resolver, fps=24)
pcm, sr = synthesize_footstep_sequence(walk["footsteps"], duration_s=3.5)
```

### Run the 8-Scene Benchmark Suite & Terrain Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -c "from terrain.benchmarks import run_benchmark_suite; run_benchmark_suite('build/terrain-benchmarks')"
```

---

## Verified Benchmark Summary (`production` tier, 640x360, 8 EEVEE samples)

Measured on Windows (Python 3.11.9, Blender 4.5.3 LTS, Radeon RX 6600, `build/terrain-benchmarks/benchmark_report.json`):

| Scene | Legacy Render | Atelier Render | Working Set RAM | Ground Gradient (Before -> After) | Inspector |
|---|---:|---:|---:|---:|---|
| 01 Medieval Cobblestone Street | 2.13s | 4.02s | 1534.9 MB | 0.0102 -> 0.0341 | Pass (0 blocking) |
| 02 Weathered Lower Marketplace | 0.10s | 1.40s | 1867.3 MB | 0.0075 -> 0.0535 | Pass (0 blocking) |
| 03 Royal Marble Courtyard | 0.09s | 0.71s | 1715.8 MB | 0.0112 -> 0.0248 | Pass (0 blocking) |
| 04 Countryside Dirt Road | 0.09s | 1.04s | 1522.2 MB | 0.0079 -> 0.0302 | Pass (0 blocking) |
| 05 Forest Floor Layered Veg | 0.09s | 1.11s | 1727.4 MB | 0.0127 -> 0.0397 | Pass (0 blocking) |
| 06 Rainy Street Wet Stone & Puddles | 0.09s | 3.64s | 1519.7 MB | 0.0079 -> 0.0365 | Pass (0 blocking) |
| 07 Natural Mountain Landscape | 0.08s | 0.93s | 1874.4 MB | 0.0022 -> 0.0333 | Pass (0 blocking) |
| 08 Close-up Uneven Pavement Walk | 0.09s | 1.33s | 1970.6 MB | 0.0095 -> 0.0411 | Pass (0 blocking) |

## Known Limitations
- Multi-layer terrain shaders (`build_terrain_material`) blend 3 primary raster map sets (`base`, `rock`, `dirt`) plus detail/region overlays to stay well within GPU EEVEE sampler bounds; adding many independent `surface_regions` on a single tile merges onto the first explicit regional texture slot.
- `terrain/scatter.py` relies on project asset packs when discovered (`Stylized Nature MegaKit`, `Medieval Village MegaKit`) and falls back to lightweight procedural meshes when run in minimal isolated repositories.
- Dynamic GPU memory headroom during full 4K renders on multi-million-poly kits depends on hardware driver allocation; use `terrain_quality: "preview"` or `tile_grid` with `camera_pos` for 16 GB hosts.
