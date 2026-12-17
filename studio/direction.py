"""Deterministic beat coverage, timing and continuity advice."""
import re
from copy import deepcopy
from math import atan2, degrees, dist, isfinite

PACING = {"reflection": 1.45, "family": 1.2, "discovery": 1.1, "suspense": .84,
          "speech": 1.18, "grief": 1.65, "celebration": .9, "action": .66}
COVERAGE = {
    "establish": ("establishing", "crane", 4.5),
    "orient": ("master", "static", 3.5),
    "line": ("medium", "static", 2.6),
    "reaction": ("close", "static", 2.25),
    "reveal": ("medium_close", "push", 3.1),
    "detail": ("insert", "static", 2.0),
    "departure": ("wide", "pull", 4.0),
}


def propose(scene, library):
    pace = PACING[scene["pacing"]]
    shots = []
    for index, beat in enumerate(scene["beats"]):
        purpose = beat["purpose"]
        if not purpose.strip():
            raise ValueError("Every beat requires a purpose")
        template, motion, duration = COVERAGE[beat["kind"]]
        target = beat.get("listener") if beat["kind"] == "reaction" else beat.get("subject")
        dialogue = beat.get("dialogue", "")
        seconds = max(duration*pace, len(dialogue.split())/2.7 + .55)
        shot = {"id":f"shot-{index+1:03}", "purpose":purpose, "subject":target,
                "dialogue":dialogue, "emotion":beat.get("emotion",scene["pacing"]),
                "seconds":round(seconds, 2), "movement":motion, "template":template,
                "transition":"cut", **library[template]}
        shot.update(beat.get("override", {}))
        shots.append(shot)
    plan = {"scene":scene["id"], "location":scene["location"], "blocking":scene.get("blocking",{}),
            "audio":scene.get("audio", []), "shots":shots, "fps":scene.get("fps", 12)}
    for field in ("characters", "production", "asset_versions", "lighting_mode", "performance"):
        if field in scene:
            plan[field] = deepcopy(scene[field])
    validate(plan)
    return plan


