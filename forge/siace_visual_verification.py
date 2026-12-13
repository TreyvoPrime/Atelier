"""SIACE Visual Verification Suite (§17): multi-angle turnaround, complex roofs, exploded layers, and medieval street."""
import json
from math import radians
from pathlib import Path
import time

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw

from engine.spec import ROOT
from forge.blueprint import ai_intent_to_blueprint
from forge.engine import ArchitectureForge
from forge.settlement import build_settlement_on_terrain, plan_organic_settlement
from forge.styles import build_archetype_spec
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.pbr_library import ensure_mesh_uvs, get_permanent_pbr_material
from studio.visual_dna import build_visual_dna
from terrain.engine import TerrainForge
from terrain.spec import TerrainSpec


def _aim_cam(cam, loc, target, lens=35.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = float(lens)


def _stitch(paths_labels, dest, cols=3):
    opened = []
    for p, lbl in paths_labels:
        if Path(p).is_file():
            with Image.open(p) as im:
                opened.append((im.convert("RGB"), lbl))
    if not opened:
        return None
    w, h = opened[0][0].size
    rows = (len(opened) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, (im, lbl) in enumerate(opened):
        r, c = divmod(idx, cols)
        sheet.paste(im.resize((w, h)) if im.size != (w, h) else im, (c * w, r * h))
        draw.rectangle((c * w + 8, r * h + 8, c * w + 16 + len(lbl) * 7, r * h + 28), fill=(12, 12, 16))
        draw.text((c * w + 12, r * h + 12), lbl, fill=(242, 242, 246))
    out = Path(dest)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return str(out)


def render_siace_turnaround(out_dir):
    """Render Front, Rear, Left, Right, Above, and Perspective turnaround of a SIACE compiled L-shaped tavern."""
    dna = build_visual_dna("siace_turn", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render_engine(scene, profile=prof, tier="preview")

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=32.0, location=(0, 0, 0))
    gnd = bpy.context.active_object
    ensure_mesh_uvs(gnd, scale=0.65)
    gnd.data.materials.append(get_permanent_pbr_material("cobble", variant="painterly_anime", profile=prof))

    forge = ArchitectureForge(scene=scene)
    res = forge.compile_blueprint({"archetype": "tavern", "footprint": "l_shaped", "roof_type": "gable", "floor_count": 2}, visual_dna=dna, quality="production")
    assert res["validation"]["passed"], res["validation"]

    cam_data = bpy.data.cameras.new("TurnCam")
    cam = bpy.data.objects.new("TurnCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    LightingDirector(scene).build_rig("TurnKey", mode="exterior_daylight", profile=prof, camera=cam)

    views = [
        ("Front", (0.0, -16.0, 3.8), (0.0, 0.0, 2.8), 35.0),
        ("Rear", (0.0, 16.0, 3.8), (0.0, 0.0, 2.8), 35.0),
        ("Left", (-16.0, 0.0, 3.8), (0.0, 0.0, 2.8), 35.0),
        ("Right", (16.0, 0.0, 3.8), (0.0, 0.0, 2.8), 35.0),
        ("Overhead", (0.0, -0.5, 22.0), (0.0, 0.0, 0.0), 34.0),
        ("Street 3/4", (12.5, -13.5, 3.2), (0.0, 0.0, 3.0), 34.0),
    ]
    tmp = []
    for idx, (lbl, loc, tgt, lens) in enumerate(views):
        _aim_cam(cam, loc, tgt, lens)
        p = Path(out_dir) / f"_tmp_turn_{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tmp.append((p, lbl))
    sheet = _stitch(tmp, Path(out_dir) / "01_turnaround_house.png", cols=3)
    for p, _ in tmp:
        p.unlink(missing_ok=True)
    return sheet, res["validation"]["siace"]["roof_coverage"]


def render_complex_footprints_showcase(out_dir):
    """Render L-shaped hip, T-shaped gable, U-shaped mansard, Open Courtyard hip, and Octagonal Wavefront hip."""
    dna = build_visual_dna("siace_complex", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    cases = [
        ("L-Shaped Hip", "l_shaped", "hip", (0, -13, 10.5)),
        ("T-Shaped Gable", "t_shaped", "gable", (0, -13, 10.5)),
        ("U-Shaped Mansard", "u_shaped", "mansard", (0, -14, 11.5)),
        ("Open Courtyard Ring", "courtyard", "hip", (0, -14, 13.5)),
        ("Octagon Wavefront Hip", "polygonal", "hip", (0, -12, 10.0)),
        ("Curved Vault Wing", "l_shaped", "curved", (0, -13, 10.5)),
    ]
    tmp = []
    for idx, (lbl, fp, rt, cam_loc) in enumerate(cases):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        configure_render_engine(scene, profile=prof, tier="preview")
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=24.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        ensure_mesh_uvs(gnd, scale=0.65)
        gnd.data.materials.append(get_permanent_pbr_material("grass", variant="painterly_anime", profile=prof))

        spec = build_archetype_spec("house", visual_dna=dna, seed=50 + idx).clone({
            "architecture": {"footprint": fp, "roof_type": rt, "stairs": {"enabled": False, "exterior": False}},
        })
        res = ArchitectureForge(scene=scene).generate(spec, quality="preview")
        assert res["validation"]["passed"], (lbl, res["validation"]["siace"]["blocking_defects"])

        cam_data = bpy.data.cameras.new("C")
        cam = bpy.data.objects.new("C", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
        _aim_cam(cam, cam_loc, (0, 0, 2.6), 34.0)
        LightingDirector(scene).build_rig("K", mode="exterior_daylight", profile=prof, camera=cam)
        p = Path(out_dir) / f"_tmp_cx_{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        cov = res["validation"]["siace"]["roof_coverage"]["coverage_pct"]
        tmp.append((p, f"{lbl} ({cov}%)"))
    sheet = _stitch(tmp, Path(out_dir) / "02_complex_footprints_coverage.png", cols=3)
    for p, _ in tmp:
        p.unlink(missing_ok=True)
    return sheet


def render_exploded_diagnostics(out_dir):
    """Render normal vs exploded structural hierarchy (Foundation -> Floors/Walls/Interior -> Roof)."""
    dna = build_visual_dna("siace_exploded", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    panels = []
    for mode in ("Assembled", "Exploded Structural Layers"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        configure_render_engine(scene, profile=prof, tier="preview")
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=24.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        ensure_mesh_uvs(gnd, scale=0.65)
        gnd.data.materials.append(get_permanent_pbr_material("cobble", variant="painterly_anime", profile=prof))

        res = ArchitectureForge(scene=scene).compile_blueprint({"archetype": "house", "roof_type": "gable", "floor_count": 2}, visual_dna=dna, quality="production")
        col = bpy.data.collections[res["collection"]]
        if mode != "Assembled":
            for obj in col.all_objects:
                if obj.type != "MESH":
                    continue
                r = obj.get("atelier_forge_role", "")
                if "Floor_01" in "".join(c.name for c in obj.users_collection) or r == "balcony":
                    obj.location.z += 2.2
                elif r == "roof":
                    obj.location.z += 4.6
                elif r == "interior_wall":
                    obj.location.x += 6.5

        cam_data = bpy.data.cameras.new("ECam")
        cam = bpy.data.objects.new("ECam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
        _aim_cam(cam, (13.0, -16.0, 9.5 if mode == "Assembled" else 11.5), (1.5 if mode != "Assembled" else 0.0, 0.0, 3.2 if mode == "Assembled" else 5.2), 34.0)
        LightingDirector(scene).build_rig("EKey", mode="exterior_daylight", profile=prof, camera=cam)
        p = Path(out_dir) / f"_tmp_exp_{mode[:4]}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panels.append((p, mode))
    sheet = _stitch(panels, Path(out_dir) / "03_exploded_diagnostics.png", cols=2)
    for p, _ in panels:
        p.unlink(missing_ok=True)
    return sheet


def render_siace_medieval_street(out_dir):
    """Render an entire multi-building SIACE deterministic street with verified 100% structural compliance."""
    dna = build_visual_dna("siace_street", base_style="cinematic_anime")
    prof = dna.to_art_direction_profile()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render_engine(scene, profile=prof, tier="preview")

    tspec = TerrainSpec({
        "identity": {"name": "SiaceTownHill", "seed": 88},
        "production": {"art_direction": "cinematic_anime", "quality": "preview"},
        "dimensions": {"width_m": 64.0, "length_m": 64.0, "resolution_x": 49, "resolution_y": 49},
        "landform": {"preset": "rolling_hills", "amplitude_m": 1.8},
        "biomes": {"presets": ["grassland", "temperate_forest"]},
        "vegetation": {"enabled": True, "density": 0.45},
        "geology": {"enabled": True, "rock_density": 0.3},
    })
    tf = TerrainForge(scene=scene)
    tf.generate(tspec)

    def h_fn(x, y):
        return float(tf.coords.sample_height_and_normal(tf.heightfield, x, y)[0])

    plan = plan_organic_settlement(h_fn, visual_dna=dna, settlement_type="town", radius_m=24.0, seed=92)
    town_col = bpy.data.collections.new("Siace_Street_Town")
    scene.collection.children.link(town_col)
    built = build_settlement_on_terrain(town_col, plan, terrain={"height_fn": h_fn}, visual_dna=dna, quality="preview", max_buildings=5)
    assert built["buildings_built"] >= 4 and all(b["validation"]["siace"]["passed"] for b in built["built"])

    pts = plan["arteries"][0]["points"]
    c0, c1 = pts[2], pts[-2]
    cm = pts[len(pts) // 2]
    cam_data = bpy.data.cameras.new("StreetCam")
    cam = bpy.data.objects.new("StreetCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    # Clear any foliage overlapping the street-level view corridor around c0..cm
    for obj in list(scene.objects):
        if obj.get("atelier_vegetation") and (obj.matrix_world.translation.xy - Vector(c0)).length < 5.5:
            bpy.data.objects.remove(obj, do_unlink=True)
    LightingDirector(scene).build_rig("StreetKey", mode="exterior_golden_hour", profile=prof, camera=cam)

    panels = []
    for idx, (lbl, loc, tgt, lens) in enumerate((
        ("Street-Level Corridor", (c0[0], c0[1], h_fn(c0[0], c0[1]) + 2.2), (c1[0], c1[1], h_fn(c1[0], c1[1]) + 2.4), 28.0),
        ("Elevated Quarter Overview", (-24.0, -24.0, 17.5), (cm[0], cm[1], h_fn(cm[0], cm[1]) + 2.5), 30.0),
    )):
        _aim_cam(cam, loc, tgt, lens)
        p = Path(out_dir) / f"_tmp_st_{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panels.append((p, lbl))
    sheet = _stitch(panels, Path(out_dir) / "04_siace_medieval_street.png", cols=2)
    for p, _ in panels:
        p.unlink(missing_ok=True)
    return sheet, built["buildings_built"]


def run_all_siace_visuals(out_dir=None):
    out_p = Path(out_dir) if out_dir else (ROOT / "build" / "siace-verification").resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    turn_p, turn_cov = render_siace_turnaround(out_p)
    comp_p = render_complex_footprints_showcase(out_p)
    exp_p = render_exploded_diagnostics(out_p)
    st_p, st_cnt = render_siace_medieval_street(out_p)
    report = {
        "passed": all(Path(p).is_file() for p in (turn_p, comp_p, exp_p, st_p)),
        "turnaround": turn_p,
        "turnaround_roof_coverage": turn_cov,
        "complex_footprints": comp_p,
        "exploded_diagnostics": exp_p,
        "medieval_street": st_p,
        "street_buildings_validated": st_cnt,
        "total_seconds": round(time.perf_counter() - t0, 2),
    }
    (out_p / "siace_visual_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
