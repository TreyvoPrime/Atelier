# Accelerator V2 revision 3 — world, temporal and production intelligence

Target: at least 60% fewer total input + output tokens per matched, creator-accepted task suite, inclusive of failed calls and corrections. This is not a claim that the target has been achieved. All new routes are opt-in; Genesis and approved rendering stay unchanged.

## Compile a reusable world

Use an existing Genesis IV environment specification (atelier.environment/4), not a Virtuoso wrapper. The Blender Python environment is required. A fixed-detail native snapshot is created once using the existing city builder and audit; packed images, plan and stage are hashed. The cache key includes spec, Blender version, source file hashes and explicitly supplied external dependency file hashes. List every external dependency with --dependency PATH. The native builder is a review-stage generator, not a finished Radawn episode; other environment formats, linked libraries, image sequences and tiled images are not supported. Work on a copy, never edit the cached world. Single trusted operator; no concurrent mutation.

    python -m production.accelerator_world compile WORLD_SPEC.json build/world-cache
    python -m production.accelerator_world checkout build/world-cache WORLD_KEY build/new-shot.blend

Keep the canonical world specification unchanged across shots and update camera/actors in the working copy. A changed specification or code revision requires a fresh compile. Warm verification hashes the entire stage and plan; benchmark it against regeneration. No live native Blender run was available.

## Temporal reconstruction

An optional OpenCV (cv2), NumPy and Pillow research route infers one midpoint at original raster using bidirectional Farneback optical flow, forward/backward consistency and photometric residual screening. The caller must attest both endpoints are in the same shot. For qualification, supply the true midpoint. Rejected candidates are not written; render the original instead. Without a reference, the result is explicitly unapproved, never a final frame. No changes to the dense final renderer.

    python -m production.accelerator_temporal left.png right.png candidate.png --same-shot --reference actual-midpoint.png

Risky pixels must be at most 5%; sample MAE at most 2/255 and p95 absolute error at most 8/255. Global thresholds can miss local facial/contact errors; test actual motion, occlusions, flicker, dialogue, and cuts. No production speed claim.

## Token reduction and production intelligence

    python -m production.accelerator_intelligence batch benchmarks/accelerator-intelligence-example.json

Use authored task IDs and explicit requests. camera_plan delegates to studio.direction.propose; story_timeline delegates to Core; virtuoso_recipe compiles only through the existing governed compiler in production mode (clean Git checkout required by that compiler). None of these make model calls. Creative tasks produce a compact context packet from an author-declared dependency graph of exact records. Feed only result.packet to the model for the specific task, not the whole report, source registry or project. Required records are not summarized or truncated; missing/cyclic dependencies or an exceeded byte budget reject the task. Authors must declare all relevant roots; the system cannot infer missing canon. There is no automatic provider invocation or unattended creative/delivery approval.

    python -m production.accelerator_intelligence tokens baseline.json candidate.json

Each ledger is a JSON array of {task, accepted, input_tokens, output_tokens}. Use actual provider counts for every attempt, including cached input tokens, retries, rejected work, and context/system/tool tokens as reported; use zeros for genuinely local tasks. Compare identical task IDs and creator-accepted outputs. The target requires candidate total <= 40% of baseline. The CLI reports a boolean gate, not a provider quota enforcement mechanism. Unknown counts must not be estimated as zero. Byte reduction is a diagnostic, not a token or cost reduction claim.

## Evidence and limits

Seven isolated tests passed, plus compilation of all new modules. Verified context dependency selection/rejection, ledger arithmetic and failure handling, cache key and corruption checks with a fake stage, creative routing and duplicate task rejection, identical-frame interpolation and high-risk rejection, and a synthetic 2-pixel translated texture midpoint (MAE 0.041/255, p95 0). No Blender runtime, private production stage, real provider usage logs, or full Atelier integration test was available. Actual native world compilation, local route integration, token savings, reconstruction on anime shots, and end-to-end savings require local qualification. No final delivery promotion.
