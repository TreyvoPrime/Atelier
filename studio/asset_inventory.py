"""Discover and resolve local production assets without importing Blender."""
import argparse
import json
from pathlib import Path
import re

MODEL_EXTS = {".fbx", ".gltf", ".glb", ".obj"}
KINDS = {
    "model": MODEL_EXTS | {".blend", ".usd", ".usda", ".usdc", ".usdz"},
    "image": {".png", ".jpg", ".jpeg", ".tga", ".bmp", ".webp", ".exr"},
    "audio": {".wav", ".mp3", ".ogg", ".flac", ".m4a"},
    "archive": {".zip", ".7z", ".rar"},
    "animation": {".bvh", ".anim"},
    "material": {".mtl", ".sbsar"},
    "documentation": {".txt", ".md", ".pdf"},
}


def inventory(root):
    """Yield categorized files within the selected root."""
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Asset root must be a directory: {root}")
    for path in root.rglob("*"):
        suffix = path.suffix.casefold()
        kind = next((key for key, extensions in KINDS.items() if suffix in extensions), None)
        if kind and path.is_file() and path.resolve().is_relative_to(root):
            yield path.relative_to(root), kind


def tokens(value):
    return set(re.findall(r"[a-z0-9]+", value.casefold()))


def search(records, query, kind=None):
    terms = tokens(query)
    ranked = []
    for path, category in records:
        if kind and category != kind:
            continue
        name_terms = tokens(path.stem)
        if terms <= tokens(path.as_posix()):
            ranked.append((-(len(terms & name_terms)), path.as_posix().casefold(), path, category))
    return [(path, category) for _, _, path, category in sorted(ranked)]


def resolve_model(root, request, records):
    """Use an exact path or an unambiguous filename/stem from the local index."""
    relative = Path(request)
    root = Path(root).resolve()
    candidate = (root / relative).resolve()
    if relative.is_absolute() or not candidate.is_relative_to(root):
        raise ValueError(f"Asset path must stay inside its library: {request}")
    if candidate.suffix.casefold() in MODEL_EXTS and candidate.is_file():
        return candidate
    matches = []
    if relative.parent == Path("."):
        key = relative.name.casefold()
        matches = [path for path, kind in records if kind == "model"
                   and path.suffix.casefold() in MODEL_EXTS
                   and key == (path.name if relative.suffix else path.stem).casefold()]
    if len(matches) == 1:
        return (root / matches[0]).resolve()
    if matches:
        options = ", ".join(sorted(path.as_posix() for path in matches))
        raise ValueError(f"Ambiguous asset {request!r}. Choose a relative path: {options}")
    raise ValueError(f"Missing or unsupported model {request!r} in {root}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    matches = search(inventory(args.root), args.query, args.kind)
    print(json.dumps([dict(file=path.as_posix(), kind=kind)
                      for path, kind in matches[:args.limit]], indent=2))


if __name__ == "__main__":
    main()

