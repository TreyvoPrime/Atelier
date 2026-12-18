"""Evidence gates for the storyboard, render and sequencer handoffs."""

import json
import os
from tempfile import NamedTemporaryFile

from engine.spec import digest
from studio.world import fingerprint

DELIVERY = {"720p", "1080p"}


def write_record(path, record):
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as tmp:
        json.dump(record, tmp, indent=2, allow_nan=False)
    os.replace(tmp.name, path)


def evidence(folder, plan):
    files = ["stage.blend", "board.jpg", "audit.json", "inspection.json"]
    files.extend(shot["id"] + ".png" for shot in plan["shots"])
    missing = [name for name in files if not (folder / name).is_file()]
    if missing:
        raise ValueError(f"Missing review dependencies {missing}")
    return {
        "plan": fingerprint(plan),
        "files": {name: digest(folder / name) for name in files},
    }


def blockers(report):
    issues = [item["check"] for item in report["blocking_defects"]]
    if (
        report["technical_validation"]["passed"] is not True
        or (report["passed"] is not True and not issues)
    ):
        issues.append("technical_validation")
    return issues


def record_board(folder, plan, report, blockout):
    issues = blockers(report)
    state = "validation_failed" if issues else "ready_for_artistic_review"
    write_record(
        folder / "review.json",
        dict(
            state=state,
            blockers=issues,
            blockout=blockout,
            quality=report["quality_tier"],
            evidence=evidence(folder, plan),
        ),
    )


def require_review(folder, plan, mode):
    path = folder / "review.json"
    if not path.exists():
        raise ValueError(
            "Rebuild the storyboard to record technical inspection evidence"
        )
    record = json.loads(path.read_text())
    report = json.loads((folder / "inspection.json").read_text())
    issues = blockers(report)
    if issues or record["state"] != "ready_for_artistic_review" or record["blockers"]:
        raise ValueError(f"Technical review blocked by {issues or record['blockers']}")
    if mode in DELIVERY and (record["blockout"] or report["quality_tier"] != "final"):
        raise ValueError(
            "Delivery requires a final-quality storyboard without blockout"
        )
    if record["evidence"] != evidence(folder, plan):
        raise ValueError(
            "Storyboard evidence changed. Rebuild and review the affected scene."
        )
    return fingerprint(record)


def edit_evidence(out, plan, *, include_exr=False):
    files = ["edit.blend"] + [shot["id"] + ".mp4" for shot in plan["shots"]]
    hashes = {name: digest(out / name) for name in files}
    if include_exr:
        for shot in plan["shots"]:
            sid = shot["id"]
            color_dir = out / sid / "exr" / "color"
            data_dir = out / sid / "exr" / "data"
            color_files = sorted(p for p in color_dir.glob("*.exr") if p.is_file()) if color_dir.is_dir() else []
            data_files = sorted(p for p in data_dir.glob("*.exr") if p.is_file()) if data_dir.is_dir() else []
            if [p.name for p in color_files] != [p.name for p in data_files]:
                raise ValueError(f"Split EXR color/data mismatch for shot {sid}")
            for p in color_files:
                hashes[f"{sid}/exr/color/{p.name}"] = digest(p)
            for p in data_files:
                hashes[f"{sid}/exr/data/{p.name}"] = digest(p)
    return hashes


def require_edit(out, plan, approval):
    record = json.loads((out / "render.json").read_text())
    if record["approval"] != approval or record["files"] != edit_evidence(out, plan):
        raise ValueError("Edit or shot media changed since the complete render")
    return record
