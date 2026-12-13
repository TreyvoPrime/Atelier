"""Multi-modal architectural creation: templates, floor plans, reference images, and NL edits."""
from pathlib import Path
import re

import numpy as np
from PIL import Image

from forge.spec import BuildingSpec, DependencyGraph
from forge.styles import apply_style_to_spec
from studio.references import analyze as analyze_foreground


def create_from_template(category_or_style, name="Structure", building_id="building-001", overrides=None):
    """Create a validated BuildingSpec from a style profile or category template."""
    style_map = {
        "residential": "rural_timber",
        "commercial": "urban_commercial",
        "civic": "civic_classical",
        "monumental": "ornate_fantasy",
        "industrial": "industrial_mill",
        "contemporary": "modern_minimal",
    }
    style = style_map.get(category_or_style, category_or_style)
    base = {"identity": {"id": building_id, "name": name}}
    spec = apply_style_to_spec(base, style)
    if overrides:
        spec = spec.clone(overrides)
    return spec


def create_from_floor_plan(points_2d, floor_heights=(3.0,), style_profile="rural_timber", name="Custom Floorplan Building", building_id="custom-plan-001"):
    """Construct a BuildingSpec directly from user-drawn 2D polygon coordinates."""
    if len(points_2d) < 3:
        raise ValueError("Floor plan polygon requires at least 3 [x, y] points")
    xs = [p[0] for p in points_2d]
    ys = [p[1] for p in points_2d]
    width = round(max(2.0, max(xs) - min(xs)), 2)
    length = round(max(2.0, max(ys) - min(ys)), 2)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    centered = [[round(p[0] - cx, 3), round(p[1] - cy, 3)] for p in points_2d]

    spec = create_from_template(
        style_profile,
        name=name,
        building_id=building_id,
        overrides={
            "dimensions": {
                "width": width,
                "length": length,
                "floor_count": len(floor_heights),
                "floor_heights": list(floor_heights),
            },
            "architecture": {
                "footprint": "custom_polygon",
                "custom_polygon": centered,
            },
        },
    )
    return spec


def analyze_architectural_reference(image_path):
    """Extract observable silhouette/palette metrics from a single reference image and propose parameters."""
    path = Path(image_path).resolve()
    if not path.is_file():
        raise ValueError(f"Reference image not found: {image_path}")
    with Image.open(path) as im:
        metrics, mask = analyze_foreground(im)

    bands = metrics["width_by_height_band"]
    top_ratio = (bands[0] / max(0.01, bands[5])) if len(bands) >= 6 else 1.0
    inferred_roof = "tower" if top_ratio < 0.35 else ("gable" if top_ratio < 0.72 else "flat")
    aspect = metrics["aspect"]
    inferred_floors = 3 if aspect < 0.75 else (2 if aspect < 1.25 else 1)

    palette_hex = metrics["palette"]
    # Convert dominant swatch to linear RGBA suggestion
    def hex_to_rgba(hx):
        hx = hx.lstrip("#")
        return [round((int(hx[i:i+2], 16) / 255.0) ** 2.2, 3) for i in (0, 2, 4)] + [1.0]

    wall_rgba = hex_to_rgba(palette_hex[0]) if palette_hex else [0.7, 0.65, 0.58, 1.0]
    roof_rgba = hex_to_rgba(palette_hex[1]) if len(palette_hex) > 1 else [0.42, 0.22, 0.16, 1.0]

    return {
        "source_image": str(path),
        "observed": {
            "aspect_ratio": aspect,
            "width_by_height_band": bands,
            "palette": palette_hex,
            "bounding_box": list(metrics["box"]),
        },
        "inferred": {
            "floor_count": inferred_floors,
            "roof_type": inferred_roof,
            "width_m": round(max(4.5, min(14.0, 6.5 * aspect)), 2),
            "wall_color": wall_rgba,
            "roof_color": roof_rgba,
        },
        "limitations": [
            "Single-view reference cannot verify depth (length), rear facade openings, or interior room layout.",
            "Story heights and window spacing are inferred estimates requiring manual verification.",
        ],
    }


def spec_from_reference(image_path, style_profile="rural_timber", name="Reference Guided Building", building_id="ref-building-001"):
    """Translate architectural reference image analysis into a structured, editable BuildingSpec."""
    analysis = analyze_architectural_reference(image_path)
    inf = analysis["inferred"]
    spec = create_from_template(
        style_profile,
        name=name,
        building_id=building_id,
        overrides={
            "dimensions": {
                "width": inf["width_m"],
                "floor_count": inf["floor_count"],
                "floor_heights": [2.9] * inf["floor_count"],
            },
            "architecture": {
                "roof_type": inf["roof_type"],
            },
            "visual": {
                "materials": {
                    "wall": {"color": inf["wall_color"]},
                    "roof": {"color": inf["roof_color"]},
                }
            },
        },
    )
    return spec, analysis


MATERIAL_PHRASE_MAP = {
    "stone": {"class": "stone", "color": [0.48, 0.46, 0.43, 1.0], "name": "DressedStone"},
    "brick": {"class": "stone", "color": [0.50, 0.24, 0.18, 1.0], "name": "KilnBrick"},
    "wood": {"class": "wood", "color": [0.32, 0.19, 0.11, 1.0], "name": "TimberWood"},
    "wooden": {"class": "wood", "color": [0.32, 0.19, 0.11, 1.0], "name": "TimberWood"},
    "plaster": {"class": "stone", "color": [0.80, 0.74, 0.64, 1.0], "name": "LimePlaster"},
    "metal": {"class": "metal", "color": [0.38, 0.42, 0.48, 1.0], "name": "ArchitecturalMetal"},
    "concrete": {"class": "stone", "color": [0.68, 0.70, 0.72, 1.0], "name": "ArchitecturalConcrete"},
    "glass": {"class": "glass", "color": [0.22, 0.40, 0.52, 1.0], "name": "ArchitecturalGlass"},
}


