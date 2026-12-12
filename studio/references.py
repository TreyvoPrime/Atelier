"""Local multi-view intake and immutable review history."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import zipfile

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from engine.spec import ROOT

PROJECT = ROOT / "productions/roses"
ATTRIBUTES = {"face", "hair", "eyes", "age", "proportions", "clothing", "accessories",
              "materials", "palette", "silhouette", "style", "features"}


def analyze(image):
    """Estimate foreground on plain studio paper. Preserve native coordinates."""
    image = image.convert("RGBA")
    alpha = image.getchannel("A")
    rgb = image.convert("RGB")
    if alpha.getextrema()[0] == 255:
        data = np.array(rgb, dtype=np.int16)
        paper = np.median(np.concatenate([data[:8], data[-8:]]), axis=(0, 1))
        mask = np.abs(data - paper).max(axis=2) > 38
        alpha = Image.fromarray(mask.astype("uint8") * 255).filter(ImageFilter.MedianFilter(5))
    else:
        alpha = alpha.point(lambda value: 255 if value > 127 else 0)
    box = alpha.getbbox()
    if not box:
        raise ValueError("No foreground detected")
    left, top, right, bottom = box
    swatches = rgb.resize((160, 200))
    pixels = np.array(swatches)[np.array(alpha.resize(swatches.size)) > 200]
    if not len(pixels):
        raise ValueError("Insufficient foreground")
    quantized = Image.fromarray(pixels.reshape(-1, 1, 3)).quantize(6).convert("RGB")
    palette = ["#%02x%02x%02x" % color for _, color in sorted(quantized.getcolors(), reverse=True)]
    shape = np.array(alpha.crop(box)) > 0
    widths = [round(float(part.sum(axis=1).mean()) / (bottom-top), 4)
              for part in np.array_split(shape, 10) if len(part)]
    return {"box": box, "palette": palette, "width_by_height_band": widths,
            "aspect": round((right-left)/(bottom-top), 4)}, alpha


def aligned(image, mask):
    canvas = Image.new("RGBA", (512, 768))
    crop = image.convert("RGBA")
    crop.putalpha(mask)
    crop = crop.crop(mask.getbbox())
    scale = min(500 / crop.width, 744 / crop.height)
    crop = crop.resize((round(crop.width * scale), round(crop.height * scale)), Image.Resampling.LANCZOS)
    canvas.paste(crop, ((512-crop.width)//2, 756-crop.height))
    return canvas


def compare(reference, candidate, out):
    out.mkdir(parents=True, exist_ok=False)
    frames = []
    for path, label in [(reference, "reference"), (candidate, "candidate")]:
        with Image.open(path) as image:
            metrics, mask = analyze(image)
            frame = aligned(image, mask)
            frame.save(out / (label + ".png"))
            frames.append(frame)
            (out / (label + ".json")).write_text(json.dumps(metrics))
    difference = ImageChops.difference(*[f.getchannel("A") for f in frames])
    difference.save(out / "silhouette.png")
    report = {"silhouette_disagreement_pixels": difference.histogram()[255],
              "canvas": [512, 768], "alignment": "fit and foot-center"}
    (out / "metrics.json").write_text(json.dumps(report))
    (out / "index.html").write_text("""<!doctype html><title>Atelier | Fidelity review</title>
    <style>body{background:#25242b;color:#eee;font:16px system-ui;margin:3%}
    section{display:flex;position:relative;max-width:1100px}img{width:50%;background:#ddd}
    .overlay img+img{position:absolute;left:0;background:transparent}button,input{margin:12px}</style>
    <h1>Reference / candidate</h1><button onclick="pair.classList.toggle('overlay')">Overlay / side by side</button>
    <label>Candidate opacity<input type=range min=0 max=100 value=100 oninput="model.style.opacity=value/100"></label>
    <button onclick="model.src=model.src.endsWith('candidate.png')?'silhouette.png':'candidate.png'">Mask difference</button>
    <section id=pair><img src=reference.png alt="Canonical reference"><img id=model src=candidate.png alt="Comparison"></section>""")
    return report


def view_name(filename):
    name = Path(filename).stem.lower()
    if "concept" in name:
        return "concept"
    if "quarter" in name or "profile" in name:
        return ("quarter" if "quarter" in name else "profile") + ("_left" if "left" in name else "_right")
    if "front" in name or "back" in name:
        return "front" if "front" in name else "back"
    raise ValueError(f"Label the angle before intake: {filename}")


def store_revision(folder, identity, spec, expected, unlock=()):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "history.sqlite")
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS revisions (id TEXT, revision INTEGER, body TEXT, PRIMARY KEY(id, revision))")
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute("SELECT revision, body FROM revisions WHERE id=? ORDER BY revision DESC LIMIT 1", (identity,)).fetchone()
            version, old = (latest[0], json.loads(latest[1])) if latest else (0, {})
            if version != expected:
                raise ValueError("Stale revision. Reload the current specification.")
            if spec["id"] != identity or not set(spec["locks"]) <= ATTRIBUTES:
                raise ValueError("Invalid identity or lock")
            if old and spec.get("evidence") != old["evidence"]:
                raise ValueError("Source changes require a separate intake")
            for key in set(old.get("locks", [])) - set(unlock):
                if key not in spec["locks"] or spec["design"].get(key) != old["design"].get(key):
                    raise ValueError(f"Locked attribute: {key}")
            if not set(spec["locks"]) <= set(spec["design"]):
                raise ValueError("Describe an attribute before locking it")
            db.execute("INSERT INTO revisions VALUES (?,?,?)", (identity, version+1, json.dumps(spec)))
            return version+1
    finally:
        db.close()


def intake(identity, profile, archive, folder):
    evidence = {}
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as files:
        if sum(e.file_size for e in files.infolist()) > 128_000_000:
            raise ValueError("Reference archive exceeds 128 MB")
        for member in sorted(files.namelist()):
            if not member.lower().endswith(".png"):
                continue
            data = files.read(member)
            digest = sha256(data).hexdigest()
            path = folder / (digest + ".png")
            view = view_name(member)
            if view in evidence:
                raise ValueError(f"Resolve duplicate {view} before intake")
            with Image.open(BytesIO(data)) as image:
                if image.format != "PNG" or image.width * image.height > 16000000:
                    raise ValueError("Unsupported reference size or format")
                record = {"sha256": digest, "size": image.size, "source": member}
                if view != "concept":
                    record["measured"], mask = analyze(image)
                    aligned(image, mask).save(folder / (digest + "-aligned.png"))
                evidence[view] = record
            if not path.exists():
                path.write_bytes(data)
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("Damaged reference cache")
    required = {"front", "back", "profile_left", "profile_right"}
    if not required <= evidence.keys():
        raise ValueError("Missing required angles")
    flags = []
    for pair in (("front", "back"), ("profile_left", "profile_right")):
        a, b = [evidence[k]["measured"]["aspect"] for k in pair]
        if abs(a-b) > .04:
            flags.append(f"Check silhouette width: {pair[0]} {a}, {pair[1]} {b}")
    spec = {"id": identity, "evidence": evidence, "design": profile["observed"],
            "uncertain": profile["uncertain"], "inferred": {}, "flags": flags,
            "missing": sorted(ATTRIBUTES - profile["observed"].keys()), "locks": [],
            "priority": {"face": "front", "rear_clothing": "back"}}
    return store_revision(folder, identity, spec, 0)


def checkout(folder, identity, revision=None):
    with closing(sqlite3.connect(folder / "history.sqlite")) as db:
        row = db.execute("SELECT revision, body FROM revisions WHERE id=? AND (? IS NULL OR revision=?) ORDER BY revision DESC LIMIT 1",
                         (identity, revision, revision)).fetchone()
    if not row:
        raise ValueError("No matching revision")
    return row[0], json.loads(row[1])
