# Atelier Structural Integrity & Architectural Construction Engine (SIACE)

## Architecture Overview

SIACE replaces ad-hoc or AI-guessed spatial placement with a deterministic, mathematically verified architectural construction pipeline integrated directly into `forge/`, `studio/inspector.py`, and `tests/test_siace.py`. AI design directives enter solely as structured architectural intent and are converted into a schema-validated `BuildingBlueprint` before any 3D geometry is built.

| Module | Role | Key Symbols |
|---|---|---|
| [forge/geometry_2d.py](file:///C:/Users/trey2/Atelier/forge/geometry_2d.py) | 2D computational geometry, polygon Boolean coverage & mesh integrity | `polygon_offset`, `evaluate_2d_polygon_coverage`, `solve_wavefront_hip_roof`, `triangulate_polygon_2d`, `bvh_min_distance`, `verify_mesh_integrity` |
| [forge/blueprint.py](file:///C:/Users/trey2/Atelier/forge/blueprint.py) | Authoritative Blueprint schema, AI intent gate, dependency DAG, category rules | `BuildingBlueprint`, `ai_intent_to_blueprint`, `StructuralDependencyGraph`, `ARCHITECTURAL_GRAMMARS`, `CATEGORY_STRUCTURAL_RULES`, `validate_category_structure` |
| [forge/components.py](file:///C:/Users/trey2/Atelier/forge/components.py) | Deterministic procedural geometry builders (foundation, mitered walls, interior walls, polygon/wing roofs) | `build_foundation`, `build_walls_and_openings`, `build_interior_walls`, `build_roof`, `build_stairs_and_balconies`, `build_details` |
| [forge/engine.py](file:///C:/Users/trey2/Atelier/forge/engine.py) | 14-step dependency-ordered Construction Compiler & transactional rebuild | `ArchitectureForge.compile_blueprint`, `ArchitectureForge.generate` |
| [forge/building_inspector.py](file:///C:/Users/trey2/Atelier/forge/building_inspector.py) | Mathematical roof coverage, BVH floating detection, asset acceptance, quality gate & repair | `validate_roof_coverage`, `detect_floating_components`, `classify_architectural_asset`, `inspect_building_siace`, `repair_building_siace` |
| [forge/modular.py](file:///C:/Users/trey2/Atelier/forge/modular.py) | Typed 12-category socket system, snapping solver & component extraction | `STANDARD_SOCKET_SCHEMA`, `connect_modular_components`, `validate_modular_assembly` |
| [studio/inspector.py](file:///C:/Users/trey2/Atelier/studio/inspector.py) | Production-wide render gate enforcing SIACE checks before final delivery | `inspect_stage` (step 5b SIACE gate) |

## Audit Findings Fixed

1. **Multi-Wing & Non-Rectangular Roof Failures:** `build_roof` previously generated bounding-box rectangles for `l_shaped`/`t_shaped`/`u_shaped` non-gable roofs and for `circular`/`polygonal`/`asymmetrical`/`courtyard` buildings. SIACE now builds wing-by-wing roofs across all roof styles, open perimeter bars enclosing `courtyard` holes while keeping the center open sky, curved barrel-vault tympanum end caps, complete eave thickness for `X`-axis ridge gables, and straight-skeleton wavefront hip roofs for polygons.
2. **Negative-Elevation Foundation Pedestals:** Valley terrain elevations (`max_z < 0`) previously triggered a height floor up to `+base_depth`. Foundations now anchor relative to local `max_ground + max(0.15, min(0.65, base_depth * 0.35))` and multi-tier `terraced`/`pillar_supported` decks validate upper tiers against their supporting piers rather than bare ground.
3. **Un-mitered Corner Wall Notches & Bounding-Box Braces:** Perimeter walls now use pinwheel half-thickness corner extensions on convex segments (`seg_len > thick * 2.4`), and eave braces attach directly along perimeter wall segments instead of bounding-box corners.
4. **Multi-Building Object Suffix Collisions:** `ArchitectureForge` and `repair_building_siace` parse `.001`/`.002` Blender object suffixes cleanly and translate repaired subsystems back to the building's `(ox, oy)` origin.

## Supported Scope vs Explicit Limits

- **Verified:** Rectangular, square, L-shaped, T-shaped, U-shaped, courtyard, circular, octagonal polygonal, asymmetrical, and custom-polygon buildings with `flat`, `gable`, `hip`, `shed`, `gambrel`, `mansard`, `curved`, `dome`, `tower`, and `spire` roofs; sloped terrain adaptation; deterministic multi-floor DAG & BVH proximity validation (`coverage_pct == 100.0%` on tested turnaround & complex topology showcases).
- **Explicit Rejections:** Unconstrained raw vertex coordinate injection (`raw_vertex_coords`, `override_world_coords`), degenerate self-intersecting footprints, impossible floor clearances (`< 2.0m`), duplicate accidental primary roofs, unsupported structural overhangs without explicit exceptions, and fused bare 6-face primitive meshes. These rules validate virtual environment coherence and are not real-world engineering certifications.

## Verification Results

- **Full Automated Suite (`python -m unittest discover -s tests -v`):** **81 tests passed in `41.200 s`** (including `test_siace.py`: 150 randomized valid blueprints, 9 full 3D footprint/roof/slope compiles, adversarial duplicate-roof / floating-chimney / halved-roof fault injections, invalid AI coordinate rejection, asset acceptance, and 10 non-building category constraints).
- **Visual Verification (`build/siace-verification/`, RX 6600 EEVEE Next):**
  - `01_turnaround_house.png`: 6-angle L-shaped turnaround (`coverage_pct: 100.0%`, `raycast_coverage_pct: 100.0%`, 0 defects).
  - `02_complex_footprints_coverage.png`: L-Hip, T-Gable, U-Mansard, Open Courtyard Ring, Octagon Wavefront Hip, and Closed Curved Vault (`100.0%` coverage across all 6 topologies).
  - `03_exploded_diagnostics.png`: Assembled vs Exploded hierarchy (Foundation -> Floors/Walls/Interior Partition -> Roof).
  - `04_siace_medieval_street.png`: Multi-building rolling hillside street with `5` SIACE-validated buildings.
