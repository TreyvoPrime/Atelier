"""Acoustic Intelligence: Interior Forge metadata ingestion, separate acoustic profiles, ER/FDN reverb, and IR convolution."""
import hashlib
import json
from math import exp
from pathlib import Path

import numpy as np

from audio.core import biquad_filter, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.spatial import compute_portal_occlusion


# Acoustic properties intentionally kept separate from visual shader roughness
ACOUSTIC_MATERIAL_PRESETS = {
    "stone": {"absorption": 0.04, "scatter": 0.35, "hf_damping": 0.18},
    "concrete": {"absorption": 0.03, "scatter": 0.25, "hf_damping": 0.15},
    "wood": {"absorption": 0.12, "scatter": 0.45, "hf_damping": 0.40},
    "fabric": {"absorption": 0.58, "scatter": 0.65, "hf_damping": 0.72},
    "carpet": {"absorption": 0.48, "scatter": 0.70, "hf_damping": 0.68},
    "glass": {"absorption": 0.06, "scatter": 0.10, "hf_damping": 0.12},
    "metal": {"absorption": 0.04, "scatter": 0.20, "hf_damping": 0.10},
}


def generate_room_impulse_response(dimensions_m, rt60_s=0.9, pre_delay_ms=12.0, hf_damping=0.45, sr=48000, seed=303):
    """Synthesize a stereo early-reflection + exponentially decaying diffuse tail Impulse Response."""
    w, l, h = [max(1.5, float(v)) for v in dimensions_m]
    rt60 = max(0.12, min(4.5, float(rt60_s)))
    ir_len = max(int(0.25 * sr), int(round((rt60 * 1.15 + pre_delay_ms * 0.001) * sr)))
    np_rng = np.random.default_rng(seed)

    ir = np.zeros((ir_len, 2), dtype=np.float32)
    # Direct impulse at t=0
    ir[0] = (1.0, 1.0)

    # First-order wall/floor/ceiling mirror image early reflection taps
    c_sound = 343.0
    taps = (
        (w * 0.5 / c_sound, 0.34, 0.26),
        (w * 0.55 / c_sound, 0.25, 0.34),
        (l * 0.5 / c_sound, 0.28, 0.28),
        (h * 0.55 / c_sound, 0.22, 0.22),
        ((w + l) * 0.38 / c_sound, 0.18, 0.16),
    )
    for delay_s, gl, gr in taps:
        idx = min(ir_len - 1, max(1, int(round((delay_s + pre_delay_ms * 0.001) * sr))))
        ir[idx, 0] += gl * 0.45
        ir[idx, 1] += gr * 0.45

    # Exponentially decaying diffuse reverb tail: -60 dB at t = rt60
    pd_samps = max(1, int(round(pre_delay_ms * 0.001 * sr)))
    n_tail = ir_len - pd_samps
    if n_tail > 10:
        t = np.linspace(0.0, n_tail / sr, n_tail, dtype=np.float32)
        decay = np.exp(-6.9078 * t / rt60)
        noise = np_rng.normal(0.0, 1.0, (n_tail, 2)).astype(np.float32)
        lp_hz = max(1400.0, 11500.0 * (1.0 - max(0.0, min(0.85, float(hf_damping)))))
        tail = biquad_filter(noise, sr, "lowpass", cutoff_hz=lp_hz) * decay[:, None]
        ir[pd_samps:] += tail * 0.095

    return ir.astype(np.float32)


def convolve_ir(pcm, ir_pcm):
    """Fast FFT overlap-add stereo convolution in NumPy."""
    sig = ensure_stereo(pcm)
    ir = ensure_stereo(ir_pcm)
    n_out = len(sig) + len(ir) - 1
    n_fft = 1 << (n_out - 1).bit_length()
    out = np.zeros((n_out, 2), dtype=np.float32)
    for ch in range(2):
        S = np.fft.rfft(sig[:, ch], n=n_fft)
        H = np.fft.rfft(ir[:, ch], n=n_fft)
        out[:, ch] = np.fft.irfft(S * H, n=n_fft)[:n_out].astype(np.float32)
    return out


