# Phase 1 architecture

The host runs Python 3.11 with the Blender 4.5.3 Python module. This is the local Blender engine with EEVEE, glTF, FBX, OBJ and native library support. The desktop UI is optional.

| Directory | Responsibility |
|---|---|
| engine | JSON and license-record validation, scene lifetime, render settings, transparent PNG rendering and final plate composition |
| assets/characters | Immutable identities, source pins, import bindings and rights |
| geometry | File-format adapters, armature/mesh selection and model-space measurements |
| animation | Pose convention and future motion data |
| expressions | Named shape-key weights |
| materials | Cel node conversion that reuses imported base-color, UV and alpha networks |
| cinematography | Cameras relative to character height and declared forward direction |
| lighting | Key and bounce lights, exposure, atmospheric palette and plate settings |
| styles | Ordered shadow thresholds, face control, eye light floor, edge colors and glossy hair lobe |
| production | Source preparation, import staging, shot jobs, caching, contact sheets and FFmpeg assembly |
| benchmarks | Scene specification and reviewed PNG outputs |
| tests, docs | Technical checks, visual checks, setup and dependency/license records |

## Import path

A reviewed manifest resolves to pinned source bytes. The benchmark uses embedded glTF 2.0 inside VRM 0.x. The adapter promotes legacy per-primitive morph labels and removes the unlit material flag in a derived copy so Blender exposes base color and opacity to the cel shader. It leaves the original bytes intact. Blender imports the skeleton, skin weights, textures and material slots. The character binding selects a head bone and skinned meshes, applies configured arm rotations and sets expression weights. Static props may take the same import path up to staging and skip character binding. Each import starts in a clean scene.

## Rendering and cache boundaries

A scene chooses a character, style, camera, light and quality. The reference material multiplies painted albedo by a constant color ramp driven by EEVEE diffuse lighting. The face role mixes a broad horizontal light plane around the head anchor with a small amount of geometric diffuse lighting. Eyes preserve authored catchlights. Hair adds a thresholded glossy lobe. Silhouette accents use grazing-angle shading on selected material roles. Studio lights give quantized direct illumination, a preset tint carries the palette, and view settings control exposure and gamma. A deterministic camera-space plate sits behind the transparent character.

Cache keys incorporate the manifest and sidecar hashes, expression, camera, lighting, selected rendering settings, code, Pillow and Blender versions. Render to a temporary PNG and rename after validation. Identical three-quarter/daylight shots reuse one cached frame. Reference images in Git survive deletion of the disposable cache. Hardware or driver changes can alter EEVEE sampling; use a fresh frame cache when changing GPU or driver.

## Extension points

Register original work with its own manifest, rig bindings and material-role rules. Add cameras, lighting rigs and styles as JSON. Use native Blender/Rigify for authored control rigs or import baked FBX poses later. Keep paired tests for topology, bindings and appearance. A future Goo Engine experiment should load the same immutable source, camera and lighting and generate comparison images in a separate build. Its extra shader nodes require a dedicated material adapter.

## Character performance

The shared scene builder prepares the same EEVEE portrait rig once per shot. The still renderer uses the archived settings unchanged. The motion runner applies the sunset finish overrides only for this benchmark. The cloth uses eased band transitions and the face, eye floor, grazing edges and hair accents use restrained overrides.

The animation JSON stores time/value curves with eased interpolation and optional holds. A separate character binding maps channels to pose-bone axes, gains and facial morph names. Gaze is authored eye rotation with a lead before the neck and head follow. Breathing is a low-amplitude chest rotation with head compensation. Hair and cloth follow-through use delayed rig controls. On this sample cloth movement comes from weighted sleeve and shoulder deformation. The lens creeps in by 4.5 percent against a static sunset plate. The runner evaluates each exposure at 12 fps and writes numbered PNGs and H.264.

Run the preview before final from the repository root.

    .venv/Scripts/python -m production.performance build/sunset-preview
    .venv/Scripts/python -m production.performance build/sunset-delivery --final

Use a fresh output directory each time. Review the approved still and angle matrix alongside the timecoded performance sheet.

## Production scenes

production.scene validates a versioned recipe using standard Python before importing Blender. The recipe selects catalog IDs for the asset, background plate, lighting, camera, expression and sequence. Preview and delivery use the same execution path. Clips are time-scaled to their assigned duration and can ease from the previous terminal pose. Asset bindings map semantic channels to bones and morphs. The full-body composer projects optional foot contacts into the background plate. The existing still lab and sunset benchmark remain reference entry points.

The optional atmosphere layer in studio/atmosphere.py accepts presets and keyframed scene-wide conditions. It can transform an existing cinematic stage or work from the cinematic brief alongside the modular world kit. See docs/atmosphere.md.
