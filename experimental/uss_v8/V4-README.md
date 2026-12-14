# USS V4 — Harmony / incomplete engineering candidate

This is an additive review-only environmental-coordination slice built on the actual available USS V2 source. The expanded V3 prompt was available, but no V3 implementation or tests were available to this run; the missing V3 layer has NOT been reconstructed or certified. The accessible TreyvoPrime/Atelier branch inventory did not include Vegasona, Terrasona or USS branches, and searches for repositories by those names returned no results. The two new review adapters below are not native Sona generators or verified implementations of their terrain-sampling contract. No Blender executable was available. No remote changes or paid calls were made.

## Reproduce

Python 3.10+; install NumPy, trimesh and Pillow in an isolated local review environment. Tested with Python 3.13.5, NumPy 2.3.5 and trimesh 4.11.1. From this directory:

    python -m unittest discover -s tests -v
    python -m uss.demo_v4 --out build/harmony-study
    python -m uss.demo_v4 --out build/harmony-locked --locked

Use fresh output directories. The complete V1 and V2 code and tests are preserved; see V1-README.md and V2-README.md. Their earlier limitations still apply. The 28 tests passed locally (21 inherited, 7 new). `evidence/harmony-study` and `evidence/harmony-locked` contain captured results, terrain/proxy PLY files, operational ledgers and diagram images. The ledgers reference absolute authoring paths; rerun to create valid receipts on your machine. The diagram is a schematic overhead placement review, not a cinematic render. Keep real studio reports private.

## Implemented V4 slice

- Scoped, persistent, revisioned style profiles: name, palette metadata, maximum slope and tolerances. Approved edits use the inherited trusted local director API with optimistic version checks. No authenticated authorization service. Palette metadata is validated, but no actual rendered color or material harmony is evaluated.
- Review adapters registered on the existing capability bus: `v4.terrain.sample`, `v4.architecture.footprints`, `v4.vegetation.layout`, `v4.environment.harmony`. Scope checks prevent an asset bound to a different scene/production from being accepted by these new routes. The older V1/V2 routes retain their original limitations; this is not a global security boundary.
- Static Z-up metre terrain mesh sampling: barycentric interpolation of transformed triangle geometry, surface inclination, outside-domain rejection and overlapping-height rejection at sampled locations. Only single-valued heightfields are supported; no vertical faces or arbitrary solid terrain. Trusted local PLY input is expected; the triangle cap is not a full memory sandbox.
- Architectural foundations: sample a 3x3 footprint grid, report maximum vertical error, propose a bounded-by-sampled-elevations constant base height, and compare against a style tolerance. Large terrain relief can remain unresolved. This is not structural design, full terrain collision or foundation mesh generation.
- Vegetation: use authored conservative footprint radii and anchor locations to check roads/building exclusions, slope, height and pairwise overlap. Select from a finite candidate set within an explicitly allowed horizontal shift; re-sample selected placements. Greedy order may miss globally feasible placements; root, canopy and swept collision are not certified. Original geometry is immutable. Outputs are candidate transforms, not regenerated meshes.
- Collaboration trace: actual bus assistance request/reply events, asset hashes and a content-addressed review result. No natural-language conversations, artistic scores or fabricated generator execution.

## Measured review fixture

A 200-triangle sloped terrain mesh, one authored building footprint, a road exclusion zone, four vegetation anchors and synthetic proxy meshes. Two plants were incompatible at baseline and both were relocated by 1.5 m horizontally. Two other plants were unchanged. Maximum sampled foundation mismatch fell from 1.17 m to 0.11 m. Five assistance requests were issued. The locked run preserved the original placements and returned unresolved conflicts. These results validate review logic only. The original authored building footprint is not extracted from its proxy mesh, and the tree proxy is not a Vegasona tree.

## Native qualification required

Obtain the real V3 package and merge/retest this slice on a reviewed worktree. Obtain Vegasona and Terrasona source revisions and inspect the actual terrain sampling/placement contract; no source pins for those systems were established here. Adapt the trusted native outputs to the review interface: Z-up metres triangulated heightfield PLY, revisioned building footprint and base-height metadata, vegetation instance anchors and conservative radii. Register hashed files with `Ledger.register`, including metadata.scope `[production,scene]`, metadata.mesh for terrain, metadata.footprints for buildings and metadata.plants for vegetation (see demo_v4.py). Bind the exact production and scene with `set_style`, register trusted review routes via `register_harmony`, and request `v4.environment.harmony` with three receipt IDs, roads, repair permission and max shift. Do not claim a native adapter just because it can ingest normalized data. Validate coordinate conventions against actual generators before use. Apply reviewed candidate transforms through a separate native staging adapter, then verify with Blender, real generated assets and existing scene validation. The older native runner remains available but unqualified.

## Outstanding acceptance gates

V3 shared memory/knowledge graph/identity/impact architecture; full six-domain native execution; actual Vegasona/Terrasona interface verification; Persona/Wardrobe/Fursona environmental context; real material and visual coherence review; composition, density, atmosphere and environmental style systems; native Blender scene and render; actual Core/Virtuoso/Synapse/Accelerator/AUREL integration; selective regeneration and native regression testing; Radawn and Rue's Reserve production demonstrations. No production approval or 90/100 score is supported. Do not promote this review slice to completed V4. Next priority is recovering the real V3 and upstream sources, then a single real integrated scene with native review, before V5.
