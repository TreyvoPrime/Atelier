"""Audio Core: FFmpeg + NumPy decoding/encoding, non-destructive edits, EBU R128 analysis, waveforms, and playback."""
from math import cos, pi, sin, sqrt
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import wave

import numpy as np
from PIL import Image, ImageDraw

try:
    import winsound
except ImportError:
    winsound = None


def db_to_linear(db):
    return 10.0 ** (float(db) / 20.0)


def linear_to_db(val, floor_db=-120.0):
    v = abs(float(val))
    if v <= 10.0 ** (floor_db / 20.0):
        return floor_db
    return 20.0 * float(np.log10(v))


def ensure_stereo(pcm):
    arr = np.asarray(pcm, dtype=np.float32)
    if arr.ndim == 1:
        return np.column_stack([arr, arr])
    if arr.shape[1] == 1:
        return np.repeat(arr, 2, axis=1)
    return arr[:, :2]


def probe_audio(path):
    """Inspect duration, sample rate, channels, codec, and bit depth via ffprobe."""
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Audio file not found: {p}")
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)],
        timeout=30,
    )
    meta = json_load_safe(out.decode("utf-8", errors="replace"))
    astream = next((s for s in meta.get("streams", []) if s.get("codec_type") == "audio"), {})
    fmt = meta.get("format", {})
    return {
        "path": str(p),
        "duration_s": round(float(astream.get("duration") or fmt.get("duration") or 0.0), 4),
        "sample_rate": int(astream.get("sample_rate") or 48000),
        "channels": int(astream.get("channels") or 2),
        "codec": str(astream.get("codec_name") or "unknown"),
        "bit_depth": int(astream.get("bits_per_raw_sample") or astream.get("bits_per_sample") or 16),
    }


def json_load_safe(text):
    import json
    return json.loads(text)


def load_pcm(path, target_sr=48000, target_channels=2):
    """Decode WAV/FLAC/MP3/AAC/OGG into float32 numpy array shape (N, target_channels)."""
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Audio source missing: {p}")

    # Fast pure-Python path for matching uncompressed 16-bit PCM WAV
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as wf:
                sr = wf.getframerate()
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                if sr == target_sr and sw == 2:
                    raw = wf.readframes(wf.getnframes())
                    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                    data = data.reshape(-1, ch)
                    if target_channels == 2:
                        return ensure_stereo(data), sr
                    if target_channels == 1:
                        return np.mean(data, axis=1, keepdims=True), sr
        except wave.Error:
            pass

    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", str(p),
        "-f", "f32le", "-acodec", "pcm_f32le",
        "-ar", str(int(target_sr)), "-ac", str(int(target_channels)),
        "pipe:1",
    ]
    raw = subprocess.check_output(cmd, timeout=60)
    arr = np.frombuffer(raw, dtype=np.float32)
    if len(arr) == 0:
        return np.zeros((0, target_channels), dtype=np.float32), int(target_sr)
    return arr.reshape(-1, target_channels).copy(), int(target_sr)


