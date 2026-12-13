"""ElevenLabs Dialogue Synthesis & 4-Stem Audio Master for Even Roses Die — Ep01 Part 01."""
import json
from math import pi
import os
from pathlib import Path
import subprocess

import numpy as np

from audio.core import apply_fade, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.elevenlabs import ElevenLabsClient
from audio.mastering import MasteringEngine


SR = 48000
ERD_AUDIO = Path(r"C:\Users\trey2\Desktop\Even Roses Die\Audio")
MUSIC_MP3 = ERD_AUDIO / "Beneath_The_Golden_Crown.mp3"
MUSIC_ALT = Path(r"C:\Users\trey2\Desktop\Cosmos of Stone\medieval-background-351307.mp3")

VOICE_CAST = {
    "narrator": ("Narraror - Even Roses Die", "nIGrFPDPsxPwmMuFZHz0", {"stability": 0.65, "similarity_boost": 0.80}),
    "vendor": ("Baker - Even Roses Die", "w4ad2vpUCfOBOJdc42Ll", {"stability": 0.50, "similarity_boost": 0.78}),
    "customer": ("Elderly Merchant - Even Roses Die", "fNdptYgGsykReudVpfQd", {"stability": 0.52, "similarity_boost": 0.78}),
    "doyle": ("Young Boy - Even Roses Die", "p3N3ZDnQjQYyxcGZSVLj", {"stability": 0.48, "similarity_boost": 0.80}),
    "officer": ("Secret Police #1 - BC Even Roses Die", "0qQTyvG2FJUD7zw06zg1", {"stability": 0.72, "similarity_boost": 0.82}),
}

SCRIPT_LINES = [
    ("p01_01_narrator_intro", "narrator", "Radawn. The capital of Rexsomian and the largest city in the empire. For generations, people have traveled here in search of opportunity, prosperity, and a better life.", 5.0, 0.0, 0.0),
    ("p01_02_vendor_fresh", "vendor", "Fresh bread! Baked this morning!", 20.0, -0.18, 0.5),
    ("p01_03_customer_ask", "customer", "How much for two?", 24.5, 0.20, 0.0),
    ("p01_04_vendor_price", "vendor", "Four copper.", 27.2, -0.18, 0.0),
    ("p01_05_customer_shock", "customer", "Four? It was three last week!", 29.4, 0.20, 0.2),
    ("p01_06_vendor_guild", "vendor", "Take it up with the merchants' guild, not me.", 32.5, -0.18, 0.0),
    ("p01_07_doyle_sir", "doyle", "Sir?", 47.0, 0.05, -0.5),
    ("p01_08_doyle_leftover", "doyle", "Do you have anything left over from yesterday?", 49.2, 0.05, -0.5),
    ("p01_09_vendor_money", "vendor", "You have money?", 53.6, -0.18, 0.0),
    ("p01_10_vendor_move", "vendor", "Then move along. You're blocking my customers.", 56.5, -0.18, 0.3),
    ("p01_11_doyle_plea", "doyle", "Just a little piece. Please.", 60.8, 0.05, -0.5),
    ("p01_12_vendor_dismiss", "vendor", "I said move.", 63.8, -0.18, 0.5),
    ("p01_13_vendor_hey", "vendor", "Hey! That boy!", 66.8, -0.18, 1.0),
    ("p01_14_officer_stop", "officer", "Stop!", 70.2, 0.25, 1.5),
    ("p01_15_doyle_sorry1", "doyle", "Sorry! Sorry!", 75.5, 0.0, 0.5),
    ("p01_16_doyle_hungry", "doyle", "Please! I was just hungry!", 93.0, -0.15, 0.2),
    ("p01_17_officer_arrest", "officer", "You're under arrest for defying the laws of the empire.", 96.5, 0.20, 0.8),
    ("p01_18_doyle_sorry2", "doyle", "I'm sorry! I'll give it back!", 101.8, -0.15, 0.4),
]


