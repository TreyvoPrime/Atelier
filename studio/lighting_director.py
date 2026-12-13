"""Character- and model-aware Lighting Director workspace for Blender 4.5+."""
from copy import deepcopy
import json
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

from studio.art_direction import resolve_profile


LIGHTING_MODES = {
    "exterior_daylight": {
        "interior": False,
        "sky_color": (0.42, 0.62, 0.90),
        "sky_strength": 0.65,
        "key_type": "SUN",
        "key_color": (1.0, 0.96, 0.90),
        "key_energy": 3.4,
        "key_angle_deg": 2.5,
        "fill_energy": 1.1,
        "fill_color": (0.68, 0.80, 1.0),
        "rim_energy": 1.8,
        "rim_color": (1.0, 0.97, 0.90),
        "azimuth_deg": 40.0,
        "elevation_deg": 42.0,
        "exposure": 0.1,
    },
    "exterior_golden_hour": {
        "interior": False,
        "sky_color": (0.58, 0.50, 0.66),
        "sky_strength": 0.45,
        "key_type": "SUN",
        "key_color": (1.0, 0.72, 0.45),
        "key_energy": 4.0,
        "key_angle_deg": 3.5,
        "fill_energy": 0.9,
        "fill_color": (0.56, 0.64, 0.88),
        "rim_energy": 2.4,
        "rim_color": (1.0, 0.78, 0.52),
        "azimuth_deg": 58.0,
        "elevation_deg": 18.0,
        "exposure": 0.15,
    },
    "exterior_overcast": {
        "interior": False,
        "sky_color": (0.56, 0.60, 0.66),
        "sky_strength": 0.75,
        "key_type": "SUN",
        "key_color": (0.92, 0.95, 1.0),
        "key_energy": 1.9,
        "key_angle_deg": 14.0,
        "fill_energy": 1.2,
        "fill_color": (0.76, 0.80, 0.86),
        "rim_energy": 1.1,
        "rim_color": (0.95, 0.97, 1.0),
        "azimuth_deg": 28.0,
        "elevation_deg": 52.0,
        "exposure": 0.0,
    },
    "exterior_moonlit": {
        "interior": False,
        "sky_color": (0.06, 0.09, 0.18),
        "sky_strength": 0.28,
        "key_type": "SUN",
        "key_color": (0.58, 0.72, 1.0),
        "key_energy": 1.7,
        "key_angle_deg": 2.2,
        "fill_energy": 0.45,
        "fill_color": (0.28, 0.36, 0.58),
        "rim_energy": 2.1,
        "rim_color": (0.72, 0.84, 1.0),
        "azimuth_deg": -50.0,
        "elevation_deg": 32.0,
        "exposure": -0.2,
    },
    "interior_practical": {
        "interior": True,
        "sky_color": (0.08, 0.10, 0.16),
        "sky_strength": 0.15,
        "key_type": "AREA",
        "key_color": (1.0, 0.76, 0.50),
        "key_energy": 120.0,
        "key_angle_deg": 6.0,
        "fill_energy": 35.0,
        "fill_color": (0.52, 0.66, 0.92),
        "rim_energy": 85.0,
        "rim_color": (0.72, 0.82, 1.0),
        "azimuth_deg": 42.0,
        "elevation_deg": 28.0,
        "exposure": 0.1,
    },
    "studio_subject": {
        "interior": False,
        "sky_color": (0.16, 0.18, 0.24),
        "sky_strength": 0.32,
        "key_type": "AREA",
        "key_color": (1.0, 0.96, 0.92),
        "key_energy": 160.0,
        "key_angle_deg": 4.0,
        "fill_energy": 48.0,
        "fill_color": (0.62, 0.74, 0.95),
        "rim_energy": 110.0,
        "rim_color": (0.94, 0.97, 1.0),
        "azimuth_deg": 44.0,
        "elevation_deg": 34.0,
        "exposure": 0.0,
    },
}


