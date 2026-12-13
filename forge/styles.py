"""Data-driven Architectural Style Profiles, Style Mixing, Grammar, and Building Families."""
from copy import deepcopy
from random import Random

from forge.footprints import generate_footprint
from forge.spec import BuildingSpec, deep_merge


ARCH_STYLE_PROFILES = {
    "rural_timber": {
        "id": "rural_timber",
        "name": "Rural Timber & Plaster",
        "category": "residential",
        "proportions": {"width": 7.4, "length": 5.8, "floor_count": 2, "floor_heights": [2.85, 2.55], "roof_pitch_deg": 36.0, "roof_height": 2.4},
        "architecture": {
            "footprint": "l_shaped",
            "roof_type": "gable",
            "roof_overhang": 0.55,
            "foundation_type": "stone_base",
            "windows": {"width": 1.05, "height": 1.25, "spacing": 2.5, "frame_style": "mullion", "shutters": True, "arched": False},
            "doors": [{"wall": 0, "offset": 0.4, "width": 1.15, "height": 2.15, "style": "timber", "steps": True, "porch": True}],
            "stairs": {"enabled": True, "type": "straight", "exterior": False},
            "balconies": [],
            "columns": False,
            "details": {"beams": True, "cornices": True, "braces": True, "chimney": True, "roof_trim": True, "railings": True, "density": 0.75},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.78, 0.70, 0.57, 1.0], "name": "WarmPlaster"},
                "frame": {"class": "wood", "color": [0.22, 0.13, 0.08, 1.0], "name": "DarkTimber"},
                "roof": {"class": "stone", "color": [0.46, 0.18, 0.12, 1.0], "name": "TerracottaTiles"},
                "foundation": {"class": "stone", "color": [0.35, 0.33, 0.30, 1.0], "name": "FieldStone"},
                "trim": {"class": "wood", "color": [0.30, 0.19, 0.12, 1.0], "name": "TrimTimber"},
                "glass": {"class": "glass", "color": [0.18, 0.28, 0.38, 1.0], "name": "LeadedGlass"},
                "door": {"class": "wood", "color": [0.26, 0.15, 0.09, 1.0], "name": "OakDoor"},
                "metal": {"class": "metal", "color": [0.20, 0.21, 0.24, 1.0], "name": "WroughtIron"},
                "accent": {"class": "stone", "color": [0.65, 0.52, 0.34, 1.0], "name": "CarvedStone"},
            },
        },
    },
    "urban_commercial": {
        "id": "urban_commercial",
        "name": "Multi-Story Urban Commercial",
        "category": "commercial",
        "proportions": {"width": 9.2, "length": 7.6, "floor_count": 3, "floor_heights": [3.4, 2.9, 2.7], "roof_pitch_deg": 42.0, "roof_height": 2.6},
        "architecture": {
            "footprint": "rectangular",
            "roof_type": "mansard",
            "roof_overhang": 0.45,
            "foundation_type": "raised",
            "windows": {"width": 1.35, "height": 1.55, "spacing": 2.3, "frame_style": "grid", "shutters": False, "arched": True},
            "doors": [{"wall": 0, "offset": 0.0, "width": 1.75, "height": 2.45, "style": "double_shop", "steps": True, "porch": True}],
            "stairs": {"enabled": True, "type": "l_shaped", "exterior": True},
            "balconies": [{"floor": 1, "wall": 0, "width": 4.2, "depth": 1.35}],
            "columns": False,
            "details": {"beams": True, "cornices": True, "braces": True, "chimney": True, "roof_trim": True, "railings": True, "density": 0.85},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.68, 0.56, 0.46, 1.0], "name": "TownBrick"},
                "frame": {"class": "wood", "color": [0.28, 0.19, 0.14, 1.0], "name": "StorefrontWood"},
                "roof": {"class": "stone", "color": [0.22, 0.25, 0.30, 1.0], "name": "SlateMansard"},
                "foundation": {"class": "stone", "color": [0.30, 0.30, 0.32, 1.0], "name": "CutAshlar"},
                "trim": {"class": "stone", "color": [0.76, 0.72, 0.65, 1.0], "name": "LimestoneTrim"},
                "glass": {"class": "glass", "color": [0.22, 0.34, 0.44, 1.0], "name": "ShopGlass"},
                "door": {"class": "wood", "color": [0.34, 0.18, 0.12, 1.0], "name": "CommercialDoor"},
                "metal": {"class": "metal", "color": [0.42, 0.34, 0.20, 1.0], "name": "BrassHardware"},
                "accent": {"class": "cloth", "color": [0.58, 0.18, 0.16, 1.0], "name": "AwningBanner"},
            },
        },
    },
    "ornate_fantasy": {
        "id": "ornate_fantasy",
        "name": "Ornate Monumental Fantasy",
        "category": "monumental",
        "proportions": {"width": 12.0, "length": 10.5, "floor_count": 2, "floor_heights": [3.8, 3.4], "roof_pitch_deg": 48.0, "roof_height": 3.8},
        "architecture": {
            "footprint": "t_shaped",
            "roof_type": "dome",
            "roof_overhang": 0.65,
            "foundation_type": "terraced",
            "windows": {"width": 1.25, "height": 2.0, "spacing": 2.7, "frame_style": "arched", "shutters": False, "arched": True},
            "doors": [{"wall": 0, "offset": 0.0, "width": 1.9, "height": 2.8, "style": "arched_portal", "steps": True, "porch": True}],
            "stairs": {"enabled": True, "type": "spiral", "exterior": False},
            "balconies": [{"floor": 1, "wall": 0, "width": 3.6, "depth": 1.4}],
            "columns": True,
            "tower": {"radius": 1.65, "height": 10.2},
            "details": {"beams": True, "cornices": True, "braces": True, "chimney": False, "roof_trim": True, "railings": True, "density": 1.0},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.76, 0.74, 0.70, 1.0], "name": "AlabasterStone"},
                "frame": {"class": "stone", "color": [0.48, 0.46, 0.44, 1.0], "name": "CarvedPilaster"},
                "roof": {"class": "metal", "color": [0.16, 0.34, 0.48, 1.0], "name": "AzureRoofMetal"},
                "foundation": {"class": "stone", "color": [0.34, 0.34, 0.38, 1.0], "name": "GranitePlinth"},
                "trim": {"class": "metal", "color": [0.78, 0.60, 0.24, 1.0], "name": "GiltTrim"},
                "glass": {"class": "glass", "color": [0.32, 0.56, 0.78, 1.0], "name": "StainedGlass"},
                "door": {"class": "wood", "color": [0.28, 0.14, 0.12, 1.0], "name": "CarvedPortal"},
                "metal": {"class": "metal", "color": [0.80, 0.64, 0.28, 1.0], "name": "GoldFiligree"},
                "accent": {"class": "metal", "color": [0.82, 0.66, 0.30, 1.0], "name": "FinialGold"},
            },
        },
    },
    "civic_classical": {
        "id": "civic_classical",
        "name": "Civic Colonnade",
        "category": "civic",
        "proportions": {"width": 13.0, "length": 9.0, "floor_count": 2, "floor_heights": [4.0, 3.6], "roof_pitch_deg": 24.0, "roof_height": 2.4},
        "architecture": {
            "footprint": "rectangular",
            "roof_type": "hip",
            "roof_overhang": 0.55,
            "foundation_type": "raised",
            "windows": {"width": 1.4, "height": 2.1, "spacing": 2.8, "frame_style": "arched", "shutters": False, "arched": True},
            "doors": [{"wall": 0, "offset": 0.0, "width": 2.1, "height": 3.0, "style": "civic", "steps": True, "porch": False}],
            "stairs": {"enabled": True, "type": "u_shaped", "exterior": False},
            "balconies": [],
            "columns": True,
            "details": {"beams": True, "cornices": True, "braces": False, "chimney": False, "roof_trim": True, "railings": True, "density": 0.8},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.80, 0.78, 0.73, 1.0], "name": "CivicLimestone"},
                "frame": {"class": "stone", "color": [0.68, 0.66, 0.62, 1.0], "name": "Travertine"},
                "roof": {"class": "stone", "color": [0.36, 0.34, 0.32, 1.0], "name": "SlateHip"},
                "foundation": {"class": "stone", "color": [0.42, 0.40, 0.38, 1.0], "name": "CivicSteps"},
                "trim": {"class": "stone", "color": [0.84, 0.82, 0.78, 1.0], "name": "CorniceStone"},
                "glass": {"class": "glass", "color": [0.20, 0.30, 0.40, 1.0], "name": "CivicGlass"},
                "door": {"class": "metal", "color": [0.32, 0.24, 0.16, 1.0], "name": "BronzeDoor"},
                "metal": {"class": "metal", "color": [0.45, 0.36, 0.22, 1.0], "name": "BronzeTrim"},
                "accent": {"class": "stone", "color": [0.82, 0.80, 0.76, 1.0], "name": "ColumnMarble"},
            },
        },
    },
    "industrial_mill": {
        "id": "industrial_mill",
        "name": "Industrial Workshop & Mill",
        "category": "industrial",
        "proportions": {"width": 11.0, "length": 7.5, "floor_count": 2, "floor_heights": [3.6, 3.0], "roof_pitch_deg": 28.0, "roof_height": 2.2},
        "architecture": {
            "footprint": "rectangular",
            "roof_type": "gambrel",
            "roof_overhang": 0.35,
            "foundation_type": "stone_base",
            "windows": {"width": 1.6, "height": 1.4, "spacing": 2.7, "frame_style": "grid", "shutters": False, "arched": False},
            "doors": [{"wall": 0, "offset": -1.5, "width": 2.0, "height": 2.5, "style": "freight", "steps": True, "porch": False}],
            "stairs": {"enabled": True, "type": "straight", "exterior": True},
            "balconies": [{"floor": 1, "wall": 1, "width": 3.0, "depth": 1.2}],
            "columns": False,
            "details": {"beams": True, "cornices": False, "braces": True, "chimney": True, "roof_trim": True, "railings": True, "density": 0.65},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.46, 0.24, 0.18, 1.0], "name": "KilnBrick"},
                "frame": {"class": "metal", "color": [0.18, 0.20, 0.22, 1.0], "name": "SteelGirder"},
                "roof": {"class": "metal", "color": [0.28, 0.30, 0.32, 1.0], "name": "CorrugatedIron"},
                "foundation": {"class": "stone", "color": [0.28, 0.28, 0.29, 1.0], "name": "HeavyStone"},
                "trim": {"class": "wood", "color": [0.24, 0.17, 0.12, 1.0], "name": "WeatheredPlank"},
                "glass": {"class": "glass", "color": [0.24, 0.32, 0.36, 1.0], "name": "FactoryGlass"},
                "door": {"class": "wood", "color": [0.20, 0.14, 0.10, 1.0], "name": "FreightDoor"},
                "metal": {"class": "metal", "color": [0.22, 0.23, 0.25, 1.0], "name": "IronRivets"},
                "accent": {"class": "metal", "color": [0.48, 0.32, 0.18, 1.0], "name": "RustCopper"},
            },
        },
    },
    "modern_minimal": {
        "id": "modern_minimal",
        "name": "Modern Architectural Glass & Concrete",
        "category": "contemporary",
        "proportions": {"width": 10.5, "length": 8.0, "floor_count": 2, "floor_heights": [3.5, 3.3], "roof_pitch_deg": 4.0, "roof_height": 0.5},
        "architecture": {
            "footprint": "asymmetrical",
            "roof_type": "flat",
            "roof_overhang": 0.75,
            "foundation_type": "flat",
            "windows": {"width": 2.4, "height": 2.5, "spacing": 3.0, "frame_style": "curtain", "shutters": False, "arched": False},
            "doors": [{"wall": 0, "offset": 0.0, "width": 1.6, "height": 2.7, "style": "modern_pivot", "steps": True, "porch": False}],
            "stairs": {"enabled": True, "type": "l_shaped", "exterior": False},
            "balconies": [{"floor": 1, "wall": 0, "width": 4.8, "depth": 1.8}],
            "columns": False,
            "details": {"beams": False, "cornices": False, "braces": False, "chimney": False, "roof_trim": True, "railings": True, "density": 0.45},
        },
        "visual": {
            "materials": {
                "wall": {"class": "stone", "color": [0.76, 0.77, 0.79, 1.0], "name": "ArchitecturalConcrete"},
                "frame": {"class": "metal", "color": [0.14, 0.15, 0.17, 1.0], "name": "AnodizedMullion"},
                "roof": {"class": "stone", "color": [0.22, 0.23, 0.25, 1.0], "name": "MembraneRoof"},
                "foundation": {"class": "stone", "color": [0.34, 0.35, 0.37, 1.0], "name": "ConcretePlinth"},
                "trim": {"class": "wood", "color": [0.56, 0.36, 0.20, 1.0], "name": "CedarSlat"},
                "glass": {"class": "glass", "color": [0.24, 0.42, 0.54, 1.0], "name": "CurtainGlass"},
                "door": {"class": "wood", "color": [0.42, 0.25, 0.14, 1.0], "name": "PivotOakDoor"},
                "metal": {"class": "metal", "color": [0.20, 0.22, 0.24, 1.0], "name": "BrushedAluminum"},
                "accent": {"class": "metal", "color": [0.78, 0.80, 0.84, 1.0], "name": "SteelTrim"},
            },
        },
    },
    "scifi_structural": {
        "id": "scifi_structural",
        "name": "Sci-Fi Modular Outpost",
        "category": "contemporary",
        "proportions": {"width": 10.0, "length": 9.0, "floor_count": 2, "floor_heights": [3.6, 3.2], "roof_pitch_deg": 18.0, "roof_height": 1.8},
        "architecture": {
            "footprint": "polygonal",
            "roof_type": "curved",
            "roof_overhang": 0.4,
            "foundation_type": "pillar_supported",
            "windows": {"width": 1.9, "height": 1.2, "spacing": 2.8, "frame_style": "viewport", "shutters": False, "arched": False},
            "doors": [{"wall": 0, "offset": 0.0, "width": 1.8, "height": 2.5, "style": "airlock", "steps": True, "porch": False}],
            "stairs": {"enabled": True, "type": "straight", "exterior": False},
            "balconies": [],
            "columns": False,
            "details": {"beams": True, "cornices": True, "braces": False, "chimney": False, "roof_trim": True, "railings": True, "density": 0.65},
        },
        "visual": {
            "materials": {
                "wall": {"class": "metal", "color": [0.56, 0.60, 0.66, 1.0], "name": "CompositeHull"},
                "frame": {"class": "metal", "color": [0.18, 0.20, 0.24, 1.0], "name": "CarbonRib"},
                "roof": {"class": "metal", "color": [0.32, 0.36, 0.42, 1.0], "name": "AlloyCanopy"},
                "foundation": {"class": "metal", "color": [0.22, 0.24, 0.28, 1.0], "name": "StrutBase"},
                "trim": {"class": "emissive", "color": [0.22, 0.78, 1.0, 1.0], "name": "BeaconStrip"},
                "glass": {"class": "glass", "color": [0.16, 0.44, 0.62, 1.0], "name": "ArmoredGlazing"},
                "door": {"class": "metal", "color": [0.26, 0.28, 0.32, 1.0], "name": "BulkheadDoor"},
                "metal": {"class": "metal", "color": [0.46, 0.50, 0.56, 1.0], "name": "TitaniumClamp"},
                "accent": {"class": "emissive", "color": [0.28, 0.85, 1.0, 1.0], "name": "StatusBeacon"},
            },
        },
    },
}


