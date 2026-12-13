"""Universal Interior Asset Registry: Quaternius/FBX/GLB discovery, bounds normalization, and procedural furniture."""
from math import cos, pi, radians, sin
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

from forge.components import _assign_box_uvs, _create_box_part, _finalize_bmesh
from geometry.importers import load_objects
from studio.shading import build_texture_index, relink_images


# Built-in semantic catalog mapping functional types -> dimensions [w, d, h], support surface, interaction type, and optional MegaKit FBX
FURNITURE_CATALOG = {
    "bed": {"dims": [1.55, 2.05, 0.95], "support": "floor", "wall_back": True, "interact": "sleep", "layer": "primary_furniture", "fbx": ("Bed_Twin1.fbx", "Bed_Twin2.fbx")},
    "bed_hospital": {"dims": [1.05, 2.05, 0.98], "support": "floor", "wall_back": True, "interact": "rest", "layer": "primary_furniture", "fbx": ()},
    "sofa": {"dims": [1.95, 0.88, 0.84], "support": "floor", "wall_back": False, "interact": "sit", "layer": "primary_furniture", "fbx": ("Bench.fbx",)},
    "table_dining": {"dims": [1.70, 0.95, 0.76], "support": "floor", "wall_back": False, "interact": "use", "layer": "primary_furniture", "fbx": ("Table_Large.fbx",)},
    "table_coffee": {"dims": [1.10, 0.62, 0.44], "support": "floor", "wall_back": False, "interact": "use", "layer": "secondary_furniture", "fbx": ()},
    "desk": {"dims": [1.45, 0.74, 0.76], "support": "floor", "wall_back": True, "interact": "work", "layer": "primary_furniture", "fbx": ("Workbench.fbx",)},
    "chair": {"dims": [0.54, 0.54, 0.90], "support": "floor", "wall_back": False, "interact": "sit", "layer": "secondary_furniture", "fbx": ("Chair_1.fbx",)},
    "stool": {"dims": [0.42, 0.42, 0.52], "support": "floor", "wall_back": False, "interact": "sit", "layer": "secondary_furniture", "fbx": ("Stool.fbx",)},
    "bookshelf": {"dims": [1.35, 0.42, 1.95], "support": "floor", "wall_back": True, "interact": "read", "layer": "primary_furniture", "fbx": ("Bookcase_2.fbx",)},
    "cabinet": {"dims": [1.10, 0.48, 1.45], "support": "floor", "wall_back": True, "interact": "open", "layer": "primary_furniture", "fbx": ("Cabinet.fbx",)},
    "nightstand": {"dims": [0.54, 0.46, 0.58], "support": "floor", "wall_back": True, "interact": "use", "layer": "secondary_furniture", "fbx": ("Nightstand_Shelf.fbx",)},
    "kitchen_counter": {"dims": [2.20, 0.68, 0.90], "support": "floor", "wall_back": True, "interact": "cook", "layer": "primary_furniture", "fbx": ()},
    "tavern_bar": {"dims": [2.50, 0.78, 1.05], "support": "floor", "wall_back": False, "interact": "serve", "layer": "primary_furniture", "fbx": ()},
    "workbench": {"dims": [1.75, 0.75, 0.90], "support": "floor", "wall_back": True, "interact": "craft", "layer": "primary_furniture", "fbx": ("Workbench_Drawers.fbx", "Workbench.fbx")},
    "throne": {"dims": [1.15, 0.95, 1.85], "support": "floor", "wall_back": True, "interact": "sit", "layer": "primary_furniture", "fbx": ()},
    "scifi_console": {"dims": [1.85, 0.78, 1.08], "support": "floor", "wall_back": False, "interact": "operate", "layer": "primary_furniture", "fbx": ()},
    "crate_stack": {"dims": [0.95, 0.95, 0.95], "support": "floor", "wall_back": True, "interact": "open", "layer": "secondary_furniture", "fbx": ("Crate_Wooden.fbx", "Barrel.fbx")},
    "rug": {"dims": [2.40, 1.65, 0.025], "support": "floor", "wall_back": False, "interact": "none", "layer": "decorative_props", "fbx": ()},
    "painting": {"dims": [1.05, 0.06, 0.78], "support": "wall", "wall_back": True, "interact": "view", "layer": "decorative_props", "fbx": ("Banner_1.fbx",)},
    "chandelier": {"dims": [0.95, 0.95, 0.65], "support": "ceiling", "wall_back": False, "interact": "light", "layer": "architectural_detail", "fbx": ("Chandelier.fbx",)},
    "table_lamp": {"dims": [0.28, 0.28, 0.42], "support": "tabletop", "wall_back": False, "interact": "light", "layer": "functional_props", "fbx": ("CandleStick_Triple.fbx", "CandleStick.fbx")},
    "book_stack": {"dims": [0.30, 0.24, 0.16], "support": "tabletop", "wall_back": False, "interact": "read", "layer": "decorative_props", "fbx": ("Book_Stack_1.fbx", "Book_Stack_2.fbx")},
    "mug_set": {"dims": [0.22, 0.22, 0.16], "support": "tabletop", "wall_back": False, "interact": "use", "layer": "functional_props", "fbx": ("Mug.fbx", "Bottle_1.fbx")},
    "vase_plant": {"dims": [0.34, 0.34, 0.56], "support": "floor", "wall_back": False, "interact": "none", "layer": "decorative_props", "fbx": ("Vase_2.fbx",)},
}


