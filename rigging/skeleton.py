"""Standardized humanoid & creature skeletons, semantic skin weighting, garments, hair, and secondary motion."""
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from rigging.inspection import classify_mesh_regions


GARMENT_CLASSES = (
    "rigidly_attached",
    "anatomically_fitted",
    "partially_flexible",
    "freely_hanging",
    "independently_simulated",
)

RIG_TIERS = ("preview", "standard", "cinematic")


def _add_bone(arm_data, name, head, tail, *, parent=None, deform=True, roll=0.0, collection=None):
    eb = arm_data.edit_bones.new(name)
    eb.head = Vector(head)
    t = Vector(tail)
    if (t - eb.head).length < 1e-4:
        t = eb.head + Vector((0.0, 0.0, 0.05))
    eb.tail = t
    eb.roll = float(roll)
    eb.use_deform = bool(deform)
    if parent is not None:
        eb.parent = parent
    if collection is not None:
        collection.assign(eb)
    return eb


def _ensure_bone_collection(arm_data, col_name):
    col = arm_data.collections.get(col_name)
    if col is None:
        col = arm_data.collections.new(col_name)
    return col


def _set_rot_limit(pose_bone, min_deg=(-120, -45, -45), max_deg=(120, 45, 45)):
    con = pose_bone.constraints.new("LIMIT_ROTATION")
    con.owner_space = "LOCAL"
    con.use_limit_x = True
    con.use_limit_y = True
    con.use_limit_z = True
    con.min_x, con.min_y, con.min_z = [radians(a) for a in min_deg]
    con.max_x, con.max_y, con.max_z = [radians(a) for a in max_deg]
    con.use_transform_limit = True
    return con


