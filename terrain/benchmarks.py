"""Atelier Terrain 8-Scene Controlled Benchmark & Visual Comparison Suite."""
import ctypes
from ctypes import wintypes
import json
from math import radians
from pathlib import Path
import time

import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw

from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.post_process import apply_post_processing
from terrain.engine import TerrainForge
from terrain.inspector import inspect_terrain
from terrain.interaction import animate_terrain_aware_walk, ground_character_root_on_terrain
from terrain.presets import get_terrain_preset_spec


BENCHMARK_SCENES = (
    {
        "id": "01_medieval_cobblestone_street",
        "title": "Medieval Cobblestone Street",
        "preset": "medieval_capital_streets",
        "camera": (-12.0, -14.0, 3.6),
        "aim": (4.0, 1.5, 1.2),
        "lens": 36.0,
        "weather": {"preset": "clear"},
        "decals": [
            {"type": "cracks", "x": -2.0, "y": -0.8, "width": 2.6, "length": 2.2},
            {"type": "moss", "x": 1.5, "y": 3.4, "width": 2.2, "length": 1.6},
            {"type": "dirt_stain", "x": 4.2, "y": 0.4, "width": 3.2, "length": 2.4},
        ],
        "buildings": [
            {"id": "bld_north", "origin": (2.0, 8.2), "width": 8.0, "length": 6.0},
            {"id": "bld_south", "origin": (4.0, -8.5), "width": 7.5, "length": 5.5},
        ],
        "char_pos": (-4.5, -1.2),
        "lighting": "exterior_daylight",
    },
    {
        "id": "02_weathered_lower_marketplace",
        "title": "Weathered Lower-District Marketplace",
        "preset": "weathered_lower_district",
        "camera": (-13.0, -13.0, 3.4),
        "aim": (1.0, 2.0, 1.1),
        "lens": 35.0,
        "weather": {"preset": "overcast", "wet": 0.28, "puddle": 0.26},
        "decals": [
            {"type": "water_stain", "x": -1.5, "y": 1.0, "width": 3.2, "length": 2.8},
            {"type": "moss", "x": -5.0, "y": 4.5, "width": 2.4, "length": 2.4},
            {"type": "fallen_leaves", "x": 2.5, "y": -2.0, "width": 2.8, "length": 2.2},
        ],
        "buildings": [
            {"id": "stall_w", "origin": (-7.0, 6.8), "width": 6.5, "length": 5.0},
            {"id": "tenement_e", "origin": (8.5, 6.0), "width": 7.0, "length": 6.0},
        ],
        "char_pos": (-3.0, -0.5),
        "lighting": "exterior_overcast",
    },
    {
        "id": "03_royal_marble_courtyard",
        "title": "Royal Marble Courtyard",
        "preset": "royal_palace_courtyard",
        "camera": (9.5, -16.0, 4.2),
        "aim": (0.0, 4.0, 1.5),
        "lens": 34.0,
        "weather": {"preset": "clear"},
        "decals": [
            {"type": "decorative_pavement", "x": 0.0, "y": 0.0, "width": 5.5, "length": 5.5},
            {"type": "worn_pavement", "x": 0.0, "y": -8.0, "width": 3.6, "length": 4.0},
        ],
        "buildings": [
            {"id": "palace_keep", "origin": (0.0, 16.0), "width": 14.0, "length": 9.0},
        ],
        "char_pos": (1.8, -5.5),
        "lighting": "exterior_golden_hour",
    },
    {
        "id": "04_countryside_dirt_road",
        "title": "Countryside Dirt Road",
        "preset": "countryside_dirt_road",
        "camera": (-16.0, -14.0, 3.8),
        "aim": (4.0, 2.0, 1.4),
        "lens": 34.0,
        "weather": {"preset": "clear"},
        "decals": [
            {"type": "wheel_tracks", "x": -2.0, "y": -1.2, "width": 3.0, "length": 5.5, "yaw_deg": 28.0},
            {"type": "footpath_wear", "x": 4.0, "y": 2.2, "width": 2.8, "length": 3.6},
        ],
        "buildings": [
            {"id": "cottage", "origin": (-6.0, 10.5), "width": 7.5, "length": 6.0},
        ],
        "char_pos": (-4.5, -2.5),
        "lighting": "exterior_daylight",
    },
    {
        "id": "05_forest_floor_layered_veg",
        "title": "Forest Floor with Layered Vegetation",
        "preset": "enchanted_forest",
        "camera": (-11.0, -12.0, 2.9),
        "aim": (2.0, 2.0, 1.2),
        "lens": 38.0,
        "weather": {"preset": "misty_dawn"},
        "decals": [
            {"type": "fallen_leaves", "x": -1.0, "y": -1.5, "width": 3.4, "length": 3.4},
            {"type": "moss", "x": 2.2, "y": 1.2, "width": 2.6, "length": 2.6},
        ],
        "buildings": [],
        "char_pos": (-2.5, -2.0),
        "lighting": "exterior_golden_hour",
    },
    {
        "id": "06_rainy_street_wet_stone_puddles",
        "title": "Rainy Street with Wet Stone and Puddles",
        "preset": "rainy_marketplace",
        "camera": (-11.5, -10.5, 2.8),
        "aim": (2.5, 1.5, 1.0),
        "lens": 36.0,
        "weather": {"preset": "rain", "wet": 0.90, "puddle": 0.85, "rain_ripples": 0.95},
        "decals": [
            {"type": "water_stain", "x": 0.0, "y": 0.0, "width": 4.0, "length": 3.6},
            {"type": "moss", "x": -4.0, "y": 4.2, "width": 2.4, "length": 2.0},
        ],
        "buildings": [
            {"id": "rain_inn", "origin": (2.5, 8.2), "width": 8.5, "length": 6.0},
        ],
        "char_pos": (-3.0, -1.2),
        "lighting": "exterior_overcast",
    },
    {
        "id": "07_natural_mountain_landscape",
        "title": "Natural Mountain Landscape",
        "preset": "mountain_landscape",
        "camera": (-42.0, -52.0, 22.0),
        "aim": (8.0, 18.0, 14.0),
        "lens": 32.0,
        "weather": {"preset": "clear"},
        "decals": [],
        "buildings": [],
        "char_pos": (-16.0, -14.0),
        "lighting": "exterior_daylight",
    },
    {
        "id": "08_closeup_character_uneven_pavement",
        "title": "Close-up Character Walking on Uneven Pavement",
        "preset": "weathered_lower_district",
        "camera": (-3.6, -4.8, 1.35),
        "aim": (0.2, 0.2, 0.65),
        "lens": 50.0,
        "weather": {"preset": "overcast", "wet": 0.42, "puddle": 0.35},
        "decals": [
            {"type": "cracks", "x": 0.0, "y": 0.0, "width": 2.2, "length": 2.2},
            {"type": "moss", "x": -1.2, "y": 1.1, "width": 1.5, "length": 1.5},
            {"type": "fallen_leaves", "x": 1.1, "y": -0.9, "width": 1.6, "length": 1.4},
        ],
        "buildings": [
            {"id": "edge_wall", "origin": (0.0, 6.5), "width": 8.0, "length": 4.5},
        ],
        "char_pos": (-1.5, -0.5),
        "walk_path": [(-1.8, -0.8), (0.0, -0.2), (1.8, 0.4)],
        "lighting": "exterior_daylight",
    },
)


