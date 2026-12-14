# Accelerator V2 — budgeted review exposure (experimental)

This additive milestone targets new review videos rather than repeated computation. It does not replace Genesis or the existing approved final renderer, and is not a measured 90% cost reduction.

Run in Atelier's existing Blender Python environment, with FFmpeg and FFprobe on PATH. Supply an existing local stage and a new output directory. Planning opens the stage but does not render.

```powershell
python -m production.accelerator_preview build/letter/stage.blend build/letter-v2-review --step 4 --scale 50
python -m production.accelerator_preview build/letter/stage.blend build/letter-v2-review --step 4 --scale 50 --max-renders 150 --execute
```

Use the actual source frame count from the first command as the explicit budget. Add --must-render FRAME for important poses; repeat the option as needed. Optionally supply --audio PATH to an existing local mixed audio file. Output is review.mp4, source images and review.json. No stage save or final delivery receipt is produced. Every shot begins with its own rendered exposure, and each shot's last frame is rendered. For stage timelines without a director plan, camera markers define cuts. Preview uses the original timeline FPS, held exposures and a reduced raster. Final quality and motion require ordinary dense rendering and review. Sparse evaluation may not correctly represent stateful simulations.

A 576-frame timeline at step 4 and 50% scale with five aligned shots needs around 149 new source renders rather than 576, or about 6.5% of the nominal full-resolution rendered pixel count if the original stage is at 100%. This is a planning proxy, not observed GPU time, monetary cost, visual similarity, or token reduction. If the comparison already renders on twos, use the actual 288 source-frame baseline rather than claiming savings from 576. The number of cuts and mandatory frames alters the count. Resolution and temporal fidelity are deliberately reduced for review only.

Validation: four isolated pure-Python schedule tests passed, and FFmpeg encoded and decoded a 96-frame synthetic sequence from 25 generated PNGs. Blender, private stage, audio mux and full production economics were not tested in that environment. Measure matched new-stage cold and warm runs, revisions, final-render cost, and creator-accepted quality independently. No paid APIs are invoked by this tool.
