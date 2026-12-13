"""Reusable Modular Kitbash Architecture Assembler using real FBX/GLB structural kits & Atelier PBR materials."""
from math import radians
from pathlib import Path
from random import Random

import bmesh
import bpy
from mathutils import Vector

from geometry.importers import load_objects
from studio.art_direction import resolve_profile
from studio.pbr_library import (
    build_pbr_material,
    ensure_mesh_uvs,
    link_kit_pbr_textures,
)
from studio.shading import build_texture_index, relink_images


class ModularKitLibrary:
    """Caches normalized kit mesh prototypes & upgraded PBR materials for blazing multi-district worldbuilding."""

    def __init__(self, asset_root, proto_collection, profile=None):
        self.asset_root = Path(asset_root).resolve()
        self.proto_col = proto_collection
        self.proto_col.hide_viewport = True
        self.proto_col.hide_render = True
        self.profile = resolve_profile(profile)
        self.tex_index = build_texture_index(self.asset_root)
        self.file_index = {}
        for ext in (".fbx", ".glb", ".gltf"):
            for p in self.asset_root.rglob(f"*{ext}"):
                # Slavic World is revoked from active production libraries (preserved inactive on disk only)
                if "slavic" in str(p).lower():
                    continue
                key = p.name.lower()
                # Prefer FBX for modular Village/Fantasy/Nature/Ruins kits
                if key not in self.file_index or ext == ".fbx":
                    self.file_index[key] = p
        self._protos = {}
        self._pbr_cache = {}

    def _get_pbr(self, pack_name, tint=None, suffix="default"):
        k = (pack_name, suffix)
        if k not in self._pbr_cache:
            variant = "pbr" if self.profile["name"] == "realistic_pbr" else "cinematic_anime"
            self._pbr_cache[k] = build_pbr_material(
                pack_name,
                variant=variant,
                profile=self.profile,
                tint=tint,
                mat_name=f"Kit_{pack_name}_{suffix}",
            )
        return self._pbr_cache[k]

    def _upgrade_kit_materials(self, meshes, district_mode="market"):
        """Replace simplistic materials and wire PBR maps according to architectural district condition."""
        tint_plaster = (1.0, 0.96, 0.90) if district_mode == "upper" else ((0.76, 0.74, 0.72) if district_mode == "lower" else (0.94, 0.90, 0.84))
        tint_stone = (0.96, 0.94, 0.90) if district_mode == "upper" else ((0.64, 0.65, 0.68) if district_mode == "lower" else (0.85, 0.83, 0.80))
        is_anime = self.profile["name"] != "realistic_pbr"

        for obj in meshes:
            ensure_mesh_uvs(obj)
            for idx, mat in enumerate(list(obj.data.materials)):
                if mat is None:
                    continue
                low = mat.name.lower()
                if "plaster" in low:
                    obj.data.materials[idx] = self._get_pbr("Ivory_Plaster", tint=tint_plaster, suffix=district_mode)
                elif "metal" in low or "gold" in low:
                    obj.data.materials[idx] = self._get_pbr("Antique_Bronze", suffix=district_mode)
                elif "cloth" in low or "banner" in low or "flag" in low:
                    obj.data.materials[idx] = self._get_pbr("Burgundy_Cloth", suffix=district_mode)
                elif "leather" in low:
                    obj.data.materials[idx] = self._get_pbr("Aged_Leather", suffix=district_mode)
                elif "marble" in low:
                    obj.data.materials[idx] = self._get_pbr("Palace_Marble", suffix=district_mode)
                elif "glass" in low or "window" in low:
                    gm = mat
                    gm.use_nodes = True
                    pbr = next((n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if pbr:
                        pbr.inputs["Base Color"].default_value = (0.09, 0.12, 0.16, 1.0) if district_mode == "lower" else (0.14, 0.18, 0.24, 1.0)
                        pbr.inputs["Roughness"].default_value = 0.18
                        if "Emission Color" in pbr.inputs:
                            pbr.inputs["Emission Color"].default_value = (0.55, 0.36, 0.14, 1.0)
                            pbr.inputs["Emission Strength"].default_value = 0.08 if district_mode == "lower" else 0.35
                else:
                    # Keep Quaternius brick/wood/roundtiles texture detail while linking ORM/Normal & killing plastic gloss
                    link_kit_pbr_textures(mat, self.tex_index, is_anime=is_anime, tint=tint_stone if "brick" in low or "rock" in low else None)

    def get_prototype(self, asset_filename, *, district_mode="market"):
        """Load and normalize a kit piece once per (filename, district_mode)."""
        key = (asset_filename.lower(), district_mode)
        if key in self._protos:
            return self._protos[key]
        fp = self.file_index.get(asset_filename.lower())
        if fp is None:
            return []
        relink_images(self.tex_index, extra_dirs=(fp.parent, fp.parent.parent / "Textures"))
        objs = [o for o in load_objects(fp) if o.type == "MESH"]
        for i, o in enumerate(objs):
            o.name = f"Proto_{fp.stem}_{district_mode}_{i}"
            for c in list(o.users_collection):
                c.objects.unlink(o)
            self.proto_col.objects.link(o)
            # Duplicate materials per district mode so upper/lower weathering don't collide
            for mi, m in enumerate(list(o.data.materials)):
                if m is not None:
                    dm = m.copy()
                    dm.name = f"{m.name}_{district_mode}"
                    o.data.materials[mi] = dm
        self._upgrade_kit_materials(objs, district_mode=district_mode)
        self._protos[key] = objs
        return objs

    def spawn(self, asset_filename, collection, location=(0, 0, 0), rotation_deg=0.0, scale=1.0, district_mode="market", name=None):
        """Instantiate a lightweight linked mesh instance of a modular kit piece."""
        protos = self.get_prototype(asset_filename, district_mode=district_mode)
        if not protos:
            return None
        anchor = bpy.data.objects.new(name or Path(asset_filename).stem, None)
        collection.objects.link(anchor)
        anchor.location = location
        anchor.rotation_euler.z = radians(rotation_deg)
        anchor.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else tuple(scale)
        for p in protos:
            inst = p.copy()
            inst.data = p.data
            inst.location = p.location
            inst.rotation_euler = p.rotation_euler
            inst.scale = p.scale
            collection.objects.link(inst)
            inst.parent = anchor
        return anchor

    def spawn_grounded(self, asset_filename, collection, location=(0, 0, 0), rotation_deg=0.0, target_height=None, scale=1.0, district_mode="market", name=None):
        """Spawn a standalone prop or building module centered XY and grounded flush at location.z."""
        fp = self.file_index.get(asset_filename.lower())
        if fp is None:
            return None
        before = set(bpy.data.objects)
        objs = [o for o in load_objects(fp) if o.type == "MESH"]
        if not objs:
            return None
        relink_images(self.tex_index, extra_dirs=(fp.parent, fp.parent.parent / "Textures"))
        self._upgrade_kit_materials(objs, district_mode=district_mode)
        anchor = bpy.data.objects.new(name or fp.stem, None)
        collection.objects.link(anchor)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        min_z = min((p.z for p in pts), default=0.0)
        max_z = max((p.z for p in pts), default=1.0)
        cx = 0.5 * (min((p.x for p in pts), default=0.0) + max((p.x for p in pts), default=0.0))
        cy = 0.5 * (min((p.y for p in pts), default=0.0) + max((p.y for p in pts), default=0.0))
        sc = float(target_height) / max(0.01, max_z - min_z) if target_height is not None else scale
        for o in objs:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            collection.objects.link(o)
            o.parent = anchor
            o.location = (o.location.x - cx, o.location.y - cy, o.location.z - min_z)
        anchor.location = location
        anchor.rotation_euler.z = radians(rotation_deg)
        anchor.scale = (sc, sc, sc) if isinstance(sc, (int, float)) else tuple(sc)
        return anchor


def place_modular_townhouse(
    kit: ModularKitLibrary,
    collection,
    origin_xyz,
    yaw_deg=0.0,
    *,
    width_units=3,
    depth_units=2,
    floors=2,
    wall_style="plaster",
    district_mode="market",
    has_balcony=True,
    has_tower=False,
    seed=1,
    name=None,
):
    """Assemble a real multi-story modular medieval building from Quaternius Medieval Village MegaKit pieces."""
    rng = Random(seed)
    root = bpy.data.objects.new(name or f"Building_{origin_xyz[0]:.0f}_{origin_xyz[1]:.0f}", None)
    collection.objects.link(root)
    root.location = origin_xyz
    root.rotation_euler.z = radians(yaw_deg)

    unit_w = 2.0
    floor_h = 3.123
    w_tot = width_units * unit_w
    d_tot = depth_units * unit_w

    def wall_piece(is_front, fl, idx):
        if fl == 0 and is_front and idx == width_units // 2:
            return "Wall_Plaster_Door_Round.fbx" if wall_style == "plaster" else "Wall_UnevenBrick_Door_Round.fbx"
        if fl > 0 and (idx % 2 == 0 or width_units <= 2):
            choices = (
                ("Wall_Plaster_Window_Wide_Round.fbx", "Wall_Plaster_Window_Thin_Round.fbx", "Wall_Plaster_WoodGrid.fbx")
                if wall_style == "plaster"
                else ("Wall_UnevenBrick_Window_Wide_Round.fbx", "Wall_UnevenBrick_Window_Thin_Round.fbx")
            )
            return rng.choice(choices)
        if fl == 0 and idx % 2 == 1:
            return "Wall_Plaster_Window_Wide_Flat.fbx" if wall_style == "plaster" else "Wall_UnevenBrick_Window_Wide_Flat.fbx"
        return "Wall_Plaster_Straight.fbx" if wall_style == "plaster" else "Wall_UnevenBrick_Straight.fbx"

    # Build Perimeter Walls + Upper Wood Trim / Balconies / Vines across floors
    for fl in range(floors):
        z = fl * floor_h
        # Front (-Y facing street) & Back (+Y)
        for ix in range(width_units):
            lx = (ix - (width_units - 1) * 0.5) * unit_w
            f_asset = wall_piece(True, fl, ix)
            b_asset = wall_piece(False, fl, ix)
            p_f = kit.spawn(f_asset, collection, (lx, -d_tot * 0.5, z), 0.0, district_mode=district_mode)
            p_b = kit.spawn(b_asset, collection, (lx, d_tot * 0.5, z), 180.0, district_mode=district_mode)
            if p_f:
                p_f.parent = root
            if p_b:
                p_b.parent = root
            # Lower district ivy or upper district ornate balcony
            if has_balcony and fl == 1 and ix == width_units // 2:
                bal = kit.spawn("Balcony_Simple_Straight.fbx", collection, (lx, -d_tot * 0.5, z), 0.0, district_mode=district_mode)
                if bal:
                    bal.parent = root
            if district_mode == "lower" and fl == 0 and rng.random() < 0.45:
                vine = kit.spawn(rng.choice(("Prop_Vine1.fbx", "Prop_Vine2.fbx", "Prop_Vine4.fbx")), collection, (lx, -d_tot * 0.5 - 0.14, z), 0.0, district_mode=district_mode)
                if vine:
                    vine.parent = root

        # Side walls (-X and +X)
        for iy in range(depth_units):
            ly = (iy - (depth_units - 1) * 0.5) * unit_w
            sl = wall_piece(False, fl, iy)
            sr = wall_piece(False, fl, iy)
            p_l = kit.spawn(sl, collection, (-w_tot * 0.5, ly, z), -90.0, district_mode=district_mode)
            p_r = kit.spawn(sr, collection, (w_tot * 0.5, ly, z), 90.0, district_mode=district_mode)
            if p_l:
                p_l.parent = root
            if p_r:
                p_r.parent = root

        # Exterior corners
        c_asset = "Corner_Exterior_Wood.fbx" if wall_style == "plaster" else "Corner_Exterior_Brick.fbx"
        for cx, cy, cyaw in (
            (-w_tot * 0.5, -d_tot * 0.5, 0.0),
            (w_tot * 0.5, -d_tot * 0.5, 90.0),
            (w_tot * 0.5, d_tot * 0.5, 180.0),
            (-w_tot * 0.5, d_tot * 0.5, -90.0),
        ):
            co = kit.spawn(c_asset, collection, (cx, cy, z), cyaw, district_mode=district_mode)
            if co:
                co.parent = root

    # Solid Interior Backing Shell + Grounded Stone Foundation Plinth (eliminates see-through holes & floating corners)
    def _add_shell(label, sx, sy, sz, z_off, mat_pack, is_core=False, emit_warm=0.0):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= sx
            v.co.y *= sy
            v.co.z = v.co.z * sz + z_off
        me = bpy.data.meshes.new(label)
        bm.to_mesh(me)
        bm.free()
        so = bpy.data.objects.new(label, me)
        ensure_mesh_uvs(so, scale=0.5)
        collection.objects.link(so)
        so.parent = root
        m_obj = kit._get_pbr(mat_pack, suffix=f"{district_mode}_{'Core' if is_core else 'Plinth'}")
        if is_core and m_obj.use_nodes:
            # Dark warm-lit or dim shadowed interior glass/timber backing so open windows never render flat gray!
            m_obj = m_obj.copy()
            m_obj.name = f"{m_obj.name}_{label}"
            pbr = next((n for n in m_obj.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if pbr:
                for lnk in list(m_obj.node_tree.links):
                    if lnk.to_socket == pbr.inputs["Base Color"]:
                        m_obj.node_tree.links.remove(lnk)
                pbr.inputs["Base Color"].default_value = (0.04, 0.035, 0.03, 1.0) if district_mode == "lower" else (0.14, 0.09, 0.04, 1.0)
                pbr.inputs["Roughness"].default_value = 0.88
                if emit_warm > 0.0 and "Emission Color" in pbr.inputs:
                    pbr.inputs["Emission Color"].default_value = (0.58, 0.36, 0.14, 1.0)
                    pbr.inputs["Emission Strength"].default_value = emit_warm
        so.data.materials.append(m_obj)

    _add_shell(
        f"{root.name}_Plinth",
        w_tot + 0.22,
        d_tot + 0.22,
        7.50,
        -3.60,
        "Castle_Limestone" if district_mode == "upper" else "Weathered_Stone",
        is_core=False,
    )
    # Entrance stone threshold steps so doorways transition cleanly onto cobblestone streets
    if floors >= 1 and w_tot >= 2.2:
        _add_shell(
            f"{root.name}_ThresholdStep",
            min(2.2, w_tot * 0.45),
            0.78,
            0.34,
            -0.02,
            "Castle_Limestone" if district_mode == "upper" else "Weathered_Stone",
            is_core=False,
        )
        step_obj = bpy.data.objects.get(f"{root.name}_ThresholdStep")
        if step_obj is not None:
            step_obj.location.y = -d_tot * 0.5 - 0.34
    _add_shell(
        f"{root.name}_Core",
        max(1.2, w_tot - 0.56),
        max(1.2, d_tot - 0.56),
        max(1.0, floors * floor_h - 0.25),
        floors * floor_h * 0.5,
        "Dark_Oak_Planks",
        is_core=True,
        emit_warm=0.0 if district_mode == "lower" else 0.16,
    )

    # Pitched Roof + Chimney + Optional Tower
    roof_z = floors * floor_h
    w_m = max(4, min(8, width_units * 2))
    d_m = max(4, min(14, depth_units * 2))
    roof_name = f"Roof_RoundTiles_{w_m if w_m in (4,6,8) else 6}x{d_m if d_m in (4,6,8,10,12,14) else 4}.fbx"
    if roof_name.lower() not in kit.file_index:
        roof_name = "Roof_RoundTiles_4x4.fbx"
    roof = kit.spawn(roof_name, collection, (0.0, 0.0, roof_z), 0.0, scale=(w_tot / max(4.0, w_m), d_tot / max(4.0, d_m), 1.0), district_mode=district_mode)
    if roof:
        roof.parent = root

    if rng.random() < 0.7:
        chim = kit.spawn(rng.choice(("Prop_Chimney.fbx", "Prop_Chimney2.fbx")), collection, (w_tot * 0.28, d_tot * 0.12, roof_z + 1.8), 0.0, district_mode=district_mode)
        if chim:
            chim.parent = root

    if has_tower:
        tw_z = roof_z + 0.15
        tw = kit.spawn("Roof_Tower_RoundTiles.fbx", collection, (w_tot * 0.3, 0.0, tw_z), 0.0, scale=1.05, district_mode=district_mode)
        if tw:
            tw.parent = root
    return root


def place_modular_palace_complex(kit: ModularKitLibrary, collection, origin_xyz, yaw_deg=0.0):
    """Build the monumental Royal Palace citadel of Radawn from layered modular Quaternius arches, keeps, towers, and marble plinths."""
    root = bpy.data.objects.new("Radawn_Royal_Palace_Complex", None)
    collection.objects.link(root)
    root.location = origin_xyz
    root.rotation_euler.z = radians(yaw_deg)

    # Central Grand Citadel Keep (6x4 units, 4 stories) + Flanking Wing Pavilions + Cathedral Towers
    main_keep = place_modular_townhouse(
        kit, collection, (0.0, 0.0, 0.0), 0.0,
        width_units=6, depth_units=4, floors=4, wall_style="plaster",
        district_mode="upper", has_balcony=True, has_tower=False, seed=101, name="Palace_CentralKeep"
    )
    main_keep.parent = root

    for sx in (-9.5, 9.5):
        wing = place_modular_townhouse(
            kit, collection, (sx, -1.5, 0.0), 0.0,
            width_units=3, depth_units=3, floors=3, wall_style="plaster",
            district_mode="upper", has_balcony=True, has_tower=False, seed=int(abs(sx) * 11), name=f"Palace_Wing_{sx:+.0f}"
        )
        wing.parent = root
        # Towering spire crown flush atop 3-story wing (3 * 3.123 = 9.37m)
        spire = kit.spawn("Roof_Tower_RoundTiles.fbx", collection, (sx, -1.5, 9.37), 0.0, scale=1.42, district_mode="upper")
        if spire:
            spire.parent = root

    # Grand central Cathedral Spire flush atop 4-story keep (4 * 3.123 = 12.49m)
    center_spire = kit.spawn("Roof_Tower_RoundTiles.fbx", collection, (0.0, 0.0, 12.49), 0.0, scale=1.80, district_mode="upper")
    if center_spire:
        center_spire.parent = root

    for ax in (-5.0, -2.5, 0.0, 2.5, 5.0):
        arch = kit.spawn("Arch_Gothic_RoundColumn.fbx", collection, (ax, -5.2, 0.0), 0.0, scale=1.25, district_mode="upper")
        if arch:
            arch.parent = root
    return root