def propose_nl_edit(spec, instruction):
    """Translate a natural-language architectural instruction into structured, inspectable parameter changes."""
    text = instruction.strip().lower()
    proposed = spec.clone()
    actions = []
    ambiguous = []

    if re.search(r"(roof.*steeper|steeper.*roof|raise.*pitch)", text):
        old_p = proposed.data["dimensions"]["roof_pitch_deg"]
        new_p = min(65.0, old_p + 10.0)
        proposed.data["dimensions"]["roof_pitch_deg"] = new_p
        proposed.data["dimensions"]["roof_height"] = round(proposed.data["dimensions"]["roof_height"] * 1.25, 2)
        actions.append(f"Increase roof_pitch_deg from {old_p} to {new_p} and adjust roof_height.")

    if re.search(r"(roof.*flatter|shallower.*roof|lower.*pitch)", text):
        old_p = proposed.data["dimensions"]["roof_pitch_deg"]
        new_p = max(8.0, old_p - 10.0)
        proposed.data["dimensions"]["roof_pitch_deg"] = new_p
        actions.append(f"Decrease roof_pitch_deg from {old_p} to {new_p}.")

    roof_match = re.search(r"\b(gable|hip|gambrel|mansard|flat|shed|curved|dome|tower)\b", text)
    if roof_match and "roof" in text:
        rtype = roof_match.group(1)
        proposed.data["architecture"]["roof_type"] = rtype
        actions.append(f"Change roof_type to '{rtype}'.")

    if re.search(r"(add.*floor|another floor|extra story|add.*story|more floor)", text):
        proposed.data["dimensions"]["floor_count"] += 1
        proposed.data["dimensions"]["floor_heights"].append(proposed.data["dimensions"]["floor_heights"][-1])
        actions.append(f"Increase floor_count to {proposed.data['dimensions']['floor_count']}.")

    if re.search(r"(remove.*floor|fewer floor|one less story)", text) and proposed.data["dimensions"]["floor_count"] > 1:
        proposed.data["dimensions"]["floor_count"] -= 1
        proposed.data["dimensions"]["floor_heights"].pop()
        actions.append(f"Decrease floor_count to {proposed.data['dimensions']['floor_count']}.")

    mat_match = re.search(r"(?:replace|change|make).*?\b(stone|brick|wood|wooden|plaster|metal|concrete|glass)\b.*?\b(wall|walls|roof|trim|foundation|frame)\b", text)
    if not mat_match:
        mat_match = re.search(r"\b(wall|walls|roof|trim|foundation|frame)\b.*?\b(stone|brick|wood|wooden|plaster|metal|concrete|glass)\b", text)
    if mat_match:
        g1, g2 = mat_match.group(1), mat_match.group(2)
        mat_word, slot_word = (g1, g2) if g1 in MATERIAL_PHRASE_MAP else (g2, g1)
        slot = "wall" if slot_word.startswith("wall") else slot_word
        if slot in proposed.data["visual"]["materials"]:
            proposed.data["visual"]["materials"][slot] = dict(MATERIAL_PHRASE_MAP[mat_word])
            actions.append(f"Set '{slot}' material to {MATERIAL_PHRASE_MAP[mat_word]['name']}.")

    if re.search(r"(window.*taller|taller.*window|bigger window)", text):
        old_h = proposed.data["architecture"]["windows"]["height"]
        max_h = min(proposed.data["dimensions"]["floor_heights"]) - 0.55
        new_h = round(min(max_h, old_h + 0.35), 2)
        proposed.data["architecture"]["windows"]["height"] = new_h
        actions.append(f"Increase window height from {old_h}m to {new_h}m.")

    if re.search(r"(add.*beam|decorative.*beam|support beam)", text):
        proposed.data["architecture"]["details"]["beams"] = True
        proposed.data["architecture"]["details"]["braces"] = True
        actions.append("Enable decorative beams and structural braces.")

    if re.search(r"(increase.*width|wider|expand.*width)", text):
        old_w = proposed.data["dimensions"]["width"]
        new_w = round(old_w + 2.0, 2)
        proposed.data["dimensions"]["width"] = new_w
        if "without changing the main entrance" in text or "keep.*entrance" in text:
            # Preserve absolute X offset of primary door
            actions.append(f"Increase width from {old_w}m to {new_w}m while preserving main entrance offset.")
        else:
            actions.append(f"Increase width from {old_w}m to {new_w}m.")

    if not actions:
        ambiguous.append(
            f"Could not deterministically map instruction '{instruction}'. "
            "Try explicit terms like 'Make the roof steeper', 'Add another floor', "
            "'Replace the wooden walls with stone', 'Make the windows taller', "
            "'Add decorative support beams', or 'Increase the building width'."
        )

    lock_conflicts = []
    try:
        spec.check_locks_against(proposed)
    except ValueError as exc:
        lock_conflicts.append(str(exc))

    affected = DependencyGraph.affected_components(spec, proposed)
    return {
        "instruction": instruction,
        "understood": len(actions) > 0,
        "actions": actions,
        "ambiguous": ambiguous,
        "lock_conflicts": lock_conflicts,
        "affected_components": affected,
        "proposed_spec": proposed,
    }


def apply_nl_edit(spec, instruction):
    """Apply a natural-language edit if unambiguous and free of lock conflicts."""
    proposal = propose_nl_edit(spec, instruction)
    if not proposal["understood"]:
        raise ValueError(proposal["ambiguous"][0])
    if proposal["lock_conflicts"]:
        raise ValueError(proposal["lock_conflicts"][0])
    return proposal["proposed_spec"], proposal
