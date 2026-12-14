# USS V7 — Convergence

**Incomplete engineering candidate.** Additive to V6. V7 introduces versioned, hash-checked producer handoffs and a review importer targeting the actual published Areasona V3 artifact contract. It does not generate or rearrange environments. All 57 inherited tests pass, plus 11 convergence tests (68 total). No upstream generator was run; no production qualification, external generation credits or GitHub writes occurred.

## Reproduce

Python 3.10+, numpy, trimesh, Pillow and scipy (for inherited tests).

```sh
python -m unittest discover -s tests -v
python -m uss.demo_v7 --out build/convergence-study
python -m uss.convergence build/convergence-study/config.json --ledger build/convergence-study/import.sqlite --report build/convergence-study/dry-run.json
python -m uss.convergence build/convergence-study/config.json --ledger build/convergence-study/import.sqlite --report build/convergence-study/import-report.json --execute
```

Use a fresh directory; evidence reports contain local absolute paths and must be reproduced after extraction. These commands generate **synthetic** GLB test assets, not the native Sonas. V1–V6 evidence remains historical and retains its original qualifications.

## Actual source contract audit

GitHub targeted branch searches found `areasona/v3` (commit `06503284e00c21b0b06ad338706478ca798a1a66`) and confirmed `buildsona/v7-rc2` (commit `73e179e63a1f9e03fd286ca7aa27385b0ee9345f`). Read Areasona `areasona/v3/README.md`, `source/v3.py`, `source/areasona.py`, `source/verify.py`, and `post_export_tests.json` at the exact pin. The branch publishes a fixed Lakstin village benchmark, not a general parameterized seven-domain layout API. It consumes 40 original GLB inputs that are not committed, outputs `layout.json` and `models/lakstin_village_v3.glb`, and requires the original input package, dependencies and offscreen VTK OpenGL for native execution. Its layout uses Z-up metres internally and Y-up GLB exports; placement entries include asset basename, ID, category, position_m, yaw_deg, scale, and the input_sha256 map. Source-reported post-export evidence describes 3,025 placement transforms and 19 building geometry/hierarchy checks; these were not independently reproduced here. See https://github.com/TreyvoPrime/Atelier/tree/06503284e00c21b0b06ad338706478ca798a1a66/areasona/v3 . Earlier source pins are historical V2 inventory, not newly verified today. Targeted searches returned no USS, Vegasona or Terrasona branches. No full checkout or Blender runtime is present locally.

## Producer handoff

`uss.handoff/1` is a proposed USS interchange schema, not an asserted existing native Sona API. See `handoff.schema.json`. A producer or trusted operator exports one primary GLB, stable entity name, owner, actual Git commit, native revision, all associated file hashes, coordinate convention, provenance and original metadata. `legacy_buildsona` reads the audited RC2 manifest without assuming a fixed recipe list; it preserves all native LOD metadata and file hashes and explicitly selects one LOD. It rejects other pins: newer Buildsona research should publish the generic contract or a separately reviewed adapter. Do not simply relabel a new source revision as RC2. The generic intake supports Y-up, metre-based, self-contained GLB only; PLY-based Fursona requires a reviewed native adapter or export, not relabeling. It checks SHA-256, path containment, GLB header, absence of external URIs, decoded finite geometry and bounds, then registers a scoped review-only receipt. Source checkout verification is optional and checks the pinned HEAD and tracked source cleanliness; untracked dependencies and actual artifact origin are not proved. The operator must independently attest how the artifact was built. No arbitrary executable paths are accepted from directives.

`register_intake(director, capability, root, manifest, checkout=...)` connects a fixed artifact retrieval to the existing V6 approved plan and recovery machinery. It rejects arguments/protected requirements it cannot interpret, does not invoke generation, and disables caching so new retrievals recheck the artifact. V5's scene contract remains unchanged; the native Areasona review importer has its own explicit scene review receipt and is not a fake `scene.compose` capability. Full native scheduling and integration with Core remain incomplete.

## Native Areasona intake

Prepare the original native `inputs/`, `layout.json`, `models/lakstin_village_v3.glb` using the audited source's documented commands. Create a reviewed config modeled on the generated `config.json` or `config.v7.example.json`; every input filename must map to a scoped source receipt whose primary geometry hash matches the input bytes. The CLI checks paths/hashes during dry run, then decodes and validates on `--execute`. It verifies input coverage, unique placement IDs, finite translation/yaw/scale, parent and mapped geometry-node transforms using the upstream coordinate conversion, and unchanged Buildsona mesh vertices/faces. It preserves native yaw and scale instead of reducing transforms to XYZ. Source terrain may be graded by Areasona and not appear as a library placement; unplaced input files are recorded, not automatically called errors. The importer does not run the upstream `verify.py`, validate every generated scene node, materials, door hierarchy, foundation, navigation, collision, rigs or cinematic quality. It never changes source geometry or environmental composition. A mismatched layout/GLB fails closed. This bridge only imports the pinned environment benchmark and is not the general seven-domain execution contract. Full native outputs are absent in this environment.

## Buildsona research convergence plan

See `BUILDSONA-MERGE.md`. `compare_handoffs(old,new)` compares owner/entity identities and complete manifest fingerprints; additions, removals and changes require review. A changed Buildsona receipt must invalidate its downstream consumers and preserve earlier immutable revisions. V6's declared dependency graph and cache keys incorporate input receipt IDs; V7 intake itself uses no cache. No automated Git merge or upstream generator modification occurs. Do not use source branch merges as a substitute for compatibility testing.

## Measured V7 evidence and gates

`evidence/convergence-study/report.json`: three synthetic source GLBs (architecture, vegetation, terrain), three placements with nonzero rotations and two non-unit scales, three mapped mesh-node transform checks, exact input hash coverage. Altering a declared building rotation by five degrees while leaving the exported scene unchanged is rejected. The Buildsona retrieval runs through the real V6 approved execution machinery. The synthetic merge comparison flags only the changed Buildsona entity; other two manifests remain identical. Both CLI dry-run and explicit execution completed without gaps on the fixture. This establishes actual local native-format parsing and adapter behavior, not native producer generation. All 68 tests passed in the recorded run. No quantitative native performance or artistic score is assigned.

Remaining: obtain independently developed Buildsona, Vegasona, Terrasona, Areasona inputs and all other required native assets; implement supported producer adapters and a real Areasona composition API; qualify Persona/Wardrobe/Fursona handoffs, actual Core, Virtuoso, Synapse, Accelerator and AUREL bridges, complete V3 context infrastructure, native Blender assembly and both production demonstrations, and upstream regression tests. V8 production candidate must not be promoted on the basis of fixture tests. No GitHub changes pushed.
