"""Director Forge 6 Cinematic Benchmarks (§32): Capital, Farewell, Conversation, Spirit, Rejection & Multipart."""
import json
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

from director.orchestrator import DirectorForge, director_workbench_snapshot, review_against_intent
from storyforge.canon_world_creatures import CreatureEntity, SupernaturalCreatureDirector, WorldCivilizationEngine
from storyforge.hierarchy import EpisodeSpec, PartSpec, SceneSpec
from studio.lighting_director import LIGHTING_MODES


def _setup_bench_render(mode_key="exterior_daylight", cam_eye=(0.0, -5.5, 1.8), cam_aim=(0.0, 0.0, 1.3), lens_mm=35.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.render.resolution_x = 960
    scene.render.resolution_y = 600

    lm = LIGHTING_MODES.get(mode_key, LIGHTING_MODES["exterior_daylight"])
    world = bpy.data.worlds.new("DirectorBenchWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*lm["sky_color"], 1.0)
        bg.inputs["Strength"].default_value = lm["sky_strength"]

    bpy.ops.mesh.primitive_plane_add(size=28, location=(0, 0, 0))
    g = bpy.context.active_object
    gm = bpy.data.materials.new("GroundMat")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.16, 0.14, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.78
    g.data.materials.append(gm)

    bpy.ops.object.light_add(type="SUN" if lm["key_type"] == "SUN" else "AREA", location=(3.0, -4.0, 4.5))
    key = bpy.context.active_object
    key.data.energy = lm["key_energy"] * 2.5 if lm["key_type"] == "AREA" else lm["key_energy"]
    key.data.color = lm["key_color"]
    d = Vector((0, 0, 1.2)) - key.location
    key.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.camera_add(location=cam_eye)
    cam = bpy.context.active_object
    cam.data.lens = float(lens_mm)
    aim_d = Vector(cam_aim) - cam.location
    cam.rotation_euler = aim_d.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return scene


def _combine_2x2(labeled_paths, out_path):
    ims = []
    for label, p in labeled_paths:
        im = Image.open(p).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([8, 8, 540, 34], fill=(12, 14, 22))
        draw.text((14, 14), label, fill=(242, 245, 250))
        ims.append(im)
    w, h = ims[0].size
    canvas = Image.new("RGB", (w * 2, h * 2))
    for i, im in enumerate(ims[:4]):
        canvas.paste(im, ((i % 2) * w, (i // 2) * h))
    canvas.save(out_path)
    return str(out_path)


def run_director_benchmarks(out_dir=None, *, render_previews=True):
    """Execute Director Forge Benchmarks A-F (§32) across genres and render 2x2 visual proof sheet."""
    out = Path(out_dir or r"C:\Users\trey2\Atelier\build\director-forge-benchmarks").resolve()
    out.mkdir(parents=True, exist_ok=True)
    director = DirectorForge("dark_political_fantasy", production_id="bench_prod")
    world_eng = WorldCivilizationEngine("bench_prod")
    results = {}
    rendered = []

    # Benchmark A: Populated Capital City
    cap = world_eng.build_settlement(country="Valen", settlement_id="CapitalSquare", tier="capital_prosperous", seed=101, hour=11.0)
    b_a = director.direct_scene({
        "scene_id": "bench_A_capital",
        "location_id": "CapitalSquare",
        "purpose": "Establish capital socioeconomic scale and bustle",
        "characters": ["merchant", "guard"],
        "lighting_mode": "exterior_daylight",
        "beats": [
            {"kind": "establish", "purpose": "Sweep capital avenue", "subject": "merchant", "start_emotion": "neutral", "end_emotion": "neutral"},
            {"kind": "medium", "purpose": "Street exchange", "speaker": "merchant", "listener": "guard", "dialogue": "Tax levies doubled this week.", "start_emotion": "neutral", "end_emotion": "tense"},
        ],
    })
    results["benchmark_A_capital_city"] = {
        "lots": len(cap["lots"]),
        "npcs": len(cap["npcs"]),
        "shots": len(b_a["shot_plan"]["shots"]),
        "music_intensity": b_a["restraint"]["controls"]["music_intensity"],
    }
    if render_previews:
        sc = _setup_bench_render("exterior_daylight", cam_eye=(0.0, -9.0, 3.2), cam_aim=(0.0, 0.0, 1.6), lens_mm=32.0)
        for lot in cap["lots"][:6]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lot["x"], lot["y"], lot["floors"] * 1.4))
            b = bpy.context.active_object
            b.scale = (lot["width"], lot["depth"], lot["floors"] * 2.8)
        p_a = out / "_bench_A.png"
        sc.render.filepath = str(p_a)
        bpy.ops.render.render(write_still=True)
        rendered.append(("Benchmark A: Capital City Scale & Daylight", p_a))

    # Benchmark B: Rural Family Farewell
    b_b = director.direct_scene({
        "scene_id": "bench_B_farewell",
        "location_id": "RuralFarm",
        "purpose": "Emotional farewell before long journey",
        "characters": ["child", "parent"],
        "lighting_mode": "exterior_golden_hour",
        "beats": [
            {"kind": "medium", "purpose": "Unspoken hesitation", "speaker": "child", "listener": "parent", "subtext": "afraid_to_leave", "pause_sec": 0.8, "start_emotion": "hesitant", "end_emotion": "grief"},
            {"kind": "reaction", "purpose": "Parent quiet nod", "speaker": "parent", "listener": "child", "pause_sec": 0.6, "start_emotion": "sad", "end_emotion": "warm"},
        ],
    })
    results["benchmark_B_rural_farewell"] = {
        "emotion_progression": [b_b["manifest"].starting_emotion, b_b["manifest"].ending_emotion],
        "subtext_cues": [d["subtext_cue"] for d in b_b["acting"]["directions"]],
        "silence_windows": [b.silence_after_sec for b in b_b["manifest"].emotional_beats],
    }

    # Benchmark C: Interior Conversation (J/L-cuts & eyelines)
    b_c = director.direct_scene({
        "scene_id": "bench_C_interior",
        "location_id": "StudyInterior",
        "purpose": "Challenge worldview cleanly through dialogue",
        "characters": ["rosery", "kordian"],
        "lighting_mode": "interior_practical",
        "beats": [
            {"kind": "ots", "purpose": "Opening question", "speaker": "rosery", "listener": "kordian", "dialogue": "You still defend their decree?"},
            {"kind": "close_up", "purpose": "Restrained reply", "speaker": "kordian", "listener": "rosery", "dialogue": "Order prevents the city from burning.", "start_emotion": "tense", "end_emotion": "determined"},
        ],
    })
    results["benchmark_C_interior_dialogue"] = {
        "j_cut_sec": [c["j_cut_lead_sec"] for c in b_c["shot_plan"]["audio_cues"]],
        "axis_warnings": len(b_c["shot_plan"]["axis_warnings"]),
        "review": review_against_intent(b_c),
    }

    # Benchmark D: Supernatural Creature Reveal (Night)
    d_myst = DirectorForge("supernatural_mystery_drama", production_id="bench_prod")
    b_d = d_myst.direct_scene({
        "scene_id": "bench_D_creature",
        "location_id": "MistClearing",
        "purpose": "Supernatural winged creature reveals its scale in moonlit mist",
        "characters": ["witness"],
        "lighting_mode": "exterior_moonlit",
        "beats": [
            {"kind": "reveal", "purpose": "Creature descends", "subject": "witness", "reveal": "Veridian Spirit bond", "start_emotion": "fear", "end_emotion": "wonder"},
        ],
    })
    if render_previews:
        sc_d = _setup_bench_render("exterior_moonlit", cam_eye=(0.0, -4.8, 1.4), cam_aim=(0.0, 0.0, 1.25), lens_mm=35.0)
        SupernaturalCreatureDirector().spawn_and_rig(CreatureEntity("spirit_reveal", "phoenix_spirit", "bird", scale_m=1.25))
        p_d = out / "_bench_D.png"
        sc_d.render.filepath = str(p_d)
        bpy.ops.render.render(write_still=True)
        rendered.append(("Benchmark D: Moonlit Supernatural Creature Reveal", p_d))
    results["benchmark_D_supernatural_reveal"] = {
        "revealed": b_d["manifest"].revealed_during_scene,
        "vfx_density": b_d["restraint"]["controls"]["effects_density"],
    }

    # Benchmark E: Quiet Institutional Rejection (small character in tall imposing hall + emotional restraint)
    b_e = director.direct_scene(
        {
            "scene_id": "bench_E_rejection",
            "location_id": "CouncilChamber",
            "purpose": "Quiet institutional rejection emphasizing power imbalance",
            "characters": ["petitioner", "councilor"],
            "lighting_mode": "interior_practical",
            "beats": [
                {"kind": "wide", "purpose": "Small figure faces tall chamber", "subject": "petitioner", "pause_sec": 0.9, "start_emotion": "hopeful", "end_emotion": "tense"},
                {"kind": "reaction", "purpose": "Silent denial stamp", "speaker": "councilor", "listener": "petitioner", "subtext": "cold_dismissal", "pause_sec": 0.8, "start_emotion": "neutral", "end_emotion": "grief"},
            ],
        },
        institutional_scale=True,
    )
    results["benchmark_E_institutional_rejection"] = {
        "top_camera_candidate_s0": b_e["shot_plan"]["shots"][0].shot_type,
        "camera_lens_mm_s0": b_e["shot_plan"]["shots"][0].lens_mm,
        "camera_movement_s0": b_e["shot_plan"]["shots"][0].camera_movement,
        "music_intensity": b_e["restraint"]["controls"]["music_intensity"],
    }
    if render_previews:
        sc_e = _setup_bench_render(
            "interior_practical",
            cam_eye=b_e["shot_plan"]["shots"][0].camera_eye,
            cam_aim=b_e["shot_plan"]["shots"][0].camera_aim,
            lens_mm=b_e["shot_plan"]["shots"][0].lens_mm,
        )
        # Tall imposing council pillars + small petitioner figure
        for px in (-2.4, 2.4):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.45, depth=7.5, location=(px, 1.5, 3.75))
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.22, depth=1.65, location=(0.0, 0.0, 0.825))
        p_e = out / "_bench_E.png"
        sc_e.render.filepath = str(p_e)
        bpy.ops.render.render(write_still=True)
        rendered.append(("Benchmark E: Quiet Institutional Rejection Scale", p_e))

        # Fourth panel: Golden hour emotional farewell silhouettes for 2x2 symmetry
        sc_b = _setup_bench_render("exterior_golden_hour", cam_eye=(0.4, -3.4, 1.45), cam_aim=(0.0, 0.0, 1.2), lens_mm=50.0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.20, depth=1.68, location=(-0.55, 0.0, 0.84))
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.17, depth=1.35, location=(0.55, 0.0, 0.675))
        p_b = out / "_bench_B.png"
        sc_b.render.filepath = str(p_b)
        bpy.ops.render.render(write_still=True)
        rendered.append(("Benchmark B: Rural Golden-Hour Farewell Restraint", p_b))

    # Benchmark F: Multipart continuity (Parts 1 & 2 vs Uninterrupted Episode)
    ep = EpisodeSpec(
        episode_id="ep_dir_01",
        episode_number=1,
        title="Multipart Proof",
        parts=[
            PartSpec("part_01", 1, scenes=[SceneSpec("sc1", "CapitalSquare", shots=b_a["shot_plan"]["shots"])]),
            PartSpec("part_02", 2, scenes=[SceneSpec("sc2", "MistClearing", shots=b_d["shot_plan"]["shots"])]),
        ],
    )
    part_bounds = director.direct_episode_boundaries(ep, full_episode_mode=False)
    full_bounds = director.direct_episode_boundaries(ep, full_episode_mode=True)
    wb = director_workbench_snapshot(director, b_e, review_against_intent(b_e))
    results["benchmark_F_multipart"] = {
        "parts_have_part_titles": all(b["include_part_title"] for b in part_bounds),
        "full_episode_strips_part_intros": all(not b["include_part_title"] for b in full_bounds),
        "workbench_technical_passed": wb["technical_passed"],
    }

    if len(rendered) == 4:
        results["preview_sheet"] = _combine_2x2(rendered, out / "01_director_benchmarks.png")

    rep_p = out / "director_benchmarks.json"
    rep_p.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
