"""Selective comparison against the pinned production frames. No delivery path."""

import argparse
import json
import time
from pathlib import Path

import bpy
from PIL import Image

from engine.spec import digest
from production.letter_score import BASE, OUT, load
from studio.execution import write_record
from studio.inspector import inspect_rendered_image


def review(score, frames):
    folder = OUT / score.fingerprint[:16]
    stage = folder / "stage.blend"
    record = json.loads((folder / "execution.json").read_text())
    if (
        record["stage"] != digest(stage)
        or record["score"]["fingerprint"] != score.fingerprint
    ):
        raise ValueError("Stale stage")
    if not frames or any(not 1 <= f <= score.frames for f in frames):
        raise ValueError("Invalid sample frames")
    bpy.ops.wm.open_mainfile(filepath=str(stage))
    s = bpy.context.scene
    s.render.resolution_percentage = 30
    s.eevee.taa_render_samples = 5
    sheet = Image.new("RGB", (1152, 324 * len(frames)))
    stats = []
    for i, f in enumerate(frames):
        before = BASE / f"frames/shot_{f:04d}.png"
        dest = folder / f"sample-{f}.png"
        s.frame_set(f)
        s.render.filepath = str(dest)
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        stats.append(
            {
                "frame": f,
                "seconds": time.monotonic() - start,
                "old": digest(before),
                "new": digest(dest),
                "pixels": inspect_rendered_image(dest),
            }
        )
        for j, p in enumerate([before, dest]):
            with Image.open(p) as im:
                sheet.paste(
                    im.convert("RGB").resize((576, 324), Image.Resampling.LANCZOS),
                    (576 * j, 324 * i),
                )
    sheet.save(folder / "comparison.jpg", quality=94)
    write_record(folder / "samples.json", {"state": "manual_review", "samples": stats})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--recipe", type=Path)
    parser.add_argument("frames", type=int, nargs="+")
    args = parser.parse_args()
    review(load(args.recipe)[0], args.frames)
