# Render Bridge 5.2 performance experiment (not an installable release)

Goal: reduce desktop contention without lowering production quality. A saturated GPU cannot be guaranteed to run at lower utilization at equal throughput unless we remove actual work. This candidate deliberately preserves existing EEVEE samples, resolution, shading, encoding, and frame resume/cancellation. It is staged separately from V5.1.4; the active release and scene channel are not changed.

## Changes
* Rate-limit unchanged progress snapshots to twice a second; phase changes and completion still publish immediately. Avoids some unnecessary file replacements in fast jobs.
* Record actual frame processing mean, median, p95, count, plus measured recovery duration per shot in render-report.json. This distinguishes frame cost from optional recovery and encoding time (overall elapsed is retained).
* Opt-in 0–250 ms gap after newly rendered non-final frames, default zero. The gap may improve desktop responsiveness; it is not a hardware utilization limiter and adds runtime. No forced cap or overclocking. The candidate has no UI integration yet.
* Keep render settings and underlying per-frame render calls untouched.

## Qualification before promotion
Use separate output folders and identical RC4 blend, Blender build, resolution, quality, driver, power settings, and frame range. Compare 3 runs each of stable, candidate default, and candidate with 25ms recovery; include warm and cold separately. Record total elapsed, frame p50/p95, decoded frame hashes or pixel difference, GPU engine utilization, VRAM, hotspot, and desktop input responsiveness. Do not claim savings until measured. Do not promote an option if total time or quality regresses beyond agreed tolerance. A hard GPU cap cannot preserve speed in a saturated workload without other savings. Candidate only underwent source replacement/invariant checks here, not Blender or Windows execution. A future pass should profile EEVEE material overdraw and shader complexity and evaluate equivalent-output optimizations in Atelier's Effects Forge. The current render must finish before software installation or benchmarks.