def get_style_profile(name):
    if name not in ARCH_STYLE_PROFILES:
        raise ValueError(f"Unknown architectural style profile: {name}")
    return deepcopy(ARCH_STYLE_PROFILES[name])


def apply_style_to_spec(spec_or_dict, style_name, mix_materials_from=None):
    """Build or update a BuildingSpec from a data-driven Architectural Style Profile (with optional style mixing)."""
    base = spec_or_dict.data if isinstance(spec_or_dict, BuildingSpec) else (spec_or_dict or {})
    style = get_style_profile(style_name)
    merged = {
        "identity": {
            **base.get("identity", {}),
            "category": style["category"],
            "style_profile": style_name,
        },
        "dimensions": {**style["proportions"], **base.get("dimensions", {})},
        "architecture": deep_merge(style["architecture"], base.get("architecture", {})),
        "visual": deep_merge(style["visual"], base.get("visual", {})),
    }
    if mix_materials_from:
        mat_style = get_style_profile(mix_materials_from)
        merged["visual"]["materials"] = deepcopy(mat_style["visual"]["materials"])
        merged["identity"]["style_profile"] = f"{style_name}+{mix_materials_from}"
    return BuildingSpec(merged)


def validate_grammar(spec):
    """Evaluate rule-based architectural grammar (reported as geometric plausibility, not structural certification)."""
    issues = []
    warnings = []
    fp = generate_footprint(spec)
    if not fp["plausibility"]["plausible"]:
        issues.extend(fp["plausibility"]["issues"])
    warnings.extend(fp["plausibility"].get("warnings", []))

    dims = spec.data["dimensions"]
    arch = spec.data["architecture"]
    win = arch["windows"]
    min_fh = min(dims["floor_heights"])
    if win["height"] + 0.35 > min_fh:
        issues.append(f"Window height ({win['height']}m) exceeds floor clearance ({min_fh}m).")
    for idx, door in enumerate(arch.get("doors", [])):
        if door["height"] + 0.2 > dims["floor_heights"][0]:
            issues.append(f"Door {idx} height ({door['height']}m) exceeds ground floor height ({dims['floor_heights'][0]}m).")
    for idx, bal in enumerate(arch.get("balconies", [])):
        if bal.get("floor", 1) >= dims["floor_count"]:
            warnings.append(f"Balcony {idx} targets floor {bal.get('floor')} which exceeds floor_count ({dims['floor_count']}); clamped.")

    return {
        "valid": len(issues) == 0,
        "classification": "geometric_plausibility",
        "issues": issues,
        "warnings": warnings,
    }


