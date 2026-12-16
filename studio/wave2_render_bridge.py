"""Wave 2 Render Bridge preset & showcase scene builder.

Wires Wave 2 battle terrain, action cinema, combat motion, Wave 1 sakuga VFX,
and MultiLayer EXR compositor passes into a single Render Bridge V5-compatible
entry point (invoked by root ``build_scene.py``).
"""
from __future__ import annotations

from pathlib import Path
import json
import numpy as np

WAVE2_RENDER_BRIDGE_PRESETS = {
    "wave2_action_showcase": {
        "resolution": (1920, 1080),
        "fps": 24,
        "arena_width": 60.0,
        "arena_length": 60.0,
        "arena_radius": 14.0,
        "crater_xy": (0.0, 0.0),
        "crater_radius": 4.5,
        "crater_depth": 1.25,
        "vertical_safe_zone": False,
        "step_mode": "twos",
        "hitstop_frame": 36,
        "hitstop_hold_frames": 4,
    },
    "wave2_vertical_reel": {
        "resolution": (1080, 1920),
        "fps": 24,
        "arena_width": 60.0,
        "arena_length": 60.0,
        "arena_radius": 14.0,
        "crater_xy": (0.0, 0.0),
        "crater_radius": 4.0,
        "crater_depth": 1.1,
        "vertical_safe_zone": True,
        "step_mode": "twos",
        "hitstop_frame": 36,
        "hitstop_hold_frames": 4,
    },
}


def _ensure_proxy_rig_and_sword(bpy_mod, scene):
    """Create lightweight proxy combat rig + sword mesh when no character rig is loaded."""
    rig = next((o for o in scene.objects if getattr(o, "type", None) == "ARMATURE"), None)
    if rig is None:
        arm_data = bpy_mod.data.armatures.new("Wave2CombatArmature") if hasattr(bpy_mod.data, "armatures") else None
        rig = bpy_mod.data.objects.new("Wave2CombatRig", arm_data)
        scene.collection.objects.link(rig)
        pose = getattr(rig, "pose", None)
        pose_bones = getattr(pose, "bones", None) if pose is not None else None
        has_bone = pose_bones is not None and "upper_arm.R" in pose_bones
        if not has_bone and arm_data is not None and hasattr(arm_data, "edit_bones"):
            try:
                if hasattr(bpy_mod.context, "view_layer") and hasattr(bpy_mod.context.view_layer, "objects"):
                    bpy_mod.context.view_layer.objects.active = rig
                if hasattr(bpy_mod.ops, "object") and hasattr(bpy_mod.ops.object, "mode_set"):
                    bpy_mod.ops.object.mode_set(mode="EDIT")
                    eb = arm_data.edit_bones.new("upper_arm.R")
                    eb.head = (0.2, 0.0, 1.35)
                    eb.tail = (0.55, 0.0, 1.35)
                    bpy_mod.ops.object.mode_set(mode="OBJECT")
                if hasattr(bpy_mod.context, "view_layer") and hasattr(bpy_mod.context.view_layer, "update"):
                    bpy_mod.context.view_layer.update()
            except Exception:
                pass

    sword = bpy_mod.data.objects.get("Wave2Sword") if hasattr(bpy_mod.data.objects, "get") else None
    if sword is None:
        mesh = bpy_mod.data.meshes.new("Wave2Sword_Mesh")
        sword = bpy_mod.data.objects.new("Wave2Sword", mesh)
        scene.collection.objects.link(sword)
        sword.location = (0.0, 0.0, 1.25)
    return rig, sword


def _ensure_key_light(bpy_mod, scene):
    if hasattr(bpy_mod.data, "lights"):
        sun = bpy_mod.data.lights.new("Wave2KeySun", "SUN")
        sun.energy = 3.2
        sun_obj = bpy_mod.data.objects.new("Wave2KeySun", sun)
        sun_obj.rotation_euler = (0.65, 0.15, -0.75)
        scene.collection.objects.link(sun_obj)
        return sun_obj
    return None


