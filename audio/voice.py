"""Voice Studio & Dialogue Director: persistent VoiceProfiles, local FFmpeg flite TTS, takes, continuity, visemes."""
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from audio.core import enhance_dialogue_chain, load_pcm, measure_audio, probe_audio, save_audio
from audio.spec import AudioAssetSpec, stable_audio_id


FLITE_VOICES = ("kal", "awb", "rms", "slt")


class VoiceRegistry:
    """Persistent character/speaker voice assignments preventing silent voice drift across scenes/episodes."""

    def __init__(self, path="build/audio-forge/voices.json"):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.is_file():
            self.path.write_text(json.dumps({"version": 1, "profiles": {}}, indent=2) + "\n", encoding="utf-8")

    def _read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, data):
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def register_profile(self, speaker_id, profile_dict, *, force=False):
        data = self._read()
        existing = data["profiles"].get(speaker_id)
        if existing and existing.get("locked") and not force:
            raise ValueError(f"VoiceProfile for '{speaker_id}' is locked; pass force=True to intentionally alter voice identity.")
        prof = {
            "speaker_id": speaker_id,
            "voice_id": profile_dict.get("voice_id", "slt"),
            "provider": profile_dict.get("provider", "local_flite"),  # local_flite | human_recording | elevenlabs
            "model": profile_dict.get("model", "flite_builtin"),
            "language": profile_dict.get("language", "en-US"),
            "description": profile_dict.get("description", ""),
            "pitch_semitones": float(profile_dict.get("pitch_semitones", 0.0)),
            "tempo": float(profile_dict.get("tempo", 1.0)),
            "pronunciation_dict": dict(profile_dict.get("pronunciation_dict", {})),
            "reference_takes": list(profile_dict.get("reference_takes", [])),
            "authorized_provenance": profile_dict.get("authorized_provenance", "original_synthetic_or_consent"),
            "locked": bool(profile_dict.get("locked", False)),
        }
        data["profiles"][speaker_id] = prof
        self._write(data)
        return prof

    def get_profile(self, speaker_id):
        return self._read()["profiles"].get(speaker_id)


def apply_pronunciation(text, pron_dict):
    out = text
    for word, replacement in (pron_dict or {}).items():
        out = re.sub(rf"\b{re.escape(word)}\b", replacement, out)
    return out


def synthesize_local_speech(text, out_wav, *, flite_voice="slt", pitch_semitones=0.0, tempo=1.0, sample_rate=48000):
    """Synthesize genuine offline spoken dialogue via FFmpeg's built-in libflite TTS + rubberband shaping ($0 cost)."""
    voice = flite_voice if flite_voice in FLITE_VOICES else "slt"
    # Escape characters unsafe inside FFmpeg filtergraph values
    safe_txt = re.sub(r"[':\\\n\r;]", " ", text or "Studio voice check.").strip()
    target = Path(out_wav).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    filters = ["highpass=f=75"]
    if abs(float(tempo) - 1.0) > 1e-3 or abs(float(pitch_semitones)) > 1e-3:
        p_scale = 2.0 ** (float(pitch_semitones) / 12.0)
        filters.append(f"rubberband=tempo={float(tempo):.3f}:pitch={p_scale:.4f}")
    filters.append("aformat=channel_layouts=stereo")

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"flite=text={safe_txt}:voice={voice}",
        "-af", ",".join(filters),
        "-ar", str(int(sample_rate)), "-ac", "2", "-acodec", "pcm_s24le",
        str(target),
    ]
    subprocess.run(cmd, check=True, timeout=60)
    info = probe_audio(target)
    return {"path": str(target), "provider": "local_flite", "flite_voice": voice, **info}


