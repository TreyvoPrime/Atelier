"""Narrative understanding, pacing, pronunciation dictionary, performance direction & 180-deg camera rules."""
from math import atan2, degrees

from rigging.performance_rig import (
    GazeController,
    HandPoseLibrary,
    MovementProfile,
    PerformanceLayerBlender,
    generate_lipsync_tracks,
)
from storyforge.hierarchy import SceneSpec, ShotSpec


SCENE_PACING_PROFILES = {
    "dialogue": {"min_shot_sec": 2.2, "allow_stillness": True, "camera_bias": "medium_ots"},
    "environmental": {"min_shot_sec": 3.5, "allow_stillness": True, "camera_bias": "wide_establish"},
    "emotional": {"min_shot_sec": 3.0, "allow_stillness": True, "camera_bias": "close_push"},
    "fantasy_action": {"min_shot_sec": 1.4, "allow_stillness": False, "camera_bias": "tracking"},
}


class PronunciationDictionary:
    """Series-wide phonetic pronunciation guide for fictional names, places & lore terms (§6)."""

    def __init__(self, entries=None):
        self.entries = dict(entries or {})

    def set_term(self, term, phonetic_spelling):
        self.entries[str(term)] = str(phonetic_spelling)

    def normalize_for_tts(self, text):
        out = str(text)
        for term, phon in self.entries.items():
            if term in out:
                out = out.replace(term, phon)
        return out


def parse_script_to_plan(script_beats, *, scene_id="scene_01", location_id="town_square", pacing_type="dialogue", time_of_day="day", weather="clear"):
    """Transform narrative script beats into structured SceneSpec + ShotSpecs without rewriting approved dialogue (§15)."""
    p_cfg = SCENE_PACING_PROFILES.get(pacing_type, SCENE_PACING_PROFILES["dialogue"])
    shots = []
    for idx, beat in enumerate(script_beats):
        kind = beat.get("kind", "dialogue")
        speaker = beat.get("speaker") or beat.get("subject")
        listener = beat.get("listener")
        text = str(beat.get("dialogue", ""))
        pause_s = float(beat.get("pause_sec", 0.35 if p_cfg["allow_stillness"] else 0.1))
        word_dur = len(text.split()) / 2.6 if text.strip() else 0.0
        dur = max(float(beat.get("duration_sec", p_cfg["min_shot_sec"])), word_dur + pause_s)

        if kind == "establish":
            shot_type, move, eye, aim, lens = "establishing", "static", [0.0, -9.5, 4.2], [0.0, 0.0, 1.8], 35.0
        elif kind == "reaction":
            shot_type, move, eye, aim, lens = "reaction", "static", [0.8, -1.6, 1.55], [0.6, 0.0, 1.5], 65.0
        elif kind == "insert":
            shot_type, move, eye, aim, lens = "insert", "static", [0.2, -0.9, 1.05], [0.0, 0.0, 0.85], 85.0
        elif kind == "ots" and speaker and listener:
            shot_type, move, eye, aim, lens = "over_the_shoulder", "static", [-1.1, -1.8, 1.58], [0.55, 0.0, 1.48], 55.0
        elif kind in ("reveal", "emotional_climax"):
            shot_type, move, eye, aim, lens = "close_up", "push", [0.0, -1.5, 1.54], [0.0, 0.0, 1.52], 70.0
        else:
            shot_type, move, eye, aim, lens = "medium", "static", [0.3, -2.6, 1.52], [0.0, 0.0, 1.38], 50.0

        shots.append(
            ShotSpec(
                shot_id=beat.get("shot_id", f"{scene_id}_sh{idx + 1:02d}"),
                purpose=beat.get("purpose", kind),
                duration_sec=round(dur, 2),
                shot_type=shot_type,
                camera_movement=beat.get("movement", move),
                subject_id=speaker if kind != "reaction" else (listener or speaker),
                listener_id=listener,
                dialogue_line_id=beat.get("dialogue_line_id"),
                location_id=beat.get("location_id", location_id),
                lighting_mode=beat.get("lighting_mode", "exterior_daylight" if time_of_day == "day" else "exterior_moonlit"),
                camera_eye=beat.get("camera_eye", eye),
                camera_aim=beat.get("camera_aim", aim),
                lens_mm=float(beat.get("lens_mm", lens)),
            )
        )
    return SceneSpec(scene_id=scene_id, location_id=location_id, time_of_day=time_of_day, weather=weather, pacing_type=pacing_type, shots=shots)