def validate(plan):
    ids = set()
    if not plan["shots"] or plan["fps"] not in (12,24):
        raise ValueError("Expected non-empty coverage at 12 or 24 fps")
    subjects = set(plan.get("blocking", {}))
    for character in plan.get("characters", []):
        if character["id"] in subjects:
            raise ValueError("Ambiguous character ID")
        subjects.add(character["id"])
    warnings = []
    previous = None
    for shot in plan["shots"]:
        key = shot["id"]
        if key in ids or not key.isascii() or not key.replace("-", "").isalnum():
            raise ValueError("Use distinct alphanumeric shot IDs with optional hyphens")
        ids.add(key)
        if shot["subject"] and shot["subject"] not in subjects:
            raise ValueError("Unknown subject")
        if not .25 <= shot["seconds"] <= 60 or not 12 <= shot["lens"] <= 200:
            raise ValueError("Shot duration or lens outside supported range")
        if shot["movement"] not in {"static","push","pull","crane","truck","orbit","pan","tilt","pedestal","track"}:
            raise ValueError("Unsupported movement")
        if shot["transition"] not in ("cut", "dissolve", "fade"):
            raise ValueError("Unsupported transition")
        if shot.get("projection", "PERSP") not in ("PERSP", "ORTHO"):
            raise ValueError("Invalid projection")
        near, far = shot.get("near", .1), shot.get("far", 1000)
        if not .001 <= near < far <= 1e12:
            raise ValueError("Invalid clipping range")
        for field, low, high in (("sensor",1,100), ("ortho_scale",.001,1e5),
                                 ("aperture",.1,128), ("focus",.001,1e6),
                                 ("shift",-10,10), ("shift_y",-10,10)):
            if field in shot and not low <= shot[field] <= high:
                raise ValueError(f"Invalid {field}")
        for field in ("roll", "distance", "focus_shift"):
            if not isfinite(shot.get(field, 0)):
                raise ValueError(f"Invalid {field}")
        if shot.get("anchor", "root") not in ("root","head") or (
                shot.get("anchor") == "head" and shot["subject"] not in
                {c["id"] for c in plan.get("characters", [])}):
            raise ValueError("Head tracking requires a rigged subject")
        eye, aim = shot["eye"], shot["aim"]
        if any(len(p)!=3 or not all(isfinite(c) for c in p) for p in (eye,aim)) or dist(eye,aim)<.1:
            raise ValueError("Invalid camera coordinates")
        angle = degrees(atan2(eye[0]-aim[0], aim[1]-eye[1]))
        if previous and previous[0]["subject"] == shot["subject"] and shot["subject"]:
            old, bearing = previous
            delta = abs((angle-bearing+180)%360-180)
            if delta < 30 and abs(old["lens"]-shot["lens"]) < 15:
                warnings.append([key,"Possible jump cut",round(delta,1)])
            if bearing*angle < 0:
                warnings.append([key,"Review screen direction across the staging axis"])
        previous = shot, angle
        if shot["movement"] == "push" and shot.get("distance",.5) >= dist(eye,aim)-.1:
            raise ValueError("Push passes the focus point")
    for cue in plan.get("audio", []):
        if cue["shot"] not in ids or not re.fullmatch(r"[A-Za-z0-9_-]+[.](wav|mp3|flac)",cue["file"]):
            raise ValueError("Invalid audio file or cue target")
        if not (0 <= cue.get("gain",1) <= 2 and -1 <= cue.get("pan",0) <= 1 and isfinite(cue.get("offset",0))):
            raise ValueError("Invalid audio mix")
    # Optional Run #3/#5 Reels pacing, 9:16 safe-zone, and hit-stop checks
    durations = [float(s["seconds"]) for s in plan["shots"]]
    asl_sec = sum(durations) / len(durations)
    if plan.get("pacing") == "action" and asl_sec > 2.2:
        warnings.append(["episode", "Action ASL exceeds 2.2s; consider tighter cuts", round(asl_sec, 2)])
    if plan.get("delivery_format") == "vertical_social":
        for shot in plan["shots"]:
            box = shot.get("subject_box")
            if isinstance(box, (list, tuple)) and len(box) == 4:
                x0, y0, x1, y1 = [float(v) for v in box]
                if x0 < 0.05 or x1 > 0.85 or y0 < 0.10 or y1 > 0.70:
                    warnings.append([shot["id"], "Subject outside 9:16 Reels UI safe zone", [x0, y0, x1, y1]])
    for shot in plan["shots"]:
        hs = shot.get("hitstop_frames")
        if hs is not None:
            if not isinstance(hs, int) or hs < 0:
                raise ValueError(f"Invalid hitstop_frames on {shot['id']}")
            if hs > 8:
                warnings.append([shot["id"], "Hit-stop hold exceeds 8 frames at 24fps", hs])
    return warnings


def shot_ranges(plan):
    """Inclusive Blender frames derived from the existing edit order."""
    start = 1
    for shot in plan["shots"]:
        end = start + round(shot["seconds"] * plan["fps"]) - 1
        yield shot, start, end
        start = end + 1


def revise(plan, key, *, changes=None, duplicate=None, index=None):
    """Return a draft copy. Cue ownership stays with the original shot."""
    from studio.world import fingerprint
    validate(plan)
    draft = deepcopy(plan)
    shots = draft["shots"]
    source = next((s for s in shots if s["id"] == key), None)
    if source is None or "id" in (changes or {}):
        raise ValueError("Unknown shot or attempted ID change")
    shot = source
    if duplicate is not None:
        shot = deepcopy(source)
        shot["id"] = duplicate
        shots.insert(shots.index(source)+1, shot)
    shot.update(deepcopy(changes or {}))
    shot["revision"] = 1 if duplicate is not None else next(
        s.get("revision", 1) for s in plan["shots"] if s["id"] == key) + 1
    shot["status"] = draft["status"] = "draft"
    if index is not None:
        if not 0 <= index < len(shots):
            raise ValueError("Invalid shot position")
        shots.remove(shot)
        shots.insert(index, shot)
    draft.setdefault("history", []).append({"parent": fingerprint(plan), "source": key,
                                            "shot": shot["id"], "revision": shot["revision"]})
    validate(draft)
    return draft


def shot_camera(scene, key):
    """Resolve persistent camera metadata, retaining legacy stage compatibility."""
    matches = [obj for obj in scene.objects if obj.type == "CAMERA" and obj.get("shot_id") == key]
    if not matches and "director_version" not in scene:
        return scene.objects[key]
    if len(matches) != 1:
        raise ValueError(f"Expected one camera for {key}")
    return matches[0]
