"""Objective Audio Quality Inspector (Dialogue, SFX, Spatial, Mixing, Export) and Safe Repairs."""
from math import isfinite
from pathlib import Path
import time

from audio.core import measure_audio, probe_audio, render_waveform_png
from audio.spec import LOUDNESS_PROFILES, AudioProjectSpec


VALID_BUSES = {"dialogue_bus", "effects_bus", "ambience_bus", "music_bus", "master"}


def inspect_audio_project(
    project_spec,
    *,
    dialogue_director=None,
    acoustic_engine=None,
    listener=None,
    pre_master_path=None,
    master_path=None,
    generation_seconds=0.0,
):
    """Run genuine measurement-backed validation across dialogue, SFX, spatial acoustics, mixing, and export."""
    blocking_defects = []
    warnings = []
    sr = int(project_spec.data["sample_rate"])
    clips = project_spec.data.get("clips", [])
    tracks = {t["id"]: t for t in project_spec.data.get("tracks", [])}

    # 1. Track & Bus Routing Audit
    for tid, trk in tracks.items():
        if trk.get("bus") not in VALID_BUSES:
            blocking_defects.append({"check": "invalid_bus_routing", "detail": f"Track '{tid}' routes to unknown bus '{trk.get('bus')}'."})

    # 2. Clips, Source Integrity, Spatial & Acoustic Refs, Duplicate SFX Triggers
    seen_triggers = set()
    spatial_clip_count = 0
    for c in clips:
        src = Path(c.get("source_file", ""))
        if not src.is_file():
            blocking_defects.append({"check": "missing_audio_file", "detail": f"Clip '{c.get('id')}' missing source: {src}"})
        trig_key = (c.get("track"), round(float(c.get("start_s", 0.0)), 2), src.name)
        if c.get("track") in ("sfx", "foley") and trig_key in seen_triggers:
            warnings.append({"check": "duplicate_effect_trigger", "detail": f"Duplicate effect '{src.name}' at t={trig_key[1]}s."})
        seen_triggers.add(trig_key)

        pos = c.get("position")
        if pos is not None:
            spatial_clip_count += 1
            if isinstance(pos, (list, tuple)) and pos and isinstance(pos[0], (int, float)):
                if len(pos) != 3 or not all(isfinite(float(v)) for v in pos):
                    blocking_defects.append({"check": "invalid_emitter_position", "detail": f"Clip '{c.get('id')}' has invalid 3D position."})
        rid = c.get("room_id")
        if rid and acoustic_engine is not None and rid not in acoustic_engine.zones:
            blocking_defects.append({"check": "broken_acoustic_zone", "detail": f"Clip '{c.get('id')}' references unknown acoustic room '{rid}'."})

    if spatial_clip_count > 0 and listener is None:
        warnings.append({"check": "missing_listener", "detail": f"{spatial_clip_count} spatial clip(s) exist without an active listener camera/rig."})

    # 3. Dialogue Continuity Audit
    if dialogue_director is not None and dialogue_director.lines:
        cont = dialogue_director.audit_continuity()
        for w in cont["warnings"]:
            warnings.append(w)

    # 4. Pre-Master & Export Validation (actual measurements, never fabricated!)
    pre_measured = None
    master_measured = None
    master_probe = None

    if pre_master_path and Path(pre_master_path).is_file():
        pre_measured = measure_audio(pre_master_path, sr=sr)
        if pre_measured["clipping_samples"] > 0:
            warnings.append({"check": "pre_master_clipping", "detail": f"{pre_measured['clipping_samples']} clipped samples in pre-master mix."})

    if master_path and Path(master_path).is_file():
        master_probe = probe_audio(master_path)
        master_measured = measure_audio(master_path, sr=sr)
        if master_measured["clipping_samples"] > 12:
            blocking_defects.append({"check": "master_clipping", "detail": f"{master_measured['clipping_samples']} clipped samples in master output."})
        if master_measured["integrated_lufs"] < -65.0:
            blocking_defects.append({"check": "unexpected_silence", "detail": f"Master integrated loudness is {master_measured['integrated_lufs']} LUFS (essentially silent)."})
        if master_probe["sample_rate"] != sr:
            warnings.append({"check": "sample_rate_mismatch", "detail": f"Master sample rate {master_probe['sample_rate']} != project {sr}."})
        prof_name = project_spec.data.get("loudness_profile", "online_video")
        if prof_name in LOUDNESS_PROFILES:
            target_tp = LOUDNESS_PROFILES[prof_name]["true_peak_dbtp"]
            if master_measured["true_peak_dbtp"] > target_tp + 0.6:
                warnings.append({"check": "true_peak_exceeded", "detail": f"True peak {master_measured['true_peak_dbtp']} dBTP exceeds target {target_tp} dBTP."})

    return {
        "passed": len(blocking_defects) == 0,
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "pre_master_measured": pre_measured,
        "master_measured": master_measured,
        "master_probe": master_probe,
        "performance": {
            "measured": {
                "clip_count": len(clips),
                "track_count": len(tracks),
                "spatial_clip_count": spatial_clip_count,
                "generation_seconds": round(float(generation_seconds), 3),
                "duration_s": (master_measured or pre_measured or {}).get("duration_s", 0.0),
            }
        },
    }


def repair_audio_project(project_spec, search_dirs=(), waveform_dir=None):
    """Safely relink missing audio by basename, fix unknown buses, and rebuild missing waveforms without mutating approved sources."""
    repaired = []
    data = project_spec.to_json()
    spec = AudioProjectSpec.from_json(data)
    search_roots = [Path(d).resolve() for d in search_dirs if Path(d).is_dir()]

    for trk in spec.data["tracks"]:
        if trk.get("bus") not in VALID_BUSES:
            trk["bus"] = "effects_bus"
            repaired.append(f"Fixed invalid bus on track '{trk['id']}' -> effects_bus")

    for c in spec.data["clips"]:
        src = Path(c.get("source_file", ""))
        if not src.is_file():
            for root in search_roots:
                hit = next(root.rglob(src.name), None)
                if hit and hit.is_file():
                    c["source_file"] = str(hit)
                    repaired.append(f"Relinked missing audio '{src.name}' -> {hit}")
                    src = hit
                    break
        if waveform_dir and src.is_file():
            wf_out = Path(waveform_dir) / f"{c.get('id', 'clip')}_wf.png"
            if not wf_out.is_file():
                render_waveform_png(src, wf_out)
                repaired.append(f"Rebuilt missing waveform for {c.get('id')}")

    return {"updated_spec": spec, "repair_count": len(repaired), "repairs": repaired}
