"""SIACE Mathematical Roof Coverage, Floating Geometry Detector, Asset Acceptance Gate, Inspector & Repair (§5, §7, §9-12)."""
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from forge.blueprint import BuildingBlueprint, StructuralDependencyGraph
from forge.components import build_foundation, build_roof
from forge.footprints import generate_footprint
from forge.geometry_2d import (
    bvh_min_distance,
    evaluate_2d_polygon_coverage,
    point_in_polygon,
    verify_mesh_integrity,
)
from forge.validator import auto_repair
from geometry.importers import load_objects
from studio.inspector import inspect_stage


def _collect_meshes(root_collection):
    def walk(c):
        res = list(c.objects)
        for ch in c.children:
            res.extend(walk(ch))
        return res
    return [o for o in walk(root_collection) if o.type == "MESH"]


def _local_pts_from_obj(obj, origin_xy):
    ox, oy = float(origin_xy[0]), float(origin_xy[1])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world
    polys_2d = []
    min_z, max_z = float("inf"), float("-inf")
    for f in bm.faces:
        if f.material_index == 3:
            # Skip narrow chimney shafts in 2D roof plane projection check (chimney passes through roof)
            continue
        pts_w = [mw @ v.co for v in f.verts]
        zs = [p.z for p in pts_w]
        min_z = min(min_z, *zs)
        max_z = max(max_z, *zs)
        n_w = (mw.to_3x3() @ f.normal).normalized() if f.normal.length > 1e-6 else Vector((0, 0, 1))
        if abs(n_w.z) > 0.08 and len(pts_w) >= 3:
            polys_2d.append([(p.x - ox, p.y - oy) for p in pts_w])
    bm.free()
    return polys_2d, min_z, max_z


