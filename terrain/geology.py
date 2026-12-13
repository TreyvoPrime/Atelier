"""Geology Engine: instanced boulders, shoreline rocks, and true 3D non-heightfield caves/overhangs."""
from math import cos, pi, radians, sin
from random import Random

import bpy
import bmesh
from mathutils import Vector

from geometry.importers import load_objects
from studio.art_direction import resolve_profile
from studio.material_studio import apply_profile_to_scene_materials, create_material
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


ROCK_FILES = [
    "Stylized Nature MegaKit[Standard]/FBX/Rock_Medium_1.fbx",
    "Stylized Nature MegaKit[Standard]/FBX/Rock_Medium_2.fbx",
    "Stylized Nature MegaKit[Standard]/FBX/RockPath_Round_Small_1.fbx",
]


def _procedural_rock_mesh(name, seed, profile, radius=1.0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
    rng = Random(seed)
    for v in bm.verts:
        v.co.x *= rng.uniform(0.78, 1.25)
        v.co.y *= rng.uniform(0.78, 1.25)
        v.co.z *= rng.uniform(0.55, 0.95)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mat = create_material(f"{name}_Mat", "stone", (0.36, 0.36, 0.39, 1.0), profile)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    return [obj]


def populate_geology(heightfield, slope_deg, shore_mask, road_mask, spec, coords, collection, hardware_mode="desktop"):
    """Place boulders along steep slopes/shorelines and generate genuine 3D caves/overhangs."""
    geo_cfg = spec.data.get("geology", {})
    profile = resolve_profile(spec.data["production"].get("art_direction", "stylized_fantasy"))
    seed = int(spec.data["identity"]["seed"]) + 707
    rng = Random(seed)

    templates = []
    try:
        root = resolve_asset_root()
        tex_idx = build_texture_index(root)
        for rel in ROCK_FILES:
            p = (root / rel).resolve()
            if p.is_file():
                objs = [o for o in load_objects(p) if o.type == "MESH"]
                for o in objs:
                    for parent in list(o.users_collection):
                        parent.objects.unlink(o)
                if objs:
                    templates.append(objs)
        if tex_idx:
            relink_images(tex_idx)
        apply_profile_to_scene_materials(profile)
    except ValueError:
        pass

    if not templates:
        templates = [_procedural_rock_mesh(f"ProcBoulder_{i}", seed + i, profile) for i in range(2)]

    hw_scale = 0.5 if hardware_mode == "portable" else 1.0
    target = int(round(36 * float(geo_cfg.get("rocks_density", 0.35)) * hw_scale))
    placed = 0

    for idx in range(target * 4):
        if placed >= target:
            break
        lx = rng.uniform(-coords.width * 0.46, coords.width * 0.46)
        ly = rng.uniform(-coords.length * 0.46, coords.length * 0.46)
        u, v = coords.local_to_grid(lx, ly)
        iu, iv = int(round(u)), int(round(v))
        if road_mask[iv, iu] > 0.1:
            continue
        slp = float(slope_deg[iv, iu])
        shore = float(shore_mask[iv, iu])
        if slp < 18.0 and shore < 0.35:
            continue

        h, _ = coords.sample_height_and_normal(heightfield, lx, ly)
        tmpl_objs = rng.choice(templates)
        scl = rng.uniform(0.6, 1.8) if slp > 22.0 else rng.uniform(0.45, 0.95)
        anchor = bpy.data.objects.new(f"Rock_{placed:03d}", None)
        collection.objects.link(anchor)
        anchor.location = (lx, ly, h - 0.12 * scl)
        anchor.rotation_euler = (radians(rng.uniform(-8, 8)), radians(rng.uniform(-8, 8)), radians(rng.uniform(0, 360)))
        anchor.scale = (scl, scl, scl * rng.uniform(0.75, 1.15))
        anchor["atelier_geology"] = "boulder"
        for tmpl in tmpl_objs:
            inst = bpy.data.objects.new(f"{anchor.name}_{tmpl.name}", tmpl.data)
            inst.location = tmpl.location.copy()
            inst.rotation_euler = tmpl.rotation_euler.copy()
            inst.scale = tmpl.scale.copy()
            collection.objects.link(inst)
            inst.parent = anchor
        placed += 1

    # True 3D Non-Heightfield Caves & Overhangs
    caves_created = []
    for c_idx, cave_cfg in enumerate(geo_cfg.get("caves", [])):
        c_obj = build_3d_cave_or_arch(
            cave_cfg,
            heightfield,
            coords,
            collection,
            profile,
            name=f"Cave3D_{c_idx:02d}",
            seed=seed + c_idx * 17,
        )
        caves_created.append(c_obj)

    for o_idx, oh_cfg in enumerate(geo_cfg.get("overhangs", [])):
        o_obj = build_3d_overhang(
            oh_cfg,
            heightfield,
            coords,
            collection,
            profile,
            name=f"Overhang3D_{o_idx:02d}",
            seed=seed + 100 + o_idx * 17,
        )
        caves_created.append(o_obj)

    return {"rocks_placed": placed, "caves_and_overhangs": [o.name for o in caves_created]}


def build_3d_cave_or_arch(cfg, heightfield, coords, collection, art_profile, name="Cave3D", seed=99):
    """Construct a true 3D vaulted cave / natural rock arch with distinct floor, interior void, and roof layers."""
    cx, cy = float(cfg.get("center_x", 0.0)), float(cfg.get("center_y", 0.0))
    length = float(cfg.get("length", 14.0))
    radius = float(cfg.get("radius", 3.2))
    yaw = radians(float(cfg.get("rotation_deg", 0.0)))
    base_h, _ = coords.sample_height_and_normal(heightfield, cx, cy)
    z0 = float(cfg.get("base_z", base_h))

    rng = Random(seed)
    bm = bmesh.new()
    segs_along = 10
    segs_around = 14
    rings_outer = []
    rings_inner = []

    ca, sa = cos(yaw), sin(yaw)
    for i in range(segs_along + 1):
        t = i / segs_along
        local_y = (t - 0.5) * length
        arch_r_in = radius * (1.0 - 0.15 * sin(t * pi))
        arch_r_out = arch_r_in + rng.uniform(1.4, 2.2)

        r_in_verts = []
        r_out_verts = []
        for j in range(segs_around + 1):
            ang = pi * (j / segs_around)  # 0 to pi arch from right floor to left floor
            ux_in = cos(ang) * arch_r_in + rng.uniform(-0.12, 0.12)
            uz_in = sin(ang) * arch_r_in + rng.uniform(-0.1, 0.15)
            ux_out = cos(ang) * arch_r_out + rng.uniform(-0.18, 0.18)
            uz_out = sin(ang) * arch_r_out + rng.uniform(0.1, 0.45)

            for ux, uz, target_list in ((ux_in, uz_in, r_in_verts), (ux_out, uz_out, r_out_verts)):
                wx = cx + ux * ca - local_y * sa
                wy = cy + ux * sa + local_y * ca
                wz = z0 + uz - 0.35
                target_list.append(bm.verts.new((wx, wy, wz)))
        rings_inner.append(r_in_verts)
        rings_outer.append(r_out_verts)

    # Skin inner vault, outer shell, base footings, and portal end caps
    for i in range(segs_along):
        for j in range(segs_around):
            # Outer roof surface
            bm.faces.new([rings_outer[i][j], rings_outer[i + 1][j], rings_outer[i + 1][j + 1], rings_outer[i][j + 1]])
            # Inner cave ceiling (reversed winding)
            bm.faces.new([rings_inner[i][j], rings_inner[i][j + 1], rings_inner[i + 1][j + 1], rings_inner[i + 1][j]])
        # Left & right rock floor connections
        bm.faces.new([rings_outer[i][0], rings_inner[i][0], rings_inner[i + 1][0], rings_outer[i + 1][0]])
        bm.faces.new([rings_inner[i][-1], rings_outer[i][-1], rings_outer[i + 1][-1], rings_inner[i + 1][-1]])

    # Portal end rims (i=0 and i=segs_along)
    for j in range(segs_around):
        bm.faces.new([rings_outer[0][j], rings_outer[0][j + 1], rings_inner[0][j + 1], rings_inner[0][j]])
        bm.faces.new([rings_inner[-1][j], rings_inner[-1][j + 1], rings_outer[-1][j + 1], rings_outer[-1][j]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mat = create_material(f"{name}_Rock", "stone", (0.33, 0.32, 0.35, 1.0), art_profile)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj["atelier_non_heightfield"] = True
    obj["atelier_geology"] = "cave_3d"
    return obj


def build_3d_overhang(cfg, heightfield, coords, collection, art_profile, name="Overhang3D", seed=109):
    """Construct a true 3D jutting cliff overhang projecting over empty space below."""
    cx, cy = float(cfg.get("center_x", 0.0)), float(cfg.get("center_y", 0.0))
    span = float(cfg.get("span", 9.0))
    depth = float(cfg.get("depth", 5.5))
    thick = float(cfg.get("thickness", 2.4))
    yaw = radians(float(cfg.get("rotation_deg", 0.0)))
    base_h, _ = coords.sample_height_and_normal(heightfield, cx, cy)
    z0 = float(cfg.get("elevation_z", base_h + 3.2))

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)
    rng = Random(seed)
    for v in bm.verts:
        # Taper front edge into an asymmetric natural overhang shelf
        t_out = v.co.y + 0.5
        v.co.x *= span * (1.0 - 0.15 * t_out)
        v.co.y *= depth
        v.co.z = v.co.z * thick * (1.0 - 0.45 * t_out) + rng.uniform(-0.18, 0.18)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mat = create_material(f"{name}_Rock", "stone", (0.36, 0.35, 0.38, 1.0), art_profile)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = (cx, cy, z0)
    obj.rotation_euler.z = yaw
    obj["atelier_non_heightfield"] = True
    obj["atelier_geology"] = "overhang_3d"
    return obj