def discover_external_prop_paths(extra_dirs=()):
    """Scan local Quaternius / Studio asset directories for supported modular furniture models without altering sources."""
    roots = []
    env_root = os.environ.get("EVEN_ROSES_ASSETS")
    if env_root:
        roots.append(Path(env_root))
    desktop_root = Path.home() / "Desktop" / "Even Roses Die"
    if desktop_root.is_dir():
        roots.append(desktop_root)
    roots.extend(Path(d) for d in extra_dirs)

    found = {}
    for root in roots:
        if not root.is_dir():
            continue
        for ext in ("*.fbx", "*.glb", "*.gltf", "*.obj"):
            for fp in root.rglob(ext):
                if "Fantasy Props" in str(fp) or "Medieval" in str(fp) or extra_dirs:
                    found.setdefault(fp.name, fp)
    return found


def inspect_and_normalize_mesh_template(mesh_objs, role_name):
    """Measure imported geometry, shift origin to bottom-center, and attach semantic metadata."""
    pts = [obj.matrix_world @ Vector(c) for obj in mesh_objs if obj.type == "MESH" for c in obj.bound_box]
    if not pts:
        return None
    min_x, max_x = min(p.x for p in pts), max(p.x for p in pts)
    min_y, max_y = min(p.y for p in pts), max(p.y for p in pts)
    min_z, max_z = min(p.z for p in pts), max(p.z for p in pts)
    cx, cy = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y)
    size = [round(max_x - min_x, 3), round(max_y - min_y, 3), round(max_z - min_z, 3)]
    for obj in mesh_objs:
        if obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            v.co.x -= cx
            v.co.y -= cy
            v.co.z -= min_z
        obj.data.update()
        obj["atelier_asset_role"] = role_name
    return {"measured_dims": size, "origin_normalized": "bottom_center"}