def validate_roof_coverage(
    roof_objs,
    blueprint_or_footprint,
    upper_wall_top_z,
    *,
    origin_xy=(0.0, 0.0),
    min_coverage_pct=98.5,
    ray_grid_res=9,
):
    """Verify mathematical 2D polygon roof union coverage + downward 3D raycasts + duplicate primary roof check (§5)."""
    if isinstance(blueprint_or_footprint, BuildingBlueprint):
        fp = blueprint_or_footprint.footprint
        outer_poly = blueprint_or_footprint.data["footprint"]["outer_polygon"]
        hole_poly = blueprint_or_footprint.data["footprint"].get("courtyard_hole")
        auth_sec = blueprint_or_footprint.data["roof"].get("authorized_secondary_roofs", 0)
    else:
        fp = blueprint_or_footprint
        outer_poly = fp["points"]
        hole_poly = fp.get("inner_hole")
        auth_sec = len(fp.get("wings", []))

    roofs = [o for o in roof_objs if o.type == "MESH" and not o.hide_render]
    if not roofs:
        return {
            "passed": False,
            "intended_area_m2": round(evaluate_2d_polygon_coverage([], outer_poly, [hole_poly] if hole_poly else ())["intended_area_m2"], 3),
            "covered_intended_area_m2": 0.0,
            "uncovered_area_m2": round(evaluate_2d_polygon_coverage([], outer_poly, [hole_poly] if hole_poly else ())["intended_area_m2"], 3),
            "coverage_pct": 0.0,
            "primary_roof_count": 0,
            "defects": [{"check": "missing_roof", "detail": "Zero roof meshes present."}],
        }

    primary_roofs = [o for o in roofs if o.get("atelier_roof_role", "primary") == "primary"]
    secondary_roofs = [o for o in roofs if o.get("atelier_roof_role") == "authorized_extension"]

    defects = []
    if len(primary_roofs) > 1:
        defects.append({
            "check": "duplicate_primary_roofs",
            "detail": f"Found {len(primary_roofs)} primary roof meshes ({[r.name for r in primary_roofs]}); expected 1.",
        })
    if len(secondary_roofs) > auth_sec:
        defects.append({
            "check": "unauthorized_secondary_roofs",
            "detail": f"Found {len(secondary_roofs)} secondary roofs but blueprint authorizes at most {auth_sec}.",
        })

    all_cov_polys = []
    roof_min_z = float("inf")
    roof_max_z = float("-inf")
    bvh_trees = []
    dg = bpy.context.evaluated_depsgraph_get()
    for r_obj in roofs:
        polys, mnz, mxz = _local_pts_from_obj(r_obj, origin_xy)
        all_cov_polys.extend(polys)
        roof_min_z = min(roof_min_z, mnz)
        roof_max_z = max(roof_max_z, mxz)
        bm = bmesh.new()
        bm.from_object(r_obj, dg)
        bm.transform(r_obj.matrix_world)
        bvh_trees.append(BVHTree.FromBMesh(bm))
        bm.free()

    holes = [hole_poly] if hole_poly is not None else ()
    cov_metrics = evaluate_2d_polygon_coverage(all_cov_polys, outer_poly, hole_polys=holes)

    if cov_metrics["coverage_pct"] < float(min_coverage_pct):
        defects.append({
            "check": "incomplete_roof_coverage",
            "detail": (
                f"Roof covers only {cov_metrics['coverage_pct']}% ({cov_metrics['covered_intended_area_m2']} / "
                f"{cov_metrics['intended_area_m2']} m^2); uncovered={cov_metrics['uncovered_area_m2']} m^2."
            ),
            "uncovered_samples": cov_metrics.get("uncovered_sample_points", []),
        })

    # Verify wall-to-roof Z attachment (not floating high in air, not collapsed below eaves)
    if roof_min_z > upper_wall_top_z + 0.14:
        defects.append({
            "check": "floating_roof",
            "detail": f"Roof bottom ({roof_min_z:.3f}m) floats above upper wall top ({upper_wall_top_z:.3f}m).",
        })
    if roof_max_z < upper_wall_top_z + 0.08:
        defects.append({
            "check": "collapsed_roof",
            "detail": f"Roof peak ({roof_max_z:.3f}m) sits at/below upper wall height ({upper_wall_top_z:.3f}m).",
        })

    # Supplement with vertical downward 3D raycasts verifying true physical roof closure & open courtyards
    ox, oy = float(origin_xy[0]), float(origin_xy[1])
    xs = [p[0] for p in outer_poly]
    ys = [p[1] for p in outer_poly]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    ray_total, ray_hits = 0, 0
    courtyard_occluded = 0

    for ix in range(1, ray_grid_res):
        for iy in range(1, ray_grid_res):
            lx = minx + (maxx - minx) * (ix / float(ray_grid_res))
            ly = miny + (maxy - miny) * (iy / float(ray_grid_res))
            if not point_in_polygon((lx, ly), outer_poly):
                continue
            # Inset slightly away from outer edges to avoid grazing numerical edge boundaries
            in_hole = hole_poly is not None and point_in_polygon((lx, ly), hole_poly)
            ray_origin = Vector((ox + lx, oy + ly, roof_max_z + 5.0))
            hit_any = False
            for bvh in bvh_trees:
                loc, _nrm, _idx, _dist = bvh.ray_cast(ray_origin, Vector((0.0, 0.0, -1.0)), 60.0)
                if loc is not None and loc.z >= upper_wall_top_z - 0.15:
                    hit_any = True
                    break
            if in_hole:
                if hit_any:
                    courtyard_occluded += 1
            else:
                ray_total += 1
                if hit_any:
                    ray_hits += 1

    ray_pct = round((ray_hits / max(1, ray_total)) * 100.0, 2)
    if ray_total > 0 and ray_pct < 95.0:
        defects.append({
            "check": "raycast_roof_gaps",
            "detail": f"Vertical roof raycast hit rate {ray_pct}% ({ray_hits}/{ray_total} interior rays).",
        })
    if courtyard_occluded > 0:
        defects.append({
            "check": "courtyard_roofed_over",
            "detail": f"Roof covers {courtyard_occluded} interior courtyard raycast sample(s) that must stay open sky.",
        })

    return {
        "passed": len(defects) == 0,
        "primary_roof_count": len(primary_roofs),
        "secondary_roof_count": len(secondary_roofs),
        "raycast_coverage_pct": ray_pct,
        "courtyard_occluded_samples": courtyard_occluded,
        **cov_metrics,
        "defects": defects,
    }


