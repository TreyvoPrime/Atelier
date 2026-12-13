"""Bounded nonverbal reaction preview using the same compiled performance."""

import json
import time

import bpy

from engine.spec import digest
from production.letter_evidence import ffmpeg
from production.letter_score import OUT, load
from studio.execution import write_record
from studio.performance_review import inspect_sequence


def preview(start, end):
    score, bindings = load()
    if not 1 <= start < end <= score.frames or any(
        t["start"] <= end and t["end"] >= start for t in bindings["takes"].values()
    ):
        raise ValueError("Use a silent interval in the score")
    folder = OUT / score.fingerprint[:16]
    stage = folder / "stage.blend"
    record = json.loads((folder / "execution.json").read_text())
    if record["stage"] != digest(stage):
        raise ValueError("Stale stage")
    bpy.ops.wm.open_mainfile(filepath=str(stage))
    s = bpy.context.scene
    s.frame_start, s.frame_end = start, end
    s.render.resolution_percentage = 40
    s.eevee.taa_render_samples = 4
    s.render.filepath = str(folder / "reaction_")
    t = time.monotonic()
    bpy.ops.render.render(animation=True)
    frames = [folder / f"reaction_{f:04d}.png" for f in range(start, end + 1)]
    result = inspect_sequence(frames, (768, 432))
    result.update(
        seconds=time.monotonic() - t, frames=[start, end], state="manual_review"
    )
    write_record(folder / "motion.json", result)
    if result["issues"]:
        raise ValueError(result["issues"])
    ffmpeg(
        "-framerate",
        score.fps,
        "-start_number",
        start,
        "-i",
        folder / "reaction_%04d.png",
        "-frames:v",
        len(frames),
        "-vcodec",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        folder / "reaction.mp4",
    )


if __name__ == "__main__":
    preview(279, 312)
