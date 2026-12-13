"""Package review footage and collect measured benchmark evidence."""

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from engine.spec import digest
from studio.execution import write_record
from studio.performance_review import inspect_sequence

OUT = Path("build/letter").resolve()
REEL = OUT / "The-Letter-review.mp4"
SHOTS = [
    ("arrival", 67),
    ("letter", 149),
    ("answer", 237),
    ("reaction", 355),
    ("silence", 450),
]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, args)], check=True)


def frames():
    folder = OUT / "frames"
    if (folder / "source.txt").read_text() != digest(OUT / "stage.blend"):
        raise RuntimeError("Preview does not match current Blender file")
    paths = [folder / f"shot_{i:04d}.png" for i in range(1, 481)]
    report = inspect_sequence(paths, (1920, 1080), cuts=(97, 193, 313, 409))
    write_record(OUT / "sequence.json", report)
    from director.comparison import corrections

    shots = {
        "arrival": (1, 96),
        "letter": (97, 192),
        "answer": (193, 312),
        "reaction": (313, 408),
        "silence": (409, 480),
    }
    attempts = OUT / "revision-counts.json"
    counts = json.loads(attempts.read_text()) if attempts.exists() else {}
    write_record(OUT / "corrections.json", corrections(report["issues"], shots, counts))
    if any(
        issue in ("wrong_dimensions", "unreadable_frame", "blank_frame")
        for _, issue in report["issues"]
    ):
        raise ValueError(report["issues"])
    sheet = Image.new("RGB", (1440, 540), "#16151a")
    for i, (name, f) in enumerate(SHOTS):
        shutil.copyfile(paths[f - 1], OUT / (name + ".png"))
        with Image.open(paths[f - 1]) as im:
            sheet.paste(
                im.convert("RGB").resize((480, 270), Image.Resampling.LANCZOS),
                ((i % 3) * 480 + (240 if i >= 3 else 0), (i // 3) * 270),
            )
    sheet.save(OUT / "board.jpg", quality=95)
    return report


def package():
    report = frames()
    ffmpeg(
        "-framerate",
        24,
        "-start_number",
        1,
        "-i",
        OUT / "frames/shot_%04d.png",
        "-i",
        OUT / "mix.wav",
        "-frames:v",
        480,
        "-c:v",
        "libx264",
        "-crf",
        16,
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "224k",
        "-movflags",
        "+faststart",
        REEL,
    )
    verify(report)


def verify(report):
    data = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(REEL)]
        )
    )
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next(s for s in data["streams"] if s["codec_type"] == "audio")
    if (
        video["width"],
        video["height"],
        video["avg_frame_rate"],
        video["nb_frames"],
    ) != (1920, 1080, "24/1", "480") or any(
        abs(float(track["duration"]) - 20) > 0.05 for track in (video, audio)
    ):
        raise RuntimeError("Wrong picture or sound duration / format")
    ffmpeg("-xerror", "-i", REEL, "-f", "null", "-")
    write_record(
        OUT / "media.json",
        {
            "streams": data["streams"],
            "sha256": digest(REEL),
            "issues": report["issues"],
            "status": "review_only",
        },
    )
    for study, start, length in [
        ("C-dialogue", 8, 9),
        ("D-walk", 0, 4),
        ("F-sequence", 4, 13),
    ]:
        ffmpeg(
            "-ss",
            start,
            "-i",
            REEL,
            "-t",
            length,
            "-vcodec",
            "libx264",
            "-crf",
            17,
            "-preset",
            "veryfast",
            "-c:a",
            "aac",
            OUT / (study + ".mp4"),
        )


if __name__ == "__main__":
    package()
