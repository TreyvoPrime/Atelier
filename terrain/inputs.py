"""Natural-language terrain editing and reference-guided terrain creation."""
import re

from terrain.landforms import analyze_landscape_reference
from terrain.spec import TerrainSpec


def spec_from_landscape_reference(image_path, name="Reference Landscape", terrain_id="ref-terrain-001", art_direction="cinematic_anime"):
    """Translate landscape reference image observations into an editable TerrainSpec."""
    analysis = analyze_landscape_reference(image_path)
    inf = analysis["inferred"]
    spec = TerrainSpec({
        "identity": {"id": terrain_id, "name": name, "source_refs": [str(image_path)]},
        "landforms": [
            {
                "id": "reference_primary",
                "type": inf["primary_landform"],
                "enabled": True,
                "amplitude": inf["amplitude"],
                "frequency": 0.022,
                "octaves": 4,
                "blend_mode": "add",
            }
        ],
        "production": {"art_direction": art_direction},
    })
    return spec, analysis


def propose_terrain_nl_edit(spec, instruction):
    """Translate natural-language terrain instructions into inspectable TerrainSpec changes."""
    text = instruction.strip().lower()
    proposed = spec.clone()
    actions = []
    affected_subsystems = set()

    if re.search(r"(mountain.*taller|taller.*mountain|higher.*peak|raise.*mountain)", text):
        changed = False
        for lf in proposed.data["landforms"]:
            if lf["type"] in ("mountain_range", "sharp_peaks", "rolling_hills", "plateau"):
                lf["amplitude"] = round(lf.get("amplitude", 10.0) * 1.35, 2)
                changed = True
        if not changed:
            proposed.data["landforms"].append({"id": "added_mountains", "type": "mountain_range", "enabled": True, "amplitude": 18.0, "frequency": 0.022, "octaves": 4, "blend_mode": "add"})
        actions.append("Increased mountain/ridge landform amplitude by 35%.")
        affected_subsystems.update(["landforms", "erosion", "mesh"])

    if re.search(r"(wide valley|valley.*middle|carve.*valley)", text):
        proposed.data["landforms"].append({
            "id": "nl_center_valley",
            "type": "valley",
            "enabled": True,
            "amplitude": 10.0,
            "valley_width": round(proposed.data["geometry"]["width"] * 0.24, 1),
            "angle_deg": 0.0,
            "blend_mode": "add",
        })
        actions.append("Added a central valley landform carving through the terrain.")
        affected_subsystems.update(["landforms", "hydrology", "mesh"])

    if re.search(r"(add.*river|river.*coast|river.*flow)", text):
        hw = proposed.data["geometry"]["width"] * 0.42
        hl = proposed.data["geometry"]["length"] * 0.42
        proposed.data["hydrology"]["rivers"].append({
            "id": f"nl_river_{len(proposed.data['hydrology']['rivers']) + 1}",
            "source": [-hw * 0.6, hl * 0.85],
            "destination": [hw * 0.7, -hl * 0.85],
            "width": 5.0,
            "depth": 1.8,
            "meander": 3.5,
        })
        actions.append("Added a river flowing downslope across the terrain.")
        affected_subsystems.update(["hydrology", "surfaces", "vegetation", "mesh"])

    if re.search(r"(reduce.*tree.*road|fewer.*tree.*road|clear.*road)", text):
        old_c = proposed.data["vegetation"].get("road_clearance_m", 2.5)
        proposed.data["vegetation"]["road_clearance_m"] = round(old_c + 2.5, 1)
        actions.append(f"Increased road vegetation clearance from {old_c}m to {proposed.data['vegetation']['road_clearance_m']}m.")
        affected_subsystems.add("vegetation")

    if re.search(r"(cliff.*sharper|sharper.*cliff|steeper.*cliff)", text):
        proposed.data["erosion"]["enabled"] = True
        proposed.data["erosion"]["talus_angle_deg"] = 48.0
        for lf in proposed.data["landforms"]:
            if lf["type"] in ("mountain_range", "cliff", "canyon", "terraces"):
                lf["amplitude"] = round(lf.get("amplitude", 10.0) * 1.2, 2)
        actions.append("Enabled sharp cliff talus constraints (48 deg) and boosted cliff relief.")
        affected_subsystems.update(["landforms", "erosion", "surfaces", "mesh"])

    if re.search(r"(more vegetation.*lake|vegetation.*around.*lake|lush.*lake)", text):
        proposed.data["biomes"]["moisture_bias"] = min(0.95, proposed.data["biomes"].get("moisture_bias", 0.55) + 0.2)
        proposed.data["vegetation"]["density"] = min(1.5, proposed.data["vegetation"].get("density", 0.7) + 0.25)
        actions.append("Increased moisture bias and vegetation density around water bodies.")
        affected_subsystems.update(["biomes", "vegetation"])

    return {
        "instruction": instruction,
        "understood": len(actions) > 0,
        "actions": actions,
        "affected_subsystems": sorted(affected_subsystems),
        "proposed_spec": proposed,
    }


def apply_terrain_nl_edit(spec, instruction):
    prop = propose_terrain_nl_edit(spec, instruction)
    if not prop["understood"]:
        raise ValueError(f"Could not map terrain instruction '{instruction}' to structured parameters.")
    return prop["proposed_spec"], prop
