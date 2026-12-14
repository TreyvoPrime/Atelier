# DraftWire V1 — structural review before beauty rendering

## Implementation brief

Build an opt-in, deterministic, CPU-first structural drawing and technical audit
of the existing evaluated Blender scene. Use white feature/silhouette lines on
black, top/elevation/camera views, and separate contact/collision/clearance
overlays. Respect authored joins, geometry budgets and source immutability.
No paid APIs, model calls, final render settings changes, automatic geometry
repair or claims of artistic approval. Use world-space evaluated mesh geometry
rather than bone locations or untransformed object bounds.

## Run locally

Use the existing Blender 4.5.3 Python environment from a reviewed checkout.
Choose a trusted local .blend file, never run unreviewed stage code, and use a
new output directory. The CLI disables loading UI and automatic scripts.

    $stage = "build/letter/stage.blend"
    $hash = (Get-FileHash $stage -Algorithm SHA256).Hash.ToLower()
    .venv/Scripts/python -m production.draftwire $stage --expected $hash --out build/draftwire-01 --frames 1 48 96

Use the actual stage frame numbers. Start without rules to inventory exact object
and instance names in each report; then copy/edit the example rule file and
repeat with --rules. All distances and tolerances are in Blender world units
(the scene's scale_length is recorded). Explicit contact anchors are local XYZ
on the named evaluated object transform; for animated deformation they are
not skinned vertices. Use bottom vertex sampling instead when appropriate.

    .venv/Scripts/python -m production.draftwire $stage --expected $hash --out build/draftwire-02 --frames 48 --rules build/my-rules.json

Each frame directory contains SVG sketch/audit pairs for top, elevation and
supported active camera, plus report.json; open SVGs in a browser. White lines
are geometry, red indicates floating contact or possible surface intersections,
yellow penetrating contact, orange unresolved contact/bounds/clearance
candidates, green sampled contact. Contact dots show sampled locations. Colors
on objects are severity summaries, not exact intersection contours. Use
--all-edges for topology inspection. Camera reporting is projected line
presence, not visibility through other geometry.

## Scope and qualification

The sweep skips non-positive-volume or sub-tolerance AABB overlaps; BVH
surface intersections are candidates, not proven physical penetration.
AABB-only candidates also include potential containment. An intentionally
interlocked pair may be declared in allow_pairs. Clearance lower bounds can
prove sufficient clearance but small bounds distances do not prove obstruction.
Support is a downward ray sample of declared support surfaces, not a structural
engineering check; automatic low vertices are observations, not complete
support or stance validation. Explicit support anchors are needed for hanging
or complex contacts (vertical probe only). X-ray lines include occluded edges;
not a hidden-line renderer. View-layer evaluated geometry/instances are used;
unsupported/excluded items are recorded. Geometry Nodes/particle and render
vs viewport modifier equivalence need separate qualification. Resource budget
violations stop the job instead of silently dropping geometry. Limit candidate
triangle products to avoid unbounded pair enumeration; skipped narrow phase
remains a bounds candidate. No inferred pass from an empty candidate list.

Six pure Python tests were executed on matching source. Native Blender smoke
test and private stage comparison are still required. Compare local review
duration and defect/rework count against beauty previews before claiming speed
savings. Next: verify against synthetic transformed and instanced geometry,
add occlusion/depth-aware views, containment and planar intersection checks,
sampled motion/clearance paths, and exact dependency-aware repair/rerender
suggestions. Preserve existing AUREL/Accelerator approval gates.
