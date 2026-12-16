# Wires V2 RC1 — production contracts / QA first slice

Review-only experimental package, based on the original Wires V1 generator. Native DraftWire V3, Genesis, the approved renderer and production assets are not modified. This branch is based on project-accelerator-v2, not a merge of all Sonas.

## Reproduce locally

From the repository root:

    cd experimental/wires_v2
    python -m unittest -v
    python -m atelier_wires --out build/world-v1
    python wires.py build/world-v1 build/qa-v2.json
    python benchmark.py

Use a new output directory and QA report path. The QA command exits 2 on a blocking finding, including missing native evidence. The V1 generator remains unchanged, deliberately exposing the original errors for regression testing.

## Implemented checks

- GeoWire: grid completeness, strictly downhill adjacent receivers, warning on interior dry sinks.
- GrowthWire: parcel connectivity, duplicate cells, water exclusions, road corridor vs parcel envelopes (1 m half-width), bilinear terrain support at every grid patch corner within each rectangular lot; separate foundation-height/depth proposals.
- EcoWire: support, road/parcel canopy envelope exclusion, canopy spacing warnings.
- AnatomyWire: single root, no missing parents/cycles, positive declared bone lengths.
- DraftWire: overlapping static lot envelopes, linear swept actor against static lots, simultaneous linear motion of fixed AABBs using relative trajectories. Touching is conservatively considered a collision for sweeps.
- USS/QA handoff: canonical input digests, stale upstream dependency rejection, duplicate IDs, status, ownership, observed evidence, and fail-closed gate. Report schema atelier.wires.qa/2. Findings can inform USS routing; this is not a deployed USS adapter.

PASS is scoped to an individual check, not the asset or whole world. FAIL blocks, WARNING requires review, UNVERIFIED blocks critical native or artistic requirements. No report grants production approval. Foundation proposals do not edit anything. V1 entity IDs are retained, not guaranteed stable across arbitrary regeneration.

Optional motion input: pass --motions path.json, containing a JSON array of objects with id, start, end, half_extents. All actors share one normalized time interval. Units metres, world Z up. No rotational, deforming, articulated, terrain, vegetation or cloth motion certification. Intentional contact handling, navigation/door access, actual asset geometry, identity pinning, native validation receipts, automated repairs and incremental invalidation remain future work. The road/terrain policies are illustrative design constraints, not engineering standards.

## Evidence

Local execution: 29 tests passed (13 V1 regressions, 16 new QA tests). 50 worlds, seeds 0–49, 1,900 parcels. 1,832 base/terrain mismatches exceeding 5 cm; 1,900 parcel envelopes intersected the newly imposed 1 m half-width road reserve; 165 interior dry sinks (warnings); 150 skeleton tree checks passed. All 50 were blocked. These are synthetic design-level diagnostics, not observed defects in finished buildings or estimates of real production defect detection accuracy. Run benchmark.py to reproduce.

## Integration order

1. Resolve actual Vegasona/Terrasona handoffs and pin the other Sona sources.
2. Convert foundation proposals into actual Buildsona foundation geometry and revise GrowthWire lot placement to preserve roads and entrances.
3. Bind existing SemanticWorld, PhysicalValidator and native DraftWire mesh checks rather than replacing them.
4. Connect Actors Guild motion export (including declared contacts and evaluated meshes), USS intake/revision routing and existing Atelier Inspect release gates; use Accelerator only for verified safe reuse.
5. Qualify real local Blender scenes with known faults and clean controls; record precision, recall, cost and human visual review before production promotion.

No Blender execution, production migration, automated correction, paid API use or artistic quality claim in this checkpoint.
