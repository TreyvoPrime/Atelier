"""Run approved Blender operations in isolated local processes."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from engine.spec import ROOT, read
from production.scene_spec import load_recipe

JOBS = ROOT / "build/jobs"


def command(job, dest):
    action = job.get("action")
    if action == "guides" and set(job) == {"action", "character"}:
        name = job["character"]
        if isinstance(name, str) and name in read("productions/roses/project.json")["characters"]:
            return ["studio", "guides", "--character", name, "--out", str(dest / "guides.blend")]
    if action == "inspect" and set(job) == {"action"}:
        return ["studio", "inspect"]
    if action == "render" and set(job) == {"action", "recipe", "quality"}:
        load_recipe(dest / "recipe.json")
        if job["quality"] in ("preview", "final"):
            return ["production.scene", str(dest / "recipe.json"), "--quality", job["quality"],
                    "--output", str(dest / "frames")]
    raise ValueError("Invalid job manifest")


def publish(dest, data):
    stage = dest / "state.tmp"
    stage.write_text(json.dumps(data, indent=2))
    os.replace(stage, dest / "state.json")


def run(job):
    if not isinstance(job, dict):
        raise ValueError("Expected job object")
    dest = JOBS / uuid4().hex
    dest.mkdir(parents=True)
    (dest / "job.json").write_text(json.dumps(job))
    if "recipe" in job:
        (dest / "recipe.json").write_text(json.dumps(job["recipe"]))
    state = {"id": dest.name, "status": "starting", "retry_limit": 0}
    publish(dest, state)
    print(dest.name, flush=True)
    start = time.monotonic()
    process = None
    try:
        args = command(job, dest)
        log = dest / "execution.log"
        with log.open("wb") as stream:
            process = subprocess.Popen([sys.executable, "-u", "-m", *args], cwd=ROOT,
                                       stdout=stream, stderr=subprocess.STDOUT)
            while process.poll() is None:
                if (dest / "cancel").exists():
                    state["status"] = "cancelled"
                    return
                free = shutil.disk_usage(dest).free
                if free < 256 * 1024**2:
                    raise RuntimeError("Free space below 256 MiB")
                state.update(status="running", free_bytes=free, pid=process.pid,
                             frames=len(list((dest / "frames").glob("frame-*.png"))),
                             guides=log.read_bytes().count(b"GUIDE "))
                publish(dest, state)
                time.sleep(.5)
        if process.returncode:
            raise RuntimeError(f"Worker exit {process.returncode}. See execution.log")
        if job["action"] == "render":
            recipe, catalog = load_recipe(dest / "recipe.json")
            video = dest / "frames/scene.mp4"
            probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                             "-show_streams", "-of", "json", str(video)], timeout=30)
            info = json.loads(probe)["streams"][0]
            state["frames"] = len(list(video.parent.glob("frame-*.png")))
            expected = recipe["duration"] * recipe["fps"]
            if state["frames"] != expected or int(info["nb_frames"]) != expected:
                raise ValueError("Frame count mismatch")
            if [info["width"], info["height"]] != catalog["quality"][job["quality"]]["size"]:
                raise ValueError("Resolution mismatch")
        else:
            result = next(json.loads(line)["result"] for line in log.read_text(errors="replace").splitlines()
                          if line.startswith('{"result":'))
            state["result"] = result
            if job["action"] == "guides":
                state["guides"] = len(result["packed_views"])
                if not state["guides"] or (dest / "guides.blend").stat().st_size != result["bytes"]:
                    raise ValueError("Guide validation failed")
        state["status"] = "completed"
    except (Exception, KeyboardInterrupt) as error:
        state.update(status="failed", error=str(error) or type(error).__name__)
        raise
    finally:
        if process and process.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            else:
                process.kill()
            process.wait(timeout=15)
        state["elapsed_seconds"] = round(time.monotonic()-start, 2)
        publish(dest, state)
        print(json.dumps(state))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path, nargs="?")
    parser.add_argument("--cancel")
    args = parser.parse_args()
    if args.cancel:
        from uuid import UUID
        folder = JOBS / UUID(args.cancel).hex
        (folder / "cancel").touch()
    elif args.manifest:
        run(json.loads(args.manifest.read_text(encoding="utf-8-sig")))
    else:
        parser.error("Supply a job file or --cancel ID")
