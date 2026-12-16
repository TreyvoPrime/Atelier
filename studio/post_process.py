"""Non-destructive Blender Compositor, atmospheric mist, and DoF post-processing."""
import json

import bpy

from studio.art_direction import resolve_profile


def _kelvin_tint(kelvin):
    """Map color temperature (2500K..9500K) to a subtle neutral-centered RGB gain multiplier."""
    k = max(2500.0, min(9500.0, float(kelvin)))
    if abs(k - 6500.0) < 50.0:
        return (1.0, 1.0, 1.0)
    if k < 6500.0:
        t = (6500.0 - k) / 4000.0
        return (1.0 + 0.14 * t, 1.0 + 0.02 * t, 1.0 - 0.16 * t)
    t = (k - 6500.0) / 3000.0
    return (1.0 - 0.12 * t, 1.0 + 0.01 * t, 1.0 + 0.15 * t)


def apply_post_processing(scene, profile, overrides=None, camera=None):
    """Configure non-destructive compositor grading, mist depth, DoF, and controlled glare."""
    profile = resolve_profile(profile)
    post = dict(profile["post_processing"])
    atm = dict(profile["atmosphere"])
    palette = dict(profile["color_palette"])
    if overrides:
        post.update(overrides.get("post_processing", overrides))
        if "atmosphere" in overrides:
            atm.update(overrides["atmosphere"])

    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    link = tree.links.new
    nodes.clear()

    rl = nodes.new("CompositorNodeRLayers")
    rl.location = (-600, 0)
    comp = nodes.new("CompositorNodeComposite")
    comp.location = (700, 0)

    current = rl.outputs["Image"]

    # 1. Atmospheric Mist Depth Pass (non-destructive atmospheric perspective)
    mist_intensity = float(atm.get("mist_intensity", 0.0))
    if mist_intensity > 0.001:
        scene.view_layers[0].use_pass_mist = True
        if scene.world is None:
            scene.world = bpy.data.worlds.new("Atelier World")
        scene.world.mist_settings.use_mist = True
        scene.world.mist_settings.start = float(atm.get("mist_start", 18.0))
        scene.world.mist_settings.depth = float(atm.get("mist_depth", 110.0))
        scene.world.mist_settings.falloff = "QUADRATIC"

        mist_scale = nodes.new("CompositorNodeMapRange")
        mist_scale.location = (-360, -240)
        mist_scale.inputs["From Min"].default_value = 0.0
        mist_scale.inputs["From Max"].default_value = 1.0
        mist_scale.inputs["To Min"].default_value = 0.0
        mist_scale.inputs["To Max"].default_value = min(0.65, mist_intensity)
        link(rl.outputs["Mist"], mist_scale.inputs["Value"])

        fog_mix = nodes.new("CompositorNodeMixRGB")
        fog_mix.location = (-160, 0)
        fog_mix.blend_type = "MIX"
        fog_col = palette.get("fog_color", [0.68, 0.74, 0.82])
        fog_mix.inputs[2].default_value = (*fog_col[:3], 1.0)
        link(mist_scale.outputs["Value"], fog_mix.inputs["Fac"])
        link(current, fog_mix.inputs[1])
        current = fog_mix.outputs["Image"]

    # 2. Color Balance (White balance + Lift/Gamma/Gain)
    cb = nodes.new("CompositorNodeColorBalance")
    cb.location = (60, 0)
    cb.correction_method = "LIFT_GAMMA_GAIN"
    wb = _kelvin_tint(post.get("white_balance_temp", 6500))
    lift = post.get("lift", [1.0, 1.0, 1.0])
    gamma = post.get("gamma", [1.0, 1.0, 1.0])
    gain = post.get("gain", [1.0, 1.0, 1.0])
    cb.lift = tuple(lift[:3])
    cb.gamma = tuple(gamma[:3])
    cb.gain = (gain[0] * wb[0], gain[1] * wb[1], gain[2] * wb[2])
    link(current, cb.inputs["Image"])
    current = cb.outputs["Image"]

    # 3. Contrast & Saturation
    contrast_val = float(post.get("contrast", 1.0))
    if abs(contrast_val - 1.0) > 1e-3:
        bc = nodes.new("CompositorNodeBrightContrast")
        bc.location = (240, 0)
        bc.inputs["Contrast"].default_value = (contrast_val - 1.0) * 18.0
        link(current, bc.inputs["Image"])
        current = bc.outputs["Image"]

    sat_val = float(post.get("saturation", 1.0))
    if abs(sat_val - 1.0) > 1e-3:
        hs = nodes.new("CompositorNodeHueSat")
        hs.location = (380, 0)
        hs.inputs["Saturation"].default_value = max(0.0, min(2.0, sat_val))
        link(current, hs.inputs["Image"])
        current = hs.outputs["Image"]

    # 4. Face-Safe Cryptomatte Bloom / Glare
    bloom_strength = float(post.get("bloom_strength", 0.0))
    bloom_threshold = float(post.get("bloom_threshold", 1.25))
    face_safe = bool(post.get("face_safe_bloom", True))
    face_mats = [
        m.name for m in bpy.data.materials
        if m.get("atelier_character_material") in ("face", "eye", "skin", "ink")
    ]
    if bloom_strength > 0.001:
        glare_source = current
        inv_matte = None
        if face_safe and face_mats:
            scene.view_layers[0].use_pass_cryptomatte_material = True
            scene.view_layers[0].pass_cryptomatte_depth = max(6, scene.view_layers[0].pass_cryptomatte_depth)
            crypto = nodes.new("CompositorNodeCryptomatteV2")
            crypto.location = (380, -260)
            crypto.layer_name = "ViewLayer.CryptoMaterial"
            crypto.matte_id = ",".join(face_mats)
            link(current, crypto.inputs["Image"])

            inv_matte = nodes.new("CompositorNodeMath")
            inv_matte.operation = "SUBTRACT"
            inv_matte.use_clamp = True
            inv_matte.location = (450, -260)
            inv_matte.inputs[0].default_value = 1.0
            link(crypto.outputs["Matte"], inv_matte.inputs[1])

            isolate = nodes.new("CompositorNodeMixRGB")
            isolate.blend_type = "MULTIPLY"
            isolate.location = (490, -140)
            isolate.inputs[1].default_value = (0.0, 0.0, 0.0, 1.0)
            link(inv_matte.outputs["Value"], isolate.inputs["Fac"])
            link(current, isolate.inputs[2])
            glare_source = isolate.outputs["Image"]

        glare = nodes.new("CompositorNodeGlare")
        glare.location = (540, 0)
        glare.glare_type = "BLOOM"
        if "Threshold" in glare.inputs:
            glare.inputs["Threshold"].default_value = max(0.6, bloom_threshold)
        else:
            glare.threshold = max(0.6, bloom_threshold)
        if "Strength" in glare.inputs:
            glare.inputs["Strength"].default_value = min(0.35, bloom_strength)
        else:
            glare.mix = -1.0 + min(0.35, bloom_strength) * 2.0
        link(glare_source, glare.inputs["Image"])

        if inv_matte is not None:
            recombine = nodes.new("CompositorNodeMixRGB")
            recombine.blend_type = "MIX"
            recombine.location = (630, 0)
            link(inv_matte.outputs["Value"], recombine.inputs["Fac"])
            link(current, recombine.inputs[1])
            link(glare.outputs["Image"], recombine.inputs[2])
            current = recombine.outputs["Image"]
        else:
            current = glare.outputs["Image"]

    link(current, comp.inputs["Image"])

    # 5. Depth of Field
    cam = camera or scene.camera
    if cam is not None and cam.type == "CAMERA":
        cam.data.dof.use_dof = bool(post.get("dof_enabled", False))
        if "focus_distance" in post:
            cam.data.dof.focus_distance = float(post["focus_distance"])
        if "aperture_fstop" in post:
            cam.data.dof.aperture_fstop = float(post["aperture_fstop"])

    applied = {
        "mist_intensity": mist_intensity,
        "bloom_strength": bloom_strength,
        "bloom_threshold": bloom_threshold,
        "contrast": contrast_val,
        "saturation": sat_val,
        "white_balance_temp": post.get("white_balance_temp", 6500),
        "face_safe_bloom": face_safe,
        "face_protected_materials": face_mats,
    }
    scene["atelier_post_processing"] = json.dumps(applied)
    return applied
