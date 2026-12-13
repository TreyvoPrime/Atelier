"""Audio Forge + ElevenLabs SFX 5-Stem Production Pipeline for Even Roses Die Official Opening (75.0s)."""
import json
from math import pi
import os
from pathlib import Path
import subprocess

import numpy as np

from audio.core import apply_fade, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.elevenlabs import ElevenLabsClient
from audio.mastering import MasteringEngine
from audio.spec import AudioProjectSpec
from audio.ui_panel import render_timeline_png


SR = 48000
DUR_S = 75.0
N_SAMPLES = int(round(DUR_S * SR))

MUSIC_MP3 = Path(r"C:\Users\trey2\Desktop\Even Roses Die\Audio\Beneath_The_Golden_Crown.mp3")
DIALOGUE_MANIFEST = Path(r"C:\Users\trey2\Desktop\Even Roses Die\Audio\Dialogue\voice_casting.json")
SFX_DIR = Path(r"C:\Users\trey2\Desktop\Even Roses Die\Audio\SFX")


def _load_env_key():
    env_p = Path(r"C:\Users\trey2\Atelier\.env")
    if env_p.is_file():
        for line in env_p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _mix_into(buf, pcm, start_s, gain_db=0.0, pan=0.0, fade_in_s=0.0, fade_out_s=0.0):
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


