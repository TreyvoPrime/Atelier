"""Sound Effects Forge & Scene-Aware Foley Engine: procedural DSP synthesis, multi-layer effects, surface variations."""
from math import pi
from pathlib import Path
from random import Random

import numpy as np

from audio.core import apply_fade, apply_pan, biquad_filter, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.spec import AudioAssetSpec, stable_audio_id


SFX_CATEGORIES = (
    "footsteps",
    "clothing",
    "doors",
    "furniture",
    "mechanical",
    "environmental",
    "water",
    "wind",
    "weather",
    "vehicles",
    "creature",
    "transition",
    "magic",
    "object",
)

SURFACE_FOLEY_PARAMS = {
    "wood": {"low_hz": 165.0, "crunch_hz": 1200.0, "crunch_mix": 0.25, "dur_s": 0.16},
    "wooden_flooring": {"low_hz": 165.0, "crunch_hz": 1200.0, "crunch_mix": 0.25, "dur_s": 0.16},
    "stone": {"low_hz": 240.0, "crunch_hz": 2800.0, "crunch_mix": 0.35, "dur_s": 0.13},
    "cobblestone": {"low_hz": 260.0, "crunch_hz": 3100.0, "crunch_mix": 0.38, "dur_s": 0.12},
    "flagstone": {"low_hz": 235.0, "crunch_hz": 2650.0, "crunch_mix": 0.32, "dur_s": 0.13},
    "marble_flooring": {"low_hz": 320.0, "crunch_hz": 3400.0, "crunch_mix": 0.24, "dur_s": 0.11},
    "brick_pavement": {"low_hz": 245.0, "crunch_hz": 2900.0, "crunch_mix": 0.36, "dur_s": 0.13},
    "grass": {"low_hz": 110.0, "crunch_hz": 4200.0, "crunch_mix": 0.72, "dur_s": 0.21},
    "moss": {"low_hz": 90.0, "crunch_hz": 2400.0, "crunch_mix": 0.50, "dur_s": 0.18},
    "forest_floor": {"low_hz": 105.0, "crunch_hz": 4600.0, "crunch_mix": 0.85, "dur_s": 0.24},
    "gravel": {"low_hz": 180.0, "crunch_hz": 3600.0, "crunch_mix": 0.85, "dur_s": 0.22},
    "rocky_terrain": {"low_hz": 210.0, "crunch_hz": 3200.0, "crunch_mix": 0.62, "dur_s": 0.16},
    "packed_dirt": {"low_hz": 145.0, "crunch_hz": 2200.0, "crunch_mix": 0.55, "dur_s": 0.16},
    "loose_soil": {"low_hz": 120.0, "crunch_hz": 2600.0, "crunch_mix": 0.72, "dur_s": 0.20},
    "agricultural_field": {"low_hz": 115.0, "crunch_hz": 2900.0, "crunch_mix": 0.74, "dur_s": 0.20},
    "mud": {"low_hz": 135.0, "crunch_hz": 1400.0, "crunch_mix": 0.84, "dur_s": 0.26},
    "sand": {"low_hz": 100.0, "crunch_hz": 4400.0, "crunch_mix": 0.82, "dur_s": 0.22},
    "snow": {"low_hz": 125.0, "crunch_hz": 4800.0, "crunch_mix": 0.90, "dur_s": 0.25},
    "metal": {"low_hz": 460.0, "crunch_hz": 3200.0, "crunch_mix": 0.40, "dur_s": 0.24},
    "water": {"low_hz": 280.0, "crunch_hz": 1900.0, "crunch_mix": 0.78, "dur_s": 0.28},
    "carpet": {"low_hz": 95.0, "crunch_hz": 900.0, "crunch_mix": 0.45, "dur_s": 0.15},
}


