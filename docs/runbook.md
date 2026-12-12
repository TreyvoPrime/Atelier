# Reproduce the study

Use 64-bit CPython 3.11 on Windows with a GPU/driver supported by Blender 4.5 EEVEE. Run from the repository root. The Python wheel includes the renderer and importers. A separate Blender executable is unnecessary for this workflow.

```powershell
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pip check
.venv/Scripts/python -m unittest discover -s tests -v
.venv/Scripts/python -m production.lab hero
.venv/Scripts/python -m production.lab suite
.venv/Scripts/python -m production.lab hero --final
```

If Python 3.11 is already the default, use `python` in place of `py -3.11`. On Linux the environment interpreter is `.venv/bin/python`; this release was verified on Windows. First import downloads the immutable CC0 reference and checks its SHA-256. Further runs use .cache/assets. To seed an offline machine, copy the verified .cache/assets folder to that checkout. Check requirements against the exact working environment in docs/windows-lock.txt.

Inspect benchmarks/hero-preview.png at 480 × 300 before the 1280 × 800 final. The suite replaces benchmarks/contact-sheet.png with seven 320 × 320 cases for each of two variants. Edit benchmarks/scenes.json to choose a different character or style. For a single alternate study, run `python -m production.lab profile --variant two-tone` with the environment interpreter. The seven benchmark columns include the same three-quarter daylight framing twice as a shared control for camera and lighting comparisons.

## Register and stage an asset

Copy the character manifest, assign a persistent ID, and record creator, source URL, revision, license, terms URL, commercial rights, redistribution rights, attribution and SHA-256. Use `Get-FileHash -Algorithm SHA256` and lowercase the digest. For a local production asset add `local_file` relative to the repository root. List external .bin, .mtl and texture files in `sidecars` as filename-to-SHA-256 mappings relative to the source file. Pack native libraries before transfer. The remote benchmark adapter accepts self-contained binary glTF/legacy VRM. Prefer a local manifest for other formats.

```powershell
.venv/Scripts/python -m production.import_asset assets/characters/hair-study.json build/character.blend
```

Staging supports VRM, FBX, glTF, GLB, OBJ and .blend. OBJ is a static mesh interchange format. Character rendering requires exactly one bound armature, the declared head bone and material slots suitable for Principled base-color/alpha conversion. Set material-role globs in matching order, front angle in degrees, optional pose rotations and an optional expression preset. Native complex shader graphs need authored conversion. VRM secondary physics, constraints and expression material binds are outside this adapter's scope. Staging a static prop only needs the source/rights fields. Provider credentials and paid APIs are unnecessary.

## Configure a shot

Camera records contain azimuth offset in degrees, projection, vertical frame height in character heights, horizontal lens shift and aim height above the feet. Material and light colors use scene-linear RGB. Plate colors use display-space hex. Set one or two ordered thresholds in (0,1), choose shadow/midtone/lit colors, then tune facial light bias, extent and eye-light floor. Light directions are relative to asset front. Edit preview/final size and samples in the scene spec.

## Assemble external frames

Install a local FFmpeg build with libx264 if `ffmpeg -version` fails. The tested Gyan 9.0.2 executable is on PATH. On Windows, `winget install --id Gyan.FFmpeg -e` installs the system tool. The still benchmark does not require it.

```powershell
.venv/Scripts/python -m production.assemble build/frame-%04d.png build/review.mp4 --fps 24
```

The output must be a new file. Review with ffprobe and a local player. No episode or animation sequence is supplied.
