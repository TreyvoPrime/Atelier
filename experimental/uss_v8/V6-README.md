# USS V6 — Adaptation

**Incomplete engineering candidate; review-only.** Additive to the actual local V5 package. All 43 inherited tests are retained. V6 is not a merged Atelier branch, not a native Sona generator, and not a production qualification. Python 3.10+; inherited geometry and fixture tests require numpy, trimesh, Pillow (and scipy if required by the installed trimesh configuration). The new adaptation module uses the standard library and the inherited V5 Director/Bus/Ledger. No paid generation calls or remote writes occurred.

## Reproduce

From the extracted source directory in a trusted local Python environment:

```sh
python -m pip install numpy trimesh Pillow scipy
python -m unittest discover -s tests -v
python -m uss.demo_v6 --out build/adaptation-study
```

Use a fresh output directory. The demo creates synthetic proxy meshes and registers the seven fixture departments from V5. It does not execute the native generators. The evidence contains absolute local paths, so rerun the demo after extraction to obtain locally valid receipts. Historical V1/V2/V4/V5 evidence and README files are preserved with their original limitations.

## SonaAdapt / SonaRecovery / SonaRevision V2

Use `uss.adaptation.Adaptation(director)` with a configured V5 `Director`. The V5 compiler remains responsible for structured directives, route ownership, dependency order, scoped context, and explicit unresolved requirements. V6 uses separate execution/cache tables, not a migration or replacement of V5 run records. Existing V5 plans are usable after exact recompilation and approval. Existing V5 cache results are not silently trusted as V6 cache entries.

```python
from uss.adaptation import Adaptation
engine = Adaptation(director)
plan = director.compile(structured_directive)
# Inspect plan, gaps, context, constraints, budget and digest; use the exact approved digest.
run = engine.start(plan['id'], approved=approved_plan_digest)
# On cancellation or interruption, inspect the persisted run before approving recovery.
state = engine.inspect(run_id)
retry = []  # pending/cancelled jobs may proceed; failed/uncertain jobs require named retry
reason = 'operator reviewed previous execution'
token = engine.recovery_token(run_id, retry, reason)
# Review token and state before explicitly approving it:
resumed = engine.resume(run_id, approved=approved_recovery_token, retry=retry, reason=reason)
```

Every dispatched top-level handler attempt is durably journaled with its message ID and execution fingerprint before dispatch. On resume, a completed bus message can be recovered without executing the handler again, provided its envelope, fingerprint, asset scope, owner, direct dependencies, content hashes and scene contract validate. A running, missing, or unvalidated message becomes uncertain. Failed/invalid/uncertain jobs are not automatically replayed; an operator must name them in a state-bound recovery approval. A retry consumes the same cumulative call budget. Cancelled/blocked jobs become pending on explicit resume, but dependencies must be complete. Completed receipts are checked again before resuming and at the end of execution. No approved asset is overwritten by USS. Outputs created by trusted handlers remain their responsibility.

The recovery token binds the exact stored run state, retry list and operator reason; it is not an authenticated credential. This is a single local trusted operator interface. Do not use multiple concurrent writers, or treat it as an OS sandbox or distributed exactly-once execution. A handler may have created side effects before a crash; an uncertain replay requires inspecting those effects first. Cache corruption fails closed rather than silently rebuilding or modifying files. No generic in-process hard timeout, subprocess termination, mid-handler cancellation, storage/GPU/external-credit enforcement, or rollback of arbitrary handler side effects is implemented. Run budgets count top-level calls only. The current source revision contract remains operator-attested; it must cover generator code, settings, runtime and external inputs before reuse is enabled.

## Evidence-backed creative adaptation

The measured density proposal is deliberately narrow: the operator specifies a completed scene job, the source asset dependency, an explicitly allowed composition argument, a target count, and a reason. The engine verifies the existing scene receipt and counts matching scene instances; it checks the projected instance budget, preserves the original directive's protected requirements and produces a new digest-bound plan. It does not generate or place vegetation itself. Only a registered Areasona-owned scene route executes composition. It refuses unsupported mappings and non-Areasona composition jobs. The proposal is not an execution approval. An operator must review and explicitly approve the new plan, then `evaluate` compares actual output instance counts and unchanged asset receipt IDs. This is evidence of count conformity, not artistic quality, native integration or dynamic collision safety.

```python
proposal = engine.propose_density(run['id'], 'scene', 'vegetation',
    'tree_count', 8, allowed_args=['tree_count'], reason='review requests more trees')
# Inspect the candidate plan and approve its exact digest independently.
candidate = engine.start(proposal['candidate_plan'], approved=approved_candidate_digest)
evidence = engine.evaluate(proposal['id'], candidate['id'])
```

Other feedback/repair types require separately implemented typed contracts; there is no generalized autonomous creative repair or natural-language interpreter. Free-text protected constraints still require implementation by the responsible trusted handler; the fixture enforces its explicit vegetation lock. The new impact analyzer conservatively invalidates all jobs when the objective text changes, and scene jobs when the instance budget changes. It otherwise follows declared dependencies. The cache fingerprint also incorporates objective text; free-text objective interpretation remains outside the executor. A change of call budget does not invalidate otherwise equivalent output receipts.

## Measured evidence

See `evidence/adaptation-study/report.json` and `evidence/adaptation-demo.txt` for actual local execution records. 57 tests passed: 43 inherited + 14 new. Fixture cold run: seven handler calls; warm repeat: zero calls, seven cache hits. The density proposal measures four existing trees, targets eight, validates eight actual scene-contract instances for that asset, and preserves all six unaffected source receipts. One new composition handler call and six cache hits (85.7% fewer calls than cold); this repeats V5's reuse capability with newly measured proposal/evaluation governance. Locked constraint: incomplete and unresolved. Simulated interruption after the first handler result was committed: one attempted call; after closing/reopening SQLite, one result recovered and six further calls, seven total. Failed composition: seven calls; explicit retry: one additional call, eight cumulative. No native generator call, Blender render, or production time/cost saving is established.

## V6 priorities and remaining gates

The GitHub Atelier branch inventory was checked in this session; no newer Sona or USS branches were visible in the returned inventory. Blender was not installed in this runtime. Actual V3 source, Vegasona, Terrasona, Areasona and all seven-domain native integration remain unverified; earlier upstream pins are historical V2 inventory. V3 full knowledge graph/canonical integration is not reconstructed by this release. Core, Virtuoso, Synapse, Accelerator and AUREL bridges remain unexecuted/unimplemented as applicable. The fixture's Areasona handler is not actual Areasona. V6 cannot meet native production gates, and no numerical artistic or production readiness score is assigned.

V7 should consolidate the source into a reviewed Atelier worktree, verify actual upstream pins and interfaces, connect existing native generators with thin trusted adapters, connect Core read-only world projections and artifact runtime, map Areasona composition to a scene contract preserving native transforms and materials, then execute real cross-Sona revisions and recovery in Blender. Qualify actual cinematics in both productions and run upstream regression suites. Do not advance solely on fixture test counts. No GitHub changes were pushed.
