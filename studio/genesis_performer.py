"""General Blender Performance Executor for UniversalExecutionPlan (atelier.genesis/2)."""
from math import atan2, cos, pi, radians, sin

import bpy
from mathutils import Euler, Quaternion, Vector

from studio.character_importer import animate_path_displacement
from studio.contact_motion import ease, solve


def _find_bone(rig, candidates):
    if rig is None:
        return None
    low_map = {b.name.lower(): b for b in rig.pose.bones}
    for cand in candidates:
        if cand in rig.pose.bones:
            return rig.pose.bones[cand]
        if cand.lower() in low_map:
            return low_map[cand.lower()]
    for b in rig.pose.bones:
        bl = b.name.lower()
        if any(c.lower() in bl for c in candidates):
            return b
    return None


def _rotate_bone_world_delta(pose_bone, yaw_rad, pitch_rad, roll_rad, frame):
    rest = pose_bone.bone.matrix_local.to_quaternion()
    q_delta = Euler((pitch_rad, roll_rad, yaw_rad), "XYZ").to_quaternion()
    pose_bone.rotation_mode = "QUATERNION"
    pose_bone.rotation_quaternion = rest.inverted() @ q_delta @ rest
    pose_bone.keyframe_insert("rotation_quaternion", frame=frame)


def _relax_resting_arms(rig, *, elbow_deg=20.0):
    """Lower T-pose arms into natural relaxed posture along the torso when no arm IK overrides them."""
    if rig is None:
        return
    for b in rig.pose.bones:
        bl = b.name.lower()
        rest = b.bone
        if any(k in bl for k in ("upper_arm.l", "leftarm", "upperarm_l", "upper_arm.r", "rightarm", "upperarm_r")):
            is_left = bl.endswith(".l") or "left" in bl or bl.endswith("_l")
            arm_dir = (rest.tail_local - rest.head_local).normalized()
            target_dir = Vector((0.24 if is_left else -0.24, -0.08, -0.96)).normalized()
            q_world = arm_dir.rotation_difference(target_dir)
            q_local = rest.matrix_local.to_quaternion().inverted() @ q_world @ rest.matrix_local.to_quaternion()
            b.rotation_mode = "QUATERNION"
            b.rotation_quaternion = q_local
        elif any(k in bl for k in ("forearm.l", "leftforearm", "lowerarm_l", "forearm.r", "rightforearm", "lowerarm_r")):
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler((radians(-elbow_deg), 0.0, 0.0), "XYZ")


def _apply_blink_and_breathing(rig, meshes, frames, fps=24):
    """Apply natural periodic blinking and subtle chest/spine breathing."""
    spine = _find_bone(rig, ("spine.02", "chest", "spine_02", "spine"))
    if spine is not None:
        for f in range(1, frames + 1, 4):
            t = f / float(fps)
            breath = 0.018 * sin(t * 2.1)
            _rotate_bone_world_delta(spine, 0.0, breath, 0.0, f)

    blink_keys = []
    for m in meshes:
        if m.type == "MESH" and m.data.shape_keys:
            for kb in m.data.shape_keys.key_blocks:
                if "blink" in kb.name.lower():
                    blink_keys.append(kb)
    if blink_keys:
        period = max(48, int(round(3.6 * fps)))
        for start_f in range(24, frames - 6, period):
            for kb in blink_keys:
                kb.value = 0.0
                kb.keyframe_insert("value", frame=start_f)
                kb.value = 1.0
                kb.keyframe_insert("value", frame=start_f + 3)
                kb.value = 0.0
                kb.keyframe_insert("value", frame=start_f + 7)


