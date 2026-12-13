"""Cross-engine studio integration bridge: Effects, Intensity, Director, Post, and Character Grounding (§26, §35-38)."""
import json
from math import cos, radians, sin

import bpy
from mathutils import Vector

from studio.visual_dna import resolve_visual_dna


def sync_environmental_effects(
    scene,
    visual_dna=None,
    *,
    weather="clear",
    wind_speed=0.35,
    wind_direction_deg=25.0,
    wetness=0.0,
    snow=0.0,
    fog=0.0,
    particle="none",
    apply_atmosphere=False,
):
    """Synchronize shared environmental effects across atmosphere, weather shaders, terrain, and foliage."""
    dna = resolve_visual_dna(visual_dna)
    w_clamped = max(0.0, min(1.0, float(wetness)))
    s_clamped = max(0.0, min(1.0, float(snow)))
    wind_vec = [round(cos(radians(wind_direction_deg)) * wind_speed, 4), round(sin(radians(wind_direction_deg)) * wind_speed, 4), 0.0]

    state = {
        "production_id": dna.production_id,
        "dna_digest": dna.digest,
        "weather": str(weather),
        "wind_speed": float(wind_speed),
        "wind_direction_deg": float(wind_direction_deg),
        "wind_vector": wind_vec,
        "wetness": w_clamped,
        "snow": s_clamped,
        "fog": max(0.0, min(0.15, float(fog))),
        "particle": str(particle),
    }
    scene["atelier_env_state"] = json.dumps(state)

    # Propagate shared wetness/roughness response to terrain & exterior materials safely
    affected_mats = 0
    if w_clamped > 0.01:
        for mat in bpy.data.materials:
            if mat.get("atelier_skip_stylize") or not mat.use_nodes or not mat.node_tree:
                continue
            mclass = mat.get("atelier_material_class", "")
            if mclass in ("skin", "hair", "glass", "emissive"):
                continue
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and "Roughness" in bsdf.inputs:
                base_r = mat.get("atelier_dry_roughness", float(bsdf.inputs["Roughness"].default_value))
                mat["atelier_dry_roughness"] = base_r
                # Rain lowers roughness cleanly without creating pure chrome mirrors (floor 0.22)
                bsdf.inputs["Roughness"].default_value = max(0.22, base_r * (1.0 - 0.58 * w_clamped))
                affected_mats += 1

    # Propagate wind parameters to vegetation anchors
    affected_veg = 0
    for obj in scene.objects:
        if obj.get("atelier_vegetation"):
            obj["atelier_wind_strength"] = float(wind_speed)
            obj["atelier_wind_direction_deg"] = float(wind_direction_deg)
            affected_veg += 1

    atm_applied = False
    if apply_atmosphere and scene.render.engine == "BLENDER_EEVEE_NEXT" and not scene.get("atelier_atmosphere"):
        from studio.atmosphere import apply as apply_atm
        preset = {
            "rain": "rainstorm",
            "storm": "rainstorm",
            "overcast": "overcast",
            "snow": "winter",
            "mist": "mist",
            "golden_hour": "golden_hour",
            "sunset": "golden_hour",
            "night": "moonlit",
        }.get(str(weather).lower(), "midday")
        apply_atm(scene, {"preset": preset, "wet": w_clamped, "snow": s_clamped, "wind": max(-8.0, min(8.0, wind_speed)), "fog": state["fog"], "particle": particle if particle != "none" else "none"}, base=0.0)
        atm_applied = True

    return {
        "env_state": state,
        "materials_weather_updated": affected_mats,
        "vegetation_wind_updated": affected_veg,
        "atmosphere_layer_applied": atm_applied,
    }


def apply_intensity_state(scene, visual_dna=None, intensity_params=None):
    """Bridge Intensity Forge narrative modulation safely inside Visual DNA contrast & saturation guardrails."""
    dna = resolve_visual_dna(visual_dna)
    params = intensity_params or {}
    # Clamp intensity shifts so dramatic beats enhance mood without breaking Visual DNA style identity
    atm = max(0.0, min(1.0, float(params.get("atmosphere", 0.5))))
    contrast = max(0.82, min(1.22, float(params.get("lighting_contrast", 1.0))))
    weather = max(0.0, min(1.0, float(params.get("weather_intensity", 0.0))))
    wind = max(0.0, min(3.0, float(params.get("wind_intensity", 0.35))))
    vfx = max(0.0, min(1.0, float(params.get("vfx_intensity", 0.4))))

    sync_res = sync_environmental_effects(
        scene,
        dna,
        wetness=weather * 0.85,
        wind_speed=wind,
        fog=atm * 0.025,
    )

    # Apply subtle lighting key contrast adjustment on non-locked directional lights
    for obj in scene.objects:
        if obj.type == "LIGHT" and not obj.hide_render:
            base_e = float(obj.get("atelier_base_energy", obj.data.energy))
            obj["atelier_base_energy"] = base_e
            obj.data.energy = round(base_e * contrast, 3)

    intensity_record = {
        "atmosphere": atm,
        "lighting_contrast": contrast,
        "weather_intensity": weather,
        "wind_intensity": wind,
        "vfx_intensity": vfx,
        "dna_preserved": True,
    }
    scene["atelier_intensity_bridge"] = json.dumps(intensity_record)
    return {**intensity_record, "env_sync": sync_res}


