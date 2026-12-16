# Buildsona V8 — Project Genesis (8.0.0-dev1)

Baseline: buildsona/v7-rc2, commit 73e179e63a1f9e03fd286ca7aa27385b0ee9345f. Existing V7 source, validation records and production assets are unchanged. This experimental branch is not a production release.

## Delivered
- ArchaGenome: immutable seeded building plans, regional profiles (Radawn and Lakstin), validated footprint/stair constraints and narrative wealth/ornament traits.
- ChronoGenesis: chronological event replay for extensions, reroofing, recoloring, patronage and repair metadata; stable building identity and SHA-256 plan snapshots. This is recipe replay, not persistent mesh topology or physical aging.
- Architect Cortex: bounded rule-based proposal search over style and ornament; reports changes without automatically approving or applying them. Score is a heuristic, not visual evaluation or machine learning.
- Architectural Immune System prototype: protects identity, footprint, level count and entrance bay across proposals; geometry compiler adds V7 proxy clearance, roof integrity, bounds, hinge and LOD validation.
- Narrative Matter prototype: wealth and patronage affect ornamentation; the compiler selects Gothic front windows and adds simple pilasters and lintel ornament when eligible. Repair age is metadata only.
- Compiler: V7 room/GLB adapter, two LOD outputs, source/plan-sensitive hash cache, manifest with units and evidence. No paid services required.

## Reproduce
From buildsona/rc2:

    python -m unittest -v test_genesis
    python genesis_compile.py --plans-only --output genesis_output
    python -m pip install -r requirements.txt
    python genesis_compile.py --output genesis_output

The last command attempts actual mesh generation and is not verified in this checkpoint. Repeat it to check the cache. Use the existing blender_import.py to import a generated GLB. Do not replace the approved V7 assets.

## Verified in authoring environment
- 12/12 pure-Python tests passed (0.009 s observed in one run).
- 200 generated recipes checked for plan dimensions and door/stair configuration, 100 proposals checked for layout protection and nondecreasing heuristic score, 30 sampled plans checked for variation.
- Plan-only CLI produced five records: Radawn merchant years 0, 45, 120, 240 and Lakstin cottage year 0. Stable Radawn identity, one to two levels, gable to curved roof, ornament 35 to 95.
- Local Git blob hashes matched remote source and tests: genesis.py 2f5148ebcd17cee5b6e955813d9f5f9028e2a28c; test_genesis.py dba8e2bbd1261d71efb0bbe92b6f6fed50476de0; genesis_compile.py 85ef24f1c34df974a969e013cb1da232cf88c07f.

## Outstanding
Full V7 dependency tree could not be cloned into the authoring runtime (no GitHub DNS); Blender is not installed. No GLB export or cinematic visual benchmark has been run for V8. V7's 100-geometry stress test, Blender validation and actual Persona rig traversal remain unresolved. No USS/Accelerator runtime integration, genome recombination, mesh-level repair, autonomous learned rule updates, Morphogenesis, CineMatter or architectural novelty claim is established.

## Promotion gates
Run actual GLB generation, inspect every output and repeat the cache, rerun named V7 assets plus its 100-recipe stress suite, import in Blender 4.5, test real Persona rig clearances, compare Radawn and Lakstin at identical cameras and lights, profile memory/time and inspect artist-reviewed imagery. Keep V7 isolated until explicit visual approval.