def generate_family_variants(base_spec, count=4, seed=42):
    """Generate distinct yet cohesive sibling buildings sharing an architectural style."""
    rng = Random(seed)
    variants = []
    base = base_spec if isinstance(base_spec, BuildingSpec) else BuildingSpec(base_spec)
    for idx in range(count):
        w_scale = rng.uniform(0.88, 1.18)
        l_scale = rng.uniform(0.88, 1.18)
        pitch_delta = rng.uniform(-4.0, 5.0)
        clone = base.clone({
            "identity": {
                "id": f"{base.data['identity']['id']}-var-{idx+1:02d}",
                "name": f"{base.data['identity']['name']} Variant {idx+1}",
            },
            "dimensions": {
                "width": round(base.data["dimensions"]["width"] * w_scale, 2),
                "length": round(base.data["dimensions"]["length"] * l_scale, 2),
                "roof_pitch_deg": round(max(6.0, min(62.0, base.data["dimensions"]["roof_pitch_deg"] + pitch_delta)), 1),
            },
            "architecture": {
                "windows": {
                    "spacing": round(max(1.8, base.data["architecture"]["windows"]["spacing"] + rng.uniform(-0.35, 0.45)), 2),
                }
            },
            "metadata": {"seed": seed + idx + 1},
        })
        variants.append(clone)
    return variants


