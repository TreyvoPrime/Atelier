"""Weather-Responsive Terrain Material & Puddle System.

Controls wet darkening, restrained porosity reflections, low-basin puddle formation,
mud saturation, snow accumulation on upward-facing surfaces, rim frost, dry soil cracks,
and animated raindrop ripples across all Atelier Terrain, road, decal, and kit surfaces.
Integrates seamlessly with ``studio.atmosphere``.
"""
import json

import bpy


WEATHER_PRESETS = {
    "clear": {
        "wet": 0.0,
        "puddle": 0.0,
        "mud": 0.0,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.0,
    },
    "overcast": {
        "wet": 0.16,
        "puddle": 0.06,
        "mud": 0.12,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.12,
    },
    "rain": {
        "wet": 0.84,
        "puddle": 0.68,
        "mud": 0.55,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 0.85,
        "wind_leaves": 0.30,
    },
    "storm": {
        "wet": 0.96,
        "puddle": 0.92,
        "mud": 0.78,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 1.0,
        "wind_leaves": 0.75,
    },
    "after_rain": {
        "wet": 0.58,
        "puddle": 0.72,
        "mud": 0.44,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.10,
    },
    "snow": {
        "wet": 0.10,
        "puddle": 0.0,
        "mud": 0.04,
        "snow": 0.88,
        "frost": 0.52,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.0,
    },
    "frost": {
        "wet": 0.08,
        "puddle": 0.04,
        "mud": 0.0,
        "snow": 0.22,
        "frost": 0.82,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.08,
    },
    "drought": {
        "wet": 0.0,
        "puddle": 0.0,
        "mud": 0.0,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.78,
        "rain_ripples": 0.0,
        "wind_leaves": 0.22,
    },
    "autumn_wind": {
        "wet": 0.14,
        "puddle": 0.05,
        "mud": 0.08,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.05,
        "rain_ripples": 0.0,
        "wind_leaves": 0.90,
    },
    "misty_dawn": {
        "wet": 0.34,
        "puddle": 0.16,
        "mud": 0.15,
        "snow": 0.0,
        "frost": 0.16,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.05,
    },
}

_WEATHER_NODE_TO_KEY = {
    "atelier_weather_wet": "wet",
    "atelier_weather_puddle": "puddle",
    "atelier_weather_snow": "snow",
    "atelier_weather_frost": "frost",
    "atelier_weather_dry_cracks": "dry_cracks",
    "atelier_weather_mud": "mud",
    "atelier_weather_rain_ripples": "rain_ripples",
}


def resolve_weather_state(weather_cfg=None):
    """Normalize a preset name or dict (or atmosphere state) into concrete 0..1 weather factors."""
    state = dict(WEATHER_PRESETS["clear"])
    if not weather_cfg:
        return state
    if isinstance(weather_cfg, str):
        preset = weather_cfg.strip().lower().replace(" ", "_")
        if preset in WEATHER_PRESETS:
            state.update(WEATHER_PRESETS[preset])
            state["preset"] = preset
        return state

    cfg = dict(weather_cfg)
    preset = str(cfg.get("preset") or "").strip().lower().replace(" ", "_")
    if preset in WEATHER_PRESETS:
        state.update(WEATHER_PRESETS[preset])

    aliases = {
        "rain_wetness": "wet",
        "wetness": "wet",
        "puddle_level": "puddle",
        "puddles": "puddle",
        "mud_saturation": "mud",
        "snow_coverage": "snow",
        "frost_level": "frost",
        "dry_cracked": "dry_cracks",
        "cracks": "dry_cracks",
    }
    for src, dst in aliases.items():
        if src in cfg and cfg[src] is not None:
            state[dst] = float(cfg[src])
    for key in tuple(WEATHER_PRESETS["clear"]):
        if key in cfg and cfg[key] is not None:
            state[key] = float(cfg[key])

    # Atmosphere compatibility: derive puddle, mud, rain_ripples if omitted explicitly
    if cfg.get("particle") == "rain" and "rain_ripples" not in cfg:
        state["rain_ripples"] = max(state["rain_ripples"], min(1.0, state["wet"] * 0.95 + 0.25))
    if "wet" in cfg and "puddle" not in cfg and "puddle_level" not in cfg and "puddles" not in cfg:
        state["puddle"] = max(0.0, min(1.0, (state["wet"] - 0.25) * 1.12)) if state["wet"] > 0.25 else 0.0
    if "wet" in cfg and "mud" not in cfg and "mud_saturation" not in cfg:
        state["mud"] = max(state["mud"], state["wet"] * 0.62 * (1.0 - state["snow"]))

    for k in tuple(WEATHER_PRESETS["clear"]):
        state[k] = max(0.0, min(1.0, float(state[k])))
    if preset:
        state["preset"] = preset
    return state


def find_weather_capable_materials(scene=None):
    """Collect materials in the scene (or bpy.data) that expose Atelier Terrain weather nodes."""
    seen = set()
    mats = []
    if scene is not None:
        for obj in scene.objects:
            for mat in getattr(obj.data, "materials", ()) or ():
                if mat and mat.name not in seen:
                    seen.add(mat.name)
                    mats.append(mat)
    for mat in bpy.data.materials:
        if mat.name not in seen:
            seen.add(mat.name)
            mats.append(mat)

    capable = []
    for mat in mats:
        if not mat.use_nodes or not mat.node_tree:
            continue
        nodes = mat.node_tree.nodes
        has_weather = any(name in nodes for name in _WEATHER_NODE_TO_KEY)
        if has_weather or mat.get("atelier_terrain_material") or mat.get("atelier_ground_surface"):
            capable.append(mat)
    return capable