def detect_floating_components(all_objs, dependency_graph=None, *, terrain_contract=None):
    """Detect unsupported or physically disconnected components via BVHTree proximity & DAG (§7)."""
    meshes = [o for o in all_objs if o.type == "MESH" and not o.hide_render]
    dg = bpy.context.evaluated_depsgraph_get()
    by_name = {o.name: o for o in meshes}
    by_role = {}
    for o in meshes:
        r = str(o.get("atelier_forge_role") or o.get("atelier_modular_role") or "details")
        by_role.setdefault(r, []).append(o)

    def _bounds_z(o):
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        return (min(p.z for p in pts), max(p.z for p in pts)) if pts else (0.0, 0.0)

    floating = []
    # Check foundation ground anchor (multi-tier foundations like Terraced/Deck sit on lower pier/terrace)
    t_min_z = float(terrain_contract.get("min_z", 0.0)) if terrain_contract else 0.0
    f_objs = by_role.get("foundation", [])
    upper_f_tags = ("Upper", "Cap", "Deck")
    lower_f_objs = [o for o in f_objs if not any(t in o.name for t in upper_f_tags)] or f_objs
    for f_obj in f_objs:
        if f_obj in lower_f_objs:
            fz0, _ = _bounds_z(f_obj)
            if fz0 > t_min_z + 0.08:
                floating.append({
                    "object": f_obj.name,
                    "role": "foundation",
                    "gap_m": round(fz0 - t_min_z, 3),
                    "detail": f"Foundation bottom ({fz0:.2f}m) floats above terrain min ({t_min_z:.2f}m).",
                })
        else:
            min_d = min((bvh_min_distance(f_obj, s, depsgraph=dg) for s in lower_f_objs if s is not f_obj), default=0.0)
            if min_d > 0.14:
                floating.append({
                    "object": f_obj.name,
                    "role": "foundation",
                    "gap_m": round(min_d, 4),
                    "detail": f"Upper foundation '{f_obj.name}' disconnected from lower foundation ({min_d:.3f}m > 0.14m).",
                })

    # Verify structural support proximity for every non-foundation building mesh
    default_supports = {
        "floor_slab": ("foundation", "wall"),
        "wall": ("foundation", "floor_slab", "wall"),
        "interior_wall": ("floor_slab", "foundation"),
        "opening_assembly": ("wall",),
        "roof": ("wall", "floor_slab"),
        "stairs": ("floor_slab", "foundation", "wall"),
        "balcony": ("wall", "floor_slab"),
        "details": ("wall", "roof", "foundation"),
    }
    for obj in meshes:
        role = str(obj.get("atelier_forge_role") or obj.get("atelier_modular_role") or "details")
        if role == "foundation":
            continue
        node = dependency_graph.nodes.get(obj.name) if isinstance(dependency_graph, StructuralDependencyGraph) else None
        sup_objs = []
        if node and node.get("supporting_ids"):
            for sid in node["supporting_ids"]:
                if sid in by_name:
                    sup_objs.append(by_name[sid])
                elif sid in by_role:
                    sup_objs.extend(by_role[sid])
        else:
            for sr in default_supports.get(role, ("wall", "foundation")):
                sup_objs.extend(by_role.get(sr, []))

        sup_objs = [s for s in sup_objs if s is not obj]
        if not sup_objs:
            floating.append({"object": obj.name, "role": role, "gap_m": None, "detail": f"No supporting structure exists for {obj.name}."})
            continue

        min_dist = min(bvh_min_distance(obj, s, depsgraph=dg) for s in sup_objs)
        tol = float(node.get("contact_tolerance_m", 0.16)) if node else 0.18
        # Columns & architectural exterior details seated near portico/eaves can bridge wall-to-roof up to 0.25m
        if role in ("details", "stairs"):
            tol = max(tol, 0.28)
        if min_dist > tol:
            floating.append({
                "object": obj.name,
                "role": role,
                "gap_m": round(min_dist, 4),
                "detail": f"{obj.name} ({role}) is disconnected from support structures (min BVH gap={min_dist:.3f}m > {tol:.2f}m).",
            })

    return {"valid": len(floating) == 0, "floating_count": len(floating), "floating": floating}