ARCHETYPE_PRESETS = {
    "house": {"style": "rural_timber", "category": "residential", "footprint": "rectangular", "roof_type": "gable", "width": 7.6, "length": 6.2, "floors": [2.9, 2.6], "balconies": []},
    "cottage": {"style": "rural_timber", "category": "residential", "footprint": "l_shaped", "roof_type": "gable", "width": 6.8, "length": 5.4, "floors": [2.75], "balconies": []},
    "townhouse": {"style": "urban_commercial", "category": "residential", "footprint": "rectangular", "roof_type": "mansard", "width": 6.4, "length": 8.4, "floors": [3.1, 2.8, 2.65], "balconies": [{"floor": 1, "wall": 0, "width": 2.8, "depth": 1.1}]},
    "shop": {"style": "urban_commercial", "category": "commercial", "footprint": "rectangular", "roof_type": "mansard", "width": 8.4, "length": 7.0, "floors": [3.5, 2.8], "balconies": [{"floor": 1, "wall": 0, "width": 4.0, "depth": 1.2}]},
    "tavern": {"style": "rural_timber", "category": "commercial", "footprint": "t_shaped", "roof_type": "multi_section", "width": 11.4, "length": 8.6, "floors": [3.4, 2.9], "balconies": [{"floor": 1, "wall": 0, "width": 4.8, "depth": 1.35}]},
    "warehouse": {"style": "industrial_mill", "category": "industrial", "footprint": "rectangular", "roof_type": "gambrel", "width": 12.6, "length": 8.2, "floors": [4.2, 3.0], "balconies": []},
    "workshop": {"style": "industrial_mill", "category": "industrial", "footprint": "l_shaped", "roof_type": "gambrel", "width": 9.8, "length": 7.4, "floors": [3.6, 2.8], "balconies": []},
    "mansion": {"style": "ornate_fantasy", "category": "residential", "footprint": "u_shaped", "roof_type": "hip", "width": 14.5, "length": 11.0, "floors": [3.8, 3.4, 3.1], "balconies": [{"floor": 1, "wall": 0, "width": 5.2, "depth": 1.6}]},
    "government": {"style": "civic_classical", "category": "civic", "footprint": "rectangular", "roof_type": "hip", "width": 15.0, "length": 10.5, "floors": [4.3, 3.8], "columns": True},
    "palace": {"style": "ornate_fantasy", "category": "monumental", "footprint": "courtyard", "roof_type": "mansard", "width": 19.0, "length": 15.0, "floors": [4.6, 4.0, 3.6], "columns": True},
    "castle": {"style": "civic_classical", "category": "military", "footprint": "square", "roof_type": "flat", "width": 14.0, "length": 14.0, "floors": [4.4, 4.0, 3.6], "wall_thickness": 0.65, "shutters": False},
    "tower": {"style": "ornate_fantasy", "category": "military", "footprint": "polygonal", "roof_type": "spire", "width": 5.4, "length": 5.4, "floors": [3.5, 3.3, 3.1, 3.0], "roof_height": 3.8},
    "bridge": {"style": "civic_classical", "category": "infrastructure", "footprint": "rectangular", "roof_type": "flat", "width": 12.0, "length": 4.2, "floors": [2.4], "roof_height": 0.25, "columns": True, "window_height": 1.15, "door_height": 1.9},
    "temple": {"style": "ornate_fantasy", "category": "religious", "footprint": "t_shaped", "roof_type": "dome", "width": 13.0, "length": 16.0, "floors": [5.4], "columns": True, "roof_height": 4.2},
    "agricultural": {"style": "rural_timber", "category": "agricultural", "footprint": "rectangular", "roof_type": "gambrel", "width": 11.0, "length": 7.2, "floors": [3.6, 2.4], "shutters": False},
    "interior": {"style": "rural_timber", "category": "interior", "footprint": "rectangular", "roof_type": "flat", "width": 8.0, "length": 6.5, "floors": [3.4], "roof_height": 0.35},
}

