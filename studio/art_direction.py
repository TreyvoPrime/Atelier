"""Production-specific, versioned Art Direction Profiles for the Studio Graphics Engine."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from engine.spec import ROOT


PROFILES_DIR = ROOT / "profiles"

VALID_STYLES = {
    "cinematic_anime",
    "stylized_fantasy",
    "realistic_pbr",
    "illustrative_toon",
    "dramatic_noir",
    "scifi_modern",
    "custom",
}
VALID_SHADING_MODELS = {"cel", "stylized_pbr", "pbr", "toon_graphic"}
VALID_ENGINES = {"BLENDER_EEVEE_NEXT", "CYCLES"}

DEFAULT_PROFILE = {
    "version": 1,
    "id": "cinematic_anime",
    "name": "Cinematic 3D Anime",
    "rendering_style": "cinematic_anime",
    "engine": "BLENDER_EEVEE_NEXT",
    "character_shading": {
        "model": "cel",
        "shadow_bands": 3,
        "skin_shadow_tint": [0.86, 0.65, 0.66],
        "hair_highlight": True,
        "eye_light_floor": 0.94,
    },
    "environment_shading": {
        "model": "cel",
        "ao_strength": 0.42,
        "normal_strength": 0.28,
        "procedural_variation": 0.08,
    },
    "material_conventions": {
        "default_roughness": 0.72,
        "specular_style": "stepped",
        "foliage_translucency": 0.16,
    },
    "lighting_preferences": {
        "key_fill_ratio": 3.4,
        "rim_strength": 0.65,
        "key_azimuth_deg": 40.0,
        "key_elevation_deg": 36.0,
        "prefer_practical_lights": False,
        "indirect_bounce": 0.35,
    },
    "color_palette": {
        "shadow_tint": [0.50, 0.48, 0.65],
        "highlight_tint": [1.0, 0.98, 0.95],
        "fog_color": [0.68, 0.75, 0.84],
        "accent_colors": ["#9c3c37", "#dcaa54", "#657839"],
    },
    "outline_behavior": {
        "mode": "selective",
        "roles": ["stone", "wood", "roof", "metal", "cloth", "prop", "hair"],
        "edge_facing": 0.12,
        "edge_color": [0.32, 0.28, 0.38],
    },
    "shadow_characteristics": {
        "softness_deg": 3.0,
        "resolution_scale": 1.0,
        "contact_ao_distance": 0.55,
    },
    "atmosphere": {
        "fog_density": 0.006,
        "mist_start": 18.0,
        "mist_depth": 110.0,
        "mist_intensity": 0.16,
        "volumetrics": True,
    },
    "color_management": {
        "view_transform": "AgX",
        "look": "AgX - Medium High Contrast",
        "exposure": 0.1,
        "gamma": 1.0,
    },
    "post_processing": {
        "contrast": 1.02,
        "saturation": 1.05,
        "white_balance_temp": 6500,
        "lift": [1.0, 1.0, 1.0],
        "gamma": [1.0, 1.0, 1.0],
        "gain": [1.0, 1.0, 1.0],
        "bloom_strength": 0.03,
        "bloom_threshold": 1.3,
        "dof_enabled": True,
        "motion_blur": False,
    },
    "quality_defaults": {
        "tier": "preview",
    },
    "delivery": {
        "profile_name": "widescreen_episode",
        "width": 1920,
        "height": 1080,
        "fps": 24,
        "aspect": "16:9",
        "captions_mandatory": False,
    },
}

BUILTIN_PRESETS = {
    "cinematic_anime": DEFAULT_PROFILE,
    "stylized_fantasy": {
        **DEFAULT_PROFILE,
        "id": "stylized_fantasy",
        "name": "Stylized Medieval Fantasy",
        "rendering_style": "stylized_fantasy",
        "character_shading": {**DEFAULT_PROFILE["character_shading"], "model": "cel"},
        "environment_shading": {
            "model": "stylized_pbr",
            "ao_strength": 0.46,
            "normal_strength": 0.42,
            "procedural_variation": 0.10,
        },
        "material_conventions": {"default_roughness": 0.68, "specular_style": "stepped", "foliage_translucency": 0.2},
        "color_palette": {
            "shadow_tint": [0.46, 0.45, 0.60],
            "highlight_tint": [1.0, 0.96, 0.88],
            "fog_color": [0.70, 0.74, 0.80],
            "accent_colors": ["#934c34", "#dcaa54", "#657839"],
        },
        "outline_behavior": {
            "mode": "selective",
            "roles": ["stone", "wood", "metal", "prop"],
            "edge_facing": 0.09,
            "edge_color": [0.28, 0.25, 0.34],
        },
    },
    "realistic_pbr": {
        **DEFAULT_PROFILE,
        "id": "realistic_pbr",
        "name": "Realistic & Semi-Realistic PBR",
        "rendering_style": "realistic_pbr",
        "character_shading": {
            "model": "pbr",
            "shadow_bands": 0,
            "skin_shadow_tint": [1.0, 1.0, 1.0],
            "hair_highlight": False,
            "eye_light_floor": 0.0,
        },
        "environment_shading": {
            "model": "pbr",
            "ao_strength": 0.25,
            "normal_strength": 0.75,
            "procedural_variation": 0.08,
        },
        "material_conventions": {"default_roughness": 0.52, "specular_style": "physical", "foliage_translucency": 0.12},
        "lighting_preferences": {
            "key_fill_ratio": 4.2,
            "rim_strength": 0.45,
            "key_azimuth_deg": 48.0,
            "key_elevation_deg": 32.0,
            "prefer_practical_lights": True,
            "indirect_bounce": 0.5,
        },
        "color_palette": {
            "shadow_tint": [1.0, 1.0, 1.0],
            "highlight_tint": [1.0, 1.0, 1.0],
            "fog_color": [0.74, 0.78, 0.84],
            "accent_colors": ["#808080", "#4a5d6e", "#7a5e42"],
        },
        "outline_behavior": {"mode": "none", "roles": [], "edge_facing": 0.0, "edge_color": [0.0, 0.0, 0.0]},
        "shadow_characteristics": {"softness_deg": 1.8, "resolution_scale": 1.0, "contact_ao_distance": 0.45},
        "color_management": {"view_transform": "AgX", "look": "AgX - Punchy", "exposure": 0.0, "gamma": 1.0},
        "post_processing": {**DEFAULT_PROFILE["post_processing"], "saturation": 1.0, "bloom_strength": 0.02, "bloom_threshold": 1.8},
    },
    "illustrative_toon": {
        **DEFAULT_PROFILE,
        "id": "illustrative_toon",
        "name": "Illustrative Graphic Toon",
        "rendering_style": "illustrative_toon",
        "character_shading": {**DEFAULT_PROFILE["character_shading"], "model": "toon_graphic", "shadow_bands": 2},
        "environment_shading": {"model": "toon_graphic", "ao_strength": 0.30, "normal_strength": 0.12, "procedural_variation": 0.04},
        "lighting_preferences": {**DEFAULT_PROFILE["lighting_preferences"], "key_fill_ratio": 4.5, "rim_strength": 0.85},
        "outline_behavior": {
            "mode": "bold",
            "roles": ["stone", "wood", "roof", "metal", "cloth", "prop", "foliage", "hair"],
            "edge_facing": 0.17,
            "edge_color": [0.16, 0.14, 0.22],
        },
        "color_management": {"view_transform": "Standard", "look": "None", "exposure": 0.0, "gamma": 1.0},
        "post_processing": {**DEFAULT_PROFILE["post_processing"], "saturation": 1.12, "bloom_strength": 0.0},
    },
    "dramatic_noir": {
        **DEFAULT_PROFILE,
        "id": "dramatic_noir",
        "name": "Dramatic High-Contrast Cinema",
        "rendering_style": "dramatic_noir",
        "character_shading": {**DEFAULT_PROFILE["character_shading"], "model": "stylized_pbr"},
        "environment_shading": {"model": "stylized_pbr", "ao_strength": 0.62, "normal_strength": 0.55, "procedural_variation": 0.12},
        "lighting_preferences": {
            "key_fill_ratio": 7.5,
            "rim_strength": 0.95,
            "key_azimuth_deg": 62.0,
            "key_elevation_deg": 24.0,
            "prefer_practical_lights": True,
            "indirect_bounce": 0.18,
        },
        "color_palette": {
            "shadow_tint": [0.32, 0.35, 0.48],
            "highlight_tint": [0.96, 0.97, 1.0],
            "fog_color": [0.22, 0.25, 0.32],
            "accent_colors": ["#262a34", "#c88a4b", "#5c2727"],
        },
        "outline_behavior": {"mode": "selective", "roles": ["stone", "metal", "prop"], "edge_facing": 0.10, "edge_color": [0.12, 0.12, 0.18]},
        "atmosphere": {"fog_density": 0.015, "mist_start": 10.0, "mist_depth": 65.0, "mist_intensity": 0.28, "volumetrics": True},
        "color_management": {"view_transform": "AgX", "look": "AgX - High Contrast", "exposure": -0.25, "gamma": 1.0},
        "post_processing": {
            **DEFAULT_PROFILE["post_processing"],
            "contrast": 1.12,
            "saturation": 0.82,
            "lift": [0.94, 0.96, 1.02],
            "gamma": [0.96, 0.98, 1.02],
            "gain": [1.04, 1.02, 0.98],
            "bloom_strength": 0.05,
            "bloom_threshold": 1.1,
        },
    },
    "scifi_modern": {
        **DEFAULT_PROFILE,
        "id": "scifi_modern",
        "name": "Modern & Sci-Fi Clean Specular",
        "rendering_style": "scifi_modern",
        "character_shading": {**DEFAULT_PROFILE["character_shading"], "model": "stylized_pbr"},
        "environment_shading": {"model": "pbr", "ao_strength": 0.34, "normal_strength": 0.60, "procedural_variation": 0.06},
        "material_conventions": {"default_roughness": 0.32, "specular_style": "physical", "foliage_translucency": 0.10},
        "lighting_preferences": {
            "key_fill_ratio": 4.0,
            "rim_strength": 0.85,
            "key_azimuth_deg": 50.0,
            "key_elevation_deg": 28.0,
            "prefer_practical_lights": True,
            "indirect_bounce": 0.40,
        },
        "color_palette": {
            "shadow_tint": [0.40, 0.48, 0.64],
            "highlight_tint": [0.94, 0.98, 1.0],
            "fog_color": [0.35, 0.45, 0.58],
            "accent_colors": ["#2490d2", "#eef4fa", "#1c2430"],
        },
        "outline_behavior": {"mode": "none", "roles": [], "edge_facing": 0.0, "edge_color": [0.0, 0.0, 0.0]},
        "post_processing": {**DEFAULT_PROFILE["post_processing"], "bloom_strength": 0.06, "bloom_threshold": 1.05},
    },
}


def _deep_merge(base, overrides):
    merged = deepcopy(base)
    for key, val in overrides.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = deepcopy(val)
    return merged


def validate_profile(profile):
    """Validate an Art Direction Profile dictionary and return a normalized copy."""
    if not isinstance(profile, dict):
        raise ValueError("Art direction profile must be a JSON object")
    base_id = profile.get("extends") or profile.get("rendering_style") or "cinematic_anime"
    seed = BUILTIN_PRESETS.get(base_id, DEFAULT_PROFILE)
    resolved = _deep_merge(seed, profile)
    resolved.pop("extends", None)

    if resolved["rendering_style"] not in VALID_STYLES:
        raise ValueError(f"Unsupported rendering_style: {resolved['rendering_style']}")
    if resolved["engine"] not in VALID_ENGINES:
        raise ValueError(f"Unsupported render engine: {resolved['engine']}")
    if resolved["character_shading"]["model"] not in VALID_SHADING_MODELS:
        raise ValueError(f"Unsupported character shading model: {resolved['character_shading']['model']}")
    if resolved["environment_shading"]["model"] not in VALID_SHADING_MODELS:
        raise ValueError(f"Unsupported environment shading model: {resolved['environment_shading']['model']}")
    if not isinstance(resolved.get("version"), int) or resolved["version"] < 1:
        raise ValueError("Art direction profile version must be an integer >= 1")
    return resolved


def profile_to_visual_dna(profile_or_name, production_id="generic", overrides=None):
    """Promote an Art Direction Profile into a full structured VisualDNA instance."""
    from studio.visual_dna import build_visual_dna
    prof = resolve_profile(profile_or_name)
    return build_visual_dna(production_id, base_style=prof["id"], overrides=overrides)


def profile_digest(profile):
    """Deterministic SHA-256 fingerprint of a resolved profile."""
    return hashlib.sha256(json.dumps(profile, sort_keys=True).encode("utf-8")).hexdigest()


def list_profiles():
    """Return available built-in and file-backed art direction profile IDs."""
    names = set(BUILTIN_PRESETS.keys())
    if PROFILES_DIR.is_dir():
        names.update(p.stem for p in PROFILES_DIR.glob("*.json"))
    return sorted(names)


def resolve_profile(profile_or_name, overrides=None, base_dir=None):
    """Load and validate a profile from a preset name, JSON path, or inline dict."""
    if profile_or_name is None:
        raw = deepcopy(DEFAULT_PROFILE)
    elif isinstance(profile_or_name, dict):
        raw = deepcopy(profile_or_name)
    elif isinstance(profile_or_name, (str, Path)):
        text = str(profile_or_name)
        if text in BUILTIN_PRESETS and not text.endswith(".json"):
            raw = deepcopy(BUILTIN_PRESETS[text])
        else:
            candidates = [Path(text)]
            if base_dir is not None:
                candidates.insert(0, Path(base_dir) / text)
            candidates.append(PROFILES_DIR / f"{text}.json")
            candidates.append(ROOT / text)
            found = next((c.resolve() for c in candidates if c.is_file()), None)
            if found is None:
                raise ValueError(f"Unknown art direction profile: {profile_or_name}")
            raw = json.loads(found.read_text(encoding="utf-8-sig"))
    else:
        raise ValueError(f"Invalid profile specifier: {type(profile_or_name)}")

    if overrides:
        raw = _deep_merge(raw, overrides)
    return validate_profile(raw)


def save_profile(profile, path):
    """Validate and save an editable, versioned Art Direction Profile to disk."""
    resolved = validate_profile(profile)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(resolved, indent=2) + "\n", encoding="utf-8")
    return target


def ensure_builtin_profiles():
    """Materialize built-in starting preset files under profiles/ for direct inspection/editing."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for key, preset in BUILTIN_PRESETS.items():
        path = PROFILES_DIR / f"{key}.json"
        if not path.exists():
            save_profile(preset, path)
            written.append(path)
    return written
