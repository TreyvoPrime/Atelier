# Render Bridge V4 — assistant review contract

In the Atelier production conversation:

- **review** / **review latest render**: find the latest completed review bundle
  for the active project and scene under the private Google Drive Atelier folder.
  Read `review-manifest.json`, `validation.json`, and `render-report.json`. Verify
  listed files are present and match byte sizes and hashes where retrievable.
  Retrieve the original MP4 files if supported and inspect actual footage;
  inspect contact sheets as supplemental evidence. Distinguish verified media
  from reported metadata, and state if audio or motion cannot be evaluated.
  Critique the animation, staging, timing, cinematography, and regressions.
- **request** / **request latest videos**: return the latest ready bundle's
  actual video files or their private Drive references, contact sheets, and
  validation report. Never invent links or claim a file is attached if it is not.
- Specific project, scene, revision or shot names override the latest default.
  Use `created_utc` and the revision/mode in the manifest, not folder name sort.
  Compare only matching shots/ranges across revisions where possible.
- A `ready` manifest means the local handoff finished. Cloud files can arrive
  out of order; verify the artifacts before reviewing. If the newest bundle
  is incomplete, report that rather than silently substituting an old revision.
- If videos cannot be materialized, review the available contact sheets and
  explicitly limit conclusions. A still-image grid does not prove smooth motion,
  actual physical contact through time, dialogue sync, or sound quality.
- The source `.blend` SHA-256 identifies the actual local revision. Do not apply
  a patch for another base hash or assume that saving a new Blender file here
  creates byte-identical output on Windows. New geometry/rig structures may
  still require a fresh scene master. Never put private production assets in
  the public GitHub channel.

This convention is not an automatic ChatGPT trigger. The user asks for the
review or files, and the assistant retrieves them in that turn if accessible.
