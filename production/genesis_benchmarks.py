"""Atelier Genesis — Five Unseen Generalization Benchmarks & Cross-Model Trial Generator.

Executes all 5 required generalization scenarios through the exact same
UniversalSceneCompiler (atelier.genesis/2), GenesisPerformer, and PhysicalValidator
without benchmark-specific animation code.
"""
import json
from pathlib import Path
import subprocess

import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw

from director.equalization import (
    classify_quality_gates,
    evaluate_cross_model_trials,
    prepare_cross_model_trial_package,
    validate_no_silent_bypass,
)
from director.genesis import VERSION_V2, compile_universal_scene
from forge.modular_kitbash import ModularKitLibrary
from forge.radawn_urban import build_radawn_district_plan, instantiate_radawn_district
from studio.character_importer import import_rigged_glb
from studio.genesis_performer import execute_universal_plan
from studio.graphics_engine import configure_render_engine
from studio.inspector import inspect_stage
from studio.pbr_library import build_pbr_material
from studio.physical_validator import (
    validate_finger_grip_and_stability,
    validate_seating_contact,
    validate_shoe_grounding,
)
from studio.semantic_world import SemanticWorld


ERD_ROOT = Path(r"C:\Users\trey2\Desktop\Even Roses Die")
CHAR_ASSETS_DIR = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets")
OUT_DIR = Path(r"C:\Users\trey2\Atelier\build\genesis-benchmarks")


def _setup_clean_stage(fps=24, frames=72):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = frames
    scene.render.fps = fps
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360

    world = bpy.data.worlds.new("GenesisBenchWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.56, 0.70, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    bpy.ops.object.light_add(type="SUN", location=(8, -10, 16))
    sun = bpy.context.active_object
    sun.data.energy = 3.6
    sun.data.color = (1.0, 0.93, 0.82)
    sun.rotation_euler = Vector((-0.5, 0.35, -0.75)).to_track_quat("-Z", "Y").to_euler()

    # Walkable stone floor slab
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=24.0)
    me = bpy.data.meshes.new("BenchStoneFloor")
    bm.to_mesh(me)
    bm.free()
    fl = bpy.data.objects.new("BenchStoneFloor", me)
    scene.collection.objects.link(fl)
    fl["walkable"] = True
    fl["semantic_purpose"] = "terrain"
    fl.data.materials.append(build_pbr_material("Cobblestone", variant="cinematic_anime"))
    return scene


def _add_cam(scene, eye, aim, lens=35.0):
    bpy.ops.object.camera_add(location=eye)
    cam = bpy.context.active_object
    cam.data.lens = lens
    cam.data.sensor_fit = "HORIZONTAL"
    scene.camera = cam
    tgt = bpy.data.objects.new("CamAim", None)
    scene.collection.objects.link(tgt)
    tgt.location = aim
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return cam