def _load_env():
    env_p = Path(r"C:\Users\trey2\Atelier\.env")
    if env_p.is_file():
        for line in env_p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _mix_into(buf, pcm, start_s, gain_db=0.0, pan=0.0, fade_in_s=0.02, fade_out_s=0.04):
    arr = ensure_stereo(pcm).copy()
    if fade_in_s > 0.0 or fade_out_s > 0.0:
        arr = apply_fade(arr, SR, fade_in_s=fade_in_s, fade_out_s=fade_out_s)
    lin = db_to_linear(gain_db)
    pan_c = max(-1.0, min(1.0, float(pan)))
    ang = (pan_c + 1.0) * (pi * 0.25)
    g_l = lin if abs(pan_c) < 1e-4 else lin * float(np.cos(ang)) * (2.0 ** 0.5) * 0.7071
    g_r = lin if abs(pan_c) < 1e-4 else lin * float(np.sin(ang)) * (2.0 ** 0.5) * 0.7071
    i0 = max(0, int(round(start_s * SR)))
    i1 = min(len(buf), i0 + len(arr))
    if i1 > i0:
        seg = arr[: i1 - i0]
        buf[i0:i1, 0] += seg[:, 0] * g_l
        buf[i0:i1, 1] += seg[:, 1] * g_r


