# Genesis IV — integrated experimental environment slice

This branch extends Genesis III, Architecture V2 and Synapse. It does not change canon, the approved production path or the renderer default. The initial research is deliberately limited to independently implementable approximations.

## Research-to-engineering decisions

| Problem | Research inspiration | Actual mechanism and limitation |
|---|---|---|
| Surface appearance | Dorsey, Pedersen and Hanrahan, [Flow and Changes in Appearance](https://graphics.stanford.edu/papers/flow/), SIGGRAPH 1996 | Bounded facade-space grid with lateral diffusion, downward transport, ledge/ground sources and evaporation; not their full surface particle model or calibrated physics. |
| Architectural composition | Müller et al., [Procedural Modeling of Buildings](https://www.research-collection.ethz.ch/items/6c6b0884-3dce-408c-af17-48a1e699b588), SIGGRAPH 2006 | Symmetric mass composition using native Forge and explicit parametric component meshes; not a general CGA interpreter. |
| Urban fields | Parish and Müller, Procedural Modeling of Cities, SIGGRAPH 2001, [paper](https://people.eecs.berkeley.edu/~sequin/CS285/PAPERS/Parish_Muller01.pdf) | Compact-support spatial influences on prequalified parcels and plaza reservations; preserves authored road topology, not a new autonomous street-growth model. |
| Camera-aware geometry | Standard perspective projection and [Blender 4.5 texture coordinates](https://docs.blender.org/manual/en/4.5/render/shader_nodes/input/texture_coordinate.html) | Conservative sphere/frustum estimate and maximum coverage over sequence cameras; native quality-tier selection, not measured occlusion or silhouette equivalence. |

Research sources are context for design; no scientific novelty or replication of full published methods is claimed. The literature review was focused, not exhaustive.

## Architecture and interfaces

- `forge.surface_memory.surface_fields(spec)`: stable surface/material/world identifiers, ten substrate coefficient sets, authored age/maintenance/rain/repair/finish/shelter, orientation and real opening intervals. 8–96 square field cells and 1–96 time steps. Three channels: deposit, growth and aging/oxidation. The old V3 pigment baseline remains underneath the optional layers. No persistent time-history simulation or ray-cast shelter yet.
- `forge.surface_blender.facade_material`: per-facade private copy of native material, packed mask texture using wall-local coordinates, layered albedo, roughness and bump. Geometry openings, floor elevation and orientation are passed at wall generation. Existing cel albedo node is tagged for insertion without replacing the lighting calculation. Native shader graph test provided; not executed remotely.
- `forge.monumental_composition`: three explicit masses, shared plinth, two genuinely open arch components, tapered columns with bases/capitals and closed extruded voussoirs. Mathematical closure and volume tested. `forge.monumental_blender.build_ensemble` invokes the existing native Forge for the masses, then assembles components, verifies evaluated bounds and rejects native validation failures. Exterior-only; no general union, connected interior or complex roof intersections.
- `forge.environment_v4.city_v4`: V3 connected roads and parcel reservations retained; compact-support density/prestige/commerce/vegetation/exposure fields, protected public squares, stable IDs, contextual bench/planter placements and per-sequence quality tiers. Only density, prestige and exposure drive current generation; other fields are recorded for future operators. Bounds: 2 km total street length, 256 segments, 32 plazas/cameras, 128 field controls. The flat benchmark uses all accepted parcels; no claim of full terrain navigation, historical growth, crowd simulation or automatic city design.
- `forge.urban_builder.instantiate_ward(...,quality_by_lot=...)`: actual quality override for each native Forge lot. Blockout omits weathering and some details, so silhouette/appearance equivalence remains a local review requirement.
- `production.synapse_departments`: three fixed planning handlers genesis4_city, genesis4_surface, genesis4_monument, reading scope+'.city4', scope+'.surface', scope+'.landmark' respectively. Context and alternatives use existing Synapse APIs. Localized surface input can be compiled separately from geometry inputs; native geometry caching and end-to-end selective render equivalence not yet demonstrated. Existing Synapse review/preference workflow can be used after genuine matched images exist; no new labels or trained models.
- `forge.__init__`: lazy native engine import removes the previous eager Blender dependency from pure package imports.

## Actual mathematical verification

Executed 28 tests in an isolated CPython source subset (18 new V4 tests, 10 inherited V3 tests). Local source, tests and fixtures matched their Git blob hashes. The isolated test package used namespace imports; it was not a full repository checkout or native package/runtime integration. All passed. The fixed local review bridge adds surface, city and native tests.

Synthetic 80 m square road network plus a curved market segment, one civic composition, one public square and three camera views:

| Metric | Observed |
|---|---:|
| V3 accepted ordinary buildings | 52 |
| V4 accepted ordinary buildings | 49 |
| Rejected V4 parcels | 16 |
| Preview / production / cinematic tier counts | 24 / 13 / 12 |
| Reservation defects | 0 |
| Landmark masses / open arch components | 3 / 2 |

V4 deliberately thins candidates and reserves public space. This is not a higher placement success rate. Maintenance revision left locations, dimensions and roof types unchanged. Tier counts mean 37/49 ordinary lots avoid the highest quality tier in the fixture, not a measured triangle, memory, render or speed improvement. No Blender, native assets, actual renders or full repository regression suite were available remotely.

## Local reproduction

From a reviewed detached checkout, use the existing local Atelier Python environment. All output paths must be fresh.

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m production.environment_v4_review benchmarks/environment-v4.json --out build/genesis4-plan --plan-only
& $py -m unittest discover -s tests -p "test_surface_memory.py" -v
& $py -m unittest discover -s tests -p "test_environment*.py" -v
& $py -m unittest discover -s tests -p "test_monumental_composition.py" -v
& $py -m unittest discover -s tests -p "test_surface_blender.py" -v
& $py -m unittest discover -s tests -p "test_genesis4_native.py" -v
& $py -m production.environment_v4_review benchmarks/environment-v4.json --out build/genesis4-adaptive --mode adaptive --render
```

The native command resets Blender in its separate process, builds the bounded entire fixture (49 ordinary parcels + one ensemble), writes city.blend and native-report.json with actual evaluated geometry counts, and renders three matched 960×540 previews. All native validation failures stop generation. Do not bypass them. Use `--mode fixed` for all ordinary buildings at cinematic quality, or `--mode pigment` for the same adaptive quality without new surface masks. Use separate directories and identical `--haze` values (default zero; optional .0015 subtle volume). Compare corresponding cameras, then use the existing Synapse review/evidence workflow. Render modes were authored but not executed remotely. The existing review bridge can run the inherited test suite too. The fixture is synthetic and not Radawn canon.

## Outstanding research gates

Native Blender integration, pixel inspection, actual material-mask validation, mesh/lighting comparison, general monumental grammars, true multi-wing roof junctions, terrain and urban growth, vegetation and activity across neighborhoods, persistent physical surface history, robust geometry-aware shelter, component instancing, rendered motion sequence, actual memory/time benchmarks, dependency-aware native rerendering, full Academy transfer and creator approval remain open. No 10x artistic or render-speed claim. Do not promote to main until the creator reviews actual evidence.

## Arch bearing correction

Native civic arcades now use a continuous closed arch ring rather than separated voussoirs with open joints. Its flat springing surfaces fit within the inscribed polygon of each tapered column's capital; the native assembly rejects a nonpositive bearing margin. The new pure regression checks three landmark widths, both arches, closed oriented topology and positive volume. This is geometric contact plausibility, not structural certification. The updated isolated environment suite ran 29 tests successfully; native Blender remains pending.

## Matched native evidence comparison

Run adaptive, fixed and pigment modes on the same manifest, with the same Blender version, hardware and haze. The revised native report pins the plan digest, saved stage hash, image hashes and render settings. Compare only new reports containing these fields:

```powershell
& $py -m production.environment_v4_review benchmarks/environment-v4.json --out build/genesis4-fixed --mode fixed --render
& $py -m production.environment_v4_review benchmarks/environment-v4.json --out build/genesis4-pigment --mode pigment --render
& $py -m production.environment_v4_compare build/genesis4-fixed build/genesis4-adaptive --out build/detail-comparison.json
& $py -m production.environment_v4_compare build/genesis4-pigment build/genesis4-adaptive --out build/weather-comparison.json
```

The comparison rejects changed stage/image evidence, different plans or recorded settings, incomplete builds and unmatched camera dimensions. Pigment-versus-adaptive must also preserve mesh/vertex/triangle counts; counts do not prove identical vertex positions or materials. Native reports record operator-run evidence, not authenticated provenance. RGB differences are descriptive, not quality ratings. Three synthetic evidence tests passed, including tamper and geometry mismatch detection. The isolated test total is now 32 (22 V4 and 10 inherited V3); no actual Blender or render execution occurred in the remote environment. Existing Synapse human review and preference procedures remain the artistic decision path.
