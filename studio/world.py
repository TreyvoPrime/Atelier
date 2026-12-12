"""Deterministic street parcels. Coordinates in metres, facing the avenue."""
from math import sin, isfinite
from random import Random
import json
from hashlib import sha256


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def check_locks(previous, proposed, unlock=()):
    if previous["id"] != proposed["id"]:
        raise ValueError("Location identity is immutable")
    for field in previous.get("locks", []):
        if field not in unlock and (previous[field] != proposed.get(field) or field not in proposed.get("locks", [])):
            raise ValueError(f"Locked world field: {field}")


def road(spec, y):
    return spec["curve"] * sin(y / 13)


def layout(spec):
    if spec["kind"] not in ("village", "town", "capital"):
        raise ValueError("Unknown settlement kit")
    for key, low, high in (("blocks", 2, 16), ("rows", 1, 5), ("spacing", 9, 20),
                           ("road_width", 3, 15), ("curve", 0, 4)):
        value = spec[key]
        if type(value) is not int and key in ("blocks", "rows"):
            raise ValueError(key)
        if not isfinite(value) or not low <= value <= high:
            raise ValueError(key)
    low, high = spec["storeys"]
    if not 1 <= low <= high <= 9:
        raise ValueError("Invalid floor range")
    if not 0 <= spec["hour"] < 24 or spec["weather"] not in ("clear","overcast","rain","fog"):
        raise ValueError("Invalid sky")
    rng = Random(spec["seed"])
    lots = []
    step = spec["spacing"]
    for side in (-1, 1):
        for row in range(spec["rows"]):
            for block in range(-spec["blocks"], spec["blocks"]+1):
                if block % 4 == 0 or (spec["kind"] == "capital" and row == 0 and block == 1):
                    continue
                y = block*step + rng.uniform(-.5,.5)
                avenue = road(spec, y) + side*row*13
                setback = (spec["road_width"]/2 if row == 0 else 2) + 5.5
                district = "market" if row == 0 else "residential" if side < 0 else "guild"
                floors = rng.randint(low, high)
                if district == "residential":
                    floors = max(low, floors-1)
                lots.append(dict(id=f"{spec['id']}/{district}/{side* (row+1)}/{block}",
                                 x=round(avenue + side*setback, 3), y=round(y,3),
                                 side=side, street=row, block=block, district=district,
                                 floors=floors, width=round(rng.uniform(5.3,7.2),2),
                                 depth=round(rng.uniform(4.6,6.2),2), variant=rng.randrange(6)))
    issues = []
    for index, lot in enumerate(lots):
        for other in lots[:index]:
            if (abs(lot["x"]-other["x"])*2 < lot["depth"]+other["depth"]+.8 and
                    abs(lot["y"]-other["y"])*2 < lot["width"]+other["width"]+.8):
                issues.append([lot["id"], other["id"]])
    if len({lot["id"] for lot in lots}) != len(lots):
        raise ValueError("Duplicate parcel ID")
    if issues:
        raise ValueError(f"Parcel overlaps: {issues}")
    return {"id":spec["id"], "lots":lots, "landmark":spec["landmark"],
            "extent":(spec["blocks"]+1)*step, "source":fingerprint(spec)}

def sample_references(spec, references, base):
    """Median swatches from artist-selected normalized rectangles in licensed images."""
    from PIL import Image, ImageOps, ImageStat
    from engine.spec import digest, validate_record

    palette = dict(spec["palette"])
    sources = {}
    for entry in references:
        record = validate_record(entry["record"])
        path = (base / entry["image"]).resolve()
        if not path.is_relative_to(base.resolve()) or digest(path) != record["sha256"]:
            raise ValueError("Reference path or revision mismatch")
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            for material, (x, y, u, v) in entry["swatches"].items():
                if material in sources or material not in palette:
                    raise ValueError("Duplicate or unknown material")
                if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
                    raise ValueError("Expected a normalized reference rectangle")
                box = (int(x*image.width), int(y*image.height),
                       int(u*image.width), int(v*image.height))
                if box[0] == box[2] or box[1] == box[3]:
                    raise ValueError("Swatch smaller than one pixel")
                rgb = ImageStat.Stat(image.crop(box)).median
                palette[material] = bytes(rgb).hex()
                sources[material] = {"record":record, "box":[x,y,u,v]}
    candidate = {**spec, "palette":palette, "palette_sources":sources}
    check_locks(spec, candidate)
    return candidate