class CinematographyDirector:
    """Enforces 180-degree staging axis, eyeline continuity, and narrative shot variety (§14)."""

    @staticmethod
    def audit_screen_direction(shots):
        warnings = []
        last_side = None
        last_pair = None
        for sh in shots:
            pair = tuple(sorted(x for x in (sh.subject_id, sh.listener_id) if x))
            ex, ey, _ = sh.camera_eye
            ax, ay, _ = sh.camera_aim
            bearing = degrees(atan2(ex - ax, ay - ey))
            side = 1 if bearing >= 0 else -1
            if last_pair and pair == last_pair and last_side is not None and side != last_side:
                warnings.append({
                    "shot_id": sh.shot_id,
                    "issue": "180_degree_crossing",
                    "detail": f"Camera bearing crossed line of action ({bearing:.1f} deg).",
                })
            if len(pair) == 2 or pair:
                last_pair = pair
                last_side = side
        return warnings


def direct_character_performance(
    speaker_arm,
    speaker_meshes,
    *,
    listener_arm=None,
    listener_meshes=None,
    speaker_target_world=(1.0, 0.0, 1.5),
    listener_target_world=(-1.0, 0.0, 1.5),
    wav_path=None,
    transcript="",
    emotion="neutral",
    speaker_profile="warm_conversational",
    listener_profile="reserved",
    start_frame=1,
    fps=24,
    hesitation_frames=4,
):
    """Direct both speaking and listening characters with voice lip-sync, eye gaze, pauses & subtle gestures (§5, §6)."""
    prof_sp = MovementProfile.from_preset(speaker_profile)
    # Optional hesitation pause before emotional lines
    lip_start = int(start_frame) + (int(hesitation_frames) if emotion in ("hesitant", "grief", "tense") else 0)
    lip_res = generate_lipsync_tracks(
        speaker_meshes,
        speaker_arm,
        wav_path=wav_path,
        transcript=transcript,
        start_frame=lip_start,
        fps=fps,
        emotion=emotion,
        apply_keyframes=True,
    )
    gaze_sp = GazeController(speaker_arm).look_at(speaker_target_world, frame=start_frame)
    # Restrained personality-driven gesture amplitude (reserved stays subtle, energetic moves slightly more)
    amp_rad = prof_sp.params["gesture_amplitude_deg"] * 0.0174533 * 0.45
    blender_sp = PerformanceLayerBlender(speaker_arm)
    if amp_rad > 0.05:
        blender_sp.set_layer_pose("upper_body", {"upper_arm.R": (-amp_rad, 0.0, 0.0)})
        HandPoseLibrary.apply_pose(speaker_arm, side="R", pose_name="open_palm", frame=lip_start)
    else:
        HandPoseLibrary.apply_pose(speaker_arm, side="R", pose_name="relaxed", frame=lip_start)
    blender_sp.evaluate(frame=lip_start)

    listener_res = None
    if listener_arm is not None:
        prof_ls = MovementProfile.from_preset(listener_profile)
        gaze_ls = GazeController(listener_arm).look_at(listener_target_world, frame=start_frame)
        # Subtle listener acknowledgement / head tilt at midpoint without exaggerated motion
        mid_fr = lip_start + max(4, lip_res["frames"] // 2)
        tilt = 0.06 * prof_ls.params["head_motion_scale"]
        blender_ls = PerformanceLayerBlender(listener_arm)
        blender_ls.set_layer_pose("head_gaze", {"head": (tilt, 0.0, 0.02)})
        blender_ls.evaluate(frame=mid_fr)
        HandPoseLibrary.apply_pose(listener_arm, side="R", pose_name="relaxed", frame=start_frame)
        listener_res = {"gaze": gaze_ls, "reaction_frame": mid_fr, "profile": prof_ls.profile_name}

    return {
        "speaker_lipsync": {"frames": lip_res["frames"], "duration_sec": lip_res["duration_sec"]},
        "speaker_gaze": gaze_sp,
        "speaker_profile": prof_sp.profile_name,
        "listener": listener_res,
    }