def _ensure_elevenlabs_sfx(client):
    """Generate authentic studio-grade sound effects & ambiences via ElevenLabs Sound Generation API."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "sfx_mountain_wind": (14.0, "Gentle sweeping alpine mountain valley wind blowing through pine forest trees at morning dawn, atmospheric peaceful outdoor wind, no voices"),
        "sfx_birds_morning": (12.0, "Peaceful morning songbirds chirping and soaring flock calls across an open green countryside valley at sunrise"),
        "sfx_market_crowd": (14.0, "Lively medieval European outdoor cobblestone town marketplace crowd background chatter, faint merchant voices, wooden crates, warm open-air town square atmosphere"),
        "sfx_carriage_hooves": (6.0, "Steady trotting horse hooves and creaking wooden spoked carriage wheels rolling across a cobblestone street, crisp foley recording"),
        "sfx_carriage_passby": (4.0, "Heavy wooden horse-drawn carriage and brisk horse hooves passing close right in front of the listener on stone cobbles from right to left"),
        "sfx_footsteps_stone": (6.0, "Single person walking calmly in leather boots across ancient stone cobblestone street, crisp clean outdoor footsteps"),
        "sfx_coins_handover": (2.5, "Small handful of copper and silver coins clinking softly in weathered hands then sliding onto rough wood"),
        "sfx_fountain_courtyard": (14.0, "Gentle soothing water pouring from an old stone courtyard fountain spout into a shallow stone basin with quiet open air breeze"),
        "sfx_cathedral_bells": (9.0, "Deep resonant antique bronze church cathedral bells tolling slowly across a distant medieval stone city, solemn reverberant tail"),
    }
    wavs = {}
    for name, (dur_s, prompt) in specs.items():
        mp3_p = SFX_DIR / f"{name}.mp3"
        wav_p = SFX_DIR / f"{name}.wav"
        if not wav_p.is_file():
            client.generate_sfx(prompt, mp3_p, duration_seconds=dur_s, prompt_influence=0.40, approved=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3_p), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(wav_p)], check=True)
            print(f"Generated ElevenLabs SFX: {name}.wav ({dur_s}s)")
        wavs[name] = str(wav_p)
    return wavs


def build_opening_audio(output_dir="build/even-roses-die/audio"):
    _load_env_key()
    out = Path(output_dir).resolve()
    stems_dir = out / "stems"
    stems_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out / "_sfx_cache"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    el_client = ElevenLabsClient(cache_dir=SFX_DIR / "_elevenlabs_cache")
    sfx_map = _ensure_elevenlabs_sfx(el_client)

    casting = json.loads(DIALOGUE_MANIFEST.read_text(encoding="utf-8"))
    lines = casting["lines"]

    narration_buf = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    dialogue_buf = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    music_buf = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    ambience_buf = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    foley_buf = np.zeros((N_SAMPLES, 2), dtype=np.float32)

    speech_schedule = [
        ("narration", "01_narrator_rexsomian", 2.15, 0.5, 0.0),
        ("narration", "02_narrator_radawn", 5.05, 0.8, 0.0),
        ("dialogue", "03_baker_bread", 13.60, -0.4, -0.20),
        ("dialogue", "06a_tax_overdue", 32.35, 0.6, 0.22),
        ("dialogue", "06b_merchant_plea", 34.55, 0.4, -0.25),
        ("dialogue", "06c_tax_crown", 40.50, 0.6, 0.22),
        ("dialogue", "08_boy_hope", 59.15, -0.6, -0.10),
    ]

    duck_windows = []
    clips_meta = []
    for track_kind, lid, t0, gdb, pan in speech_schedule:
        meta = lines[lid]
        pcm, _ = load_pcm(meta["wav"], target_sr=SR, target_channels=2)
        dur_line = len(pcm) / float(SR)
        buf = narration_buf if track_kind == "narration" else dialogue_buf
        _mix_into(buf, pcm, t0, gain_db=gdb, pan=pan, fade_in_s=0.02, fade_out_s=0.04)
        duck_windows.append((t0 - 0.15, t0 + dur_line + 0.22))
        clips_meta.append({
            "id": lid,
            "track": track_kind,
            "source_file": meta["wav"],
            "start_s": t0,
            "duration_s": round(dur_line, 3),
            "gain_db": gdb,
        })

    # Music Track: Beneath_The_Golden_Crown.mp3 (0..71.60s -> hard silence on petal touchdown -> 72.05..75.0s haunting piano decay)
    main_score_wav = tmp_dir / "crown_main_71s.wav"
    piano_end_wav = tmp_dir / "crown_piano_tail.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(MUSIC_MP3), "-ss", "0", "-t", "71.62", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(main_score_wav)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(MUSIC_MP3), "-ss", "79.6", "-t", "3.4", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(piano_end_wav)], check=True)

    main_score, _ = load_pcm(main_score_wav, target_sr=SR, target_channels=2)
    main_score = apply_fade(main_score, SR, fade_in_s=1.0, fade_out_s=0.015)
    _mix_into(music_buf, main_score, 0.0, gain_db=-3.5)

    piano_tail, _ = load_pcm(piano_end_wav, target_sr=SR, target_channels=2)
    piano_tail = apply_fade(piano_tail, SR, fade_in_s=0.04, fade_out_s=1.15)
    _mix_into(music_buf, piano_tail, 72.05, gain_db=+2.5)

    duck_env = np.ones(N_SAMPLES, dtype=np.float32)
    for d0, d1 in duck_windows:
        s0 = max(0, int(round(d0 * SR)))
        s1 = min(N_SAMPLES, int(round(d1 * SR)))
        ramp = min(int(0.25 * SR), (s1 - s0) // 3)
        target_g = db_to_linear(-5.2)
        seg_g = np.full(s1 - s0, target_g, dtype=np.float32)
        if ramp > 0:
            seg_g[:ramp] = np.linspace(1.0, target_g, ramp)
            seg_g[-ramp:] = np.linspace(target_g, 1.0, ramp)
        duck_env[s0:s1] = np.minimum(duck_env[s0:s1], seg_g)
    music_buf *= duck_env[:, None]
    clips_meta.append({"id": "Beneath_The_Golden_Crown_Main", "track": "music", "source_file": str(main_score_wav), "start_s": 0.0, "duration_s": 71.60, "gain_db": -3.5})
    clips_meta.append({"id": "Beneath_The_Golden_Crown_PianoReveal", "track": "music", "source_file": str(piano_end_wav), "start_s": 72.05, "duration_s": 2.95, "gain_db": 2.5})

    # ElevenLabs Environmental Ambience Stem
    pcm_wind, _ = load_pcm(sfx_map["sfx_mountain_wind"], SR, 2)
    pcm_birds, _ = load_pcm(sfx_map["sfx_birds_morning"], SR, 2)
    pcm_market, _ = load_pcm(sfx_map["sfx_market_crowd"], SR, 2)
    pcm_fountain, _ = load_pcm(sfx_map["sfx_fountain_courtyard"], SR, 2)

    _mix_into(ambience_buf, pcm_wind, 0.0, gain_db=-10.0, fade_in_s=1.0, fade_out_s=2.0)
    _mix_into(ambience_buf, pcm_birds, 0.6, gain_db=-8.5, fade_in_s=1.0, fade_out_s=2.2)
    _mix_into(ambience_buf, pcm_market, 12.8, gain_db=-7.0, fade_in_s=1.2, fade_out_s=2.5)  # Shots 03..04
    _mix_into(ambience_buf, pcm_wind, 28.0, gain_db=-13.5, fade_in_s=1.5, fade_out_s=2.0)   # Lower district breeze
    _mix_into(ambience_buf, pcm_wind, 41.0, gain_db=-14.5, fade_in_s=1.2, fade_out_s=2.0)   # Narrow alley wind
    _mix_into(ambience_buf, pcm_fountain, 53.0, gain_db=-9.5, fade_in_s=1.5, fade_out_s=1.0)
    _mix_into(ambience_buf, pcm_fountain[: int(7.0 * SR)], 65.0, gain_db=-11.5, fade_in_s=0.8, fade_out_s=0.02)

    # ElevenLabs Synchronized Foley & SFX Stem
    pcm_hooves, _ = load_pcm(sfx_map["sfx_carriage_hooves"], SR, 2)
    pcm_passby, _ = load_pcm(sfx_map["sfx_carriage_passby"], SR, 2)
    pcm_steps, _ = load_pcm(sfx_map["sfx_footsteps_stone"], SR, 2)
    pcm_coins, _ = load_pcm(sfx_map["sfx_coins_handover"], SR, 2)
    pcm_bells, _ = load_pcm(sfx_map["sfx_cathedral_bells"], SR, 2)

    _mix_into(foley_buf, pcm_hooves, 13.5, gain_db=-7.0, fade_in_s=0.4, fade_out_s=0.5)
    _mix_into(foley_buf, pcm_steps, 19.2, gain_db=-9.5, fade_in_s=0.3, fade_out_s=0.4)
    _mix_into(foley_buf, pcm_passby, 25.3, gain_db=-2.5, fade_in_s=0.2, fade_out_s=0.3)
    _mix_into(foley_buf, pcm_steps[: int(2.5 * SR)], 30.6, gain_db=-8.5, fade_in_s=0.2, fade_out_s=0.3)
    _mix_into(foley_buf, pcm_coins, 42.3, gain_db=-3.0, pan=-0.20, fade_in_s=0.05, fade_out_s=0.2)
    _mix_into(foley_buf, pcm_steps[: int(2.2 * SR)], 42.9, gain_db=-9.5, fade_in_s=0.2, fade_out_s=0.3)
    _mix_into(foley_buf, pcm_steps, 44.5, gain_db=-8.5, fade_in_s=0.3, fade_out_s=0.4)
    _mix_into(foley_buf, pcm_steps[: int(4.0 * SR)], 50.2, gain_db=-9.0, fade_in_s=0.2, fade_out_s=0.4)
    _mix_into(foley_buf, pcm_bells, 61.3, gain_db=-4.5, pan=0.18, fade_in_s=0.1, fade_out_s=1.0)

    # Hard absolute silence window (71.60s..72.00s) as rose petal touches stone + silence on amb/foley through Shot 10
    sil_0 = int(round(71.60 * SR))
    sil_1 = int(round(72.00 * SR))
    music_buf[sil_0:sil_1, :] = 0.0
    ambience_buf[sil_0:, :] = 0.0
    foley_buf[sil_0:, :] = 0.0

    # Subtle voice duck on ambience/foley for effortless speech clarity
    amb_duck = np.ones(N_SAMPLES, dtype=np.float32)
    for d0, d1 in duck_windows:
        s0, s1 = max(0, int(round(d0 * SR))), min(N_SAMPLES, int(round(d1 * SR)))
        amb_duck[s0:s1] = db_to_linear(-4.5)
    ambience_buf *= amb_duck[:, None]
    foley_buf *= amb_duck[:, None]

    # Export all 5 independent lossless 24-bit 48kHz stems
    stem_paths = {}
    for sname, sbuf in (
        ("narration", narration_buf),
        ("dialogue", dialogue_buf),
        ("music", music_buf),
        ("ambience", ambience_buf),
        ("foley_sfx", foley_buf),
    ):
        sp = stems_dir / f"{sname}.wav"
        save_audio(np.clip(sbuf, -0.99, 0.99), SR, sp)
        stem_paths[sname] = str(sp)

    pre_buf = narration_buf + dialogue_buf + music_buf + ambience_buf + foley_buf
    pre_path = out / "opening_premaster.wav"
    save_audio(np.clip(pre_buf, -0.98, 0.98), SR, pre_path)

    master = MasteringEngine().master(
        pre_path,
        out / "opening_master.wav",
        profile="online_video",
        eq_contour="cinematic_warm",
    )

    spec = AudioProjectSpec({
        "id": "even-roses-die-opening-75s",
        "fps": 24,
        "sample_rate": SR,
        "clips": clips_meta + [
            {"id": "el_mountain_wind", "track": "ambience", "source_file": sfx_map["sfx_mountain_wind"], "start_s": 0.0, "duration_s": 14.0},
            {"id": "el_market_crowd", "track": "ambience", "source_file": sfx_map["sfx_market_crowd"], "start_s": 12.8, "duration_s": 14.0},
            {"id": "el_fountain_courtyard", "track": "ambience", "source_file": sfx_map["sfx_fountain_courtyard"], "start_s": 53.0, "duration_s": 18.6},
            {"id": "el_carriage_passby", "track": "foley", "source_file": sfx_map["sfx_carriage_passby"], "start_s": 25.3, "duration_s": 4.0},
            {"id": "el_cathedral_bells", "track": "sfx", "source_file": sfx_map["sfx_cathedral_bells"], "start_s": 61.3, "duration_s": 9.0},
        ],
        "markers": [
            {"label": "Shot02_Radawn", "time_s": 5.0},
            {"label": "Shot03_Market", "time_s": 13.2},
            {"label": "Shot04_Privileged", "time_s": 19.0},
            {"label": "Shot05_CarriageWipe", "time_s": 25.5},
            {"label": "Shot06_TaxCollector", "time_s": 30.5},
            {"label": "Shot07_YoungBoy", "time_s": 44.0},
            {"label": "Shot08_Fountain", "time_s": 53.0},
            {"label": "Shot09_RosePetal", "time_s": 65.0},
            {"label": "Silence_PetalTouch", "time_s": 71.60},
            {"label": "Shot10_Title", "time_s": 72.0},
        ],
    })
    render_timeline_png(spec, out / "opening_audio_timeline.png")

    report = {
        "sfx_provider": "elevenlabs",
        "sfx_assets": sfx_map,
        "stems": stem_paths,
        "master": master,
        "speech_schedule": speech_schedule,
    }
    (out / "audio_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Mastered 75.0s ElevenLabs SFX + Dialogue + Crown Score (-14 LUFS target) -> {master['master_file']} (measured {master['post_master_measured']['integrated_lufs']} LUFS)")
    return report


if __name__ == "__main__":
    build_opening_audio()
