# Intensity Forge V2 — Cataclysm (development checkpoint)

Status: **partial, not production-qualified**. The V1 module remains unchanged. Base: main at 63d29932c8c377a547b9531cfed2f30592faecf8.

## Executable slice

- `studio/intensity_forge_v2.py`: native 20-dimensional beat-to-frame compiler, five independent layers, deterministic fingerprints, temporal source mapping, phase contrast, camera/audio/effects/performance directives, plan-level inspection and immutable JSON cache.
- `benchmarks/intensity_v2_showcase.py`: six schematic, silent 2D diagnostic animatics, not actual production characters, shots or Blender VFX. Preview dependency: Pillow and FFmpeg with libx264. Compiler requires only Python standard library.
- `tests/test_intensity_forge_v2.py`: 15 locally passed tests. The original bpy-dependent tests and renderer were not run because Blender/bpy are absent in the execution environment.

From repository root:

```sh
python -m unittest discover -s tests -p test_intensity_forge_v2.py -v
python -m benchmarks.intensity_v2_showcase build/intensity-v2
python -m studio.intensity_forge_v2 build/intensity-v2/veridian-awakening.json --out build/intensity-v2/compiled.json --cache build/intensity-v2/layers
```

Use a fresh showcase output directory for cold-cache measurements. The renderer here is strictly a graphic timeline diagnostic, not a replacement for the native Blender production path. No new paid service is required.

## Measured evidence

Six 144-frame clips (864 frames, 36 seconds total, 480 x 270, 24 fps); FFprobe confirmed the combined stream. Compilation approximately 3.1–3.6 ms per recipe; diagnostic encoding and drawing 0.38–0.59 seconds per case on the test host. All six plan inspections passed. All six camera-only revisions reused four of five layer JSON objects (80% of layer objects, not 80% of runtime or render cost). All six unchanged repetitions reused five of five. The compiler still executes on every invocation. This does not demonstrate the aspirational 90% production-cost reduction.

## Integration boundary

Actors Guilde V3 and Project Accelerator V11 were source-inspected on their development branches. No live integration, rig retarget, simulation caching, physical grounding, production camera binding, sound mixing, 3D effects, environmental reactions, or full crowd animation has been exercised. The V1 contract has not been modified. Bridge plans to the actual native stage through explicit, validated asset and shot bindings; do not overwrite reviewed source assets. V2's layer cache is only a planning artifact cache, not a substitute for Accelerator's reviewed-stage execution and render validation.

## Outstanding

Real 3D renders, original regression suite, scene-specific authored motions, camera/rig/effect adapters, persistent multi-shot world state, actual audiovisual synchronization, full asset system integration, autonomous repair, actual compute/cost measurement, production review. Do not score artistic quality or claim the release is complete until those have been validated.
