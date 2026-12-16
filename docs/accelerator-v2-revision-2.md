# Accelerator V2 revision 2 — full-resolution finishing and native rendering qualification

Additive experimental tools, not a replacement for the reviewed final delivery pipeline.

## Verified straight-cut assembly

Run from the existing checkout and Python environment, with FFmpeg and FFprobe on PATH:

    python -m production.accelerator_finish build/candidate.mp4 path/to/shot-001.mp4 path/to/shot-002.mp4

For an already mixed audio track, append --audio path/to/mix.wav. Supply compatible silent H.264 MP4 shots in edit order. Only use this for straight cuts with no outstanding transitions, visual effects, grading, speed changes or audio editing. The optional audio is AAC encoded, padded or limited to video length and needs independent listening/sync review. Video is copied, not re-encoded. Every decoded output frame hash must match the ordered source hashes, and stream settings, timing and raster must pass checks. The final output is published only after verification, without overwriting an existing target. The destination filesystem must support hard links. Does not certify equivalence with Blender's sequencer, source authenticity, or creative acceptance. Existing delivery evidence is unchanged. Report is printed as JSON.

## Actual rendering qualification

    python -m production.accelerator_native build/letter/stage.blend 1 12 --repeats 2

This runs matched per-frame still versus native animation-batch renders, with the original stage resolution, samples and engine, alternating order and reloading the stage. Pick a representative single-camera shot; stage must use 8-bit PNG and no multiview or render border. Every decoded image must be pixel-identical before a sample is qualified, and the batch median must be faster. This is a benchmark, not an automatic switch or a cold GPU-cache test. It consumes local render time and does not save or publish a stage. Try short ranges first; stateful simulations require additional qualification.

## Evidence

Two FFmpeg integration tests passed locally, including exact decoded video, incompatible-input rejection, no overwrite, count mismatch and an audio mux. Both modules compiled. One synthetic 1080p 24 fps benchmark (two 48-frame moving test-pattern clips) produced 96 matching decoded frames. Stream copy: 0.099 s; full verified assembly: 1.710 s; ordinary libx264 CRF 17 re-encode: 2.132 s, without additional hash verification. This is roughly 19.8% lower wall time for this assembly comparison, not an end-to-end production result. No Blender runtime or private stage available, so native render timing, image equivalence, actual GPU behavior, total costs and token savings remain unmeasured.

Next gate: qualify actual Letter shots before changing the approved renderer, compare full production costs, and measure context/token consumption independently. No paid APIs called by these tools.
