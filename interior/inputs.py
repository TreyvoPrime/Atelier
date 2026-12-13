"""Interior Reference Intelligence and Natural-Language Interior Editing."""
from copy import deepcopy
from pathlib import Path
import re

from PIL import Image

from interior.floorplan import ManualFloorPlanEditor, build_floor_plans
from interior.spec import InteriorSpec
from studio.references import analyze as analyze_foreground


def analyze_interior_reference(image_path):
    """Extract observable proportion/palette cues from a room photo or drawing while noting depth limitations."""
    path = Path(image_path).resolve()
    if not path.is_file():
        raise ValueError(f"Reference image not found: {image_path}")
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        swatches = rgb.resize((120, 80)).quantize(6).convert("RGB")
        palette = ["#%02x%02x%02x" % col for _, col in sorted(swatches.getcolors(), reverse=True)]
        # Sample overall luminance to distinguish bright airy modern vs warm moody interior
        lum_vals = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in swatches.getdata()]
        mean_luma = round(sum(lum_vals) / max(1, len(lum_vals)) / 255.0, 3)

    aspect = round(w / max(1, h), 3)
    inferred_style = "modern_contemporary" if mean_luma > 0.62 else ("commercial_tavern_shop" if mean_luma < 0.34 else "residential_rustic")
    return {
        "source_image": str(path),
        "observed": {
            "image_size": [w, h],
            "aspect_ratio": aspect,
            "mean_luminance": mean_luma,
            "dominant_palette": palette[:5],
        },
        "inferred": {
            "style_profile": inferred_style,
            "suggested_room_width_m": round(max(4.5, min(11.0, 5.5 * aspect)), 2),
            "suggested_ceiling_height_m": 3.2 if aspect < 1.1 else 2.85,
        },
        "limitations": [
            "Single-angle interior image cannot observe occluded corners, rear walls, or unseen adjoining rooms.",
            "Suggested style profile and dimensions are editable starting estimates requiring creator review.",
        ],
    }


def spec_from_interior_reference(image_path, *, interior_id="ref-interior-001", name="Reference Interior"):
    """Create an editable InteriorSpec seeded from an analyzed interior reference image."""
    analysis = analyze_interior_reference(image_path)
    inf = analysis["inferred"]
    pal = analysis["observed"]["dominant_palette"]

    def _hex_rgba(hx):
        hx = hx.lstrip("#")
        return [round((int(hx[i:i + 2], 16) / 255.0) ** 2.2, 3) for i in (0, 2, 4)] + [1.0]

    hw = inf["suggested_room_width_m"] * 0.5
    hd = 3.5
    spec = InteriorSpec({
        "identity": {"id": interior_id, "name": name, "style_profile": inf["style_profile"]},
        "geometry": {
            "floors": [{
                "floor_index": 0,
                "elevation_z": 0.0,
                "ceiling_height": inf["suggested_ceiling_height_m"],
                "footprint": [[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]],
            }],
        },
        "appearance": {
            "material_overrides": {
                "wall": {"class": "stone", "color": _hex_rgba(pal[0]) if pal else [0.8, 0.78, 0.72, 1.0], "name": "RefWall"},
                "floor": {"class": "wood", "color": _hex_rgba(pal[1]) if len(pal) > 1 else [0.38, 0.26, 0.16, 1.0], "name": "RefFloor"},
            }
        },
    })
    return spec, analysis


