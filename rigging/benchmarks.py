"""Rigging Forge 2.0 Benchmark Suite (§35) testing real Even Roses Die assets and visual proofs."""
import json
from math import radians
from pathlib import Path

import bpy
from mathutils import Euler, Vector
from PIL import Image, ImageDraw

from rigging.inspection import classify_mesh_regions, inspect_model, load_model_non_destructive
from rigging.performance_rig import (
    EnvironmentalInteractionRig,
    GazeController,
    HandPoseLibrary,
    LocomotionSolver,
    generate_lipsync_tracks,
    setup_facial_rig,
)
from rigging.skeleton import (
    AccessorySocketSystem,
    SecondaryMotionController,
    apply_semantic_skin_weights,
    generate_creature_skeleton,
    generate_humanoid_skeleton,
    rig_garments,
    rig_hair,
)
from rigging.validation import inspect_rig, repair_rig, roundtrip_export_verify


ERD_ROOT = Path(r"C:\Users\trey2\Desktop\Even Roses Die")
ROSERY_GLB = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets") / "rosery_rigged.glb"
KORDIAN_GLB = (ERD_ROOT / "KordianCharacter_20261212_image-to-3d-texture.glb" if (ERD_ROOT / "KordianCharacter_20261212_image-to-3d-texture.glb").is_file() else ERD_ROOT / "Meshy_AI_KordianCharacter_20261212_image-to-3d-texture.glb")
NOBLEMAN_GLB = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets") / "nobleman_rigged.glb"
HORSE_GLB = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets") / "horse_rigged.glb"