def _apply_asymmetric_expression(meshes, cue):
    """Drive emotion expression shape keys with optional left/right asymmetry & anticipation."""
    asym = float(cue.params.get("asymmetry", 0.25))
    emotion = cue.target.lower()
    ramp = max(4, int((cue.end - cue.start) * 0.25))
    keyed = 0

    for m in meshes:
        if m.type != "MESH" or not m.data.shape_keys:
            continue
        for kb in m.data.shape_keys.key_blocks:
            kl = kb.name.lower()
            if kb.name == "Basis":
                continue
            weight = 0.0
            if emotion in ("concern", "sad", "fear", "shock") and any(t in kl for t in ("brow", "frown", "down", "inner")):
                weight = cue.strength * (0.85 if ".r" in kl or "right" in kl else 1.0)
                if ".r" in kl or "right" in kl:
                    weight *= max(0.35, 1.0 - asym)
            elif emotion in ("happy", "smile", "warm", "relief") and "smile" in kl:
                weight = cue.strength * (max(0.4, 1.0 - asym) if ".r" in kl or "right" in kl else 1.0)
            if weight <= 0.0:
                continue
            kb.value = 0.0
            kb.keyframe_insert("value", frame=max(1, cue.start - 2))
            kb.value = weight
            kb.keyframe_insert("value", frame=min(cue.end, cue.start + ramp))
            kb.keyframe_insert("value", frame=max(cue.start, cue.end - ramp))
            kb.value = 0.0
            kb.keyframe_insert("value", frame=cue.end)
            keyed += 1
    return keyed


def _solve_hand_reach(rig, side_char, target_pos, frame):
    """2-bone analytic IK reach for upper_arm + forearm + hand."""
    s = side_char.upper()
    ua = _find_bone(rig, (f"upper_arm.{s}", f"LeftArm" if s == "L" else "RightArm"))
    fa = _find_bone(rig, (f"forearm.{s}", f"LeftForeArm" if s == "L" else "RightForeArm"))
    hd = _find_bone(rig, (f"hand.{s}", f"LeftHand" if s == "L" else "RightHand"))
    if not (ua and fa and hd):
        return False
    chain = [p.bone.matrix_local for p in (ua, fa, hd)]
    a, b, c = [m.translation for m in chain]
    length = (a - b).length + (b - c).length
    local_tgt = rig.matrix_world.inverted() @ Vector(target_pos)
    delta = local_tgt - a
    end = a + delta.normalized() * min(length - 0.01, delta.length)
    pole = Vector((0.25 if s == "L" else -0.25, -0.35, 0.0))
    res = solve(chain, end, pole)
    parent = Quaternion()
    for pb, m, orig in zip((ua, fa, hd), res, chain):
        rot = m.to_quaternion() @ orig.to_quaternion().inverted()
        rest = pb.bone.matrix_local.to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = rest.inverted() @ (parent.inverted() @ rot) @ rest
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        parent = rot
    return True


