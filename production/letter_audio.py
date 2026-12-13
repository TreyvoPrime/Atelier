"""Record only the three requested lines through Atelier's speech cache."""

import json
import os
import subprocess
import sys
from pathlib import Path

from audio.elevenlabs import ElevenLabsClient

OUT = Path("build/letter")
VOICES = {
    "Kordian": ("Kordian - MC Even Roses Die", "lyFUu1b6weGmo4oJRF7Z"),
    "Rosery": ("Rosery -MC Chakel", "dl915e9vcvcAKKitx7ig"),
}
LINES = [
    (5.3, "Kordian", "They told me to come back tomorrow."),
    (8.4, "Rosery", "Tomorrow? That's what they told you yesterday."),
    (14.1, "Kordian", "I don't know what else to do."),
]


def record():
    OUT.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key and Path(".env").is_file():
        key = next(
            (
                line.partition("=")[2].strip().strip('"')
                for line in Path(".env").read_text().splitlines()
                if line.startswith("ELEVENLABS_API_KEY=")
            ),
            None,
        )
    client = ElevenLabsClient(api_key=key)
    report = []
    for i, (start, role, line) in enumerate(LINES):
        name, vid = VOICES[role]
        path = OUT / f"line{i}.mp3"
        info = client.generate_speech(vid, line, path, approved="--record" in sys.argv)
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(path),
                "-ac",
                "1",
                "-ar",
                "24000",
                str(path.with_suffix(".wav")),
            ],
            check=True,
        )
        report.append(
            {
                "start": start,
                "role": role,
                "name": name,
                "voice_id": vid,
                "line": line,
                "key": info["cache_key"],
            }
        )
        (OUT / "speech.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    record()