class AcousticIntelligence:
    """Ingests Interior Forge acoustic contracts, caches zone IRs, and processes room/doorway acoustics."""

    def __init__(self, cache_dir="build/audio-forge/acoustics-cache", sample_rate=48000):
        self.cache_dir = Path(cache_dir).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.sample_rate = int(sample_rate)
        self.zones = {}  # room_id -> zone config

    def load_interior_contract(self, contract):
        """Import Interior Forge acoustic_contract (v1) and detect modified room/door caches."""
        if not isinstance(contract, dict) or contract.get("schema_version") != 1:
            raise ValueError("Expected valid Interior Forge acoustic_contract (schema_version == 1)")
        new_zones = {}
        invalidated = []
        for z in contract.get("acoustic_zones", []):
            rid = z["room_id"]
            sig = hashlib.sha256(json.dumps({
                "dims": z["dimensions_m"],
                "rt60": z["rt60_estimate_s"],
                "params": z["parameters"],
                "openings": z["openings"],
            }, sort_keys=True).encode("utf-8")).hexdigest()
            old = self.zones.get(rid)
            if old and old.get("cache_sig") != sig:
                invalidated.append(rid)
            new_zones[rid] = {**z, "cache_sig": sig}
        self.zones = new_zones
        return {"loaded_zones": len(self.zones), "invalidated_zones": invalidated}

    def get_zone_reverb_params(self, room_id, overrides=None):
        z = self.zones.get(room_id)
        if z is None:
            raise ValueError(f"Unknown acoustic zone: {room_id}")
        p = z["parameters"]
        params = {
            "room_id": room_id,
            "dimensions_m": list(z["dimensions_m"]),
            "rt60_s": float(z["rt60_estimate_s"]),
            "pre_delay_ms": round(max(4.0, min(35.0, max(z["dimensions_m"]) * 1.4)), 2),
            "hf_damping": float(p.get("hf_damping", 0.45)),
            "wet_dry": round(min(0.45, 0.14 + float(p.get("late_reverb_gain", 0.45)) * 0.25), 3),
            "accuracy_mode": "geometry_informed_ir_approximation",
        }
        if overrides:
            params.update(overrides)
        return params

    def process_room_audio(self, pcm, room_id, *, listener_room_id=None, mode="intermediate", custom_ir_path=None, overrides=None):
        """Apply room reverb (basic/intermediate/advanced) + doorway occlusion transition cleanly."""
        arr = ensure_stereo(pcm)
        z = self.zones[room_id]
        rp = self.get_zone_reverb_params(room_id, overrides=overrides)

        if custom_ir_path is not None and mode == "advanced":
            ir, _ = load_pcm(custom_ir_path, target_sr=self.sample_rate, target_channels=2)
        else:
            ir_wav = self.cache_dir / f"ir_{room_id}_{z['cache_sig'][:12]}.wav"
            if ir_wav.is_file():
                ir, _ = load_pcm(ir_wav, target_sr=self.sample_rate, target_channels=2)
            else:
                ir = generate_room_impulse_response(
                    rp["dimensions_m"],
                    rt60_s=rp["rt60_s"],
                    pre_delay_ms=rp["pre_delay_ms"],
                    hf_damping=rp["hf_damping"],
                    sr=self.sample_rate,
                )
                save_audio(ir, self.sample_rate, ir_wav, fmt="wav", bit_depth=24)

        wet = convolve_ir(arr, ir)[:len(arr)]
        wet_mix = float(rp["wet_dry"]) if mode != "basic" else float(rp["wet_dry"]) * 0.7
        blended = arr * (1.0 - wet_mix) + wet * wet_mix

        occ = compute_portal_occlusion(None, None, room_openings=z.get("openings", []), source_room_id=room_id, listener_room_id=listener_room_id)
        if occ > 0.0:
            blended = biquad_filter(blended, self.sample_rate, "lowpass", cutoff_hz=max(900.0, 14000.0 * (1.0 - occ))) * (1.0 - 0.65 * occ)

        return blended.astype(np.float32), {"zone": room_id, "occlusion": occ, "mode": mode, **rp}