def generate_humanoid_skeleton(
    meshes=None,
    *,
    name="AtelierHumanoidRig",
    height_m=1.70,
    tier="standard",
    collection=None,
    location=(0.0, 0.0, 0.0),
):
    """Build a standardized humanoid deform + control rig with IK poles, limits, fingers, and twist helpers (§5)."""
    scene = bpy.context.scene
    col = collection or scene.collection
    meshes = list(meshes or [])

    min_z = 0.0
    cx = 0.0
    cy = 0.0
    span_x = 0.0
    if meshes:
        pts = [m.matrix_world @ Vector(c) for m in meshes if m.type == "MESH" for c in m.bound_box]
        if pts:
            min_z = min(p.z for p in pts)
            max_z = max(p.z for p in pts)
            height_m = max(0.35, max_z - min_z)
            cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
            cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
            span_x = max(p.x for p in pts) - min(p.x for p in pts)

    h = float(height_m)
    arm_span = max(h * 0.42, span_x * 0.46) if span_x > h * 0.55 else h * 0.42
    hip_x = h * 0.072

    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = Vector((cx, cy, min_z)) if meshes else Vector(location)

    def_col = _ensure_bone_collection(arm_data, "Deform")
    ctrl_col = _ensure_bone_collection(arm_data, "Control")

    prev_active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    root = _add_bone(arm_data, "root", (0, 0, 0), (0, -0.25 * h, 0), deform=False, collection=ctrl_col)
    pelvis = _add_bone(arm_data, "pelvis", (0, 0, 0.52 * h), (0, 0, 0.59 * h), parent=root, collection=def_col)
    sp1 = _add_bone(arm_data, "spine.001", (0, 0, 0.59 * h), (0, 0, 0.67 * h), parent=pelvis, collection=def_col)
    sp2 = _add_bone(arm_data, "spine.002", (0, 0, 0.67 * h), (0, 0, 0.75 * h), parent=sp1, collection=def_col)
    chest = _add_bone(arm_data, "chest", (0, 0, 0.75 * h), (0, 0, 0.83 * h), parent=sp2, collection=def_col)
    neck = _add_bone(arm_data, "neck", (0, 0, 0.83 * h), (0, 0, 0.88 * h), parent=chest, collection=def_col)
    head = _add_bone(arm_data, "head", (0, 0, 0.88 * h), (0, 0, 1.00 * h), parent=neck, collection=def_col)
    _add_bone(arm_data, "jaw", (0, -0.025 * h, 0.905 * h), (0, -0.065 * h, 0.892 * h), parent=head, collection=def_col)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        _add_bone(arm_data, f"eye.{side}", (sx * 0.022 * h, -0.055 * h, 0.945 * h), (sx * 0.022 * h, -0.085 * h, 0.945 * h), parent=head, collection=def_col)

        # Arm chain + twist corrective helpers
        sh_x = sx * 0.095 * h
        up_x = sx * max(0.115 * h, arm_span * 0.28)
        el_x = sx * max(0.24 * h, arm_span * 0.60)
        wr_x = sx * max(0.36 * h, arm_span * 0.92)
        ha_x = wr_x + sx * 0.06 * h
        sh_z = 0.81 * h

        clav = _add_bone(arm_data, f"clavicle.{side}", (sx * 0.02 * h, 0, 0.80 * h), (up_x, 0, sh_z), parent=chest, collection=def_col)
        uarm = _add_bone(arm_data, f"upper_arm.{side}", (up_x, 0, sh_z), (el_x, 0.01 * h, sh_z - 0.015 * h), parent=clav, collection=def_col)
        farm = _add_bone(arm_data, f"forearm.{side}", (el_x, 0.01 * h, sh_z - 0.015 * h), (wr_x, 0, sh_z - 0.02 * h), parent=uarm, collection=def_col)
        hand = _add_bone(arm_data, f"hand.{side}", (wr_x, 0, sh_z - 0.02 * h), (ha_x, 0, sh_z - 0.02 * h), parent=farm, collection=def_col)

        if tier in ("standard", "cinematic"):
            _add_bone(arm_data, f"upper_arm_twist.{side}", (0.5 * (up_x + el_x), 0.005 * h, sh_z - 0.008 * h), (el_x, 0.01 * h, sh_z - 0.015 * h), parent=uarm, collection=def_col)
            _add_bone(arm_data, f"forearm_twist.{side}", (0.5 * (el_x + wr_x), 0.005 * h, sh_z - 0.018 * h), (wr_x, 0, sh_z - 0.02 * h), parent=farm, collection=def_col)

        # Fingers (in standard & cinematic tiers)
        if tier in ("standard", "cinematic"):
            finger_offsets = (("thumb", -0.025, 0.01), ("index", -0.014, 0.03), ("middle", 0.0, 0.032), ("ring", 0.013, 0.03), ("pinky", 0.025, 0.026))
            for f_name, fy, flen in finger_offsets:
                fx0 = ha_x - sx * (0.02 * h if f_name == "thumb" else 0.0)
                fpar = hand
                for seg in range(1, 4):
                    s_len = flen * h * (0.42 if seg == 1 else 0.30)
                    fb = _add_bone(
                        arm_data,
                        f"finger_{f_name}.0{seg}.{side}",
                        (fx0 + sx * (seg - 1) * s_len, fy * h, sh_z - 0.02 * h),
                        (fx0 + sx * seg * s_len, fy * h, sh_z - 0.022 * h),
                        parent=fpar,
                        collection=def_col,
                    )
                    fpar = fb

        # Leg chain + thigh twist
        thigh = _add_bone(arm_data, f"thigh.{side}", (sx * hip_x, 0, 0.51 * h), (sx * hip_x, -0.01 * h, 0.27 * h), parent=pelvis, collection=def_col)
        shin = _add_bone(arm_data, f"shin.{side}", (sx * hip_x, -0.01 * h, 0.27 * h), (sx * hip_x, 0.01 * h, 0.055 * h), parent=thigh, collection=def_col)
        foot = _add_bone(arm_data, f"foot.{side}", (sx * hip_x, 0.01 * h, 0.055 * h), (sx * hip_x, -0.08 * h, 0.01 * h), parent=shin, collection=def_col)
        _add_bone(arm_data, f"toe.{side}", (sx * hip_x, -0.08 * h, 0.01 * h), (sx * hip_x, -0.13 * h, 0.005 * h), parent=foot, collection=def_col)
        if tier in ("standard", "cinematic"):
            _add_bone(arm_data, f"thigh_twist.{side}", (sx * hip_x, -0.005 * h, 0.39 * h), (sx * hip_x, -0.01 * h, 0.27 * h), parent=thigh, collection=def_col)

        # Control IK + Pole targets (non-deforming)
        _add_bone(arm_data, f"ik_hand.{side}", (wr_x, 0, sh_z - 0.02 * h), (ha_x, 0, sh_z - 0.02 * h), parent=root, deform=False, collection=ctrl_col)
        _add_bone(arm_data, f"pole_elbow.{side}", (el_x, 0.22 * h, sh_z - 0.015 * h), (el_x, 0.28 * h, sh_z - 0.015 * h), parent=root, deform=False, collection=ctrl_col)
        _add_bone(arm_data, f"ik_foot.{side}", (sx * hip_x, 0.01 * h, 0.055 * h), (sx * hip_x, -0.08 * h, 0.01 * h), parent=root, deform=False, collection=ctrl_col)
        _add_bone(arm_data, f"pole_knee.{side}", (sx * hip_x, -0.26 * h, 0.27 * h), (sx * hip_x, -0.32 * h, 0.27 * h), parent=root, deform=False, collection=ctrl_col)

    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        bn = pb.name.lower()
        if "shin." in bn:
            _set_rot_limit(pb, min_deg=(-5, -15, -15), max_deg=(145, 15, 15))
        elif "forearm." in bn:
            _set_rot_limit(pb, min_deg=(-145, -15, -15), max_deg=(10, 15, 15))
        elif "spine" in bn or bn == "chest":
            _set_rot_limit(pb, min_deg=(-35, -30, -35), max_deg=(45, 30, 35))
        elif "neck" in bn or bn == "head":
            _set_rot_limit(pb, min_deg=(-45, -35, -65), max_deg=(45, 35, 65))

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = prev_active
    arm_obj["atelier_anatomy"] = "humanoid"
    arm_obj["atelier_rig_tier"] = tier
    arm_obj["atelier_rig_standard"] = "rigging_forge_2.0"
    return arm_obj


