"""Audio Asset Specification, exact sample-based Timebase, Loudness Delivery Profiles, and History."""
from contextlib import closing
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sqlite3
import uuid


AUDIO_FORGE_VERSION = 1

AUDIO_CATEGORIES = (
    "voice",
    "dialogue",
    "sfx",
    "foley",
    "ambience",
    "music",
    "ir",
    "master",
)

AUDIO_FORMATS = ("wav", "flac", "mp3", "aac", "ogg", "m4a")
AUDIO_PERFORMANCE_MODES = ("editing", "preview", "production", "mastering")
APPROVAL_STATUSES = ("draft", "review", "approved", "locked")

# Configurable delivery targets (EBU R128 / ITU-R BS.1770)
LOUDNESS_PROFILES = {
    "online_video": {"target_lufs": -14.0, "true_peak_dbtp": -1.0, "lra_target": 7.0, "standard": "ITU-R BS.1770-4 / Online Video"},
    "film": {"target_lufs": -24.0, "true_peak_dbtp": -2.0, "lra_target": 12.0, "standard": "ITU-R BS.1770-4 / Theatrical Film"},
    "streaming": {"target_lufs": -16.0, "true_peak_dbtp": -1.0, "lra_target": 8.0, "standard": "AES TD1008 / Streaming"},
    "internal_review": {"target_lufs": -18.0, "true_peak_dbtp": -1.5, "lra_target": 9.0, "standard": "Studio Internal Review"},
}

DEFAULT_LICENSE = {
    "creator": "local_studio",
    "source": "original",
    "terms": "production_owned",
    "commercial_allowed": True,
    "redistribution_allowed": False,
}


def sha256_file(path):
    p = Path(path)
    if not p.is_file():
        return ""
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def stable_audio_id(namespace, key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"atelier.audio/{namespace}/{key}"))


