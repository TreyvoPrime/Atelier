import argparse
import json
from pathlib import Path
import sys

from studio.references import PROJECT, intake, checkout, store_revision, compare, ATTRIBUTES


def main():
    profiles = json.loads((PROJECT / "project.json").read_text())["characters"]
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["intake", "checkout", "save", "guides", "compare", "inspect", "hardware"])
    parser.add_argument("--character", choices=list(profiles))
    parser.add_argument("--file", type=Path)
    parser.add_argument("--view", default="front")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--revision", type=int)
    parser.add_argument("--unlock", nargs="+", choices=sorted(ATTRIBUTES), default=[])
    args = parser.parse_args()
    folder = PROJECT / "library"
    identity = args.character
    if args.action == "hardware":
        from studio.hardware import probe
        return probe()
    if args.action == "inspect":
        from production.assets import prepare
        from engine.spec import asset_record
        from studio.bridge import inspect_asset
        if args.file and args.file.suffix.lower() not in {".glb", ".obj", ".gltf", ".fbx"}:
            parser.error("Use a local GLB, OBJ, glTF or FBX")
        return inspect_asset(args.file.resolve() if args.file else prepare(asset_record("hair-study")))
    if not identity:
        parser.error("--character is required")
    if args.action == "intake":
        profile = profiles[identity]
        return intake(identity, profile, args.file or Path.home() / "Downloads" / profile["archive"], folder)
    if args.action == "save":
        if not args.file:
            parser.error("Supply the edited checkout using --file")
        edit = json.loads(args.file.read_text(encoding="utf-8-sig"))
        return store_revision(folder, identity, edit["spec"], edit["revision"], args.unlock)
    revision, spec = checkout(folder, identity, args.revision)
    if not args.out or args.out.exists():
        parser.error("Provide a new --out path")
    output = args.out.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.action == "checkout":
        output.write_text(json.dumps({"revision": revision, "spec": spec}, indent=2))
        return {"revision": revision, "views": list(spec["evidence"]), "flags": spec["flags"]}
    if args.action == "compare":
        if not args.file or args.view not in spec["evidence"] or args.view == "concept":
            parser.error("Select a matching --view and a candidate image using --file")
        reference = folder / (spec["evidence"][args.view]["sha256"] + ".png")
        return compare(reference, args.file, output)
    if output.suffix != ".blend":
        parser.error("Choose a .blend file")
    from studio.bridge import guides
    return guides(folder, spec, output)


if __name__ == "__main__":
    try:
        print(json.dumps({"result": main()}))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)
