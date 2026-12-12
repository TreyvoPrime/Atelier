import json
import os
import struct
import tempfile
import urllib.request
from pathlib import Path

from engine.spec import ROOT, digest


def prepare(record):
    """Cache immutable source bytes and normalize legacy VRM morph labels for glTF."""
    if "local_file" in record:
        source = ROOT / record["local_file"]
        for path, expected in [(source, record["sha256"]), *[(source.parent / k, v) for k, v in record.get("sidecars", {}).items()]]:
            if digest(path) != expected:
                raise ValueError(f"Source digest mismatch for {path.name}")
        if source.suffix.lower() != ".vrm":
            return source
    folder = ROOT / ".cache" / "assets"
    folder.mkdir(parents=True, exist_ok=True)
    source = source if "local_file" in record else folder / (record["sha256"] + ".glb")
    if not source.exists() or digest(source) != record["sha256"]:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            candidate = Path(tmp) / "source.glb"
            urllib.request.urlretrieve(record["source"], candidate)
            if digest(candidate) != record["sha256"]:
                raise ValueError("Asset digest differs from the reviewed manifest")
            os.replace(candidate, source)
    data = source.read_bytes()
    magic, version, length, size, kind = struct.unpack_from("<4sIIII", data)
    if (magic, version, length, kind) != (b"glTF", 2, len(data), 0x4E4F534A):
        raise ValueError("Expected a self-contained binary glTF 2.0 asset")
    doc = json.loads(data[20:20 + size])
    for entry in doc.get("images", []) + doc["buffers"]:
        if "uri" in entry and not entry["uri"].startswith("data:"):
            raise ValueError("External glTF resources must be embedded")
    for material in doc.get("materials", []):
        material.get("extensions", {}).pop("KHR_materials_unlit", None)
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            labels = primitive.get("extras", {}).get("targetNames")
            if labels:
                mesh.setdefault("extras", {})["targetNames"] = labels
                break
    chunk = json.dumps(doc, separators=(",", ":")).encode()
    chunk += b" " * (-len(chunk) % 4)
    tail = data[20 + size:]
    packed = struct.pack("<4sIIII", magic, version, 20 + len(chunk) + len(tail), len(chunk), kind) + chunk + tail
    target = folder / (record["sha256"] + ".normalized.glb")
    if not target.exists() or target.read_bytes() != packed:
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
            stream.write(packed)
        os.replace(stream.name, target)
    return target
