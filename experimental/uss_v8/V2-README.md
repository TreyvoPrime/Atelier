# USS V2 — Collaboration / incomplete engineering candidate

An additive review-only package retaining all V1 source and regression tests. No paid calls, GitHub writes, or changes to approved assets. V2 provides a narrow, executed static collaboration slice, not the entire requested architecture. See `V1-README.md` for V1 scope and `source-pins.json` for actual upstream commit references resolved through GitHub branch self-comparisons. Git cloning failed in this environment (DNS); no complete worktree or native generator execution was available. Blender/bpy unavailable. No production approval is issued.

## Reproduce tested slice

Python 3.10+ with NumPy and trimesh (tested on Python 3.13.5). Install these two packages in a local review environment. Existing Sona environments are separate.

    python -m unittest discover -s tests -v
    python -m uss.demo_v2 --out build/static-study

Use a fresh output directory. The demo exports and reloads actual GLB/PLY boxes, NOT generated characters or architecture. The geometry is real but synthetic; the openings are authored metadata, not holes measured in the box. The report includes 6 nested assistance requests (see trace), conflict, alternative proposals and immutable review route revision. The correction selects a different doorway; no geometry is altered. It is not a path plan, swept collision check or animation verification. The locked-door test proves the policy can refuse to change the required route. The included evidence is a captured run, with paths reflecting the authoring environment; rerun to obtain valid local receipts. Keep the SQLite ledger and reports private when real assets are used.

## Native local qualification (not executed here)

Obtain clean local checkouts at the exact commits in source-pins.json (e.g. use reviewed detached git worktrees). Prepare Persona, Buildsona and Fursona artifacts with the commands in V1-README.md, using the pinned source and each project's dependencies. Copy config.v2.example.json to config.v2.local.json, replace the placeholders, choose an actual doorway ID, and explicitly allow a different door only if the creative requirements permit it. The Wardrobe output must be a fresh directory. Do not set it to an approved stage. Review the selected generator executable, dependencies, paths, and input recipes before running.

    python -m uss.v2 config.v2.local.json --ledger build/uss.sqlite --report build/plan.json
    python -m uss.v2 config.v2.local.json --ledger build/uss.sqlite --report build/run.json --execute

The runner verifies HEAD and tracked-file cleanliness for specified worktrees. It cannot attest that preexisting artifacts were generated at those commits, and does not detect every untracked import or environment change. Use trusted worktrees and attest artifact provenance separately. The runner retrieves native Persona/Buildsona/Fursona bundles, checks hashes, inspects real static geometry, invokes the V1 fixed Wardrobe 5 subprocess, and negotiates a route. It does not run Persona, Buildsona, or Fursona generation itself. Wardrobe subprocess is limited to 600 seconds; general handler timeouts/retries and process-tree cleanup remain unimplemented. A same-recipe result is not rig equivalence. Use the clothed character instead of overlaying complete character bodies. Native rendering and collision checks are still required. V1 CLI remains available and retains its old limitations.

## Implemented scope

- SonaContracts: native metadata retained; static transformed mesh bounds normalized from glTF Y-up to Z-up and PLY Z-up, file hashes and bounded transitive receipt checks. No skin deformation, skeleton equivalence, material parity, exact intersections or complete mesh validation.
- SonaAssist / SonaExchange: scoped request/reply using V1 correlation; new review capabilities validate request keys and supported dimensions. Wardrobe review asks Persona to compare exact recipe dependency and static bounds; it reports the existing Wardrobe report, not automatic garment repair.
- SonaConflict / Negotiator / Repair: deterministic static clearance conflict detection, bounded alternatives, locked-route policy, revalidation and hashed candidate route. No canonical changes or automatic asset generation during the repair.
- SonaTrace: actual events from the review bus, including proposals, conflicts, escalation and validated candidate revision. No fabricated dialogues.
- SonaFlow: inherited dependency graph; native runner is sequential and stops on errors. No new persistent scheduler, general budget manager, cancellation, selective generation cache or automatic recovery.
- Creative directive: fixed structured local configuration, no natural-language interpretation.

Core, Virtuoso, Synapse and Accelerator are not wired. V2 must not supersede the canonical Core ledger. No real four-Sona execution, upstream regressions, Blender preview, validated native repair or warm-cache measurement. Therefore no evidence supports the 90/100 acceptance gate. Do not promote to V3 until those blockers are resolved. The next priority is one pinned, real native run and qualification, not more abstraction.
