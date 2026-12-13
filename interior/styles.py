"""Data-driven Interior Style Profiles, Style Mixing, Narrative Contexts, Grammar Rules, and Room Families."""
from copy import deepcopy
from random import Random

from interior.spec import InteriorSpec, deep_merge


INTERIOR_STYLE_PROFILES = {
    "residential_rustic": {
        "id": "residential_rustic",
        "name": "Rustic Timber & Plaster Residence",
        "setting": "historic_fantasy",
        "ceiling_type": "exposed_beams",
        "trim_style": "beveled_wood",
        "materials": {
            "floor": {"class": "wood", "color": [0.34, 0.21, 0.12, 1.0], "name": "PlankOak"},
            "wall": {"class": "stone", "color": [0.80, 0.74, 0.62, 1.0], "name": "WarmPlaster"},
            "ceiling": {"class": "wood", "color": [0.28, 0.18, 0.11, 1.0], "name": "BeamTimber"},
            "trim": {"class": "wood", "color": [0.22, 0.13, 0.08, 1.0], "name": "BaseboardWood"},
            "door": {"class": "wood", "color": [0.26, 0.15, 0.09, 1.0], "name": "OakInteriorDoor"},
            "metal": {"class": "metal", "color": [0.20, 0.21, 0.24, 1.0], "name": "WroughtIron"},
            "fabric": {"class": "cloth", "color": [0.62, 0.24, 0.18, 1.0], "name": "WovenLinen"},
            "rug": {"class": "cloth", "color": [0.54, 0.26, 0.20, 1.0], "name": "HearthRug"},
        },
        "detail_density": 0.72,
        "acoustic_default": "balanced",
        "lighting_fixture": "chandelier_iron",
    },
    "residential_noble": {
        "id": "residential_noble",
        "name": "Noble Carved Timber & Wainscoting",
        "setting": "historic_fantasy",
        "ceiling_type": "coffered",
        "trim_style": "wainscot",
        "materials": {
            "floor": {"class": "wood", "color": [0.24, 0.14, 0.09, 1.0], "name": "PolishedMahogany"},
            "wall": {"class": "stone", "color": [0.78, 0.75, 0.69, 1.0], "name": "IvoryPlaster"},
            "ceiling": {"class": "wood", "color": [0.32, 0.20, 0.12, 1.0], "name": "CofferedWood"},
            "trim": {"class": "metal", "color": [0.76, 0.60, 0.26, 1.0], "name": "GiltMolding"},
            "door": {"class": "wood", "color": [0.28, 0.14, 0.10, 1.0], "name": "CarvedDoor"},
            "metal": {"class": "metal", "color": [0.80, 0.64, 0.28, 1.0], "name": "BurnishedBrass"},
            "fabric": {"class": "cloth", "color": [0.52, 0.12, 0.16, 1.0], "name": "CrimsonVelvet"},
            "rug": {"class": "cloth", "color": [0.46, 0.14, 0.18, 1.0], "name": "TapestryRug"},
        },
        "detail_density": 0.88,
        "acoustic_default": "balanced",
        "lighting_fixture": "chandelier_brass",
    },
    "commercial_tavern_shop": {
        "id": "commercial_tavern_shop",
        "name": "Commercial Tavern & Merchant Hall",
        "setting": "commercial",
        "ceiling_type": "exposed_beams",
        "trim_style": "sturdy_timber",
        "materials": {
            "floor": {"class": "stone", "color": [0.38, 0.35, 0.31, 1.0], "name": "FlagstoneFloor"},
            "wall": {"class": "stone", "color": [0.68, 0.58, 0.48, 1.0], "name": "SmokedPlaster"},
            "ceiling": {"class": "wood", "color": [0.24, 0.15, 0.10, 1.0], "name": "RafterOak"},
            "trim": {"class": "wood", "color": [0.26, 0.16, 0.10, 1.0], "name": "CounterOak"},
            "door": {"class": "wood", "color": [0.30, 0.17, 0.10, 1.0], "name": "SturdyDoor"},
            "metal": {"class": "metal", "color": [0.34, 0.28, 0.18, 1.0], "name": "CopperBracket"},
            "fabric": {"class": "cloth", "color": [0.58, 0.34, 0.16, 1.0], "name": "CanvasBanner"},
            "rug": {"class": "cloth", "color": [0.42, 0.24, 0.16, 1.0], "name": "RunnerRug"},
        },
        "detail_density": 0.82,
        "acoustic_default": "reflective",
        "lighting_fixture": "lantern_hang",
    },
    "historic_palace": {
        "id": "historic_palace",
        "name": "Monumental Vaulted Palace",
        "setting": "monumental",
        "ceiling_type": "vaulted",
        "trim_style": "cornice_gilt",
        "materials": {
            "floor": {"class": "stone", "color": [0.76, 0.74, 0.70, 1.0], "name": "InlaidMarble"},
            "wall": {"class": "stone", "color": [0.82, 0.79, 0.72, 1.0], "name": "CarvedLimestone"},
            "ceiling": {"class": "stone", "color": [0.74, 0.72, 0.68, 1.0], "name": "VaultedAshlar"},
            "trim": {"class": "metal", "color": [0.84, 0.68, 0.28, 1.0], "name": "PalaceGold"},
            "door": {"class": "wood", "color": [0.24, 0.12, 0.10, 1.0], "name": "GrandPortal"},
            "metal": {"class": "metal", "color": [0.82, 0.66, 0.30, 1.0], "name": "GildedBronze"},
            "fabric": {"class": "cloth", "color": [0.18, 0.24, 0.48, 1.0], "name": "RoyalDrape"},
            "rug": {"class": "cloth", "color": [0.54, 0.14, 0.16, 1.0], "name": "CeremonialCarpet"},
        },
        "detail_density": 0.94,
        "acoustic_default": "reverberant",
        "lighting_fixture": "chandelier_brass",
    },
    "institutional_civic": {
        "id": "institutional_civic",
        "name": "Institutional Civic / School / Clinic",
        "setting": "civic",
        "ceiling_type": "suspended",
        "trim_style": "clean_base",
        "materials": {
            "floor": {"class": "stone", "color": [0.64, 0.66, 0.66, 1.0], "name": "TerrazzoTile"},
            "wall": {"class": "stone", "color": [0.86, 0.88, 0.85, 1.0], "name": "CivicPaint"},
            "ceiling": {"class": "stone", "color": [0.90, 0.91, 0.90, 1.0], "name": "AcousticPanel"},
            "trim": {"class": "wood", "color": [0.46, 0.36, 0.24, 1.0], "name": "AshTrim"},
            "door": {"class": "wood", "color": [0.52, 0.40, 0.26, 1.0], "name": "FlushDoor"},
            "metal": {"class": "metal", "color": [0.58, 0.60, 0.62, 1.0], "name": "BrushedSteel"},
            "fabric": {"class": "cloth", "color": [0.28, 0.44, 0.56, 1.0], "name": "PrivacyCurtain"},
            "rug": {"class": "cloth", "color": [0.34, 0.42, 0.48, 1.0], "name": "EntryMat"},
        },
        "detail_density": 0.58,
        "acoustic_default": "absorptive",
        "lighting_fixture": "ceiling_panel",
    },
    "modern_contemporary": {
        "id": "modern_contemporary",
        "name": "Contemporary Minimalist Loft",
        "setting": "contemporary",
        "ceiling_type": "flat",
        "trim_style": "flush_minimal",
        "materials": {
            "floor": {"class": "wood", "color": [0.58, 0.46, 0.32, 1.0], "name": "WhiteOakParquet"},
            "wall": {"class": "stone", "color": [0.92, 0.91, 0.88, 1.0], "name": "GalleryGypsum"},
            "ceiling": {"class": "stone", "color": [0.95, 0.95, 0.94, 1.0], "name": "SmoothCeiling"},
            "trim": {"class": "metal", "color": [0.14, 0.14, 0.16, 1.0], "name": "AnodizedBlack"},
            "door": {"class": "wood", "color": [0.24, 0.20, 0.17, 1.0], "name": "ModernFlushDoor"},
            "metal": {"class": "metal", "color": [0.20, 0.21, 0.23, 1.0], "name": "MatteAluminum"},
            "fabric": {"class": "cloth", "color": [0.72, 0.70, 0.66, 1.0], "name": "BoucleLinen"},
            "rug": {"class": "cloth", "color": [0.76, 0.74, 0.70, 1.0], "name": "MinimalWoolRug"},
        },
        "detail_density": 0.45,
        "acoustic_default": "balanced",
        "lighting_fixture": "modern_pendant",
    },
    "industrial_workshop": {
        "id": "industrial_workshop",
        "name": "Industrial Brick & Steel Workshop",
        "setting": "industrial",
        "ceiling_type": "exposed_beams",
        "trim_style": "steel_channel",
        "materials": {
            "floor": {"class": "stone", "color": [0.34, 0.35, 0.36, 1.0], "name": "ShopConcrete"},
            "wall": {"class": "stone", "color": [0.52, 0.30, 0.24, 1.0], "name": "KilnBrick"},
            "ceiling": {"class": "metal", "color": [0.24, 0.26, 0.28, 1.0], "name": "SteelTruss"},
            "trim": {"class": "metal", "color": [0.18, 0.19, 0.21, 1.0], "name": "RivetedIron"},
            "door": {"class": "metal", "color": [0.26, 0.28, 0.30, 1.0], "name": "IndustrialDoor"},
            "metal": {"class": "metal", "color": [0.40, 0.42, 0.44, 1.0], "name": "MachinedSteel"},
            "fabric": {"class": "cloth", "color": [0.36, 0.38, 0.32, 1.0], "name": "HeavyCanvas"},
            "rug": {"class": "leather", "color": [0.28, 0.22, 0.18, 1.0], "name": "WorkMat"},
        },
        "detail_density": 0.76,
        "acoustic_default": "reflective",
        "lighting_fixture": "pendant_cage",
    },
    "scifi_starship": {
        "id": "scifi_starship",
        "name": "Sci-Fi Bulkhead Interior",
        "setting": "scifi",
        "ceiling_type": "scifi_ribbed",
        "trim_style": "bulkhead_rib",
        "materials": {
            "floor": {"class": "metal", "color": [0.22, 0.24, 0.28, 1.0], "name": "DeckGrating"},
            "wall": {"class": "metal", "color": [0.68, 0.72, 0.76, 1.0], "name": "CompositeBulkhead"},
            "ceiling": {"class": "metal", "color": [0.36, 0.40, 0.46, 1.0], "name": "RibbedHull"},
            "trim": {"class": "metal", "color": [0.16, 0.20, 0.24, 1.0], "name": "ConduitTrim"},
            "door": {"class": "metal", "color": [0.32, 0.38, 0.44, 1.0], "name": "AirlockHatch"},
            "metal": {"class": "metal", "color": [0.48, 0.54, 0.62, 1.0], "name": "TitaniumAlloy"},
            "fabric": {"class": "cloth", "color": [0.16, 0.38, 0.54, 1.0], "name": "CrewMesh"},
            "rug": {"class": "metal", "color": [0.14, 0.46, 0.64, 1.0], "name": "LEDDeckStrip"},
        },
        "detail_density": 0.68,
        "acoustic_default": "enclosed_small",
        "lighting_fixture": "scifi_strip",
    },
}