def install_puddle_ripples(mat, ripple_value=0.0):
    """Inject animated raindrop ripples exclusively into puddle masks of an Atelier ground material."""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    if "atelier_weather_rain_ripples" in nodes:
        node = nodes["atelier_weather_rain_ripples"]
        node.outputs[0].default_value = float(ripple_value)
        return node

    pbr = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if pbr is None:
        return None

    # Locate the puddle roughness mix or geometry normal so ripples stay strictly inside puddles
    geom = next((n for n in nodes if n.type == "NEW_GEOMETRY"), None)
    if geom is None:
        geom = nodes.new("ShaderNodeNewGeometry")
        geom.location = (-200, -520)

    rip_val = nodes.new("ShaderNodeValue")
    rip_val.name = "atelier_weather_rain_ripples"
    rip_val.label = "RainRipples"
    rip_val.location = (420, -540)
    rip_val.outputs[0].default_value = float(ripple_value)

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.location = (420, -680)
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 14.0
    links.new(geom.outputs["Position"], vor.inputs["Vector"])

    rings = nodes.new("ShaderNodeMath")
    rings.operation = "PINGPONG"
    rings.location = (600, -680)
    links.new(vor.outputs["Distance"], rings.inputs[0])
    try:
        drv = rings.inputs[1].driver_add("default_value").driver
        drv.expression = "0.14 + 0.045 * sin(frame * 0.85)"
    except Exception:
        rings.inputs[1].default_value = 0.16

    strength_mul = nodes.new("ShaderNodeMath")
    strength_mul.operation = "MULTIPLY"
    strength_mul.use_clamp = True
    strength_mul.location = (760, -580)
    links.new(rip_val.outputs[0], strength_mul.inputs[0])
    # Mask by puddle Value node if present so ripples don't occur on dry terrain
    pud_node = nodes.get("atelier_weather_puddle")
    if pud_node is not None:
        links.new(pud_node.outputs[0], strength_mul.inputs[1])
    else:
        strength_mul.inputs[1].default_value = 0.35

    bump = nodes.new("ShaderNodeBump")
    bump.location = (920, -600)
    bump.inputs["Distance"].default_value = 0.008
    links.new(rings.outputs["Value"], bump.inputs["Height"])
    links.new(strength_mul.outputs["Value"], bump.inputs["Strength"])

    if pbr.inputs["Normal"].is_linked:
        prev_norm = pbr.inputs["Normal"].links[0].from_socket
        links.new(prev_norm, bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], pbr.inputs["Normal"])

    # Also route normal ripple into cel Diffuse shader if present
    for n in nodes:
        if n.type == "BSDF_DIFFUSE" and n.inputs["Normal"].is_linked:
            links.new(bump.outputs["Normal"], n.inputs["Normal"])
    return rip_val


def _apply_state_to_material(mat, state, *, frame=None):
    nt = mat.node_tree
    nodes = nt.nodes
    if state.get("rain_ripples", 0.0) > 0.0 or frame is not None:
        install_puddle_ripples(mat, state.get("rain_ripples", 0.0))

    for node_name, key in _WEATHER_NODE_TO_KEY.items():
        node = nodes.get(node_name)
        if node is None:
            continue
        val = float(state.get(key, 0.0))
        sock = node.outputs[0]
        sock.default_value = val
        if frame is not None:
            sock.keyframe_insert("default_value", frame=int(frame))


def apply_weather_to_terrain_materials(weather_cfg, *, scene=None, keyframe=None, transitions=None):
    """Apply or keyframe weather responses across all Atelier ground/terrain/road materials."""
    scene = scene or bpy.context.scene
    mats = find_weather_capable_materials(scene)

    endpoints = []
    if transitions:
        for frame_num, cfg in transitions:
            endpoints.append((int(frame_num), resolve_weather_state(cfg)))
    elif keyframe is not None:
        endpoints.append((int(keyframe), resolve_weather_state(weather_cfg)))
    else:
        endpoints.append((None, resolve_weather_state(weather_cfg)))

    for frame_num, st in endpoints:
        for mat in mats:
            _apply_state_to_material(mat, st, frame=frame_num)

    final_state = endpoints[-1][1]
    if scene is not None:
        scene["atelier_terrain_weather"] = json.dumps(final_state, sort_keys=True)
    return {"materials_updated": len(mats), "weather": final_state}


def apply_atmosphere_weather(scene, settings, endpoints):
    """Hook called by ``studio.atmosphere.apply`` to synchronize all Atelier Terrain ground shaders."""
    transitions = []
    is_raining = settings.get("particle") == "rain"
    for frame, st in endpoints:
        cfg = {
            "wet": float(st.get("wet", 0.0)),
            "snow": float(st.get("snow", 0.0)),
            "rain_ripples": float(st.get("wet", 0.0)) * 0.9 if is_raining else 0.0,
            "wind_leaves": min(1.0, float(st.get("wind", 0.0)) * 0.25),
            "particle": settings.get("particle", ""),
        }
        transitions.append((frame, resolve_weather_state(cfg)))
    if not transitions:
        transitions.append((None, resolve_weather_state(settings)))
    return apply_weather_to_terrain_materials(
        settings,
        scene=scene,
        transitions=transitions if len(transitions) > 1 or settings.get("transition") else None,
        keyframe=None if (len(transitions) > 1 or settings.get("transition")) else None,
    )
