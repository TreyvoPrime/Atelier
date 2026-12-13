"""Architectural Quality Inspector and safe automatic repair."""
import bpy
import bmesh
from mathutils import Vector

from forge.styles import validate_grammar
from studio.inspector import inspect_stage


def _world_z_bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return None
    return min(p.z for p in pts), max(p.z for p in pts)


def validate_building(spec, root_collection, terrain_contract=None, rendered_paths=(), quality="production"):
    """Run geometry, architectural consistency, grammar, and visual quality validation."""
    blocking_defects = []
    warnings = []

    grammar = validate_grammar(spec)
    if not grammar["valid"]:
        for issue in grammar["issues"]:
            blocking_defects.append({"check": "grammar", "detail": issue})
    for w in grammar["warnings"]:
        warnings.append({"check": "grammar", "detail": w})

    # Collect all objects recursively under root_collection
    def walk(col):
        objs = list(col.objects)
        for child in col.children:
            objs.extend(walk(child))
        return objs

    objs = walk(root_collection)
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        blocking_defects.append({"check": "missing_geometry", "detail": "Building collection contains no mesh objects."})
        return {"passed": False, "blocking_defects": blocking_defects, "warnings": warnings}

    total_verts = 0
    total_faces = 0
    non_manifold_objs = []
    degenerate_face_objs = []
    bad_transform_objs = []
    broken_mat_objs = []

    for obj in meshes:
        if any(s <= 0.0 for s in obj.scale):
            bad_transform_objs.append(obj.name)
        mesh = obj.data
        if not mesh.materials or any(m is None for m in mesh.materials):
            broken_mat_objs.append(obj.name)
        total_verts += len(mesh.vertices)
        total_faces += len(mesh.polygons)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        non_mani = sum(1 for e in bm.edges if not e.is_manifold)
        degen = sum(1 for f in bm.faces if f.calc_area() < 1e-6)
        bm.free()

        role = obj.get("atelier_forge_role", "")
        if non_mani > 0 and role in ("wall", "foundation", "floor_slab"):
            non_manifold_objs.append({"object": obj.name, "non_manifold_edges": non_mani})
        if degen > 0:
            degenerate_face_objs.append({"object": obj.name, "degenerate_faces": degen})

    if bad_transform_objs:
        blocking_defects.append({"check": "invalid_transforms", "detail": f"Negative or zero scale on: {bad_transform_objs}"})
    if broken_mat_objs:
        blocking_defects.append({"check": "missing_materials", "detail": f"Empty material slots on: {broken_mat_objs}"})
    if non_manifold_objs:
        warnings.append({"check": "non_manifold_geometry", "detail": f"Non-manifold structural edges: {non_manifold_objs[:4]}"})
    if degenerate_face_objs:
        warnings.append({"check": "degenerate_faces", "detail": f"Zero-area faces found on: {degenerate_face_objs[:4]}"})

    # Architectural consistency: Foundation-to-terrain & Roof-to-wall alignment
    found_objs = [o for o in meshes if o.get("atelier_forge_role") == "foundation"]
    wall_objs = [o for o in meshes if o.get("atelier_forge_role") == "wall"]
    roof_objs = [o for o in meshes if o.get("atelier_forge_role") == "roof"]

    found_z = _world_z_bounds(found_objs)
    wall_z = _world_z_bounds(wall_objs)
    roof_z = _world_z_bounds(roof_objs)

    if found_z is None:
        blocking_defects.append({"check": "missing_foundation", "detail": "No foundation geometry generated."})
    elif terrain_contract is not None:
        if found_z[0] > terrain_contract["min_z"] + 0.05:
            blocking_defects.append({
                "check": "floating_foundation",
                "detail": f"Foundation bottom ({found_z[0]:.2f}m) sits above lowest terrain sample ({terrain_contract['min_z']:.2f}m).",
            })

    if wall_z is None:
        blocking_defects.append({"check": "missing_walls", "detail": "No wall geometry generated."})
    elif found_z is not None and wall_z[0] > found_z[1] + 0.05:
        blocking_defects.append({
            "check": "disconnected_walls",
            "detail": f"Wall base ({wall_z[0]:.2f}m) floats above foundation top ({found_z[1]:.2f}m).",
        })

    if roof_z is None:
        blocking_defects.append({"check": "missing_roof", "detail": "No roof geometry generated."})
    elif wall_z is not None and roof_z[0] > wall_z[1] + 0.15:
        blocking_defects.append({
            "check": "floating_roof",
            "detail": f"Roof base ({roof_z[0]:.2f}m) floats above wall top ({wall_z[1]:.2f}m).",
        })

    visual_report = None
    if rendered_paths:
        visual_report = inspect_stage(bpy.context.scene, rendered_paths, quality=quality)
        for bd in visual_report["blocking_defects"]:
            blocking_defects.append(bd)
        for vw in visual_report["warnings"]:
            warnings.append(vw)

    return {
        "passed": len(blocking_defects) == 0,
        "classification": "geometric_and_architectural_validation",
        "metrics": {
            "objects": len(meshes),
            "vertices": total_verts,
            "faces": total_faces,
            "foundation_z": [round(found_z[0], 3), round(found_z[1], 3)] if found_z else None,
            "wall_z": [round(wall_z[0], 3), round(wall_z[1], 3)] if wall_z else None,
            "roof_z": [round(roof_z[0], 3), round(roof_z[1], 3)] if roof_z else None,
        },
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "visual_inspection": visual_report,
    }


def auto_repair(root_collection, terrain_contract=None):
    """Safely repair degenerate faces, inverted normals, negative transforms, and slight foundation drift."""
    repairs = []

    def walk(col):
        objs = list(col.objects)
        for child in col.children:
            objs.extend(walk(child))
        return objs

    for obj in walk(root_collection):
        if obj.type != "MESH":
            continue
        if any(s < 0 for s in obj.scale):
            obj.scale = tuple(abs(s) if abs(s) > 1e-4 else 1.0 for s in obj.scale)
            repairs.append(f"Normalized negative scale on {obj.name}")

        bm = bmesh.new()
        bm.from_mesh(obj.data)
        degen = [f for f in bm.faces if f.calc_area() < 1e-6]
        if degen:
            bmesh.ops.delete(bm, geom=degen, context="FACES")
            repairs.append(f"Removed {len(degen)} degenerate face(s) on {obj.name}")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()

        if obj.get("atelier_forge_role") == "foundation" and terrain_contract is not None:
            if any(tag in obj.name for tag in ("Upper", "Cap", "Deck")):
                continue
            pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            min_z = min(p.z for p in pts)
            target_min = terrain_contract["min_z"] - 0.1
            if min_z > target_min + 0.02:
                delta = min_z - target_min
                obj.location.z -= delta
                repairs.append(f"Seated {obj.name} down {delta:.3f}m onto terrain")

    return {"repaired_count": len(repairs), "repairs": repairs}
