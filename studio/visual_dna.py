"""Production Visual DNA Engine: structured, versioned cross-department artistic & technical identity."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
try:
    from PIL import Image
except ImportError:
    Image = None

from engine.spec import ROOT
from studio.art_direction import BUILTIN_PRESETS, _deep_merge, resolve_profile


VISUAL_DNA_FIELDS = (
    "artistic_style",
    "realism_degree",
    "geometry_complexity",
    "character_proportions",
    "architectural_proportions",
    "historical_culture",
    "environmental_design",
    "texture_characteristics",
    "shading_techniques",
    "material_properties",
    "color_palette",
    "surface_weathering",
    "vegetation_characteristics",
    "terrain_appearance",
    "lighting_philosophy",
    "atmospheric_presentation",
    "outline_characteristics",
    "vfx_presentation",
    "animation_style",
    "cinematic_mood",
)


DEFAULT_VISUAL_DNA_BY_STYLE = {
    "cinematic_anime": {
        "artistic_style": "cinematic_anime",
        "realism_degree": 0.38,
        "geometry_complexity": {
            "detail_tier": "medium_clean",
            "target_max_tris_prop": 8000,
            "target_max_tris_building": 45000,
            "bevel_width_m": 0.016,
            "edge_softness": 0.55,
        },
        "character_proportions": {
            "head_to_body_ratio": 6.8,
            "eye_scale": 1.18,
            "limb_taper": 0.85,
            "silhouette_clarity": 0.92,
        },
        "architectural_proportions": {
            "story_height_m": 3.1,
            "wall_thickness_m": 0.28,
            "roof_pitch_deg": 36.0,
            "eave_overhang_m": 0.48,
            "door_height_m": 2.25,
            "window_scale": 1.05,
        },
        "historical_culture": {
            "eras": ["late_medieval", "early_renaissance"],
            "cultural_influences": ["european_guild_city", "storybook_folk"],
            "forbidden_keywords": ["sci-fi", "cyberpunk", "neon_sign", "modern_asphalt", "skyscraper"],
        },
        "environmental_design": {
            "district_contrast": 0.72,
            "prop_density": 0.75,
            "organic_layout_bias": 0.78,
            "landmark_hierarchy": True,
        },
        "texture_characteristics": {
            "painterly_smoothing": 0.48,
            "max_micro_noise": 0.24,
            "saturation_scale": 1.04,
            "contrast_scale": 0.94,
            "texel_density_px_per_m": 256,
        },
        "shading_techniques": {
            "character_model": "cel",
            "environment_model": "cel",
            "shadow_bands": 3,
            "specular_style": "stepped",
        },
        "surface_weathering": {
            "base_wear": 0.32,
            "lower_district_wear_boost": 0.45,
            "moss_bias": 0.55,
            "grime_bias": 0.38,
        },
        "vegetation_characteristics": {
            "canopy_softness": 0.72,
            "leaf_cluster_scale": 1.15,
            "translucency": 0.22,
            "bark_stylization": 0.62,
        },
        "terrain_appearance": {
            "height_blend_contrast": 0.44,
            "slope_rock_threshold_deg": 32.0,
            "illustrated_normal_scale": 0.78,
        },
        "lighting_philosophy": {
            "key_fill_ratio": 3.4,
            "motivated_rim_strength": 0.65,
            "shadow_tint_warm_cool_split": 0.75,
        },
        "atmospheric_presentation": {
            "fog_density": 0.006,
            "aerial_perspective": 0.62,
            "mist_intensity": 0.16,
        },
        "outline_characteristics": {
            "mode": "selective",
            "edge_facing": 0.12,
            "roles": ["stone", "wood", "roof", "metal", "cloth", "prop", "hair"],
        },
        "vfx_presentation": {
            "stylization": "painterly_ribbons",
            "particle_softness": 0.68,
            "allow_photoreal_noise": False,
        },
        "animation_style": {
            "fps": 24,
            "motion_cadence": "smooth_keyed",
            "secondary_damping": 0.65,
        },
        "cinematic_mood": "poignant_warm_drama",
    },
    "stylized_fantasy": {
        "artistic_style": "stylized_fantasy",
        "realism_degree": 0.52,
        "geometry_complexity": {
            "detail_tier": "sculpted_chunky",
            "target_max_tris_prop": 10000,
            "target_max_tris_building": 55000,
            "bevel_width_m": 0.022,
            "edge_softness": 0.62,
        },
        "character_proportions": {"head_to_body_ratio": 6.2, "eye_scale": 1.10, "limb_taper": 0.90, "silhouette_clarity": 0.88},
        "architectural_proportions": {"story_height_m": 3.2, "wall_thickness_m": 0.32, "roof_pitch_deg": 38.0, "eave_overhang_m": 0.52, "door_height_m": 2.3, "window_scale": 1.0},
        "historical_culture": {"eras": ["medieval", "high_fantasy"], "cultural_influences": ["artisan_guild", "nordic_timber"], "forbidden_keywords": ["sci-fi", "neon", "modern_car"]},
        "environmental_design": {"district_contrast": 0.75, "prop_density": 0.80, "organic_layout_bias": 0.82, "landmark_hierarchy": True},
        "texture_characteristics": {"painterly_smoothing": 0.32, "max_micro_noise": 0.34, "saturation_scale": 1.06, "contrast_scale": 1.02, "texel_density_px_per_m": 256},
        "shading_techniques": {"character_model": "cel", "environment_model": "stylized_pbr", "shadow_bands": 3, "specular_style": "stepped"},
        "surface_weathering": {"base_wear": 0.42, "lower_district_wear_boost": 0.42, "moss_bias": 0.64, "grime_bias": 0.44},
        "vegetation_characteristics": {"canopy_softness": 0.68, "leaf_cluster_scale": 1.12, "translucency": 0.20, "bark_stylization": 0.54},
        "terrain_appearance": {"height_blend_contrast": 0.48, "slope_rock_threshold_deg": 30.0, "illustrated_normal_scale": 0.86},
        "lighting_philosophy": {"key_fill_ratio": 3.6, "motivated_rim_strength": 0.55, "shadow_tint_warm_cool_split": 0.65},
        "atmospheric_presentation": {"fog_density": 0.008, "aerial_perspective": 0.58, "mist_intensity": 0.18},
        "outline_characteristics": {"mode": "selective", "edge_facing": 0.09, "roles": ["stone", "wood", "metal", "prop"]},
        "vfx_presentation": {"stylization": "hand_crafted_magic", "particle_softness": 0.58, "allow_photoreal_noise": False},
        "animation_style": {"fps": 24, "motion_cadence": "heroic_fluid", "secondary_damping": 0.60},
        "cinematic_mood": "storybook_adventure",
    },
    "illustrative_toon": {
        "artistic_style": "illustrative_toon",
        "realism_degree": 0.18,
        "geometry_complexity": {
            "detail_tier": "clean_graphic",
            "target_max_tris_prop": 4500,
            "target_max_tris_building": 24000,
            "bevel_width_m": 0.026,
            "edge_softness": 0.72,
        },
        "character_proportions": {"head_to_body_ratio": 5.4, "eye_scale": 1.32, "limb_taper": 0.78, "silhouette_clarity": 0.96},
        "architectural_proportions": {"story_height_m": 2.9, "wall_thickness_m": 0.30, "roof_pitch_deg": 42.0, "eave_overhang_m": 0.55, "door_height_m": 2.15, "window_scale": 1.15},
        "historical_culture": {"eras": ["folklore", "stylized_timeless"], "cultural_influences": ["picturebook"], "forbidden_keywords": ["gore", "photoreal_scan"]},
        "environmental_design": {"district_contrast": 0.65, "prop_density": 0.60, "organic_layout_bias": 0.85, "landmark_hierarchy": True},
        "texture_characteristics": {"painterly_smoothing": 0.75, "max_micro_noise": 0.10, "saturation_scale": 1.15, "contrast_scale": 0.88, "texel_density_px_per_m": 128},
        "shading_techniques": {"character_model": "toon_graphic", "environment_model": "toon_graphic", "shadow_bands": 2, "specular_style": "hard_stepped"},
        "surface_weathering": {"base_wear": 0.22, "lower_district_wear_boost": 0.25, "moss_bias": 0.40, "grime_bias": 0.20},
        "vegetation_characteristics": {"canopy_softness": 0.88, "leaf_cluster_scale": 1.30, "translucency": 0.14, "bark_stylization": 0.82},
        "terrain_appearance": {"height_blend_contrast": 0.32, "slope_rock_threshold_deg": 35.0, "illustrated_normal_scale": 0.45},
        "lighting_philosophy": {"key_fill_ratio": 4.5, "motivated_rim_strength": 0.85, "shadow_tint_warm_cool_split": 0.80},
        "atmospheric_presentation": {"fog_density": 0.004, "aerial_perspective": 0.42, "mist_intensity": 0.10},
        "outline_characteristics": {"mode": "bold", "edge_facing": 0.17, "roles": ["stone", "wood", "roof", "metal", "cloth", "prop", "foliage", "hair"]},
        "vfx_presentation": {"stylization": "cel_shapes", "particle_softness": 0.25, "allow_photoreal_noise": False},
        "animation_style": {"fps": 12, "motion_cadence": "stepped_snappy", "secondary_damping": 0.50},
        "cinematic_mood": "vibrant_illustrative",
    },
    "realistic_pbr": {
        "artistic_style": "realistic_pbr",
        "realism_degree": 0.92,
        "geometry_complexity": {
            "detail_tier": "high_poly_pbr",
            "target_max_tris_prop": 25000,
            "target_max_tris_building": 140000,
            "bevel_width_m": 0.008,
            "edge_softness": 0.25,
        },
        "character_proportions": {"head_to_body_ratio": 7.5, "eye_scale": 1.0, "limb_taper": 1.0, "silhouette_clarity": 0.80},
        "architectural_proportions": {"story_height_m": 3.3, "wall_thickness_m": 0.34, "roof_pitch_deg": 32.0, "eave_overhang_m": 0.38, "door_height_m": 2.2, "window_scale": 1.0},
        "historical_culture": {"eras": ["medieval", "historical"], "cultural_influences": ["authentic_masonry"], "forbidden_keywords": ["cartoon", "chibi"]},
        "environmental_design": {"district_contrast": 0.70, "prop_density": 0.88, "organic_layout_bias": 0.72, "landmark_hierarchy": True},
        "texture_characteristics": {"painterly_smoothing": 0.0, "max_micro_noise": 0.85, "saturation_scale": 0.95, "contrast_scale": 1.05, "texel_density_px_per_m": 512},
        "shading_techniques": {"character_model": "pbr", "environment_model": "pbr", "shadow_bands": 0, "specular_style": "physical"},
        "surface_weathering": {"base_wear": 0.52, "lower_district_wear_boost": 0.45, "moss_bias": 0.65, "grime_bias": 0.55},
        "vegetation_characteristics": {"canopy_softness": 0.35, "leaf_cluster_scale": 0.95, "translucency": 0.16, "bark_stylization": 0.10},
        "terrain_appearance": {"height_blend_contrast": 0.55, "slope_rock_threshold_deg": 28.0, "illustrated_normal_scale": 1.0},
        "lighting_philosophy": {"key_fill_ratio": 4.2, "motivated_rim_strength": 0.45, "shadow_tint_warm_cool_split": 0.35},
        "atmospheric_presentation": {"fog_density": 0.005, "aerial_perspective": 0.72, "mist_intensity": 0.14},
        "outline_characteristics": {"mode": "none", "edge_facing": 0.0, "roles": []},
        "vfx_presentation": {"stylization": "physically_grounded", "particle_softness": 0.80, "allow_photoreal_noise": True},
        "animation_style": {"fps": 24, "motion_cadence": "naturalistic", "secondary_damping": 0.72},
        "cinematic_mood": "grounded_historical",
    },
}


class VisualDNA:
    """Versioned, production-wide artistic and technical DNA controlling all Atelier subsystems."""

    def __init__(self, data):
        self.data = data

    @property
    def production_id(self):
        return self.data["identity"]["production_id"]

    @property
    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()

    @property
    def style(self):
        return self.data["artistic_style"]

    @property
    def realism_degree(self):
        return float(self.data["realism_degree"])

    def to_art_direction_profile(self):
        """Translate Visual DNA into an ArtDirectionProfile dict consumable by all shading/render systems."""
        base = resolve_profile(self.data.get("base_profile") or self.style if self.style in BUILTIN_PRESETS else "cinematic_anime")
        pal = self.data["color_palette"]
        shading = self.data["shading_techniques"]
        outline = self.data["outline_characteristics"]
        atmos = self.data["atmospheric_presentation"]
        light = self.data["lighting_philosophy"]
        return _deep_merge(
            base,
            {
                "character_shading": {"model": shading.get("character_model", base["character_shading"]["model"]), "shadow_bands": int(shading.get("shadow_bands", base["character_shading"]["shadow_bands"]))},
                "environment_shading": {"model": shading.get("environment_model", base["environment_shading"]["model"])},
                "color_palette": {
                    "shadow_tint": pal.get("shadow_tint", base["color_palette"]["shadow_tint"]),
                    "highlight_tint": pal.get("highlight_tint", base["color_palette"]["highlight_tint"]),
                    "fog_color": pal.get("fog_color", base["color_palette"]["fog_color"]),
                    "accent_colors": pal.get("accent_colors", base["color_palette"]["accent_colors"]),
                },
                "outline_behavior": {
                    "mode": outline.get("mode", base["outline_behavior"]["mode"]),
                    "edge_facing": float(outline.get("edge_facing", base["outline_behavior"]["edge_facing"])),
                    "roles": list(outline.get("roles", base["outline_behavior"]["roles"])),
                },
                "lighting_preferences": {
                    "key_fill_ratio": float(light.get("key_fill_ratio", base["lighting_preferences"]["key_fill_ratio"])),
                    "rim_strength": float(light.get("motivated_rim_strength", base["lighting_preferences"]["rim_strength"])),
                },
                "atmosphere": {
                    "fog_density": float(atmos.get("fog_density", base["atmosphere"]["fog_density"])),
                    "mist_intensity": float(atmos.get("mist_intensity", base["atmosphere"]["mist_intensity"])),
                },
            },
        )

    def to_json(self):
        return json.dumps(self.data, indent=2)

    def save(self, path):
        target = Path(path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json() + "\n", encoding="utf-8")
        return target


def build_visual_dna(production_id="generic", *, base_style="cinematic_anime", overrides=None, references=()):
    """Create a validated, versioned VisualDNA from a base art profile, optional overrides, and approved reference renders."""
    profile = resolve_profile(base_style)
    dna_seed = deepcopy(DEFAULT_VISUAL_DNA_BY_STYLE.get(profile["rendering_style"], DEFAULT_VISUAL_DNA_BY_STYLE["cinematic_anime"]))
    dna = {
        "version": 1,
        "identity": {
            "production_id": str(production_id),
            "name": f"{production_id} Visual DNA",
        },
        "base_profile": profile["id"],
        "color_palette": deepcopy(profile["color_palette"]),
        "material_properties": deepcopy(profile["material_conventions"]),
        **dna_seed,
        "reference_sources": [],
    }
    if references:
        extracted = analyze_reference_images(references)
        dna["reference_sources"] = [str(Path(r).name) for r in references]
        if extracted.get("accent_colors"):
            dna["color_palette"]["accent_colors"] = extracted["accent_colors"][:5]
        # Adapt painterliness/saturation cleanly toward approved artwork without flattening physical contrast
        dna["texture_characteristics"]["saturation_scale"] = round(
            0.6 * dna["texture_characteristics"]["saturation_scale"] + 0.4 * extracted["suggested_saturation_scale"], 3
        )
        dna["texture_characteristics"]["painterly_smoothing"] = round(
            0.65 * dna["texture_characteristics"]["painterly_smoothing"] + 0.35 * extracted["inferred_smoothness"], 3
        )
    if overrides:
        dna = _deep_merge(dna, overrides)
    return VisualDNA(dna)


def analyze_reference_images(image_paths):
    """Measure empirical palette swatches, saturation, luma contrast, and local smoothness from reference images."""
    samples = []
    sat_vals = []
    edges = []
    lumas = []
    used = []
    for p_str in image_paths or ():
        p = Path(p_str)
        if not p.is_file():
            continue
        with Image.open(p) as im:
            rgb = im.convert("RGB").resize((192, 192))
        arr = np.array(rgb, dtype=np.float32) / 255.0
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(1e-4, mx), 0.0)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        grad = np.abs(np.diff(luma, axis=1)).mean() + np.abs(np.diff(luma, axis=0)).mean()
        sat_vals.append(float(sat.mean()))
        edges.append(float(grad))
        lumas.append(float(luma.mean()))
        quant = rgb.quantize(6).convert("RGB")
        cols = sorted(quant.getcolors() or [], reverse=True)
        for _, col in cols[:3]:
            hx = "#%02x%02x%02x" % col
            if hx not in samples:
                samples.append(hx)
        used.append(str(p))

    if not used:
        return {"images_analyzed": 0, "accent_colors": [], "suggested_saturation_scale": 1.0, "inferred_smoothness": 0.45}

    mean_sat = float(np.mean(sat_vals))
    mean_edge = float(np.mean(edges))
    return {
        "images_analyzed": len(used),
        "accent_colors": samples[:6],
        "mean_saturation": round(mean_sat, 3),
        "mean_luma": round(float(np.mean(lumas)), 3),
        "mean_edge_detail": round(mean_edge, 4),
        "suggested_saturation_scale": round(max(0.75, min(1.25, 0.85 + mean_sat * 0.5)), 3),
        "inferred_smoothness": round(max(0.15, min(0.85, 1.0 - mean_edge * 6.0)), 3),
    }


def resolve_visual_dna(dna_or_id=None, *, production_id="generic"):
    """Load/resolve a VisualDNA from a VisualDNA instance, JSON path, dict, or profile name."""
    if isinstance(dna_or_id, VisualDNA):
        return dna_or_id
    if isinstance(dna_or_id, (str, Path)):
        p = Path(dna_or_id)
        if p.is_file():
            return VisualDNA(json.loads(p.read_text(encoding="utf-8-sig")))
        if str(dna_or_id) in BUILTIN_PRESETS or str(dna_or_id) in DEFAULT_VISUAL_DNA_BY_STYLE:
            return build_visual_dna(production_id, base_style=str(dna_or_id))
        # Also search ROOT / productions / <id> / visual_dna.json
        cand = ROOT / "productions" / str(dna_or_id) / "visual_dna.json"
        if cand.is_file():
            return VisualDNA(json.loads(cand.read_text(encoding="utf-8-sig")))
        raise ValueError(f"Unknown Visual DNA or style '{dna_or_id}'")
    if isinstance(dna_or_id, dict):
        if "identity" in dna_or_id and "artistic_style" in dna_or_id and "geometry_complexity" in dna_or_id:
            return VisualDNA(dna_or_id)
        base_style = dna_or_id.get("artistic_style") or dna_or_id.get("rendering_style") or "cinematic_anime"
        pid = dna_or_id.get("identity", {}).get("production_id", production_id)
        return build_visual_dna(pid, base_style=base_style, overrides=dna_or_id)
    return build_visual_dna(production_id, base_style="cinematic_anime")