def classify_architectural_asset(source_path, visual_dna=None):
    """Evaluate and classify an imported external building or module under SIACE Acceptance Standards (§10)."""
    src = Path(source_path).resolve()
    if not src.is_file():
        return {"path": str(src), "classification": "Rejected asset", "reason": "File not found"}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = load_objects(src)
    meshes = [o for o in objs if o.type == "MESH" and len(o.data.polygons) > 0]
    if not meshes:
        return {"path": str(src), "classification": "Rejected asset", "reason": "No mesh geometry"}

    integrity = [verify_mesh_integrity(m, expected_closed_solid=False, require_uvs=False) for m in meshes]
    total_faces = sum(r["faces"] for r in integrity)
    has_bad = any(not r["valid"] and "Invalid zero/negative scale" in str(r["issues"]) for r in integrity)
    missing_uvs = sum(1 for m in meshes if not m.data.uv_layers)
    missing_mats = sum(1 for m in meshes if not m.data.materials or any(x is None for x in m.data.materials))

    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = bmax - bmin
    name_low = src.stem.lower()

    is_decorative = any(k in name_low for k in ("statue", "lamp", "lantern", "sign", "ornament", "gargoyle", "bench", "pot", "crest", "banner"))
    is_module = any(k in name_low for k in ("wall", "door", "window", "pillar", "column", "arch", "beam", "roof", "balcony", "stair", "tile"))

    if has_bad or total_faces < 4:
        cls = "Rejected asset"
    elif missing_uvs == len(meshes) or missing_mats == len(meshes):
        cls = "Repairable asset" if total_faces >= 12 else "Rejected asset"
    elif is_decorative and max(size) <= 4.5:
        cls = "Approved decorative component"
    elif is_module and len(meshes) <= 4 and size.x * size.y < 85.0:
        cls = "Approved structural module"
    elif size.z >= 2.4 and size.x >= 3.0 and size.y >= 3.0:
        cls = "Approved complete building" if len(meshes) >= 2 else "Reference-only asset"
    else:
        cls = "Approved decorative component"

    return {
        "path": str(src),
        "classification": cls,
        "mesh_count": len(meshes),
        "total_faces": total_faces,
        "dimensions": [round(size.x, 3), round(size.y, 3), round(size.z, 3)],
        "missing_uvs": missing_uvs,
        "missing_materials": missing_mats,
        "prefer_native_shell": cls in ("Reference-only asset", "Approved decorative component"),
    }