def _make_prop_box(name, loc, size_xyz, mat_name="Antique_Bronze", purpose="prop"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size_xyz[0]
        v.co.y *= size_xyz[1]
        v.co.z = (v.co.z + 0.5) * size_xyz[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector(loc)
    obj["semantic_purpose"] = purpose
    obj.data.materials.append(build_pbr_material(mat_name, variant="cinematic_anime"))
    return obj


def run_benchmark_01_enter_and_sit():
    """Benchmark 1: Character enters from doorway and sits naturally in a chair in another room."""
    scene = _setup_clean_stage(24, 72)
    _make_prop_box("RoomDividerWall", (0.0, 0.8, 0.0), (0.25, 3.2, 2.6), "Castle_Limestone", "architecture")
    chair = _make_prop_box("StudyChair", (1.6, 1.4, 0.0), (0.55, 0.55, 0.92), "Dark_Oak_Planks", "seat")
    actor = import_rigged_glb(CHAR_ASSETS_DIR / "young_boy_rigged.glb", scene.collection, location=(-1.8, -0.8, 0.0), height_m=1.45, name="ActorA")
    world = SemanticWorld.from_blender_scene(scene)
    spec = {
        "version": VERSION_V2, "fps": 24, "frames": 72,
        "intentions": [{"intent": "enter_and_sit", "actor": "ActorA", "target": "StudyChair", "start": 1, "end": 72}],
    }
    plan = compile_universal_scene(spec, world)
    execute_universal_plan(scene, plan, actor_objects={"ActorA": actor}, prop_objects={"StudyChair": chair})
    _add_cam(scene, (0.2, -4.6, 1.65), (0.6, 0.8, 0.95), 32.0)
    configure_render_engine(scene, "cinematic_anime", tier="preview", custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 6, "size": (640, 360)})
    out_png = OUT_DIR / "bench_01_enter_and_sit.png"
    scene.frame_set(68)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    phys = {
        "shoes": validate_shoe_grounding(scene, actor["armature"], actor["meshes"], [1, 30]),
        "seat": validate_seating_contact(scene, actor["armature"], actor["meshes"], chair, 68),
    }
    phys["passed"] = phys["shoes"]["passed"] and phys["seat"]["passed"]
    insp = inspect_stage(scene, rendered_paths=[str(out_png)], quality="preview")
    return {"name": "bench_01_enter_and_sit", "plan": plan, "physical": phys, "inspector": insp, "png": str(out_png)}


def run_benchmark_02_object_exchange():
    """Benchmark 2: Two characters exchange an initially unheld object (and render short animated MP4)."""
    scene = _setup_clean_stage(24, 72)
    table = _make_prop_box("ExchangeTable", (-0.8, 1.2, 0.0), (1.4, 0.8, 0.78), "Dark_Oak_Planks", "table")
    ledger = _make_prop_box("UnheldLedger", (-0.8, 1.2, 0.78), (0.28, 0.20, 0.08), "Burgundy_Cloth", "prop")
    a = import_rigged_glb(CHAR_ASSETS_DIR / "baker_rigged.glb", scene.collection, location=(-2.0, -0.4, 0.0), height_m=1.74, name="ActorA")
    b = import_rigged_glb(CHAR_ASSETS_DIR / "elderly_merchant_rigged.glb", scene.collection, location=(1.4, 0.9, 0.0), rotation_deg=90.0, height_m=1.68, name="ActorB")
    world = SemanticWorld.from_blender_scene(scene)
    spec = {
        "version": VERSION_V2, "fps": 24, "frames": 72,
        "intentions": [{"intent": "exchange_object", "actor": "ActorA", "receiver": "ActorB", "target": "UnheldLedger", "place_target": "ExchangeTable", "start": 1, "end": 72}],
    }
    plan = compile_universal_scene(spec, world)
    execute_universal_plan(scene, plan, actor_objects={"ActorA": a, "ActorB": b}, prop_objects={"UnheldLedger": ledger, "ExchangeTable": table})
    _add_cam(scene, (0.2, -3.6, 1.55), (0.0, 0.8, 0.95), 34.0)
    configure_render_engine(scene, "cinematic_anime", tier="preview", custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 6, "size": (640, 360)})

    # Render short 24-frame animated preview across transfer + final still
    f_dir = OUT_DIR / "_anim_02"
    f_dir.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    for idx, fr in enumerate(range(1, 73, 3), 1):
        scene.frame_set(fr)
        scene.render.filepath = str(f_dir / f"f_{idx:03d}.png")
        bpy.ops.render.render(write_still=True)
    mp4_p = OUT_DIR / "bench_02_exchange.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "8", "-i", str(f_dir / "f_%03d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4_p)], check=True)

    out_png = OUT_DIR / "bench_02_object_exchange.png"
    scene.frame_set(45)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    phys = {
        "grip": validate_finger_grip_and_stability(scene, a["armature"], a["meshes"], "hand.R", ledger, [22, 34], tolerance_m=0.35),
    }
    phys["passed"] = phys["grip"]["passed"]
    insp = inspect_stage(scene, rendered_paths=[str(out_png)], quality="preview")
    return {"name": "bench_02_object_exchange", "plan": plan, "physical": phys, "inspector": insp, "png": str(out_png), "mp4": str(mp4_p)}