def propose_nl_edit(spec, instruction):
    """Translate natural-language interior requests into reversible structured edits, flagging subjective cues."""
    text = (instruction or "").strip()
    low = text.lower()
    if not text:
        raise ValueError("Empty interior editing instruction")

    actions = []
    updates = {}
    affected_aspects = set()
    subjective = False

    if any(k in low for k in ("larger", "bigger", "wider", "expand room")):
        floors = deepcopy(spec.data["geometry"]["floors"])
        fl = floors[0]
        pts = fl["footprint"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        pad = 1.25
        fl["footprint"] = [[round(min(xs) - pad, 3), round(min(ys) - pad, 3)], [round(max(xs) + pad, 3), round(min(ys) - pad, 3)], [round(max(xs) + pad, 3), round(max(ys) + pad, 3)], [round(min(xs) - pad, 3), round(max(ys) + pad, 3)]]
        updates.setdefault("geometry", {})["floors"] = floors
        affected_aspects.update({"layout", "walls"})
        actions.append("Expanded interior perimeter by +2.5m width and +2.5m length.")

    if "stone" in low and any(k in low for k in ("floor", "flooring", "tile")):
        mat_ov = deepcopy(spec.data["appearance"].get("material_overrides", {}))
        mat_ov["floor"] = {"class": "stone", "color": [0.46, 0.44, 0.42, 1.0], "name": "DressedStoneFloor"}
        updates.setdefault("appearance", {})["material_overrides"] = mat_ov
        affected_aspects.add("materials")
        actions.append("Replaced flooring material with dressed stone without regenerating geometry.")

    elif "wood" in low and any(k in low for k in ("floor", "flooring")):
        mat_ov = deepcopy(spec.data["appearance"].get("material_overrides", {}))
        mat_ov["floor"] = {"class": "wood", "color": [0.36, 0.22, 0.13, 1.0], "name": "OakFloor"}
        updates.setdefault("appearance", {})["material_overrides"] = mat_ov
        affected_aspects.add("materials")
        actions.append("Replaced flooring material with warm oak wood.")

    if "dining table" in low or "add table" in low:
        prog = deepcopy(spec.data["layout"].get("room_program", []))
        if not prog:
            prog = [
                {"role": "dining_hall", "name": "Dining Area", "weight": 0.48, "public": True},
                {"role": "kitchen", "name": "Kitchen", "weight": 0.26, "public": True},
                {"role": "bedroom", "name": "Bedroom", "weight": 0.26, "public": False},
            ]
        else:
            prog[0]["role"] = "dining_hall"
        updates.setdefault("layout", {})["room_program"] = prog
        affected_aspects.update({"layout", "furniture"})
        actions.append("Configured primary room zone to place a dining table group near perimeter daylight.")

    if "opposite wall" in low and "bookshelf" in low:
        ov = deepcopy(spec.data["generation"].get("manual_overrides", {}))
        mov = ov.setdefault("furniture_move_requests", [])
        mov.append({"kind": "bookshelf", "action": "flip_opposite_wall"})
        updates.setdefault("generation", {})["manual_overrides"] = ov
        affected_aspects.add("furniture")
        actions.append("Queued relocation of bookshelf against the opposite wall.")

    if "another room" in low or ("add" in low and "room" in low):
        editor = ManualFloorPlanEditor(spec)
        plans, _ = build_floor_plans(spec)
        bnd = plans[0]["bounds"]
        new_x0 = bnd["max_x"]
        new_x1 = bnd["max_x"] + 3.4
        editor.add_room("study", "Connected Extension Room", new_x0, bnd["min_y"], new_x1, min(bnd["max_y"], bnd["min_y"] + 3.8))
        editor.add_opening("door", (new_x0, 0.5 * (bnd["min_y"] + min(bnd["max_y"], bnd["min_y"] + 3.8)), 0.0), normal=(1.0, 0.0, 0.0))
        updates = deepcopy(editor.spec.data)
        affected_aspects.update({"layout", "walls", "doors"})
        actions.append("Attached a new connected extension room (+3.4m wing) with a connecting doorway.")

    if any(k in low for k in ("luxurious", "ornate", "rich")):
        subjective = True
        updates.setdefault("identity", {})["narrative_context"] = "luxurious"
        updates.setdefault("appearance", {})["detail_density"] = 0.94
        if spec.data["identity"]["style_profile"] == "residential_rustic":
            updates.setdefault("identity", {})["style_profile"] = "residential_noble"
        affected_aspects.update({"decorations", "style"})
        actions.append("Subjective interpretation: increased detail density to 0.94, set 'luxurious' narrative context, and elevated trim richness.")

    if "minimalist" in low or "clean" in low:
        subjective = True
        updates.setdefault("identity", {})["narrative_context"] = "minimalist"
        updates.setdefault("appearance", {})["detail_density"] = 0.35
        affected_aspects.update({"decorations"})
        actions.append("Subjective interpretation: reduced detail density to 0.35 with minimalist prop dressing.")

    m_ceil = re.search(r"ceiling\s*(?:height)?\s*(?:to)?\s*(\d+(?:\.\d+)?)", low)
    if m_ceil:
        h_val = max(2.0, min(10.0, float(m_ceil.group(1))))
        floors = deepcopy(spec.data["geometry"]["floors"])
        floors[0]["ceiling_height"] = h_val
        updates.setdefault("geometry", {})["floors"] = floors
        affected_aspects.add("walls")
        actions.append(f"Adjusted ground floor ceiling height to {h_val:.2f}m.")

    if not actions:
        return {
            "understood": False,
            "instruction": text,
            "actions": [],
            "affected_aspects": [],
            "subjective_interpretation": False,
            "updates": {},
            "note": "Instruction was ambiguous; adjust room dimensions, materials, or style profile parameters explicitly.",
        }

    return {
        "understood": True,
        "instruction": text,
        "actions": actions,
        "affected_aspects": sorted(affected_aspects),
        "subjective_interpretation": subjective,
        "updates": updates,
    }


def apply_nl_edit(spec, instruction, unlock=()):
    """Validate locks and produce an updated InteriorSpec from a natural-language edit."""
    proposal = propose_nl_edit(spec, instruction)
    if not proposal["understood"]:
        raise ValueError(proposal["note"])
    updated = spec.clone(proposal["updates"])
    spec.check_locks_against(updated, unlock=unlock)
    return updated, proposal
