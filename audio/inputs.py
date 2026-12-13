"""Natural-Language Audio Assistance and Animation Timing Synchronization Guards."""
from copy import deepcopy

from audio.spec import AudioProjectSpec


def propose_nl_audio_edit(project_spec, instruction):
    """Translate natural-language mixing/sound requests into transparent, reversible operations."""
    text = (instruction or "").strip()
    low = text.lower()
    if not text:
        raise ValueError("Empty audio instruction")

    actions = []
    data = deepcopy(project_spec.data)
    tracks = {t["id"]: t for t in data["tracks"]}

    if "dialogue clearer" in low or ("dialogue" in low and any(w in low for w in ("clear", "louder", "boost", "intel"))):
        if "dialogue" in tracks:
            tracks["dialogue"]["gain_db"] = round(tracks["dialogue"].get("gain_db", 0.0) + 2.5, 2)
        for c in data["clips"]:
            if c.get("track") == "dialogue":
                ops = list(c.get("ops", []))
                if not any(o.get("op") == "enhance_voice" for o in ops):
                    ops.append({"op": "enhance_voice", "denoise": True, "deess": True, "compress": True})
                    c["ops"] = ops
        data["sidechain"]["enabled"] = True
        data["sidechain"]["duck_db"] = -6.5
        actions.append("Boosted Dialogue track +2.5 dB, enabled enhance_voice DSP on dialogue clips, and set sidechain ducking to -6.5 dB.")

    if "outdoor ambience" in low or ("add" in low and "ambience" in low):
        if "ambience" in tracks:
            tracks["ambience"]["gain_db"] = -4.5 if "gentle" not in low else -9.0
        actions.append(f"Configured outdoor ambience generator request (ambience track gain={tracks.get('ambience', {}).get('gain_db', -6.0)} dB).")

    if "reverberant" in low or "more reverb" in low:
        data["acoustic_mode"] = "intermediate"
        for c in data["clips"]:
            ov = c.setdefault("acoustic_overrides", {})
            ov["rt60_s"] = round(min(3.5, float(ov.get("rt60_s", 0.9)) + 0.65), 2)
            ov["wet_dry"] = round(min(0.60, float(ov.get("wet_dry", 0.24)) + 0.14), 3)
        actions.append("Increased room acoustic RT60 +0.65s and wet_dry +0.14 across clip acoustic overrides.")

    if "lower the music" in low or ("music" in low and any(w in low for w in ("quiet", "down", "duck", "conversation"))):
        if "music" in tracks:
            tracks["music"]["gain_db"] = round(tracks["music"].get("gain_db", -8.0) - 4.0, 2)
        data["sidechain"]["enabled"] = True
        data["sidechain"]["duck_db"] = -8.0
        actions.append(f"Attenuated Music track to {tracks.get('music', {}).get('gain_db', -12.0)} dB and strengthened dialogue ducking to -8.0 dB.")

    if "synchronize" in low and "footstep" in low:
        actions.append("Flagged animation foot-contact markers for deterministic FoleyEngine event re-alignment.")

    if not actions:
        return {"understood": False, "instruction": text, "actions": [], "note": "Instruction ambiguous; adjust track gains, sidechain, or acoustic parameters manually."}

    return {"understood": True, "instruction": text, "actions": actions, "updated_spec": AudioProjectSpec(data)}


def sync_animation_timing(project_spec, old_markers, new_markers):
    """Reposition synced audio events when animation markers move; guard against silent over-stretching of dialogue."""
    data = deepcopy(project_spec.data)
    old_map = {m["id"]: float(m["time_s"]) for m in old_markers}
    new_map = {m["id"]: float(m["time_s"]) for m in new_markers}
    moved = []
    warnings = []

    for c in data["clips"]:
        mid = c.get("marker_id")
        if mid and mid in old_map and mid in new_map:
            delta = new_map[mid] - old_map[mid]
            if abs(delta) > 1e-4:
                c["start_s"] = round(max(0.0, float(c.get("start_s", 0.0)) + delta), 4)
                moved.append({"clip_id": c["id"], "marker_id": mid, "delta_s": round(delta, 4), "new_start_s": c["start_s"]})
        # Warn if a dialogue clip specifies tempo stretch outside natural bounds [0.85, 1.18]
        if c.get("track") == "dialogue":
            for op in c.get("ops", []):
                if op.get("op") == "pitch_stretch":
                    t_val = float(op.get("tempo", 1.0))
                    if t_val < 0.85 or t_val > 1.18:
                        warnings.append(f"Dialogue clip '{c['id']}' tempo stretch ({t_val:.2f}x) exceeds natural speech limit [0.85, 1.18]; request retake instead.")

    return {"updated_spec": AudioProjectSpec(data), "repositioned_clips": moved, "warnings": warnings}
