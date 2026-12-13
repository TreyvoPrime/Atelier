"""Operator entry point for the cached stage. Writes review derivatives only."""

import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

from director.score import Invalid, compile_score
from engine.spec import digest
from studio.execution import write_record

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "productions/roses/letter"
BASE = ROOT / "build/letter"
OUT = ROOT / "build/letter-02"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load(path=None):
    bindings = read(DATA / "bindings.json")
    recipe = read(path or DATA / "score.json")
    return compile_score(recipe, bindings), bindings


def run(score, bindings, folder):
    import bpy

    from studio.performance_layers import attach, expressions, take
    from studio.performance_review import prop_contact
    from studio.table_performance import perform

    start = time.monotonic()
    for name, pin in bindings["assets"].items():
        if not (BASE / name).is_file() or digest(BASE / name) != pin:
            raise Invalid("revision", name, "Missing or changed stage dependency")
    bpy.ops.wm.open_mainfile(filepath=str(BASE / "stage.blend"))
    scene = bpy.context.scene
    if (scene.frame_start, scene.frame_end, scene.render.fps) != (
        1,
        score.frames,
        score.fps,
    ):
        raise Invalid("timeline", "stage", "Stage frame mismatch")
    tracks = read(BASE / "tracks.json")
    log = []
    for name, actor in bindings["actors"].items():
        mesh = scene.objects[name]
        rig = mesh.find_armature()
        if not rig or actor["head"] not in rig.pose.bones:
            raise Invalid("rig", name, "Missing armature or head")
        cues = [c for c in score.cues if c.actor == name]
        perform(rig, actor, cues, score)
        expressions(mesh, actor, cues, bindings["style"]["expressions"])
        for c in cues:
            if c.action == "speak":
                track = next(
                    r for r in tracks[name] if r["timeline"][0]["frame"] == c.start
                )
                take(mesh, track, c.start, c.end)
            if c.action == "place":
                g = next(
                    g for g in cues if g.action == "grasp" and g.end + 1 == c.start
                )
                prop = bindings["objects"][c.target]
                obj = scene.objects[prop["name"]]
                hand = "hand." + actor["hand"]
                attach(scene, rig, obj, hand, prop, g, c)
                log.append(
                    prop_contact(
                        scene,
                        rig,
                        hand,
                        obj,
                        g.start,
                        c.end,
                        min(c.end + 10, score.frames),
                        prop["surface"],
                    )
                )
    for name, power in bindings["style"]["lighting"].items():
        scene.objects[name].data.energy = power
    scene.frame_set(237)
    scene["score"] = score.fingerprint
    bpy.ops.wm.save_as_mainfile(
        filepath=str(folder / "stage.blend"), copy=True, relative_remap=True
    )
    write_record(
        folder / "execution.json",
        {
            "state": "review_only",
            "score": asdict(score),
            "stage": digest(folder / "stage.blend"),
            "dependencies": bindings["assets"],
            "contacts": log,
            "seconds": time.monotonic() - start,
            "limitations": [
                "calibrated table blocking only",
                "initial grip without finger curls",
                "cached energy-based speech, no phoneme alignment",
                "manual visual review required",
            ],
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        score, bindings = load(args.recipe)
        folder = OUT / score.fingerprint[:16]
        folder.mkdir(exist_ok=True, parents=True)
        write_record(folder / "plan.json", asdict(score))
        if args.execute:
            run(score, bindings, folder)
        print(folder)
    except (ValueError, KeyError, RuntimeError, OSError, StopIteration) as e:
        print(json.dumps(getattr(e, "issue", {"code": "execution", "reason": str(e)})))
        raise SystemExit(1) from e


if __name__ == "__main__":
    main()
