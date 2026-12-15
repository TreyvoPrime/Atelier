# Project Virtuoso I — first governed production slice

## Design and inventory

Virtuoso adds a qualification overlay on the existing Synapse capability inventory and compiles declarative, explicitly authored beat requirements into the existing Core job IR. Core remains the artifact runtime. No alternate renderer, geometry generator, canonical database or arbitrary-script handler is introduced.

| Capability | Actual route | Output | Qualification |
|---|---|---|---|
| genesis4_city | existing Synapse department | city plan | isolated tests |
| environment_city_audit | existing Synapse department | reservation audit | isolated tests |
| genesis4_surface | existing Synapse department | facade fields | isolated tests |
| genesis4_monument | existing Synapse department | monumental plan | isolated tests |
| motion_timing | existing Synapse department | mathematical schedule | isolated tests |
| genesis4_preview | fixed child process, existing Genesis IV native review | ZIP of native scene, actual camera PNGs, report and plan | research only, local execution pending |

Other Synapse catalog entries remain discoverable as inventory, not authorized Virtuoso routes. Existing Knowledge Library asset and rig descriptions are not evidence of qualified native handlers. Camera/lighting/audio planning and native character performance, animation, audio mixing and video assembly require further typed integration; never substitute planning for footage. The native preview is a synthetic environmental study, not an approved episode or video.

## Operator constitution

Production is the default trusted CLI mode and permits the listed planning routes only. Research explicitly permits the bounded synthetic native preview. Engineering permits planning but provides no source modification interface. The mode flag belongs to the local trusted operator, not recipe content; no authentication service or OS sandbox exists. Use a clean reviewed checkout, a trusted interpreter and protected permissions. Unrestricted coding agents and users with local filesystem access can bypass the CLI. Receipts are local integrity records, not signatures or proof against a malicious filesystem actor. Nested Genesis data are validated by the existing handlers; this is not a complete schema for all studio domains.

The manifest requires version, production, world_revision, beats and jobs. Each beat contains a unique id, source reference and requirements with unique ids, a capability and optional job binding. Jobs contain only capability, args and ordered deps. Mode, executable commands, arbitrary entry points and output paths are not recipe properties. Missing/unbound requirements are explicit gaps; execution rejects any gap. Dependencies are checked by output type, and native review requires the audit of the exact same city. Unreferenced jobs are rejected. This verifies **declared** coverage, not whether the operator faithfully extracted every screenplay beat. World identity is pinned and compared for relevant inputs, not looked up in a canonical ledger.

The CLI constructs Core plans internally, reads Git HEAD, requires a clean tracked checkout, and accepts an explicit execute flag. Outputs stay under build/virtuoso/<run-id> for supported CLI operations. Core writes content-addressed artifacts and receipts; failed dependencies remain blocked/waiting. A new explicitly requested run retries eligible failures, without autonomous retry loops. Revision diff reports invalidated keys. Synapse's existing capsule closure supplies required job and capability records. Discovery is lexical retrieval with mode filtering; runtime_available reports the Blender import probe, not native qualification.

The child process receives only a generated plan and haze setting in a fresh temporary directory. It invokes existing Genesis IV native construction and rendering, uses the existing evidence loader, verifies PNG decoding and dimensions and packages a review ZIP. Up to 64 ordinary buildings, four landmarks, four cameras at no more than 1920x1080 source dimensions, half-resolution native previews, 900-second child timeout, 512 MiB uncompressed/256 MiB packaged result. These are bounded review limits, not a GPU memory or disk sandbox. Native cache scope assumes a trusted local environment. External textures may still need the local asset library. No automatic approval or delivery promotion is provided.

## Reproduce