def _setup_render_stage(cam_loc=(0.0, -3.2, 1.05), cam_rot=(82.0, 0.0, 0.0)):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    world = bpy.data.worlds.new("RigBenchmarkWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.18, 0.24, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    g = bpy.context.active_object
    gm = bpy.data.materials.new("StageGround")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.24, 0.25, 0.28, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.72
    g.data.materials.append(gm)

    bpy.ops.object.light_add(type="AREA", location=(-2.5, -2.5, 3.2), rotation=(radians(55), 0, radians(-30)))
    bpy.context.active_object.data.energy = 260.0
    bpy.ops.object.light_add(type="AREA", location=(2.8, 2.2, 2.8), rotation=(radians(55), 0, radians(140)))
    bpy.context.active_object.data.energy = 180.0

    bpy.ops.object.camera_add(location=cam_loc, rotation=[radians(a) for a in cam_rot])
    scene.camera = bpy.context.active_object
    return scene


def _combine_strip(paths_with_labels, out_path):
    imgs = []
    for label, p in paths_with_labels:
        im = Image.open(p).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([8, 8, 420, 34], fill=(15, 18, 26))
        draw.text((16, 14), label, fill=(240, 244, 250))
        imgs.append(im)
    w, h = imgs[0].size
    canvas = Image.new("RGB", (w * len(imgs), h))
    for i, im in enumerate(imgs):
        canvas.paste(im, (i * w, 0))
    canvas.save(out_path)
    return str(out_path)


def run_all_benchmarks(out_dir=None, *, render_previews=True):
    """Execute Rigging Forge 2.0 benchmarks A-G against Even Roses Die models and procedural creatures."""
    out = Path(out_dir or r"C:\Users\trey2\Atelier\build\rigging-benchmarks").resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = {}

    # Benchmark A + C: Rosery (layered female dress/skirt + long hair + existing rig repair)
    if ROSERY_GLB.is_file():
        loaded = load_model_non_destructive(ROSERY_GLB, clear_scene=True)
        arm, meshes = loaded["armature"], loaded["meshes"]
        raw_inspect = inspect_model(arm, meshes)
        reg = classify_mesh_regions(meshes, arm)
        before_val = inspect_rig(arm, meshes, run_pose_tests=False)
        rep = repair_rig(arm, meshes)
        gar = rig_garments(arm, meshes, region_map=reg)
        hair = rig_hair(arm, meshes, hairstyle="long_layered")
        facial = setup_facial_rig(meshes, arm)
        sec = SecondaryMotionController(arm).bake_frames(1, 16)

        # Render Arm-Raise Pose proof with full head-to-boot framing
        if render_previews:
            scene = _setup_render_stage(cam_loc=(0.0, -3.8, 1.02), cam_rot=(86.0, 0.0, 0.0))
            for pb_name in ("upper_arm.L", "upper_arm.R", "clavicle.L"):
                pb = arm.pose.bones.get(pb_name)
                if pb:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler((0.0, 0.0, radians(45.0 if ".L" in pb_name else -45.0)), "XYZ")
            bpy.context.view_layer.update()
            p_rep = out / "_rosery_repaired_pose.png"
            scene.render.filepath = str(p_rep)
            bpy.ops.render.render(write_still=True)

        glb_check = roundtrip_export_verify(arm, meshes, out / "rosery_rigforge_v2.glb")
        results["benchmark_A_C_rosery"] = {
            "source": str(ROSERY_GLB),
            "anatomy": raw_inspect["anatomy"],
            "arm_skirt_leak_before": before_val["metrics"]["arm_skirt_leak_vertices"],
            "arm_skirt_leak_after": rep["after"]["metrics"]["arm_skirt_leak_vertices"],
            "garment_chains": list(gar["chains"].keys()),
            "hair_strands": list(hair["strands"].keys()),
            "facial_capability": facial["capability"],
            "secondary_baked": sec,
            "roundtrip": glb_check,
        }

    # Benchmark B + D + G: Unrigged Kordian + Nobleman dialogue/interaction
    if KORDIAN_GLB.is_file():
        loaded = load_model_non_destructive(KORDIAN_GLB, clear_scene=True)
        meshes = loaded["meshes"]
        inspect_k = inspect_model(None, meshes)
        reg_k = classify_mesh_regions(meshes)
        arm_k = generate_humanoid_skeleton(meshes, name="KordianRig2", tier="standard")
        sw = apply_semantic_skin_weights(meshes, arm_k, region_map=reg_k)
        repair_rig(arm_k, meshes)
        bpy.context.view_layer.update()
        gar_k = rig_garments(arm_k, meshes, region_map=reg_k)
        facial_k = setup_facial_rig(meshes, arm_k)
        wav_cand = ERD_ROOT / "Audio" / "Dialogue" / "03_baker_bread.wav"
        lip_k = generate_lipsync_tracks(meshes, arm_k, wav_path=wav_cand if wav_cand.is_file() else None, transcript="Even roses die in winter")
        gaze_k = GazeController(arm_k).look_at((1.2, -1.8, 1.55), frame=6)
        hand_k = HandPoseLibrary.apply_pose(arm_k, side="R", pose_name="hold_paper", frame=6)
        # Environmental interaction: pouch accessory + letter transfer to table
        bpy.ops.mesh.primitive_cube_add(size=0.14, location=(0, 0, 0))
        letter = bpy.context.active_object
        letter.name = "PropLetter"
        letter.scale = (1.2, 0.85, 0.08)
        bpy.ops.mesh.primitive_cube_add(size=0.8, location=(0.8, -0.7, 0.4))
        table = bpy.context.active_object
        table.name = "PropTable"
        inter = EnvironmentalInteractionRig(arm_k)
        inter.attach_prop_to_hand(letter, side="R", frame=4)
        rel_res = inter.release_prop_to_surface(letter, table, frame=10)
        sock = AccessorySocketSystem(arm_k).attach(bpy.data.objects.new("Satchel", None), "hip_pouch_R")

        val_k = inspect_rig(arm_k, meshes)
        if render_previews:
            scene = _setup_render_stage(cam_loc=(0.35, -3.8, 1.02), cam_rot=(85.0, 0.0, 4.0))
            bpy.context.scene.frame_set(6)
            p_k = out / "kordian_rigged_interaction.png"
            scene.render.filepath = str(p_k)
            bpy.ops.render.render(write_still=True)

        results["benchmark_B_D_G_kordian"] = {
            "source": str(KORDIAN_GLB),
            "had_source_rig": inspect_k["has_armature"],
            "skin_weights": sw,
            "garment_chains": list(gar_k["chains"].keys()),
            "facial_capability": facial_k["capability"],
            "lipsync_frames": lip_k["frames"],
            "gaze": gaze_k,
            "hand_pose": hand_k,
            "letter_release": rel_res,
            "accessory_socket": sock,
            "validation_status": val_k["status"],
        }

    # Benchmark E: Avian creature wing rig
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.28, location=(0, 0, 0.55))
    bird_body = bpy.context.active_object
    bird_body.scale = (2.6, 1.1, 0.45)
    bird_res = generate_creature_skeleton("bird", [bird_body], name="PhoenixRig2")
    arm_b = bird_res["armature"]
    apply_semantic_skin_weights([bird_body], arm_b)
    sec_b = SecondaryMotionController(arm_b).bake_frames(1, 12)
    results["benchmark_E_avian"] = {
        "supported": bird_res["supported"],
        "anatomy": bird_res["anatomy"],
        "bone_count": len(arm_b.data.bones),
        "has_wing_bones": any("wing_humerus" in b.name for b in arm_b.data.bones),
        "secondary_baked": sec_b,
    }

    # Benchmark F: Quadruped Horse rig
    if HORSE_GLB.is_file():
        loaded_h = load_model_non_destructive(HORSE_GLB, clear_scene=True)
        arm_h, meshes_h = loaded_h["armature"], loaded_h["meshes"]
        insp_h = inspect_model(arm_h, meshes_h, anatomy_hint="quadruped")
        val_h = inspect_rig(arm_h, meshes_h, run_pose_tests=False)
        loco_h = LocomotionSolver(arm_h).bake_cycle(mode="walk", start_frame=1, end_frame=12, travel=(0, -1.5, 0)) if arm_h else {}
        results["benchmark_F_quadruped"] = {
            "source": str(HORSE_GLB),
            "anatomy": insp_h["anatomy"],
            "bone_count": insp_h["bone_count"],
            "validation_status": val_h["status"],
            "locomotion": loco_h,
        }

    # Build combined 2-panel visual sheet if both renders ran
    if render_previews and (out / "_rosery_repaired_pose.png").is_file() and (out / "kordian_rigged_interaction.png").is_file():
        _combine_strip(
            [
                ("Rosery: Repaired Skirt + Hair + Pose", out / "_rosery_repaired_pose.png"),
                ("Kordian: New Rig + Gaze + Prop + Coat", out / "kordian_rigged_interaction.png"),
            ],
            out / "01_erd_character_benchmarks.png",
        )

    rep_path = out / "benchmark_report.json"
    rep_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
