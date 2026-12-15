"""Fail-closed review gate for long-form cinematic production.

Validates evidence and review records, not artistic truth or reviewer identity.
Call before scheduling expensive renders; this module does not render.
"""
import argparse
import hashlib
import json
from pathlib import Path

BENCHMARKS = ("locomotion", "interaction", "effects", "ensemble", "continuity")
CHECKS = ("grounding", "deformation", "intersections", "acting", "style",
          "pacing", "spatial_continuity", "camera", "effects", "asset_identity")
ACTIONS = ("animatic", "final-render", "delivery")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect(manifest, root, action):
    """Return blockers. Every missing or stale requirement blocks promotion."""
    if action not in ACTIONS:
        return ["unknown action"]
    if not isinstance(manifest, dict):
        return ["manifest must be an object"]
    root = Path(root).resolve()
    errors = []

    def file_record(record, label):
        if not isinstance(record, dict):
            errors.append(label + ": missing file record")
            return None
        try:
            rel = Path(record["path"])
            if rel.is_absolute():
                raise ValueError("absolute path")
            path = (root / rel).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError("missing or outside evidence root")
            actual = digest(path)
            if actual != record["sha256"]:
                raise ValueError("digest mismatch")
            return actual
        except (KeyError, TypeError, ValueError, OSError) as exc:
            errors.append(label + ": " + str(exc))
            return None

    if manifest.get("version") != 1:
        errors.append("unsupported manifest version")
    if manifest.get("backend") != "blender-native":
        errors.append("native Blender route not declared; legacy fallback blocked")
    if manifest.get("unresolved_blockers") != []:
        errors.append("unresolved blockers or missing blocker declaration")
    inputs = manifest.get("inputs")
    pins = {}
    if not isinstance(inputs, dict) or not inputs:
        errors.append("missing pinned input files")
    else:
        for name, record in sorted(inputs.items()):
            pins[name] = file_record(record, "input " + name)
    for name in ("release_lock", "asset_manifest", "timeline", "render_settings"):
        if name not in pins:
            errors.append("missing input pin: " + name)
    fingerprint = hashlib.sha256(json.dumps(pins, sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()

    timeline = None
    if isinstance(inputs, dict) and pins.get("timeline"):
        try:
            timeline = json.loads((root / inputs["timeline"]["path"]).read_text(encoding="utf-8-sig"))
            if not isinstance(timeline, dict):
                raise ValueError("timeline must be an object")
            if type(timeline.get("total_frames")) is not int or timeline["total_frames"] < 1:
                raise ValueError("invalid pinned total_frames")
            if not isinstance(timeline.get("shots"), list) or not timeline["shots"]:
                raise ValueError("missing pinned shots")
            if any(not isinstance(s, dict) for s in timeline["shots"]):
                raise ValueError("invalid pinned shot")
        except (OSError, ValueError, TypeError) as exc:
            errors.append("timeline: " + str(exc))
            timeline = None

    def review(record, label, required_checks=CHECKS, required_kind="motion"):
        if not isinstance(record, dict):
            errors.append(label + ": missing review")
            return
        artifact = file_record(record.get("artifact"), label + " artifact")
        if record.get("kind") != required_kind:
            errors.append(label + ": wrong evidence kind")
        if record.get("input_digest") != fingerprint:
            errors.append(label + ": stale input fingerprint")
        if record.get("reviewed_sha256") != artifact or artifact is None:
            errors.append(label + ": review does not match artifact")
        if record.get("decision") != "approved" or record.get("reviewer_role") != "creator":
            errors.append(label + ": creator approval missing")
        if not isinstance(record.get("reviewer"), str) or not record["reviewer"].strip():
            errors.append(label + ": reviewer missing")
        if not isinstance(record.get("notes"), str) or not record["notes"].strip():
            errors.append(label + ": review notes missing")
        checks = record.get("checks")
        if not isinstance(checks, dict):
            checks = {}
        for check in required_checks:
            if checks.get(check) != "pass":
                errors.append(label + ": " + check + " not passed")
        file_record(record.get("technical_report"), label + " technical report")

    benchmarks = manifest.get("benchmarks")
    if not isinstance(benchmarks, dict):
        benchmarks = {}
    for name in BENCHMARKS:
        review(benchmarks.get(name), "benchmark " + name)

    budget = manifest.get("budget")
    if not isinstance(budget, dict):
        errors.append("budget missing")
    else:
        attempts, limit = budget.get("attempts"), budget.get("attempt_limit")
        if (type(attempts) is not int or type(limit) is not int
                or attempts < 0 or limit < 1 or attempts >= limit):
            errors.append("attempt budget exhausted or invalid")
        if budget.get("repeated_failure") is not False:
            errors.append("repeated failure unresolved")
        if budget.get("usage_state") not in ("within-budget", "unknown"):
            errors.append("usage budget exhausted or undeclared")
        if budget.get("usage_state") == "unknown" and budget.get("unknown_usage_acknowledged") is not True:
            errors.append("unknown usage requires operator acknowledgement")

    if action in ("final-render", "delivery"):
        review(manifest.get("animatic"), "complete animatic")
        shots = manifest.get("shots")
        if not isinstance(shots, list) or not shots:
            errors.append("missing shot reviews")
        else:
            seen = set()
            next_frame = 1
            for shot in shots:
                if not isinstance(shot, dict):
                    errors.append("invalid shot")
                    continue
                sid = shot.get("id")
                if not isinstance(sid, str) or not sid or sid in seen:
                    errors.append("invalid or duplicate shot ID")
                else:
                    seen.add(sid)
                start, end = shot.get("start"), shot.get("end")
                if type(start) is not int or type(end) is not int or start != next_frame or end < start:
                    errors.append("shot frame coverage invalid: " + str(sid))
                else:
                    next_frame = end + 1
                review(shot.get("review"), "shot " + str(sid))
            total = manifest.get("total_frames")
            if type(total) is not int or total < 1 or next_frame - 1 != total:
                errors.append("timeline frame coverage mismatch")
        if timeline is not None and isinstance(shots, list):
            def ranges(items):
                return [(s.get("id"), s.get("start"), s.get("end"))
                        for s in items if isinstance(s, dict)]
            if (ranges(shots) != ranges(timeline["shots"])
                    or manifest.get("total_frames") != timeline["total_frames"]):
                errors.append("shot reviews do not match pinned timeline")
        if manifest.get("roster_required") is True:
            review(manifest.get("roster_review"), "roster", ("coverage",), "ledger")
        elif manifest.get("roster_required") is not False:
            errors.append("declare whether roster review is required")

    if action == "delivery":
        review(manifest.get("final"), "final video", CHECKS + ("delivery_spec",))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("action", choices=ACTIONS)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        errors = inspect(manifest, args.manifest.parent, args.action)
    except (OSError, ValueError, TypeError) as exc:
        errors = [str(exc)]
    print(json.dumps({"allowed": not errors, "blockers": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