def extract_speech_visemes(path_or_pcm, sr=48000, fps=24):
    """Extract frame-aligned jawOpen / mouthFunnel / energy curves from real audio waveform & spectral tilt."""
    if isinstance(path_or_pcm, (str, Path)):
        pcm, sr = load_pcm(path_or_pcm, target_sr=sr, target_channels=2)
    else:
        pcm = np.asarray(path_or_pcm, dtype=np.float32)
    mono = 0.5 * (pcm[:, 0] + pcm[:, 1]) if pcm.ndim > 1 else pcm
    n = len(mono)
    spf = max(1, int(round(sr / float(fps))))
    n_frames = max(1, (n + spf - 1) // spf)

    frames = []
    peak_ref = max(1e-4, float(np.percentile(np.abs(mono), 98)) if n else 1.0)
    for f_idx in range(n_frames):
        seg = mono[f_idx * spf:(f_idx + 1) * spf]
        if len(seg) < 4:
            frames.append({"frame": f_idx, "time_s": round(f_idx / float(fps), 4), "jawOpen": 0.0, "mouthFunnel": 0.0, "mouthSmile": 0.0})
            continue
        rms = float(np.sqrt(np.mean(seg ** 2)))
        norm_e = min(1.0, rms / (peak_ref * 0.65))
        # Zero crossing rate approximates consonant/sibilant tightness vs open vowel
        zcr = float(np.mean(np.abs(np.diff(np.signbit(seg)))))
        jaw = round(norm_e * (1.0 - min(0.65, zcr * 1.4)), 4)
        funnel = round(norm_e * min(1.0, zcr * 1.9), 4)
        smile = round(max(0.0, min(0.6, norm_e * 0.35)), 4)
        frames.append({
            "frame": f_idx,
            "time_s": round(f_idx / float(fps), 4),
            "jawOpen": jaw,
            "mouthFunnel": funnel,
            "mouthSmile": smile,
        })
    return {
        "method": "acoustic_rms_zcr_envelope",
        "fps": fps,
        "frames": frames,
        "note": "Derived directly from decoded PCM waveform RMS and zero-crossing rate (never inferred from character timestamps).",
    }


class DialogueDirector:
    """Manage Production -> Episode -> Scene -> Shot -> Dialogue takes, approvals, and continuity checks."""

    def __init__(self, voice_registry, work_dir="build/audio-forge/dialogue"):
        self.voices = voice_registry
        self.work_dir = Path(work_dir).resolve()
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.lines = {}  # line_id -> dict

    def create_line(
        self,
        line_id,
        *,
        production="generic",
        episode="ep01",
        scene="sc01",
        shot="shot01",
        speaker_id="narrator",
        text="",
        start_s=0.0,
        emotion="neutral",
        source_wav=None,
        enhance=True,
        elevenlabs_client=None,
        elevenlabs_approved=False,
    ):
        prof = self.voices.get_profile(speaker_id)
        if prof is None:
            prof = self.voices.register_profile(speaker_id, {"voice_id": "slt", "provider": "local_flite"})

        clean_text = apply_pronunciation(text, prof.get("pronunciation_dict"))
        line_dir = self.work_dir / line_id
        line_dir.mkdir(parents=True, exist_ok=True)
        take_num = len(self.lines.get(line_id, {}).get("takes", [])) + 1
        raw_path = line_dir / f"take_{take_num:02d}_source.wav"
        proc_path = line_dir / f"take_{take_num:02d}_enhanced.wav"

        if source_wav is not None:
            pcm, sr = load_pcm(source_wav, target_sr=48000, target_channels=2)
            save_audio(pcm, sr, raw_path, fmt="wav", bit_depth=24)
            provider = "human_recording"
        elif prof["provider"] == "elevenlabs" and elevenlabs_client is not None and elevenlabs_client.is_configured():
            mp3_tmp = line_dir / f"take_{take_num:02d}_11labs.mp3"
            elevenlabs_client.generate_speech(prof["voice_id"], clean_text, mp3_tmp, approved=elevenlabs_approved)
            pcm, sr = load_pcm(mp3_tmp, target_sr=48000, target_channels=2)
            save_audio(pcm, sr, raw_path, fmt="wav", bit_depth=24)
            provider = "elevenlabs"
        else:
            synthesize_local_speech(
                clean_text,
                raw_path,
                flite_voice=prof["voice_id"] if prof["voice_id"] in FLITE_VOICES else "slt",
                pitch_semitones=prof["pitch_semitones"],
                tempo=prof["tempo"],
            )
            provider = "local_flite"

        if enhance:
            pcm, sr = load_pcm(raw_path, target_sr=48000, target_channels=2)
            pcm_enh = enhance_dialogue_chain(pcm, sr)
            save_audio(pcm_enh, sr, proc_path, fmt="wav", bit_depth=24)
            active_path = proc_path
        else:
            active_path = raw_path

        stats = measure_audio(active_path)
        visemes = extract_speech_visemes(active_path, fps=24)
        spec = AudioAssetSpec({
            "asset_id": stable_audio_id("dialogue", f"{line_id}_t{take_num:02d}"),
            "production": production,
            "category": "dialogue",
            "source_file": str(raw_path),
            "processed_variants": [str(proc_path)] if enhance else [],
            "provider": provider,
            "duration_s": stats["duration_s"],
            "sample_rate": 48000,
            "channels": 2,
            "speaker_id": speaker_id,
            "language": prof["language"],
            "processing_history": ["dialogue_enhance_chain"] if enhance else [],
            "approval_status": "draft",
        })

        take = {
            "take": take_num,
            "source_file": str(raw_path),
            "active_file": str(active_path),
            "duration_s": stats["duration_s"],
            "integrated_lufs": stats["integrated_lufs"],
            "asset_spec": spec.data,
            "visemes": visemes,
        }
        entry = self.lines.setdefault(line_id, {
            "line_id": line_id,
            "production": production,
            "episode": episode,
            "scene": scene,
            "shot": shot,
            "speaker_id": speaker_id,
            "voice_id": prof["voice_id"],
            "text": text,
            "start_s": float(start_s),
            "emotion": emotion,
            "takes": [],
            "approved_take": None,
        })
        entry["takes"].append(take)
        return take

    def approve_take(self, line_id, take_num=-1):
        entry = self.lines[line_id]
        t = entry["takes"][take_num]
        t["asset_spec"]["approval_status"] = "approved"
        entry["approved_take"] = t["take"]
        return t

    def audit_continuity(self):
        """Check speaker voice consistency, missing lines, overlap conflicts, and level disparities."""
        warnings = []
        sorted_lines = sorted(self.lines.values(), key=lambda x: x["start_s"])
        prev_end = -1.0
        prev_id = None
        lufs_list = []

        for ln in sorted_lines:
            if not ln["takes"]:
                warnings.append({"check": "missing_audio", "line_id": ln["line_id"]})
                continue
            prof = self.voices.get_profile(ln["speaker_id"])
            if prof and prof["voice_id"] != ln["voice_id"]:
                warnings.append({"check": "voice_mismatch", "line_id": ln["line_id"], "expected": prof["voice_id"], "actual": ln["voice_id"]})
            active = next((t for t in ln["takes"] if t["take"] == ln.get("approved_take")), ln["takes"][-1])
            end_s = ln["start_s"] + active["duration_s"]
            if prev_end > ln["start_s"] + 0.05:
                warnings.append({"check": "dialogue_overlap", "prev": prev_id, "current": ln["line_id"], "overlap_s": round(prev_end - ln["start_s"], 3)})
            prev_end = end_s
            prev_id = ln["line_id"]
            lufs_list.append((ln["line_id"], active["integrated_lufs"]))

        if len(lufs_list) >= 2:
            vals = [x[1] for x in lufs_list]
            if max(vals) - min(vals) > 8.0:
                warnings.append({"check": "loudness_disparity", "range_lu": round(max(vals) - min(vals), 2)})
        return {"passed": len(warnings) == 0, "warnings": warnings, "line_count": len(self.lines)}