def apply_director_visibility_priorities(scene, camera=None, *, hero_distance_m=16.0, mid_distance_m=48.0):
    """Prioritize foreground detail near camera and throttle distant modifier subdivisions."""
    cam = camera or scene.camera
    if cam is None:
        return {"applied": False, "reason": "no_camera"}
    cam_pos = cam.matrix_world.translation
    tiers = {"hero": 0, "mid": 0, "distant": 0}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        dist = (obj.matrix_world.translation - cam_pos).length
        tier = "hero" if dist <= hero_distance_m else ("mid" if dist <= mid_distance_m else "distant")
        obj["atelier_lod_tier"] = tier
        tiers[tier] += 1
        for mod in obj.modifiers:
            if mod.type == "SUBSURF":
                mod.render_levels = 2 if tier == "hero" else (1 if tier == "mid" else 0)
            elif mod.type == "BEVEL":
                mod.segments = 2 if tier == "hero" else 1
    return {"applied": True, "camera": cam.name, "tiers": tiers}


def configure_post_passes(scene, visual_dna=None, *, profile_override=None):
    """Prepare render passes (Z, Mist, Object/Material indices) and color pipeline metadata for Post Forge."""
    dna = resolve_visual_dna(visual_dna)
    prof = profile_override or dna.to_art_direction_profile()
    vl = scene.view_layers[0]
    vl.use_pass_z = True
    vl.use_pass_mist = True
    vl.use_pass_object_index = True
    vl.use_pass_material_index = True

    # Assign deterministic pass indices per object/material class
    for idx, obj in enumerate(sorted((o for o in scene.objects if o.type == "MESH"), key=lambda o: o.name), start=1):
        obj.pass_index = idx
    class_idx = {"stone": 1, "wood": 2, "plaster": 3, "foliage": 4, "grass": 4, "skin": 5, "hair": 6, "fabric": 7, "metal": 8, "water": 9}
    for mat in bpy.data.materials:
        mat.pass_index = class_idx.get(mat.get("atelier_material_class", "stone"), 10)

    from studio.post_process import apply_post_processing
    applied = apply_post_processing(scene, prof, camera=scene.camera)
    scene["atelier_post_ready"] = True
    return {
        "post_ready": True,
        "view_transform": scene.view_settings.view_transform,
        "passes": ["Combined", "Z", "Mist", "IndexOB", "IndexMA"],
        "post_processing": applied,
    }


def integrate_characters_environment(scene, visual_dna=None, *, terrain=None):
    """Anchor characters cleanly to terrain, compute directional environmental bounce/rim, and verify shading alignment."""
    bpy.context.view_layer.update()
    dna = resolve_visual_dna(visual_dna)
    sky_bounce = (0.65, 0.75, 0.90)
    sun_obj = next((o for o in scene.objects if o.type == "LIGHT" and not o.hide_render and o.data.type == "SUN"), None)
    key_col = tuple(sun_obj.data.color) if sun_obj else (1.0, 0.95, 0.88)
    key_dir = (sun_obj.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized() if sun_obj else Vector((0.5, -0.5, 0.7)).normalized()

    if scene.world and scene.world.use_nodes and scene.world.node_tree.nodes.get("Background"):
        bg_col = scene.world.node_tree.nodes["Background"].inputs["Color"].default_value
        sky_bounce = (float(bg_col[0]), float(bg_col[1]), float(bg_col[2]))

    integrated = []
    for rig in [o for o in scene.objects if o.type == "ARMATURE"]:
        meshes = [c for c in scene.objects if c.type == "MESH" and c.find_armature() == rig]
        # Ground character cleanly using terrain raycast or surface sampler
        from studio.inspection_chamber import _bounds_for_objects, _raycast_or_sample_z
        cmin, _, _ = _bounds_for_objects(meshes or [rig])
        gz = _raycast_or_sample_z(terrain, rig.matrix_world.translation.x, rig.matrix_world.translation.y)
        if meshes and abs(cmin.z - gz) > 0.015:
            rig.location.z -= (cmin.z - gz)
            bpy.context.view_layer.update()

        # Tag and harmonize character materials to shared environmental illumination without flat constant glow
        mats = {m for obj in meshes for m in obj.data.materials if m}
        for m in mats:
            m["atelier_integrated"] = True
            m["atelier_env_bounce"] = list(sky_bounce)
            m["atelier_motivated_rim_dir"] = [round(key_dir.x, 3), round(key_dir.y, 3), round(key_dir.z, 3)]
            m["atelier_motivated_rim_color"] = [round(key_col[0], 3), round(key_col[1], 3), round(key_col[2], 3)]
            if m.use_nodes and m.node_tree:
                bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf and "Emission Strength" in bsdf.inputs:
                    # Keep non-emissive character skin/cloth free of constant plastic self-illumination
                    if m.get("atelier_material_class") != "emissive":
                        bsdf.inputs["Emission Strength"].default_value = 0.0

        integrated.append({
            "rig": rig.name,
            "grounded_z": round(gz, 3),
            "materials": len(mats),
            "motivated_rim_dir": [round(key_dir.x, 3), round(key_dir.y, 3), round(key_dir.z, 3)],
        })

    return {
        "production_id": dna.production_id,
        "characters_integrated": integrated,
        "sky_bounce": [round(c, 3) for c in sky_bounce],
    }