NARRATIVE_CONTEXTS = {
    "neutral": {"density_mult": 1.0, "jitter_xy": 0.03, "jitter_rot_deg": 4.0, "wear_level": 0.15, "prop_theme": "standard"},
    "recently_occupied": {"density_mult": 1.15, "jitter_xy": 0.08, "jitter_rot_deg": 9.0, "wear_level": 0.25, "prop_theme": "lived_in"},
    "abandoned": {"density_mult": 0.70, "jitter_xy": 0.18, "jitter_rot_deg": 22.0, "wear_level": 0.85, "prop_theme": "neglected"},
    "carefully_maintained": {"density_mult": 0.95, "jitter_xy": 0.01, "jitter_rot_deg": 1.5, "wear_level": 0.05, "prop_theme": "pristine"},
    "heavily_used": {"density_mult": 1.25, "jitter_xy": 0.11, "jitter_rot_deg": 14.0, "wear_level": 0.65, "prop_theme": "busy"},
    "under_construction": {"density_mult": 0.45, "jitter_xy": 0.16, "jitter_rot_deg": 18.0, "wear_level": 0.40, "prop_theme": "crates"},
    "minimalist": {"density_mult": 0.38, "jitter_xy": 0.01, "jitter_rot_deg": 1.0, "wear_level": 0.04, "prop_theme": "sparse"},
    "luxurious": {"density_mult": 1.35, "jitter_xy": 0.02, "jitter_rot_deg": 3.0, "wear_level": 0.04, "prop_theme": "ornate"},
    "damaged": {"density_mult": 0.80, "jitter_xy": 0.24, "jitter_rot_deg": 30.0, "wear_level": 0.95, "prop_theme": "damaged"},
}

