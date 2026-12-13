"""Actor intent compiler for calibrated, existing Blender sets. No Blender dependency."""

import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isfinite

VERSION = "atelier.performance/1"
# Resource bindings are supplied by the production, never by the operator prompt.
REGISTRY = {
    "walk": ("body", "approach"),
    "sit": ("body", "seat"),
    "reach": ("body", "hand"),
    "grasp": ("attachment", "hand"),
    "place": ("attachment", "hand"),
    "speak": ("speech", "voice"),
    "look": ("head", "gaze"),
    "listen": ("head", "gaze"),
    "express": ("face", "landmarks"),
}


class Invalid(ValueError):
    def __init__(self, code, path, reason):
        self.issue = {"code": code, "path": path, "reason": reason}
        super().__init__(json.dumps(self.issue))


@dataclass(frozen=True)
class Cue:
    actor: str
    action: str
    start: int
    end: int
    target: str
    strength: float = 1.0


@dataclass(frozen=True)
class Score:
    version: str
    fps: int
    frames: int
    cues: tuple[Cue, ...]
    dependencies: tuple[str, ...]
    fingerprint: str


def fingerprint(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def compile_score(recipe, bindings):
    if (
        not isinstance(recipe, dict)
        or set(recipe) != {"version", "fps", "frames", "actions"}
        or recipe.get("version") != VERSION
    ):
        raise Invalid(
            "schema", "$", "Expected version, fps, frames and actions for " + VERSION
        )
    for k in ("fps", "frames"):
        if type(recipe[k]) is not int or recipe[k] <= 0 or recipe[k] != bindings[k]:
            raise Invalid("timeline", k, "Must match the bound stage")
    if not isinstance(recipe["actions"], list) or not recipe["actions"]:
        raise Invalid("schema", "actions", "Provide a nonempty list")
    cues = []
    resources = set()
    for i, row in enumerate(recipe["actions"]):
        path = f"actions[{i}]"
        if (
            not isinstance(row, dict)
            or set(row) - set(Cue.__annotations__)
            or set(Cue.__annotations__) - set(row) - {"strength"}
        ):
            raise Invalid("schema", path, "Unknown or missing cue fields")
        cue = Cue(**row)
        if not all(
            isinstance(x, str) and x for x in (cue.actor, cue.target, cue.action)
        ):
            raise Invalid("schema", path, "Expected named actor, target and action")
        if cue.action not in REGISTRY:
            raise Invalid("unsupported", path, cue.action)
        layer, cap = REGISTRY[cue.action]
        actor = bindings["actors"].get(cue.actor, {})
        if not actor.get(cap):
            raise Invalid("binding", path, f"{cue.actor} needs {cap}")
        if (
            not all(type(t) is int for t in [cue.start, cue.end])
            or not 1 <= cue.start < cue.end <= recipe["frames"]
        ):
            raise Invalid("range", path, "Use increasing inclusive frame numbers")
        if (
            type(cue.strength) not in (float, int)
            or not isfinite(cue.strength)
            or not 0 < cue.strength <= 1
            or (cue.strength != 1 and layer not in ("head", "face"))
        ):
            raise Invalid(
                "strength", path, "Only head and face cues accept fractional influence"
            )
        if cue.target not in actor.get("targets", {}).get(cue.action, []):
            raise Invalid(
                "target", path, "Target is not calibrated for this actor and action"
            )
        if cue.action == "speak":
            take = bindings["takes"].get(cue.target)
            if not take or (take["actor"], take["start"], take["end"]) != (
                cue.actor,
                cue.start,
                cue.end,
            ):
                raise Invalid("voice", path, "Recording and actor timing do not match")
        resources.add(cue.actor + "." + cap)
        cues.append(cue)
    cues.sort(key=lambda c: (c.start, c.actor, c.action, c.target))
    held = {}
    occupied = {}
    for c in cues:
        prev = occupied.get((c.actor, c.action))
        if prev and prev.end >= c.start:
            raise Invalid("overlap", c.actor, c.action)
        occupied[c.actor, c.action] = c
        if c.action == "grasp":
            if c.target in held:
                raise Invalid("ownership", c.target, "Already held")
            held[c.target] = c
        if c.action == "place":
            g = held.pop(c.target, None)
            if not g or g.actor != c.actor or g.end + 1 != c.start:
                raise Invalid(
                    "ownership",
                    c.target,
                    "Place must immediately follow a matching grasp",
                )
    if held:
        raise Invalid("ownership", "actions", "A grasp needs a matching placement")
    for name, a in bindings["actors"].items():
        channels = [c for c in cues if c.actor == name]

        def one(action, channels=channels, name=name):
            found = [c for c in channels if c.action == action]
            if len(found) != 1:
                raise Invalid("dependency", name, "Expected one " + action)
            return found[0]

        if a.get("approach") and one("walk").end >= one("sit").start:
            raise Invalid("order", name, "Finish walking before sitting")
        if a.get("targets", {}).get("grasp"):
            if one("grasp").start != 1:
                raise Invalid(
                    "binding", name, "Only initially held props are supported"
                )
            one("place")
        if a.get("hand"):
            reach = one("reach")
            for p in channels:
                if p.action == "place" and (
                    reach.target != p.target or not reach.start <= p.end <= reach.end
                ):
                    raise Invalid("dependency", name, "Reach must cover release")
        for c in channels:
            if c.action == "listen" and any(
                d.action == "speak" and c.start <= d.end and d.start <= c.end
                for d in channels
            ):
                raise Invalid("overlap", name, "Listening overlaps own speech")
    if sorted(c.target for c in cues if c.action == "speak") != sorted(
        bindings["takes"]
    ):
        raise Invalid(
            "voice", "actions", "The bound soundtrack requires every take exactly once"
        )
    key = fingerprint([VERSION, bindings, [asdict(c) for c in cues]])
    return Score(
        VERSION,
        recipe["fps"],
        recipe["frames"],
        tuple(cues),
        tuple(sorted(resources)),
        key,
    )