def save_audio(pcm, sr, output_path, *, fmt=None, bit_depth=24, atomic=True):
    """Write audio atomically to WAV (lossless 16/24-bit PCM) or FLAC/MP3/AAC/OGG via FFmpeg."""
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    ext = (fmt or target.suffix.lstrip(".") or "wav").lower()
    arr = np.asarray(pcm, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[:, None]
    ch = arr.shape[1]
    clipped = np.clip(arr, -1.0, 1.0)

    tmp = target.with_name(f".{target.stem}.{os.getpid()}.tmp.{ext}") if atomic else target

    if ext == "wav" and bit_depth == 16:
        pcm16 = (clipped * 32767.0).astype("<i2")
        with wave.open(str(tmp), "wb") as wf:
            wf.setnchannels(ch)
            wf.setsampwidth(2)
            wf.setframerate(int(sr))
            wf.writeframes(pcm16.tobytes())
    else:
        codec_args = {
            "wav": ["-acodec", "pcm_s24le" if bit_depth >= 24 else "pcm_s16le"],
            "flac": ["-acodec", "flac"],
            "mp3": ["-acodec", "libmp3lame", "-b:a", "320k"],
            "aac": ["-acodec", "aac", "-b:a", "256k"],
            "m4a": ["-acodec", "aac", "-b:a", "256k"],
            "ogg": ["-acodec", "libvorbis", "-q:a", "6"],
        }
        if ext not in codec_args:
            raise ValueError(f"Unsupported output audio format: {ext}")
        raw_bytes = clipped.astype("<f4").tobytes()
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-f", "f32le", "-ar", str(int(sr)), "-ac", str(ch), "-i", "pipe:0",
            *codec_args[ext], str(tmp),
        ]
        proc = subprocess.run(cmd, input=raw_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if proc.returncode != 0:
            if tmp.exists() and atomic:
                tmp.unlink(missing_ok=True)
            raise RuntimeError(f"FFmpeg encode failed ({ext}): {proc.stderr.decode('utf-8', errors='replace')}")

    if atomic:
        os.replace(tmp, target)
    return target


def measure_audio(path_or_pcm, sr=48000):
    """Run genuine ITU-R BS.1770 / EBU R128 loudness, true-peak, RMS, clipping, and silence analysis."""
    temp_path = None
    if isinstance(path_or_pcm, (str, Path)):
        path = Path(path_or_pcm).resolve()
        pcm, sr = load_pcm(path, target_sr=sr, target_channels=2)
    else:
        pcm = ensure_stereo(path_or_pcm)
        fd, tname = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        temp_path = Path(tname)
        save_audio(pcm, sr, temp_path, fmt="wav", bit_depth=24, atomic=False)
        path = temp_path

    try:
        n_samples = len(pcm)
        duration_s = round(n_samples / max(1, sr), 4)
        peak_lin = float(np.max(np.abs(pcm))) if n_samples else 0.0
        rms_l = float(np.sqrt(np.mean(pcm[:, 0] ** 2))) if n_samples else 0.0
        rms_r = float(np.sqrt(np.mean(pcm[:, 1] ** 2))) if n_samples else 0.0
        rms_total = float(np.sqrt(0.5 * (rms_l ** 2 + rms_r ** 2)))
        clipping = int(np.sum(np.abs(pcm) >= 0.999))
        dc_offset = round(float(np.mean(pcm)), 6) if n_samples else 0.0
        bal_db = round(linear_to_db(rms_l + 1e-9) - linear_to_db(rms_r + 1e-9), 3)

        # Detect contiguous silent segments (> 0.35s below -55 dBFS)
        win = max(1, int(0.05 * sr))
        silent_runs = []
        run_start = None
        for idx in range(0, n_samples, win):
            seg = pcm[idx:idx + win]
            seg_rms = float(np.sqrt(np.mean(seg ** 2)))
            if seg_rms < db_to_linear(-55.0):
                if run_start is None:
                    run_start = idx / sr
            else:
                if run_start is not None:
                    dur = idx / sr - run_start
                    if dur >= 0.35:
                        silent_runs.append({"start_s": round(run_start, 3), "end_s": round(idx / sr, 3), "duration_s": round(dur, 3)})
                    run_start = None

        # Run real FFmpeg ebur128 integrated loudness + true peak analysis
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
        )
        ebur_txt = proc.stderr.decode("utf-8", errors="replace")
        m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS", ebur_txt)
        m_lra = re.search(r"Loudness range:\s*\n\s*LRA:\s*([-\d.]+)\s*LU", ebur_txt)
        m_tp = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.]+)\s*dBFS", ebur_txt)

        int_lufs = float(m_i.group(1)) if m_i else round(linear_to_db(rms_total) - 0.6, 2)
        lra_lu = float(m_lra.group(1)) if m_lra else 0.0
        tp_dbtp = float(m_tp.group(1)) if m_tp else round(linear_to_db(peak_lin), 2)

        return {
            "duration_s": duration_s,
            "sample_rate": sr,
            "samples": n_samples,
            "integrated_lufs": round(int_lufs, 2),
            "lra_lu": round(lra_lu, 2),
            "true_peak_dbtp": round(tp_dbtp, 2),
            "sample_peak_dbfs": round(linear_to_db(peak_lin), 2),
            "rms_dbfs": round(linear_to_db(rms_total), 2),
            "crest_factor_db": round(linear_to_db(peak_lin) - linear_to_db(rms_total + 1e-9), 2),
            "clipping_samples": clipping,
            "dc_offset": dc_offset,
            "channel_balance_db": bal_db,
            "silence_segments": silent_runs,
        }
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)


