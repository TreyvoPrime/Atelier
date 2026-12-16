"""Effects Forge: Unified Visual Effects, Global Wind, Dynamic Water, Weather, Decals, Anime/Symbolic FX & Effects Vault."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import hashlib
import json
from math import cos, pi, radians, sin
from pathlib import Path
from random import Random

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from studio.visual_dna import resolve_visual_dna


EFFECT_CATEGORIES = (
    "environmental",
    "atmospheric",
    "weather",
    "particle",
    "character",
    "material",
    "interaction",
    "supernatural",
    "cinematic",
    "anime",
    "symbolic",
)

EFFECT_MATERIAL_FAMILIES = (
    "smoke",
    "fog",
    "clouds",
    "fire",
    "water",
    "rain",
    "snow",
    "dust",
    "leaves",
    "petals",
    "magical_energy",
    "light_trails",
    "decal",
    "emissive_particle",
)

EFFECT_QUALITY_PROFILES = {
    "development_preview": {"particle_scale": 0.35, "volumetric_samples": 12, "substeps": 1, "water_subdiv": 10},
    "cinematic_preview": {"particle_scale": 0.70, "volumetric_samples": 32, "substeps": 2, "water_subdiv": 18},
    "final_production": {"particle_scale": 1.00, "volumetric_samples": 64, "substeps": 3, "water_subdiv": 28},
}


@dataclass
class EffectDefinition:
    """Structured reusable definition for any Effects Forge phenomenon (§3)."""
    effect_id: str
    category: str = "environmental"
    family: str = "dust"
    source_location: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    attachment_target: str | None = None
    start_sec: float = 0.0
    duration_sec: float = 5.0
    intensity: float = 0.5
    scale: float = 1.0
    color_rgba: list = field(default_factory=lambda: [0.95, 0.92, 0.85, 0.8])
    movement_behavior: str = "wind_drift"
    env_dependencies: list = field(default_factory=lambda: ["wind"])
    lighting_behavior: str = "lit"
    collision_behavior: str = "none"
    visual_dna_style: str = "cinematic_anime"
    quality_tier: str = "cinematic_preview"
    visibility_rules: dict = field(default_factory=lambda: {"max_distance_m": 60.0})
    lifecycle: dict = field(default_factory=lambda: {"fade_in_sec": 0.35, "fade_out_sec": 0.5})
    seed: int = 101

    def validate(self):
        if self.category not in EFFECT_CATEGORIES:
            raise ValueError(f"Unsupported effect category '{self.category}'.")
        if self.family not in EFFECT_MATERIAL_FAMILIES:
            raise ValueError(f"Unsupported effect material family '{self.family}'.")
        self.intensity = max(0.0, min(1.0, float(self.intensity)))
        self.scale = max(0.05, float(self.scale))
        self.duration_sec = max(0.05, float(self.duration_sec))
        return self

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode("utf-8")).hexdigest()[:16]


class SharedSceneState:
    """Authoritative shared environmental scene state synchronized across engines (§32)."""

    def __init__(self, scene=None, visual_dna=None, **overrides):
        self.dna = resolve_visual_dna(visual_dna)
        self.data = {
            "production_id": self.dna.production_id,
            "dna_digest": self.dna.digest,
            "time_of_day_hr": 12.0,
            "weather": "clear",
            "wind_speed": 0.35,
            "wind_direction_deg": 25.0,
            "gust_strength": 0.12,
            "turbulence": 0.15,
            "wetness": 0.0,
            "snow": 0.0,
            "fog_density": 0.0,
            "light_temperature_k": 6500.0,
            "environmental_activity": 0.5,
            "character_emotions": {},
            "active_effects": [],
            "frame_rate": 24,
            "seed": 42,
        }
        self.data.update(overrides)
        if scene is not None:
            self.write_to_scene(scene)

    def write_to_scene(self, scene):
        scene["atelier_env_state"] = json.dumps(self.data, sort_keys=True)
        return self.data

    @classmethod
    def read_from_scene(cls, scene, visual_dna=None):
        raw = scene.get("atelier_env_state") if scene else None
        if raw:
            try:
                parsed = json.loads(raw)
                return cls(scene=None, visual_dna=visual_dna, **parsed)
            except Exception:
                pass
        return cls(scene=None, visual_dna=visual_dna)


class GlobalWindField:
    """Shared deterministic 3D wind vector field with gusts, height gradient, and building shelter (§7)."""

    def __init__(self, speed=0.35, direction_deg=25.0, gust_strength=0.12, turbulence=0.15, shelter_boxes=(), seed=42):
        self.speed = max(0.0, float(speed))
        self.direction_deg = float(direction_deg)
        self.gust_strength = max(0.0, float(gust_strength))
        self.turbulence = max(0.0, float(turbulence))
        self.shelter_boxes = list(shelter_boxes or ())
        self.seed = int(seed)

    def sample(self, pos=(0.0, 0.0, 1.0), time_sec=0.0):
        x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
        ang = radians(self.direction_deg)
        bx, by = cos(ang), sin(ang)
        # Spatially coherent gust wave propagating along wind direction
        wave = 0.5 + 0.5 * sin((x * bx + y * by) * 0.18 - float(time_sec) * 1.45 + (self.seed % 17))
        height_factor = max(0.25, min(1.45, 0.45 + 0.35 * max(0.0, z) ** 0.5))

        # Architectural shelter dampening inside leeward bounding zones
        shelter = 1.0
        for box in self.shelter_boxes:
            bmin = box.get("min", (0, 0, 0))
            bmax = box.get("max", (0, 0, 0))
            if bmin[0] - 1.5 <= x <= bmax[0] + 1.5 and bmin[1] - 1.5 <= y <= bmax[1] + 1.5 and z <= bmax[2] + 1.0:
                shelter = min(shelter, 0.25)

        mag = (self.speed + self.gust_strength * wave) * height_factor * shelter
        turb_x = self.turbulence * 0.25 * sin(x * 0.9 + time_sec * 2.3)
        turb_y = self.turbulence * 0.25 * cos(y * 0.9 + time_sec * 2.1)
        return Vector((bx * mag + turb_x, by * mag + turb_y, 0.04 * mag))


_EFFECT_DEFAULTS = {
    "smoke": {"color": (0.68, 0.70, 0.74, 0.45), "roughness": 0.92, "emission": 0.0, "alpha": 0.48},
    "fog": {"color": (0.76, 0.80, 0.86, 0.28), "roughness": 0.95, "emission": 0.0, "alpha": 0.28},
    "clouds": {"color": (0.92, 0.94, 0.97, 0.65), "roughness": 0.90, "emission": 0.02, "alpha": 0.65},
    "fire": {"color": (1.0, 0.45, 0.08, 0.92), "roughness": 0.45, "emission": 1.35, "alpha": 0.92},
    "water": {"color": (0.14, 0.40, 0.56, 0.86), "roughness": 0.14, "emission": 0.0, "alpha": 0.86},
    "rain": {"color": (0.78, 0.86, 0.95, 0.45), "roughness": 0.22, "emission": 0.05, "alpha": 0.45},
    "snow": {"color": (0.94, 0.96, 1.0, 0.88), "roughness": 0.72, "emission": 0.04, "alpha": 0.88},
    "dust": {"color": (0.86, 0.78, 0.62, 0.42), "roughness": 0.90, "emission": 0.02, "alpha": 0.42},
    "leaves": {"color": (0.42, 0.52, 0.18, 0.96), "roughness": 0.58, "emission": 0.0, "alpha": 0.96},
    "petals": {"color": (0.94, 0.58, 0.68, 0.95), "roughness": 0.52, "emission": 0.04, "alpha": 0.95},
    "magical_energy": {"color": (0.35, 0.78, 1.0, 0.88), "roughness": 0.28, "emission": 2.4, "alpha": 0.88},
    "light_trails": {"color": (1.0, 0.88, 0.55, 0.85), "roughness": 0.25, "emission": 2.8, "alpha": 0.85},
    "decal": {"color": (0.28, 0.24, 0.19, 0.72), "roughness": 0.86, "emission": 0.0, "alpha": 0.72},
    "emissive_particle": {"color": (1.0, 0.82, 0.42, 0.90), "roughness": 0.35, "emission": 2.0, "alpha": 0.90},
}

_SPRITE_FAMILY_PREFIXES = {
    "fire": ("flame_", "fire_"),
    "smoke": ("smoke_",),
    "dust": ("dirt_",),
    "magical_energy": ("magic_", "twirl_"),
    "emissive_particle": ("spark_", "star_", "flare_", "light_"),
    "light_trails": ("trace_", "slash_", "light_"),
    "decal": ("scorch_", "dirt_"),
}


def discover_particle_sprite_packs(search_roots=None):
    """Discover transparent PNG particle sprite packs (e.g. Kenney Particle Pack) by effect family."""
    roots = list(search_roots or [
        Path(r"C:\Users\trey2\Desktop\Even Roses Die\kenney_particle-pack\PNG (Transparent)"),
        Path(r"C:\Users\trey2\Atelier\assets\particles"),
    ])
    by_family = {fam: [] for fam in _SPRITE_FAMILY_PREFIXES}
    for root in roots:
        p = Path(root)
        if not p.exists():
            continue
        for png in sorted(p.glob("*.png")):
            low = png.name.lower()
            for fam, prefixes in _SPRITE_FAMILY_PREFIXES.items():
                if any(low.startswith(pref) for pref in prefixes):
                    by_family[fam].append(str(png))
                    break
    return {k: v for k, v in by_family.items() if v}


def get_effect_material(family, *, visual_dna=None, color=None, name=None, sprite_path=None):
    """Build or reuse a Visual-DNA-aware Unified Effects Material (§15-16)."""
    fam = family if family in _EFFECT_DEFAULTS else "dust"
    dna = resolve_visual_dna(visual_dna)
    cfg = _EFFECT_DEFAULTS[fam]
    rgba = tuple(color) if color else cfg["color"]
    mat_name = name or f"AtelierFX_{fam}_{dna.style}"
    existing = bpy.data.materials.get(mat_name)
    if existing is not None and not color and not sprite_path:
        return existing

    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    mat["atelier_skip_stylize"] = True
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_effect_family"] = fam
    mat["atelier_visual_dna_style"] = dna.style

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    # Restrain water specular & add painterly noise modulation for stylized anime vs PBR
    rough = cfg["roughness"]
    if dna.style in ("cinematic_anime", "illustrative_toon") and fam == "water":
        rough = max(0.18, rough)
    bsdf.inputs["Roughness"].default_value = rough
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = float(rgba[3] if len(rgba) > 3 else cfg["alpha"])
    if "Emission Color" in bsdf.inputs and cfg["emission"] > 0.0:
        bsdf.inputs["Emission Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = float(cfg["emission"]) * (0.85 if dna.style == "cinematic_anime" else 1.0)
    if fam == "water" and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.42

    if fam in ("water", "smoke", "clouds", "magical_energy"):
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 6.5 if fam == "water" else 3.2
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.18 if fam == "water" else 0.06
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if sprite_path and Path(sprite_path).exists():
        img = bpy.data.images.load(str(sprite_path), check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        if dna.style in ("cinematic_anime", "illustrative_toon") and fam in (
            "fire", "smoke", "magical_energy", "emissive_particle", "light_trails"
        ):
            # Anime cel-stepped color ramp: outer dark/saturated rim -> main hue -> bright core
            bw_col = nt.nodes.new("ShaderNodeRGBToBW")
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.interpolation = "EASE"
            els = ramp.color_ramp.elements
            els[0].position = 0.08
            els[0].color = (rgba[0] * 0.28, rgba[1] * 0.22, rgba[2] * 0.26, 1.0)
            els[1].position = 0.85
            els[1].color = (min(1.0, rgba[0] * 1.15 + 0.18), min(1.0, rgba[1] * 1.15 + 0.12), min(1.0, rgba[2] * 1.15 + 0.12), 1.0)
            mid = ramp.color_ramp.elements.new(0.42)
            mid.color = (rgba[0], rgba[1], rgba[2], 1.0)
            nt.links.new(tex.outputs["Color"], bw_col.inputs["Color"])
            nt.links.new(bw_col.outputs["Val"], ramp.inputs["Fac"])
            color_out = ramp.outputs["Color"]
            mat["atelier_anime_cel_ramp"] = True
        else:
            mix_col = nt.nodes.new("ShaderNodeMix")
            mix_col.data_type = "RGBA"
            mix_col.blend_type = "MULTIPLY"
            mix_col.inputs["Factor"].default_value = 1.0
            mix_col.inputs[6].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
            nt.links.new(tex.outputs["Color"], mix_col.inputs[7])
            color_out = mix_col.outputs[2]

        nt.links.new(color_out, bsdf.inputs["Base Color"])
        if "Alpha" in bsdf.inputs:
            if cfg["emission"] > 0.0:
                rgb_to_bw = nt.nodes.new("ShaderNodeRGBToBW")
                max_alpha = nt.nodes.new("ShaderNodeMath")
                max_alpha.operation = "MAXIMUM"
                nt.links.new(tex.outputs["Color"], rgb_to_bw.inputs["Color"])
                nt.links.new(tex.outputs["Alpha"], max_alpha.inputs[0])
                nt.links.new(rgb_to_bw.outputs["Val"], max_alpha.inputs[1])
                nt.links.new(max_alpha.outputs["Value"], bsdf.inputs["Alpha"])
            else:
                nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if "Emission Color" in bsdf.inputs and cfg["emission"] > 0.0:
            nt.links.new(color_out, bsdf.inputs["Emission Color"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        mat["atelier_sprite_path"] = str(sprite_path)

    return mat


class EffectsVault:
    """Reusable Effects Vault indexing deterministic effect presets across productions (§17)."""

    def __init__(self, vault_dir=None):
        self.root = Path(vault_dir or "build/effects-vault").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "effects_vault.json"
        self._items = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.is_file() else {}

    def register(self, eff: EffectDefinition):
        eff.validate()
        rec = {**asdict(eff), "digest": eff.digest()}
        self._items[eff.effect_id] = rec
        self.index_path.write_text(json.dumps(self._items, indent=2) + "\n", encoding="utf-8")
        return rec

    def get(self, effect_id):
        return self._items.get(effect_id)

    def list_by_category(self, category=None):
        return [v for v in self._items.values() if not category or v.get("category") == category]


def select_scene_effects(context, *, visual_dna=None):
    """Intelligent Effects Director choosing context-appropriate effects without random clutter (§4)."""
    dna = resolve_visual_dna(visual_dna)
    loc = str(context.get("location_type", "street")).lower()
    weather = str(context.get("weather", "clear")).lower()
    time_hr = float(context.get("time_of_day_hr", 12.0))
    emotion = str(context.get("emotional_atmosphere", "neutral")).lower()
    quiet_scene = bool(context.get("quiet_dialogue", False)) or emotion in ("intimate", "reflective", "grief")

    selected = []
    if weather in ("rain", "light_rain", "heavy_rain", "thunderstorm"):
        selected.append(EffectDefinition(f"fx_rain_{loc}", "weather", "rain", intensity=0.85 if "heavy" in weather or "thunder" in weather else 0.45, visual_dna_style=dna.style))
    elif weather == "snow":
        selected.append(EffectDefinition(f"fx_snow_{loc}", "weather", "snow", intensity=0.65, visual_dna_style=dna.style))
    elif weather == "fog":
        selected.append(EffectDefinition(f"fx_fog_{loc}", "atmospheric", "fog", intensity=0.55, visual_dna_style=dna.style))

    if quiet_scene:
        # Restrained symbolic polish only; never bury quiet emotional scenes in noisy VFX
        if "forest" in loc or "garden" in loc or "courtyard" in loc:
            selected.append(EffectDefinition("fx_symbolic_petal", "symbolic", "petals", intensity=0.22, scale=0.8, visual_dna_style=dna.style))
        elif "palace" in loc or "interior" in loc:
            selected.append(EffectDefinition("fx_candle_flame", "material", "fire", intensity=0.35, scale=0.6, visual_dna_style=dna.style))
        return selected

    if "market" in loc or "town" in loc or "street" in loc:
        selected.append(EffectDefinition("fx_market_dust", "environmental", "dust", intensity=0.35, visual_dna_style=dna.style))
        if time_hr >= 18.0 or time_hr <= 6.5:
            selected.append(EffectDefinition("fx_lantern_fire", "environmental", "fire", intensity=0.60, visual_dna_style=dna.style))
        else:
            selected.append(EffectDefinition("fx_drifting_leaves", "environmental", "leaves", intensity=0.30, visual_dna_style=dna.style))
    elif "forest" in loc:
        selected.append(EffectDefinition("fx_forest_leaves", "environmental", "leaves", intensity=0.45, visual_dna_style=dna.style))
        selected.append(EffectDefinition("fx_forest_motes", "atmospheric", "dust", intensity=0.35, visual_dna_style=dna.style))
        if time_hr < 9.5:
            selected.append(EffectDefinition("fx_morning_mist", "atmospheric", "fog", intensity=0.40, visual_dna_style=dna.style))
    elif "palace" in loc or "interior" in loc:
        selected.append(EffectDefinition("fx_interior_candle", "environmental", "fire", intensity=0.50, visual_dna_style=dna.style))
        selected.append(EffectDefinition("fx_interior_motes", "atmospheric", "dust", intensity=0.22, visual_dna_style=dna.style))
    return selected


class EffectsForge:
    """Master visual effects builder integrating particles, water, fire/smoke, wind, decals, and anime FX."""

    def __init__(self, scene=None, visual_dna=None, vault=None):
        self.scene = scene or bpy.context.scene
        self.dna = resolve_visual_dna(visual_dna)
        self.vault = vault or EffectsVault()

    def _ensure_fx_col(self):
        col = bpy.data.collections.get("Atelier EffectsForge")
        if col is None:
            col = bpy.data.collections.new("Atelier EffectsForge")
            self.scene.collection.children.link(col)
        return col

    def build_animated_water_surface(
        self,
        name="WaterSurface",
        *,
        location=(0.0, 0.0, 0.0),
        size=(6.0, 6.0),
        kind="lake",
        wind_field=None,
        quality="cinematic_preview",
        frame_count=24,
        fps=12,
    ):
        """Construct animated 3D water surface (lake, river, fountain, puddle) with wind ripple keyframes (§9)."""
        q_cfg = EFFECT_QUALITY_PROFILES.get(quality, EFFECT_QUALITY_PROFILES["cinematic_preview"])
        sub = q_cfg["water_subdiv"]
        col = self._ensure_fx_col()

        bm = bmesh.new()
        if kind == "fountain":
            bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=True, segments=max(16, sub), radius=max(0.4, size[0] * 0.5))
            # Fountain central water jet column
            bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.14, radius2=0.05, depth=1.35, matrix=Matrix.Translation((0, 0, 0.68)))
        else:
            bmesh.ops.create_grid(bm, x_segments=sub, y_segments=sub, size=0.5)
            for v in bm.verts:
                v.co.x *= float(size[0])
                v.co.y *= float(size[1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()

        mat = get_effect_material("water", visual_dna=self.dna, name=f"FX_Water_{kind}_{self.dna.style}")
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        obj.location = Vector(location)
        obj["atelier_fx_type"] = "water"
        obj["atelier_water_kind"] = kind

        # Animate surface wave displacement or node mapping cleanly across timeline
        wind_mag = wind_field.sample(location, 0.0).length if wind_field else 0.35
        if frame_count > 1:
            for fr in (1, max(2, frame_count // 2), frame_count):
                obj.location.z = float(location[2]) + 0.015 * min(1.5, wind_mag) * sin(fr * 0.35)
                obj.keyframe_insert("location", index=2, frame=fr)
            obj.location.z = float(location[2])
        return obj

    def build_fire_or_smoke_effect(
        self,
        eff_def: EffectDefinition,
        *,
        wind_field=None,
        frame_count=24,
        fps=12,
        add_light=True,
    ):
        """Construct flickering campfire/candle/lantern or wind-drifted volumetric smoke plume (§10)."""
        eff_def.validate()
        col = self._ensure_fx_col()
        rng = Random(eff_def.seed)
        is_fire = eff_def.family == "fire"
        mat = get_effect_material(eff_def.family, visual_dna=self.dna, color=eff_def.color_rgba)

        bm = bmesh.new()
        puffs = 4 if is_fire else 6
        wvec = wind_field.sample(eff_def.source_location, 0.0) if wind_field else Vector((0.35, 0.12, 0.0))
        for i in range(puffs):
            t = i / max(1, puffs - 1)
            rad = eff_def.scale * (0.28 * (1.0 - t * 0.55) if is_fire else 0.25 + t * 0.45)
            z_off = t * (0.85 if is_fire else 2.6) * eff_def.scale
            drift_x = wvec.x * (t ** 1.4) * (0.35 if is_fire else 1.8)
            drift_y = wvec.y * (t ** 1.4) * (0.35 if is_fire else 1.8)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad, matrix=Matrix.Translation((drift_x, drift_y, z_off)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(eff_def.effect_id)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(eff_def.effect_id, mesh)
        col.objects.link(obj)
        obj.location = Vector(eff_def.source_location)
        obj["atelier_fx_id"] = eff_def.effect_id
        obj["atelier_fx_type"] = eff_def.family

        if frame_count > 1:
            for fr in range(1, frame_count + 1, max(1, fps // 4)):
                s_jit = 1.0 + 0.14 * eff_def.intensity * sin(fr * 0.8 + rng.uniform(0.0, 3.0))
                obj.scale = (s_jit, s_jit, 1.0 + 0.22 * eff_def.intensity * cos(fr * 0.6))
                obj.keyframe_insert("scale", frame=fr)
            obj.scale = (1.0, 1.0, 1.0)

        light_obj = None
        if is_fire and add_light:
            ldata = bpy.data.lights.new(f"{eff_def.effect_id}_Light", "POINT")
            ldata.color = (1.0, 0.62, 0.26)
            ldata.energy = 38.0 * eff_def.intensity * eff_def.scale
            ldata.shadow_soft_size = 0.22 * eff_def.scale
            light_obj = bpy.data.objects.new(f"{eff_def.effect_id}_Light", ldata)
            col.objects.link(light_obj)
            light_obj.location = Vector(eff_def.source_location) + Vector((0, 0, 0.35 * eff_def.scale))
            if frame_count > 1:
                for fr in range(1, frame_count + 1, max(1, fps // 4)):
                    ldata.energy = (34.0 + 12.0 * sin(fr * 1.1)) * eff_def.intensity * eff_def.scale
                    ldata.keyframe_insert("energy", frame=fr)

        self.vault.register(eff_def)
        return {"object": obj, "light": light_obj, "definition": asdict(eff_def)}

    def spawn_particle_emitter(
        self,
        eff_def: EffectDefinition,
        *,
        emitter_shape="volume",
        extent=(8.0, 8.0, 4.0),
        wind_field=None,
        quality="cinematic_preview",
        frame_count=24,
        fps=12,
    ):
        """Spawn deterministic seeded particle/debris field (leaves, petals, rain, snow, dust, energy) (§5, §13, §14)."""
        eff_def.validate()
        q_cfg = EFFECT_QUALITY_PROFILES.get(quality, EFFECT_QUALITY_PROFILES["cinematic_preview"])
        rng = Random(eff_def.seed)
        col = self._ensure_fx_col()

        base_count = int(max(1, round(32 * eff_def.intensity * q_cfg["particle_scale"])))
        if eff_def.category == "symbolic" and eff_def.intensity < 0.3:
            # Symbolic storytelling moments stay clean & understated (e.g., 1-4 falling petals)
            base_count = max(1, min(4, int(round(eff_def.intensity * 10))))

        mat = get_effect_material(eff_def.family, visual_dna=self.dna, color=eff_def.color_rgba)
        bm = bmesh.new()
        for idx in range(base_count):
            px = rng.uniform(-extent[0] * 0.5, extent[0] * 0.5)
            py = rng.uniform(-extent[1] * 0.5, extent[1] * 0.5)
            pz = rng.uniform(0.15, extent[2])
            if eff_def.family in ("petals", "leaves"):
                s = 0.065 * eff_def.scale * rng.uniform(0.7, 1.25)
                rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))).to_matrix().to_4x4()
                xform = Matrix.Translation((px, py, pz)) @ rot
                # Organic curved rose-petal / leaf silhouette (no flat square quads)
                local_pts = [
                    (0.0, -s * 0.95, s * 0.08),
                    (-s * 0.62, -s * 0.15, s * 0.18),
                    (s * 0.62, -s * 0.15, s * 0.18),
                    (-s * 0.54, s * 0.55, s * 0.05),
                    (s * 0.54, s * 0.55, s * 0.05),
                    (0.0, s * 1.05, -s * 0.14),
                ]
                p_verts = [bm.verts.new(xform @ Vector(pt)) for pt in local_pts]
                bm.faces.new((p_verts[0], p_verts[2], p_verts[1]))
                bm.faces.new((p_verts[1], p_verts[2], p_verts[4], p_verts[3]))
                bm.faces.new((p_verts[3], p_verts[4], p_verts[5]))
            elif eff_def.family == "rain":
                bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=0.008, radius2=0.004, depth=0.38 * eff_def.scale, matrix=Matrix.Translation((px, py, pz)))
            else:
                rad = (0.035 if eff_def.family in ("dust", "snow") else 0.06) * eff_def.scale
                bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad, matrix=Matrix.Translation((px, py, pz)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(eff_def.effect_id)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(eff_def.effect_id, mesh)
        col.objects.link(obj)
        obj.location = Vector(eff_def.source_location)
        obj["atelier_fx_id"] = eff_def.effect_id
        obj["atelier_fx_type"] = eff_def.family
        obj["atelier_fx_count"] = base_count

        # Animate trajectory driven by shared GlobalWindField & gravity
        wvec = wind_field.sample(eff_def.source_location, 0.0) if wind_field else Vector((0.35, 0.1, 0.0))
        if frame_count > 1:
            fall_z = -0.35 if eff_def.family in ("petals", "leaves", "snow") else (-2.2 if eff_def.family == "rain" else 0.15)
            for fr in (1, frame_count):
                dt = (fr - 1) / float(max(1, fps))
                obj.location = Vector(eff_def.source_location) + Vector((wvec.x * dt * 0.85, wvec.y * dt * 0.85, fall_z * dt))
                obj.keyframe_insert("location", frame=fr)
            obj.location = Vector(eff_def.source_location)

        self.vault.register(eff_def)
        return {"object": obj, "particle_count": base_count, "definition": asdict(eff_def)}

    def trigger_surface_interaction(self, surface_class, location, *, frame=1, seed=101):
        """Spawn material-specific physical interaction burst (footstep dust, water ripple, mud splash) (§11)."""
        surf = str(surface_class or "stone").lower()
        if surf in ("stone", "cobble", "flagstone", "marble", "wood"):
            return {"triggered": False, "reason": f"hard_clean_surface_{surf}", "surface": surf}
        fam = "water" if surf in ("water", "puddle", "mud") else ("snow" if surf == "snow" else "dust")
        eff = EffectDefinition(
            effect_id=f"interact_{surf}_{int(frame)}_{seed}",
            category="interaction",
            family=fam,
            source_location=[float(location[0]), float(location[1]), float(location[2]) + 0.05],
            start_sec=float(frame) / 24.0,
            duration_sec=0.65,
            intensity=0.35,
            scale=0.65,
            visual_dna_style=self.dna.style,
            seed=seed,
        )
        res = self.spawn_particle_emitter(eff, extent=(0.6, 0.6, 0.4), frame_count=1)
        return {"triggered": True, "surface": surf, "family": fam, "effect": res}

    def build_anime_clash_vfx(
        self,
        center=(0.0, 0.0, 1.15),
        *,
        left_color=(0.35, 0.78, 1.0, 1.0),
        right_color=(0.88, 0.22, 0.28, 1.0),
        accent_color=(1.0, 0.84, 0.45, 1.0),
        petal_color=(0.82, 0.14, 0.24, 1.0),
        scale=1.0,
        seed=77,
    ):
        """Build a stylized anime clash burst: 3D slash arcs, shockwave ring, swirling petals/embers, and cel-ramped Kenney sprites."""
        col = self._ensure_fx_col()
        packs = discover_particle_sprite_packs()
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        created = []

        # 1. Dual 3D swept anime slash arcs
        for side_idx, (yaw_sign, col_rgba) in enumerate(((-1, left_color), (1, right_color))):
            curve_data = bpy.data.curves.new(f"AnimeSlashArc_{side_idx}", type="CURVE")
            curve_data.dimensions = "3D"
            curve_data.bevel_depth = 0.032 * scale
            curve_data.bevel_resolution = 2
            spline = curve_data.splines.new("BEZIER")
            spline.bezier_points.add(2)
            pts = [
                (cx + yaw_sign * 1.15 * scale, cy - 0.18 * scale, cz - 0.55 * scale, 0.25),
                (cx + yaw_sign * 0.12 * scale, cy - 0.35 * scale, cz + 0.05 * scale, 1.0),
                (cx - yaw_sign * 0.65 * scale, cy + 0.10 * scale, cz + 0.72 * scale, 0.15),
            ]
            for i, (px, py, pz, rad) in enumerate(pts):
                bp = spline.bezier_points[i]
                bp.co = (px, py, pz)
                bp.radius = rad
                bp.handle_left_type = "AUTO"
                bp.handle_right_type = "AUTO"
            arc_obj = bpy.data.objects.new(f"AnimeSlashArc_{side_idx}", curve_data)
            col.objects.link(arc_obj)
            arc_mat = get_effect_material("light_trails", visual_dna=self.dna, color=col_rgba, name=f"AnimeSlashMat_{side_idx}")
            arc_obj.data.materials.append(arc_mat)
            arc_obj["atelier_fx_id"] = arc_obj.name
            arc_obj["atelier_fx_type"] = "light_trails"
            created.append(arc_obj)

        # 2. Ground shockwave ring (subtle, glowing)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.35 * scale,
            minor_radius=0.022 * scale,
            major_segments=48,
            minor_segments=8,
            location=(cx, cy, 0.02),
        )
        ring = bpy.context.active_object
        ring.name = "AnimeClashShockwave"
        ring.scale = (1.0, 1.0, 0.25)
        ring.data.materials.append(get_effect_material("emissive_particle", visual_dna=self.dna, color=accent_color, name="AnimeShockwaveMat"))
        ring["atelier_fx_id"] = ring.name
        ring["atelier_fx_type"] = "emissive_particle"
        created.append(ring)

        # 3. Swirling petals & ember sparks
        petal_def = EffectDefinition(
            effect_id="anime_clash_petals",
            category="symbolic",
            family="petals",
            source_location=[cx, cy, cz],
            start_sec=0.0,
            duration_sec=2.0,
            intensity=0.85,
            scale=1.1 * scale,
            color_rgba=list(petal_color),
            visual_dna_style=self.dna.style,
            seed=seed,
        )
        created.append(self.spawn_particle_emitter(petal_def, extent=(2.8 * scale, 1.6 * scale, 1.8 * scale), frame_count=1)["object"])

        # 4. Cel-ramped Kenney sprite layers (only if pack is present)
        sprite_specs = [
            ("magical_energy", 0, (cx, cy - 0.06 * scale, cz), 1.85 * scale, accent_color, (90, 0, 0)),
            ("fire", 2, (cx + 0.16 * scale, cy - 0.14 * scale, cz), 1.65 * scale, right_color, (90, 16, 0)),
            ("emissive_particle", 0, (cx, cy - 0.22 * scale, cz), 1.55 * scale, accent_color, (90, -10, 0)),
            ("smoke", 0, (cx - 0.35 * scale, cy + 0.25 * scale, 0.45 * scale), 2.1 * scale, (0.45, 0.48, 0.62, 0.65), (90, 0, 0)),
        ]
        for idx, (fam, sp_idx, loc, sz, sp_col, rot_deg) in enumerate(sprite_specs):
            sp_list = packs.get(fam, [])
            if not sp_list:
                continue
            sp = sp_list[min(sp_idx, len(sp_list) - 1)]
            bpy.ops.mesh.primitive_plane_add(size=sz, location=loc, rotation=[a * pi / 180.0 for a in rot_deg])
            card = bpy.context.active_object
            card.name = f"AnimeClashSprite_{idx}_{fam}"
            card.data.materials.append(get_effect_material(fam, visual_dna=self.dna, color=sp_col, sprite_path=sp, name=f"AnimeClashSpriteMat_{idx}_{fam}"))
            card["atelier_fx_id"] = card.name
            card["atelier_fx_type"] = fam
            created.append(card)

        return {"objects": created, "center": [cx, cy, cz], "visual_dna_style": self.dna.style}

    def _build_eroded_sakuga_sheet_material(self, name, color_rgba, emission_strength=2.2):
        """Hard-edged cel-eroded energy sheet shader (no soft ribbon gradients)."""
        existing = bpy.data.materials.get(name)
        if existing is not None:
            return existing
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat["atelier_skip_stylize"] = True
        mat["atelier_custom_surface_shader"] = True
        mat["atelier_effect_family"] = "sakuga_sheet"
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (color_rgba[0], color_rgba[1], color_rgba[2], 1.0)
        emit.inputs["Strength"].default_value = float(emission_strength)

        tex = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = 5.5
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        ramp.color_ramp.elements[1].position = 0.28
        ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)

        nt.links.new(tex.outputs["Object"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mix_sh.inputs["Fac"])
        nt.links.new(transp.outputs[0], mix_sh.inputs[1])
        nt.links.new(emit.outputs[0], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs[0], out.inputs["Surface"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "CLIP"
        return mat

    def build_non_ribbon_sakuga_clash(
        self,
        center=(0.0, 0.0, 1.15),
        *,
        peak_frame=12,
        step_frames=2,
        duration_frames=10,
        primary_color=(1.0, 0.86, 0.42, 1.0),
        secondary_color=(0.88, 0.22, 0.28, 1.0),
        scale=1.0,
        seed=77,
        emission_budget=10.0,
    ):
        """Non-ribbon sakuga clash: faceted impact shards, eroded cel sheets & stepped-twos animation."""
        col = self._ensure_fx_col()
        rng = Random(seed)
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        created = []

        bm = bmesh.new()
        shard_count = 14
        for idx in range(shard_count):
            theta = (2.0 * pi * idx / shard_count) + rng.uniform(-0.15, 0.15)
            phi = rng.uniform(-0.45, 0.65)
            length = rng.uniform(0.65, 1.45) * scale
            width = rng.uniform(0.035, 0.085) * scale
            dir_v = Vector((cos(theta) * cos(phi), sin(theta) * cos(phi), sin(phi))).normalized()
            side_v = dir_v.cross(Vector((0.0, 0.0, 1.0)))
            if side_v.length < 1e-4:
                side_v = Vector((1.0, 0.0, 0.0))
            side_v.normalize()
            up_v = dir_v.cross(side_v).normalized()
            base_dist = 0.18 * scale
            p0 = dir_v * base_dist
            p1 = dir_v * (base_dist + length * 0.35) + side_v * width
            p2 = dir_v * (base_dist + length * 0.35) - side_v * width
            p3 = dir_v * (base_dist + length * 0.35) + up_v * (width * 0.6)
            tip = dir_v * (base_dist + length)
            v0, v1, v2, v3, v4 = [bm.verts.new(p) for p in (p0, p1, p2, p3, tip)]
            for tri in ((v0, v1, v3), (v0, v3, v2), (v1, v4, v3), (v3, v4, v2), (v0, v2, v1), (v2, v4, v1)):
                bm.faces.new(tri)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        shard_mesh = bpy.data.meshes.new("SakugaImpactShards")
        bm.to_mesh(shard_mesh)
        bm.free()

        shard_mat = self._build_eroded_sakuga_sheet_material(
            "AtelierSakugaShardMat", primary_color, emission_strength=min(3.5, emission_budget * 0.35)
        )
        shard_mesh.materials.append(shard_mat)
        shard_obj = bpy.data.objects.new("SakugaImpactShards", shard_mesh)
        col.objects.link(shard_obj)
        shard_obj.location = Vector((cx, cy, cz))
        shard_obj["atelier_fx_id"] = "SakugaImpactShards"
        shard_obj["atelier_fx_type"] = "sakuga_shards"
        created.append(shard_obj)

        for idx, (rot_deg, col_rgba) in enumerate((((90, 0, 12), primary_color), ((90, 0, -34), secondary_color))):
            bpy.ops.mesh.primitive_plane_add(
                size=2.1 * scale,
                location=(cx, cy, cz),
                rotation=[radians(a) for a in rot_deg],
            )
            sheet = bpy.context.active_object
            sheet.name = f"SakugaErodedSheet_{idx}"
            sheet_mat = self._build_eroded_sakuga_sheet_material(
                f"AtelierSakugaSheetMat_{idx}", col_rgba, emission_strength=min(3.0, emission_budget * 0.3)
            )
            sheet.data.materials.append(sheet_mat)
            sheet["atelier_fx_id"] = sheet.name
            sheet["atelier_fx_type"] = "sakuga_sheet"
            created.append(sheet)

        start_f = max(1, int(peak_frame) - 1)
        end_f = start_f + max(2, int(duration_frames))
        step = max(1, int(step_frames))
        for obj in created:
            obj.hide_render = True
            obj.keyframe_insert("hide_render", frame=max(1, start_f - 1))
            for fr in range(start_f, end_f + 1, step):
                prog = (fr - start_f) / max(1, end_f - start_f)
                s = 0.55 + 0.85 * prog
                obj.hide_render = False
                obj.scale = (s, s, s)
                obj.keyframe_insert("hide_render", frame=fr)
                obj.keyframe_insert("scale", frame=fr)
            obj.hide_render = True
            obj.keyframe_insert("hide_render", frame=end_f + 1)
            if obj.animation_data and obj.animation_data.action:
                for fc in obj.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"

        budget_report = enforce_emission_budget(self.scene, max_total_emission=emission_budget)
        return {"objects": created, "peak_frame": peak_frame, "step_frames": step, "emission_budget": budget_report}




    def build_ground_pound_sakuga_vfx(
        self,
        center=(0.0, 0.0, 0.0),
        *,
        crater_radius=4.0,
        peak_frame=36,
        step_frames=2,
        duration_frames=14,
        primary_color=(1.0, 0.82, 0.35, 1.0),
        secondary_color=(0.92, 0.28, 0.18, 1.0),
        seed=91,
        emission_budget=10.0,
    ):
        """Ground-pound sakuga VFX: radial shockwave ring, Voronoi energy bursts & stepped-twos debris shards."""
        col = self._ensure_fx_col()
        rng = Random(seed)
        cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
        created = []
        start_f = max(1, int(peak_frame) - 1)
        end_f = start_f + max(2, int(duration_frames))
        step = max(1, int(step_frames))

        def _set_constant_fcurves(obj):
            anim = getattr(obj, "animation_data", None)
            action = getattr(anim, "action", None) if anim else None
            if action:
                for fc in getattr(action, "fcurves", []):
                    for kp in getattr(fc, "keyframe_points", []):
                        kp.interpolation = "CONSTANT"

        # 1. Radial ground-pound shockwave ring (bmesh annular ring)
        bm_ring = bmesh.new()
        segs = 20
        r_in = max(0.35, float(crater_radius) * 0.42)
        r_out = max(r_in + 0.35, float(crater_radius) * 0.95)
        inner_v, outer_v = [], []
        for i in range(segs):
            ang = 2.0 * pi * i / segs
            ca, sa = cos(ang), sin(ang)
            inner_v.append(bm_ring.verts.new((ca * r_in, sa * r_in, 0.02)))
            outer_v.append(bm_ring.verts.new((ca * r_out, sa * r_out, 0.12 + 0.06 * (i % 2))))
        for i in range(segs):
            j = (i + 1) % segs
            bm_ring.faces.new((inner_v[i], outer_v[i], outer_v[j], inner_v[j]))
        bmesh.ops.recalc_face_normals(bm_ring, faces=bm_ring.faces)
        ring_mesh = bpy.data.meshes.new("SakugaShockwaveRing_Mesh")
        bm_ring.to_mesh(ring_mesh)
        bm_ring.free()
        ring_mat = self._build_eroded_sakuga_sheet_material(
            "AtelierSakugaShockwaveMat", primary_color, emission_strength=min(3.5, emission_budget * 0.35)
        )
        ring_mesh.materials.append(ring_mat)
        ring_obj = bpy.data.objects.new("SakugaShockwaveRing", ring_mesh)
        col.objects.link(ring_obj)
        ring_obj.location = Vector((cx, cy, cz + 0.05))
        ring_obj["atelier_fx_id"] = "SakugaShockwaveRing"
        ring_obj["atelier_fx_type"] = "sakuga_ground_pound"
        ring_obj["atelier_cryptomatte_group"] = "sakuga_vfx"
        ring_obj["atelier_bloom_isolate"] = True
        ring_obj.pass_index = 4
        created.append(ring_obj)

        # 2. Voronoi-eroded energy burst sheets (built via bmesh)
        for idx, (yaw_deg, col_rgba) in enumerate(((15.0, primary_color), (-52.0, secondary_color))):
            bm_sh = bmesh.new()
            hw = max(0.8, float(crater_radius) * 0.45)
            hh = max(0.9, float(crater_radius) * 0.55)
            ya = radians(yaw_deg)
            dx, dy = cos(ya) * hw, sin(ya) * hw
            v0 = bm_sh.verts.new((-dx, -dy, 0.0))
            v1 = bm_sh.verts.new((dx, dy, 0.0))
            v2 = bm_sh.verts.new((dx, dy, hh))
            v3 = bm_sh.verts.new((-dx, -dy, hh))
            bm_sh.faces.new((v0, v1, v2, v3))
            bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
            sh_mesh = bpy.data.meshes.new(f"SakugaEnergyBurst_{idx}_Mesh")
            bm_sh.to_mesh(sh_mesh)
            bm_sh.free()
            sh_mat = self._build_eroded_sakuga_sheet_material(
                f"AtelierSakugaBurstMat_{idx}", col_rgba, emission_strength=min(3.0, emission_budget * 0.30)
            )
            sh_mesh.materials.append(sh_mat)
            sh_obj = bpy.data.objects.new(f"SakugaEnergyBurst_{idx}", sh_mesh)
            col.objects.link(sh_obj)
            sh_obj.location = Vector((cx, cy, cz))
            sh_obj["atelier_fx_id"] = sh_obj.name
            sh_obj["atelier_fx_type"] = "sakuga_ground_pound"
            sh_obj["atelier_cryptomatte_group"] = "sakuga_vfx"
            sh_obj["atelier_bloom_isolate"] = True
            sh_obj.pass_index = 4
            created.append(sh_obj)

        for obj in created:
            obj.hide_render = True
            obj.keyframe_insert("hide_render", frame=max(1, start_f - 1))
            for fr in range(start_f, end_f + 1, step):
                prog = (fr - start_f) / max(1, end_f - start_f)
                s = 0.4 + 1.45 * prog
                obj.hide_render = False
                obj.scale = (s, s, 0.65 + 0.7 * prog)
                obj.keyframe_insert("hide_render", frame=fr)
                obj.keyframe_insert("scale", frame=fr)
            obj.hide_render = True
            obj.keyframe_insert("hide_render", frame=end_f + 1)
            _set_constant_fcurves(obj)

        # 3. Flying low-poly rock/debris shard clusters timed to peak_frame on stepped-twos
        debris_mat = bpy.data.materials.get("AtelierSakugaDebrisMat")
        if debris_mat is None:
            debris_mat = bpy.data.materials.new("AtelierSakugaDebrisMat")
            debris_mat.use_nodes = True
            debris_mat["atelier_effect_family"] = "sakuga_debris"

        shard_count = 8
        for idx in range(shard_count):
            bm_deb = bmesh.new()
            sz = rng.uniform(0.14, 0.34)
            p0 = bm_deb.verts.new((sz, 0.0, 0.0))
            p1 = bm_deb.verts.new((-sz * 0.6, sz * 0.8, 0.0))
            p2 = bm_deb.verts.new((-sz * 0.6, -sz * 0.8, 0.0))
            p3 = bm_deb.verts.new((0.0, 0.0, sz * 1.4))
            for tri in ((p0, p1, p3), (p1, p2, p3), (p2, p0, p3), (p0, p2, p1)):
                bm_deb.faces.new(tri)
            bmesh.ops.recalc_face_normals(bm_deb, faces=bm_deb.faces)
            deb_mesh = bpy.data.meshes.new(f"SakugaDebrisShard_{idx}_Mesh")
            bm_deb.to_mesh(deb_mesh)
            bm_deb.free()
            deb_mesh.materials.append(debris_mat)

            deb_obj = bpy.data.objects.new(f"SakugaDebrisShard_{idx}", deb_mesh)
            col.objects.link(deb_obj)
            deb_obj["atelier_fx_id"] = deb_obj.name
            deb_obj["atelier_fx_type"] = "sakuga_debris"
            deb_obj["atelier_cryptomatte_group"] = "sakuga_debris"
            deb_obj.pass_index = 4

            ang = (2.0 * pi * idx / shard_count) + rng.uniform(-0.2, 0.2)
            launch_r = rng.uniform(0.35, 0.7) * crater_radius
            flight_r = launch_r + rng.uniform(1.2, 2.8)
            apex_z = rng.uniform(1.4, 3.2)
            spin_rate = rng.uniform(2.5, 5.5)

            deb_obj.hide_render = True
            deb_obj.keyframe_insert("hide_render", frame=max(1, start_f - 1))
            for fr in range(start_f, end_f + 1, step):
                prog = (fr - start_f) / max(1, end_f - start_f)
                rad = launch_r + (flight_r - launch_r) * prog
                z_arc = cz + 4.0 * apex_z * prog * (1.0 - prog)
                deb_obj.hide_render = False
                deb_obj.location = Vector((cx + cos(ang) * rad, cy + sin(ang) * rad, max(cz, z_arc)))
                deb_obj.rotation_euler = (prog * spin_rate, prog * spin_rate * 0.7, ang)
                deb_obj.keyframe_insert("hide_render", frame=fr)
                deb_obj.keyframe_insert("location", frame=fr)
                deb_obj.keyframe_insert("rotation_euler", frame=fr)
            deb_obj.hide_render = True
            deb_obj.keyframe_insert("hide_render", frame=end_f + 1)
            _set_constant_fcurves(deb_obj)
            created.append(deb_obj)

        budget_report = enforce_emission_budget(self.scene, max_total_emission=emission_budget)
        return {"objects": created, "peak_frame": peak_frame, "step_frames": step, "emission_budget": budget_report}


def inspect_effects_stage(scene=None, *, quiet_scene=False):
    """Evaluate active Effects Forge objects for floating emitters, missing mats, or quiet-scene over-clutter (§38)."""
    scene = scene or bpy.context.scene
    col = bpy.data.collections.get("Atelier EffectsForge")
    fx_objs = list(col.objects) if col else [o for o in scene.objects if o.get("atelier_fx_id") or o.get("atelier_fx_type")]

    defects = []
    warnings = []
    total_particles = 0
    for obj in fx_objs:
        if obj.type != "MESH":
            continue
        if not obj.data.materials or any(m is None for m in obj.data.materials):
            defects.append({"check": "missing_effect_material", "object": obj.name})
        cnt = int(obj.get("atelier_fx_count", 0))
        total_particles += cnt
        if obj.location.z > 40.0 or obj.location.z < -20.0:
            defects.append({"check": "floating_or_out_of_bounds_emitter", "object": obj.name, "z": round(obj.location.z, 2)})

    if quiet_scene and total_particles > 18:
        defects.append({"check": "excessive_effects_in_quiet_scene", "particle_count": total_particles})

    return {
        "passed": len(defects) == 0,
        "effect_objects": len(fx_objs),
        "total_particles": total_particles,
        "blocking_defects": defects,
        "warnings": warnings,
    }


def repair_effects_stage(scene=None, *, visual_dna=None, quiet_scene=False):
    """Targeted repair for Effects Forge defects within bounded scope (§40)."""
    scene = scene or bpy.context.scene
    dna = resolve_visual_dna(visual_dna)
    rep = inspect_effects_stage(scene, quiet_scene=quiet_scene)
    repairs = []
    for d in rep["blocking_defects"]:
        if d["check"] == "missing_effect_material":
            obj = scene.objects.get(d["object"])
            if obj and obj.type == "MESH":
                fam = obj.get("atelier_fx_type", "dust")
                obj.data.materials.clear()
                obj.data.materials.append(get_effect_material(fam, visual_dna=dna))
                repairs.append(f"Assigned {fam} material to {obj.name}")
        elif d["check"] == "floating_or_out_of_bounds_emitter":
            obj = scene.objects.get(d["object"])
            if obj:
                obj.location.z = 0.2
                repairs.append(f"Grounded out-of-bounds emitter {obj.name}")
        elif d["check"] == "excessive_effects_in_quiet_scene":
            col = bpy.data.collections.get("Atelier EffectsForge")
            if col:
                for obj in list(col.objects):
                    if int(obj.get("atelier_fx_count", 0)) > 8:
                        bpy.data.objects.remove(obj, do_unlink=True)
                        repairs.append(f"Removed distracting particle burst {obj.name} from quiet scene")
    after = inspect_effects_stage(scene, quiet_scene=quiet_scene)
    return {"repaired": after["passed"], "repairs": repairs, "report": after}


def enforce_emission_budget(scene=None, *, max_total_emission=12.0, per_material_cap=4.5):
    """Clamp active Effects Forge emission strengths so stacked VFX stay within budget."""
    scene = scene or bpy.context.scene
    col = bpy.data.collections.get("Atelier EffectsForge")
    fx_objs = list(col.objects) if col else [o for o in scene.objects if o.get("atelier_fx_id")]
    fx_mats = []
    seen = set()
    for obj in fx_objs:
        if obj.type != "MESH" or obj.hide_render:
            continue
        for mat in obj.data.materials:
            if mat and mat.name not in seen and mat.use_nodes and mat.node_tree:
                seen.add(mat.name)
                fx_mats.append(mat)

    entries = []
    total = 0.0
    for mat in fx_mats:
        for node in mat.node_tree.nodes:
            sock = None
            if node.type == "BSDF_PRINCIPLED" and "Emission Strength" in node.inputs:
                sock = node.inputs["Emission Strength"]
            elif node.type == "EMISSION" and "Strength" in node.inputs:
                sock = node.inputs["Strength"]
            if sock is not None and not sock.is_linked:
                val = min(float(per_material_cap), max(0.0, float(sock.default_value)))
                sock.default_value = val
                entries.append((mat.name, sock, val))
                total += val

    scale_factor = 1.0
    final_total = total
    if total > max_total_emission and total > 1e-6:
        scale_factor = float(max_total_emission) / total
        final_total = 0.0
        for _, sock, val in entries:
            clamped = round(val * scale_factor, 4)
            sock.default_value = clamped
            final_total += clamped

    return {
        "materials_checked": len(entries),
        "raw_total_emission": round(total, 4),
        "final_total_emission": round(final_total, 4),
        "max_total_emission": float(max_total_emission),
        "scale_factor": round(scale_factor, 4),
    }