def build_wave2_showcase_scene(
    out_dir=None,
    *,
    preset: str = "wave2_action_showcase",
    fps: int | None = None,
    enable_exr: bool = True,
    seed: int = 42,
    save_blend: bool = True,
):
    """Build a complete Wave 2 + Wave 1 VFX + MultiLayer EXR scene ready for Render Bridge V5."""
    import bpy

    if preset not in WAVE2_RENDER_BRIDGE_PRESETS:
        raise ValueError(f"Unknown Wave 2 Render Bridge preset: {preset!r}")
    cfg = dict(WAVE2_RENDER_BRIDGE_PRESETS[preset])
    fps = int(fps or cfg["fps"])

    if hasattr(bpy.ops, "wm") and hasattr(bpy.ops.wm, "read_factory_settings"):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = cfg["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.render.use_compositing = True

    # 1. Wave 2 Stylized Battle Terrain + Crater Decals + Depth Fog
    from terrain.anime_battle import AnimeBattleTerrainSpec, AnimeDepthFogProfile
    from terrain.anime_battle_bpy import (
        apply_crater_and_decals_bpy,
        apply_depth_fog_to_scene_bpy,
        build_anime_battle_mesh_bpy,
    )

    terrain_spec = AnimeBattleTerrainSpec(
        width=cfg["arena_width"],
        length=cfg["arena_length"],
        grid_x=33,
        grid_y=33,
        arena_radius=cfg["arena_radius"],
        seed=seed,
    )
    terrain_res = build_anime_battle_mesh_bpy(scene, terrain_spec, name="Wave2BattleArena", step=1)
    crater_res = apply_crater_and_decals_bpy(
        terrain_res["heightfield"],
        terrain_spec.width,
        terrain_spec.length,
        cfg["crater_xy"],
        radius=cfg["crater_radius"],
        depth=cfg["crater_depth"],
        scene=scene,
        terrain_obj=terrain_res["object"],
    )
    fog_res = apply_depth_fog_to_scene_bpy(
        scene,
        camera_eye=(0.0, -6.5, 1.8),
        profile=AnimeDepthFogProfile(),
    )
    _ensure_key_light(bpy, scene)

    # 2. Wave 2 Action Cinema (3-shot sequence dispatched via studio.cinema.camera_for)
    from director.core import EmotionalBeat, ProductionDirectionProfile
    from studio.action_cinema_bpy import apply_action_camera_rig_bpy
    from studio.cinema import camera_for

    profile = ProductionDirectionProfile.from_preset("erd", "action_short")
    clash_beat = EmotionalBeat(
        "beat_wave2_clash",
        "blade_clash_climax",
        1.0,
        start_emotion="tense",
        end_emotion="furious",
        camera_emphasis="climax",
    )
    safe_pts = (
        {"head": (0.0, 0.0, 1.72), "sword_tip": (0.95, 0.0, 1.35)}
        if cfg["vertical_safe_zone"]
        else None
    )

    shots = [
        {
            "id": "shot-w2-whip",
            "seconds": 1.0,
            "lens": 35.0,
            "movement": "whip_pan",
            "eye": [-3.0, -5.0, 1.7],
            "aim": [-1.2, 0.0, 1.2],
            "aim_end": [0.0, 0.0, 1.2],
        },
        {
            "id": "shot-w2-crash",
            "seconds": 1.0,
            "lens": 38.0,
            "movement": "crash_zoom",
            "zoom_multiplier": 2.0,
            "eye": [0.0, -3.2, 1.45],
            "aim": [0.0, 0.0, 1.25],
        },
        {
            "id": "shot-w2-clash",
            "seconds": 1.0,
            "lens": 45.0,
            "movement": "impact_shake",
            "eye": [1.8, -3.6, 1.5],
            "aim": [0.0, 0.0, 1.2],
        },
    ]

    offset = 1
    first_cam = None
    for idx, shot in enumerate(shots):
        if idx == 1:
            res = apply_action_camera_rig_bpy(
                scene,
                shot,
                offset,
                fps,
                beat=clash_beat,
                profile=profile,
                safe_zone_points=safe_pts,
            )
            frames = res["frames"]
            cam_obj = res["camera"]
        else:
            frames = camera_for(scene, shot, offset, fps)
            cam_obj = next(
                (o for o in scene.objects if getattr(o, "name", "") == shot["id"]),
                None,
            )
            if cam_obj is None and hasattr(scene.collection, "_objs"):
                cam_obj = next((o for o in scene.collection._objs if o.name == shot["id"]), None)
        if first_cam is None and cam_obj is not None:
            first_cam = cam_obj
        offset += frames

    if first_cam is not None:
        scene.camera = first_cam
    scene.frame_start = 1
    scene.frame_end = max(1, offset - 1)

    # 3. Wave 2 Combat Motion (Stepped Twos + Hitstop Plateau + Volume-Preserving Smear)
    from animation.combat_motion import CombatTimingSpec
    from animation.combat_motion_bpy import (
        apply_hitstop_plateau_bpy,
        apply_smear_vectors_bpy,
        apply_stepped_combat_curve_bpy,
    )

    rig, sword = _ensure_proxy_rig_and_sword(bpy, scene)
    motion_spec = CombatTimingSpec(hitstop_jitter=0.0)
    pose = getattr(rig, "pose", None)
    pose_bones = getattr(pose, "bones", None) if pose is not None else None
    bone_name = "upper_arm.R" if pose_bones is not None and "upper_arm.R" in pose_bones else None
    stepped_res = None
    hitstop_res = None
    if bone_name is not None:
        stepped_res = apply_stepped_combat_curve_bpy(
            scene,
            rig,
            bone_name,
            (1.0, 0.0, 0.0),
            95.0,
            start_frame=1,
            end_frame=cfg["hitstop_frame"] - 1,
            spec=motion_spec,
            step_mode=cfg["step_mode"],
        )
        hitstop_res = apply_hitstop_plateau_bpy(
            scene,
            rig,
            [bone_name],
            start_frame=cfg["hitstop_frame"],
            hold_frames=cfg["hitstop_hold_frames"],
        )

    t = np.linspace(0.0, 1.0, 12)
    sword_positions = np.stack([t * 3.0 - 1.5, np.zeros_like(t), np.ones_like(t) * 1.25], axis=-1)
    smear_res = apply_smear_vectors_bpy(
        sword,
        sword_positions,
        dt=1.0 / fps,
        camera_eye=(0.0, -4.5, 1.45),
        camera_aim=(0.0, 0.0, 1.25),
        start_frame=25,
    )

    # 4. Wave 1 + Wave 2 Ground-Pound Sakuga VFX (EffectsForge)
    vfx_objects = []
    from studio.effects_forge import EffectsForge

    fx = EffectsForge(scene=scene)
    cx, cy = float(cfg["crater_xy"][0]), float(cfg["crater_xy"][1])
    hf = crater_res["crater"].heightfield
    cz = float(hf[hf.shape[0] // 2, hf.shape[1] // 2]) if hasattr(hf, "shape") else 0.0

    if hasattr(fx, "build_ground_pound_sakuga_vfx"):
        gp_res = fx.build_ground_pound_sakuga_vfx(
            center=(cx, cy, cz),
            crater_radius=cfg["crater_radius"],
            peak_frame=cfg["hitstop_frame"],
            step_frames=2,
            duration_frames=14,
        )
        vfx_objects.extend(gp_res.get("objects", []) if isinstance(gp_res, dict) else list(gp_res or []))

    if hasattr(fx, "build_non_ribbon_sakuga_clash"):
        try:
            clash_res = fx.build_non_ribbon_sakuga_clash(
                center=(cx, cy, cz + 1.2),
                peak_frame=cfg["hitstop_frame"],
                step_frames=2,
                duration_frames=12,
            )
            vfx_objects.extend(clash_res.get("objects", []) if isinstance(clash_res, dict) else list(clash_res or []))
        except Exception:
            pass

    # 5. MultiLayer EXR Compositor Passes (engine.render.configure_exr_passes)
    exr_configured = False
    exr_dir = (Path(out_dir) / "exr") if out_dir is not None else Path("exr")
    if enable_exr:
        try:
            from engine.render import configure_exr_passes

            configure_exr_passes(scene, exr_dir)
            exr_configured = True
        except Exception:
            exr_configured = False

    scene["atelier_wave2_preset"] = preset
    scene["atelier_render_bridge_ready"] = True

    qualification = {
        "schema": 1,
        "builder": "atelier-wave2-render-bridge-v1",
        "preset": preset,
        "fps": fps,
        "frame_start": int(scene.frame_start),
        "frame_end": int(scene.frame_end),
        "resolution": list(cfg["resolution"]),
        "camera": getattr(scene.camera, "name", None),
        "shot_count": len(shots),
        "terrain_poly_count": int(terrain_res.get("poly_count", 0)),
        "crater_decal_count": len(crater_res.get("decals", [])),
        "depth_fog_enabled": bool(fog_res.get("atmosphere_recipe", {}).get("layered_fog", False)),
        "stepped_keyframes": int((stepped_res or {}).get("constant_keyframes", 0)),
        "hitstop_hold_frames": int((hitstop_res or {}).get("hold_frames", 0)),
        "smear_frames": len(smear_res.get("smear_frames", [])) if isinstance(smear_res, dict) else len(smear_res or []),
        "sakuga_vfx_count": len(vfx_objects) if isinstance(vfx_objects, (list, tuple)) else 0,
        "exr_configured": exr_configured,
    }

    if out_dir is not None:
        out_path = Path(out_dir).resolve()
        out_path.mkdir(parents=True, exist_ok=True)
        if hasattr(bpy.data, "images"):
            for img in bpy.data.images:
                if getattr(img, "source", None) == "FILE" and not getattr(img, "packed_file", None):
                    try:
                        img.pack()
                    except Exception:
                        pass
        if save_blend and hasattr(bpy.ops, "wm") and hasattr(bpy.ops.wm, "save_as_mainfile"):
            bpy.ops.wm.save_as_mainfile(filepath=str(out_path / "scene.blend"), compress=True)
        (out_path / "qualification.json").write_text(
            json.dumps(qualification, indent=2),
            encoding="utf-8",
        )

    return qualification
