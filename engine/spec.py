import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_record(record):
    for key in ("id", "author", "source", "license", "terms", "version", "commercial", "redistribution", "attribution", "sha256"):
        if not record.get(key):
            raise ValueError(f"Missing character manifest field {key}")
    return record


def asset_record(name):
    record = validate_record(read(f"assets/characters/{name}.json"))
    for key in ("head", "roles", "front_degrees"):
        if key not in record:
            raise ValueError(f"Missing character binding {key}")
    return record


def thresholds(style, variant):
    cuts = style["bands"][variant]
    if len(cuts) not in (1, 2) or cuts != sorted(set(cuts)) or not all(0 < x < 1 for x in cuts):
        raise ValueError("Specify one or two increasing shadow thresholds in (0, 1)")
    return cuts