def inspect_building_siace(
    blueprint,
    root_collection,
    *,
    dependency_graph=None,
    terrain_contract=None,
    rendered_paths=(),
    quality="production",
):
    """Mandatory objective SIACE Building Inspector quality gate (§11)."""
    bp = blueprint if isinstance(blueprint, BuildingBlueprint) else BuildingBlueprint(blueprint)
    blocking = []
    warnings = []

    try:
        bp.validate()
    except Exception as exc:
        blocking.append({"check": "blueprint_validation", "detail": str(exc)})

    meshes = _collect_meshes(root_collection)
    if not meshes:
        blocking.append({"check": "missing_geometry", "detail": "Compiled building collection contains zero meshes."})
        return {"passed": False, "blocking_defects": blocking, "warnings": warnings}

    origin_xy = tuple(bp.data["local_coordinate_system"]["origin"][:2])
    # 1. Per-role mesh integrity checks
    mesh_reports = []
    for m_obj in meshes:
        role = str(m_obj.get("atelier_forge_role") or "component")
        expect_closed = role in ("foundation", "floor_slab") and quality in ("production", "cinematic")
        rep = verify_mesh_integrity(m_obj, expected_closed_solid=expect_closed, require_uvs=True)
        mesh_reports.append(rep)
        if not rep["valid"]:
            blocking.append({"check": "mesh_integrity", "object": m_obj.name, "detail": rep["issues"]})
        if rep["warnings"]:
            warnings.extend([{"check": "mesh_warning", "object": m_obj.name, "detail": w} for w in rep["warnings"]])

    # 2. Mathematical Roof Coverage & Duplicate Primary Roof Check
    roof_objs = [o for o in meshes if o.get("atelier_forge_role") == "roof" or o.get("atelier_modular_role") == "roof"]
    roof_report = validate_roof_coverage(
        roof_objs,
        bp,
        bp.data["upper_wall_top_z"],
        origin_xy=origin_xy,
    )
    if not roof_report["passed"]:
        blocking.extend(roof_report["defects"])

    # 3. Structural Dependency Semantics & Floating Component BVH Detection
    sem_report = dependency_graph.validate_semantics() if isinstance(dependency_graph, StructuralDependencyGraph) else {"valid": True, "issues": []}
    if not sem_report["valid"]:
        for iss in sem_report["issues"]:
            blocking.append({"check": "dependency_semantics", "detail": iss})

    float_report = detect_floating_components(meshes, dependency_graph=dependency_graph, terrain_contract=terrain_contract or bp.data["terrain_relationship"])
    if not float_report["valid"]:
        blocking.extend([{"check": "floating_component", **fl} for fl in float_report["floating"]])

    # 4. Accessible Doors & Wall Perimeter Continuity
    wall_objs = [o for o in meshes if o.get("atelier_forge_role") == "wall"]
    if not wall_objs:
        blocking.append({"check": "missing_walls", "detail": "No exterior wall geometry built."})

    # 5. Optional Rendered Visual Checks
    if rendered_paths:
        vis = inspect_stage(bpy.context.scene, rendered_paths=rendered_paths, quality=quality)
        blocking.extend(vis["blocking_defects"])
        warnings.extend(vis["warnings"])

    return {
        "passed": len(blocking) == 0,
        "blueprint_digest": bp.digest(),
        "roof_coverage": roof_report,
        "floating_check": float_report,
        "dependency_semantics": sem_report,
        "mesh_count": len(meshes),
        "blocking_defects": blocking,
        "warnings": warnings,
    }


