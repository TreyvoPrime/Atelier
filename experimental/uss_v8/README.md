# USS V8 — Unity (Lakstin release preparation)

**Incomplete integration/release review candidate.** V8 is additive to V7 and focuses on a fail-closed readiness and post-export review workflow for Lakstin. It does not generate Lakstin, modify native Sonas, merge branches, or promote production status. Previous V1–V7 documentation and evidence are retained (historical results, not new production qualification). Full V3 intelligence and native seven-domain integration remain incomplete.

## Deliverables

- `uss/unity.py`: pinned Areasona V3 source and runtime preflight, exact input coverage, source and asset SHA256 checks, native shape preconditions, Buildsona revision selection and comparison, frozen input snapshot, and post-export review. It uses V7 intake and preserves earlier immutable receipts. No generator commands from creative directives.
- `config.v8.example.json`: intentionally blocked until filled with actual native files and provenance. See `LAKSTIN-RUNBOOK.md` for commands and handoff fields.
- `BUILDSONA-MERGE.md`: independent research integration strategy. V8 does not perform a Git merge. New research uses its own real commit and approved handoff comparison. Legacy RC2 is only a valid option if the actual required assets are from that pin.
- `tests/test_unity.py`: 16 new tests, including 12 synthetic-preflight/scene review tests (source/runtime/shape probes mocked), three actual local shape checks, and one temporary Git checkout test. The fixture tests do not prove native generation or production readiness.

## Reproduce

```sh
python -m unittest discover -s tests -v
python -m uss.unity config.v8.example.json --report build/lakstin-preflight.json
```

The example is expected to return exit code 2. To prepare actual generation, use the runbook and actual producer manifests. V8 checks 40 declared input GLBs and 36 known filenames audited from the pinned Areasona V3 source; it does not invent the remaining original inventory. It verifies matching source pins, file hashes, self-contained decoded meshes, ownership, selected `door_00`, cottage material names, and terrain grid/texture assumptions. It checks all six required Areasona dependency versions and top-level imports, not offscreen VTK execution. The post-export review checks the exact frozen input snapshot and supplied upstream report counts/hash and reuses V7 transform/geometry verification. Upstream verifier evidence remains operator-supplied, not independently executed. Source code changes or staged changes block post-export review; only the two unstaged native report updates are allowed. No production approval can be emitted.

## Actual local results

84 tests passed (68 inherited + 16 new). See `test-results.txt`. The real local example preflight in `evidence/lakstin-preflight/local-no-go.json` blocked on missing native origin attestation, missing actual Areasona checkout, absent original 40-input package, and no verified Buildsona inputs. All six pinned dependency versions and imports passed, and the example output destination was empty. Blender absent. Example paths are intentionally unconfigured, so this is a local no-go on the supplied configuration, not an assessment of the operator's other workspaces. No native Lakstin generation, upstream verifier or Blender render executed; no native performance/quality score assigned. No source branches modified, remote pushes, or external generation calls. Available GitHub branch inventory confirmed Areasona V3 and Buildsona RC2, with no separately accessible Vegasona/Terrasona branch and no new Buildsona research pin located. Use the actual local packages when available.
