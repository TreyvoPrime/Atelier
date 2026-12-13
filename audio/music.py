"""Music Workspace: multi-stem arrangement, BPM/beat grids, narrative cues, provenance/licensing, and scratch underscore."""
from math import pi
from pathlib import Path

import numpy as np

from audio.core import apply_fade, biquad_filter, db_to_linear, ensure_stereo, load_pcm, save_audio


class MusicCueSheet:
    """Tempo-aware multitrack music cue organizer with strict license and provenance tracking."""

    def __init__(self, bpm=110.0, beats_per_bar=4):
        self.bpm = max(30.0, float(bpm))
        self.beats_per_bar = max(1, int(beats_per_bar))
        self.cues = []
        self.stems = []
        self.licenses = {}

    def beats_to_seconds(self, beats):
        return float(beats) * (60.0 / self.bpm)

    def bars_to_seconds(self, bars):
        return self.beats_to_seconds(float(bars) * self.beats_per_bar)

    def snap_to_beat(self, time_s):
        sec_per_beat = 60.0 / self.bpm
        return round(round(float(time_s) / sec_per_beat) * sec_per_beat, 4)

    def register_license(self, stem_id, *, composer="Studio Composer", source="original", license_name="production_exclusive", commercial_allowed=True, redistribution_allowed=False):
        self.licenses[stem_id] = {
            "stem_id": stem_id,
            "composer": composer,
            "source": source,
            "license": license_name,
            "commercial_allowed": bool(commercial_allowed),
            "redistribution_allowed": bool(redistribution_allowed),
        }
        return self.licenses[stem_id]

    def add_cue_marker(self, label, *, beat=None, time_s=None, event_type="emotional_shift"):
        t = float(time_s) if time_s is not None else self.beats_to_seconds(beat or 0.0)
        cue = {"label": label, "time_s": round(t, 4), "beat": round(t * self.bpm / 60.0, 3), "event_type": event_type}
        self.cues.append(cue)
        return cue

    def add_stem(self, stem_id, audio_file, *, start_s=0.0, start_beat=None, gain_db=0.0, role="melody", fade_in_s=0.25, fade_out_s=0.45, license_info=None):
        t0 = self.beats_to_seconds(start_beat) if start_beat is not None else float(start_s)
        if license_info:
            self.register_license(stem_id, **license_info)
        elif stem_id not in self.licenses:
            self.register_license(stem_id)
        entry = {
            "id": stem_id,
            "track": "music",
            "role": role,
            "source_file": str(Path(audio_file).resolve()),
            "start_s": round(t0, 4),
            "gain_db": float(gain_db),
            "fade_in_s": float(fade_in_s),
            "fade_out_s": float(fade_out_s),
            "license": self.licenses[stem_id],
        }
        self.stems.append(entry)
        return entry


def synthesize_underscore_stem(out_wav, *, role="pad", bpm=110.0, duration_s=6.0, root_hz=220.0, intensity=0.55, sample_rate=48000):
    """Generate clean copyright-free harmonic temp underscore stems (pad/bass/pulse) synced to exact BPM."""
    sr = int(sample_rate)
    n = max(sr // 2, int(round(duration_s * sr)))
    t = np.linspace(0.0, duration_s, n, dtype=np.float32)
    beat_dur = 60.0 / max(30.0, float(bpm))
    # Progression ratios (i - VI - III - VII minor feel)
    chords = ((1.0, 1.1892, 1.4983), (0.7937, 1.0, 1.1892), (1.1892, 1.4983, 1.7818), (0.8909, 1.1225, 1.3348))
    bar_dur = beat_dur * 4.0

    sig = np.zeros(n, dtype=np.float32)
    for b_idx, t_val in enumerate(np.arange(0.0, duration_s, bar_dur)):
        i0 = int(t_val * sr)
        i1 = min(n, int((t_val + bar_dur) * sr))
        if i1 <= i0:
            continue
        dt = t[i0:i1] - t_val
        ratios = chords[b_idx % len(chords)]
        if role == "bass":
            f = root_hz * 0.5 * ratios[0]
            seg = 0.45 * np.sin(2.0 * pi * f * dt) * np.exp(-dt * 0.85)
        elif role == "pulse":
            seg = np.zeros(i1 - i0, dtype=np.float32)
            for k in range(4):
                p0 = int(k * beat_dur * sr)
                p1 = min(len(seg), p0 + int(0.18 * sr))
                if p1 > p0:
                    pdt = np.linspace(0.0, (p1 - p0) / sr, p1 - p0, dtype=np.float32)
                    seg[p0:p1] += 0.35 * np.sin(2.0 * pi * (root_hz * ratios[k % 3]) * pdt) * np.exp(-pdt * 12.0)
        else:
            seg = sum(0.20 * np.sin(2.0 * pi * (root_hz * r) * dt + k * 0.5) for k, r in enumerate(ratios))
            env = np.maximum(0.0, np.sin(pi * np.linspace(0.0, 1.0, i1 - i0, dtype=np.float32))) ** 0.35
            seg *= env
        sig[i0:i1] = seg

    stereo = ensure_stereo(sig * max(0.05, min(1.0, float(intensity))))
    if role == "pad":
        stereo = biquad_filter(stereo, sr, "lowpass", cutoff_hz=1850.0)
    stereo = apply_fade(stereo, sr, fade_in_s=0.18, fade_out_s=0.35)
    target = Path(out_wav).resolve()
    save_audio(stereo, sr, target, fmt="wav", bit_depth=24)
    return {"path": str(target), "role": role, "bpm": bpm, "duration_s": round(n / sr, 3), "provider": "local_harmonic_sketch"}
