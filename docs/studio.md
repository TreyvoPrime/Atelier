# Local reference production

Use the existing Atelier environment from [setup](runbook.md). The three characters have already been ingested on this machine. For a fresh copy, put Kordian_All_References.zip, Syren.zip and Astera.zip in Downloads and run intake once per character. The duplicate Kordian front in the smaller archive was excluded. Preserve productions/roses/library with private backups.

```powershell
.venv/Scripts/python -m studio hardware
.venv/Scripts/python -m studio intake --character kordian
.venv/Scripts/python -m studio intake --character syren
.venv/Scripts/python -m studio intake --character astera
.venv/Scripts/python -m studio.review
.venv/Scripts/python -m studio checkout --character kordian --out build/edit.json
.venv/Scripts/python -m studio save --character kordian --file build/edit.json
.venv/Scripts/python -m studio.jobs productions/roses/guides.json
.venv/Scripts/python -m studio inspect
```

Open productions/roses/library/review.html locally. Select any image to inspect its original. Edit spec.design and uncertainty notes in a checkout. Add described fields to spec.locks only with creator approval. A later change to a locked field requires explicit authorization and the save flag --unlock followed by field names. Checkout accepts --revision N. To restore earlier design values, copy them into a fresh checkout and save as a new revision.

The job prints an ID. Inspect build/jobs/ID/state.json and execution.log. Cancel from a second terminal with `.venv/Scripts/python -m studio.jobs --cancel ID`. Use a new job to retry. Supported actions are guides with character ID, inspect for the registered sample, and render with a nested scene recipe and preview or final quality. Use trusted local files only.

Open guides.blend and switch to camera view. Each named orthographic camera shows the corresponding reference as a viewport background. Keep the guide and model separate. Align an authored mesh to the ground and crown, check the opposing profiles, then render transparent PNGs from the matching cameras. The background guides do not render. Compare the result using the following command.

```powershell
.venv/Scripts/python -m studio compare --character kordian --view front --file build/front.png --out build/front-review
```

Open index.html in the resulting directory for opacity, overlay and mask differences. The pixel count is a diagnostic, never a likeness score. Record manual judgments before approving any feature.
