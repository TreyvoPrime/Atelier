# Atelier Vision V1 — Sensory Intelligence

**Status:** experimental implementation, not production-qualified. Human approval remains mandatory.

Vision V1 reads actual rendered pixels. It is an independent Python reviewer, not a new rendering engine. It does not modify scenes, approved assets, or render settings.

## Quick start (Windows)

From the Atelier repository root, using its existing Python environment:

```powershell
git fetch origin atelier-vision-v1
git switch atelier-vision-v1
python -m pip install Pillow
python -m unittest discover -s tests -p test_vision_v1.py -v
```

Pixel-only review (no model required):

```powershell
python -m studio.vision benchmarks/hero-final.png --output build/vision/hero-pixels.json
```

Install and run Ollama locally separately. For semantic visual review, download a supported vision model once, for example:

```powershell
ollama pull qwen3-vl:2b
python -m studio.vision benchmarks/hero-final.png --model qwen3-vl:2b --intent "Stylized anime character portrait" --output build/vision/hero.json
```

The local Ollama server must be running on 127.0.0.1:11434. Model download and GPU support depend on the operator's environment. CPU fallback and speed must be measured; no GPU compatibility is asserted here. Vision only sends base64 PNG pixels to the local endpoint, not a cloud API.

For a revision comparison:

```powershell
python -m studio.vision build/candidate.png --reference build/approved.png --model qwen3-vl:2b --intent "Matched camera and lighting; check character identity and silhouette" --output build/vision/comparison.json
```

## Render Bridge handoff

Use the existing Render Bridge workflow to render the intended shot or production scene, then pass its final composited, display-referred PNG/JPEG output to Vision. Use the approved canonical image as the optional reference. Do not feed raw linear EXR data directly. EXR utility passes (depth, normals, vectors, Cryptomatte) are reserved for a subsequent scene-localization adapter. V1 is an explicit post-render CLI, not yet an automatic Render Bridge job.

## Evidence contract

- Exact source SHA-256, dimensions, transparent fraction, and analysis size.
- Actual pixel-based luminance statistics and advisory near-uniform/black/white flags. Transparent plates are composited over gray and exposure flags are withheld.
- Optional local VLM description and categorized findings, each with visible evidence, severity, normalized 0–1000 bounding rectangle and suggested review.
- Explicit semantic status: not_requested, completed_unverified, or failed. A failed model request exits with code 2 after recording its error.
- Model confidence is uncalibrated. The report must never be interpreted as production approval or proof of correct diagnosis.
- Output is atomic JSON. No scene modifications or automated corrections.

## Qualification protocol

Before artistic use, assemble a private labeled set from actual Blender renders. Match camera, lighting, characters, and framing where possible.

| Pair | Candidate defect | Control |
| --- | --- | --- |
| Anatomy | Visible duplicate or disconnected hand | Approved hand pose |
| Grounding | Visible floating prop or character | Supported version |
| Clipping | Visible cape or garment intersection | Corrected garment |
| Identity | Wrong character design | Approved design |
| Composition | Unintended subject cropping | Approved framing |
| Exposure | Accidental nearly black image | Intended visible image |
| Negative control | Intentional silhouette, fade, or stylized lighting | Artist-approved version |

Record independently labeled categories and bounding boxes before running the model. Measure precision, recall, localization IoU, false-positive rate on approved controls, and runtime. Record model version, hardware, input hashes, and mismatches. Do not call the system production-ready until real model inference and blinded visual benchmarking are completed. Mocked contract tests do not measure artistic understanding.

## Next versions

V2: frame sequences and temporal review. V3: map visible regions to EXR object IDs and depth, then resolve scene objects. V4: calibrated artistic comparisons. V5: reversible correction proposals with independent verification and explicit creator approval.

References: https://docs.ollama.com/capabilities/vision and https://docs.ollama.com/capabilities/structured-outputs