INTERIOR_GRAMMAR = {
    "min_door_clearance_m": 0.95,
    "min_walk_corridor_m": 0.80,
    "wall_snap_margin_m": 0.04,
    "require_floor_support": True,
    "require_connected_doors": True,
    "allow_custom_override": True,
}


def resolve_interior_style(profile_or_id):
    """Resolve an interior style profile dict cleanly with fallback."""
    if isinstance(profile_or_id, dict):
        base = deepcopy(INTERIOR_STYLE_PROFILES.get(profile_or_id.get("id", "residential_rustic"), INTERIOR_STYLE_PROFILES["residential_rustic"]))
        return deep_merge(base, profile_or_id)
    key = str(profile_or_id or "residential_rustic")
    if key not in INTERIOR_STYLE_PROFILES:
        raise ValueError(f"Unknown interior style profile: '{key}'. Valid: {sorted(INTERIOR_STYLE_PROFILES)}")
    return deepcopy(INTERIOR_STYLE_PROFILES[key])


def mix_interior_styles(base_id, secondary_id, *, ceiling_from="base", materials_from="secondary", lighting_from="secondary", trim_from="base"):
    """Blend structural conventions, materials, ceilings, and fixtures across two style profiles."""
    a = resolve_interior_style(base_id)
    b = resolve_interior_style(secondary_id)
    mixed = deepcopy(a)
    mixed["id"] = f"{a['id']}_x_{b['id']}"
    mixed["name"] = f"{a['name']} + {b['name']}"
    if ceiling_from == "secondary":
        mixed["ceiling_type"] = b["ceiling_type"]
    if materials_from == "secondary":
        mixed["materials"] = deepcopy(b["materials"])
    elif materials_from == "blend":
        for slot in mixed["materials"]:
            ca = a["materials"][slot]["color"]
            cb = b["materials"][slot]["color"]
            mixed["materials"][slot]["color"] = [round(0.5 * (ca[i] + cb[i]), 3) for i in range(4)]
    if lighting_from == "secondary":
        mixed["lighting_fixture"] = b["lighting_fixture"]
    if trim_from == "secondary":
        mixed["trim_style"] = b["trim_style"]
    return mixed