def execute_universal_plan(scene, plan, *, actor_objects=None, prop_objects=None, strict=True):
    """Execute a compiled UniversalExecutionPlan inside a Blender scene."""
    actor_objects = actor_objects or {}
    prop_objects = prop_objects or {}

    def _get_actor(actor_id):
        if actor_id in actor_objects:
            return actor_objects[actor_id]
        obj = scene.objects.get(actor_id)
        if obj is None:
            return None
        arm = obj if obj.type == "ARMATURE" else next((c for c in obj.children_recursive if c.type == "ARMATURE"), None)
        meshes = [m for m in scene.objects if m.type == "MESH" and (m.find_armature() == arm or m.parent == obj)]
        return {"root": obj, "armature": arm, "meshes": meshes}

    # Group cues by actor for clean baseline breathing/blinking
    seen_actors = set()
    receipts = []
    for cue in plan.cues:
        receipt = {"actor": cue.actor, "action": cue.action, "start": cue.start,
                   "end": cue.end, "status": "baked_proxy"}
        receipts.append(receipt)
        if cue.action not in {"walk","carry","background_walk","sit","stand","look","notice","listen",
                              "express","react","pick_up","grasp","transfer","place"}:
            receipt.update(status="unsupported", reason="No Genesis executor handler")
            continue
        act_bundle = _get_actor(cue.actor)
        if not act_bundle or not act_bundle["armature"]:
            receipt.update(status="blocked", reason="Missing actor armature")
            continue
        rig = act_bundle["armature"]
        root = act_bundle["root"]
        meshes = act_bundle["meshes"]

        if cue.actor not in seen_actors:
            if not rig.animation_data or not rig.animation_data.nla_tracks:
                _relax_resting_arms(rig)
            _apply_blink_and_breathing(rig, meshes, plan.frames, fps=plan.fps)
            seen_actors.add(cue.actor)

        if cue.action in ("walk", "carry", "background_walk"):
            pts = plan.resolved_paths.get(f"{cue.actor}:{cue.start}:{cue.end}")
            if not pts or len(pts) < 2:
                receipt.update(status="blocked", reason="Missing resolved path")
                continue
            if pts and len(pts) >= 2:
                waypoints = [(p[0], p[1], root.location.z) for p in pts]
                animate_path_displacement(
                    root, waypoints, cue.start, cue.end,
                    facing_offset_deg=float(cue.params.get("facing_offset_deg", -90.0)),
                )

        elif cue.action == "sit":
            seat = prop_objects.get(cue.target) or scene.objects.get(cue.target)
            if seat is None:
                receipt.update(status="blocked", reason="Missing seat binding")
                continue
            if seat is not None:
                seat_pts = [seat.matrix_world @ Vector(c) for c in seat.bound_box]
                seat_z = min(p.z for p in seat_pts) + (max(p.z for p in seat_pts) - min(p.z for p in seat_pts)) * 0.48
                pelvis = _find_bone(rig, ("pelvis", "hips", "root", "spine"))
                root.keyframe_insert("location", frame=max(1, cue.start - 1))
                sx, sy, _ = seat.matrix_world.translation
                root.location = Vector((sx, sy, root.location.z))
                root.keyframe_insert("location", frame=min(cue.end, cue.start + 12))
                if pelvis is not None:
                    pelvis.location.z = -0.38
                    pelvis.keyframe_insert("location", frame=min(cue.end, cue.start + 12))
                for side in ("L", "R"):
                    thigh = _find_bone(rig, (f"thigh.{side}", f"LeftUpLeg" if side == "L" else "RightUpLeg"))
                    shin = _find_bone(rig, (f"shin.{side}", f"LeftLeg" if side == "L" else "RightLeg"))
                    if thigh:
                        _rotate_bone_world_delta(thigh, 0.0, radians(-85.0), 0.0, min(cue.end, cue.start + 12))
                    if shin:
                        _rotate_bone_world_delta(shin, 0.0, radians(85.0), 0.0, min(cue.end, cue.start + 12))

        elif cue.action == "stand":
            for side in ("L", "R"):
                thigh = _find_bone(rig, (f"thigh.{side}", f"LeftUpLeg" if side == "L" else "RightUpLeg"))
                shin = _find_bone(rig, (f"shin.{side}", f"LeftLeg" if side == "L" else "RightLeg"))
                if thigh:
                    _rotate_bone_world_delta(thigh, 0.0, 0.0, 0.0, min(cue.end, cue.start + 10))
                if shin:
                    _rotate_bone_world_delta(shin, 0.0, 0.0, 0.0, min(cue.end, cue.start + 10))

        elif cue.action in ("look", "notice", "listen"):
            g = plan.resolved_gaze.get(f"{cue.actor}:{cue.action}:{cue.start}")
            head = _find_bone(rig, ("head", "Head"))
            neck = _find_bone(rig, ("neck", "Neck"))
            if not g or not head:
                receipt.update(status="blocked", reason="Missing gaze solution or head bone")
                continue
            if g and head:
                yaw = max(-0.95, min(0.95, g["relative_yaw_rad"])) * cue.strength
                pitch = max(-0.55, min(0.55, g["pitch_rad"])) * cue.strength
                if cue.action == "listen":
                    pitch += 0.06 * cue.strength
                ramp = max(4, min(14, (cue.end - cue.start) // 3))
                _rotate_bone_world_delta(head, 0.0, 0.0, 0.0, cue.start)
                _rotate_bone_world_delta(head, yaw * 0.72, pitch * 0.75, 0.0, min(cue.end, cue.start + ramp))
                _rotate_bone_world_delta(head, yaw * 0.72, pitch * 0.75, 0.0, max(cue.start, cue.end - ramp))
                _rotate_bone_world_delta(head, 0.0, 0.0, 0.0, cue.end)
                if neck:
                    _rotate_bone_world_delta(neck, 0.0, 0.0, 0.0, cue.start)
                    _rotate_bone_world_delta(neck, yaw * 0.28, pitch * 0.25, 0.0, min(cue.end, cue.start + ramp))
                    _rotate_bone_world_delta(neck, 0.0, 0.0, 0.0, cue.end)
            for eye_name in ("eye.L", "eye.R", "LeftEye", "RightEye"):
                eb = _find_bone(rig, (eye_name,))
                if eb and g:
                    _rotate_bone_world_delta(eb, max(-0.35, min(0.35, g["relative_yaw_rad"])) * 0.4, g["pitch_rad"] * 0.4, 0.0, min(cue.end, cue.start + 4))

        elif cue.action in ("express", "react"):
            if not _apply_asymmetric_expression(meshes, cue):
                receipt.update(status="blocked", reason="No compatible facial shape keys")

        elif cue.action in ("pick_up", "grasp", "transfer", "place"):
            prop_id = cue.params.get("prop") or cue.target
            prop = prop_objects.get(prop_id) or scene.objects.get(prop_id)
            if prop is None:
                receipt.update(status="blocked", reason="Missing prop binding")
                continue
            hand_b = _find_bone(rig, ("hand.R", "RightHand", "hand.L", "LeftHand"))
            if not hand_b:
                receipt.update(status="blocked", reason="Missing hand bone")
                continue
            if not _solve_hand_reach(rig, "R" if ".R" in hand_b.name or "Right" in hand_b.name else "L", prop.matrix_world.translation, min(cue.end, cue.start + 4)):
                receipt.update(status="blocked", reason="Missing calibrated arm chain")
                continue
            # Dynamic keyframed world attachment during hold/transfer/place without requiring pre-parented prop
            if cue.action in ("pick_up", "grasp"):
                prop.keyframe_insert("location", frame=max(1, cue.start - 1))
                if hand_b:
                    for fr in range(cue.start, cue.end + 1, 2):
                        scene.frame_set(fr)
                        bpy.context.view_layer.update()
                        prop.location = rig.matrix_world @ hand_b.tail
                        prop.keyframe_insert("location", frame=fr)
            elif cue.action == "transfer":
                rec_bundle = _get_actor(cue.params.get("receiver"))
                rec_hand = _find_bone(rec_bundle["armature"], ("hand.L", "LeftHand", "hand.R")) if rec_bundle and rec_bundle["armature"] else None
                if not rec_hand:
                    receipt.update(status="blocked", reason="Missing receiver hand")
                    continue
                for fr in sorted(set(range(cue.start, cue.end + 1, 2)) | {cue.end}):
                    scene.frame_set(fr)
                    bpy.context.view_layer.update()
                    t = (fr - cue.start) / max(1, cue.end - cue.start)
                    p0 = rig.matrix_world @ hand_b.tail if hand_b else prop.location
                    p1 = rec_bundle["armature"].matrix_world @ rec_hand.tail if (rec_bundle and rec_hand) else prop.location
                    prop.location = p0.lerp(p1, ease(t))
                    prop.keyframe_insert("location", frame=fr)
            elif cue.action == "place":
                surf = prop_objects.get(cue.target) or scene.objects.get(cue.target)
                dest = Vector(prop.location)
                if surf is not None and surf != prop:
                    spts = [surf.matrix_world @ Vector(c) for c in surf.bound_box]
                    dest = Vector((surf.matrix_world.translation.x, surf.matrix_world.translation.y, max(p.z for p in spts) + 0.01))
                p0 = Vector(prop.location)
                for fr in range(cue.start, cue.end + 1, 2):
                    t = (fr - cue.start) / max(1, cue.end - cue.start)
                    prop.location = p0.lerp(dest, ease(t))
                    prop.keyframe_insert("location", frame=fr)
    failed = [r for r in receipts if r["status"] != "baked_proxy"]
    report = {"planned_cues": len(plan.cues), "executed_cues": len(receipts)-len(failed),
              "actors": sorted(seen_actors), "receipts": receipts, "complete": not failed,
              "scope": "keyframe proxies only; physical and visual review required"}
    if strict and failed:
        raise RuntimeError("Genesis incomplete; discard work copy or inspect with strict=False: " + str(failed))
    return report
