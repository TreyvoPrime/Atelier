# Local Blender review bridge

The bridge is an explicit, one-shot review process for an approved Git revision.
It does not install a service, listen on a port, poll GitHub, execute incoming
requests automatically, or upload results. Run it on a separate detached
worktree, not an approved production checkout. The operator must inspect and
approve the specific revision first. Executing code from a checkout still gives
it the local account's permissions; environment filtering is not sandboxing.
Never run an unreviewed branch or use a self-hosted runner for untrusted PRs.

The bridge calls two fixed unittest discovery jobs: six pure timing tests and
a Blender smoke test that constructs a synthetic humanoid armature and flat
floor from scratch. The smoke test evaluates 121 frames and saves root and
ankle coordinates, checks the existing contact solver's tracking tolerance and
checks total travel. No private assets are loaded and no external generation
services are called. It is not a deformation, visual playback, or artistic
quality test. Blender failures are evidence, not approval.

Use the original Atelier virtual environment's Python executable from a
detached checkout:

```powershell
& "$HOME\Atelier\.venv\Scripts\python.exe" -m production.remote_review --revision (git rev-parse HEAD) --output "$HOME\Atelier-review-results\first-run"
```

Choose a new output directory each time. The result bundle contains report.json,
the two test logs, and motion-metrics.json if produced. Inspect it for local
paths before manually sharing review.zip in the chat. A failure still creates
a review bundle. No automatic upload or modification of the original
installation. This first version has not been run on Blender by the author.
