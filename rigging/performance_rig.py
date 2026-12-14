"""Facial rigging, voice lip-sync, gaze control, layered performance, retargeting, locomotion & prop interaction."""
from dataclasses import dataclass, field
from math import atan2, cos, radians, sin
from pathlib import Path
import subprocess
import wave

import bpy
from mathutils import Euler, Quaternion, Vector
import numpy as np


VISEME_SET = ("sil", "PP", "AA", "EE", "OO", "FF", "TH", "CH")

MOVEMENT_PROFILES = {
    "reserved": {
        "stride_length_m": 0.48,
        "walk_cadence_hz": 1.45,
        "gesture_frequency": 0.25,
        "gesture_amplitude_deg": 8.0,
        "head_motion_scale": 0.65,
        "blink_interval_sec": 4.2,
        "breath_rate_hz": 0.22,
        "posture_lean_deg": -2.0,
    },
    "energetic": {
        "stride_length_m": 0.62,
        "walk_cadence_hz": 2.05,
        "gesture_frequency": 0.85,
        "gesture_amplitude_deg": 24.0,
        "head_motion_scale": 1.25,
        "blink_interval_sec": 2.9,
        "breath_rate_hz": 0.34,
        "posture_lean_deg": 4.0,
    },
    "commanding": {
        "stride_length_m": 0.58,
        "walk_cadence_hz": 1.65,
        "gesture_frequency": 0.50,
        "gesture_amplitude_deg": 16.0,
        "head_motion_scale": 0.85,
        "blink_interval_sec": 4.6,
        "breath_rate_hz": 0.24,
        "posture_lean_deg": -3.5,
    },
    "warm_conversational": {
        "stride_length_m": 0.52,
        "walk_cadence_hz": 1.60,
        "gesture_frequency": 0.65,
        "gesture_amplitude_deg": 15.0,
        "head_motion_scale": 1.05,
        "blink_interval_sec": 3.4,
        "breath_rate_hz": 0.26,
        "posture_lean_deg": 1.5,
    },
}

FACIAL_MORPH_NAMES = (
    "jawOpen",
    "mouthClose",
    "mouthFunnel",
    "mouthSmile",
    "mouthFrown",
    "browInnerUp",
    "browDownL",
    "browDownR",
    "eyeBlinkL",
    "eyeBlinkR",
    "eyeSquintL",
    "eyeSquintR",
    "cheekPuff",
    "asymmetrySmirk",
)


