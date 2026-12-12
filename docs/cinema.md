# Cinematic studies

Run from Atelier in PowerShell with the existing bpy 4.5.3 environment, Pillow and FFmpeg on PATH. Use a fresh destination. The capital has no cast dependency. Commons requires the three local build/rose-heads-v2 Blender studies described in .studio-dev/PROGRESS.md.

```powershell
$p = ".venv/Scripts/python"
& $p -m studio.cinema productions/roses/capital.json build/city-review
& $p -m studio.cinema productions/roses/commons.json build/family-review
& $p -m studio.edit build/family-review --mode portable
```

Inspect board.jpg, audit.json, layout.json and stage.blend. Scrub the markers. The last command only prints a review key. Obtain creator approval for that stage, plan and mode. Set $key to the approved digest. First sample a shot, then generate the clips and editable timeline. Inspect edit.blend before exporting.

```powershell
& $p -m studio.edit build/family-review --mode portable --approved $key --shot shot-001 --frames 0 8
& $p -m studio.edit build/family-review --mode portable --approved $key
& $p -m studio.edit build/family-review --mode portable --approved $key --export
```

Outputs live below the mode and digest. Export refuses to overwrite cut.mp4. Approval is an operator convention. It does not authenticate the reviewer or cover subsequent VSE edits. Use only trusted local projects. Reserve space for all frames, clips and the cut. Modes are portable, animatic, draft, 720p and 1080p. Require a reviewed animatic before final modes.

## Direct a revision

Copy a brief or pass a revised plan.json to studio.cinema with a new destination. Beats select coverage from cinematography/coverage.json. Override lens in mm, seconds, eye and aim in metres relative to subject or absolute without one, aperture, roll in degrees, movement and distance (degrees for orbit). Use cut, fade from black or dissolve. Overlaps shorten the cut. Dialogue text estimates timing only.

Add an audio list such as `[{"shot":"shot-002","file":"wind.wav","offset":-0.2,"gain":0.3,"pan":0.1}]`. Copy licensed sound files to the new review directory under audio before obtaining a key. Offsets use seconds from the incoming shot. Use simple ASCII filenames. Mixing is manual.

A world override such as `{"hour":9,"weather":"overcast"}` preserves locked parcel fields. Canonical locks are in the two location JSON files. Add palette to locks after approval. Brief references are a list of entries with image relative to the brief, record matching engine.spec.validate_record including SHA-256, and swatches such as `{"roof":[0.1,0.2,0.3,0.4]}` in normalized left, top, right, bottom order. Assign each material once. Check rights manually. Use neutral architectural references for pigment. Lighting is separate. The plan freezes sampled colors and provenance. No automated architecture reconstruction.

Only the registered settlements and cast studies have been exercised. Audit uses projected bounds at mid-shot and simple continuity heuristics. Camera segment checks use static geometry and cannot guarantee clearance or visibility. Review by eye.
