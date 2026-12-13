"""Non-destructive model loading, geometry/rig inspection, and semantic mesh classification."""
import hashlib
import json
from math import isfinite
from pathlib import Path
import shutil

import bpy
import bmesh
from mathutils import Vector

from studio.character_importer import _strip_meshy_helpers


ANATOMY_TYPES = (
    "humanoid",
    "quadruped",
    "bird",
    "winged_creature",
    "reptile",
    "multi_legged",
    "unsupported",
)

SEMANTIC_REGIONS = (
    "head",
    "face",
    "neck",
    "torso",
    "shoulder_l",
    "shoulder_r",
    "upper_arm_l",
    "upper_arm_r",
    "forearm_l",
    "forearm_r",
    "hand_l",
    "hand_r",
    "pelvis",
    "thigh_l",
    "thigh_r",
    "shin_l",
    "shin_r",
    "foot_l",
    "foot_r",
    "hair",
    "long_hair",
    "shirt_jacket",
    "coat_tails",
    "skirt_dress",
    "cape_cloak",
    "belt_strap",
    "boots",
    "gloves",
    "ribbon",
    "accessory",
    "wing_l",
    "wing_r",
    "tail",
)


def _sha256_file(path):
    p = Path(path)
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def load_model_non_destructive(
    filepath,
    *,
    collection=None,
    derivative_dir=None,
    clear_scene=False,
    strip_helpers=True,
):
    """Load GLB/glTF/FBX/Blend non-destructively into a working derivative context (§2)."""
    src = Path(filepath).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source model not found: {src}")
    ext = src.suffix.lower()
    if ext not in (".glb", ".gltf", ".fbx", ".blend"):
        raise ValueError(f"Unsupported model extension '{ext}' for {src}")

    if clear_scene:
        bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    col = collection or scene.collection
    before = set(bpy.data.objects)

    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(src))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(src))
    elif ext == ".blend":
        with bpy.data.libraries.load(str(src), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        for o in data_to.objects:
            if o is not None:
                col.objects.link(o)

    imported = list(set(bpy.data.objects) - before)
    if strip_helpers:
        imported = _strip_meshy_helpers(imported)

    for obj in imported:
        if obj.name not in col.objects:
            for c in list(obj.users_collection):
                c.objects.unlink(obj)
            col.objects.link(obj)
        obj["atelier_source_path"] = str(src)

    armature = next((o for o in imported if o.type == "ARMATURE"), None)
    meshes = [o for o in imported if o.type == "MESH"]
    clips = []
    if armature and armature.animation_data:
        if armature.animation_data.action:
            clips.append(armature.animation_data.action.name)
        for trk in armature.animation_data.nla_tracks:
            for st in trk.strips:
                if st.action and st.action.name not in clips:
                    clips.append(st.action.name)

    deriv_path = None
    if derivative_dir is not None:
        ddir = Path(derivative_dir).resolve()
        ddir.mkdir(parents=True, exist_ok=True)
        deriv_path = ddir / f"{src.stem}_rigforge_work.blend"
        # Never touch original source; copy metadata manifest beside working file
        meta_path = ddir / f"{src.stem}_source_ref.json"
        meta_path.write_text(
            json.dumps({"source": str(src), "sha256": _sha256_file(src), "clips": clips}, indent=2),
            encoding="utf-8",
        )

    return {
        "source_path": str(src),
        "source_sha256": _sha256_file(src),
        "derivative_work_path": str(deriv_path) if deriv_path else None,
        "imported_objects": imported,
        "armature": armature,
        "meshes": meshes,
        "clips": clips,
    }


def _classify_anatomy(armature, meshes, height_m, width_x, depth_y):
    """Classify skeleton/mesh into humanoid, quadruped, bird, winged_creature, reptile, or unsupported."""
    bone_names = [b.name.lower() for b in armature.data.bones] if armature else []
    btxt = " ".join(bone_names)
    if any(k in btxt for k in ("wing", "feather", "beak", "talon")):
        return "winged_creature" if any(k in btxt for k in ("horn", "dragon", "hand", "arm")) else "bird"
    if any(k in btxt for k in ("frontleg", "hindleg", "hoof", "paw", "muzzle", "quadruped", "mane", "withers")):
        return "quadruped"
    if any(k in btxt for k in ("spider", "leg_05", "leg_06", "tentacle")):
        return "multi_legged"

    # Geometric aspect heuristic for unrigged meshes or generic Mixamo/Meshy names
    if armature:
        has_arms = any(k in btxt for k in ("arm", "shoulder", "clavicle", "hand"))
        has_legs = any(k in btxt for k in ("thigh", "calf", "shin", "foot", "leg"))
        has_tail = any("tail" in b for b in bone_names)
        if has_tail and not has_arms and depth_y > height_m * 0.9:
            return "quadruped"
        if has_arms and has_legs:
            return "humanoid"

    if depth_y > max(0.01, height_m) * 1.15 and width_x < depth_y * 0.9:
        return "quadruped"
    if width_x > max(0.01, height_m) * 1.65 and height_m < width_x * 0.75:
        return "bird"
    if height_m >= 0.35 and (height_m >= max(width_x, depth_y) * 0.55):
        return "humanoid"
    if not meshes or not any(len(m.data.vertices) >= 12 for m in meshes):
        return "unsupported"
    return "humanoid"


def inspect_model(armature=None, meshes=None, *, objects=None, anatomy_hint=None):
    """Inspect geometry topology, skeleton, skin weights, morphs, materials, and rigging readiness (§3)."""
    if objects is not None:
        armature = armature or next((o for o in objects if o.type == "ARMATURE"), None)
        meshes = meshes or [o for o in objects if o.type == "MESH"]
    meshes = list(meshes or [o for o in bpy.context.scene.objects if o.type == "MESH"])
    if armature is None and meshes:
        armature = next((m.find_armature() for m in meshes if m.find_armature()), None)

    total_verts = 0
    total_faces = 0
    connected_components = 0
    duplicate_verts = 0
    non_finite_verts = 0
    zero_area_faces = 0
    flipped_normal_suspects = 0
    unweighted_verts = 0
    over_4_influences = 0
    material_names = []
    shape_keys = []
    mesh_summaries = []
    all_pts = []

    bpy.context.view_layer.update()

    for mobj in meshes:
        if mobj.type != "MESH" or not mobj.data:
            continue
        me = mobj.data
        nv = len(me.vertices)
        nf = len(me.polygons)
        total_verts += nv
        total_faces += nf

        for c in mobj.bound_box:
            wp = mobj.matrix_world @ Vector(c)
            all_pts.append(wp)

        for mat in me.materials:
            if mat and mat.name not in material_names:
                material_names.append(mat.name)

        if me.shape_keys and me.shape_keys.key_blocks:
            for kb in me.shape_keys.key_blocks:
                if kb.name != "Basis" and kb.name not in shape_keys:
                    shape_keys.append(kb.name)

        # Quick skin weight audit on existing armature modifier
        has_arm_mod = any(mod.type == "ARMATURE" and mod.object is not None for mod in mobj.modifiers)
        m_unweighted = 0
        m_over4 = 0
        for v in me.vertices:
            if not (isfinite(v.co.x) and isfinite(v.co.y) and isfinite(v.co.z)):
                non_finite_verts += 1
            if has_arm_mod or len(mobj.vertex_groups) > 0:
                nz = [g for g in v.groups if g.weight > 1e-4]
                if not nz:
                    m_unweighted += 1
                elif len(nz) > 4:
                    m_over4 += 1
        unweighted_verts += m_unweighted
        over_4_influences += m_over4

        # Topology check using bmesh (non-destructive copy)
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        # Count connected components via BFS
        visited = set()
        comps = 0
        for bv in bm.verts:
            if bv.index in visited:
                continue
            comps += 1
            stack = [bv]
            visited.add(bv.index)
            while stack:
                cur = stack.pop()
                for e in cur.link_edges:
                    other = e.other_vert(cur)
                    if other.index not in visited:
                        visited.add(other.index)
                        stack.append(other)
        connected_components += comps

        # Duplicate spatial vertices probe (exact rounded hash for speed)
        seen_coords = set()
        m_dups = 0
        for bv in bm.verts:
            key = (round(bv.co.x, 5), round(bv.co.y, 5), round(bv.co.z, 5))
            if key in seen_coords:
                m_dups += 1
            else:
                seen_coords.add(key)
        duplicate_verts += m_dups

        # Zero-area faces & inward normals
        center = (sum((bv.co for bv in bm.verts), Vector((0, 0, 0))) / max(1, len(bm.verts)))
        for f in bm.faces:
            area = f.calc_area()
            if area < 1e-9:
                zero_area_faces += 1
            elif nf > 12 and f.normal.dot(f.calc_center_median() - center) < -0.5:
                flipped_normal_suspects += 1
        bm.free()

        mesh_summaries.append({
            "name": mobj.name,
            "vertices": nv,
            "faces": nf,
            "components": comps,
            "materials": [m.name for m in mobj.data.materials if m],
            "vertex_groups": len(mobj.vertex_groups),
            "shape_keys": [kb.name for kb in me.shape_keys.key_blocks] if me.shape_keys else [],
            "unweighted_vertices": m_unweighted,
            "over_4_influences": m_over4,
        })

    if all_pts:
        min_x = min(p.x for p in all_pts)
        max_x = max(p.x for p in all_pts)
        min_y = min(p.y for p in all_pts)
        max_y = max(p.y for p in all_pts)
        min_z = min(p.z for p in all_pts)
        max_z = max(p.z for p in all_pts)
        dims = (max_x - min_x, max_y - min_y, max_z - min_z)
    else:
        min_z = 0.0
        dims = (0.0, 0.0, 0.0)

    anatomy = anatomy_hint if anatomy_hint in ANATOMY_TYPES else _classify_anatomy(armature, meshes, dims[2], dims[0], dims[1])
    bone_count = len(armature.data.bones) if armature else 0

    warnings = []
    actions = []
    if total_verts == 0:
        actions.append("manual_review")
        warnings.append("No geometry vertices found in asset.")
    if non_finite_verts > 0:
        actions.append("topology_repair")
        warnings.append(f"{non_finite_verts} non-finite vertex coordinates.")
    if dims[2] > 25.0 or (0.0 < dims[2] < 0.08):
        actions.append("normalize_scale")
        warnings.append(f"Unusual asset height {dims[2]:.3f}m; scale normalization advised.")
    if abs(min_z) > 0.03:
        actions.append("ground_alignment")
        warnings.append(f"Model base is offset at Z={min_z:.3f}m instead of 0.0m.")
    if armature is None:
        actions.append("generate_new_rig")
    else:
        actions.append("repair_existing_rig")
        if unweighted_verts > 0:
            actions.append("weight_repair")
            warnings.append(f"{unweighted_verts} unweighted vertices detected.")
        if over_4_influences > 0:
            actions.append("prune_influences")
            warnings.append(f"{over_4_influences} vertices exceed 4-bone glTF limit.")
    if len(shape_keys) == 0:
        actions.append("setup_facial_rig")
    if duplicate_verts > max(50, int(total_verts * 0.15)):
        warnings.append(f"High duplicate vertex count ({duplicate_verts}); merge/clean recommended.")
    if not actions:
        actions.append("ready")

    # Detect existing Blender/Meshy environment capability
    try:
        has_rigify = hasattr(bpy.ops, "pose") and hasattr(bpy.ops.pose, "rigify_generate")
    except Exception:
        has_rigify = False

    return {
        "anatomy": anatomy,
        "mesh_count": len(mesh_summaries),
        "total_vertices": total_verts,
        "total_faces": total_faces,
        "connected_components": connected_components,
        "duplicate_vertices": duplicate_verts,
        "non_finite_vertices": non_finite_verts,
        "zero_area_faces": zero_area_faces,
        "dimensions_m": [round(v, 4) for v in dims],
        "ground_offset_z": round(min_z, 4),
        "has_armature": armature is not None,
        "armature_name": armature.name if armature else None,
        "bone_count": bone_count,
        "material_count": len(material_names),
        "materials": material_names,
        "shape_key_count": len(shape_keys),
        "shape_keys": shape_keys,
        "unweighted_vertices": unweighted_verts,
        "over_4_influences": over_4_influences,
        "blender_backend": {"version": ".".join(str(x) for x in bpy.app.version), "rigify_available": has_rigify},
        "recommended_actions": list(dict.fromkeys(actions)),
        "warnings": warnings,
        "meshes": mesh_summaries,
    }


def _region_from_material(mat_name):
    low = (mat_name or "").lower()
    mapping = (
        ("hair", "hair"),
        ("bang", "hair"),
        ("ponytail", "long_hair"),
        ("coat", "coat_tails"),
        ("skirt", "skirt_dress"),
        ("dress", "skirt_dress"),
        ("cape", "cape_cloak"),
        ("cloak", "cape_cloak"),
        ("mantle", "cape_cloak"),
        ("boot", "boots"),
        ("shoe", "boots"),
        ("glove", "gloves"),
        ("belt", "belt_strap"),
        ("strap", "belt_strap"),
        ("ribbon", "ribbon"),
        ("pouch", "accessory"),
        ("bag", "accessory"),
        ("jewel", "accessory"),
        ("brooch", "accessory"),
        ("eye", "face"),
        ("face", "face"),
        ("skin_head", "head"),
        ("head", "head"),
        ("shirt", "shirt_jacket"),
        ("jacket", "shirt_jacket"),
    )
    for kw, reg in mapping:
        if kw in low:
            return reg
    return None


def classify_mesh_regions(
    meshes,
    armature=None,
    *,
    anatomy="humanoid",
    region_overrides=None,
):
    """Semantically classify mesh vertices into anatomical, garment, hair, and accessory regions (§4)."""
    meshes = list(meshes or [])
    overrides = dict(region_overrides or {})
    pts = [m.matrix_world @ Vector(c) for m in meshes if m.type == "MESH" for c in m.bound_box]
    if not pts:
        return {"by_mesh": {}, "region_counts": {}, "uncertain_vertices": 0}

    min_z = min(p.z for p in pts)
    max_z = max(p.z for p in pts)
    h = max(0.01, max_z - min_z)
    cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
    cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))

    # Derive key landmarks from armature if present
    shoulder_z = min_z + h * 0.80
    pelvis_z = min_z + h * 0.50
    head_z = min_z + h * 0.86
    arm_span_x = h * 0.22
    if armature:
        for b in armature.data.bones:
            bl = b.name.lower()
            wz = (armature.matrix_world @ b.head_local).z
            wx = abs((armature.matrix_world @ b.head_local).x - cx)
            if "head" in bl:
                head_z = wz
            elif any(k in bl for k in ("pelvis", "hips")) or bl in ("spine", "spine.001"):
                pelvis_z = wz
            elif "upper_arm" in bl or "upperarm" in bl:
                shoulder_z = wz
                arm_span_x = max(0.14 * h, wx)

    by_mesh = {}
    region_counts = {}
    uncertain = 0

    for mobj in meshes:
        if mobj.type != "MESH" or not mobj.data:
            continue
        me = mobj.data
        mats = list(me.materials)
        vert_regions = {}
        mesh_override = overrides.get(mobj.name)

        # Build fast face->material lookup per vertex
        vert_mat = {}
        for poly in me.polygons:
            if poly.material_index < len(mats) and mats[poly.material_index]:
                mname = mats[poly.material_index].name
                for vi in poly.vertices:
                    vert_mat.setdefault(vi, mname)

        for v in me.vertices:
            if mesh_override in SEMANTIC_REGIONS:
                reg = mesh_override
            else:
                mat_reg = _region_from_material(vert_mat.get(v.index, ""))
                wp = mobj.matrix_world @ v.co
                nz = (wp.z - min_z) / h
                dx = wp.x - cx
                dy = wp.y - cy
                side = "l" if dx >= 0 else "r"

                if anatomy == "quadruped":
                    if wp.z > min_z + h * 0.68 and dy < -h * 0.22:
                        reg = "head"
                    elif dy > h * 0.42:
                        reg = "tail"
                    elif nz < 0.42:
                        reg = f"thigh_{side}" if dy > 0 else f"upper_arm_{side}"
                    else:
                        reg = "torso"
                elif anatomy in ("bird", "winged_creature"):
                    if abs(dx) > h * 0.28:
                        reg = f"wing_{side}"
                    elif nz > 0.72:
                        reg = "head"
                    elif dy > h * 0.28:
                        reg = "tail"
                    else:
                        reg = "torso"
                elif mat_reg:
                    # Refine hair vs long_hair using height
                    if mat_reg == "hair" and wp.z < head_z - 0.04:
                        reg = "long_hair"
                    else:
                        reg = mat_reg
                else:
                    # Spatial anatomical + outer-garment classification for merged Meshy characters
                    if wp.z >= head_z + 0.02:
                        # Back/top crown likely hair vs face in front
                        reg = "hair" if dy > 0.03 else ("face" if dy < -0.05 else "head")
                    elif wp.z >= shoulder_z + 0.01:
                        reg = "neck" if abs(dx) < h * 0.08 else (f"shoulder_{side}")
                    elif wp.z >= pelvis_z:
                        if abs(dx) > arm_span_x + 0.10 * h:
                            reg = f"hand_{side}" if abs(dx) > arm_span_x + 0.28 * h else (f"forearm_{side}" if abs(dx) > arm_span_x + 0.18 * h else f"upper_arm_{side}")
                        elif dy > h * 0.10:
                            reg = "cape_cloak"
                        else:
                            reg = "torso"
                    else:
                        # Below pelvis: distinguish skirt/coat tails from inner legs when close to centerline & flared/rear
                        if nz < 0.14:
                            reg = f"foot_{side}"
                        elif abs(dx) < h * 0.045 or (dy > h * 0.08 and nz > 0.22):
                            reg = "coat_tails" if dy > h * 0.05 else "skirt_dress"
                        elif nz < 0.30:
                            reg = f"shin_{side}"
                        else:
                            reg = f"thigh_{side}"

                # Override with exact existing bone group hints for garment/hair/accessory
                if v.groups and mobj.vertex_groups:
                    top_g = max(v.groups, key=lambda g: g.weight)
                    gname = mobj.vertex_groups[top_g.group].name.lower()
                    if any(k in gname for k in ("coat", "tail_cloth")):
                        reg = "coat_tails"
                    elif "skirt" in gname or "dress" in gname:
                        reg = "skirt_dress"
                    elif "cape" in gname or "cloak" in gname:
                        reg = "cape_cloak"
                    elif "hair" in gname:
                        reg = "long_hair" if wp.z < head_z else "hair"

                if reg == "torso" and nz > 0.92:
                    uncertain += 1

            vert_regions[v.index] = reg
            region_counts[reg] = region_counts.get(reg, 0) + 1

        by_mesh[mobj.name] = vert_regions

    return {
        "by_mesh": by_mesh,
        "region_counts": dict(sorted(region_counts.items())),
        "uncertain_vertices": uncertain,
        "landmarks": {
            "min_z": round(min_z, 4),
            "max_z": round(max_z, 4),
            "height_m": round(h, 4),
            "pelvis_z": round(pelvis_z, 4),
            "shoulder_z": round(shoulder_z, 4),
            "head_z": round(head_z, 4),
        },
    }
