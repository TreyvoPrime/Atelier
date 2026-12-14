# Lakstin: V8 generation runbook

**This is a release preparation runbook, not an instruction to overwrite existing world assets.** Use the existing Atelier environment, original native generator packages, and reviewed separate worktrees. V8 does not generate or compose Lakstin itself. Areasona owns composition, Buildsona owns architecture, Terrasona owns terrain, Vegasona owns vegetation. The available pinned Areasona V3 is a fixed village benchmark, not a general-purpose creative directive executor.

## 1. Freeze source and asset revisions

- Areasona V3: `06503284e00c21b0b06ad338706478ca798a1a66` (`areasona/v3`). Use a fresh checkout and preserve all existing outputs. Do not change the pinned source to make the check pass.
- Buildsona V7 RC2: `73e179e63a1f9e03fd286ca7aa27385b0ee9345f` is the audited baseline. Do **not** assume it contains all Lakstin models. If your independently developed Buildsona produces the required assets, use its actual pinned clean checkout and reviewed `uss.handoff/1` manifests; do not relabel them RC2. Follow `BUILDSONA-MERGE.md`.
- Obtain all 40 original/approved compatible Areasona input GLBs from your local development package; the public Areasona source release does not include these binaries. Confirm exact filenames and the producer of each. The V8 source enumerates 36 known names from the pinned script, not a complete independently verified inventory. The remaining four must come from the real package inventory. Do not substitute fixture models.
- Keep a separate original copy of the input files and previous layouts. Pin other producer worktrees to the actual commits that emitted the handoff assets. The script expects specific door nodes, cottage materials and terrain geometry; new generator outputs must preserve these or require an explicitly reviewed Areasona adapter update.

## 2. Prepare configuration and environment

Use Python 3.10+ compatible with the pinned package versions; use the actual environment in which Areasona will run. Install its pinned `requirements.txt` from the verified checkout. Copy `config.v8.example.json` to `config.lakstin.local.json` and fill the actual paths. Set `input_origin` to `operator-attested-native` only after checking actual origin. Each `inputs` key is the Areasona filename. For a generic handoff, use an entry shaped like:

```json
{"format":"handoff","root":"/absolute/producer/artifacts","manifest":"building.handoff.json","manifest_sha256":"<actual SHA256>","checkout":"/absolute/producer-worktree"}
```

For the specific audited RC2 manifest use format `buildsona-rc2` with root, relative manifest, manifest SHA256, checkout, and optional `lod_index`. See `handoff.schema.json` for generic manifests; preserve producer revisions. The Areasona input file bytes must exactly match the selected handoff primary geometry hash.

Choose `buildsona_research.decision=baseline-only` only if all supplied Buildsona artifacts genuinely match the audited RC2 pin. To adopt a new Buildsona source revision, use `reviewed-new-research` with `approved_commit`, `baseline_root`, `baseline_manifest` (JSON list of old RC2 handoffs), `baseline_sha256`, and `approved_diff_digest`. First run preflight to obtain the proposed digest, independently review the comparison with `uss.convergence.compare_handoffs`, verify the actual geometry, doors, LODs and materials, then approve that exact digest. Removed baseline entities block automatic acceptance. This records artifact selection, not a Git merge. Preserve both research branches. No mixed unreviewed source revisions.

## 3. Generation gate

Run from the V8 source directory with the **same interpreter** as Areasona:

```sh
python -m unittest discover -s tests -v
python -m uss.unity config.lakstin.local.json --report build/lakstin-preflight.json
```

A blocked preflight returns exit code 2. Fix its reported blockers rather than bypassing them. Reports are write-once; use a new filename for each retry. The report must show `ready_to_attempt_generation: true`. This means required files, declared hashes, checkout pins, package versions/imports and selected shape assumptions passed; it does not certify VTK rendering, generation provenance or artistic quality. Inspect and retain the exact report and input snapshot. Re-run if any input changes.

## 4. Generate the native environment separately

Only after successful preflight, from the verified Areasona `areasona/v3` directory in its own fresh worktree:

```sh
mkdir -p models previews
python source/v3.py
python source/verify.py
```

Use the original source, not USS fixture demos. This is the source's actual generation and post-export verification workflow. Native execution may still fail due to missing input-specific requirements, offscreen VTK/OpenGL, or platform differences. If so, keep logs, do not label it successful, and resolve the failure before continuing. Do not rerun over a previous approved output. The upstream source writes tracked `validation.json` and `post_export_tests.json`; V8 post-export review permits only unstaged modifications to those two tracked reports, not source changes.

## 5. Review native output in USS

Record SHA256 values for `layout.json`, `models/lakstin_village_v3.glb`, and `post_export_tests.json` in `output-hashes.json` using keys `layout_sha256`, `scene_sha256`, `verification_sha256`. Then from V8:

```sh
python -m uss.unity config.lakstin.local.json --approved-preflight build/lakstin-preflight.json --output-hashes output-hashes.json --ledger build/lakstin.sqlite --report build/lakstin-review.json
```

The review rechecks the frozen input snapshot, source commit, report hash and counts; invokes V7's actual geometry/transform checks and scoped receipts; and rejects mismatched files or stale reports. It does not independently execute upstream `verify.py` and does not certify all generated scene nodes, material fidelity or navigation. Store the scene candidate separately, retain original source assets and inspect actual previews.

## 6. Production approval (separate from this tool)

Review Lakstin's visual fidelity, foundation supports, doors, paths, roads, vegetation boundaries, silhouettes and scene completeness. Verify the actual upstream output reports, import the environment in Blender, test lighting/materials and character traversal/rigs, and integrate Persona/Wardrobe/Fursona as needed for the shot. The creative director and Atelier Core retain final approval. V8 never marks a scene production approved. Full seven-domain integration and actual Core/Virtuoso/Synapse/Accelerator/AUREL bridges are not complete. No extra USS version is required to *attempt* this workflow once its inputs are available; failed checks call for focused integration fixes, not more standalone systems.
