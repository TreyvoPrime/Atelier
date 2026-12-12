# Scene production for Gemini Hydrogen

Use the local CLI from the repository root with the Atelier environment activated. The interface works identically for people, Gemini Hydrogen and other operators. See [setup](runbook.md) for Blender, Python and FFmpeg.

```powershell
.venv/Scripts/python -m production.scene benchmarks/scene-arrival.json --validate
.venv/Scripts/python -m production.scene benchmarks/scene-arrival.json --output build/arrival-review
.venv/Scripts/python -m production.scene benchmarks/scene-arrival.json --output build/arrival-delivery --quality final
```

Start from [arrival](../benchmarks/scene-arrival.json) for a full-body shot or [sunset](../benchmarks/scene-sunset.json) for a portrait. Inspect the preview before running final. Each render writes numbered PNGs and scene.mp4 in a new output directory. If a render fails, inspect the error and use a fresh directory on retry.

| Field | Supported values |
|---|---|
| version | Required, 1 |
| character | Required character ID from production/catalog.json |
| environment | Required approved backdrop ID |
| camera | Catalog preset, default hero. Use full for walk clips. |
| lighting | Catalog preset, default sunset. It is independently selectable from the backdrop. |
| expression | Character preset, default quiet. Adds to a clip's expression curve with a cap at 1. |
| fps | 12 or 24, default 12 |
| duration | Required whole seconds between 1 and 30 |
| sequence | 1–16 objects with clip ID, whole seconds, and optional blend in seconds |

Clip durations sum to the scene duration. A clip is time-scaled to its allocated duration. Blend eases from the previous clip's terminal pose into the incoming clip during its first 0–1 seconds. Root travel accumulates across cuts. The preview is 384 × 240 and final is 768 × 480. Validation requires only standard Python and checks the scene recipe against the catalog before loading Blender.

Keep character manifests, animation clips, camera settings and lighting in studio-owned catalog files. Operators select IDs and timing in scene files. Registered scenes contain data only. The current environments are camera-space plates. Walk and idle clips use existing skeletal and facial controls. Foot shadows are projected onto the plate, and foot locking, terrain, collision, object-target IK and physics are future work.
