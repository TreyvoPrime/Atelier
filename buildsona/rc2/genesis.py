"""Buildsona V8 Genesis: deterministic, event-sourced architectural plans.
Pure Python; geometry is compiled separately. All dimensions are meters.
"""
from dataclasses import dataclass, asdict, replace
from hashlib import sha256
import json
import random

PROFILES = {
    "radawn": ("imperial", "stone", "timber"),
    "lakstin": ("timber", "stone", "timber"),
}
ROOFS = ("gable", "curved", "hip")
COLORS = ("roof", "blue", "green")
STYLES = ("imperial", "stone", "timber")

def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()

@dataclass(frozen=True)
class Genome:
    identity: str
    region: str
    seed: int
    width: int
    depth: int
    levels: int
    style: str
    roof: str
    color: str
    ornament: int
    wealth: int
    def __post_init__(self):
        if not self.identity or self.region not in PROFILES:
            raise ValueError("invalid identity or region")
        if self.width not in (3, 6, 9) or self.depth not in (3, 6, 9):
            raise ValueError("unsupported footprint")
        if self.levels not in (1, 2) or (self.levels == 2 and (self.width < 6 or self.depth < 9)):
            raise ValueError("unsupported stair footprint")
        if self.style not in STYLES or self.roof not in ROOFS or self.color not in COLORS:
            raise ValueError("unsupported architectural allele")
        if not all(type(v) is int and 0 <= v <= 100 for v in (self.ornament, self.wealth)):
            raise ValueError("invalid narrative trait")
        if type(self.seed) is not int:
            raise ValueError("invalid seed")

def generate(identity, region, seed, wealth):
    if region not in PROFILES or type(wealth) is not int or not 0 <= wealth <= 100:
        raise ValueError("invalid region or wealth")
    rng = random.Random(int(digest([identity, region, seed]), 16))
    styles = PROFILES[region]
    style = styles[0] if wealth >= 65 else rng.choice(styles[1:])
    width = rng.choice((6, 9)) if wealth >= 60 else rng.choice((3, 6))
    levels = 2 if width >= 6 and wealth >= 70 else 1
    depth = 9 if levels == 2 else rng.choice((3, 6, 9))
    return Genome(identity, region, seed, width, depth, levels, style,
                  rng.choice(ROOFS), rng.choice(COLORS), min(100, wealth + rng.randrange(0, 16)), wealth)

@dataclass(frozen=True)
class Event:
    year: int
    kind: str
    value: object

def apply(g, event):
    if type(event.year) is not int or event.year < 0:
        raise ValueError("invalid year")
    if event.kind == "extend":
        if event.value != 2 or g.levels != 1:
            raise ValueError("only single-to-double story extensions supported")
        return replace(g, levels=2)
    if event.kind == "reroof":
        return replace(g, roof=event.value)
    if event.kind == "repaint":
        return replace(g, color=event.value)
    if event.kind == "patronage":
        if type(event.value) is not int or not 0 <= event.value <= 100:
            raise ValueError("invalid patronage")
        return replace(g, wealth=event.value, ornament=min(100, event.value + 10))
    if event.kind == "repair":
        if event.value is not None:
            raise ValueError("repair takes null")
        return g
    raise ValueError("unknown event")

@dataclass(frozen=True)
class History:
    origin: Genome
    events: tuple = ()
    def __post_init__(self):
        current = self.origin
        last = -1
        for event in self.events:
            if event.year < last:
                raise ValueError("events must be chronological")
            current = apply(current, event)
            last = event.year
    def append(self, event):
        return History(self.origin, self.events + (event,))
    def at(self, year):
        if type(year) is not int or year < 0:
            raise ValueError("invalid year")
        current = self.origin
        for event in self.events:
            if event.year > year:
                break
            current = apply(current, event)
        return current
    def document(self, year):
        active = tuple(e for e in self.events if e.year <= year)
        state = self.at(year)
        last_repair = max((e.year for e in active if e.kind == "repair"), default=0)
        data = {"schema": 1, "year": year, "genome": asdict(state),
                "origin": asdict(self.origin), "events": [asdict(e) for e in active],
                "years_since_repair": year - last_repair}
        return dict(data, fingerprint=digest(data))

def recipe(g):
    """Compile to the existing V6/V7 room interface."""
    count = g.width // 3
    door = count // 2
    window = "gothic" if g.style == "imperial" and g.ornament >= 60 else "window"
    ground = [window] * count
    ground[door] = "door"
    front = [ground] + [[window] * count for _ in range(g.levels - 1)]
    return {"name": g.identity, "cx": 0, "cy": 0, "w": g.width, "dep": g.depth,
            "styles": [g.style] + [("timber" if g.region == "lakstin" else g.style)] * (g.levels-1),
            "roof": g.roof, "color": g.color, "front": front, "stair": g.levels == 2}

def protected(g):
    return {"identity": g.identity, "region": g.region, "seed": g.seed,
            "width": g.width, "depth": g.depth, "levels": g.levels,
            "door_bay": g.width // 3 // 2}

def critique(g):
    """Transparent heuristic, not a learned visual quality score."""
    target = 85 if g.region == "radawn" else 35
    desired = PROFILES[g.region][0] if g.wealth >= 65 else PROFILES[g.region][1]
    return 100 - abs(g.ornament - min(target, g.wealth + 15)) - (15 if g.style != desired else 0)

def revise(g, budget=12):
    """Bounded proposal search; protects footprint, levels and entrance bay."""
    if type(budget) is not int or not 1 <= budget <= 32:
        raise ValueError("invalid budget")
    target = min(85 if g.region == "radawn" else 35, g.wealth + 15)
    desired = PROFILES[g.region][0] if g.wealth >= 65 else PROFILES[g.region][1]
    proposals = [g, replace(g, ornament=target), replace(g, style=desired),
                 replace(g, style=desired, ornament=target)]
    proposals = proposals[:budget]
    valid = [p for p in proposals if protected(p) == protected(g)]
    best = max(valid, key=critique)
    return best, {"before": critique(g), "after": critique(best),
                  "evaluated": len(valid), "protected": digest(protected(g)),
                  "changed": best != g}