def generate_room_family(base_room_role, count, style_profile="residential_rustic", seed=401):
    """Generate distinct yet stylistically unified room templates (e.g. cabins, classrooms, bedrooms)."""
    rng = Random(seed)
    style = resolve_interior_style(style_profile)
    family = []
    contexts = ("carefully_maintained", "recently_occupied", "neutral")
    for idx in range(count):
        density_jitter = rng.uniform(-0.14, 0.14)
        family.append({
            "variant_index": idx,
            "role": base_room_role,
            "name": f"{base_room_role.replace('_', ' ').title()} {idx + 1}",
            "style_id": style["id"],
            "seed": seed + idx * 37,
            "detail_density": round(max(0.2, min(1.0, style["detail_density"] + density_jitter)), 2),
            "narrative_context": contexts[idx % len(contexts)],
            "mirror_layout": bool(idx % 2 == 1),
        })
    return family


def apply_narrative_to_color(rgba, narrative_context, rng_value=0.0):
    """Subtly shift value/saturation according to room condition without altering base color identity."""
    ctx = NARRATIVE_CONTEXTS.get(narrative_context, NARRATIVE_CONTEXTS["neutral"])
    wear = ctx["wear_level"]
    scale = 1.0 - wear * 0.22 + rng_value * 0.04
    return [round(max(0.02, min(1.0, rgba[i] * scale)), 4) for i in range(3)] + [rgba[3] if len(rgba) > 3 else 1.0]
