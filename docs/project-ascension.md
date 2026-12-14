# Project Ascension — milestone 1

Opt-in director-facing production planning and evidence. Based on Animation Engine 2.0. Existing approved production media, renderer defaults, private assets and local Academy records are unchanged.

## Interfaces and evidence

| Area | Implemented | Boundary |
|---|---|---|
| Cinematography | Geometric lens/angle candidates, crop, centered/thirds framing, headroom, AABB obstruction and staging-side check; existing cinema-plan export; local Blender ray/projection and matched-still review | No autonomous moving-subject shot direction. Existing studio.cinema handles authored movement/focus/continuity; export is static. |
| Visual intelligence | RGB measurements, clipping, contrast, edge density, optional subject mask, style deltas; existing image inspector in camera review | Not semantic depth, DINO inference, aesthetic judgment or complete artifact detection. |
| Art direction | Resolve and hash existing art profile; compare measured reference tolerances | No new automatic visual identity generation. |
| Compiler/director | Markdown scene/beat extraction; explicit timed shot input; exact canonical coverage and speaker mapping; existing calibrated director.score integration; assembly dependency gate | Timing and creative shot choices remain director-authored. No full automatic screenplay-to-render execution. |
| Memory | Immutable content-addressed evidence/provenance records and approval filtering | Local records, not cryptographically authenticated approvals. No automatic promotion. |
| World | Authored absolute-frame activity, independent phase and shared wind; adapter to existing SharedSceneState | Not a full NPC physics or behavior simulator. |
| Character | Existing inspect_rig plus explicit v2 limb, action, scale, constraints and facial shape qualification | No automatic universal rig repair, IK calibration or actual skin deformation review. |
| Effects | Bounded scalar envelopes, stylized petal track and mesh/socket baking | No collision or fluid simulation; visual tuning required. |
| Audio | Frame envelopes and actual aligned stereo PCM processing, silence and clipping check; existing audio.core file adapter | No automatic alignment, Foley generation, or paid voice calls. |
| Optimization | Measured frame-time/size estimates, disk and workload gates, hashed evidence and dependency invalidation | Estimates not hard render scheduling or GPU optimization. |
| Academies | Camera preference catalog, explicit evidence-linked comparisons, training-only fitting, frozen holdout predictions and grading | No fabricated preferences. Existing Animation Academy retained; local lighting/neural/world/supervisor modules are not on this branch, so unified consolidation is pending. |

Seventeen new non-Blender tests passed in the remote development sandbox, with committed blob hashes checked against the tested files. Blender adapters and three new local Blender tests were syntax-checked but **not run** in that sandbox. The local bridge runs the previous animation jobs plus new planning/runtime and Blender smoke tests, including two synthetic 320x180 stills. Full repository regression, actual production asset qualification, rendered motion, quality comparisons and artistic approval remain open. No full Part 01 render has been initiated.

## Operator workflow