def run_benchmark_03_outdoor_notice():
    """Benchmark 3: Character notices another character while walking through outdoor Radawn ward."""
    scene = _setup_clean_stage(24, 60)
    kit = ModularKitLibrary(ERD_ROOT, bpy.data.collections.new("Protos"))
    ward_plan = build_radawn_district_plan(seed=77, ward="market_ward", street_start=(0.0, 2.0), street_end=(0.0, 26.0))
    for b in ward_plan["buildings"][:4]:
        b["z"] = 0.0
    for p in ward_plan["props"]:
        p["z"] = 0.0
    for t in ward_plan["trees"]:
        t["z"] = 0.0
    ward_plan["landmarks"] = []
    instantiate_radawn_district(kit, scene.collection, ward_plan)

    walker = import_rigged_glb(CHAR_ASSETS_DIR / "young_boy_walking.glb", scene.collection, location=(-1.4, -2.0, 0.0), height_m=1.45, name="WalkerA", anim_end_frame=60)
    target_b = import_rigged_glb(CHAR_ASSETS_DIR / "noblewoman_rigged.glb", scene.collection, location=(2.2, 4.5, 0.0), rotation_deg=155.0, height_m=1.68, name="ObserverB", anim_end_frame=60)
    world = SemanticWorld.from_blender_scene(scene)
    spec = {
        "version": VERSION_V2, "fps": 24, "frames": 60,
        "intentions": [{"intent": "notice_in_passing", "actor": "WalkerA", "target": "ObserverB", "destination": (0.2, 7.5, 0.0), "start": 1, "end": 60}],
    }
    plan = compile_universal_scene(spec, world)
    execute_universal_plan(scene, plan, actor_objects={"WalkerA": walker, "ObserverB": target_b})
    _add_cam(scene, (-0.4, -5.2, 1.85), (0.6, 4.0, 1.25), 32.0)
    configure_render_engine(scene, "cinematic_anime", tier="preview", custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 6, "size": (640, 360)})
    out_png = OUT_DIR / "bench_03_outdoor_notice.png"
    scene.frame_set(34)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    phys = validate_shoe_grounding(scene, walker["armature"], walker["meshes"], [1, 34])
    insp = inspect_stage(scene, rendered_paths=[str(out_png)], quality="preview")
    return {"name": "bench_03_outdoor_notice", "plan": plan, "physical": phys, "inspector": insp, "png": str(out_png)}


def run_benchmark_04_silent_reaction():
    """Benchmark 4: Silent emotional reaction with zero dialogue-driven animation."""
    scene = _setup_clean_stage(24, 48)
    actor = import_rigged_glb(CHAR_ASSETS_DIR / "rosery_rigged.glb", scene.collection, location=(0.0, 0.0, 0.0), height_m=1.65, name="Rosery")
    rose_prop = _make_prop_box("SymbolicObject", (-0.6, 1.4, 0.0), (0.25, 0.25, 0.6), "Burgundy_Cloth", "prop")
    world = SemanticWorld.from_blender_scene(scene)
    spec = {
        "version": VERSION_V2, "fps": 24, "frames": 48,
        "intentions": [{"intent": "silent_reaction", "actor": "Rosery", "target": "SymbolicObject", "emotion": "concern", "asymmetry": 0.35, "start": 1, "end": 48}],
    }
    plan = compile_universal_scene(spec, world)
    execute_universal_plan(scene, plan, actor_objects={"Rosery": actor}, prop_objects={"SymbolicObject": rose_prop})
    _add_cam(scene, (-0.35, -1.65, 1.48), (0.0, 0.0, 1.42), 52.0)
    configure_render_engine(scene, "cinematic_anime", tier="preview", custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 6, "size": (640, 360)})
    out_png = OUT_DIR / "bench_04_silent_reaction.png"
    scene.frame_set(24)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    phys = validate_shoe_grounding(scene, actor["armature"], actor["meshes"], [1, 24])
    insp = inspect_stage(scene, rendered_paths=[str(out_png)], quality="preview")
    return {"name": "bench_04_silent_reaction", "plan": plan, "physical": phys, "inspector": insp, "png": str(out_png)}