def synthesize_sfx(kind, out_wav=None, *, surface="stone", seed=101, duration_s=None, pitch_jitter=True, sample_rate=48000):
    """Synthesize clean procedural sound effects in NumPy (zero paid API required) with deterministic variation."""
    rng = Random(seed)
    np_rng = np.random.default_rng(seed)
    sr = int(sample_rate)
    p_mult = rng.uniform(0.91, 1.09) if pitch_jitter else 1.0
    g_mult = rng.uniform(0.86, 1.05) if pitch_jitter else 1.0

    if kind == "footstep":
        sp = SURFACE_FOLEY_PARAMS.get(surface, SURFACE_FOLEY_PARAMS["stone"])
        dur = float(duration_s or sp["dur_s"])
        n = max(16, int(dur * sr))
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        body = np.sin(2.0 * pi * (sp["low_hz"] * p_mult * np.exp(-t * 14.0)) * t) * np.exp(-t * 26.0)
        noise = np_rng.normal(0.0, 1.0, n).astype(np.float32)
        crunch = biquad_filter(noise, sr, "bandpass", cutoff_hz=sp["crunch_hz"] * p_mult, q=1.4)[:, 0] * np.exp(-t * 20.0)
        if surface == "metal":
            ring = 0.32 * np.sin(2.0 * pi * 920.0 * p_mult * t) * np.exp(-t * 14.0)
            mono = 0.65 * body + sp["crunch_mix"] * crunch + ring
        elif surface == "water":
            splash_t = np.maximum(0.0, t - 0.025)
            mono = 0.35 * body + 0.75 * crunch * (1.0 - np.exp(-splash_t * 60.0)) * np.exp(-splash_t * 9.0)
        else:
            mono = 0.72 * body + sp["crunch_mix"] * crunch
        stereo = ensure_stereo(mono * 0.65 * g_mult)
    elif kind == "door":
        dur = float(duration_s or 0.42)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        thud = np.sin(2.0 * pi * 92.0 * p_mult * np.exp(-t * 8.0) * t) * np.exp(-t * 12.0)
        latch_t = np.maximum(0.0, t - 0.14)
        click = np.where(t > 0.14, np.sin(2.0 * pi * 1450.0 * latch_t) * np.exp(-latch_t * 75.0), 0.0)
        creak = 0.15 * np.sin(2.0 * pi * (260.0 + 45.0 * np.sin(18.0 * t)) * t) * np.exp(-t * 6.0)
        stereo = ensure_stereo((0.7 * thud + 0.35 * click + creak) * g_mult)
    elif kind == "impact":
        dur = float(duration_s or 0.55)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        sub = np.sin(2.0 * pi * (135.0 * np.exp(-t * 9.0) + 42.0) * t) * np.exp(-t * 7.5)
        crack = biquad_filter(np_rng.normal(0.0, 1.0, n).astype(np.float32), sr, "lowpass", cutoff_hz=2600.0)[:, 0] * np.exp(-t * 28.0)
        stereo = ensure_stereo(np.tanh(0.85 * sub + 0.55 * crack) * 0.85 * g_mult)
    elif kind in ("whoosh", "sword_swing"):
        dur = float(duration_s or 0.48)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        env = np.maximum(0.0, np.sin(pi * t / dur)) ** 1.6
        noise = biquad_filter(np_rng.normal(0.0, 1.0, n).astype(np.float32), sr, "bandpass", cutoff_hz=720.0 * p_mult, q=1.1)[:, 0]
        stereo = ensure_stereo(noise * env * 0.72 * g_mult)
    elif kind == "magic_chime":
        dur = float(duration_s or 1.35)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        freqs = (523.25 * p_mult, 659.25 * p_mult, 783.99 * p_mult, 1046.5 * p_mult)
        mono = sum(0.22 * np.sin(2.0 * pi * f * t + k * 0.4) * np.exp(-t * (2.2 + k * 0.4)) for k, f in enumerate(freqs))
        stereo = ensure_stereo(mono * g_mult)
    elif kind == "cloth_rustle":
        dur = float(duration_s or 0.28)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        env = np.sin(pi * t / dur)
        noise = biquad_filter(np_rng.normal(0.0, 1.0, n).astype(np.float32), sr, "highpass", cutoff_hz=1800.0)[:, 0]
        stereo = ensure_stereo(noise * env * 0.25 * g_mult)
    else:
        dur = float(duration_s or 0.25)
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, dtype=np.float32)
        mono = 0.45 * np.sin(2.0 * pi * 440.0 * p_mult * t) * np.exp(-t * 14.0)
        stereo = ensure_stereo(mono * g_mult)

    stereo = apply_fade(stereo, sr, fade_in_s=0.004, fade_out_s=min(0.04, len(stereo) / sr * 0.2))
    if out_wav is not None:
        save_audio(stereo, sr, out_wav, fmt="wav", bit_depth=24)
    return stereo, sr


