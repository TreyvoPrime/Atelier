# DraftWire V2 — Structural Intelligence

Build on V1 without changing the beauty renderer or automatically moving any
objects. This version adds opt-in, explicit environmental relationships,
bounded route checks and repair triage. It uses the same evaluated geometry
snapshot and V1's source-stage SHA-256 guard. No GPU rendering, external
services or model tokens are required by the commands.

## Reproduce

Run in a reviewed checkout using the existing Blender Python environment.
Inventory a trusted stage with V1 first. Copy
benchmarks/draftwire-structure-example.json and replace every illustrative
object name, anchor and route with actual stage data. V1 rules and V2
structure are separate files.

    $stage = "build/letter/stage.blend"
    $hash = (Get-FileHash $stage -Algorithm SHA256).Hash.ToLower()
    .venv/Scripts/python -m production.draftwire_v2 $stage --expected $hash --out build/draftwire-v2-01 --frames 1 48 96 --structure build/my-structure.json

Optional --rules uses the existing V1 schema for allowed joins, exclusions,
contact probes and minimum clearances. Choose a new output directory. Use
actual stage frames; V1 limits and budgets remain in force.

## Structure format

* components: audited objects that must have a declared path to a root.
* roots: foundation/terrain objects treated as trusted endpoints of that
  logical graph, not independently certified foundations.
* connections: unique IDs, child and support names, respective object-local
  XYZ anchors and a positive world-unit tolerance (default .025). The
  evaluated object transforms map anchors to world space; nearest mesh
  distances validate that anchors are on their respective surfaces. Gaps
  produce an advisory alignment delta, not a transform operation. This
  supports vertical or lateral joins. Anchors do not follow skinned vertices.
* routes: unique ID, world XYZ foot-center polyline, explicitly named support
  geometry, actor half-width and height. Optionally set obstacles (otherwise
  all audited objects except supports and ignore), ignore, sample_step,
  max_gap, max_step, max_grade (rise/run), search. Route support raycasts
  sample the centerline only. All values in Blender world units.
* near_intersections: true by default. Adds bounded BVH contact candidates for
  planar, touching and nearly touching bounds outside V1's positive-volume
  broad phase. Intentional touches can be permitted in V1 allow_pairs.
* shots: explicit IDs, inclusive frame ranges, optional complete object
  dependency lists. Missing lists conservatively include that shot at the
  sampled frame. No inferred visibility or safe-to-skip guarantees.

Output: all V1 sketch/audit views, plus top-structure.svg with green observed
connections and routes without sampled issues, orange routes needing review
and red defect markers. structure-report.json records graph reachability,
sampled route support, continuous swept actor AABB-vs-obstacle-AABB
candidates, planar checks, named repair suggestions and candidate shot IDs.
repair-summary.json is a compact triage result. The top-level receipt records
the structural recipe and per-frame summaries. All results remain review-only.

## Validation and limits

Eight pure tests passed: graph reachability (including unrooted cycles),
broken links, sampling and budget, segment intersection, continuous swept
clearance, ground sample evaluation, dependency map and planar broad phase.
The Blender synthetic smoke test is authored, not executed in the remote
environment. Run separately in the local bpy environment:

    .venv/Scripts/python -m unittest discover -s tests -p "test_draftwire_v2.py" -v
    .venv/Scripts/python -m unittest discover -s tests -p "test_draftwire_v2_blender.py" -v

AABB clearance candidates are conservative, and supports/ignored meshes
are explicitly excluded from the obstacle sweep. Do not exclude overhead
geometry that should obstruct the actor. The route is not a generated navmesh,
does not prove continuous floor support, and does not predict dynamic actors.
BVH surface contacts do not establish penetration depth or enclosed volume.
Containment remains a V1 bounds candidate; no certified solid classifier.
No load-bearing calculation, hidden-line removal, automated repair, automatic
render scheduling, or speedup claim. View-layer and sampled-frame caveats
remain. A failed budget stops the review. A completed review is not a
production approval. Human review and existing production gates remain.
