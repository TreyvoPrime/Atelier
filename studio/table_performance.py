"""Two seated humanoids or a seated listener and approaching speaker, metres, Z up."""

from math import cos, pi, radians, sin

from mathutils import Quaternion, Vector

from studio.contact_motion import ease, solve


def rotate(p, q, f):
    rest = p.bone.matrix_local.to_quaternion()
    p.rotation_mode = "QUATERNION"
    p.rotation_quaternion = rest.inverted() @ q @ rest
    p.keyframe_insert("rotation_quaternion", frame=f)


def reach(rig, names, target, pole, f, hand=None):
    bones = [rig.pose.bones[n] for n in names]
    chain = [p.bone.matrix_local for p in bones]
    a, b, c = [m.translation for m in chain]
    length = (a - b).length + (b - c).length
    delta = Vector(target) - a
    end = a + delta.normalized() * min(length - 0.001, delta.length)
    result = solve(chain, end, Vector(pole))
    parent = Quaternion()
    for i, (p, m, orig) in enumerate(zip(bones, result, chain)):
        rot = m.to_quaternion() @ orig.to_quaternion().inverted()
        if i == 2 and hand:
            rot = (p.bone.tail_local - p.bone.head_local).rotation_difference(
                Vector(hand)
            )
        rotate(p, parent.inverted() @ rot, f)
        parent = rot


def pulse(cue, f):
    ramp = min(24, (cue.end - cue.start) * 0.34)
    return cue.strength * ease((f - cue.start) / ramp) * ease((cue.end - f) / ramp)


def perform(rig, actor, cues, score):
    def first(action):
        return next((c for c in cues if c.action == action), None)

    move = first("walk")
    sit = first("sit")
    extension = first("reach")
    seated_start = not move
    distance = actor.get("approach", 0)
    steps = max(1, round(distance / 0.595))
    rig.rotation_mode = "XYZ"
    rig.rotation_euler.z = radians(-76 if seated_start else 76)
    for f in range(1, score.frames + 1):
        t = f / score.fps
        seated = 1 if seated_start else ease((f - sit.start) / (sit.end - sit.start))
        progress = (
            1
            if not move
            else max(0, min(1, (f - move.start) / (move.end - move.start)))
        )
        phase = progress * 2 * steps * pi
        walk = 0 if not move or f < move.start else min(1, (1 - progress) * 10)
        drop = (0.393 if seated_start else 0.462) * seated
        breath = 0.004 * sin(t * 3)
        rig.location = Vector(actor["seat"]) + Vector(
            (
                -distance * (1 - progress),
                0,
                -drop + breath + 0.025 * walk * sin(phase) ** 2,
            )
        )
        if move:
            rig.rotation_euler.z = radians(90 - 14 * ease((f - move.end + 7) / 24))
            rig.keyframe_insert("rotation_euler", frame=f)
        rig.keyframe_insert("location", frame=f)
        yaw, pitch = (-0.15, -0.09) if seated_start else (0.12, 0.093)
        roll = 0
        for cue in cues:
            if cue.action not in ("look", "listen", "express"):
                continue
            influence = pulse(cue, f)
            if cue.action == "look":
                dy, dp = actor["gaze"][cue.target]
                yaw += dy * influence
                pitch += dp * influence
            if cue.action == "listen":
                pitch += (
                    0.082
                    * influence
                    * sin(2 * pi * (f - cue.start) / (cue.end - cue.start))
                )
                roll += 0.055 * influence
            if cue.action == "express":
                roll += 0.073 * influence
                pitch += 0.057 * influence
        rotate(
            rig.pose.bones[actor["head"]],
            Quaternion((0, 0, 1), yaw)
            @ Quaternion((1, 0, 0), pitch + 0.017 * sin(t * 3))
            @ Quaternion((0, 1, 0), roll),
            f,
        )
        for side, d in [(".L", 1), (".R", -1)]:
            step = d * walk
            stride = ((phase / (2 * pi)) + (0 if d == 1 else 0.5)) % 1
            swing = stride < 0.5
            forward = (
                (distance / steps) * (0.25 - 0.5 * ease(stride * 2))
                if swing
                else (distance / steps) * (stride - 0.75)
            ) * walk
            lift = 0.12 * walk * sin(2 * pi * stride) if swing else 0
            ankle = (
                d * (0.075 if seated_start else 0.12),
                -0.035 - 0.36 * seated + forward,
                (0.127 if seated_start else 0.105)
                + drop
                + lift
                - 0.004 * sin(t * 3)
                - 0.025 * walk * sin(phase) ** 2,
            )
            reach(
                rig, [n + side for n in ("thigh", "shin", "foot")], ankle, (0, -1, 0), f
            )
            amount = 0
            if side == "." + actor["hand"] and extension:
                ramp = min(48, (extension.end - extension.start) * 0.43)
                amount = ease((f - extension.start) / ramp) * ease(
                    (extension.end - f) / min(30, ramp)
                )
            dist = 0.09 + seated * 0.23 + 0.115 * amount
            target = (
                d * (0.225 - 0.115 * amount),
                -dist
                + (0.12 * step * cos(phase) if d == 1 else 0)
                + 0.007 * sin(2 * t + d) * seated * (1 - amount),
                (0.99 if seated_start else 1.04)
                + seated * 0.192
                + (0.024 if seated_start else 0.016) * amount
                + 0.055 * sin(pi * amount),
            )
            reach(
                rig,
                [n + side for n in ("upper_arm", "forearm", "hand")],
                target,
                (d * 0.36, 0.75, -1),
                f,
                (0, -1, -0.18) if seated else (0, -0.25, -1),
            )
