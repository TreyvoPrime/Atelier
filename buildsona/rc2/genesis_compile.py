"""Compile Genesis plans through the preserved V7 geometry exporter."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

from genesis import Genome, Event, History, generate, recipe, revise, digest, protected

ROOT = Path(__file__).resolve().parent

def compile_asset(history, year, output):
    import numpy as np
    import trimesh
    import v7
    from acceptance import inspect
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    document = history.document(year)
    g = history.at(year)
    key = digest({"plan": document["fingerprint"], "legacy": v7.REV,
                  "genesis": v7.hashfile(ROOT / "genesis.py"),
                  "compiler": v7.hashfile(Path(__file__))})
    stem = "genesis_" + key[:20]
    manifest = output / (stem + ".json")
    if manifest.exists():
        try:
            old = json.loads(manifest.read_text())
            if (old["cache_key"] == key and len(old["lods"]) == 2 and
                all(v7.hashfile(output / item["file"]) == item["sha256"] for item in old["lods"])):
                return old, True
        except (OSError, ValueError, KeyError, TypeError):
            pass
    b = v7.b
    b.reset(g.seed % 4)
    b.room(**recipe(g))
    # Facade detail changes geometry without narrowing entrances or modifying roof tiles.
    if g.ornament >= 45:
        y = -g.depth / 2 - .22
        for x in (-g.width / 2 + .23, g.width / 2 - .23):
            for level in range(g.levels):
                z = level * 3
                b.box((x, y, z + 1.5), (.16, .14, 2.65), "stone_light", .015)
                b.box((x, y, z + 2.78), (.31, .22, .19), "stone_light", .015)
        door_x = ((g.width // 3 // 2 + .5) * (g.width + .32) / (g.width // 3)
                  - (g.width + .32) / 2)
        b.box((door_x, y, 2.72), (.72, .18, .22), "stone_light", .015)
    b.v.uv()
    items = list(b.parts)
    doors = list(b.doors)
    rooms = list(b.rooms)
    checks = inspect(items, doors, rooms)
    if checks["errors"]:
        raise RuntimeError("clearance/geometry failure: " + repr(checks["errors"]))
    records = []
    for lod in (0, 1):
        scene = v7.scene_for(items, doors, lod)
        filename = stem + "_lod" + str(lod) + ".glb"
        path = output / filename
        temp = output / (stem + "_lod" + str(lod) + ".tmp.glb")
        scene.export(temp)
        loaded = trimesh.load(temp, force="scene")
        if not np.allclose(scene.bounds, loaded.bounds, atol=1e-4):
            raise RuntimeError("export bounds mismatch")
        for door in doors:
            transform, _ = loaded.graph.get(door["id"])
            expected = (v7.Y @ np.r_[door["hinge"], 1])[:3]
            if not np.allclose(transform[:3, 3], expected, atol=1e-5):
                raise RuntimeError("hinge drift: " + door["id"])
        records.append({"file": filename, "sha256": v7.hashfile(temp),
                        "triangles": sum(len(q.faces) for q in loaded.geometry.values()),
                        "bytes": temp.stat().st_size})
        temp.replace(path)
    if records[1]["triangles"] > records[0]["triangles"]:
        raise RuntimeError("LOD triangle regression")
    result = {"version": "8.0.0-dev1", "cache_key": key, "plan": document,
              "recipe": recipe(g), "protected": protected(g), "checks": checks,
              "lods": records, "units": "meters", "file_up": "Y",
              "authoring_up": "Z", "legacy_revision": v7.REV,
              "unverified": ["Blender", "visual quality", "actual Persona rigs",
                             "Accelerator integration", "full collision"]}
    temp = manifest.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temp.replace(manifest)
    return result, False

def demo():
    # Stable identity across replay. The year is relative to fictional construction.
    origin = Genome("radawn_merchant_01", "radawn", 24, 6, 9, 1,
                    "stone", "gable", "roof", 35, 40)
    history = History(origin).append(Event(45, "extend", 2))
    history = history.append(Event(80, "patronage", 85))
    history = history.append(Event(120, "reroof", "curved"))
    history = history.append(Event(150, "repair", None))
    rural = History(Genome("lakstin_cottage_01", "lakstin", 19, 6, 6, 1,
                           "timber", "gable", "roof", 25, 25))
    return [(history, y) for y in (0, 45, 120, 240)] + [(rural, 0)]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="genesis_output")
    parser.add_argument("--plans-only", action="store_true")
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for h, year in demo():
        g = h.at(year)
        proposed, review = revise(g)
        row = {"document": h.document(year), "recipe": recipe(g),
               "cortex_proposal": asdict(proposed), "cortex_review": review}
        if not args.plans_only:
            start = time.monotonic()
            row["asset"], row["cache_hit"] = compile_asset(h, year, out)
            row["seconds"] = round(time.monotonic() - start, 3)
        report.append(row)
        print(g.identity, year, "plan ready" if args.plans_only else "asset exported", flush=True)
    (out / "genesis_review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
