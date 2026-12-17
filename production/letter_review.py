"""Generate unapproved review media. Delivery stays under studio.execution."""

import json
import sys

import bpy
from PIL import Image

from engine.spec import digest
from production.letter import OUT
from studio.execution import record_board
from studio.inspector import inspect_stage

FRAMES = [67, 149, 237, 355, 450]


def board(s, plan):
    sheet = Image.new("RGB", (1440, 540), "#16151a")
    paths = []
    for i, (f, shot) in enumerate(zip(FRAMES, plan["shots"])):
        s.frame_set(f)
        path = OUT / (shot["id"] + ".png")
        paths.append(path)
        s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        with Image.open(path) as im:
            sheet.paste(
                im.convert("RGB").resize((480, 270), Image.Resampling.LANCZOS),
                ((i % 3) * 480 + (240 if i >= 3 else 0), (i // 3) * 270),
            )
    sheet.save(OUT / "board.jpg", quality=94)
    audit(s, plan)


def audit(s, plan):
    from studio.performance_review import (
        articulation,
        check_sources,
        check_speech,
        plant_drift,
        prop_contact,
    )
    from studio.rose_assets import resolve_asset_root

    paths = [OUT / (shot["id"] + ".png") for shot in plan["shots"]]
    sources = json.loads((OUT / "asset-sources.json").read_text())
    cast = json.loads((OUT / "ensemble.json").read_text())
    for i, rec in enumerate(cast):
        rec["file"] = (
            rec["path"]
            if i < 2 or "/" in rec["path"]
            else "Character_Assets/" + rec["path"]
        )
    root = resolve_asset_root()
    for rec in cast:
        if rec["file"].startswith("Character_Assets/") and not (root / rec["file"]).is_file():
            legacy = rec["file"].replace("Character_Assets/", "Meshy_Assets/", 1)
            if (root / legacy).is_file():
                rec["file"] = legacy
    source_faults = check_sources(root, sources + cast)
    from production.letter_audio import LINES, VOICES

    takes = json.loads((OUT / "speech.json").read_text())
    if len(takes) != len(LINES):
        source_faults.append(("dialogue", "missing_take"))
    for i, (take, (start, role, line)) in enumerate(zip(takes, LINES)):
        if (take["name"], take["voice_id"]) != VOICES[role] or (
            take["start"],
            take["role"],
            take["line"],
        ) != (start, role, line):
            source_faults.append((role, "incorrect_take"))
        if not (OUT / f"line{i}.wav").is_file():
            source_faults.append((role, "missing_recording"))
    tracks = json.loads((OUT / "tracks.json").read_text())
    checks = {}
    for name, rows in tracks.items():
        mesh = s.objects[name]
        bones = (
            ["thigh.R", "shin.R", "hand.R"]
            if name == "Kordian"
            else ["spine.005", "hand.L", "forearm.L"]
        )
        faults = articulation(mesh, bones)
        keys = mesh.data.shape_keys
        curve = next(
            fc
            for fc in keys.animation_data.action.fcurves
            if fc.data_path == keys.key_blocks["jawOpen"].path_from_id("value")
        )
        for row in rows:
            faults += check_speech(
                row, {v["frame"]: curve.evaluate(v["frame"]) for v in row["timeline"]}
            )
        checks[name] = faults
    contact = prop_contact(
        s,
        s.objects["Kordian body"],
        "hand.R",
        s.objects["Linen paper"],
        1,
        143,
        193,
        0.76,
    )
    plants = plant_drift(
        s,
        s.objects["Kordian body"],
        [
            ("foot.R" if i % 2 == 0 else "foot.L", 3 + 11 * i, 10 + 11 * i)
            for i in range(7)
        ],
    )
    evidence = {
        "stance_intervals": plants,
        "sources": sources,
        "cast": cast,
        "voice": json.loads((OUT / "speech.json").read_text()),
        "source_faults": source_faults,
        "control_faults": checks,
        "contact": contact,
    }
    (OUT / "manifest.json").write_text(json.dumps(evidence, indent=2))
    report = inspect_stage(s, paths, quality="final")
    if any(plant["drift_m"] > 0.025 for plant in plants):
        report["blocking_defects"].append(
            {"check": "ankle_drift", "detail": str(plants)}
        )
    if source_faults or any(checks.values()):
        report["blocking_defects"].append(
            {
                "check": "asset_or_control_failure",
                "detail": str((source_faults, checks)),
            }
        )
    if (
        contact["max_tip_gap"][0] > 0.012
        or contact["max_rest_height"][0] > 0.006
        or contact["min_rest_height"][0] < -0.002
    ):
        report["blocking_defects"].append(
            {"check": "paper_contact", "detail": str(contact)}
        )
    (OUT / "audit.json").write_text(
        json.dumps({"frames": FRAMES, "stage": digest(OUT / "stage.blend")}, indent=2)
    )
    sequence = OUT / "sequence.json"
    if sequence.exists():
        for f, defect in json.loads(sequence.read_text())["issues"]:
            report["blocking_defects"].append({"check": defect, "detail": f"frame {f}"})
    report["blocking_defects"].append(
        {
            "check": "performance_review",
            "detail": "Facial acting, prop contact and foot plants require review",
        }
    )
    report["technical_validation"]["passed"] = not any(
        item["check"] != "performance_review" for item in report["blocking_defects"]
    )
    report["passed"] = False
    (OUT / "inspection.json").write_text(json.dumps(report, indent=2))
    record_board(OUT, plan, report, False)


def render(s):
    folder = OUT / "frames"
    folder.mkdir(exist_ok=True)
    stamp = folder / "source.txt"
    key = digest(OUT / "stage.blend")
    if stamp.exists() and stamp.read_text() != key:
        raise ValueError("Stage changed; archive previous frames before rendering")
    stamp.write_text(key)
    s.render.filepath = str(folder / "shot_")
    s.render.use_overwrite = False
    s.render.image_settings.compression = 8
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "stage.blend"))
    s = bpy.context.scene
    if "--board" in sys.argv:
        board(s, json.loads(s["director_plan"]))
    if "--audit" in sys.argv:
        audit(s, json.loads(s["director_plan"]))
    if "--preview" in sys.argv:
        render(s)
