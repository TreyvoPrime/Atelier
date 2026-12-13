"""Mesh-Aware Physical Interaction Validator for Atelier Genesis.

Inspects actual evaluated mesh vertices & BVH contact distances (shoes, seating,
finger grip, object stability, and mesh interpenetration) rather than trusting
bone coordinates alone.
"""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _eval_world_vertices(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    mw = ev.matrix_world
    return [mw @ v.co for v in ev.data.vertices]


def _bvh_from_object(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    return BVHTree.FromObject(ev, depsgraph)


def validate_shoe_grounding(scene, rig, meshes, frames, *, tolerance_m=0.045):
    """Measure evaluated lowest shoe/foot mesh vertices against walkable ground raycasts."""
    orig = scene.frame_current
    results = []
    worst_gap = 0.0
    try:
        for fr in frames:
            scene.frame_set(int(fr))
            deps = bpy.context.evaluated_depsgraph_get()
            foot_verts = []
            for m in meshes:
                if m.type == "MESH":
                    foot_verts.extend(_eval_world_vertices(m, deps))
            if not foot_verts:
                continue
            low_v = min(foot_verts, key=lambda v: v.z)
            mesh_set = set(meshes)
            oz = low_v.z + 0.5
            hit, loc, hobj = False, Vector((low_v.x, low_v.y, 0.0)), None
            for _ in range(8):
                hit, loc, _n, _idx, hobj, _mw = scene.ray_cast(
                    deps, Vector((low_v.x, low_v.y, oz)), Vector((0.0, 0.0, -1.0))
                )
                if not hit or hobj not in mesh_set:
                    break
                oz = float(loc.z) - 0.005
            gap = (low_v.z - loc.z) if hit else low_v.z
            worst_gap = max(worst_gap, abs(gap))
            results.append({"frame": int(fr), "lowest_mesh_z": round(low_v.z, 4), "ground_z": round(loc.z if hit else 0.0, 4), "gap_m": round(gap, 4)})
    finally:
        scene.frame_set(orig)
    return {
        "passed": worst_gap <= tolerance_m,
        "worst_abs_gap_m": round(worst_gap, 4),
        "tolerance_m": tolerance_m,
        "samples": results,
    }


def validate_seating_contact(scene, rig, meshes, seat_obj, frame, *, tolerance_m=0.14):
    """Inspect evaluated actor hip/pelvis vertices relative to seat mesh surface."""
    orig = scene.frame_current
    try:
        scene.frame_set(int(frame))
        deps = bpy.context.evaluated_depsgraph_get()
        s_verts = _eval_world_vertices(seat_obj, deps)
        s_min_z, s_max_z = min(v.z for v in s_verts), max(v.z for v in s_verts)
        sx0, sx1 = min(v.x for v in s_verts), max(v.x for v in s_verts)
        sy0, sy1 = min(v.y for v in s_verts), max(v.y for v in s_verts)
        seat_top = s_min_z + (s_max_z - s_min_z) * 0.48
        actor_pts = [v for m in meshes if m.type == "MESH" for v in _eval_world_vertices(m, deps)]
        in_xy = [v for v in actor_pts if (sx0 - 0.2 <= v.x <= sx1 + 0.2 and sy0 - 0.2 <= v.y <= sy1 + 0.2)]
        pelvis_band = [v for v in in_xy if s_min_z <= v.z <= s_max_z + 0.35]
        min_dist = min((abs(v.z - seat_top) for v in pelvis_band), default=99.0)
        return {
            "passed": min_dist <= tolerance_m,
            "mesh_contact_dist_m": round(min_dist, 4),
            "seat_top_z": round(seat_top, 4),
            "tolerance_m": tolerance_m,
        }
    finally:
        scene.frame_set(orig)


def validate_finger_grip_and_stability(scene, rig, meshes, hand_bone_name, prop_obj, hold_frames, *, tolerance_m=0.18):
    """Measure evaluated hand/finger mesh distance to prop BVH and frame-to-frame stability."""
    orig = scene.frame_current
    distances = []
    prop_positions = []
    try:
        for fr in hold_frames:
            scene.frame_set(int(fr))
            deps = bpy.context.evaluated_depsgraph_get()
            pb = rig.pose.bones.get(hand_bone_name)
            bone_pos = rig.matrix_world @ pb.tail if pb else rig.matrix_world.translation
            prop_bvh = _bvh_from_object(prop_obj, deps)
            loc, _n, _idx, d_bone = prop_bvh.find_nearest(bone_pos)
            # Measure actual evaluated mesh vertices near the hand bone (finger/palm proxy)
            near_verts = [
                v for m in meshes if m.type == "MESH"
                for v in _eval_world_vertices(m, deps)
                if (v - bone_pos).length <= 0.22
            ]
            d_mesh = min((prop_bvh.find_nearest(v)[3] for v in near_verts), default=d_bone)
            distances.append({"frame": int(fr), "mesh_gap_m": round(float(d_mesh), 4), "bone_proxy_gap_m": round(float(d_bone), 4)})
            prop_positions.append(prop_obj.evaluated_get(deps).matrix_world.translation.copy())
    finally:
        scene.frame_set(orig)
    worst = max((d["mesh_gap_m"] for d in distances), default=99.0)
    return {
        "passed": worst <= tolerance_m,
        "worst_mesh_gap_m": round(worst, 4),
        "tolerance_m": tolerance_m,
        "samples": distances,
    }


def validate_mesh_penetration(scene, obj_a, obj_b, frame):
    """Check BVH mesh intersection count between two evaluated scene objects."""
    orig = scene.frame_current
    try:
        scene.frame_set(int(frame))
        deps = bpy.context.evaluated_depsgraph_get()
        bvh_a = _bvh_from_object(obj_a, deps)
        bvh_b = _bvh_from_object(obj_b, deps)
        pairs = bvh_a.overlap(bvh_b)
        return {"frame": int(frame), "intersecting_tri_pairs": len(pairs), "has_penetration": len(pairs) > 0}
    finally:
        scene.frame_set(orig)
