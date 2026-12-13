"""Mastering Engine: ITU-R BS.1770 / EBU R128 measurement, delivery profiles, FFmpeg loudnorm, and export checks."""
import json
from pathlib import Path
import re
import subprocess

from audio.core import measure_audio, probe_audio, save_audio
from audio.spec import LOUDNESS_PROFILES


class MasteringEngine:
    """Transparent mastering preserving the pre-master mix and logging measured vs target results."""

    def master(
        self,
        pre_master_wav,
        out_path,
        *,
        profile="online_video",
        custom_target_lufs=None,
        custom_true_peak_dbtp=None,
        eq_contour="neutral",
        fmt=None,
    ):
        src = Path(pre_master_wav).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Pre-master mix not found: {src}")

        prof = dict(LOUDNESS_PROFILES.get(profile, LOUDNESS_PROFILES["online_video"]))
        target_i = float(custom_target_lufs if custom_target_lufs is not None else prof["target_lufs"])
        target_tp = float(custom_true_peak_dbtp if custom_true_peak_dbtp is not None else prof["true_peak_dbtp"])
        target_lra = float(prof.get("lra_target", 7.0))

        pre_stats = measure_audio(src)

        # Pass 1: measure FFmpeg loudnorm JSON thresholds on source (plus optional master EQ contour)
        eq_filters = []
        if eq_contour == "cinematic_warm":
            eq_filters = ["highpass=f=32", "equalizer=f=110:t=q:w=1.0:g=1.0", "equalizer=f=8500:t=q:w=1.2:g=-0.8"]
        elif eq_contour == "broadcast_clarity":
            eq_filters = ["highpass=f=45", "equalizer=f=3200:t=q:w=1.2:g=1.2"]
        else:
            eq_filters = ["highpass=f=28"]

        pre_chain = ",".join(eq_filters)
        p1_cmd = [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(src),
            "-af", f"{pre_chain},loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f", "null", "-",
        ]
        p1 = subprocess.run(p1_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        stderr_txt = p1.stderr.decode("utf-8", errors="replace")
        m_json = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_txt, re.S)

        target = Path(out_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        ext = (fmt or target.suffix.lstrip(".") or "wav").lower()
        codec_args = {
            "wav": ["-acodec", "pcm_s24le"],
            "flac": ["-acodec", "flac"],
            "mp3": ["-acodec", "libmp3lame", "-b:a", "320k"],
            "aac": ["-acodec", "aac", "-b:a", "256k"],
            "m4a": ["-acodec", "aac", "-b:a", "256k"],
            "ogg": ["-acodec", "libvorbis", "-q:a", "7"],
        }
        if ext not in codec_args:
            raise ValueError(f"Unsupported master export format: {ext}")

        if m_json:
            ln = json.loads(m_json.group(0))
            in_i = float(ln["input_i"])
            if -70.0 < in_i < 0.0:
                ln_filter = (
                    f"{pre_chain},loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
                    f":measured_I={ln['input_i']}:measured_LRA={ln['input_lra']}"
                    f":measured_TP={ln['input_tp']}:measured_thresh={ln['input_thresh']}"
                    f":offset={ln['target_offset']}:linear=true"
                )
            else:
                ln_filter = f"{pre_chain},alimiter=limit={target_tp}dB"
        else:
            ln_filter = f"{pre_chain},loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"

        # Safety ceiling brickwall limiter after loudnorm so true peaks never exceed ceiling
        full_filter = f"{ln_filter},alimiter=limit={max(-20.0, min(-0.1, target_tp))}dB:attack=3:release=50"
        p2_cmd = [
            "ffmpeg", "-v", "error", "-y", "-i", str(src),
            "-af", full_filter, "-ar", str(pre_stats["sample_rate"]), "-ac", "2",
            *codec_args[ext], str(target),
        ]
        subprocess.run(p2_cmd, check=True, timeout=60)

        post_stats = measure_audio(target, sr=pre_stats["sample_rate"])
        probe = probe_audio(target)
        return {
            "pre_master_file": str(src),
            "master_file": str(target),
            "profile": profile,
            "target": {"integrated_lufs": target_i, "true_peak_dbtp": target_tp, "standard": prof.get("standard", "Custom")},
            "pre_master_measured": pre_stats,
            "post_master_measured": post_stats,
            "probe": probe,
            "eq_contour": eq_contour,
            "lufs_delta_to_target": round(post_stats["integrated_lufs"] - target_i, 2),
        }