class AudioTimebase:
    """Drift-free rational conversion between samples, frames+subframes, seconds, and SMPTE timecodes."""

    def __init__(self, sample_rate=48000, fps=24):
        if int(sample_rate) <= 0:
            raise ValueError("sample_rate must be positive")
        if float(fps) <= 0:
            raise ValueError("fps must be positive")
        self.sample_rate = int(sample_rate)
        self.fps = Fraction(str(fps)) if isinstance(fps, (int, float)) else Fraction(fps)

    def seconds_to_samples(self, seconds):
        return int(round(float(seconds) * self.sample_rate))

    def samples_to_seconds(self, samples):
        return float(samples) / self.sample_rate

    def frames_to_samples(self, frame, subframe=0.0):
        # Compute directly from absolute frame index so cumulative drift is zero.
        sec = Fraction(frame) / self.fps + Fraction(str(round(float(subframe), 6))) / self.fps
        return int(round(float(sec) * self.sample_rate))

    def samples_to_frames(self, samples):
        total_frames = float(Fraction(int(samples), self.sample_rate) * self.fps)
        whole = int(total_frames)
        sub = round(total_frames - whole, 4)
        return whole, sub

    def samples_to_timecode(self, samples):
        fps_int = max(1, int(round(float(self.fps))))
        sec_total = self.samples_to_seconds(samples)
        h = int(sec_total // 3600)
        m = int((sec_total % 3600) // 60)
        s = int(sec_total % 60)
        f = int(round((sec_total - int(sec_total)) * fps_int))
        if f >= fps_int:
            f -= fps_int
            s += 1
        return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


class AudioAssetSpec:
    """Immutable-source metadata specification for any audio asset in a production."""

    def __init__(self, data=None):
        base = {
            "version": 1,
            "asset_id": stable_audio_id("asset", uuid.uuid4().hex),
            "production": "generic",
            "category": "sfx",
            "source_file": "",
            "processed_variants": [],
            "source_sha256": "",
            "provider": "local_dsp",
            "duration_s": 0.0,
            "sample_rate": 48000,
            "channels": 2,
            "bit_depth": 24,
            "codec": "pcm_s24le",
            "language": "",
            "speaker_id": "",
            "spatial_position": None,
            "timeline_refs": [],
            "processing_history": [],
            "license": deepcopy(DEFAULT_LICENSE),
            "approval_status": "draft",
            "asset_version": 1,
            "dependencies": [],
            "tags": [],
        }
        if data:
            for k, v in data.items():
                if isinstance(v, dict) and isinstance(base.get(k), dict):
                    base[k] = {**base[k], **v}
                else:
                    base[k] = deepcopy(v)
        self.data = base
        self.validate()

    def validate(self):
        if self.data["category"] not in AUDIO_CATEGORIES:
            raise ValueError(f"Unsupported audio category: {self.data['category']}")
        if self.data["approval_status"] not in APPROVAL_STATUSES:
            raise ValueError(f"Invalid approval status: {self.data['approval_status']}")
        if self.data["source_file"] and not self.data["source_sha256"]:
            self.data["source_sha256"] = sha256_file(self.data["source_file"])
        return self

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()


class AudioProjectSpec:
    """Serializable multitrack audio project configuration."""

    def __init__(self, data=None):
        base = {
            "version": AUDIO_FORGE_VERSION,
            "id": "audio-project-001",
            "name": "Untitled Audio Project",
            "production": "generic",
            "sample_rate": 48000,
            "fps": 24,
            "channels": 2,
            "performance_mode": "production",
            "loudness_profile": "online_video",
            "tracks": [
                {"id": "dialogue", "name": "Dialogue", "bus": "dialogue_bus", "gain_db": 0.0, "pan": 0.0, "mute": False, "solo": False},
                {"id": "foley", "name": "Foley", "bus": "effects_bus", "gain_db": -1.5, "pan": 0.0, "mute": False, "solo": False},
                {"id": "sfx", "name": "Sound Effects", "bus": "effects_bus", "gain_db": -1.0, "pan": 0.0, "mute": False, "solo": False},
                {"id": "ambience", "name": "Ambience", "bus": "ambience_bus", "gain_db": -6.0, "pan": 0.0, "mute": False, "solo": False},
                {"id": "music", "name": "Music", "bus": "music_bus", "gain_db": -8.0, "pan": 0.0, "mute": False, "solo": False},
            ],
            "clips": [],
            "markers": [],
            "sidechain": {"enabled": True, "source_bus": "dialogue_bus", "target_buses": ["music_bus", "effects_bus"], "threshold_db": -26.0, "duck_db": -5.5, "attack_ms": 25.0, "release_ms": 240.0},
            "acoustic_mode": "intermediate",
        }
        if data:
            for k, v in data.items():
                if isinstance(v, dict) and isinstance(base.get(k), dict):
                    base[k] = {**base[k], **v}
                else:
                    base[k] = deepcopy(v)
        self.data = base

    def timebase(self):
        return AudioTimebase(self.data["sample_rate"], self.data["fps"])

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()

    def to_json(self):
        return json.dumps(self.data, indent=2)

    @classmethod
    def from_json(cls, raw):
        return cls(json.loads(raw))


class AudioProjectHistory:
    """SQLite-backed versioned project snapshots supporting safe rollback and interrupted job recovery."""

    def __init__(self, db_path="build/audio-forge/history.sqlite"):
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as db:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS audio_revisions "
                    "(project_id TEXT, revision INTEGER, digest TEXT, note TEXT, body TEXT, "
                    "PRIMARY KEY(project_id, revision))"
                )

    def commit(self, project_spec, note=""):
        pid = project_spec.data["id"]
        dig = project_spec.digest()
        with closing(sqlite3.connect(self.db_path)) as db:
            with db:
                row = db.execute("SELECT COALESCE(MAX(revision), 0) FROM audio_revisions WHERE project_id=?", (pid,)).fetchone()
                rev = int(row[0]) + 1
                db.execute("INSERT INTO audio_revisions VALUES (?,?,?,?,?)", (pid, rev, dig, note, project_spec.to_json()))
        return rev

    def list_revisions(self, project_id):
        with closing(sqlite3.connect(self.db_path)) as db:
            rows = db.execute("SELECT revision, digest, note FROM audio_revisions WHERE project_id=? ORDER BY revision ASC", (project_id,)).fetchall()
        return [{"revision": r[0], "digest": r[1], "note": r[2]} for r in rows]

    def rollback(self, project_id, revision):
        with closing(sqlite3.connect(self.db_path)) as db:
            row = db.execute("SELECT body FROM audio_revisions WHERE project_id=? AND revision=?", (project_id, revision)).fetchone()
        if not row:
            raise ValueError(f"Audio revision {revision} not found for '{project_id}'")
        return AudioProjectSpec.from_json(row[0])
