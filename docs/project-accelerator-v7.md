# Accelerator V7 — Cold Native candidate

V7 targets first-time work without changing the artistic target. V4 and V6
remain available for planning/reuse; V3 remains the default native render
and resume path. The release is additive and opt-in on project-accelerator-v2.
No new paid dependency, provider request, asset regeneration, reduced
render samples, lower resolution or skipped frames is introduced.

## Cold construction

The existing stylized Kit meadow contains 7,225 vertices and 7,056 quads.
The legacy method constructs BMesh vertices/faces and sets UVs in Python
loops. V7 computes the same grid with reused trigonometric terms and
creates mesh topology through the bulk mesh API, assigns smoothing and
world-XY UVs in bulk, retains the original ground material and surface tag.
The shape, resolution, seed, clearance corridor and authored layout remain
unchanged. It does not accelerate every house, material, import or dressing
operation; the original Kit path remains the default. It is not native
streaming, GPU compute, or a claim of equal final pixels before comparison.

On the creator's Blender-enabled environment, compare separate new output
folders with the same brief, local assets and quality:

    .venv/Scripts/python -m studio.cinema productions/roses/lakstin-cinematic-demo.json build/lakstin-v7-baseline --quality preview --measure-build
    .venv/Scripts/python -m studio.cinema productions/roses/lakstin-cinematic-demo.json build/lakstin-v7-bulk --quality preview --measure-build --accelerator-v7
    .venv/Scripts/python -m production.accelerator_v7 compare-boards build/lakstin-v7-baseline build/lakstin-v7-bulk --out build/lakstin-v7-comparison.json

Compare construction-report.json, identical plan, board PNG pixel signatures,
actual meadow geometry/material/UVs/normals, and the normal DraftWire and
inspector review. If anything differs unexpectedly or the build is slower,
use the baseline. Repeat at final quality before production promotion.
Alternate baseline/candidate order over at least three paired trials and
include setup, file save, validation and review costs. Preserve all original
assets and canon. No Lakstin stage has been created or approved here.

## Cold rendering

V7 compares a normal still loop with Blender native contiguous animation
rendering and PNG compression level 0 (lossless pixels, potentially larger
files). Same stage, shot camera, approved resolution, sample count, FPS,
output color depth and full frame cadence. It rejects the same unsupported
stateful/native dependencies as V3, plus multi-scene stages and within-shot
camera cuts. No optical flow, sample reduction, lossy intermediate, renderer
fork, or artificial quality degradation.

Qualify a representative long shot from an already reviewed board, using its
exact existing approval stamp and the actual local runtime label:

    .venv/Scripts/python -m production.accelerator_v7 qualify build/REVIEWED_BOARD --mode 1080p --approved BOARD_DIGEST --shot SHOT_ID --runtime HOST_GPU_DRIVER --sample 3 --repeats 2 --out build/v7-shot-qualification.json

Qualify is deliberately bounded to 2–12 consecutive start frames and 2–3
alternating paired trials. Reopens the stage for each trial. All still/batch
decoded RGB/RGBA sample signatures must match exactly across every repeat.
A minimum 5% measured sample reduction is required and projected full-shot
savings must exceed the observed qualification wall cost. Short shots often
will not qualify; use the existing V3 path instead of paying twice.
The projection is not an end-to-end measured gain, and OS/GPU caches may
remain warm. Only run this experiment when the likely benefit justifies the
cost; do not qualify each tiny shot by default. Include all dependencies via
--dependency where necessary.

When the report is eligible, review the exact qualification digest, then
explicitly authorize the complete shot frame budget:

    .venv/Scripts/python -m production.accelerator_v7 run build/REVIEWED_BOARD --report build/v7-shot-qualification.json --expected QUALIFICATION_DIGEST --max-frames FRAME_COUNT --out build/v7-shot-candidate

V7 verifies the exact stage/plan/board approval/code/runtime/dependency pins,
renders the full contiguous shot, validates every PNG and rechecks the
qualification sample against the full batch, encodes with V3's existing
FFmpeg settings and verifies resolution/cadence/frame count. It emits a
new review candidate and receipt with per-frame pixel signatures, clip hash,
render/encode times. Never marks delivery approved. A failed candidate may
leave partial files in its new folder; without a valid receipt it is not
accepted. Full shot visual motion inspection and the existing edit/delivery
gates remain mandatory. Sample parity does not prove equality of untested
frames. Use V3 for automatic resume and standard board/clip integration;
V7 candidate files are not written into V3's immutable cache or treated as
approved edit evidence. If a qualifying run fails, revert to V3. Keep
sufficient local scratch disk; compression level 0 can be larger and slower
on some storage devices.

## Evidence and limits

Nine isolated Python tests passed: exact coordinate equality for all 7,225
vertices across six rural/city seed configurations, quad count/winding
checks, center and input checks, and gating behavior for mismatch,
nondeterminism, invalid timing, inadequate savings and small shots.
The new native adapter and helper syntax compiled. Blender/bpy is not
installed in the development environment; the actual bulk mesh build,
native batch submission, FFmpeg integration in this route and all final
visual comparisons remain unqualified. Full repository tests and native
build/render timing must be run locally before relying on this candidate.

Record actual elapsed time, scratch consumption, measured power if available
and all paid provider receipts separately. For the same accepted result,
compare baseline build/render/encode/review time with V7 including sample
qualification, retries and corrective work. Do not infer dollar savings or
a 5x native speedup from code changes, test counts, or V6 synthetic results.
No new mandatory dependencies or paid API operations have been added.