def _world_bounds(objects):
    pts = [obj.matrix_world @ Vector(corner) for obj in objects if obj.type == "MESH" for corner in obj.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((2, 2, 2))
    mins = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    maxs = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (mins + maxs) * 0.5, maxs - mins


def analyze_scene_subjects(scene, camera=None):
    """Analyze geometry, materials, human/non-humanoid subjects, practicals, and camera framing."""
    camera = camera or scene.camera
    cam_pos = camera.matrix_world.translation.copy() if camera else Vector((0, -8, 2))
    cam_fwd = (camera.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized() if camera else Vector((0, 1, 0))

    subjects = []
    practicals = []

    # 1. Characters / Armatures
    for obj in scene.objects:
        if obj.type == "ARMATURE":
            meshes = [c for c in scene.objects if c.type == "MESH" and c.find_armature() == obj]
            center, size = _world_bounds(meshes or [obj])
            mats = {m for m_obj in meshes for m in m_obj.data.materials if m}
            has_hair = any("hair" in m.name.lower() or m.get("atelier_material_class") == "hair" for m in mats)
            has_face = any("face" in m.name.lower() or "eye" in m.name.lower() for m in mats)
            subjects.append({
                "name": obj.name,
                "kind": "humanoid_character",
                "center": [round(v, 3) for v in center],
                "size": [round(v, 3) for v in size],
                "has_hair": has_hair,
                "has_face": has_face,
                "reflective_materials": sum(1 for m in mats if m.get("atelier_material_class") in ("metal", "glass", "hair")),
            })

    # 2. Explicit non-humanoid subjects or standalone hero meshes
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        mats = [m for m in obj.data.materials if m]
        is_emissive = any(m.get("atelier_material_class") == "emissive" for m in mats)
        if is_emissive or obj.get("atelier_practical"):
            center, size = _world_bounds([obj])
            col = (1.0, 0.72, 0.38)
            for m in mats:
                if m.get("atelier_material_class") == "emissive":
                    c = m.get("atelier_orig_color", m.diffuse_color)
                    col = (float(c[0]), float(c[1]), float(c[2]))
                    break
            practicals.append({
                "name": obj.name,
                "position": [round(v, 3) for v in center],
                "size": round(max(size), 3),
                "color": col,
            })
        if obj.get("atelier_subject"):
            center, size = _world_bounds([obj])
            subjects.append({
                "name": obj.name,
                "kind": str(obj.get("atelier_subject_kind", "non_humanoid")),
                "center": [round(v, 3) for v in center],
                "size": [round(v, 3) for v in size],
                "has_hair": False,
                "has_face": False,
                "reflective_materials": sum(1 for m in mats if m.get("atelier_material_class") in ("metal", "glass", "water")),
            })

    # Fallback: overall hero bounds if no tagged subjects
    if not subjects:
        hero_meshes = [
            o for o in scene.objects
            if o.type == "MESH" and not o.hide_render and "ground" not in o.name.lower() and "meadow" not in o.name.lower()
        ]
        center, size = _world_bounds(hero_meshes)
        subjects.append({
            "name": "SceneFocus",
            "kind": "environment_or_prop",
            "center": [round(v, 3) for v in center],
            "size": [round(v, 3) for v in size],
            "has_hair": False,
            "has_face": False,
            "reflective_materials": 0,
        })

    primary = subjects[0]
    target = Vector(primary["center"])
    to_cam = (cam_pos - target)
    if to_cam.length < 0.01:
        to_cam = -cam_fwd
    to_cam.z = 0
    to_cam.normalize()

    return {
        "subjects": subjects,
        "primary_subject": primary,
        "practicals": practicals,
        "camera_position": [round(v, 3) for v in cam_pos],
        "camera_to_subject_dir": [round(v, 3) for v in to_cam],
        "recommendations": {
            "needs_face_catchlight": any(s["has_face"] for s in subjects),
            "needs_hair_rim": any(s["has_hair"] for s in subjects),
            "needs_specular_accent": any(s["reflective_materials"] > 0 for s in subjects),
            "has_practicals": len(practicals) > 0,
        },
    }


def _direction_vector(base_dir, azimuth_deg, elevation_deg):
    """Build a unit vector rotated from base_dir by azimuth around Z and tilted by elevation."""
    az = radians(azimuth_deg)
    el = radians(elevation_deg)
    bx, by = base_dir.x, base_dir.y
    rx = bx * cos(az) - by * sin(az)
    ry = bx * sin(az) + by * cos(az)
    horiz = Vector((rx, ry, 0.0)).normalized()
    return (horiz * cos(el) + Vector((0.0, 0.0, sin(el)))).normalized()


class LightingDirector:
    """Editable, grouped, camera- and subject-aware lighting rig workspace."""

    def __init__(self, scene):
        self.scene = scene

    def _get_or_create_group(self, rig_name):
        col_name = f"Atelier Lighting | {rig_name}"
        if col_name in bpy.data.collections:
            col = bpy.data.collections[col_name]
            for obj in list(col.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
        else:
            col = bpy.data.collections.new(col_name)
            self.scene.collection.children.link(col)
        return col

    def clear_existing_lights(self, hide_only=False):
        for obj in list(self.scene.objects):
            if obj.type == "LIGHT":
                if hide_only:
                    obj.hide_render = True
                    obj.hide_viewport = True
                else:
                    bpy.data.objects.remove(obj, do_unlink=True)

    def _add_light(self, collection, name, kind, location, target, color, energy, size=1.0, angle_deg=3.0):
        data = bpy.data.lights.new(name, kind)
        data.color = color[:3]
        data.energy = float(energy)
        if kind == "SUN":
            data.angle = radians(angle_deg)
        elif kind == "AREA":
            data.size = float(size)
        elif kind in ("POINT", "SPOT"):
            data.shadow_soft_size = float(size)
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.location = location
        aim_vec = Vector(target) - Vector(location)
        if aim_vec.length > 1e-4:
            obj.rotation_euler = aim_vec.to_track_quat("-Z", "Y").to_euler()
        return obj

    def set_light_linking(self, light_obj, receiver_collection=None, blocker_collection=None):
        """Attach Cycles light-linking collections and report engine support truthfully."""
        if not hasattr(light_obj, "light_linking"):
            return {"supported": False, "applied": False}
        if receiver_collection is not None:
            light_obj.light_linking.receiver_collection = receiver_collection
        if blocker_collection is not None:
            light_obj.light_linking.blocker_collection = blocker_collection
        return {
            "supported": True,
            "applied": True,
            "engine_evaluates": self.scene.render.engine == "CYCLES",
            "note": "Evaluated natively in Cycles; EEVEE Next ignores light_linking collections."
            if self.scene.render.engine != "CYCLES"
            else "Active in Cycles.",
        }

    def build_rig(self, rig_name="Primary", mode="exterior_daylight", profile=None, overrides=None, camera=None, clear_others=True):
        """Analyze scene subjects and construct an editable, camera-aware lighting rig."""
        if mode not in LIGHTING_MODES:
            raise ValueError(f"Unknown lighting mode: {mode}")
        profile = resolve_profile(profile)
        cfg = deepcopy(LIGHTING_MODES[mode])
        if overrides:
            cfg.update(overrides)

        if clear_others:
            self.clear_existing_lights(hide_only=False)

        analysis = analyze_scene_subjects(self.scene, camera=camera)
        primary = analysis["primary_subject"]
        target = Vector(primary["center"])
        extent = max(2.0, max(primary["size"]))
        base_dir = Vector(analysis["camera_to_subject_dir"])

        pref = profile["lighting_preferences"]
        shadow_cfg = profile["shadow_characteristics"]
        azimuth = cfg["azimuth_deg"] if (overrides and "azimuth_deg" in overrides) else pref.get("key_azimuth_deg", cfg["azimuth_deg"])
        elevation = cfg["elevation_deg"] if (overrides and "elevation_deg" in overrides) else pref.get("key_elevation_deg", cfg["elevation_deg"])

        # Configure World sky / ambient
        world = self.scene.world or bpy.data.worlds.new("Atelier World")
        self.scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (*cfg["sky_color"], 1.0)
            bg.inputs["Strength"].default_value = float(cfg["sky_strength"])

        col = self._get_or_create_group(rig_name)
        created = []

        # 1. Key Light (modeled relative to camera-subject vector)
        key_vec = _direction_vector(base_dir, azimuth, elevation)
        key_dist = extent * 2.2 + 3.0
        key_loc = target + key_vec * key_dist
        key_obj = self._add_light(
            col,
            f"{rig_name}_Key",
            cfg["key_type"],
            key_loc,
            target,
            cfg["key_color"],
            cfg["key_energy"],
            size=max(1.2, extent * 0.7),
            angle_deg=shadow_cfg.get("softness_deg", cfg["key_angle_deg"]),
        )
        created.append(key_obj.name)

        # 2. Fill / Bounce Light (opposite azimuth, softer and broader)
        fill_vec = _direction_vector(base_dir, -azimuth * 1.15, 18.0)
        fill_loc = target + fill_vec * (key_dist * 1.1)
        fill_kind = "SUN" if not cfg["interior"] and cfg["key_type"] == "SUN" else "AREA"
        fill_energy = cfg["fill_energy"] * (1.0 / max(1.0, pref.get("key_fill_ratio", 3.4) / 3.4))
        fill_obj = self._add_light(
            col,
            f"{rig_name}_FillBounce",
            fill_kind,
            fill_loc,
            target,
            cfg["fill_color"],
            fill_energy,
            size=max(2.5, extent * 1.3),
            angle_deg=24.0,
        )
        created.append(fill_obj.name)

        # 3. Rim / Separation Light (behind subject relative to camera)
        rim_vec = _direction_vector(-base_dir, -azimuth * 0.55, 28.0)
        rim_loc = target + rim_vec * (extent * 1.6 + 2.2)
        rim_energy = cfg["rim_energy"] * float(pref.get("rim_strength", 0.65)) / 0.65
        rim_kind = "AREA" if cfg["interior"] or extent < 8.0 else "SUN"
        rim_obj = self._add_light(
            col,
            f"{rig_name}_RimSeparation",
            rim_kind,
            rim_loc,
            target,
            cfg["rim_color"],
            rim_energy if rim_kind == "SUN" else max(45.0, rim_energy * (extent * 6.0)),
            size=max(1.0, extent * 0.55),
            angle_deg=8.0,
        )
        created.append(rim_obj.name)

        # 4. Subject-aware Catchlight / Specular Accent (adapted to face OR reflective creature/vehicle)
        recs = analysis["recommendations"]
        if recs["needs_face_catchlight"] or recs["needs_specular_accent"]:
            accent_loc = target + _direction_vector(base_dir, 14.0, 12.0) * (extent * 1.3 + 1.2)
            accent_energy = max(12.0, extent * 8.0)
            accent_name = f"{rig_name}_EyeCatchlight" if recs["needs_face_catchlight"] else f"{rig_name}_HeroSpecular"
            accent_obj = self._add_light(
                col,
                accent_name,
                "AREA",
                accent_loc,
                target + Vector((0, 0, primary["size"][2] * 0.22)),
                (1.0, 0.98, 0.95),
                accent_energy,
                size=0.45,
            )
            created.append(accent_obj.name)

        # 5. Practical Light Sources (placed at actual emissive fixtures)
        for idx, prac in enumerate(analysis["practicals"]):
            p_loc = Vector(prac["position"]) + Vector((0, 0, prac["size"] * 0.15))
            p_obj = self._add_light(
                col,
                f"{rig_name}_Practical_{idx:02d}",
                "POINT",
                p_loc,
                target,
                prac["color"],
                65.0 if cfg["interior"] else 30.0,
                size=max(0.12, prac["size"] * 0.25),
            )
            created.append(p_obj.name)

        if "exposure" in cfg:
            self.scene.view_settings.exposure = float(cfg["exposure"])

        meta = {
            "rig_name": rig_name,
            "mode": mode,
            "profile_id": profile["id"],
            "lights": created,
            "analysis": analysis,
            "settings": cfg,
        }
        col["atelier_lighting_rig"] = json.dumps(meta)
        return meta

    def apply_shot_override(self, rig_name, overrides):
        """Adjust an existing rig's lights in place for shot-specific lighting tweaks."""
        col = bpy.data.collections.get(f"Atelier Lighting | {rig_name}")
        if col is None:
            raise ValueError(f"Missing lighting rig collection: {rig_name}")
        for obj in col.objects:
            if obj.type != "LIGHT":
                continue
            if obj.name.endswith("_Key"):
                if "key_energy" in overrides:
                    obj.data.energy = float(overrides["key_energy"])
                if "key_color" in overrides:
                    obj.data.color = overrides["key_color"][:3]
            elif obj.name.endswith("_RimSeparation") and "rim_energy" in overrides:
                obj.data.energy = float(overrides["rim_energy"])
            elif obj.name.endswith("_FillBounce") and "fill_energy" in overrides:
                obj.data.energy = float(overrides["fill_energy"])
        if "exposure" in overrides:
            self.scene.view_settings.exposure = float(overrides["exposure"])

    def compare_before_after(self, output_dir, mode_before, mode_after, profile=None, camera=None):
        """Render a before-and-after lighting comparison from the same camera."""
        out = Path(output_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        before_path = out / f"lighting-before-{mode_before}.png"
        after_path = out / f"lighting-after-{mode_after}.png"
        comp_path = out / "lighting-comparison.png"

        self.build_rig("CompareBefore", mode=mode_before, profile=profile, camera=camera)
        self.scene.render.filepath = str(before_path)
        bpy.ops.render.render(write_still=True)

        self.build_rig("CompareAfter", mode=mode_after, profile=profile, camera=camera)
        self.scene.render.filepath = str(after_path)
        bpy.ops.render.render(write_still=True)

        with Image.open(before_path) as b_im, Image.open(after_path) as a_im:
            w, h = a_im.size
            comp = Image.new("RGB", (w * 2 + 12, h + 38), "#18181d")
            comp.paste(b_im.resize((w, h)), (0, 38))
            comp.paste(a_im, (w + 12, 38))
            draw = ImageDraw.Draw(comp)
            draw.text((12, 10), f"BEFORE: {mode_before}", fill="#d8c0c0")
            draw.text((w + 24, 10), f"AFTER: {mode_after}", fill="#c0e8c8")
            comp.save(comp_path)
        return {"before": str(before_path), "after": str(after_path), "comparison": str(comp_path)}