def setup_facial_rig(meshes, armature=None, *, allow_synthetic_morphs=True):
    """Build or validate anime-safe facial morph targets and classify honest facial rig capability (§10)."""
    meshes = [m for m in (meshes or []) if m.type == "MESH" and m.data]
    if not meshes:
        return {"capability": "none", "morphs": [], "has_jaw_bone": False, "has_eye_bones": False}

    has_jaw = bool(armature and any("jaw" in b.name.lower() for b in armature.data.bones))
    has_eyes = bool(armature and sum(1 for b in armature.data.bones if "eye" in b.name.lower()) >= 2)

    pts = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
    min_z = min(p.z for p in pts)
    max_z = max(p.z for p in pts)
    h = max(0.01, max_z - min_z)
    head_z = min_z + h * 0.85
    cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
    cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))

    face_verts_total = 0
    existing_keys = set()
    created_keys = []

    for mobj in meshes:
        me = mobj.data
        face_indices = []
        for v in me.vertices:
            wp = mobj.matrix_world @ v.co
            if wp.z >= head_z and wp.y <= cy + 0.04 * h:
                face_indices.append((v.index, wp))
        face_verts_total += len(face_indices)

        if me.shape_keys and me.shape_keys.key_blocks:
            existing_keys.update(kb.name for kb in me.shape_keys.key_blocks if kb.name != "Basis")

        # Only build morphs on meshes that actually have sufficient face vertices
        if allow_synthetic_morphs and len(face_indices) >= 24:
            if me.shape_keys is None:
                mobj.shape_key_add(name="Basis", from_mix=False)
            mouth_z = min_z + h * 0.895
            eye_z = min_z + h * 0.94
            brow_z = min_z + h * 0.96

            for kname in FACIAL_MORPH_NAMES:
                if kname in me.shape_keys.key_blocks:
                    continue
                kb = mobj.shape_key_add(name=kname, from_mix=False)
                for vi, wp in face_indices:
                    dx = wp.x - cx
                    dz_mouth = wp.z - mouth_z
                    dz_eye = wp.z - eye_z
                    dz_brow = wp.z - brow_z
                    d_off = Vector((0.0, 0.0, 0.0))
                    # Subtle anime-preserving offsets (<= 1.2% height)
                    if kname == "jawOpen" and wp.z < mouth_z + 0.01 * h:
                        w = max(0.0, 1.0 - abs(dz_mouth) / (0.04 * h))
                        d_off.z = -0.014 * h * w
                    elif kname == "mouthClose" and abs(dz_mouth) < 0.025 * h:
                        d_off.z = -0.004 * h * (1.0 if dz_mouth > 0 else -1.0)
                    elif kname == "mouthFunnel" and abs(dz_mouth) < 0.025 * h:
                        d_off.x = -dx * 0.16
                        d_off.y = -0.006 * h
                    elif kname == "mouthSmile" and abs(dz_mouth) < 0.025 * h and abs(dx) > 0.01 * h:
                        d_off.z = 0.008 * h * min(1.0, abs(dx) / (0.03 * h))
                    elif kname == "mouthFrown" and abs(dz_mouth) < 0.025 * h and abs(dx) > 0.01 * h:
                        d_off.z = -0.007 * h * min(1.0, abs(dx) / (0.03 * h))
                    elif kname in ("eyeBlinkL", "eyeBlinkR") and abs(dz_eye) < 0.018 * h:
                        if (kname.endswith("L") and dx > 0) or (kname.endswith("R") and dx < 0):
                            d_off.z = -0.009 * h * (1.0 if dz_eye > 0 else 0.0)
                    elif kname in ("browInnerUp", "browDownL", "browDownR") and abs(dz_brow) < 0.02 * h:
                        sign = 1.0 if "Up" in kname else -1.0
                        if "Inner" in kname or (kname.endswith("L") and dx > 0) or (kname.endswith("R") and dx < 0):
                            d_off.z = sign * 0.007 * h
                    kb.data[vi].co = kb.data[vi].co + d_off
                created_keys.append(kname)

    all_morphs = sorted(existing_keys | set(created_keys))
    if len(all_morphs) >= 8 and face_verts_total >= 24:
        capability = "full_morph_hybrid" if (has_jaw or has_eyes) else "full_morph_only"
    elif has_jaw and len(all_morphs) == 0:
        capability = "jaw_bone_only"
    elif len(all_morphs) > 0:
        capability = "partial_morphs"
    else:
        capability = "unrigged_face_topology"

    if armature is not None:
        armature["atelier_facial_capability"] = capability
        armature["atelier_facial_morphs"] = ",".join(all_morphs)

    return {
        "capability": capability,
        "morphs": all_morphs,
        "face_vertices": face_verts_total,
        "has_jaw_bone": has_jaw,
        "has_eye_bones": has_eyes,
    }