def repair_building_siace(
    blueprint,
    root_collection,
    materials,
    *,
    dependency_graph=None,
    terrain_contract=None,
    quality="production",
    max_retries=2,
    allow_simple_fallback=False,
):
    """Targeted bounded subsystem repair without hiding or approving broken geometry (§12)."""
    bp = blueprint if isinstance(blueprint, BuildingBlueprint) else BuildingBlueprint(blueprint)
    fp = bp.footprint
    t_info = terrain_contract or bp.data["terrain_relationship"]
    repair_log = []

    report = inspect_building_siace(bp, root_collection, dependency_graph=dependency_graph, terrain_contract=t_info, quality=quality)
    attempts = 0
    while not report["passed"] and attempts < int(max_retries):
        attempts += 1
        fixed = False
        checks = {d.get("check") for d in report["blocking_defects"]}

        # Subsystem 1: Duplicate or missing/gapped roofs -> remove invalid roofs and regenerate deterministically from footprint
        if checks & {"missing_roof", "duplicate_primary_roofs", "incomplete_roof_coverage", "floating_roof", "collapsed_roof", "raycast_roof_gaps", "courtyard_roofed_over"}:
            roof_col = next((c for c in root_collection.children if "Roof" in c.name), root_collection)
            for obj in list(_collect_meshes(root_collection)):
                if obj.get("atelier_forge_role") == "roof" or obj.get("atelier_modular_role") == "roof":
                    bpy.data.objects.remove(obj, do_unlink=True)
            new_roofs, _ = build_roof(bp.spec, fp, materials, roof_col, bp.data["upper_wall_top_z"], quality=quality)
            ox, oy = bp.data["local_coordinate_system"]["origin"][:2]
            for nr in new_roofs:
                if ox != 0.0 or oy != 0.0:
                    nr.location.x += float(ox)
                    nr.location.y += float(oy)
                if isinstance(dependency_graph, StructuralDependencyGraph):
                    dependency_graph.register(nr.name, "roof", supporting_ids=["wall"])
            bpy.context.view_layer.update()
            repair_log.append(f"Attempt {attempts}: Reconstructed roof subsystem deterministically from blueprint footprint.")
            fixed = True

        # Subsystem 2: Floating foundation -> reconstruct from terrain contract
        if "floating_component" in checks and any(d.get("role") == "foundation" for d in report["blocking_defects"]):
            f_col = next((c for c in root_collection.children if "Foundation" in c.name), root_collection)
            for obj in list(_collect_meshes(root_collection)):
                if obj.get("atelier_forge_role") == "foundation":
                    bpy.data.objects.remove(obj, do_unlink=True)
            new_found, _ = build_foundation(bp.spec, fp, materials, f_col, terrain_info=t_info, quality=quality)
            ox, oy = bp.data["local_coordinate_system"]["origin"][:2]
            for nf in new_found:
                if ox != 0.0 or oy != 0.0:
                    nf.location.x += float(ox)
                    nf.location.y += float(oy)
                if isinstance(dependency_graph, StructuralDependencyGraph):
                    dependency_graph.register(nf.name, "foundation", supporting_ids=["terrain"])
            bpy.context.view_layer.update()
            repair_log.append(f"Attempt {attempts}: Rebuilt foundation grounded to terrain contract (min_z={t_info.get('min_z')}).")
            fixed = True

        # Subsystem 3: General transform/normal/floating detail cleanup
        res = auto_repair(root_collection, terrain_contract=t_info)
        if res["repaired_count"] > 0:
            repair_log.extend(f"Attempt {attempts}: {r}" for r in res["repairs"])
            fixed = True

        # Fall back on stray unrepairable floating decorative nodes ONLY cleanly by removing detached props or clamping
        for d in list(report["blocking_defects"]):
            if d.get("check") == "floating_component" and d.get("role") in ("details", "stairs", "balcony"):
                obj_bad = bpy.data.objects.get(d.get("object", ""))
                if obj_bad is not None:
                    bpy.data.objects.remove(obj_bad, do_unlink=True)
                    repair_log.append(f"Attempt {attempts}: Removed unattached floating {d['role']} '{d.get('object')}'.")
                    fixed = True

        if not fixed:
            break
        report = inspect_building_siace(bp, root_collection, dependency_graph=dependency_graph, terrain_contract=t_info, quality=quality)

    if not report["passed"] and allow_simple_fallback and fp["kind"] not in ("rectangular", "square"):
        # Explicit director-permitted downgrade to guaranteed rectangular gable structure
        simple_spec = bp.spec.clone({"architecture": {"footprint": "rectangular", "roof_type": "gable", "balconies": []}})
        simple_bp = BuildingBlueprint(simple_spec, visual_dna=bp.visual_dna, terrain_info=t_info)
        repair_log.append("Fallback permitted: downgraded failing complex silhouette to rectangular gable blueprint.")
        return {"repaired": False, "fallback_blueprint": simple_bp, "attempts": attempts, "repairs": repair_log, "report": report}

    return {
        "repaired": report["passed"],
        "attempts": attempts,
        "repairs": repair_log,
        "report": report,
    }