Use the approved detached checkout and the original Atelier Python executable. Example:

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force build/ascension | Out-Null
& $py -m production.ascension_ops compile benchmarks/ascension-demo.json --out build/ascension/plan.json
& $py -m production.ascension_ops ready build/ascension/plan.json
& $py -m production.ascension_ops camera-groups build/ascension/plan.json --out build/ascension/camera-groups.json
& $py -m production.ascension_academy create --out build/ascension/camera-exam --groups build/ascension/camera-groups.json
```

Output files are exclusive; choose fresh paths for another run. The demo is a planning fixture, not approved art. Every asset begins pending. The compiler expects asset IDs and revision strings, shot frames, shot asset references, optional intent, source beat IDs, camera bounds/obstacles/axis/composition and timed dialogue. Dialogue uses zero-based half-open local frame intervals; silence and world activities use one-based inclusive frames. The compiler rejects missing assets, out-of-range or conflicting cues. If an asset is pending, the verified director readiness command keeps its shot's asset task blocked from downstream completion until the asset is qualified and the plan recompiled.

For a private screenplay saved as Markdown:

```powershell
& $py -m production.ascension_screenplay "C:\path\to\screenplay.md" --out build/ascension/script.json
& $py -m production.ascension_ops compile "C:\path\to\authored-shots.json" --script build/ascension/script.json --out build/ascension/production-plan.json
```

The parser extracts explicit headings and dialogue only. Assign shot timings, source beat coverage and actor bindings yourself. If `profile` is set, existing studio.art_direction is resolved. If a shot supplies `performance: {recipe, bindings}`, its calibrated score is compiled by director.score. Source text, asset revisions and dependencies contribute to task keys. The plan is not an executable shell graph.

## Review and receipts

After completing an actual task, record its concrete artifact. For a creator review task also provide the explicit approver. Example:

```powershell
& $py -m production.ascension_ops receipt build/ascension/plan.json --task courtyard-wide:assets --artifact "C:\path\to\qualification.json" --out build/ascension/receipt.json
& $py -m production.ascension_ops ready build/ascension/plan.json --evidence build/ascension/receipt.json
```

Merge task receipt dictionaries into a separate evidence file as needed. `ready` verifies file SHA-256 and dependencies. It does not run tasks or infer approval. Recompile with actual approved asset revisions after qualification. A changed artifact or source invalidates its receipts. Final renders depend on a manually approved review and assembly depends on every final shot.

For local camera comparisons, use an existing reviewed working-copy blend and actual mesh object names. It renders at most three matched stills, retains the input stage on disk and writes local diagnostics.

```powershell
& $py -m production.ascension_blender_review --blend "C:\path\to\working-copy.blend" --subject "ActualMeshName" --frame 48 --count 2 --width 384 --out build/ascension/character-camera
```

Optional --obstacle (repeat), --rig and --bindings for explicit rig qualification. Bindings file: {"limbs":{"L":{"end":"foot.L","pole":[0,-1,0]},"R":{"end":"foot.R","pole":[0,-1,0]}},"required_shapes":["jawOpen"]}. The bounds/ray test is conservative and can reject valid compositions; review the actual pixels. Existing animation_visual_review handles skinned playback. For budget estimates provide a JSON with frames, measured_seconds_per_frame, measured_bytes_per_frame, destination and optional max_minutes, reserve_bytes, max_frames to ascension_ops budget. These are estimates, not guarantees.

The audio command ascension_ops mix accepts JSON containing frames, fps, audio_cues and stems mapping the four names dialogue/music/ambience/sfx to already aligned local audio files. It uses audio.core, writes separate WAV stems and master to a fresh --out folder, and refuses a clipping master. No generated voices or external services.

## Camera Academy

Use actual comparison evidence from camera review. Candidate IDs come from the catalog. Only after the creator prefers one camera to another, use:

```powershell
& $py -m production.ascension_academy choose --out build/ascension/camera-exam --group courtyard-wide --winner "ACTUAL-ID" --loser "ACTUAL-ID" --reviewer creator --evidence "local comparison record"
```

Collect at least five distinct comparisons from at least two training groups. Then use freeze (same --out); this writes an exclusive prediction snapshot. Review holdout groups afterward, record those comparisons using choose, and grade. No production training labels are included. The animation Academy remains a separate existing tool. The camera catalog contains geometric features, not trained vision embeddings.

## Even Roses Die

Use the existing productions/roses/art_direction.json profile, the new canonical screenplay and explicit local asset revisions. Keep all dialogue, original storyline, character references and voice recordings intact. The private working-copy shot draft is not part of this public code commit. The rejected portrait/Slavic pipeline is still disabled. Start with small camera, rig, effects and audio qualification tests in 1920x1080-derived landscape previews at 24 fps. No final output without creator review.

## Local verification

Run production.remote_review on a pinned, reviewed worktree, using the existing approval-based instructions. The added fixed jobs are ascension_core, ascension_runtime and ascension_blender. Review ZIP contains logs, reports, any synthetic camera images and previous animation diagnostics. No automatic upload, polling, remote shell or private assets in these jobs. Execute only code you have reviewed; environment filtering is not an OS sandbox.