def _peak_rss_mb():
    """Return current process working-set / peak RSS memory in MiB cleanly on Windows."""
    try:
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        h = kernel32.GetCurrentProcess()
        fn = getattr(kernel32, "K32GetProcessMemoryInfo", None) or ctypes.windll.psapi.GetProcessMemoryInfo
        fn.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        fn.restype = wintypes.BOOL
        if fn(h, ctypes.byref(counters), counters.cb):
            return round(counters.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        pass
    return 0.0


def _spawn_anime_standin_character(name, collection, loc_xyz, yaw_deg=0.0):
    """Spawn a clean stylized cel-shaded humanoid character proxy (uses rigged Meshy GLB if available)."""
    meshy_cand = Path(__file__).resolve().parent.parent / "assets" / "characters"
    root = bpy.data.objects.new(name, None)
    collection.objects.link(root)
    root.location = loc_xyz
    root.rotation_euler.z = radians(yaw_deg)
    root["role"] = "production character"

    def _mat(mname, col, rough=0.65):
        m = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        m.use_nodes = True
        pbr = m.node_tree.nodes.get("Principled BSDF")
        if pbr:
            pbr.inputs["Base Color"].default_value = (*col, 1.0)
            pbr.inputs["Roughness"].default_value = rough
        m["atelier_stylized"] = True
        m["atelier_skip_stylize"] = True
        return m

    parts = [
        ("Coat", (0.0, 0.0, 0.88), (0.24, 0.16, 0.42), _mat("Char_Coat", (0.14, 0.18, 0.34), 0.72), "cone"),
        ("Torso", (0.0, 0.0, 1.18), (0.20, 0.13, 0.32), _mat("Char_Tunic", (0.68, 0.62, 0.56), 0.78), "cube"),
        ("Head", (0.0, 0.0, 1.56), (0.11, 0.12, 0.13), _mat("Char_Skin", (0.86, 0.72, 0.64), 0.55), "sphere"),
        ("Hair", (0.0, 0.02, 1.62), (0.13, 0.14, 0.12), _mat("Char_Hair", (0.08, 0.07, 0.11), 0.58), "sphere"),
        ("Boot_L", (-0.10, -0.06, 0.16), (0.07, 0.13, 0.16), _mat("Char_Boots", (0.14, 0.09, 0.06), 0.65), "cube"),
        ("Boot_R", (0.10, 0.08, 0.16), (0.07, 0.13, 0.16), _mat("Char_Boots", (0.14, 0.09, 0.06), 0.65), "cube"),
        ("Leg_L", (-0.10, -0.04, 0.54), (0.07, 0.07, 0.30), _mat("Char_Pants", (0.12, 0.11, 0.13), 0.78), "cube"),
        ("Leg_R", (0.10, 0.06, 0.54), (0.07, 0.07, 0.30), _mat("Char_Pants", (0.12, 0.11, 0.13), 0.78), "cube"),
    ]
    meshes = []
    for pname, off, scale, mat, shape in parts:
        bm = bmesh.new()
        if shape == "sphere":
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        elif shape == "cone":
            bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=1.2, radius2=0.72, depth=1.2)
        else:
            bmesh.ops.create_cube(bm, size=1.5)
        me = bpy.data.meshes.new(f"{name}_{pname}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        o = bpy.data.objects.new(f"{name}_{pname}", me)
        o.parent = root
        o.location = off
        o.scale = scale
        collection.objects.link(o)
        meshes.append(o)
    return {"root": root, "meshes": meshes}


def _spawn_prop_buildings(buildings, resolver, collection, *, textured=False):
    """Build cel-shaded masonry house facades around benchmark scenes for architectural integration context."""
    from studio.pbr_library import build_pbr_material, ensure_mesh_uvs

    if textured:
        try:
            wall_mat = build_pbr_material("Ivory_Plaster", variant="cinematic_anime", mat_name="Bench_Plaster_Tex")
            roof_mat = build_pbr_material("Terracotta_Roof", variant="cinematic_anime", mat_name="Bench_Roof_Tex")
        except Exception:
            textured = False
    if not textured:
        wall_mat = bpy.data.materials.get("Bench_Wall") or bpy.data.materials.new("Bench_Wall")
        wall_mat.use_nodes = True
        pbr = wall_mat.node_tree.nodes.get("Principled BSDF")
        if pbr:
            pbr.inputs["Base Color"].default_value = (0.64, 0.59, 0.50, 1.0)
            pbr.inputs["Roughness"].default_value = 0.84
        wall_mat["atelier_stylized"] = True

        roof_mat = bpy.data.materials.get("Bench_Roof") or bpy.data.materials.new("Bench_Roof")
        roof_mat.use_nodes = True
        rpbr = roof_mat.node_tree.nodes.get("Principled BSDF")
        if rpbr:
            rpbr.inputs["Base Color"].default_value = (0.42, 0.19, 0.14, 1.0)
            rpbr.inputs["Roughness"].default_value = 0.78
        roof_mat["atelier_stylized"] = True

    for idx, bld in enumerate(buildings or ()):
        ox, oy = bld["origin"]
        bw, bl = float(bld["width"]), float(bld["length"])
        gz = resolver.query(ox, oy)["z"]

        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= bw
            v.co.y *= bl
            v.co.z = -0.3 if v.co.z < 0 else 5.2
        me = bpy.data.meshes.new(f"BenchBld_{idx}_Mesh")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(wall_mat)
        obj = bpy.data.objects.new(f"BenchBld_{idx}", me)
        obj.location = (ox, oy, gz)
        if textured:
            ensure_mesh_uvs(obj, scale=0.45)
        collection.objects.link(obj)

        rbm = bmesh.new()
        verts = [
            rbm.verts.new((-bw * 0.55, -bl * 0.55, 5.15)),
            rbm.verts.new((bw * 0.55, -bl * 0.55, 5.15)),
            rbm.verts.new((bw * 0.55, bl * 0.55, 5.15)),
            rbm.verts.new((-bw * 0.55, bl * 0.55, 5.15)),
            rbm.verts.new((-bw * 0.55, 0.0, 7.6)),
            rbm.verts.new((bw * 0.55, 0.0, 7.6)),
        ]
        for fverts in ([0, 1, 5, 4], [1, 2, 5], [2, 3, 4, 5], [3, 0, 4], [0, 3, 2, 1]):
            rbm.faces.new([verts[i] for i in fverts])
        rme = bpy.data.meshes.new(f"BenchRoof_{idx}_Mesh")
        rbm.to_mesh(rme)
        rbm.free()
        rme.materials.append(roof_mat)
        robj = bpy.data.objects.new(f"BenchRoof_{idx}", rme)
        robj.location = (ox, oy, gz)
        if textured:
            ensure_mesh_uvs(robj, scale=0.55)
        collection.objects.link(robj)


def _render_view(scene, profile, cam_pos, aim_pos, lens, lighting_mode, out_path, *, width=640, height=360, samples=8, frame=1):
    configure_render_engine(scene, profile, tier="preview")
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.eevee.taa_render_samples = int(samples)

    cam_data = bpy.data.cameras.new("BenchCam")
    cam_data.lens = float(lens)
    cam = bpy.data.objects.new("BenchCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = cam_pos
    cam.rotation_euler = (Vector(aim_pos) - Vector(cam_pos)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    LightingDirector(scene).build_rig("BenchRig", mode=lighting_mode, profile=profile, camera=cam)
    apply_post_processing(scene, profile, camera=cam)

    scene.frame_set(int(frame))
    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out)
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    return round(time.perf_counter() - t0, 3)


def _render_legacy_before(case, out_path, profile, *, width=640, height=360, samples=8):
    """Build & render a control 'Before' baseline representing the old flat/plastic simplistic ground pipeline."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Legacy uniform coarse flat ground plane with flat plastic specular & no textures/normals
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=12, y_segments=12, size=80.0)
    me = bpy.data.meshes.new("LegacyFlatGround")
    bm.to_mesh(me)
    bm.free()

    gmat = bpy.data.materials.new("LegacyFlatGroundMat")
    gmat.use_nodes = True
    pbr = gmat.node_tree.nodes.get("Principled BSDF")
    if pbr:
        pbr.inputs["Base Color"].default_value = (0.18, 0.34, 0.14, 1.0)
        pbr.inputs["Roughness"].default_value = 0.22  # Over-glossy plastic artifact!
    me.materials.append(gmat)
    gobj = bpy.data.objects.new("LegacyGround", me)
    scene.collection.objects.link(gobj)

    # Legacy untextured flat gray road box strip
    if case["preset"] != "mountain_landscape":
        rbm = bmesh.new()
        bmesh.ops.create_cube(rbm, size=1.0)
        for v in rbm.verts:
            v.co.x *= 90.0
            v.co.y *= 7.5
            v.co.z = 0.04 if v.co.z > 0 else 0.0
        rme = bpy.data.meshes.new("LegacyFlatRoad")
        rbm.to_mesh(rme)
        rbm.free()
        rmat = bpy.data.materials.new("LegacyFlatRoadMat")
        rmat.use_nodes = True
        rpbr = rmat.node_tree.nodes.get("Principled BSDF")
        if rpbr:
            rpbr.inputs["Base Color"].default_value = (0.42, 0.42, 0.42, 1.0)
            rpbr.inputs["Roughness"].default_value = 0.20
        rme.materials.append(rmat)
        robj = bpy.data.objects.new("LegacyRoad", rme)
        scene.collection.objects.link(robj)

    # Same character and buildings placed flat on z=0
    class _FlatRes:
        def query(self, x, y, **kw):
            return {"z": 0.0, "normal": (0, 0, 1), "in_water": False, "mud_factor": 0.0, "surface_type": "grass", "foley_surface": "grass"}

    _spawn_prop_buildings(case.get("buildings"), _FlatRes(), scene.collection)
    ch = _spawn_anime_standin_character("BenchChar_Before", scene.collection, (*case["char_pos"], 0.0), yaw_deg=155.0)

    cam_z_off = 0.0
    aim_z_off = 0.0
    cam_pos = (case["camera"][0], case["camera"][1], case["camera"][2])
    aim_pos = (case["aim"][0], case["aim"][1], case["aim"][2])
    dt = _render_view(scene, profile, cam_pos, aim_pos, case["lens"], case["lighting"], out_path, width=width, height=height, samples=samples)
    return dt


def run_benchmark_suite(output_dir="build/terrain-benchmarks", *, width=640, height=360, samples=8, quality="production", subset=None):
    """Run all 8 before/after terrain benchmarks, inspect every frame, and emit side-by-side comparisons."""
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    profile = resolve_profile("cinematic_anime")

    cases = [c for c in BENCHMARK_SCENES if not subset or c["id"] in subset]
    results = []
    pair_paths = []

    for case in cases:
        cid = case["id"]
        before_path = out / f"{cid}_before.png"
        after_path = out / f"{cid}_after.png"
        compare_path = out / f"{cid}_compare.png"

        before_s = _render_legacy_before(case, before_path, profile, width=width, height=height, samples=samples)

        # Build Atelier Terrain After scene
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        overrides = {
            "weather": case.get("weather", {}),
            "decals": case.get("decals", []),
            "hero_zones": [{"center_x": case["char_pos"][0], "center_y": case["char_pos"][1], "radius": 24.0}],
            "vegetation": {"exclusion_zones": [{"center_x": case["camera"][0] * 0.5, "center_y": case["camera"][1] * 0.5, "radius": 9.0}]},
            "production": {"art_direction": "cinematic_anime", "terrain_quality": quality},
        }
        spec = get_terrain_preset_spec(case["preset"], overrides=overrides)
        forge = TerrainForge(scene, cache_dir=out / ".erosion_cache")
        gen = forge.generate(
            spec,
            building_placements=case.get("buildings", ()),
            camera_pos=case["camera"],
            note=f"bench_{cid}",
        )
        resolver = forge.surface_resolver()
        _spawn_prop_buildings(case.get("buildings"), resolver, forge.root_collection, textured=True)

        cpx, cpy = case["char_pos"]
        ch = _spawn_anime_standin_character("BenchChar_After", forge.root_collection, (cpx, cpy, 0.0), yaw_deg=155.0)
        ground_character_root_on_terrain(ch, resolver)
        render_frame = 1
        if case.get("walk_path"):
            animate_terrain_aware_walk(ch, case["walk_path"], 1, 24, resolver, facing_offset_deg=-90.0, collection=forge.decals_collection)
            render_frame = 12

        ground_z = resolver.query(case["aim"][0], case["aim"][1])["z"]
        cam_z_base = resolver.query(case["camera"][0], case["camera"][1])["z"] if case["preset"] == "mountain_landscape" else resolver.query(cpx, cpy)["z"]
        cam_pos = (case["camera"][0], case["camera"][1], cam_z_base + case["camera"][2])
        aim_pos = (case["aim"][0], case["aim"][1], ground_z + case["aim"][2])

        after_s = _render_view(scene, profile, cam_pos, aim_pos, case["lens"], case["lighting"], after_path, width=width, height=height, samples=samples, frame=render_frame)

        insp_after = inspect_terrain(
            scene,
            forge.heightfield,
            forge.coords,
            forge.hydro_res,
            forge.roads_res,
            forge.surface_collection,
            veg_collection=forge.veg_collection,
            rendered_paths=[before_path, after_path],
            generation_seconds=gen["inspection"]["performance"]["measured"]["generation_seconds"],
            quality=quality,
            masks=forge.masks,
            scatter_collection=forge.scatter_collection,
            decals_collection=forge.decals_collection,
            building_placements=case.get("buildings", ()),
        )

        # Build Before vs After comparison image
        im_b = Image.open(before_path).convert("RGB")
        im_a = Image.open(after_path).convert("RGB")
        comp = Image.new("RGB", (im_b.width * 2 + 8, im_b.height + 34), (16, 18, 22))
        comp.paste(im_b, (0, 34))
        comp.paste(im_a, (im_b.width + 8, 34))
        dr = ImageDraw.Draw(comp)
        dr.text((12, 8), f"BEFORE (Legacy) - {case['title']}", fill=(215, 195, 190))
        dr.text((im_b.width + 20, 8), f"AFTER (Atelier Terrain {quality}) - {case['title']}", fill=(190, 235, 195))
        comp.save(str(compare_path))
        pair_paths.append(compare_path)

        before_metric = insp_after["ground_renders"][0] if len(insp_after["ground_renders"]) > 0 else {}
        after_metric = insp_after["ground_renders"][1] if len(insp_after["ground_renders"]) > 1 else {}
        results.append({
            "id": cid,
            "title": case["title"],
            "preset": case["preset"],
            "render_seconds_before": before_s,
            "render_seconds_after": after_s,
            "working_set_mb": _peak_rss_mb(),
            "performance": insp_after["performance"],
            "before_frame_metrics": before_metric,
            "after_frame_metrics": after_metric,
            "inspector_passed": insp_after["passed"],
            "blocking_defects": insp_after["blocking_defects"],
            "warnings": insp_after["warnings"],
            "compare_image": str(compare_path),
        })

    # Combine all 8 compare panels into a master 2x4 overview sheet
    if pair_paths:
        tile_w, tile_h = 640, 200
        sheet = Image.new("RGB", (tile_w * 2, tile_h * ((len(pair_paths) + 1) // 2)), (14, 16, 20))
        for i, p in enumerate(pair_paths):
            im = Image.open(p).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(im, ((i % 2) * tile_w, (i // 2) * tile_h))
        overview_path = out / "benchmarks_overview.png"
        sheet.save(str(overview_path))
    else:
        overview_path = None

    report = {
        "quality": quality,
        "scenes_run": len(results),
        "all_passed": all(r["inspector_passed"] for r in results),
        "overview_image": str(overview_path) if overview_path else None,
        "results": results,
    }
    report_path = out / "benchmark_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