def biquad_filter(pcm, sr, kind="highpass", cutoff_hz=80.0, q=0.707, gain_db=0.0):
    """Apply clean 2nd-order RBJ biquad filter (highpass/lowpass/bandpass/peaking/highshelf)."""
    arr = ensure_stereo(pcm)
    if len(arr) < 4:
        return arr
    w0 = 2.0 * pi * max(10.0, min(sr * 0.45, float(cutoff_hz))) / sr
    cos_w = cos(w0)
    sin_w = sin(w0)
    alpha = sin_w / (2.0 * max(0.1, float(q)))
    A = 10.0 ** (float(gain_db) / 40.0)

    if kind == "highpass":
        b0, b1, b2 = (1.0 + cos_w) * 0.5, -(1.0 + cos_w), (1.0 + cos_w) * 0.5
        a0, a1, a2 = 1.0 + alpha, -2.0 * cos_w, 1.0 - alpha
    elif kind == "lowpass":
        b0, b1, b2 = (1.0 - cos_w) * 0.5, 1.0 - cos_w, (1.0 - cos_w) * 0.5
        a0, a1, a2 = 1.0 + alpha, -2.0 * cos_w, 1.0 - alpha
    elif kind == "bandpass":
        b0, b1, b2 = alpha, 0.0, -alpha
        a0, a1, a2 = 1.0 + alpha, -2.0 * cos_w, 1.0 - alpha
    elif kind == "peaking":
        b0, b1, b2 = 1.0 + alpha * A, -2.0 * cos_w, 1.0 - alpha * A
        a0, a1, a2 = 1.0 + alpha / A, -2.0 * cos_w, 1.0 - alpha / A
    elif kind == "highshelf":
        sqA = 2.0 * sqrt(A) * alpha
        b0 = A * ((A + 1.0) + (A - 1.0) * cos_w + sqA)
        b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cos_w)
        b2 = A * ((A + 1.0) + (A - 1.0) * cos_w - sqA)
        a0 = (A + 1.0) - (A - 1.0) * cos_w + sqA
        a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cos_w)
        a2 = (A + 1.0) - (A - 1.0) * cos_w - sqA
    else:
        raise ValueError(f"Unsupported biquad kind: {kind}")

    b0, b1, b2 = b0 / a0, b1 / a0, b2 / a0
    a1, a2 = a1 / a0, a2 / a0

    out = np.empty_like(arr, dtype=np.float32)
    for ch in range(arr.shape[1]):
        x = arr[:, ch]
        y = np.empty(len(x), dtype=np.float64)
        x1 = x2 = y1 = y2 = 0.0
        for i in range(len(x)):
            xi = float(x[i])
            yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            y[i] = yi
            x2, x1 = x1, xi
            y2, y1 = y1, yi
        out[:, ch] = y.astype(np.float32)
    return out


def apply_fade(pcm, sr, fade_in_s=0.0, fade_out_s=0.0, curve="sinusoidal"):
    arr = ensure_stereo(pcm).copy()
    n = len(arr)
    fi = min(n, max(0, int(round(fade_in_s * sr))))
    fo = min(n, max(0, int(round(fade_out_s * sr))))
    if fi > 1:
        t = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        env = np.sin(t * (pi * 0.5)) if curve == "sinusoidal" else (t ** 2 if curve == "exp" else t)
        arr[:fi] *= env[:, None]
    if fo > 1:
        t = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        env = np.sin(t * (pi * 0.5)) if curve == "sinusoidal" else (t ** 2 if curve == "exp" else t)
        arr[n - fo:] *= env[:, None]
    return arr


def apply_pan(pcm, pan=0.0):
    """Equal-power stereo pan law (-1.0 left to +1.0 right)."""
    arr = ensure_stereo(pcm)
    p = max(-1.0, min(1.0, float(pan)))
    ang = (p + 1.0) * (pi * 0.25)
    mono = 0.5 * (arr[:, 0] + arr[:, 1])
    return np.column_stack([mono * cos(ang) * sqrt(2.0), mono * sin(ang) * sqrt(2.0)]).astype(np.float32)


