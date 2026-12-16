"""Wave 3 Render Bridge Scene Builder: Even Roses Die — Crimson Vanguard (CrimsonVanguard / RC1).

Combines:
- Flamora hero asset loader (GLB if present in assets/ or production/, else stylized proxy rig)
- 10-unit tactical squad formation on stylized anime_battle terrain
- Beat-synced rapid cuts (0.5s-1.2s, ~144-192 frames at 24fps) via sequence_beat_cuts + plan_beat_cuts
- aerial_dive, lateral_parallax_track, monochrome + crimson hero isolation, 1-2 frame whip_blur/crimson_flash
- Pure-Python/NumPy diegetic tactical HUD overlay packed into scene.blend (zero PIL)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

from studio.action_cinema import (
    VerticalSafeZoneTracker,
    sequence_beat_cuts,
)
from studio.edit import plan_beat_cuts
from studio.post_process import apply_hero_isolation_compositor, apply_post_processing
from studio.tactical_hud import attach_tactical_hud_to_compositor, generate_tactical_hud_rgba


FLAMORA_GLB_CANDIDATES = (
    Path("assets/characters/Flamora_Persona_RC6.glb"),
    Path("assets/characters/Flamora_Persona_V10.glb"),
    Path("assets/characters/Flamora.glb"),
    Path("production/assets/Flamora_Persona_RC6.glb"),
    Path("production/Flamora_Persona_RC6.glb"),
)


def _ensure_material(bpy_mod, name, base_color, metallic=0.1, roughness=0.55, emit_strength=0.0):
    mat = bpy_mod.data.materials.new(name) if hasattr(bpy_mod.data, "materials") and hasattr(bpy_mod.data.materials, "new") else None
    if mat is None:
        return None
    mat.use_nodes = True
    nt = getattr(mat, "node_tree", None)
    if nt is not None and hasattr(nt, "nodes"):
        bsdf = next((n for n in nt.nodes if getattr(n, "type", "") == "BSDF_PRINCIPLED"), None)
        if bsdf is not None and "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (*base_color[:3], 1.0)
            if "Metallic" in bsdf.inputs:
                bsdf.inputs["Metallic"].default_value = float(metallic)
            if "Roughness" in bsdf.inputs:
                bsdf.inputs["Roughness"].default_value = float(roughness)
            if emit_strength > 0.0 and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(emit_strength)
                if "Emission Color" in bsdf.inputs:
                    bsdf.inputs["Emission Color"].default_value = (*base_color[:3], 1.0)
    return mat


def _build_box_mesh(bpy_mod, name, half_extents=(0.25, 0.2, 0.85)):
    mesh = bpy_mod.data.meshes.new(name)
    hx, hy, hz = half_extents
    verts = [
        (-hx, -hy, 0.0), (hx, -hy, 0.0), (hx, hy, 0.0), (-hx, hy, 0.0),
        (-hx, -hy, hz * 2.0), (hx, -hy, hz * 2.0), (hx, hy, hz * 2.0), (-hx, hy, hz * 2.0),
    ]
    faces = [
        (0, 1, 2, 3), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    if hasattr(mesh, "from_pydata"):
        mesh.from_pydata(verts, [], faces)
    if hasattr(mesh, "update"):
        mesh.update()
    return mesh


def _load_or_build_flamora(bpy_mod, scene, repo_root: Path):
    """Load Flamora .glb if available in assets/ or production/, else build stylized proxy rig."""
    for rel in FLAMORA_GLB_CANDIDATES:
        candidate = repo_root / rel
        if candidate.is_file() and hasattr(bpy_mod.ops, "import_scene") and hasattr(bpy_mod.ops.import_scene, "gltf"):
            before = set(getattr(o, "name", "") for o in scene.objects)
            bpy_mod.ops.import_scene.gltf(filepath=str(candidate))
            imported = [o for o in scene.objects if getattr(o, "name", "") not in before]
            for obj in imported:
                obj.pass_index = 7
                obj["atelier_id"] = "flamora_hero"
            rig = next((o for o in imported if getattr(o, "type", None) == "ARMATURE"), None)
            return {
                "source": "glb",
                "asset_path": str(rel),
                "rig": rig,
                "objects": imported,
                "materials": ["Flamora_Crimson_Mat"],
            }

    # Stylized proxy fallback (zero Object.type writes, safe rig.pose handling)
    arm_data = bpy_mod.data.armatures.new("Flamora_Armature") if hasattr(bpy_mod.data, "armatures") else None
    rig = bpy_mod.data.objects.new("Flamora_Hero_Rig", arm_data)
    scene.collection.objects.link(rig)
    rig.location = (0.0, 0.0, 0.0)
    rig.pass_index = 7
    rig["atelier_id"] = "flamora_hero"

    if arm_data is not None and hasattr(arm_data, "edit_bones"):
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

    crimson_mat = _ensure_material(bpy_mod, "Flamora_Crimson_Mat", (0.92, 0.12, 0.24), roughness=0.45, emit_strength=0.35)
    body_mesh = _build_box_mesh(bpy_mod, "Flamora_Hero_Mesh", (0.28, 0.22, 0.88))
    if crimson_mat is not None and hasattr(body_mesh, "materials"):
        body_mesh.materials.append(crimson_mat)
    hero_mesh_obj = bpy_mod.data.objects.new("Flamora_Crimson_Cloak", body_mesh)
    scene.collection.objects.link(hero_mesh_obj)
    hero_mesh_obj.location = (0.0, 0.0, 0.0)
    hero_mesh_obj.pass_index = 7
    hero_mesh_obj["atelier_id"] = "flamora_hero"

    return {
        "source": "stylized_proxy",
        "asset_path": None,
        "rig": rig,
        "objects": [rig, hero_mesh_obj],
        "materials": ["Flamora_Crimson_Mat"],
    }


def _build_squad_formation(bpy_mod, scene, count=10, radius=7.5):
    """Place stylized vanguard squad units in an AoT scouting ring around Flamora."""
    slate_mat = _ensure_material(bpy_mod, "Vanguard_Slate_Mat", (0.18, 0.22, 0.27), roughness=0.72)
    units = []
    for idx in range(count):
        ang = (2.0 * math.pi * idx) / max(1, count)
        r = radius if idx % 2 == 0 else radius * 1.45
        ux = math.cos(ang) * r
        uy = math.sin(ang) * r
        mesh = _build_box_mesh(bpy_mod, f"Vanguard_Unit_{idx+1:02d}_Mesh", (0.26, 0.38, 0.82))
        if slate_mat is not None and hasattr(mesh, "materials"):
            mesh.materials.append(slate_mat)
        obj = bpy_mod.data.objects.new(f"Vanguard_Unit_{idx+1:02d}", mesh)
        scene.collection.objects.link(obj)
        obj.location = (ux, uy, 0.0)
        obj.rotation_euler = (0.0, 0.0, ang + math.pi * 0.5)
        obj.pass_index = 1
        units.append(obj)
    return units


def build_crimson_vanguard_scene(
    out_dir=None,
    *,
    fps: int = 24,
    enable_exr: bool = True,
    seed: int = 42,
    save_blend: bool = True,
    bpm: float = 128.0,
):
    """Build the Wave 3 Even Roses Die — Crimson Vanguard (RC1) Render Bridge V5 scene."""
    import bpy

    fps = int(fps or 24)
    repo_root = Path(__file__).resolve().parent.parent

    if hasattr(bpy.ops, "wm") and hasattr(bpy.ops.wm, "read_factory_settings"):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.render.use_compositing = True

    # 1. Stylized Battlefield Terrain + Depth Fog
    from terrain.anime_battle import AnimeBattleTerrainSpec, AnimeDepthFogProfile
    from terrain.anime_battle_bpy import (
        apply_crater_and_decals_bpy,
        apply_depth_fog_to_scene_bpy,
        build_anime_battle_mesh_bpy,
    )

    terrain_spec = AnimeBattleTerrainSpec(
        width=90.0,
        length=90.0,
        grid_x=37,
        grid_y=37,
        arena_radius=20.0,
        seed=seed,
    )
    terrain_res = build_anime_battle_mesh_bpy(scene, terrain_spec, name="CrimsonVanguard_Terrain", step=1)
    apply_crater_and_decals_bpy(
        terrain_res["heightfield"],
        terrain_spec.width,
        terrain_spec.length,
        (0.0, 0.0),
        radius=5.0,
        depth=0.9,
        scene=scene,
        terrain_obj=terrain_res["object"],
    )
    apply_depth_fog_to_scene_bpy(scene, camera_eye=(0.0, -7.5, 2.2), profile=AnimeDepthFogProfile())

    if hasattr(bpy.data, "lights"):
        sun = bpy.data.lights.new("CrimsonVanguard_Sun", "SUN")
        sun.energy = 3.4
        sun_obj = bpy.data.objects.new("CrimsonVanguard_Sun", sun)
        sun_obj.rotation_euler = (0.62, 0.18, -0.72)
        scene.collection.objects.link(sun_obj)

    # 2. Load Flamora + 10-Unit Vanguard Squad Formation
    flamora = _load_or_build_flamora(bpy, scene, repo_root)
    squad_units = _build_squad_formation(bpy, scene, count=10, radius=7.5)

    # Guarded combat pose animation (never crashes if rig.pose is None)
    rig = flamora["rig"]
    pose = getattr(rig, "pose", None) if rig is not None else None
    pose_bones = getattr(pose, "bones", None) if pose is not None else None
    if rig is not None and pose_bones is not None and "upper_arm.R" in pose_bones:
        from animation.combat_motion import CombatTimingSpec
        from animation.combat_motion_bpy import apply_stepped_combat_curve_bpy
        apply_stepped_combat_curve_bpy(
            scene,
            rig,
            "upper_arm.R",
            (1.0, 0.0, 0.0),
            75.0,
            start_frame=1,
            end_frame=32,
            spec=CombatTimingSpec(hitstop_jitter=0.0),
            step_mode="twos",
        )

    # 3. Wave 3 AoT-Style Beat-Synced Rapid Cut Sequence (0.5s-1.2s shots, ~144-192 frames)
    raw_shots = [
        {"id": "shot-cv-01", "subject": None, "eye": [0.0, -5.5, 1.8], "aim": [0.0, 0.0, 1.3], "lens": 28.0, "seconds": 0.94, "movement": "aerial_dive", "start_altitude_m": 26.0, "transition": "cut"},
        {"id": "shot-cv-02", "subject": None, "eye": [1.4, -3.8, 1.5], "aim": [0.0, 0.0, 1.3], "lens": 50.0, "seconds": 0.50, "movement": "dutch_tilt", "target_roll_deg": 12.0, "transition": "whip_blur", "visual_mode": "bw_hero_isolation"},
        {"id": "shot-cv-03", "subject": None, "eye": [-2.2, -4.4, 1.5], "aim": [0.0, 0.0, 1.35], "lens": 35.0, "seconds": 0.94, "movement": "lateral_parallax_track", "direction": "right", "transition": "whip_blur", "visual_mode": "cool_tactical_hud"},
        {"id": "shot-cv-04", "subject": None, "eye": [2.2, -4.4, 1.5], "aim": [0.0, 0.0, 1.35], "lens": 35.0, "seconds": 0.94, "movement": "lateral_parallax_track", "direction": "left", "transition": "cut", "visual_mode": "warm_lateral_track"},
        {"id": "shot-cv-05", "subject": None, "eye": [0.4, -3.6, 1.55], "aim": [0.0, 0.0, 1.4], "lens": 40.0, "seconds": 0.50, "movement": "crash_zoom", "zoom_multiplier": 1.85, "transition": "whip_blur", "visual_mode": "cool_tactical_hud"},
        {"id": "shot-cv-06", "subject": None, "eye": [-2.0, -4.2, 1.55], "aim": [0.0, 0.0, 1.35], "lens": 35.0, "seconds": 0.94, "movement": "lateral_parallax_track", "direction": "right", "transition": "cut", "visual_mode": "warm_lateral_track"},
        {"id": "shot-cv-07", "subject": None, "eye": [1.8, -4.0, 1.6], "aim": [0.0, 0.0, 1.35], "lens": 42.0, "seconds": 0.94, "movement": "snap_orbit", "orbit_deg": 45.0, "transition": "whip_blur", "visual_mode": "cool_tactical_hud"},
        {"id": "shot-cv-08", "subject": None, "eye": [0.0, -4.8, 1.65], "aim": [0.0, 0.0, 1.3], "lens": 35.0, "seconds": 0.94, "movement": "match_cut_push", "transition": "crimson_flash", "visual_mode": "bw_hero_isolation"},
    ]
    base_plan = {"scene": "CrimsonVanguard", "location": "open_battlefield", "fps": fps, "audio": [], "shots": raw_shots}
    beat_plan = plan_beat_cuts(base_plan, bpm=bpm, min_sec=0.5, max_sec=1.2, loop_match=True)

    from studio.cinema import camera_for
    offset = 1
    first_cam = None
    for shot in beat_plan["shots"]:
        frames = camera_for(scene, shot, offset, fps)
        cam_obj = next((o for o in scene.objects if getattr(o, "name", "") == shot["id"]), None)
        if cam_obj is None and hasattr(scene.collection, "_objs"):
            cam_obj = next((o for o in scene.collection._objs if o.name == shot["id"]), None)
        if first_cam is None and cam_obj is not None:
            first_cam = cam_obj
        offset += frames

    if first_cam is not None:
        scene.camera = first_cam
    scene.frame_start = 1
    scene.frame_end = max(1, offset - 1)
    scene["wave3_beat_plan"] = json.dumps(beat_plan["beat_sync"])

    # 4. Compositor: Base Post-Processing + Monochrome Crimson Hero Isolation + Off-Face Tactical HUD
    tracker = VerticalSafeZoneTracker("vertical_social")
    face_proj = tracker.project_point((0.0, 0.0, 1.62), eye=(0.4, -3.6, 1.55), aim=(0.0, 0.0, 1.4), lens_mm=40.0)
    face_uv = (face_proj["u"], face_proj["v"]) if face_proj["in_front"] else (0.38, 0.42)
    hud_res = generate_tactical_hud_rgba(360, 640, face_uv=face_uv, squad_count=len(squad_units) + 1, hero_index=0)

    apply_post_processing(scene, "cinematic_anime")
    hero_meta = apply_hero_isolation_compositor(
        scene,
        hero_materials=flamora["materials"],
        hero_objects=[o.name for o in flamora["objects"]],
        hero_pass_index=7,
        env_mode="bw_high_contrast",
        use_cryptomatte=True,
    )
    hud_meta = attach_tactical_hud_to_compositor(scene, hud_res["rgba"], blend_alpha=0.88, name="CrimsonVanguard_Tactical_HUD")

    # 5. MultiLayer EXR Compositor Passes
    exr_configured = False
    exr_dir = (Path(out_dir) / "exr") if out_dir is not None else Path("exr")
    if enable_exr:
        try:
            from engine.render import configure_exr_passes
            configure_exr_passes(scene, exr_dir)
            exr_configured = True
        except Exception:
            exr_configured = False

    scene["atelier_wave3_preset"] = "crimson_vanguard"
    scene["atelier_render_bridge_ready"] = True

    qualification = {
        "schema": 1,
        "builder": "atelier-wave3-crimson-vanguard-v1",
        "project": "Even Roses Die",
        "scene": "CrimsonVanguard",
        "revision": "RC1",
        "preset": "crimson_vanguard",
        "fps": fps,
        "frame_start": int(scene.frame_start),
        "frame_end": int(scene.frame_end),
        "total_frames": int(scene.frame_end - scene.frame_start + 1),
        "resolution": [1080, 1920],
        "camera": getattr(scene.camera, "name", None),
        "flamora_source": flamora["source"],
        "squad_unit_count": len(squad_units),
        "shot_count": len(beat_plan["shots"]),
        "bpm": float(bpm),
        "loop_aligned": bool((beat_plan.get("beat_sync", {}).get("loop_seam") or {}).get("loop_aligned", False)),
        "hero_isolation": hero_meta,
        "tactical_hud": {
            **hud_meta,
            "face_clearance_ok": bool(hud_res["anchor"]["face_clearance_ok"]),
            "side": hud_res["anchor"]["side"],
        },
        "exr_configured": exr_configured,
    }

    if out_dir is not None:
        out_path = Path(out_dir).resolve()
        out_path.mkdir(parents=True, exist_ok=True)
        if hasattr(bpy.data, "images"):
            for img in (bpy.data.images.values() if isinstance(bpy.data.images, dict) else bpy.data.images):
                if not getattr(img, "packed_file", None) and hasattr(img, "pack"):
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
