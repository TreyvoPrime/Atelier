"""Bake world-space foot plants and two-handed prop tracks into editable pose keys."""

from math import ceil, cos, isfinite, pi, sin, sqrt
from studio.motion_timing import root_progress, step_schedule, swing_lift, swing_progress
from mathutils import Vector, Matrix
from studio.integration import foot_bones, supports, surface_at


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def solve(chain, goal, pole, rotation=None):
    """Two-bone solution from joint heads, including disconnected glTF bones."""
    upper, lower, end = chain
    a, b, c = [m.translation for m in chain]
    axis = goal - a
    d = axis.length
    u, l = (b - a).length, (c - b).length
    if not abs(u - l) < d < u + l:
        raise ValueError(
            f"Limb target outside reach ({d:.3f} m, maximum {u + l:.3f} m)"
        )
    axis.normalize()
    bend = pole - axis * pole.dot(axis)
    if bend.length < 1e-6:
        raise ValueError("Bend direction parallel to limb")
    along = (u * u - l * l + d * d) / (2 * d)
    joint = a + axis * along + bend.normalized() * sqrt(max(0, u * u - along * along))
    result = []
    for mat, old, new, point in [
        (upper, b - a, joint - a, a),
        (lower, c - b, goal - joint, joint),
    ]:
        posed = old.rotation_difference(new).to_matrix().to_4x4() @ mat
        posed.translation = point
        result.append(posed)
    last = end.copy() if rotation is None else rotation @ end
    last.translation = goal
    return result + [last]