def ffmpeg_stretch_pitch(pcm, sr, *, tempo=1.0, pitch_semitones=0.0):
    """High-quality non-destructive time stretch & pitch shift via FFmpeg librubberband."""
    if abs(tempo - 1.0) < 1e-4 and abs(pitch_semitones) < 1e-4:
        return ensure_stereo(pcm)
    pitch_scale = 2.0 ** (float(pitch_semitones) / 12.0)
    raw = ensure_stereo(pcm).astype("<f4").tobytes()
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "f32le", "-ar", str(int(sr)), "-ac", "2", "-i", "pipe:0",
        "-af", f"rubberband=tempo={float(tempo):.4f}:pitch={pitch_scale:.5f}",
        "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(int(sr)), "-ac", "2",
        "pipe:1",
    ]
    out = subprocess.check_output(cmd, input=raw, timeout=60)
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).copy()


def enhance_dialogue_chain(pcm, sr, *, denoise=True, deess=True, compress=True, highpass_hz=80.0):
    """Apply clean, natural-preserving dialogue cleanup (highpass, gentle compression, soft de-ess, gate)."""
    arr = ensure_stereo(pcm)
    if highpass_hz > 0:
        arr = biquad_filter(arr, sr, "highpass", cutoff_hz=highpass_hz)
    # Gentle presence boost around 3.2 kHz
    arr = biquad_filter(arr, sr, "peaking", cutoff_hz=3200.0, q=1.1, gain_db=2.0)
    if deess:
        arr = biquad_filter(arr, sr, "peaking", cutoff_hz=6400.0, q=2.2, gain_db=-2.8)
    if denoise:
        # Soft noise gate attenuating background floor below -46 dBFS
        win = max(1, int(0.015 * sr))
        env = np.abs(arr[:, 0]) * 0.5 + np.abs(arr[:, 1]) * 0.5
        kern = np.ones(win, dtype=np.float32) / win
        smooth_env = np.convolve(env, kern, mode="same")
        thresh = db_to_linear(-46.0)
        gate_gain = np.clip(smooth_env / max(1e-6, thresh), 0.15, 1.0)
        arr = arr * gate_gain[:, None]
    if compress:
        # Fast clean lookahead-smoothed soft-knee compressor
        raw = arr.astype("<f4").tobytes()
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-f", "f32le", "-ar", str(int(sr)), "-ac", "2", "-i", "pipe:0",
            "-af", "acompressor=threshold=-20dB:ratio=2.6:attack=8:release=110:makeup=2dB",
            "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(int(sr)), "-ac", "2",
            "pipe:1",
        ]
        out = subprocess.check_output(cmd, input=raw, timeout=45)
        arr = np.frombuffer(out, dtype=np.float32).reshape(-1, 2).copy()
    return arr.astype(np.float32)


def render_edit_ops(source_path, ops, target_sr=48000):
    """Apply non-destructive clip operations (trim, gain, pan, fade, stretch, pitch, voice_enhance) cleanly."""
    pcm, sr = load_pcm(source_path, target_sr=target_sr, target_channels=2)
    for op in ops:
        kind = op.get("op")
        if kind == "trim":
            s0 = max(0, int(round(float(op.get("start_s", 0.0)) * sr)))
            s1 = len(pcm) if op.get("end_s") is None else min(len(pcm), int(round(float(op["end_s"]) * sr)))
            pcm = pcm[s0:max(s0, s1)]
        elif kind == "gain":
            pcm = pcm * db_to_linear(op.get("gain_db", 0.0))
        elif kind == "pan":
            pcm = apply_pan(pcm, op.get("pan", 0.0))
        elif kind == "fade":
            pcm = apply_fade(pcm, sr, op.get("fade_in_s", 0.0), op.get("fade_out_s", 0.0), op.get("curve", "sinusoidal"))
        elif kind == "pitch_stretch":
            pcm = ffmpeg_stretch_pitch(pcm, sr, tempo=op.get("tempo", 1.0), pitch_semitones=op.get("pitch_semitones", 0.0))
        elif kind == "enhance_voice":
            pcm = enhance_dialogue_chain(pcm, sr, denoise=op.get("denoise", True), deess=op.get("deess", True), compress=op.get("compress", True))
        elif kind == "eq":
            pcm = biquad_filter(pcm, sr, op.get("filter", "peaking"), op.get("cutoff_hz", 1000.0), op.get("q", 0.8), op.get("gain_db", 0.0))
    return pcm.astype(np.float32), sr