class InteriorAssetRegistry:
    """Builds/imports reusable instanced furniture templates respecting master preservation & setting styles."""

    def __init__(self, spec, mats, art_profile=None, asset_dirs=()):
        self.spec = spec
        self.mats = mats
        self.art_profile = art_profile
        self.external_map = discover_external_prop_paths(asset_dirs)
        self.cache = {}  # (kind, style_id) -> {"mesh": bpy.types.Mesh, "dims": [w, d, h], "practical": bool, ...}
        self._tex_index = None

    def get_template(self, kind):
        style_id = self.spec.data["identity"]["style_profile"]
        quality = self.spec.data["appearance"]["quality_tier"]
        key = (kind, style_id, quality)
        if key in self.cache:
            return self.cache[key]

        meta = FURNITURE_CATALOG.get(kind, FURNITURE_CATALOG["crate_stack"])
        # Use Quaternius external props for historic/fantasy settings when available (unless modern/scifi/hospital explicit procedural fits better)
        setting_uses_fantasy = self.spec.data["identity"]["category"] not in ("scifi", "hospital", "office") and style_id not in ("modern_contemporary", "scifi_starship", "institutional_civic")
        if setting_uses_fantasy and quality != "blockout":
            for fname in meta.get("fbx", ()):
                if fname in self.external_map:
                    loaded = self._import_external_as_template(kind, self.external_map[fname], meta)
                    if loaded is not None:
                        self.cache[key] = loaded
                        return loaded

        tpl = self._build_procedural_template(kind, style_id, quality, meta)
        self.cache[key] = tpl
        return tpl

    def _import_external_as_template(self, kind, filepath, meta):
        try:
            objs = load_objects(filepath)
        except Exception:
            return None
        meshes = [o for o in objs if o.type == "MESH"]
        if not meshes:
            return None
        if self._tex_index is None:
            self._tex_index = build_texture_index(filepath.parent.parent)
        relink_images(self._tex_index, extra_dirs=(filepath.parent, filepath.parent.parent / "Textures"))

        # Bake world transforms into one unified normalized bmesh cleanly (handles Y-up / cm FBX imports!)
        bpy.context.view_layer.update()
        bm = bmesh.new()
        collected_mats = []
        uv_dst = bm.loops.layers.uv.verify()
        for obj in meshes:
            mat_map = {}
            for src_idx, m in enumerate(obj.data.materials):
                if m not in collected_mats:
                    collected_mats.append(m)
                mat_map[src_idx] = collected_mats.index(m)
            bm_part = bmesh.new()
            bm_part.from_mesh(obj.data)
            bmesh.ops.transform(bm_part, matrix=obj.matrix_world, verts=bm_part.verts)
            uv_src = bm_part.loops.layers.uv.active
            vert_remap = {}
            for v in bm_part.verts:
                vert_remap[v.index] = bm.verts.new(v.co)
            for f in bm_part.faces:
                try:
                    nf = bm.faces.new([vert_remap[v.index] for v in f.verts])
                    nf.material_index = mat_map.get(f.material_index, 0)
                    nf.smooth = f.smooth
                    if uv_src is not None:
                        for l_src, l_dst in zip(f.loops, nf.loops):
                            l_dst[uv_dst].uv = l_src[uv_src].uv
                except ValueError:
                    pass
            bm_part.free()

        for obj in objs:
            bpy.data.objects.remove(obj, do_unlink=True)

        if not bm.verts:
            bm.free()
            return None

        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
        min_z = min(zs)
        h_raw = max(1e-4, max(zs) - min_z)
        target_h = meta["dims"][2]
        scale_fix = target_h / h_raw if (h_raw > target_h * 2.5 or h_raw < target_h * 0.4) else 1.0
        for v in bm.verts:
            v.co.x = (v.co.x - cx) * scale_fix
            v.co.y = (v.co.y - cy) * scale_fix
            v.co.z = (v.co.z - min_z) * scale_fix

        xs2 = [v.co.x for v in bm.verts]
        ys2 = [v.co.y for v in bm.verts]
        zs2 = [v.co.z for v in bm.verts]
        dims = [round(max(xs2) - min(xs2), 3), round(max(ys2) - min(ys2), 3), round(max(zs2) - min(zs2), 3)]

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh_data = bpy.data.meshes.new(f"Proto_Ext_{kind}_{filepath.stem}")
        bm.to_mesh(mesh_data)
        bm.free()
        from studio.material_studio import apply_material_profile, classify_material_class
        for m in collected_mats:
            if m is not None:
                if self.art_profile is not None:
                    apply_material_profile(m, profile=self.art_profile, mat_class=classify_material_class(m.name), quality="preview")
                mesh_data.materials.append(m)
        if not mesh_data.materials:
            mesh_data.materials.append(self.mats["trim"])

        return {
            "kind": kind,
            "mesh": mesh_data,
            "dims": dims,
            "practical": meta["interact"] == "light",
            "source_file": str(filepath),
            "meta": meta,
        }

    def _build_procedural_template(self, kind, style_id, quality, meta):
        """Construct detailed multi-material beveled furniture/prop geometry matching the production style."""
        bm = bmesh.new()
        w, d, h = meta["dims"]
        # Slot mapping: 0=trim(wood/metal frame), 1=fabric, 2=wall/stone/counter, 3=metal, 4=emissive, 5=glass
        practical = False
        is_modern = style_id in ("modern_contemporary", "institutional_civic")
        is_scifi = style_id == "scifi_starship"
        emissive_slot = 4

        if kind == "bed":
            leg_s = 0.08
            _create_box_part(bm, (0, 0, 0.22), (w, d, 0.14), 0)  # bed frame
            _create_box_part(bm, (0, d * 0.5 - 0.04, 0.50), (w, 0.08, 0.90), 0)  # headboard
            _create_box_part(bm, (0, -d * 0.5 + 0.03, 0.30), (w, 0.06, 0.52), 0)  # footboard
            for sx in (-1, 1):
                for sy in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.45), sy * (d * 0.45), 0.12), (leg_s, leg_s, 0.24), 0)
            _create_box_part(bm, (0, -0.02, 0.36), (w - 0.10, d - 0.14, 0.20), 1)  # mattress/blanket
            _create_box_part(bm, (-w * 0.24, d * 0.34, 0.49), (w * 0.38, 0.32, 0.10), 2)  # pillow 1
            _create_box_part(bm, (w * 0.24, d * 0.34, 0.49), (w * 0.38, 0.32, 0.10), 2)  # pillow 2
        elif kind == "bed_hospital":
            _create_box_part(bm, (0, 0, 0.42), (w, d, 0.08), 3)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.44), sy * (d * 0.44), 0.21), (0.05, 0.05, 0.42), 3)
                _create_box_part(bm, (sx * (w * 0.49), 0.0, 0.64), (0.03, d * 0.65, 0.24), 3)  # guard rails
            _create_box_part(bm, (0, 0, 0.54), (w - 0.08, d - 0.10, 0.16), 2)
            _create_box_part(bm, (0, d * 0.36, 0.64), (w * 0.62, 0.28, 0.08), 1)
        elif kind == "sofa":
            _create_box_part(bm, (0, 0, 0.22), (w, d, 0.24), 1)
            _create_box_part(bm, (0, d * 0.39, 0.56), (w, 0.18, 0.48), 1)
            for sx in (-1, 1):
                _create_box_part(bm, (sx * (w * 0.45), 0.0, 0.40), (0.16, d * 0.96, 0.36), 1)
                for sy in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.42), sy * (d * 0.38), 0.06), (0.07, 0.07, 0.12), 0 if not is_modern else 3)
        elif kind in ("table_dining", "table_coffee", "desk", "workbench"):
            top_z = h - 0.03
            _create_box_part(bm, (0, 0, top_z), (w, d, 0.06), 0 if not is_scifi else 3)
            _create_box_part(bm, (0, 0, top_z - 0.07), (w - 0.12, d - 0.12, 0.08), 0)
            leg_mat = 3 if is_modern or is_scifi else 0
            for sx in (-1, 1):
                for sy in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.44), sy * (d * 0.42), (top_z - 0.03) * 0.5), (0.07, 0.07, top_z - 0.03), leg_mat)
            if kind == "desk":
                _create_box_part(bm, (w * 0.29, 0.0, (top_z - 0.06) * 0.5), (w * 0.34, d - 0.08, top_z - 0.08), 0)
        elif kind in ("chair", "stool", "throne"):
            seat_h = 0.46 if kind != "stool" else h
            _create_box_part(bm, (0, 0, seat_h), (w, d, 0.06), 1 if kind != "stool" else 0)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.40), sy * (d * 0.40), seat_h * 0.48), (0.055, 0.055, seat_h), 0)
            if kind != "stool":
                _create_box_part(bm, (0, d * 0.42, (seat_h + h) * 0.5), (w * 0.92, 0.06, h - seat_h), 0 if kind == "chair" else 1)
            if kind == "throne":
                _create_box_part(bm, (0, 0, 0.09), (w * 1.35, d * 1.35, 0.18), 2)
                for sx in (-1, 1):
                    _create_box_part(bm, (sx * (w * 0.46), 0, seat_h + 0.20), (0.10, d * 0.88, 0.12), 3)
        elif kind in ("bookshelf", "cabinet", "nightstand"):
            _create_box_part(bm, (0, d * 0.45, h * 0.5), (w, 0.04, h), 0)
            for sx in (-1, 1):
                _create_box_part(bm, (sx * (w * 0.48), 0, h * 0.5), (0.05, d, h), 0)
            levels = 4 if kind == "bookshelf" else (3 if kind == "cabinet" else 2)
            for lv in range(levels + 1):
                sz = 0.04 + lv * ((h - 0.08) / levels)
                _create_box_part(bm, (0, 0, sz), (w - 0.04, d, 0.045), 0)
            if kind == "bookshelf" and quality != "blockout":
                for lv in range(levels):
                    sz = 0.07 + lv * ((h - 0.08) / levels) + 0.14
                    _create_box_part(bm, (-w * 0.18, -0.02, sz), (w * 0.42, d * 0.6, 0.24), 1)
            elif kind in ("cabinet", "nightstand"):
                _create_box_part(bm, (0, -d * 0.46, h * 0.5), (w - 0.08, 0.03, h - 0.12), 0)
                _create_box_part(bm, (0, -d * 0.49, h * 0.58), (0.14, 0.03, 0.04), 3)
        elif kind in ("kitchen_counter", "tavern_bar"):
            _create_box_part(bm, (0, 0, h * 0.46), (w, d - 0.06, h * 0.92), 0)
            _create_box_part(bm, (0, 0, h - 0.03), (w + 0.06, d + 0.04, 0.06), 2)
            if kind == "kitchen_counter":
                _create_box_part(bm, (-w * 0.24, 0, h + 0.01), (0.48, 0.36, 0.04), 3)
        elif kind == "scifi_console":
            _create_box_part(bm, (0, 0, h * 0.38), (w, d * 0.72, h * 0.76), 3)
            _create_box_part(bm, (0, -0.08, h * 0.78), (w * 0.96, d * 0.85, 0.08), 3)
            _create_box_part(bm, (0, d * 0.22, h * 0.95), (w * 0.82, 0.06, 0.36), emissive_slot)
            practical = True
        elif kind == "rug":
            _create_box_part(bm, (0, 0, 0.012), (w, d, 0.022), 1)
            _create_box_part(bm, (0, 0, 0.015), (w * 0.78, d * 0.72, 0.024), 0)
        elif kind == "painting":
            _create_box_part(bm, (0, 0, h * 0.5), (w, 0.05, h), 0)
            _create_box_part(bm, (0, -0.02, h * 0.5), (w - 0.10, 0.02, h - 0.10), 1)
        elif kind in ("chandelier", "table_lamp"):
            practical = True
            if kind == "chandelier" and is_modern:
                # Sleek contemporary ring pendant + glowing opal globes
                _create_box_part(bm, (0, 0, 0.48), (0.04, 0.04, 0.34), 3)
                bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.44, radius2=0.44, depth=0.05, matrix=Matrix.Translation((0, 0, 0.28)))
                for f in bm.faces:
                    f.material_index = 3
                for k in range(3):
                    ang = k * (2.0 * pi / 3.0)
                    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.08, matrix=Matrix.Translation((0.36 * cos(ang), 0.36 * sin(ang), 0.22)))
                for f in bm.faces:
                    if f.calc_center_median().z < 0.255:
                        f.material_index = emissive_slot
            elif kind == "chandelier" and is_scifi:
                # Linear bulkhead alloy light bar with cool emissive diffuser
                _create_box_part(bm, (0, 0, 0.45), (0.14, 0.06, 0.32), 3)
                _create_box_part(bm, (0, 0, 0.26), (w * 1.15, 0.26, 0.08), 3)
                _create_box_part(bm, (0, 0, 0.21), (w * 1.02, 0.18, 0.03), emissive_slot)
            elif kind == "chandelier":
                _create_box_part(bm, (0, 0, 0.45), (0.06, 0.06, 0.40), 3)
                _create_box_part(bm, (0, 0, 0.20), (w * 0.8, w * 0.8, 0.06), 3)
                for k in range(4):
                    ang = k * (pi * 0.5)
                    _create_box_part(bm, (0.34 * cos(ang), 0.34 * sin(ang), 0.28), (0.09, 0.09, 0.14), emissive_slot)
            else:
                _create_box_part(bm, (0, 0, 0.14), (0.12, 0.12, 0.28), 3)
                _create_box_part(bm, (0, 0, 0.32), (0.24, 0.24, 0.16), emissive_slot)
        elif kind in ("book_stack", "mug_set", "vase_plant"):
            if kind == "book_stack":
                _create_box_part(bm, (0, 0, 0.04), (0.26, 0.20, 0.06), 1)
                _create_box_part(bm, (0.01, -0.01, 0.10), (0.22, 0.18, 0.05), 0)
            elif kind == "mug_set":
                bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.05, radius2=0.055, depth=0.12, matrix=Matrix.Translation((0, 0, 0.06)))
                for f in bm.faces:
                    f.material_index = 2
            else:
                bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.11, radius2=0.14, depth=0.28, matrix=Matrix.Translation((0, 0, 0.14)))
                for f in bm.faces:
                    f.material_index = 2
                _create_box_part(bm, (0, 0, 0.38), (0.28, 0.28, 0.26), 1)
        else:
            # Generic beveled crate / storage container
            _create_box_part(bm, (0, 0, h * 0.5), (w, d, h), 0)
            _create_box_part(bm, (0, 0, h * 0.5), (w + 0.02, d + 0.02, 0.08), 3)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _assign_box_uvs(bm, scale=0.8)
        mesh_data = bpy.data.meshes.new(f"Proto_{kind}_{style_id}")
        bm.to_mesh(mesh_data)
        bm.free()

        emissive_mat = self.mats["emissive_cool"] if is_scifi else self.mats["emissive_warm"]
        for mat in (self.mats["trim"], self.mats["fabric"], self.mats["wall"], self.mats["metal"], emissive_mat, self.mats["glass"]):
            mesh_data.materials.append(mat)
        return {
            "kind": kind,
            "mesh": mesh_data,
            "dims": [round(w, 3), round(d, 3), round(h, 3)],
            "practical": practical,
            "source_file": None,
            "meta": meta,
        }
