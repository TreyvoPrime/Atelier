"""Deterministic beat coverage, timing and continuity advice."""
import re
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
    validate(plan)
    return plan


def validate(plan):
    ids = set()
    if not plan["shots"] or plan["fps"] not in (12,24):
        raise ValueError("Expected non-empty coverage at 12 or 24 fps")
    warnings = []
    previous = None
    for shot in plan["shots"]:
        key = shot["id"]
        if key in ids or not key.isascii() or not key.replace("-", "").isalnum():
            raise ValueError("Use distinct alphanumeric shot IDs with optional hyphens")
        ids.add(key)
        if shot["subject"] and shot["subject"] not in plan["blocking"]:
            raise ValueError("Unknown subject")
        if not .25 <= shot["seconds"] <= 60 or not 12 <= shot["lens"] <= 200:
            raise ValueError("Shot duration or lens outside supported range")
        if shot["movement"] not in {"static","push","pull","crane","truck","orbit","pan","tilt","pedestal","track"}:
            raise ValueError("Unsupported movement")
        if shot["transition"] not in ("cut", "dissolve", "fade"):
            raise ValueError("Unsupported transition")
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
    return warnings