def generate_creature_skeleton(
    anatomy_type,
    meshes=None,
    *,
    name=None,
    scale_m=1.2,
    collection=None,
    location=(0.0, 0.0, 0.0),
):
    """Generate species-appropriate skeletons for quadruped, bird, winged_creature, reptile, or multi_legged (§21-23)."""
    if anatomy_type not in ("quadruped", "bird", "winged_creature", "reptile", "multi_legged"):
        return {"supported": False, "armature": None, "reason": f"Unsupported creature anatomy '{anatomy_type}'; manual review required."}

    scene = bpy.context.scene
    col = collection or scene.collection
    meshes = list(meshes or [])
    s = float(scale_m)
    min_z = 0.0
    cx = 0.0
    cy = 0.0
    if meshes:
        pts = [m.matrix_world @ Vector(c) for m in meshes if m.type == "MESH" for c in m.bound_box]
        if pts:
            min_z = min(p.z for p in pts)
            max_z = max(p.z for p in pts)
            s = max(0.3, max(max_z - min_z, max(p.y for p in pts) - min(p.y for p in pts)))
            cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
            cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))

    arm_name = name or f"AtelierCreature_{anatomy_type}"
    arm_data = bpy.data.armatures.new(arm_name)
    arm_obj = bpy.data.objects.new(arm_name, arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = Vector((cx, cy, min_z)) if meshes else Vector(location)
    def_col = _ensure_bone_collection(arm_data, "Deform")

    prev_active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    root = _add_bone(arm_data, "root", (0, 0, 0), (0, -0.3 * s, 0), deform=False, collection=def_col)

    if anatomy_type == "quadruped":
        bh = 0.58 * s
        pelvis = _add_bone(arm_data, "pelvis", (0, 0.35 * s, bh), (0, 0.20 * s, bh), parent=root, collection=def_col)
        sp1 = _add_bone(arm_data, "spine.001", (0, 0.20 * s, bh), (0, 0.0, bh + 0.02 * s), parent=pelvis, collection=def_col)
        sp2 = _add_bone(arm_data, "spine.002", (0, 0.0, bh + 0.02 * s), (0, -0.22 * s, bh + 0.05 * s), parent=sp1, collection=def_col)
        chest = _add_bone(arm_data, "chest", (0, -0.22 * s, bh + 0.05 * s), (0, -0.38 * s, bh + 0.08 * s), parent=sp2, collection=def_col)
        neck = _add_bone(arm_data, "neck", (0, -0.38 * s, bh + 0.08 * s), (0, -0.52 * s, bh + 0.26 * s), parent=chest, collection=def_col)
        head = _add_bone(arm_data, "head", (0, -0.52 * s, bh + 0.26 * s), (0, -0.72 * s, bh + 0.24 * s), parent=neck, collection=def_col)
        _add_bone(arm_data, "jaw", (0, -0.56 * s, bh + 0.21 * s), (0, -0.70 * s, bh + 0.19 * s), parent=head, collection=def_col)
        tpar = pelvis
        for ti in range(1, 5):
            tb = _add_bone(arm_data, f"tail.0{ti}", (0, (0.35 + (ti - 1) * 0.11) * s, bh), (0, (0.35 + ti * 0.11) * s, bh - 0.05 * ti * s), parent=tpar, collection=def_col)
            tpar = tb
        for side, sx in (("L", 1.0), ("R", -1.0)):
            _add_bone(arm_data, f"ear.{side}", (sx * 0.05 * s, -0.54 * s, bh + 0.31 * s), (sx * 0.07 * s, -0.52 * s, bh + 0.40 * s), parent=head, collection=def_col)
            scap = _add_bone(arm_data, f"scapula.{side}", (sx * 0.12 * s, -0.34 * s, bh + 0.05 * s), (sx * 0.14 * s, -0.34 * s, bh - 0.14 * s), parent=chest, collection=def_col)
            fore_u = _add_bone(arm_data, f"fore_upper.{side}", (sx * 0.14 * s, -0.34 * s, bh - 0.14 * s), (sx * 0.14 * s, -0.32 * s, bh - 0.36 * s), parent=scap, collection=def_col)
            _add_bone(arm_data, f"fore_paw.{side}", (sx * 0.14 * s, -0.32 * s, bh - 0.36 * s), (sx * 0.14 * s, -0.38 * s, 0.02 * s), parent=fore_u, collection=def_col)
            hind_u = _add_bone(arm_data, f"hind_thigh.{side}", (sx * 0.13 * s, 0.34 * s, bh), (sx * 0.13 * s, 0.36 * s, bh - 0.24 * s), parent=pelvis, collection=def_col)
            hind_l = _add_bone(arm_data, f"hind_hock.{side}", (sx * 0.13 * s, 0.36 * s, bh - 0.24 * s), (sx * 0.13 * s, 0.38 * s, 0.16 * s), parent=hind_u, collection=def_col)
            _add_bone(arm_data, f"hind_paw.{side}", (sx * 0.13 * s, 0.38 * s, 0.16 * s), (sx * 0.13 * s, 0.31 * s, 0.02 * s), parent=hind_l, collection=def_col)

    elif anatomy_type in ("bird", "winged_creature"):
        bh = 0.48 * s
        pelvis = _add_bone(arm_data, "pelvis", (0, 0.16 * s, bh), (0, 0.04 * s, bh + 0.04 * s), parent=root, collection=def_col)
        chest = _add_bone(arm_data, "chest", (0, 0.04 * s, bh + 0.04 * s), (0, -0.18 * s, bh + 0.12 * s), parent=pelvis, collection=def_col)
        neck = _add_bone(arm_data, "neck", (0, -0.18 * s, bh + 0.12 * s), (0, -0.26 * s, bh + 0.28 * s), parent=chest, collection=def_col)
        head = _add_bone(arm_data, "head", (0, -0.26 * s, bh + 0.28 * s), (0, -0.38 * s, bh + 0.30 * s), parent=neck, collection=def_col)
        _add_bone(arm_data, "beak", (0, -0.38 * s, bh + 0.30 * s), (0, -0.46 * s, bh + 0.28 * s), parent=head, collection=def_col)
        for tname, tx in (("tail_fan.L", 0.08 * s), ("tail_fan.C", 0.0), ("tail_fan.R", -0.08 * s)):
            _add_bone(arm_data, tname, (0, 0.16 * s, bh), (tx, 0.48 * s, bh - 0.04 * s), parent=pelvis, collection=def_col)
        for side, sx in (("L", 1.0), ("R", -1.0)):
            w1 = _add_bone(arm_data, f"wing_humerus.{side}", (sx * 0.09 * s, -0.10 * s, bh + 0.10 * s), (sx * 0.32 * s, -0.04 * s, bh + 0.12 * s), parent=chest, collection=def_col)
            w2 = _add_bone(arm_data, f"wing_radius.{side}", (sx * 0.32 * s, -0.04 * s, bh + 0.12 * s), (sx * 0.58 * s, 0.04 * s, bh + 0.14 * s), parent=w1, collection=def_col)
            w3 = _add_bone(arm_data, f"wing_hand.{side}", (sx * 0.58 * s, 0.04 * s, bh + 0.14 * s), (sx * 0.85 * s, 0.14 * s, bh + 0.14 * s), parent=w2, collection=def_col)
            _add_bone(arm_data, f"wing_primary_feathers.{side}", (sx * 0.58 * s, 0.04 * s, bh + 0.14 * s), (sx * 0.88 * s, 0.34 * s, bh + 0.08 * s), parent=w3, collection=def_col)
            _add_bone(arm_data, f"wing_secondary_feathers.{side}", (sx * 0.32 * s, -0.04 * s, bh + 0.12 * s), (sx * 0.42 * s, 0.26 * s, bh + 0.06 * s), parent=w2, collection=def_col)
            leg = _add_bone(arm_data, f"leg.{side}", (sx * 0.07 * s, 0.06 * s, bh), (sx * 0.07 * s, 0.02 * s, 0.12 * s), parent=pelvis, collection=def_col)
            _add_bone(arm_data, f"talon.{side}", (sx * 0.07 * s, 0.02 * s, 0.12 * s), (sx * 0.07 * s, -0.06 * s, 0.01 * s), parent=leg, collection=def_col)

    else:
        # Reptile or multi_legged general segmented spine + splayed limbs
        n_legs = 6 if anatomy_type == "multi_legged" else 4
        spine_prev = root
        for i in range(1, 5):
            sb = _add_bone(arm_data, f"spine.0{i}", (0, (0.3 - i * 0.15) * s, 0.22 * s), (0, (0.3 - (i + 1) * 0.15) * s, 0.22 * s), parent=spine_prev, collection=def_col)
            spine_prev = sb
        _add_bone(arm_data, "head", (0, -0.45 * s, 0.22 * s), (0, -0.65 * s, 0.24 * s), parent=spine_prev, collection=def_col)
        for li in range(n_legs // 2):
            ly = (0.12 - li * 0.22) * s
            for side, sx in (("L", 1.0), ("R", -1.0)):
                lu = _add_bone(arm_data, f"limb_{li}_upper.{side}", (sx * 0.10 * s, ly, 0.20 * s), (sx * 0.28 * s, ly, 0.22 * s), parent=root, collection=def_col)
                _add_bone(arm_data, f"limb_{li}_foot.{side}", (sx * 0.28 * s, ly, 0.22 * s), (sx * 0.32 * s, ly, 0.01 * s), parent=lu, collection=def_col)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = prev_active
    arm_obj["atelier_anatomy"] = anatomy_type
    arm_obj["atelier_rig_standard"] = "rigging_forge_2.0"
    return {"supported": True, "armature": arm_obj, "anatomy": anatomy_type}


def _map_region_to_allowed_bones(region):
    mapping = {
        "head": ("head", "neck"),
        "face": ("head", "jaw", "eye.l", "eye.r"),
        "neck": ("neck", "chest", "head"),
        "torso": ("chest", "spine", "pelvis"),
        "shirt_jacket": ("chest", "spine", "pelvis", "clavicle"),
        "shoulder_l": ("clavicle.l", "upper_arm.l", "chest"),
        "shoulder_r": ("clavicle.r", "upper_arm.r", "chest"),
        "upper_arm_l": ("upper_arm.l", "upper_arm_twist.l", "clavicle.l", "forearm.l"),
        "upper_arm_r": ("upper_arm.r", "upper_arm_twist.r", "clavicle.r", "forearm.r"),
        "forearm_l": ("forearm.l", "forearm_twist.l", "upper_arm.l", "hand.l"),
        "forearm_r": ("forearm.r", "forearm_twist.r", "upper_arm.r", "hand.r"),
        "hand_l": ("hand.l", "finger_", "forearm.l"),
        "hand_r": ("hand.r", "finger_", "forearm.r"),
        "pelvis": ("pelvis", "spine.001"),
        "thigh_l": ("thigh.l", "thigh_twist.l", "pelvis"),
        "thigh_r": ("thigh.r", "thigh_twist.r", "pelvis"),
        "shin_l": ("shin.l", "thigh.l", "foot.l"),
        "shin_r": ("shin.r", "thigh.r", "foot.r"),
        "foot_l": ("foot.l", "toe.l", "shin.l"),
        "foot_r": ("foot.r", "toe.r", "shin.r"),
        "boots": ("shin.", "foot.", "toe."),
        "gloves": ("hand.", "forearm.", "finger_"),
        "belt_strap": ("pelvis", "spine"),
        "coat_tails": ("coat_tail", "pelvis", "spine"),
        "skirt_dress": ("skirt_", "pelvis", "spine"),
        "cape_cloak": ("cape", "chest", "neck", "clavicle"),
        "hair": ("head", "hair_"),
        "long_hair": ("hair_", "head"),
        "ribbon": ("ribbon", "hair_", "head", "chest"),
        "accessory": ("pelvis", "chest", "head"),
    }
    return mapping.get(region, ("pelvis", "spine", "chest"))


def _best_bone_for_point(point, bones, allowed_tokens):
    best_b = None
    best_d = 1e9
    for b in bones:
        bl = b.name.lower()
        if not any(tok in bl for tok in allowed_tokens):
            continue
        mid = 0.5 * (b.head_local + b.tail_local)
        d = (point - mid).length
        if d < best_d:
            best_d = d
            best_b = b
    if best_b is None and bones:
        best_b = min(bones, key=lambda b: (point - 0.5 * (b.head_local + b.tail_local)).length)
    return best_b


def _clamp_vertex_influences(mobj, max_influences=4):
    """Prune influences to <= 4 bones per vertex and normalize weights to 1.0 (§6, §27)."""
    pruned = 0
    for v in mobj.data.vertices:
        groups = [(g.group, g.weight) for g in v.groups if g.weight > 1e-5]
        if not groups:
            continue
        groups.sort(key=lambda item: item[1], reverse=True)
        if len(groups) > max_influences:
            for gidx, _ in groups[max_influences:]:
                mobj.vertex_groups[gidx].remove([v.index])
            groups = groups[:max_influences]
            pruned += 1
        tot = sum(w for _, w in groups)
        if tot > 1e-6:
            for gidx, w in groups:
                mobj.vertex_groups[gidx].add([v.index], w / tot, "REPLACE")
    return pruned


def apply_semantic_skin_weights(meshes, armature, *, region_map=None, max_influences=4):
    """Bind meshes to armature using semantic anatomy & garment region isolation (§6, §7)."""
    if armature is None:
        raise ValueError("Armature is required for skin weighting")
    meshes = [m for m in (meshes or []) if m.type == "MESH"]
    region_data = region_map or classify_mesh_regions(meshes, armature)
    by_mesh = region_data.get("by_mesh", {})
    deform_bones = [b for b in armature.data.bones if b.use_deform] or list(armature.data.bones)
    arm_inv = armature.matrix_world.inverted()

    total_bound = 0
    total_pruned = 0
    for mobj in meshes:
        # Ensure Armature modifier exists and targets armature cleanly
        mod = next((m for m in mobj.modifiers if m.type == "ARMATURE"), None)
        if mod is None:
            mod = mobj.modifiers.new("Armature", "ARMATURE")
        mod.object = armature
        if mobj.parent is None:
            mw = mobj.matrix_world.copy()
            mobj.parent = armature
            mobj.matrix_parent_inverse = armature.matrix_world.inverted()
            mobj.matrix_world = mw

        for b in deform_bones:
            if b.name not in mobj.vertex_groups:
                mobj.vertex_groups.new(name=b.name)

        vert_regs = by_mesh.get(mobj.name, {})
        for v in mobj.data.vertices:
            pt = arm_inv @ (mobj.matrix_world @ v.co)
            reg = vert_regs.get(v.index, "torso")
            tokens = _map_region_to_allowed_bones(reg)

            # Collect top 2 allowed bones by proximity for smooth blending within region
            candidates = []
            for b in deform_bones:
                if any(tok in b.name.lower() for tok in tokens):
                    mid = 0.5 * (b.head_local + b.tail_local)
                    candidates.append((b, (pt - mid).length))
            if not candidates:
                b0 = _best_bone_for_point(pt, deform_bones, tokens)
                candidates = [(b0, 0.01)] if b0 else []

            candidates.sort(key=lambda it: it[1])
            top = candidates[:2]
            if len(top) == 1:
                mobj.vertex_groups[top[0][0].name].add([v.index], 1.0, "REPLACE")
            elif len(top) >= 2:
                d0 = max(1e-4, top[0][1])
                d1 = max(1e-4, top[1][1])
                w0 = (1.0 / d0)
                w1 = (1.0 / d1)
                s_w = w0 + w1
                mobj.vertex_groups[top[0][0].name].add([v.index], w0 / s_w, "REPLACE")
                mobj.vertex_groups[top[1][0].name].add([v.index], w1 / s_w, "REPLACE")
            total_bound += 1

        total_pruned += _clamp_vertex_influences(mobj, max_influences=max_influences)

    return {"bound_vertices": total_bound, "pruned_vertices": total_pruned, "max_influences": max_influences}


def repair_skin_weights(meshes, armature, *, max_influences=4):
    """Targeted repair of existing skin weights: protect skirts/coat tails from arms/legs, fix unweighted, clamp <=4 (§6, §7, §30)."""
    meshes = [m for m in (meshes or []) if m.type == "MESH"]
    arm_inv = armature.matrix_world.inverted()

    # Determine hip/waist cutoffs dynamically across Mixamo/Rigify/Atelier bone names
    pelvis_z = None
    hips = []
    for b in armature.data.bones:
        bl = b.name.lower()
        hz = (armature.matrix_world @ b.head_local).z
        if bl in ("spine", "pelvis", "hips", "mixamorig:hips"):
            pelvis_z = hz if pelvis_z is None else min(pelvis_z, hz)
        if any(k in bl for k in ("thigh", "upleg", "hip.")):
            hips.append(hz)
    if pelvis_z is None:
        pelvis_z = min(hips) if hips else 0.85

    repaired_skirt = 0
    repaired_unweighted = 0
    pruned = 0

    for mobj in meshes:
        arm_indices = {
            g.index
            for g in mobj.vertex_groups
            if any(k in g.name.lower() for k in ("shoulder", "clavicle", "upper_arm", "upperarm", "forearm", "lowerarm", "hand", "finger"))
        }
        skirt_group = next((g for g in mobj.vertex_groups if any(k in g.name.lower() for k in ("skirt", "coat_tail"))), None)
        spine_group = next(
            (g for g in mobj.vertex_groups if g.name.lower() in ("spine", "pelvis", "hips", "spine.001", "mixamorig:hips")),
            None,
        )
        fallback_group = skirt_group or spine_group or (mobj.vertex_groups[0] if mobj.vertex_groups else None)

        for v in mobj.data.vertices:
            wp = mobj.matrix_world @ v.co
            local_p = arm_inv @ wp
            nz = [(g.group, g.weight) for g in v.groups if g.weight > 1e-5]

            # Fill completely unweighted vertices
            if not nz and fallback_group is not None:
                fallback_group.add([v.index], 1.0, "REPLACE")
                repaired_unweighted += 1
                continue

            # Protect skirts/coats/legs below waist from arm/hand bone contamination (generalizing protect_skirt.py)
            if wp.z < pelvis_z + 0.02 and arm_indices:
                arm_w = [(gi, w) for gi, w in nz if gi in arm_indices]
                if arm_w:
                    target_g = skirt_group or spine_group
                    if target_g is not None:
                        removed_sum = sum(w for _, w in arm_w)
                        cur_target = next((w for gi, w in nz if gi == target_g.index), 0.0)
                        for gi, _ in arm_w:
                            mobj.vertex_groups[gi].remove([v.index])
                        target_g.add([v.index], min(1.0, cur_target + removed_sum), "REPLACE")
                        repaired_skirt += 1

        pruned += _clamp_vertex_influences(mobj, max_influences=max_influences)

    return {
        "repaired_skirt_coat_vertices": repaired_skirt,
        "repaired_unweighted_vertices": repaired_unweighted,
        "pruned_over_limit": pruned,
    }


def rig_garments(armature, meshes=None, *, region_map=None, stiffness=0.72, damping=0.65):
    """Add independent multi-segment coat-tail, skirt, and cape bone chains attached cleanly to pelvis/chest (§7)."""
    meshes = [m for m in (meshes or []) if m.type == "MESH"]
    reg_data = region_map or classify_mesh_regions(meshes, armature)
    counts = reg_data.get("region_counts", {})
    lm = reg_data.get("landmarks", {})
    min_z = lm.get("min_z", 0.0)
    h = lm.get("height_m", 1.7)
    pelvis_z = lm.get("pelvis_z", min_z + 0.52 * h)

    needed = []
    if counts.get("coat_tails", 0) > 0:
        needed.extend(["coat_tail_B", "coat_tail_L", "coat_tail_R"])
    if counts.get("skirt_dress", 0) > 0:
        needed.extend(["skirt_F", "skirt_B", "skirt_L", "skirt_R"])
    if counts.get("cape_cloak", 0) > 0:
        needed.append("cape_B")
    if not needed:
        needed = ["coat_tail_B"]

    arm_inv = armature.matrix_world.inverted()
    pelvis_local_z = (arm_inv @ Vector((0, 0, pelvis_z))).z
    chest_bone_name = next((b.name for b in armature.data.bones if b.name.lower() in ("chest", "spine.002", "spine.003")), None)
    pelvis_bone_name = next((b.name for b in armature.data.bones if b.name.lower() in ("pelvis", "hips", "spine", "spine.001")), armature.data.bones[0].name)

    prev_active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    gar_col = _ensure_bone_collection(armature.data, "Garment")

    created_chains = {}
    offsets = {
        "coat_tail_B": (0.0, 0.14 * h, pelvis_bone_name, 0.34 * h, "freely_hanging"),
        "coat_tail_L": (0.14 * h, 0.08 * h, pelvis_bone_name, 0.32 * h, "partially_flexible"),
        "coat_tail_R": (-0.14 * h, 0.08 * h, pelvis_bone_name, 0.32 * h, "partially_flexible"),
        "skirt_F": (0.0, -0.13 * h, pelvis_bone_name, 0.28 * h, "partially_flexible"),
        "skirt_B": (0.0, 0.13 * h, pelvis_bone_name, 0.28 * h, "freely_hanging"),
        "skirt_L": (0.13 * h, 0.0, pelvis_bone_name, 0.28 * h, "partially_flexible"),
        "skirt_R": (-0.13 * h, 0.0, pelvis_bone_name, 0.28 * h, "partially_flexible"),
        "cape_B": (0.0, 0.16 * h, chest_bone_name or pelvis_bone_name, 0.56 * h, "independently_simulated"),
    }

    for cname in needed:
        ox, oy, p_name, length, gclass = offsets[cname]
        if cname + ".01" in armature.data.edit_bones:
            continue
        p_eb = armature.data.edit_bones.get(p_name)
        start_z = p_eb.tail.z if (cname == "cape_B" and p_eb) else pelvis_local_z
        par = p_eb
        chain_names = []
        for seg in (1, 2):
            z0 = start_z - (seg - 1) * (length * 0.5)
            z1 = start_z - seg * (length * 0.5)
            bname = f"{cname}.0{seg}"
            par = _add_bone(armature.data, bname, (ox, oy, z0), (ox * 1.08, oy * 1.12, z1), parent=par, collection=gar_col)
            chain_names.append(bname)
        created_chains[cname] = {"bones": chain_names, "classification": gclass, "stiffness": stiffness, "damping": damping}

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = prev_active
    armature["atelier_garment_rig"] = True
    return {"chains": created_chains, "garment_classes": list(GARMENT_CLASSES)}


def rig_hair(armature, meshes=None, *, hairstyle="long_layered", stiffness=0.68, damping=0.70):
    """Add hair bone chains preserving crown scalp attachment and secondary flowing strands (§9)."""
    meshes = [m for m in (meshes or []) if m.type == "MESH"]
    head_eb = next((b for b in armature.data.bones if b.name.lower() == "head"), armature.data.bones[-1])
    hx, hy, hz = head_eb.tail_local
    len_m = 0.08 if hairstyle == "short" else 0.34

    prev_active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    hair_col = _ensure_bone_collection(armature.data, "Hair")
    head_edit = armature.data.edit_bones[head_eb.name]

    strands = {
        "hair_back": (0.0, 0.09, 3),
        "hair_L": (0.085, 0.02, 2),
        "hair_R": (-0.085, 0.02, 2),
    }
    created = {}
    for sname, (ox, oy, segs) in strands.items():
        par = head_edit
        bones = []
        for i in range(1, segs + 1):
            bname = f"{sname}.0{i}"
            if bname in armature.data.edit_bones:
                bones.append(bname)
                par = armature.data.edit_bones[bname]
                continue
            z0 = hz - 0.04 - (i - 1) * (len_m / segs)
            z1 = hz - 0.04 - i * (len_m / segs)
            par = _add_bone(armature.data, bname, (hx + ox, hy + oy, z0), (hx + ox * 1.15, hy + oy * 1.25, z1), parent=par, collection=hair_col)
            bones.append(bname)
        created[sname] = {"bones": bones, "stiffness": stiffness, "damping": damping, "hairstyle": hairstyle}

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = prev_active
    armature["atelier_hair_rig"] = hairstyle
    return {"strands": created, "hairstyle": hairstyle}


def create_collision_proxies(armature, *, collection=None, height_m=1.70):
    """Generate simplified invisible collision capsules around torso, pelvis, thighs, and head (§8)."""
    col = collection or bpy.context.scene.collection
    h = float(height_m)
    proxies = {}
    specs = {
        "Proxy_Torso": ((0, 0, 0.68 * h), (0.16 * h, 0.11 * h, 0.18 * h)),
        "Proxy_Pelvis": ((0, 0, 0.52 * h), (0.15 * h, 0.10 * h, 0.11 * h)),
        "Proxy_Thigh_L": ((0.075 * h, 0, 0.36 * h), (0.072 * h, 0.072 * h, 0.16 * h)),
        "Proxy_Thigh_R": ((-0.075 * h, 0, 0.36 * h), (0.072 * h, 0.072 * h, 0.16 * h)),
        "Proxy_Head": ((0, 0, 0.92 * h), (0.095 * h, 0.105 * h, 0.11 * h)),
    }
    for pname, (loc, scale) in specs.items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = f"{armature.name}_{pname}"
        obj.scale = scale
        obj.parent = armature
        obj.hide_render = True
        obj["atelier_collision_proxy"] = True
        proxies[pname] = obj
    return proxies


class SecondaryMotionController:
    """Unified deterministic cloth, hair, ribbon, wing, and tail secondary motion baked to bone keyframes (§8, §9, §25)."""

    def __init__(self, armature, *, wind_vector=(0.45, 0.15, 0.0), stiffness=0.72, damping=0.68, gravity=0.25):
        self.armature = armature
        self.wind = Vector(wind_vector)
        self.stiffness = float(stiffness)
        self.damping = float(damping)
        self.gravity = float(gravity)

    def secondary_bones(self):
        tags = ("coat_tail", "skirt_", "cape", "hair_", "ribbon", "scarf", "tail.", "wing_primary", "wing_secondary")
        return [pb for pb in self.armature.pose.bones if any(t in pb.name.lower() for t in tags)]

    def bake_frames(self, start_frame=1, end_frame=24, *, wind_field=None):
        """Evaluate wind + damped inertia deterministically across frames and insert rotation keyframes."""
        bones = self.secondary_bones()
        if not bones:
            return {"baked_bones": 0, "frames": 0}
        scene = bpy.context.scene
        if self.armature.animation_data is None:
            self.armature.animation_data_create()
        if self.armature.animation_data.action is None:
            self.armature.animation_data.action = bpy.data.actions.new(f"{self.armature.name}_SecondaryMotion")

        for pb in bones:
            pb.rotation_mode = "XYZ"

        for fr in range(int(start_frame), int(end_frame) + 1):
            t = (fr - int(start_frame)) / 24.0
            scene.frame_set(fr)
            w = wind_field.sample(self.armature.location, t) if wind_field is not None else self.wind
            for idx, pb in enumerate(bones):
                tier_gain = 1.35 if ".02" in pb.name or ".03" in pb.name else 0.75
                phase = idx * 0.65
                sway_x = (w.y * 0.14 + 0.06 * sin(t * 4.2 + phase)) * (1.15 - 0.5 * self.stiffness) * tier_gain
                sway_y = (-w.x * 0.12 + 0.045 * cos(t * 3.4 + phase)) * (1.15 - 0.5 * self.stiffness) * tier_gain
                # Clamp to prevent explosive stretching or inward face/leg collision
                sway_x = max(-0.28, min(0.32, sway_x))
                sway_y = max(-0.24, min(0.24, sway_y))
                pb.rotation_euler = Euler((sway_x, sway_y, 0.0), "XYZ")
                pb.keyframe_insert("rotation_euler", frame=fr)

        return {"baked_bones": len(bones), "frames": int(end_frame) - int(start_frame) + 1}


class AccessorySocketSystem:
    """Manage rigid & flexible character accessory attachment sockets (belts, pouches, brooches, bags) (§20)."""

    STANDARD_SOCKETS = ("belt_front", "hip_pouch_R", "chest_brooch", "head_ribbon", "hand_prop_R", "hand_prop_L", "back_sheath")

    def __init__(self, armature):
        self.armature = armature

    def _socket_parent_bone(self, socket_name):
        mapping = {
            "belt_front": ("pelvis", "spine.001"),
            "hip_pouch_R": ("pelvis", "thigh.r"),
            "chest_brooch": ("chest", "spine.002"),
            "head_ribbon": ("head", "neck"),
            "hand_prop_R": ("hand.r", "forearm.r"),
            "hand_prop_L": ("hand.l", "forearm.l"),
            "back_sheath": ("chest", "spine.002"),
        }
        cands = mapping.get(socket_name, ("chest", "pelvis"))
        for b in self.armature.data.bones:
            if any(c in b.name.lower() for c in cands):
                return b.name
        return self.armature.data.bones[0].name if self.armature.data.bones else None

    def attach(self, obj, socket_name, *, offset=(0.0, 0.0, 0.0), flexible=False):
        bname = self._socket_parent_bone(socket_name)
        if bname is None:
            raise ValueError("Armature has no bones for accessory attachment")
        obj.parent = self.armature
        obj.parent_type = "BONE"
        obj.parent_bone = bname
        obj.location = Vector(offset)
        obj["atelier_socket"] = socket_name
        obj["atelier_socket_flexible"] = bool(flexible)
        return {"object": obj.name, "socket": socket_name, "bone": bname, "flexible": bool(flexible)}