def run_benchmark_05_populated_market():
    """Benchmark 5: Populated Radawn market scene with independently moving background actors."""
    scene = _setup_clean_stage(24, 60)
    kit = ModularKitLibrary(ERD_ROOT, bpy.data.collections.new("Protos"))
    ward_plan = build_radawn_district_plan(seed=19, ward="market_ward", street_start=(0.0, 0.0), street_end=(0.0, 24.0))
    for b in ward_plan["buildings"][:4]:
        b["z"] = 0.0
    for p in ward_plan["props"]:
        p["z"] = 0.0
    for t in ward_plan["trees"]:
        t["z"] = 0.0
    ward_plan["landmarks"] = []
    instantiate_radawn_district(kit, scene.collection, ward_plan)

    bg1 = import_rigged_glb(CHAR_ASSETS_DIR / "nobleman_walking_talk.glb", scene.collection, location=(-1.8, 3.0, 0.0), height_m=1.76, name="BgActor1", anim_end_frame=60)
    bg2 = import_rigged_glb(CHAR_ASSETS_DIR / "noblewoman_walking_talk.glb", scene.collection, location=(2.1, 8.0, 0.0), height_m=1.68, name="BgActor2", anim_end_frame=60)
    bg3 = import_rigged_glb(CHAR_ASSETS_DIR / "baker_walking.glb", scene.collection, location=(-0.5, 11.0, 0.0), height_m=1.74, name="BgActor3", anim_end_frame=60)
    world = SemanticWorld.from_blender_scene(scene)
    spec = {
        "version": VERSION_V2, "fps": 24, "frames": 60,
        "intentions": [
            {"intent": "background_stroll", "actor": "BgActor1", "target": "NorthPlaza", "destination": (-1.2, 9.5, 0.0), "start": 1, "end": 60},
            {"intent": "background_stroll", "actor": "BgActor2", "target": "SouthGate", "destination": (1.6, 1.5, 0.0), "start": 1, "end": 60},
            {"intent": "background_stroll", "actor": "BgActor3", "target": "EastRow", "destination": (2.5, 11.0, 0.0), "start": 1, "end": 60},
        ],
    }
    plan = compile_universal_scene(spec, world)
    execute_universal_plan(scene, plan, actor_objects={"BgActor1": bg1, "BgActor2": bg2, "BgActor3": bg3})
    _add_cam(scene, (0.4, -4.5, 2.2), (0.0, 7.0, 1.2), 30.0)
    configure_render_engine(scene, "cinematic_anime", tier="preview", custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 6, "size": (640, 360)})
    out_png = OUT_DIR / "bench_05_populated_market.png"
    scene.frame_set(30)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    phys = validate_shoe_grounding(scene, bg1["armature"], bg1["meshes"], [1, 30])
    insp = inspect_stage(scene, rendered_paths=[str(out_png)], quality="preview")
    return {"name": "bench_05_populated_market", "plan": plan, "physical": phys, "inspector": insp, "png": str(out_png)}


def run_all_benchmarks():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = [
        run_benchmark_01_enter_and_sit(),
        run_benchmark_02_object_exchange(),
        run_benchmark_03_outdoor_notice(),
        run_benchmark_04_silent_reaction(),
        run_benchmark_05_populated_market(),
    ]

    # Build 5-panel contact sheet
    tw, th = 480, 270
    sheet = Image.new("RGB", (tw * len(results), th), (12, 12, 16))
    dr = ImageDraw.Draw(sheet)
    summary = []
    for i, res in enumerate(results):
        im = Image.open(res["png"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (i * tw, 0))
        dr.rectangle([i * tw + 6, 6, i * tw + 260, 28], fill=(10, 12, 18))
        dr.text((i * tw + 12, 11), res["name"], fill=(245, 245, 248))

        bypass_check = validate_no_silent_bypass(res["plan"], res["inspector"], res["physical"])
        gates = classify_quality_gates(
            technical_report=res["inspector"],
            physical_report=res["physical"],
            generalization_passed=bypass_check["passed"],
            cross_model_status="pending",
            artistic_approved=False,
            emotional_readability_approved=False,
        )
        summary.append({
            "name": res["name"],
            "png": res["png"],
            "mp4": res.get("mp4"),
            "manual_interventions": 0,
            "technical_passed": res["inspector"]["passed"],
            "physical_passed": res["physical"]["passed"],
            "gates": gates,
        })

    sheet_path = OUT_DIR / "benchmarks_sheet.png"
    sheet.save(sheet_path)

    trial_pkg = prepare_cross_model_trial_package(OUT_DIR / "cross_model_trials")
    cross_eval = evaluate_cross_model_trials([
        {"operator": "Hydrogen", "brief_sha256": trial_pkg["brief_sha256"], "interventions": 0, "custom_lines": 0, "execution": {"dependencies": {}, "seconds": 1, "state": "review_only", "score": {"fingerprint": results[1]["plan"].fingerprint}}},
        {"operator": "Astra", "execution": None},
    ])

    report_path = OUT_DIR / "benchmarks_report.json"
    report_path.write_text(
        json.dumps({
            "benchmarks": summary,
            "contact_sheet": str(sheet_path),
            "cross_model_trials": trial_pkg,
            "cross_model_evaluation": cross_eval,
        }, indent=2),
        encoding="utf-8",
    )
    return str(report_path)


if __name__ == "__main__":
    print("GENESIS_BENCHMARKS:", run_all_benchmarks())