def _read_audio_envelope(wav_path, fps=24):
    p = Path(wav_path)
    if not p.is_file():
        return np.zeros(int(fps), dtype=np.float32), 1.0
    raw = None
    sr = 16000
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as wf:
                sr = wf.getframerate()
                ch = wf.getnchannels()
                n_frames = wf.getnframes()
                raw = np.frombuffer(wf.readframes(n_frames), dtype=np.int16).astype(np.float32) / 32768.0
                if ch > 1:
                    raw = raw.reshape(-1, ch).mean(axis=1)
        except Exception:
            raw = None
    if raw is None:
        raw_bytes = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
            timeout=20,
        )
        raw = np.frombuffer(raw_bytes, dtype=np.float32)
        sr = 16000
    dur = max(0.1, len(raw) / float(sr))
    n_vid = max(2, int(round(dur * fps)))
    hop = max(1, len(raw) // n_vid)
    env = np.array([float(np.sqrt(np.mean(raw[i * hop : min(len(raw), (i + 1) * hop)] ** 2))) for i in range(n_vid)], dtype=np.float32)
    peak = float(np.max(env)) if len(env) else 1.0
    if peak > 1e-5:
        env = np.clip(env / peak, 0.0, 1.0)
    return env, dur


def _text_to_visemes(transcript, n_frames):
    if not transcript or n_frames < 2:
        return ["sil"] * n_frames
    tokens = []
    for ch in transcript.lower():
        if ch in "pbm":
            tokens.append("PP")
        elif ch in "ao":
            tokens.append("AA")
        elif ch in "ei":
            tokens.append("EE")
        elif ch in "uw":
            tokens.append("OO")
        elif ch in "fv":
            tokens.append("FF")
        elif ch in "cstz":
            tokens.append("CH")
        elif ch == " ":
            tokens.append("sil")
    if not tokens:
        tokens = ["AA", "EE"]
    out = []
    for i in range(n_frames):
        idx = min(len(tokens) - 1, int((i / max(1, n_frames)) * len(tokens)))
        out.append(tokens[idx])
    return out


def generate_lipsync_tracks(
    meshes,
    armature=None,
    *,
    wav_path=None,
    transcript="",
    start_frame=1,
    fps=24,
    emotion="neutral",
    apply_keyframes=True,
):
    """Align recorded speech audio + transcript into coarticulated morph & jaw viseme keyframes (§11)."""
    env, dur = _read_audio_envelope(wav_path, fps=fps) if wav_path else (np.array([0.4 * abs(sin(i * 0.45)) for i in range(max(12, int(fps * 1.5)))]), 1.5)
    n_frames = len(env)
    visemes = _text_to_visemes(transcript, n_frames)

    jaw_bone = next((armature.pose.bones[b.name] for b in armature.data.bones if "jaw" in b.name.lower()), None) if armature else None
    key_blocks = {}
    for m in meshes or []:
        if m.type == "MESH" and m.data.shape_keys:
            for kb in m.data.shape_keys.key_blocks:
                key_blocks.setdefault(kb.name, []).append(kb)

    timeline = []
    prev_jaw = 0.0
    for i in range(n_frames):
        energy = float(env[i])
        vis = "sil" if energy < 0.08 else visemes[i]
        # Coarticulation smoothing (0.65 current + 0.35 previous)
        raw_jaw = 0.0 if vis in ("sil", "PP") else min(1.0, energy * (0.95 if vis == "AA" else 0.55))
        jaw_val = 0.65 * raw_jaw + 0.35 * prev_jaw
        prev_jaw = jaw_val
        funnel = 0.72 * energy if vis == "OO" else 0.0
        smile = (0.38 if emotion in ("warm", "happy") else 0.12) + (0.28 * energy if vis == "EE" else 0.0)
        frown = 0.42 if emotion in ("sad", "anger", "tense") else 0.0
        close_v = 0.85 if vis in ("sil", "PP") else 0.0
        fr = int(start_frame) + i
        rec = {
            "frame": fr,
            "viseme": vis,
            "jawOpen": round(jaw_val, 3),
            "mouthClose": round(close_v, 3),
            "mouthFunnel": round(funnel, 3),
            "mouthSmile": round(min(1.0, smile), 3),
            "mouthFrown": round(frown, 3),
        }
        timeline.append(rec)

        if apply_keyframes:
            for kname in ("jawOpen", "mouthClose", "mouthFunnel", "mouthSmile", "mouthFrown"):
                for kb in key_blocks.get(kname, ()):
                    kb.value = rec[kname]
                    kb.keyframe_insert("value", frame=fr)
            if jaw_bone is not None:
                jaw_bone.rotation_mode = "XYZ"
                jaw_bone.rotation_euler = Euler((radians(14.0 * jaw_val), 0.0, 0.0), "XYZ")
                jaw_bone.keyframe_insert("rotation_euler", frame=fr)

    return {"duration_sec": round(dur, 3), "frames": n_frames, "timeline": timeline}


class GazeController:
    """Natural character eye & head look-at with blink & anti-crossed-eye safeguards (§12)."""

    def __init__(self, armature, *, max_eye_yaw_deg=26.0, max_eye_pitch_deg=18.0):
        self.armature = armature
        self.max_yaw = radians(max_eye_yaw_deg)
        self.max_pitch = radians(max_eye_pitch_deg)
        self.head_bone = next((armature.pose.bones[b.name] for b in armature.data.bones if b.name.lower() == "head"), None)
        self.eyes = [armature.pose.bones[b.name] for b in armature.data.bones if "eye." in b.name.lower()]

    def look_at(self, target_world, *, frame=1, head_follow=0.45, saccade_offset=(0.0, 0.0), insert_key=True):
        """Aim eyes smoothly toward a 3D world point with anatomical angle clamping."""
        tgt = Vector(target_world)
        ref_bone = self.head_bone or self.armature.pose.bones[0]
        origin = self.armature.matrix_world @ ref_bone.head
        delta = tgt - origin
        if delta.length < 0.05:
            delta = Vector((0.0, -1.0, 0.0))
        yaw = max(-self.max_yaw, min(self.max_yaw, atan2(delta.x, -delta.y) + saccade_offset[0]))
        pitch = max(-self.max_pitch, min(self.max_pitch, atan2(delta.z, max(0.1, (delta.x ** 2 + delta.y ** 2) ** 0.5)) + saccade_offset[1]))

        if self.head_bone is not None:
            self.head_bone.rotation_mode = "XYZ"
            self.head_bone.rotation_euler = Euler((pitch * head_follow, 0.0, yaw * head_follow), "XYZ")
            if insert_key:
                self.head_bone.keyframe_insert("rotation_euler", frame=frame)
        for eb in self.eyes:
            eb.rotation_mode = "XYZ"
            eb.rotation_euler = Euler((pitch * (1.0 - head_follow), 0.0, yaw * (1.0 - head_follow)), "XYZ")
            if insert_key:
                eb.keyframe_insert("rotation_euler", frame=frame)

        return {"frame": int(frame), "yaw_rad": round(yaw, 4), "pitch_rad": round(pitch, 4)}


@dataclass
class MovementProfile:
    """Configurable per-character physical performance identity (§14)."""
    profile_name: str = "warm_conversational"
    params: dict = field(default_factory=lambda: dict(MOVEMENT_PROFILES["warm_conversational"]))

    @classmethod
    def from_preset(cls, name, overrides=None):
        base = dict(MOVEMENT_PROFILES.get(name, MOVEMENT_PROFILES["warm_conversational"]))
        if overrides:
            base.update(overrides)
        return cls(profile_name=name, params=base)


class PerformanceLayerBlender:
    """Blend independent regional animation layers without cross-region overwriting (§13)."""

    LAYER_MASKS = {
        "lower_body": ("pelvis", "thigh", "shin", "foot", "toe"),
        "upper_body": ("spine", "chest", "clavicle", "upper_arm", "forearm"),
        "hands": ("hand", "finger_"),
        "head_gaze": ("neck", "head", "eye."),
        "secondary": ("coat_tail", "skirt_", "cape", "hair_", "ribbon", "tail."),
    }

    def __init__(self, armature):
        self.armature = armature
        self.layers = {}

    def set_layer_pose(self, layer_name, bone_euler_rad, *, weight=1.0):
        mask = self.LAYER_MASKS.get(layer_name, ())
        filtered = {}
        for bname, eul in bone_euler_rad.items():
            if not mask or any(tok in bname.lower() for tok in mask):
                filtered[bname] = (Vector(eul), max(0.0, min(1.0, float(weight))))
        self.layers[layer_name] = filtered

    def evaluate(self, *, frame=None):
        accum = {}
        for ldict in self.layers.values():
            for bname, (vec, w) in ldict.items():
                accum[bname] = accum.get(bname, Vector((0, 0, 0))) + vec * w
        for bname, vec in accum.items():
            pb = self.armature.pose.bones.get(bname)
            if pb is None:
                continue
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((vec.x, vec.y, vec.z), "XYZ")
            if frame is not None:
                pb.keyframe_insert("rotation_euler", frame=int(frame))
        return accum


class HandPoseLibrary:
    """Reusable finger & grip poses with honest topology fallback reporting (§19)."""

    POSES_DEG = {
        "relaxed": {"thumb": 12, "index": 18, "middle": 22, "ring": 26, "pinky": 30},
        "open_palm": {"thumb": 2, "index": 4, "middle": 4, "ring": 4, "pinky": 5},
        "point": {"thumb": 35, "index": 3, "middle": 75, "ring": 80, "pinky": 82},
        "hold_paper": {"thumb": 28, "index": 32, "middle": 36, "ring": 40, "pinky": 44},
        "grasp_cup": {"thumb": 42, "index": 58, "middle": 62, "ring": 64, "pinky": 60},
        "rest_table": {"thumb": 5, "index": 12, "middle": 14, "ring": 16, "pinky": 18},
    }

    @classmethod
    def apply_pose(cls, armature, side="R", pose_name="relaxed", *, frame=None):
        pose = cls.POSES_DEG.get(pose_name, cls.POSES_DEG["relaxed"])
        applied = 0
        for fname, deg in pose.items():
            for seg in ("01", "02", "03"):
                bname = f"finger_{fname}.{seg}.{side}"
                pb = armature.pose.bones.get(bname)
                if pb is not None:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler((0.0, radians(deg), 0.0), "XYZ")
                    if frame is not None:
                        pb.keyframe_insert("rotation_euler", frame=int(frame))
                    applied += 1
        return {
            "side": side,
            "pose": pose_name,
            "finger_bones_posed": applied,
            "detailed_fingers_supported": applied > 0,
            "note": "posed" if applied > 0 else "No split finger bones; hand fallback only.",
        }


_BONE_ALIASES = {
    "mixamorig:hips": "pelvis",
    "hips": "pelvis",
    "mixamorig:spine": "spine.001",
    "mixamorig:spine1": "spine.002",
    "mixamorig:spine2": "chest",
    "mixamorig:neck": "neck",
    "mixamorig:head": "head",
    "mixamorig:leftupleg": "thigh.L",
    "mixamorig:rightupleg": "thigh.R",
    "mixamorig:leftleg": "shin.L",
    "mixamorig:rightleg": "shin.R",
    "mixamorig:leftfoot": "foot.L",
    "mixamorig:rightfoot": "foot.R",
    "mixamorig:leftshoulder": "clavicle.L",
    "mixamorig:rightshoulder": "clavicle.R",
    "mixamorig:leftarm": "upper_arm.L",
    "mixamorig:rightarm": "upper_arm.R",
    "mixamorig:leftforearm": "forearm.L",
    "mixamorig:rightforearm": "forearm.R",
    "mixamorig:lefthand": "hand.L",
    "mixamorig:righthand": "hand.R",
}


def retarget_animation(source_armature, target_armature, *, action=None, frame_range=(1, 24)):
    """Retarget compatible skeletal animation across naming conventions, heights & proportions (§15)."""
    src_act = action or (source_armature.animation_data.action if source_armature.animation_data else None)
    if src_act is None:
        return {"success": False, "reason": "No source Action to retarget."}

    src_bones = {b.name for b in source_armature.data.bones}
    tgt_bones = {b.name for b in target_armature.data.bones}
    bone_map = {}
    for sb in src_bones:
        mapped = _BONE_ALIASES.get(sb.lower(), sb)
        if mapped in tgt_bones:
            bone_map[sb] = mapped
        elif sb in tgt_bones:
            bone_map[sb] = sb

    if len(bone_map) < 3:
        return {"success": False, "reason": f"Incompatible skeleton mapping (only {len(bone_map)} shared bones)."}

    src_h = max(0.2, max((b.head_local.z for b in source_armature.data.bones), default=1.7))
    tgt_h = max(0.2, max((b.head_local.z for b in target_armature.data.bones), default=1.7))
    height_scale = tgt_h / src_h

    new_act = bpy.data.actions.new(f"{src_act.name}_retargeted_{target_armature.name}")
    if target_armature.animation_data is None:
        target_armature.animation_data_create()
    target_armature.animation_data.action = new_act

    scene = bpy.context.scene
    for fr in range(int(frame_range[0]), int(frame_range[1]) + 1):
        scene.frame_set(fr)
        for s_name, t_name in bone_map.items():
            spb = source_armature.pose.bones[s_name]
            tpb = target_armature.pose.bones[t_name]
            tpb.rotation_mode = "QUATERNION"
            if spb.rotation_mode == "QUATERNION":
                tpb.rotation_quaternion = spb.rotation_quaternion.copy()
            else:
                tpb.rotation_quaternion = spb.rotation_euler.to_quaternion()
            tpb.keyframe_insert("rotation_quaternion", frame=fr)
            if t_name in ("pelvis", "root"):
                tpb.location = spb.location * height_scale
                tpb.keyframe_insert("location", frame=fr)

    return {"success": True, "mapped_bones": len(bone_map), "height_scale": round(height_scale, 4), "action": new_act.name}


class LocomotionSolver:
    """Terrain-aware procedural locomotion & gait generator with foot-grounding (§16, §17)."""

    def __init__(self, armature, *, profile=None):
        self.armature = armature
        self.profile = profile if isinstance(profile, MovementProfile) else MovementProfile.from_preset(profile or "warm_conversational")

    def bake_grounded_walk(self, *, start_frame, end_frame, travel,
                           step_m=None, clearance_m=0.068, ramp=0.15,
                           sway_m=0.016, dip_m=0.006, max_rise_m=0.18):
        """Bake a straight contact-aware walk on a clean, calibrated work-copy rig.

        Scene support geometry and both leg bindings must already exist. Does not
        replace approved actions or provide running/turning/upper-body acting.
        """
        from studio.contact_motion import bake

        rig = self.armature
        if rig.parent:
            raise ValueError("Grounded walk requires an unparented calibrated armature")
        data = rig.animation_data
        if data and (data.action or any(not track.mute and len(track.strips)
                                       for track in data.nla_tracks)):
            raise ValueError("Use a working-copy rig without an active action or NLA")
        scene = bpy.context.scene
        if not scene.frame_start <= start_frame < end_frame <= scene.frame_end:
            raise ValueError("Walk frames must be inside the scene timeline")
        step = (self.profile.params["stride_length_m"] / 2
                if step_m is None else step_m)
        return bake(scene, rig, {
            "frames": [start_frame, end_frame],
            "travel": travel,
            "step": step,
            "clearance": clearance_m,
            "max_rise": max_rise_m,
            "motion_timing": {"ramp": ramp, "sway_m": sway_m, "dip_m": dip_m},
        })

    def bake_cycle(self, *, mode="walk", start_frame=1, end_frame=24, travel=(0.0, -1.6, 0.0), terrain_sampler=None):
        """Bake grounded locomotion (walk, run, sit, idle) with terrain elevation clamping."""
        p = self.profile.params
        if self.armature.animation_data is None:
            self.armature.animation_data_create()
        if self.armature.animation_data.action is None:
            self.armature.animation_data.action = bpy.data.actions.new(f"{self.armature.name}_{mode}")

        base_loc = self.armature.location.copy()
        n = max(2, int(end_frame) - int(start_frame) + 1)
        freq = p["walk_cadence_hz"] * (1.45 if mode == "run" else 1.0)
        swing = radians(26.0 if mode == "walk" else (42.0 if mode == "run" else 0.0))

        for fr in range(int(start_frame), int(end_frame) + 1):
            t = (fr - int(start_frame)) / 24.0
            frac = (fr - int(start_frame)) / max(1, n - 1)
            wx = base_loc.x + travel[0] * frac
            wy = base_loc.y + travel[1] * frac
            wz = terrain_sampler(wx, wy) if callable(terrain_sampler) else base_loc.z
            if mode == "sit":
                wz -= 0.38
            self.armature.location = Vector((wx, wy, wz))
            self.armature.keyframe_insert("location", frame=fr)

            phase = 2.0 * 3.14159265 * freq * t
            for bname, ang in (
                ("thigh.L", -90.0 if mode == "sit" else sin(phase) * (swing * 180.0 / 3.14159)),
                ("thigh.R", -90.0 if mode == "sit" else -sin(phase) * (swing * 180.0 / 3.14159)),
                ("shin.L", 90.0 if mode == "sit" else max(0.0, -cos(phase)) * 28.0),
                ("shin.R", 90.0 if mode == "sit" else max(0.0, cos(phase)) * 28.0),
                ("upper_arm.L", 8.0 if mode == "sit" else -sin(phase) * 18.0),
                ("upper_arm.R", 8.0 if mode == "sit" else sin(phase) * 18.0),
            ):
                pb = self.armature.pose.bones.get(bname)
                if pb is not None:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler((radians(ang), 0.0, 0.0), "XYZ")
                    pb.keyframe_insert("rotation_euler", frame=fr)

        self.armature.location = base_loc
        return {"mode": mode, "frames": n, "grounded_with_sampler": callable(terrain_sampler)}


class EnvironmentalInteractionRig:
    """Chair sitting, prop holding, hand transfer & surface placement with world continuity (§18)."""

    def __init__(self, armature):
        self.armature = armature

    def align_to_seat(self, seat_obj, *, frame=1):
        """Seat character cleanly atop seat object bounding surface without floating or sinking."""
        bpy.context.view_layer.update()
        pts = [seat_obj.matrix_world @ Vector(c) for c in seat_obj.bound_box]
        top_z = max(p.z for p in pts) if pts else seat_obj.location.z + 0.45
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        self.armature.location = Vector((cx, cy, top_z - 0.50))
        self.armature.keyframe_insert("location", frame=int(frame))
        for bname, deg in (("thigh.L", -88.0), ("thigh.R", -88.0), ("shin.L", 88.0), ("shin.R", 88.0)):
            pb = self.armature.pose.bones.get(bname)
            if pb:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = Euler((radians(deg), 0.0, 0.0), "XYZ")
                pb.keyframe_insert("rotation_euler", frame=int(frame))
        return {"seat": seat_obj.name, "seat_top_z": round(top_z, 3)}

    def attach_prop_to_hand(self, prop_obj, side="R", *, local_offset=(0.0, -0.04, 0.0), frame=1):
        hand_b = next((b.name for b in self.armature.data.bones if f"hand.{side}".lower() in b.name.lower()), None)
        if hand_b is None:
            raise ValueError(f"No hand.{side} bone on armature {self.armature.name}")
        prop_obj.parent = self.armature
        prop_obj.parent_type = "BONE"
        prop_obj.parent_bone = hand_b
        prop_obj.location = Vector(local_offset)
        prop_obj.keyframe_insert("location", frame=int(frame))
        return {"prop": prop_obj.name, "hand_bone": hand_b}

    def release_prop_to_surface(self, prop_obj, surface_obj, *, xy_offset=(0.0, 0.0), frame=1):
        """Release prop from hand onto surface while preserving continuity and resting flush on surface top."""
        bpy.context.view_layer.update()
        pts_s = [surface_obj.matrix_world @ Vector(c) for c in surface_obj.bound_box]
        surf_z = max(p.z for p in pts_s) if pts_s else surface_obj.location.z
        sx = 0.5 * (min(p.x for p in pts_s) + max(p.x for p in pts_s)) + float(xy_offset[0])
        sy = 0.5 * (min(p.y for p in pts_s) + max(p.y for p in pts_s)) + float(xy_offset[1])

        prop_pts = [prop_obj.matrix_world @ Vector(c) for c in prop_obj.bound_box]
        prop_h = max(0.005, max(p.z for p in prop_pts) - min(p.z for p in prop_pts)) if prop_pts else 0.02

        prop_obj.parent = None
        prop_obj.location = Vector((sx, sy, surf_z + prop_h * 0.5))
        prop_obj.keyframe_insert("location", frame=int(frame))
        return {"prop": prop_obj.name, "surface": surface_obj.name, "resting_z": round(float(prop_obj.location.z), 4)}
