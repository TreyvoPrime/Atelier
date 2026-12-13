"""Multitrack Mixing Console: bus routing, solo/mute, automation, 3D/acoustics integration, sidechain ducking & VSE sync."""
from math import ceil
from pathlib import Path
import time

import bpy
import numpy as np

from audio.core import (
    apply_fade,
    apply_pan,
    db_to_linear,
    ensure_stereo,
    load_pcm,
    measure_audio,
    render_edit_ops,
    save_audio,
)
from audio.spatial import SpatialAudioEngine


def _eval_automation(points, n_samples, sr, default_val):
    if not points:
        return np.full(n_samples, float(default_val), dtype=np.float32)
    pts = sorted(points, key=lambda p: float(p["time_s"]))
    ts = np.array([float(p["time_s"]) * sr for p in pts], dtype=np.float64)
    vs = np.array([float(p["value"]) for p in pts], dtype=np.float64)
    idx = np.arange(n_samples, dtype=np.float64)
    return np.interp(idx, ts, vs).astype(np.float32)


def _envelope_follower(pcm, sr, attack_ms=25.0, release_ms=240.0):
    mono = np.max(np.abs(ensure_stereo(pcm)), axis=1)
    att_c = float(np.exp(-1.0 / max(1.0, attack_ms * 0.001 * sr)))
    rel_c = float(np.exp(-1.0 / max(1.0, release_ms * 0.001 * sr)))
    env = np.empty(len(mono), dtype=np.float32)
    cur = 0.0
    for i in range(len(mono)):
        x = float(mono[i])
        coeff = att_c if x > cur else rel_c
        cur = coeff * cur + (1.0 - coeff) * x
        env[i] = cur
    return env


