"""Part IX Visual Validation Suite (§51-56) for Effects Forge & Intensity Forge."""
import json
from math import cos, radians, sin
from pathlib import Path
import shutil
import subprocess
import time
import wave

import bpy
from mathutils import Vector
import numpy as np
from PIL import Image, ImageDraw

from engine.spec import ROOT
from forge.engine import ArchitectureForge
from forge.styles import build_archetype_spec
from studio.acceptance_master import _spawn_character_into_scene
from studio.effects_forge import EffectDefinition, EffectsForge, GlobalWindField, SharedSceneState, inspect_effects_stage
from studio.graphics_engine import configure_render_engine
from studio.intensity_forge import CharacterEmotionalState, IntensityForge, analyze_narrative_beats, inspect_intensity_timeline
from studio.lighting_director import LightingDirector
from studio.pbr_library import ensure_mesh_uvs, get_permanent_pbr_material
from studio.pipeline_integration import configure_post_passes, integrate_characters_environment, sync_environmental_effects
from studio.visual_dna import build_visual_dna
from terrain.vegetation import build_procedural_shrub, build_procedural_tree


def _aim_cam(cam, loc, target, lens=34.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = float(lens)


def _stitch(pairs, out_path, cols=2):
    ims = []
    for p, lbl in pairs:
        if Path(p).is_file():
            with Image.open(p) as im:
                ims.append((im.convert("RGB"), lbl))
    if not ims:
        return None
    w, h = ims[0][0].size
    rows = (len(ims) + cols - 1) // cols
    canvas = Image.new("RGB", (w * cols, h * rows), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    for idx, (im, lbl) in enumerate(ims):
        r, c = divmod(idx, cols)
        canvas.paste(im.resize((w, h)) if im.size != (w, h) else im, (c * w, r * h))
        draw.rectangle((c * w + 8, r * h + 8, c * w + 16 + len(lbl) * 7, r * h + 28), fill=(12, 12, 16))
        draw.text((c * w + 12, r * h + 12), lbl, fill=(242, 242, 246))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)


def _write_scene_audio(wav_path, dur=2.0, sr=22050):
    n = int(dur * sr)
    t = np.linspace(0.0, dur, n, endpoint=False)
    rng = np.random.default_rng(19)
    # Soft contemplative chord pad + breeze
    pad = 0.04 * (np.sin(2 * np.pi * 220 * t) + 0.6 * np.sin(2 * np.pi * 329.6 * t)) * np.exp(-t * 0.25)
    wind = np.convolve(rng.normal(0.0, 0.025, n), np.ones(28) / 28.0, mode="same")
    pcm = np.clip((pad + wind) * 24000.0, -32760, 32760).astype(np.int16)
    p = Path(wav_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return str(p)


def render_env_sim_test(out_dir):
    """§51 Complete environment with SIACE building, trees/grass, character, water, smoke, wind & particles."""
    dna = build_visual_dna("fx_env_sim", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render_engine(scene, profile=prof, tier="preview")

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=14, size=26.0, location=(0, 0, 0))
    gnd = bpy.context.active_object
    ensure_mesh_uvs(gnd, scale=0.65)
    gnd.data.materials.append(get_permanent_pbr_material("grass", variant="painterly_anime", profile=prof))

    forge = ArchitectureForge(scene=scene)
    spec = build_archetype_spec("cottage", visual_dna=dna, seed=14)
    forge.generate(spec, origin=(-5.5, 4.2), quality="preview")

    wind = GlobalWindField(speed=1.35, direction_deg=35.0, gust_strength=0.45)
    fx = EffectsForge(scene=scene, visual_dna=dna)
    fx.build_animated_water_surface("CourtyardFountain", location=(2.2, 1.5, 0.04), size=(3.4, 3.4), kind="fountain", wind_field=wind)
    fx.build_fire_or_smoke_effect(EffectDefinition("chimney_smoke", "environmental", "smoke", source_location=[-5.5, 4.2, 5.2], scale=1.1, intensity=0.75), wind_field=wind)
    fx.spawn_particle_emitter(EffectDefinition("autumn_leaves", "environmental", "leaves", source_location=[0.0, 0.0, 1.2], intensity=0.65, scale=1.2), extent=(12.0, 10.0, 3.8), wind_field=wind)

    tree = build_procedural_tree("deciduous", season="autumn", seed=22, visual_dna=dna)
    scene.collection.objects.link(tree)
    tree.location = (5.0, 3.5, 0.0)
    shrub = build_procedural_shrub("fern", seed=23, visual_dna=dna)
    scene.collection.objects.link(shrub)
    shrub.location = (3.6, 0.6, 0.0)

    rig, _ = _spawn_character_into_scene(scene, location=(-1.0, -1.5, 0.0), yaw_deg=-20.0)
    cam = bpy.data.objects.new("EnvCam", bpy.data.cameras.new("EnvCam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    _aim_cam(cam, (3.2, -10.5, 3.4), (-1.2, 1.8, 2.0), lens=32.0)
    LightingDirector(scene).build_rig("EnvKey", mode="exterior_golden_hour", profile=prof, camera=cam)
    integrate_characters_environment(scene, dna, terrain=lambda x, y: 0.0)

    assert inspect_effects_stage(scene)["passed"]
    out_img = Path(out_dir) / "01_env_sim_wind_water_smoke.png"
    scene.render.filepath = str(out_img)
    bpy.ops.render.render(write_still=True)
    return str(out_img)


def render_weather_continuity_test(out_dir):
    """§52 Clear-to-rain continuity across camera angles with shared wetness darkening & rain streaks."""
    dna = build_visual_dna("fx_weather", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    panels = []
    for cond, light_m, wet_val in (("Clear Street", "exterior_daylight", 0.0), ("Rain Transition (Wet Cobble + Rain)", "exterior_overcast", 0.85)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        configure_render_engine(scene, profile=prof, tier="preview")

        bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=14, size=24.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        ensure_mesh_uvs(gnd, scale=0.65)
        gnd.data.materials.append(get_permanent_pbr_material("cobble", variant="painterly_anime", profile=prof))

        forge = ArchitectureForge(scene=scene)
        forge.generate(build_archetype_spec("shop", visual_dna=dna, seed=31), origin=(-4.8, 3.8), quality="preview")
        fx = EffectsForge(scene=scene, visual_dna=dna)
        fx.build_animated_water_surface("RoadPuddle", location=(0.5, -0.8, 0.03), size=(3.2, 2.2), kind="puddle")
        if wet_val > 0.2:
            fx.spawn_particle_emitter(EffectDefinition("storm_rain", "weather", "rain", source_location=[0, 0, 0.5], intensity=0.95, scale=1.2), extent=(12, 10, 5.5))

        rig, _ = _spawn_character_into_scene(scene, location=(-0.5, -1.8, 0.0), yaw_deg=15.0)
        cam = bpy.data.objects.new("WCam", bpy.data.cameras.new("WCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        _aim_cam(cam, (2.5, -7.8, 2.4), (-1.2, 0.8, 1.4), lens=34.0)
        LightingDirector(scene).build_rig("WKey", mode=light_m, profile=prof, camera=cam)
        sync_environmental_effects(scene, dna, weather="rain" if wet_val > 0 else "clear", wetness=wet_val, wind_speed=1.1 if wet_val > 0 else 0.25)
        integrate_characters_environment(scene, dna, terrain=lambda x, y: 0.0)

        p = Path(out_dir) / f"_tmp_weather_{int(wet_val*10)}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panels.append((p, cond))
    out = _stitch(panels, Path(out_dir) / "02_weather_continuity_clear_to_rain.png", cols=2)
    for p, _ in panels:
        p.unlink(missing_ok=True)
    return out


def render_visual_dna_fx_compatibility(out_dir):
    """§55 Comparable water, fire, and petal effects rendered under Cinematic Anime vs Illustrative Toon Visual DNA."""
    panels = []
    for style_k, lbl in (("cinematic_anime", "Visual DNA: Cinematic Anime"), ("illustrative_toon", "Visual DNA: Illustrative Toon")):
        dna = build_visual_dna(f"fx_dna_{style_k}", base_style=style_k)
        prof = dna.to_art_direction_profile()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        configure_render_engine(scene, profile=prof, tier="preview")

        bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=20.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        ensure_mesh_uvs(gnd, scale=0.65)
        gnd.data.materials.append(get_permanent_pbr_material("cobble", variant="cartoon_simplified" if style_k == "illustrative_toon" else "painterly_anime", profile=prof))

        fx = EffectsForge(scene=scene, visual_dna=dna)
        fx.build_animated_water_surface("DNAFountain", location=(-1.8, 0.5, 0.04), size=(3.2, 3.2), kind="fountain")
        fx.build_fire_or_smoke_effect(EffectDefinition("brazier_fire", "environmental", "fire", source_location=[1.8, 0.4, 0.25], intensity=0.85, scale=1.0))
        fx.spawn_particle_emitter(EffectDefinition("petal_burst", "anime", "petals", source_location=[0.0, 0.0, 0.4], intensity=0.75, scale=1.3), extent=(6, 5, 3))

        cam = bpy.data.objects.new("DnaCam", bpy.data.cameras.new("DnaCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        _aim_cam(cam, (0.0, -7.2, 2.8), (0.0, 0.2, 1.0), lens=36.0)
        LightingDirector(scene).build_rig("DKey", mode="exterior_golden_hour" if style_k == "cinematic_anime" else "exterior_daylight", profile=prof, camera=cam)
        p = Path(out_dir) / f"_tmp_fxdna_{style_k}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panels.append((p, lbl))
    out = _stitch(panels, Path(out_dir) / "03_visual_dna_effects_compatibility.png", cols=2)
    for p, _ in panels:
        p.unlink(missing_ok=True)
    return out


def render_coordinated_sequence(out_dir, frames=24, fps=12):
    """§53/54/56 Short coordinated production with emotional beat timeline, symbolic petal, water, wind & audio MP4."""
    dna = build_visual_dna("fx_seq", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render_engine(scene, profile=prof, tier="viewport")
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.frame_start, scene.frame_end, scene.render.fps = 1, int(frames), int(fps)

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=14, size=24.0, location=(0, 0, 0))
    gnd = bpy.context.active_object
    ensure_mesh_uvs(gnd, scale=0.65)
    gnd.data.materials.append(get_permanent_pbr_material("cobble", variant="painterly_anime", profile=prof))

    ArchitectureForge(scene=scene).generate(build_archetype_spec("cottage", visual_dna=dna, seed=71), origin=(-5.2, 4.0), quality="preview")
    tree = build_procedural_tree("deciduous", season="spring", seed=72, visual_dna=dna)
    scene.collection.objects.link(tree)
    tree.location = (3.4, 2.0, 0.0)
    tree["atelier_vegetation"] = "trees"

    wind = GlobalWindField(speed=0.35, direction_deg=25.0, gust_strength=0.18)
    fx = EffectsForge(scene=scene, visual_dna=dna)
    fx.build_animated_water_surface("QuietPond", location=(2.6, -1.5, 0.03), size=(3.0, 2.4), kind="lake", wind_field=wind, frame_count=frames, fps=fps)
    # Symbolic single-to-few falling petals matching reflective emotional reveal
    fx.spawn_particle_emitter(EffectDefinition("symbolic_petal", "symbolic", "petals", source_location=[0.0, -0.5, 0.6], intensity=0.22, scale=1.1), extent=(3.5, 2.5, 2.2), wind_field=wind, frame_count=frames, fps=fps)

    rig, _ = _spawn_character_into_scene(scene, location=(0.0, -1.5, 0.0), yaw_deg=12.0)
    cam = bpy.data.objects.new("SeqCam", bpy.data.cameras.new("SeqCam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    LightingDirector(scene).build_rig("SeqKey", mode="exterior_golden_hour", profile=prof, camera=cam)
    integrate_characters_environment(scene, dna, terrain=lambda x, y: 0.0)

    # Coordinate Intensity Forge emotional arc across the 2.0s clip
    analysis = analyze_narrative_beats([
        {"id": "b_calm", "type": "conversation", "start_sec": 0.0, "end_sec": 0.8},
        {"id": "b_reveal", "type": "troubling_news", "start_sec": 0.8, "end_sec": 1.4},
        {"id": "b_quiet", "type": "quiet_reflection", "start_sec": 1.4, "end_sec": 2.0},
    ], profile="dark_fantasy_drama")
    iforge = IntensityForge(scene=scene, visual_dna=dna)
    cast = (CharacterEmotionalState("Astera", personality="expressive", restraint=0.25),)
    for b in analysis["beats"]:
        iforge.coordinate_scene(beat=b, timeline=analysis["timeline"], cast_states=cast)
    assert inspect_intensity_timeline(analysis)["passed"]
    configure_post_passes(scene, dna)

    for fr, y_c in ((1, -6.4), (frames, -4.4)):
        scene.frame_set(fr)
        _aim_cam(cam, (0.6, y_c, 1.65), (0.0, -1.2, 1.15), lens=38.0)
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)

    seq_dir = Path(out_dir) / "_seq_frames"
    seq_dir.mkdir(parents=True, exist_ok=True)
    for fr in range(1, frames + 1):
        scene.frame_set(fr)
        scene.render.filepath = str(seq_dir / f"frame_{fr:04d}.png")
        bpy.ops.render.render(write_still=True)

    wav = _write_scene_audio(Path(out_dir) / "04_audio.wav", dur=frames / float(fps))
    mp4 = Path(out_dir) / "04_coordinated_sequence.mp4"
    ffmpeg = shutil.which("ffmpeg")
    muxed = False
    if ffmpeg:
        r = subprocess.run([ffmpeg, "-y", "-framerate", str(fps), "-i", str(seq_dir / "frame_%04d.png"), "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(mp4)], capture_output=True)
        muxed = (r.returncode == 0 and mp4.is_file())
    sheet = _stitch([(seq_dir / f"frame_{f:04d}.png", f"Frame {f}") for f in (1, 8, 16, frames)], Path(out_dir) / "04_sequence_contact_sheet.png", cols=4)
    shutil.rmtree(seq_dir, ignore_errors=True)
    return {"mp4": str(mp4) if muxed else None, "contact_sheet": sheet, "muxed": muxed}


def run_all_effects_intensity_validations(out_dir=None):
    out_p = Path(out_dir) if out_dir else (ROOT / "build" / "effects-intensity-validation").resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    im1 = render_env_sim_test(out_p)
    im2 = render_weather_continuity_test(out_p)
    im3 = render_visual_dna_fx_compatibility(out_p)
    seq = render_coordinated_sequence(out_p)
    report = {
        "passed": all(Path(p).is_file() for p in (im1, im2, im3, seq["contact_sheet"])),
        "env_sim": im1,
        "weather_continuity": im2,
        "visual_dna_fx": im3,
        "coordinated_sequence": seq,
        "seconds": round(time.perf_counter() - t0, 2),
    }
    (out_p / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