From a reviewed detached checkout, using the installed Atelier Python:

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m unittest discover -s tests -p test_virtuoso.py -v
& $py -m production.virtuoso catalog
& $py -m production.virtuoso discover "city weathering"
& $py -m production.virtuoso compile benchmarks/virtuoso-plan.json
& $py -m production.virtuoso context benchmarks/virtuoso-plan.json audit
$compiled = & $py -m production.virtuoso compile benchmarks/virtuoso-plan.json | Out-String | ConvertFrom-Json
$compiled | ConvertTo-Json -Depth 100
# Review the compiled plan; use its approval_digest only after approval.
& $py -m production.virtuoso run benchmarks/virtuoso-plan.json --run-id plan-01 --expected $compiled.approval_digest --execute
& $py -m production.virtuoso inspect benchmarks/virtuoso-plan.json --run-id plan-01
& $py -m production.virtuoso_benchmark --run-id benchmark-01 --execute
```

Native study only after reviewing the recipe and explicitly authorizing research:

```powershell
& $py -m production.virtuoso --mode research compile benchmarks/virtuoso-review.json
$native = & $py -m production.virtuoso --mode research compile benchmarks/virtuoso-review.json | Out-String | ConvertFrom-Json
$native | ConvertTo-Json -Depth 100
# Explicitly review and approve the exact native plan before running.
& $py -m production.virtuoso --mode research run benchmarks/virtuoso-review.json --run-id native-01 --expected $native.approval_digest --execute
& $py -m production.virtuoso --mode research export benchmarks/virtuoso-review.json preview --run-id native-01
```

The exported preview-review.zip is under build/virtuoso/native-01. Inspect native-report.json and the actual pixels. If the native job fails, inspect the reported failure; do not bypass native validation. Review all local paths before sharing logs.

## Measured verification

15 tests executed successfully in an isolated CPython 3.13 source subset using the exact Core runtime, motion timing, Genesis mathematical modules and the new Virtuoso source; Core canonical/digest functions copied from the pinned source, namespace imports rather than full package checkout. The source files for the new compiler, CLI, native worker and modified department adapters matched the committed Git blob hashes. Tests cover the existing handler chain, rejected mode/command/dependency/world/output requests, missing requirements, cache corruption, failure propagation, explicit no-Blender failure, protected fixture integrity and selective artifact equality. No native worker/render was executed; discovery/context and full package/regression verification remain local gates.

One measured synthetic run (not a hardware benchmark): 5 fresh operations, 1 selectively executed after a surface-maintenance edit, 4 reused, all 5 resulting artifact hashes identical to a fresh candidate. Cold 0.0424 s, selective 0.0174 s, fresh candidate 0.0391 s (single local run; no general speed claim). 80% fewer executed operations for this particular edit, not 80% fewer render computations. No cross-model or cinematic quality claim.

## Remaining gates

Full repository audit, production-ready native asset/rig/loading and shot adapters, comprehensive domain schemas, actual screenplay extraction and completeness review, protected asset permission boundaries, authenticated human approval, actual visual evidence, video assembly, cross-model trials, Academy learning and native selective revision validation remain outstanding. No private Letter or Radawn assets accessed. Do not merge or promote without creator review.

## Expanded planning routes

Virtuoso now routes 12 planning capabilities and one research-only native review capability. Camera proposals and diagnostics, effects envelopes, authored audio windows, absolute-time world schedules, semantic rig inventory checks and measured-rate render budget estimates reuse Ascension through shared Synapse department handlers. Discovery reports explicit required/optional arguments, dependencies, allowed modes and installed-runtime availability. A negative camera, rig or disk diagnostic fails its Virtuoso job; it is not a completed approval. These are still planning artifacts, not generated dialogue, simulated animation, actual rig deformation, final rendering or artistic sign-off. Camera diagnostics and proposals have been consolidated into the department registry while retaining the legacy split-input route. The isolated Python test suite passed 22 tests including all 12 planning routes, negative gates, discovery, mandatory context, input limits and camera revision reuse with exact fresh artifact equality (2 of 12 operations re-executed; 10 reused). Native review remains unqualified in this environment.

## Approval pin and independent bundle gate

The supported run CLI now requires --expected with the approval_digest of the reviewed compile result, as well as --execute. Any change to the recipe (including beat text), mode, source revision or Core plan changes this digest. This is a content pin, not authentication or a signature. The trusted operator must actually review it. Operation audits now expose execution keys, input digests and dependency artifact hashes alongside verified Core receipts. The native parent independently checks bundle inventory, exact input plan, building identities and validations, all expected camera PNGs, image dimensions and image/stage hashes before storing a result, and repeats the check at export. No extraction is performed by the verifier. It does not prove that a report came from Blender or establish artistic quality against malicious local actors. Seven additional tests passed (29 total in the isolated Python subset); the five evidence tests deliberately use synthetic ZIP/PNG fixtures, not real scenes. Native Blender remains a local gate.


Accelerator adds optional --measure and --prioritize, plus research-only accelerator_review over verified camera bundles. See docs/project-accelerator.md; local hardware and native integration qualification remain required.