class MixingConsole:
    """Renders non-destructive multitrack buses with automation, spatialization, room acoustics, and dialogue ducking."""

    def __init__(self, project_spec, *, spatial_engine=None, acoustic_engine=None):
        self.spec = project_spec
        self.sr = int(project_spec.data["sample_rate"])
        self.spatial = spatial_engine or SpatialAudioEngine(self.sr)
        self.acoustics = acoustic_engine

    def render_mix(
        self,
        out_wav,
        *,
        listener=None,
        listener_room_id=None,
        duration_s=None,
        cancel_check=None,
    ):
        """Render pre-master stereo mix and stems cleanly with cancellation support."""
        t0 = time.perf_counter()
        tracks = {t["id"]: t for t in self.spec.data["tracks"]}
        clips = self.spec.data.get("clips", [])
        tb = self.spec.timebase()

        # Determine exact timeline length in samples
        max_end_s = float(duration_s or 0.0)
        for c in clips:
            c_dur = float(c.get("duration_s") or 0.0)
            if c_dur <= 0.0 and c.get("source_file"):
                c_pcm, _ = load_pcm(c["source_file"], target_sr=self.sr)
                c_dur = len(c_pcm) / self.sr
            max_end_s = max(max_end_s, float(c.get("start_s", 0.0)) + c_dur + 0.35)
        n_total = max(self.sr // 2, tb.seconds_to_samples(max_end_s))

        any_solo = any(t.get("solo", False) for t in tracks.values())
        bus_buffers = {
            "dialogue_bus": np.zeros((n_total, 2), dtype=np.float32),
            "effects_bus": np.zeros((n_total, 2), dtype=np.float32),
            "ambience_bus": np.zeros((n_total, 2), dtype=np.float32),
            "music_bus": np.zeros((n_total, 2), dtype=np.float32),
        }

        for clip in clips:
            if cancel_check is not None and cancel_check():
                raise InterruptedError("Audio mixing operation interrupted cleanly before completion.")
            tid = clip.get("track", "sfx")
            trk = tracks.get(tid, {"bus": "effects_bus", "gain_db": 0.0, "pan": 0.0, "mute": False, "solo": False})
            if trk.get("mute") or (any_solo and not trk.get("solo", False)):
                continue

            ops = list(clip.get("ops", []))
            if ops:
                pcm, _ = render_edit_ops(clip["source_file"], ops, target_sr=self.sr)
            else:
                pcm, _ = load_pcm(clip["source_file"], target_sr=self.sr, target_channels=2)
            if len(pcm) == 0:
                continue

            pcm = apply_fade(pcm, self.sr, float(clip.get("fade_in_s", 0.01)), float(clip.get("fade_out_s", 0.02)))
            pcm = pcm * db_to_linear(clip.get("gain_db", 0.0))

            # Apply Interior Forge room acoustics if clip lives inside a known acoustic zone
            room_id = clip.get("room_id")
            if room_id and self.acoustics is not None and room_id in self.acoustics.zones:
                pcm, _ = self.acoustics.process_room_audio(
                    pcm,
                    room_id,
                    listener_room_id=listener_room_id,
                    mode=self.spec.data.get("acoustic_mode", "intermediate"),
                    overrides=clip.get("acoustic_overrides"),
                )

            # Apply 3D spatial rendering if clip has spatial coordinates and listener is defined
            pos = clip.get("position")
            if pos is not None and listener is not None:
                pcm, _ = self.spatial.render_emitter(
                    pcm,
                    pos,
                    listener,
                    clip_start_s=float(clip.get("start_s", 0.0)),
                    ref_dist=float(clip.get("ref_dist", 2.5)),
                    max_dist=float(clip.get("max_dist", 50.0)),
                    occlusion=float(clip.get("occlusion", 0.0)),
                )
            elif clip.get("pan", 0.0) != 0.0:
                pcm = apply_pan(pcm, clip["pan"])

            # Apply track gain + track pan
            pcm = pcm * db_to_linear(trk.get("gain_db", 0.0))
            if trk.get("pan", 0.0) != 0.0:
                pcm = apply_pan(pcm, trk["pan"])

            s0 = max(0, tb.seconds_to_samples(clip.get("start_s", 0.0)))
            if s0 >= n_total:
                continue
            take_n = min(len(pcm), n_total - s0)
            bus_name = trk.get("bus", "effects_bus")
            bus_buffers.setdefault(bus_name, np.zeros((n_total, 2), dtype=np.float32))
            bus_buffers[bus_name][s0:s0 + take_n] += pcm[:take_n]

        # Apply track gain automation curves if present on tracks
        for tid, trk in tracks.items():
            auto = trk.get("automation", {}).get("gain_db")
            if auto and trk.get("bus") in bus_buffers:
                g_curve = 10.0 ** (_eval_automation(auto, n_total, self.sr, 0.0) / 20.0)
                bus_buffers[trk["bus"]] *= g_curve[:, None]

        # Dialogue Intelligibility: envelope-following sidechain ducking on target buses
        sc = self.spec.data.get("sidechain", {})
        duck_applied = False
        if sc.get("enabled", True) and sc.get("source_bus") in bus_buffers:
            src_bus = bus_buffers[sc["source_bus"]]
            env = _envelope_follower(src_bus, self.sr, sc.get("attack_ms", 25.0), sc.get("release_ms", 240.0))
            thresh = db_to_linear(sc.get("threshold_db", -26.0))
            duck_lin = db_to_linear(sc.get("duck_db", -5.5))
            ratio_over = np.clip((env - thresh) / max(1e-5, thresh * 2.0), 0.0, 1.0)
            gain_mod = 1.0 - ratio_over * (1.0 - duck_lin)
            for tb_name in sc.get("target_buses", ()):
                if tb_name in bus_buffers:
                    bus_buffers[tb_name] *= gain_mod[:, None]
                    duck_applied = True

        master = np.zeros((n_total, 2), dtype=np.float32)
        bus_peaks = {}
        for bname, buf in bus_buffers.items():
            master += buf
            pk = float(np.max(np.abs(buf))) if len(buf) else 0.0
            bus_peaks[bname] = round(20.0 * float(np.log10(max(1e-6, pk))), 2)

        # Prevent hard clip on pre-master output while logging peak warning transparently
        pre_peak = float(np.max(np.abs(master))) if len(master) else 0.0
        soft_limited = False
        if pre_peak > 0.99:
            master = np.tanh(master * 0.92) * 0.98
            soft_limited = True

        target = Path(out_wav).resolve()
        save_audio(master, self.sr, target, fmt="wav", bit_depth=24, atomic=True)
        stats = measure_audio(target, sr=self.sr)

        return {
            "path": str(target),
            "duration_s": round(n_total / self.sr, 4),
            "bus_peaks_dbfs": bus_peaks,
            "sidechain_ducking_applied": duck_applied,
            "pre_master_soft_limited": soft_limited,
            "measured": stats,
            "render_seconds": round(time.perf_counter() - t0, 3),
        }


def sync_to_blender_vse(scene, project_spec):
    """Mirror Audio Forge timeline clips cleanly into Blender's native Video Sequence Editor."""
    if scene.sequence_editor is None:
        scene.sequence_editor_create()
    seq = scene.sequence_editor
    for s in list(seq.sequences_all):
        if s.type == "SOUND" and s.get("atelier_audio_strip"):
            seq.sequences.remove(s)

    fps = float(project_spec.data.get("fps", 24))
    track_channels = {"dialogue": 1, "foley": 2, "sfx": 3, "ambience": 4, "music": 5}
    created = []
    for idx, c in enumerate(project_spec.data.get("clips", [])):
        fp = Path(c["source_file"])
        if not fp.is_file():
            continue
        f_start = max(1, int(round(float(c.get("start_s", 0.0)) * fps)) + 1)
        ch = track_channels.get(c.get("track", "sfx"), 3)
        strip = seq.sequences.new_sound(name=f"AF_{c.get('id', idx)}", filepath=str(fp), channel=ch, frame_start=f_start)
        strip.volume = db_to_linear(c.get("gain_db", 0.0))
        strip["atelier_audio_strip"] = True
        created.append(strip.name)
    return created
