"""Validate the operator-facing recipe without loading Blender."""
import json
from pathlib import Path

from engine.spec import read


def load_recipe(path):
    catalog = read("production/catalog.json")
    source = json.loads(Path(path).read_text(encoding="utf-8"))
    allowed = {"version", "character", "environment", "camera", "lighting", "expression",
               "fps", "duration", "sequence"}
    if not isinstance(source, dict) or set(source) - allowed:
        raise ValueError("Scene must be an object containing only documented fields")
    scene = catalog["defaults"] | source
    if type(scene.get("version")) is not int or scene["version"] != catalog["version"]:
        raise ValueError("Scene version must be 1")
    for key, choices in (("character", catalog["characters"]), ("environment", catalog["environments"]),
                         ("camera", catalog["cameras"]), ("lighting", catalog["lights"])):
        if not isinstance(scene.get(key), str) or scene[key] not in choices:
            raise ValueError(f"{key} must be one of {', '.join(choices)}")
    character = catalog["characters"][scene["character"]]
    expression = scene["expression"]
    if not isinstance(expression, str) or expression not in character["expressions"]:
        raise ValueError("Choose a registered expression for this character")
    fps, duration = scene["fps"], scene.get("duration")
    if type(fps) is not int or fps not in (12, 24):
        raise ValueError("fps must be 12 or 24")
    if type(duration) is not int or not 1 <= duration <= 30:
        raise ValueError("duration must be a whole number from 1 to 30 seconds")
    sequence = scene.get("sequence")
    if not isinstance(sequence, list) or not 1 <= len(sequence) <= 16:
        raise ValueError("Provide 1–16 sequence entries")
    elapsed = 0
    for index, entry in enumerate(sequence):
        if not isinstance(entry, dict) or set(entry) - {"clip", "seconds", "blend"}:
            raise ValueError(f"Invalid sequence entry {index + 1}")
        clip, seconds, blend = entry.get("clip"), entry.get("seconds"), entry.get("blend", 0)
        if not isinstance(clip, str) or clip not in catalog["clips"]:
            raise ValueError(f"Unknown clip in entry {index + 1}")
        if type(seconds) is not int or seconds < 1:
            raise ValueError("Clip duration must be a positive whole number")
        if type(blend) not in (int, float) or not 0 <= blend <= min(1, elapsed, seconds):
            raise ValueError("blend must be 0–1 seconds and fit both the sequence and current entry")
        elapsed += seconds
    if elapsed != duration:
        raise ValueError("Sequence durations must sum to the scene duration")
    return scene, catalog
