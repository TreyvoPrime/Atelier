"""Portable Audio Asset Library, Content+Parameter SHA-256 Caching, Missing-File Relinking & Packaging."""
import hashlib
import json
from pathlib import Path
import shutil

from audio.spec import AudioAssetSpec, sha256_file


class AudioCache:
    """Caches processed audio outputs keyed by content hash, voice profile, model, and DSP params."""

    def __init__(self, cache_dir="build/audio-forge/cache"):
        self.root = Path(cache_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def make_key(self, *, text_or_source_sha="", voice_profile=None, model="", ops=()):
        payload = {
            "source": text_or_source_sha,
            "voice": voice_profile or {},
            "model": model,
            "ops": list(ops),
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    def lookup(self, key, ext="wav"):
        p = self.root / f"{key}.{ext}"
        return p if p.is_file() else None

    def store(self, key, src_file, ext="wav"):
        dest = self.root / f"{key}.{ext}"
        shutil.copy2(src_file, dest)
        return dest


class AudioLibrary:
    """Indexed reusable library for voices, dialogue takes, foley, SFX, ambience, IRs, and mixing presets."""

    def __init__(self, root_dir="build/audio-forge/library"):
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "library.json"
        if not self.index_path.is_file():
            self.index_path.write_text(json.dumps({"version": 1, "assets": {}}, indent=2) + "\n", encoding="utf-8")

    def _read(self):
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _write(self, data):
        self.index_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def register(self, asset_spec):
        spec = asset_spec if isinstance(asset_spec, AudioAssetSpec) else AudioAssetSpec(asset_spec)
        src = Path(spec.data["source_file"]).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Audio source missing: {src}")
        aid = spec.data["asset_id"]
        idx = self._read()
        ver = len([k for k in idx["assets"] if k.startswith(f"{aid}@")]) + 1
        key = f"{aid}@v{ver}"
        dest_dir = self.root / aid / f"v{ver}"
        dest_dir.mkdir(parents=True, exist_ok=True)
        copied = dest_dir / src.name
        shutil.copy2(src, copied)
        rec = dict(spec.data)
        rec["key"] = key
        rec["asset_version"] = ver
        rec["stored_file"] = str(copied)
        rec["source_sha256"] = sha256_file(copied)
        idx["assets"][key] = rec
        self._write(idx)
        return rec

    def search(self, *, category=None, speaker_id=None, approval_status=None, tag=None):
        idx = self._read()
        out = []
        for rec in idx["assets"].values():
            if category and rec.get("category") != category:
                continue
            if speaker_id and rec.get("speaker_id") != speaker_id:
                continue
            if approval_status and rec.get("approval_status") != approval_status:
                continue
            if tag and tag not in rec.get("tags", []):
                continue
            out.append(rec)
        return out


def export_portable_package(project_spec, output_dir, *, pre_master=None, master=None):
    """Package project JSON + relative-path audio sources and SHA-256 dependency manifest cleanly."""
    out = Path(output_dir).resolve()
    media_dir = out / "audio_sources"
    media_dir.mkdir(parents=True, exist_ok=True)

    portable_data = json.loads(project_spec.to_json())
    manifest = {"version": 1, "files": []}
    seen = {}

    for c in portable_data.get("clips", []):
        src = Path(c.get("source_file", ""))
        if not src.is_file():
            continue
        if str(src) not in seen:
            rel_name = f"{len(seen):03d}_{src.name}"
            dest = media_dir / rel_name
            shutil.copy2(src, dest)
            rel_path = f"audio_sources/{rel_name}"
            seen[str(src)] = rel_path
            manifest["files"].append({"relative_path": rel_path, "sha256": sha256_file(dest), "bytes": dest.stat().st_size})
        c["source_file"] = seen[str(src)]

    for label, p in (("pre_master", pre_master), ("master", master)):
        if p and Path(p).is_file():
            dest = out / Path(p).name
            if Path(p).resolve() != dest:
                shutil.copy2(p, dest)
            manifest[label] = {"relative_path": dest.name, "sha256": sha256_file(dest)}

    (out / "project_portable.json").write_text(json.dumps(portable_data, indent=2) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"package_dir": str(out), "manifest": manifest}