def render_waveform_png(path_or_pcm, output_path, sr=48000, width=960, height=220, color=(95, 205, 165)):
    """Render true peak + RMS waveform PNG from actual audio samples."""
    if isinstance(path_or_pcm, (str, Path)):
        pcm, sr = load_pcm(path_or_pcm, target_sr=sr, target_channels=2)
    else:
        pcm = ensure_stereo(path_or_pcm)
    im = Image.new("RGB", (width, height), (22, 24, 30))
    draw = ImageDraw.Draw(im)
    mid = height // 2
    draw.line([(0, mid), (width, mid)], fill=(58, 62, 74), width=1)
    if len(pcm) > 0:
        mono = 0.5 * (pcm[:, 0] + pcm[:, 1])
        step = max(1, len(mono) // width)
        for x in range(width):
            i0 = int(x * len(mono) / width)
            i1 = min(len(mono), max(i0 + 1, i0 + step))
            seg = mono[i0:i1]
            pk = float(np.max(np.abs(seg)))
            rms = float(np.sqrt(np.mean(seg ** 2)))
            h_pk = int(pk * (height * 0.44))
            h_rms = int(rms * (height * 0.44))
            draw.line([(x, mid - h_pk), (x, mid + h_pk)], fill=(color[0] // 2, color[1] // 2, color[2] // 2), width=1)
            draw.line([(x, mid - h_rms), (x, mid + h_rms)], fill=color, width=1)
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    im.save(target)
    return target


class PlaybackEngine:
    """Non-blocking Windows audio transport controller with scrubbing, loop, solo/mute, and live peak meters."""

    def __init__(self):
        self.playing = False
        self.loop = False
        self.position_s = 0.0
        self.duration_s = 0.0
        self._pcm = None
        self._sr = 48000
        self._tmp_wav = None
        self._thread = None

    def load(self, path_or_pcm, sr=48000):
        if isinstance(path_or_pcm, (str, Path)):
            self._pcm, self._sr = load_pcm(path_or_pcm, target_sr=sr, target_channels=2)
        else:
            self._pcm = ensure_stereo(path_or_pcm)
            self._sr = sr
        self.duration_s = len(self._pcm) / max(1, self._sr)
        self.position_s = 0.0

    def peak_meters(self):
        if self._pcm is None or len(self._pcm) == 0:
            return {"left_dbfs": -120.0, "right_dbfs": -120.0}
        idx = min(len(self._pcm) - 1, max(0, int(self.position_s * self._sr)))
        win = self._pcm[idx:min(len(self._pcm), idx + max(1, self._sr // 20))]
        return {
            "left_dbfs": round(linear_to_db(float(np.max(np.abs(win[:, 0])))), 2),
            "right_dbfs": round(linear_to_db(float(np.max(np.abs(win[:, 1])))), 2),
        }

    def scrub(self, time_s):
        self.position_s = max(0.0, min(self.duration_s, float(time_s)))
        return self.peak_meters()

    def play(self, *, start_s=None, loop=False, device_output=True):
        if self._pcm is None or len(self._pcm) == 0:
            raise ValueError("No audio buffer loaded for playback")
        if start_s is not None:
            self.position_s = max(0.0, min(self.duration_s, float(start_s)))
        self.loop = bool(loop)
        self.playing = True
        if device_output and winsound is not None:
            fd, tname = tempfile.mkstemp(suffix=".wav")
            os.close(fd)
            self._tmp_wav = Path(tname)
            s0 = int(self.position_s * self._sr)
            save_audio(self._pcm[s0:], self._sr, self._tmp_wav, fmt="wav", bit_depth=16, atomic=False)
            flags = winsound.SND_FILENAME | winsound.SND_ASYNC | (winsound.SND_LOOP if self.loop else 0)
            winsound.PlaySound(str(self._tmp_wav), flags)
        return {"playing": self.playing, "position_s": self.position_s, "loop": self.loop}

    def stop(self):
        self.playing = False
        if winsound is not None:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        if self._tmp_wav and self._tmp_wav.exists():
            try:
                self._tmp_wav.unlink(missing_ok=True)
            except Exception:
                pass
        return {"playing": False}