_WEALTH_WEATHERING = {"humble": 0.42, "modest": 0.22, "prosperous": 0.10, "royal": 0.05}
_AGE_WEATHERING = {"new": 0.04, "established": 0.18, "weathered": 0.42, "ancient": 0.68}


def list_archetypes():
    """Return sorted names of supported architectural building archetypes."""
    return sorted(ARCHETYPE_PRESETS.keys())


def build_archetype_spec(
    archetype,
    *,
    visual_dna=None,
    wealth="modest",
    age="established",
    style_override=None,
    seed=42,
    name=None,
    building_id=None,
):
    """Build a parameterized, grammar-valid BuildingSpec for any studio architectural archetype."""
    key = str(archetype or "house").strip().lower()
    if key not in ARCHETYPE_PRESETS:
        raise ValueError(f"Unsupported architectural archetype '{archetype}'. Supported: {sorted(ARCHETYPE_PRESETS)}")
    cfg = ARCHETYPE_PRESETS[key]
    rng = Random(seed)
    base_style = style_override or cfg["style"]
    spec = apply_style_to_spec({}, base_style)

    # Adapt to Visual DNA proportions, palette, shading, and geometry complexity
    scale_mul = 1.0
    dna_palette = None
    art_dir = spec.data["identity"].get("art_direction", "stylized_fantasy")
    if visual_dna is not None:
        dna_data = visual_dna.data if hasattr(visual_dna, "data") else visual_dna
        arch_prop = dna_data.get("architectural_proportions", {})
        scale_mul = float(arch_prop.get("story_height_m", 3.1)) / 3.1
        dna_palette = dna_data.get("color_palette", {}).get("neutral_stone")
        art_dir = dna_data.get("artistic_style", art_dir)
        # Apply DNA roof overhang & detail density rules if set
        dna_overhang = arch_prop.get("roof_overhang_m")
        if dna_overhang is not None:
            spec.data["architecture"]["roof_overhang"] = float(dna_overhang)

    floors = [round(max(2.1, h * scale_mul), 2) for h in cfg["floors"]]
    w = round(cfg["width"] * rng.uniform(0.94, 1.06), 2)
    l = round(cfg["length"] * rng.uniform(0.94, 1.06), 2)

    weathering = round(
        min(0.95, (_WEALTH_WEATHERING.get(wealth, 0.22) + _AGE_WEATHERING.get(age, 0.18)) * 0.5),
        3,
    )

    spec.data["identity"].update({
        "id": building_id or f"{key}-{seed:04d}",
        "name": name or f"{key.replace('_', ' ').title()} #{seed}",
        "category": cfg["category"],
        "subcategory": key,
        "art_direction": art_dir,
    })
    spec.data["dimensions"].update({
        "width": w,
        "length": l,
        "floor_count": len(floors),
        "floor_heights": floors,
        "wall_thickness": cfg.get("wall_thickness", 0.30 if wealth in ("prosperous", "royal") else 0.24),
        "roof_height": cfg.get("roof_height", spec.data["dimensions"]["roof_height"]),
    })
    spec.data["architecture"].update({
        "footprint": cfg["footprint"],
        "roof_type": cfg["roof_type"],
        "columns": cfg.get("columns", spec.data["architecture"].get("columns", False)),
        "balconies": deepcopy(cfg.get("balconies", spec.data["architecture"].get("balconies", []))),
    })
    if "shutters" in cfg:
        spec.data["architecture"]["windows"]["shutters"] = bool(cfg["shutters"])
    if key in ("shop", "tavern", "townhouse", "workshop", "cottage", "house"):
        spec.data["architecture"]["stairs"]["exterior"] = False
        spec.data["architecture"]["stairs"]["enabled"] = False
    min_floor_h = min(floors)
    max_win_h = round(max(0.65, min_floor_h - 0.55), 2)
    win_h = cfg.get("window_height", spec.data["architecture"]["windows"]["height"])
    spec.data["architecture"]["windows"]["height"] = round(min(float(win_h), max_win_h), 2)
    for door in spec.data["architecture"].get("doors", []):
        dh = cfg.get("door_height", door["height"])
        door["height"] = round(min(float(dh), max(1.6, floors[0] - 0.28)), 2)
    if dna_palette is not None and key not in ("palace", "government"):
        # Blend subtle DNA stone warmth into wall/foundation without washing all materials identical
        wf = list(spec.data["visual"]["materials"]["foundation"]["color"])
        spec.data["visual"]["materials"]["foundation"]["color"] = [
            round(wf[i] * 0.65 + dna_palette[i] * 0.35, 3) for i in range(3)
        ] + [1.0]

    # Attach permanent PBR material family tags per slot
    slot_families = {
        "wall": "brick" if key in ("townhouse", "shop", "workshop") else ("plaster" if key in ("house", "cottage", "tavern") else "stone"),
        "frame": "wood" if key not in ("castle", "government") else "stone",
        "roof": "ceramic" if cfg["roof_type"] in ("gable", "mansard", "gambrel") else "stone",
        "foundation": "stone",
        "trim": "wood" if wealth != "royal" else "metal",
        "door": "wood" if key != "castle" else "metal",
    }
    for s_name, fam in slot_families.items():
        if s_name in spec.data["visual"]["materials"]:
            spec.data["visual"]["materials"][s_name]["pbr_family"] = fam

    spec.data["visual"]["weathering"] = weathering
    spec.data["metadata"]["seed"] = int(seed)
    return spec.validate()