class SfxLayerGraph:
    """Non-destructive layered sound-design recipe preserving editable component layers before bounce."""

    def __init__(self, preset_id="layered_sfx"):
        self.preset_id = preset_id
        self.layers = []

    def add_layer(self, *, kind="impact", source_file=None, surface="stone", offset_s=0.0, gain_db=0.0, pan=0.0, pitch_semitones=0.0, seed=101, duration_s=None):
        self.layers.append({
            "kind": kind,
            "source_file": str(source_file) if source_file else None,
            "surface": surface,
            "offset_s": float(offset_s),
            "gain_db": float(gain_db),
            "pan": float(pan),
            "pitch_semitones": float(pitch_semitones),
            "seed": int(seed),
            "duration_s": duration_s,
        })

    def render(self, out_wav=None, sr=48000):
        rendered_parts = []
        max_len = 1
        for lyr in self.layers:
            if lyr["source_file"]:
                pcm, _ = load_pcm(lyr["source_file"], target_sr=sr, target_channels=2)
            else:
                pcm, _ = synthesize_sfx(lyr["kind"], surface=lyr["surface"], seed=lyr["seed"], duration_s=lyr["duration_s"], sample_rate=sr)
            pcm = apply_pan(pcm * db_to_linear(lyr["gain_db"]), lyr["pan"])
            s0 = max(0, int(round(lyr["offset_s"] * sr)))
            rendered_parts.append((s0, pcm))
            max_len = max(max_len, s0 + len(pcm))

        mix = np.zeros((max_len, 2), dtype=np.float32)
        for s0, pcm in rendered_parts:
            mix[s0:s0 + len(pcm)] += pcm
        peak = float(np.max(np.abs(mix)))
        if peak > 0.96:
            mix *= 0.96 / peak
        if out_wav is not None:
            save_audio(mix, sr, out_wav, fmt="wav", bit_depth=24)
        return mix, sr


class FoleyEngine:
    """Ingests animation events & surface materials to place deterministic varied Foley clips."""

    def __init__(self, out_dir="build/audio-forge/foley", surface_map=None):
        self.out_dir = Path(out_dir).resolve()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        # Configurable mapping (production may swap surface -> custom WAV pools!)
        self.surface_map = dict(surface_map or {})
        self.generated_clips = []

    def resolve_events(self, events, *, fps=24, base_seed=700, sample_rate=48000):
        clips = []
        for idx, ev in enumerate(events):
            time_s = float(ev["time_s"]) if "time_s" in ev else float(ev.get("frame", 0)) / float(fps)
            kind = ev.get("kind", "footstep")
            surface = ev.get("surface", "stone")
            seed = base_seed + idx * 17
            wav_path = self.out_dir / f"foley_{idx:03d}_{kind}_{surface}.wav"

            pool = self.surface_map.get(surface) or self.surface_map.get(f"{kind}:{surface}")
            if pool:
                src = Path(pool[idx % len(pool)])
                pcm, sr = load_pcm(src, target_sr=sample_rate, target_channels=2)
                save_audio(pcm, sr, wav_path, fmt="wav", bit_depth=24)
            else:
                pcm, sr = synthesize_sfx(kind, wav_path, surface=surface, seed=seed, pitch_jitter=True, sample_rate=sample_rate)

            dur = len(pcm) / max(1, sample_rate)
            clips.append({
                "id": f"foley_clip_{idx:03d}",
                "track": "foley",
                "kind": kind,
                "surface": surface,
                "actor": ev.get("actor", ""),
                "start_s": round(time_s, 4),
                "duration_s": round(dur, 4),
                "source_file": str(wav_path),
                "position": ev.get("position"),
                "gain_db": float(ev.get("gain_db", 0.0)),
                "seed": seed,
            })
        self.generated_clips = clips
        return clips


def synthesize_footstep_sequence(footstep_events, duration_s, sample_rate=48000, seed=101):
    """Mix terrain-aware footstep events onto a clean stereo PCM buffer."""
    sr = int(sample_rate)
    total_n = max(sr, int(round(float(duration_s) * sr)))
    buf = np.zeros((total_n, 2), dtype=np.float32)
    for idx, ev in enumerate(footstep_events or ()):
        surf = ev.get("surface", "stone")
        t_s = max(0.0, float(ev.get("time_s", 0.0)))
        pcm, _ = synthesize_sfx("footstep", None, surface=surf, seed=seed + idx * 13, sample_rate=sr)
        i0 = int(round(t_s * sr))
        i1 = min(total_n, i0 + len(pcm))
        if i1 > i0:
            buf[i0:i1] += pcm[: i1 - i0]
    return np.clip(buf, -0.98, 0.98), sr