def bake(scene, rig, action):
    if rig.parent:
        raise ValueError("Walk requires a world-space rig root")
    feet = foot_bones(rig)
    if set(feet) != {"L", "R"}:
        raise ValueError("Bind both feet before walking")
    start, stop = action["frames"]
    origin = rig.matrix_world.copy()
    direction = Vector(action["travel"])
    length = direction.length
    stride = action.get("step", 0.29)
    if (
        not 0 < action.get("max_rise", 0.18) <= 0.45
        or not 0 <= action.get("clearance", 0.068) <= 0.3
    ):
        raise ValueError("Check landing search height and swing clearance")
    if direction.z or length < 0.01 or stride <= 0 or stop <= start:
        raise ValueError(
            "Expected horizontal travel, positive step and increasing frames"
        )
    steps = ceil(length / stride) + 1
    if stop - start < steps * 3:
        raise ValueError("Allow at least three frames per step")
    # Opt-in only: keep previously approved score timing byte-compatible.
    timing = action.get("motion_timing")
    phases = None
    sway, dip = 0.016, 0.006
    if timing is not None:
        phases = step_schedule(start, stop, steps, timing.get("ramp", 0.15))
        sway = float(timing.get("sway_m", sway))
        dip = float(timing.get("dip_m", dip))
        if not (isfinite(sway) and 0 <= sway <= 0.05 and isfinite(dip) and 0 <= dip <= 0.03):
            raise ValueError("Invalid gait sway or pelvis dip")
    forward = direction.normalized()
    across = forward.cross(Vector((0, 0, 1)))
    inv = origin.inverted().to_3x3()
    carry = action.get("carry")
    hands = {}
    if carry:
        prop = scene.objects[carry["object"]]
        if prop.parent or prop.animation_data:
            raise ValueError("Use an independent unanimated prop anchor")
        hands = {side: rig.pose.bones[name] for side, name in carry["hands"].items()}
        if set(hands) != {"L", "R"}:
            raise ValueError("Two hand bindings required")
        land, release = carry["place_frames"]
        if not stop < land < release:
            raise ValueError("Place and release must follow the walk")
        rest = Vector(carry["rest"])
        grip = Vector(carry["offset"])
        end_frame = release
    else:
        end_frame = stop
    chains = {}
    for bone in [*feet.values(), *hands.values()]:
        joints = [bone.parent.parent, bone.parent, bone]
        chains[bone.name] = (
            joints,
            [j.matrix.copy() for j in joints],
            joints[0].parent.matrix.copy(),
        )
    # Sample each landing once. During stance the ankle target is constant in world space.
    tracks = {}
    for i, (side, bone) in enumerate(sorted(feet.items())):
        point = origin @ bone.head
        tracks[side] = []
        for step in range(steps):
            if step % 2 != i:
                continue
            dest = point + direction * min(1, (step + 1) / (steps - 1))
            previous_floor = (
                tracks[side][-1][1].z - point.z + origin.translation.z
                if tracks[side]
                else origin.translation.z
            )
            probe = dest.copy()
            probe.z = previous_floor
            candidates = list(supports(scene, probe, 0.65))
            heights = [
                surface_at(
                    candidates, probe + forward * offset, action.get("max_rise", 0.18)
                )
                for offset in (-0.025, 0.045, 0.105)
            ]
            if any(z is None for z in heights):
                raise ValueError(f"Unsupported {side} landing at step {step}")
            dest.z = max(heights) + point.z - origin.translation.z
            tracks[side].append((step, dest))
    previous = {}

    def pose_chain(bone, goal, pole, rotation=None):
        joints, chain, parent = chains[bone.name]
        matrices = solve(chain, goal, pole, rotation)
        for joint, mat in zip(joints, matrices):
            local = joint.bone.convert_local_to_pose(
                mat,
                joint.bone.matrix_local,
                parent_matrix=parent,
                parent_matrix_local=joint.parent.bone.matrix_local,
                invert=True,
            )
            joint.rotation_mode = "QUATERNION"
            q = local.to_quaternion()
            if joint.name in previous and previous[joint.name].dot(q) < 0:
                q.negate()
            previous[joint.name] = q.copy()
            joint.rotation_quaternion = q
            joint.keyframe_insert("rotation_quaternion", frame=frame)
            parent = mat

    tolerance = action.get("tracking_tolerance_m", .005)
    if not isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Expected a positive, finite motion tracking tolerance")
    poses = []
    for frame in range(start, end_frame + 1):
        phase = (phases[min(frame, stop) - start] if phases is not None
                 else min(steps, (frame - start) * steps / (stop - start)))
        targets = {}
        for side, bone in feet.items():
            point = origin @ chains[bone.name][1][-1].translation
            for step, landing in tracks[side]:
                if phase < step:
                    break
                t = min(1, phase - step)
                point = point.lerp(landing, swing_progress(t) if phases is not None else ease(t))
                clearance = action.get("clearance", 0.068)
                point.z += (swing_lift(t, clearance) if phases is not None
                            else clearance * sin(pi * t) ** 2)
            targets[side] = point
        progress = (root_progress(phase, steps) if phases is not None
                    else max(0, min(1, (phase - 0.5) / (steps - 1))))
        root = origin.translation + direction * progress
        root += across * (sway * sin(pi * phase))
        # Follow changes in elevation without following the swinging foot.
        rise = min(
            targets[side].z - (origin @ chains[bone.name][1][-1].translation).z
            for side, bone in feet.items()
        )
        if abs(rise) > 0.01:
            root.z += rise
        # Lower the pelvis enough to respect both leg lengths during double support.
        for side, bone in feet.items():
            a, b, c = [origin.to_3x3() @ m.translation for m in chains[bone.name][1]]
            reach = (b - a).length + (c - b).length - 0.003
            delta = targets[side] - root - a
            root.z = min(
                root.z,
                targets[side].z
                + sqrt(max(0, reach**2 - delta.x**2 - delta.y**2))
                - a.z,
            )
        root.z -= dip * cos(phase * pi) ** 2
        rig.location = root
        rig.keyframe_insert("location", frame=frame)
        for side, bone in feet.items():
            pose_chain(bone, inv @ (targets[side] - root), inv @ forward)
        wrists = {}
        if carry:
            place = ease((frame - stop) / (land - stop))
            withdraw = ease((frame - land) / (release - land))
            prop.location = (root + grip).lerp(rest, place)
            prop.keyframe_insert("location", frame=frame)
            for side, bone in hands.items():
                sign = -1 if side == "L" else 1
                wrist = (
                    prop.location
                    + across * sign * (carry["width"] / 2 + 0.012)
                    + Vector((0, 0, -0.012))
                )
                wrist += (
                    forward * (-0.06 - 0.11 * withdraw)
                    + across * sign * 0.07 * withdraw
                )
                wrist.z += 0.055 * sin(pi * withdraw) + 0.035 * withdraw
                wrists[side] = wrist.copy()
                chain = chains[bone.name][1]
                palm = (chain[-1].translation - chain[-2].translation).normalized()
                rotation = (
                    palm.rotation_difference(inv @ (forward - across * sign * 0.58))
                    .to_matrix()
                    .to_4x4()
                )
                pose_chain(
                    bone,
                    inv @ (wrist - root),
                    inv @ (-forward + across * sign * 0.45 - Vector((0, 0, 1))),
                    rotation,
                )
        poses.append((frame, targets, wrists))
    worst = {}
    try:
        for frame, targets, wrists in poses:
            scene.frame_set(frame)
            for label, bones, goals in (("ankle", feet, targets), ("wrist", hands, wrists)):
                for side, point in goals.items():
                    error = ((rig.matrix_world @ bones[side].head) - point).length
                    if not isfinite(error):
                        raise ValueError(f"Invalid {side} {label} pose at frame {frame}")
                    if error > worst.get(label, (-1,))[0]:
                        worst[label] = error, frame, side
    finally:
        scene.frame_set(start)
    for label, (error, frame, side) in worst.items():
        rig[f"{label}_tracking_error_m"] = error
        if error > tolerance:
            raise ValueError(f"{side} {label} missed target by {error:.5f} m at frame {frame}")
    return worst["ankle"][0]
