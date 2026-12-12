"""Stage a reviewed static or rigged asset in a packed, local Blender library."""
import argparse
import json
from pathlib import Path

import bpy

from engine.spec import validate_record
from geometry.importers import load_objects
from production.assets import prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix.lower() != ".blend":
        parser.error("Choose a new .blend output path")
    record = validate_record(json.loads(args.manifest.read_text(encoding="utf-8")))
    source = prepare(record)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in load_objects(source):
        obj["atelier_id"] = record["id"]
    bpy.ops.file.pack_all()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
