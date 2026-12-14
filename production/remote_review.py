"""Manually approved local review bridge. No polling, networking or uploads."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
JOBS = (
    ("timing", "test_motion_timing.py", 60),
    ("blender_walk", "test_grounded_walk_blender.py", 180),
    ("animation_plan", "test_animation_v2.py", 60),
    ("animation_academy", "test_animation_academy.py", 120),
    ("core_state_runtime", "test_core.py", 60),
    ("core_navigation", "test_core_navigation.py", 60),
    ("core_genesis", "test_core_genesis.py", 60),
    ("accelerator", "test_accelerator*.py", 120),
    ("virtuoso", "test_virtuoso.py", 120),
    ("virtuoso_evidence", "test_virtuoso_evidence.py", 60),
    ("environment_v4", "test_environment_v4.py", 60),
    ("environment_v4_city", "test_environment_v4_city.py", 120),
    ("environment_v4_compare", "test_environment_v4_compare.py", 60),
    ("monumental_composition", "test_monumental_composition.py", 60),
    ("surface_memory", "test_surface_memory.py", 120),
    ("surface_blender", "test_surface_blender.py", 180),
    ("genesis4_native", "test_genesis4_native.py", 300),
    ("environment_v3", "test_environment_v3.py", 120),
    ("environment_detail", "test_environment_detail.py", 60),
    ("environment_landmarks", "test_environment_landmarks.py", 60),
    ("urban_grammar", "test_urban_grammar.py", 60),
    ("facade_layout", "test_facade_layout.py", 60),
    ("roof_profiles", "test_roof_profiles.py", 60),
    ("urban_blender", "test_urban_blender.py", 240),
    ("synapse_kernel", "test_synapse.py", 120),
    ("synapse_evidence", "test_synapse_evidence.py", 120),
    ("synapse_departments", "test_synapse_departments.py", 120),
    ("synapse_blender_projection", "test_synapse_blender.py", 180),
    ("ascension_core", "test_ascension.py", 60),
    ("ascension_blender_camera", "test_ascension_blender.py", 180),
    ("blender_animation_v2", "test_animation_v2_blender.py", 240),
)


def run(output, revision):
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=15
    ).strip()
    if actual != revision:
        raise ValueError("Checkout does not match the approved commit")
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                               cwd=ROOT, text=True, timeout=15).strip():
        raise ValueError("Tracked files differ from approved checkout")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    scratch = output / "scratch"
    scratch.mkdir()
    # Minimize inherited credentials; this is not an OS security sandbox.
    allowed = {"path", "systemroot", "windir", "comspec", "pathext",
               "temp", "tmp", "tmpdir", "ld_library_path"}
    env = {k: v for k, v in os.environ.items() if k.lower() in allowed}
    for key in ("BLENDER_USER_CONFIG", "BLENDER_USER_SCRIPTS", "BLENDER_USER_DATAFILES"):
        env[key] = str(scratch / key.lower())
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["ATELIER_REVIEW_METRICS"] = str(output / "motion-metrics.json")
    env["ATELIER_ANIMATION_V2_METRICS"] = str(output / "animation-v2-metrics.json")
    results = []
    files = []
    for name, pattern, limit in JOBS:
        started = time.monotonic()
        args = [sys.executable, "-m", "unittest", "discover",
                "-s", "tests", "-p", pattern, "-v"]
        try:
            p = subprocess.run(args, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True,
                               encoding="utf-8", errors="replace", timeout=limit)
            log, code = p.stdout, p.returncode
        except subprocess.TimeoutExpired as exc:
            log = exc.stdout or ""
            if isinstance(log, bytes):
                log = log.decode("utf-8", errors="replace")
            log += "\nTIMEOUT\n"
            code = 124
        except OSError as exc:
            log, code = str(exc), 125
        path = output / (name + ".log")
        path.write_text(log, encoding="utf-8")
        files.append(path)
        results.append({"job": name, "exit_code": code,
                        "seconds": round(time.monotonic() - started, 2)})
        print(name, "PASS" if code == 0 else "FAIL", flush=True)
    metrics = output / "motion-metrics.json"
    # A successful unittest discovery can still mean zero tests. Require
    # positive evidence for both jobs and a synthetic evaluation record.
    for result, logpath in zip(results, files):
        import re
        match = re.search(r"Ran (\d+) tests?", logpath.read_text(encoding="utf-8"))
        result["tests"] = int(match.group(1)) if match else 0
        if result["tests"] < 1 and result["exit_code"] == 0:
            result["exit_code"] = 126
    if results[1]["exit_code"] == 0 and not metrics.is_file():
        results[1]["exit_code"] = 126
    v2_metrics = output / "animation-v2-metrics.json"
    if results[-1]["exit_code"] == 0 and not v2_metrics.is_file():
        results[-1]["exit_code"] = 126
    report = {"revision": actual, "python": sys.version.split()[0],
              "jobs": results,
              "passed": all(r["exit_code"] == 0 for r in results),
              "scope": "synthetic rig only; no artistic approval or private assets"}
    report_path = output / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    files.append(report_path)
    if metrics.is_file():
        files.append(metrics)
    if v2_metrics.is_file():
        files.append(v2_metrics)
        from production.motion_replay import write_replay
        try:
            replay = output / "motion-replay.html"
            write_replay(v2_metrics, replay)
            files.append(replay)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            print("Replay unavailable:", exc)
    bundle = output / "review.zip"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.name)
    print("Review bundle:", bundle)
    print("Inspect logs before sharing; they can contain local paths.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.revision))