def build_part01_audio(out_dir=r"C:\Users\trey2\Atelier\build\erd-ep01-part01\audio"):
    _load_env()
    out = Path(out_dir).resolve()
    lines_dir = out / "dialogue_lines"
    stems_dir = out / "stems"
    lines_dir.mkdir(parents=True, exist_ok=True)
    stems_dir.mkdir(parents=True, exist_ok=True)

    client = ElevenLabsClient(cache_dir=ERD_AUDIO / "Dialogue" / "_part01_cache")

    voice_manifest = {}
    recorded_lines = []
    cur_min_s = 0.0
    duck_windows = []

    # Generate all 18 lines sequentially, adjusting start_s upward only if previous line runs longer
    for lid, role, text, target_s, pan, gdb in SCRIPT_LINES:
        vname, vid, vset = VOICE_CAST[role]
        mp3_p = lines_dir / f"{lid}.mp3"
        wav_p = lines_dir / f"{lid}.wav"
        if not wav_p.is_file():
            client.generate_speech(vid, text, mp3_p, model_id="eleven_multilingual_v2", voice_settings=vset, approved=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3_p), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(wav_p)], check=True)
        pcm, _ = load_pcm(wav_p, target_sr=SR, target_channels=2)
        dur_s = round(len(pcm) / float(SR), 3)
        actual_s = max(float(target_s), cur_min_s + 0.25)
        cur_min_s = actual_s + dur_s

        voice_manifest[role] = {"voice_name": vname, "voice_id": vid, "settings": vset}
        recorded_lines.append({
            "line_id": lid,
            "character": role,
            "voice_name": vname,
            "voice_id": vid,
            "text": text,
            "start_s": round(actual_s, 3),
            "duration_s": dur_s,
            "end_s": round(actual_s + dur_s, 3),
            "pan": pan,
            "gain_db": gdb,
            "wav": str(wav_p),
            "approved": True,
        })
        duck_windows.append((max(0.0, actual_s - 0.15), actual_s + dur_s + 0.25))

    # Reserve at least 120.0s runtime (+ end title breathing room)
    total_dur = max(120.0, round(max(116.0, cur_min_s + 14.0), 2))
    n_samples = int(round(total_dur * SR))

    dial_buf = np.zeros((n_samples, 2), dtype=np.float32)
    mus_buf = np.zeros((n_samples, 2), dtype=np.float32)
    amb_buf = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_buf = np.zeros((n_samples, 2), dtype=np.float32)

    # 1. Dialogue Track
    for rec in recorded_lines:
        pcm, _ = load_pcm(rec["wav"], target_sr=SR, target_channels=2)
        _mix_into(dial_buf, pcm, rec["start_s"], gain_db=rec["gain_db"], pan=rec["pan"])

    # 2. Ambience Track (City -> Marketplace -> Woodland -> Quiet Pedal Silence)
    for fname, t0, t1, gdb in (
        ("sfx_cathedral_bells.wav", 0.0, 14.0, -14.0),
        ("sfx_birds_morning.wav", 0.5, 22.0, -16.0),
        ("sfx_market_crowd.wav", 18.0, 66.0, -15.5),
        ("sfx_fountain_courtyard.wav", 18.0, 66.0, -18.5),
        ("sfx_mountain_wind.wav", 86.0, total_dur - 4.0, -17.0),
    ):
        fp = ERD_AUDIO / "SFX" / fname
        if fp.is_file():
            pcm, _ = load_pcm(fp, target_sr=SR, target_channels=2)
            pos = t0
            while pos < t1:
                _mix_into(amb_buf, pcm, pos, gain_db=gdb, fade_in_s=0.4, fade_out_s=0.6)
                pos += max(1.0, len(pcm) / float(SR) - 0.8)

    # 3. Foley / SFX Track (Hooves, footsteps during pursuit & arrest)
    for fname, t0, gdb, pan in (
        ("sfx_carriage_hooves.wav", 8.0, -11.0, -0.2),
        ("sfx_footsteps_stone.wav", 71.0, -9.0, 0.0),
        ("sfx_footsteps_stone.wav", 77.0, -8.5, 0.1),
        ("sfx_coins_handover.wav", 27.0, -12.0, 0.0),
    ):
        fp = ERD_AUDIO / "SFX" / fname
        if fp.is_file():
            pcm, _ = load_pcm(fp, target_sr=SR, target_channels=2)
            _mix_into(sfx_buf, pcm, t0, gain_db=gdb, pan=pan)

    # 4. Musical Underscore (Empire brass warmth -> drops softly for Doyle -> tension pulse -> title theme)
    mpath = MUSIC_MP3 if MUSIC_MP3.is_file() else MUSIC_ALT
    if mpath.is_file():
        m_pcm, _ = load_pcm(mpath, target_sr=SR, target_channels=2)
        _mix_into(mus_buf, m_pcm, 0.0, gain_db=-16.0, fade_in_s=1.0, fade_out_s=3.0)
        # Re-enter quietly for title reveal at end
        title_t = max(112.0, total_dur - 7.0)
        _mix_into(mus_buf, m_pcm[: int(8.0 * SR)], title_t, gain_db=-14.0, fade_in_s=0.8, fade_out_s=1.2)

    # Apply dialogue ducking (-7 dB on music & ambience during active speech)
    duck_env = np.ones(n_samples, dtype=np.float32)
    for t_a, t_b in duck_windows:
        i0 = max(0, int(round(t_a * SR)))
        i1 = min(n_samples, int(round(t_b * SR)))
        if i1 > i0:
            duck_env[i0:i1] = 0.45
    mus_buf *= duck_env[:, None]
    amb_buf *= duck_env[:, None]

    # Silence gap on petal impact (~4s before title music)
    pet_sil_0 = int(round(max(106.0, total_dur - 12.0) * SR))
    pet_sil_1 = int(round(max(111.0, total_dur - 7.5) * SR))
    if pet_sil_1 > pet_sil_0:
        amb_buf[pet_sil_0:pet_sil_1] *= 0.12

    stems = {
        "dialogue": stems_dir / "dialogue_stem.wav",
        "music": stems_dir / "music_stem.wav",
        "ambience": stems_dir / "ambience_stem.wav",
        "sfx": stems_dir / "sfx_stem.wav",
    }
    for key, arr in (("dialogue", dial_buf), ("music", mus_buf), ("ambience", amb_buf), ("sfx", sfx_buf)):
        save_audio(arr, SR, stems[key])

    master = np.tanh((dial_buf + mus_buf + amb_buf + sfx_buf) * 0.92).astype(np.float32)
    master_wav = out / "part01_master.wav"
    save_audio(master, SR, master_wav)

    (out / "part01_voice_manifest.json").write_text(json.dumps({"cast": voice_manifest, "lines": recorded_lines}, indent=2), encoding="utf-8")
    (out / "part01_audio_timeline.json").write_text(
        json.dumps({"total_duration_sec": total_dur, "sample_rate": SR, "stems": {k: str(v) for k, v in stems.items()}, "master_wav": str(master_wav)}, indent=2),
        encoding="utf-8",
    )
    return {"total_duration_sec": total_dur, "line_count": len(recorded_lines), "master_wav": str(master_wav)}


if __name__ == "__main__":
    print(json.dumps(build_part01_audio(), indent=2))
