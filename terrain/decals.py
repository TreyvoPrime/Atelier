"""Reusable Ground Decal System: conformal surface projection, cached PBR alpha decals, zero Z-fighting."""
from math import cos, pi, radians, sin
from pathlib import Path
from random import Random

import bpy
import bmesh
from mathutils import Vector
import numpy as np
import struct
import zlib

try:
    from PIL import Image
except ImportError:
    Image = None

from studio.art_direction import resolve_profile
from terrain.materials import load_image_cached


DECAL_TYPES = (
    "cracks",
    "dirt_stain",
    "moss",
    "water_stain",
    "worn_pavement",
    "footpath_wear",
    "fallen_leaves",
    "surface_discoloration",
    "wheel_tracks",
    "decorative_pavement",
    "localized_weathering",
)

_DECAL_ALIAS = {
    "crack": "cracks",
    "dirt": "dirt_stain",
    "stain": "water_stain",
    "wear": "worn_pavement",
    "leaves": "fallen_leaves",
    "tracks": "wheel_tracks",
    "medallion": "decorative_pavement",
    "weathering": "localized_weathering",
}


def resolve_decal_type(name):
    low = (name or "dirt_stain").strip().lower().replace(" ", "_").replace("-", "_")
    res = _DECAL_ALIAS.get(low, low)
    if res not in DECAL_TYPES:
        raise KeyError(f"Unknown decal type '{name}'. Supported: {list(DECAL_TYPES)}")
    return res


def _default_decal_cache():
    return Path(__file__).resolve().parent.parent / "build" / ".terrain_textures" / "decals"


def _radial_falloff(size):
    c = (np.arange(size, dtype=np.float32) + 0.5) / size * 2.0 - 1.0
    yy, xx = np.meshgrid(c, c, indexing="ij")
    r = np.hypot(xx, yy)
    fall = np.clip(1.0 - r, 0.0, 1.0)
    return (fall * fall * (3.0 - 2.0 * fall)) * np.exp(-r * r * 1.6), xx, yy


def _fbm(size, seed=11, base_k=4, octaves=4):
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp, tot = 1.0, 0.0
    ky, kx = np.meshgrid(np.fft.fftfreq(size) * size, np.fft.fftfreq(size) * size, indexing="ij")
    kr = np.hypot(kx, ky)
    for o in range(octaves):
        k = base_k * (2 ** o)
        ph = rng.uniform(0.0, 2.0 * np.pi, size=(size, size))
        spec = np.exp(-0.5 * ((kr - k) / max(1.0, k * 0.55)) ** 2) * (np.cos(ph) + 1j * np.sin(ph))
        spec[0, 0] = 0.0
        comp = np.fft.ifft2(spec).real.astype(np.float32)
        comp -= comp.min()
        comp /= max(1e-6, comp.max())
        acc += comp * amp
        tot += amp
        amp *= 0.55
    acc /= max(1e-6, tot)
    return acc



def _write_png_pure(path, arr_u8):
    """Minimal stdlib-only PNG writer for RGBA (H,W,4) or Grayscale (H,W) uint8 arrays."""
    h, w = arr_u8.shape[:2]
    if arr_u8.ndim == 2:
        color_type = 0
        raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))
    else:
        color_type = 6
        raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))

    def _chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def _save_png(path, arr_float):
    arr_u8 = (np.clip(arr_float, 0.0, 1.0) * 255).round().astype(np.uint8)
    if Image is not None:
        Image.fromarray(arr_u8).save(path)
    else:
        _write_png_pure(path, arr_u8)


def generate_decal_textures(decal_type, out_dir=None, size=256):
    """Synthesize and cache RGBA + Roughness/Bump maps for any of the 11 decal classes."""
    dtype = resolve_decal_type(decal_type)
    cache = Path(out_dir or _default_decal_cache()).resolve() / dtype
    cache.mkdir(parents=True, exist_ok=True)
    col_p = cache / "Decal_RGBA.png"
    rgh_p = cache / "Decal_Rough.png"
    if col_p.is_file() and rgh_p.is_file():
        return {"BaseColor": str(col_p), "Roughness": str(rgh_p), "type": dtype}

    seed = (sum(ord(c) * (i + 1) for i, c in enumerate(dtype)) * 97) & 0xFFFF
    mask, xx, yy = _radial_falloff(size)
    n = _fbm(size, seed=seed, base_k=4, octaves=4)
    rng = np.random.default_rng(seed)

    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rough = np.full((size, size), 0.78, dtype=np.float32)

    if dtype == "cracks":
        ang = rng.uniform(0, 2 * np.pi, 10)
        line_a = np.zeros_like(xx)
        for a in ang:
            u = xx * cos(a) + yy * sin(a)
            v = -xx * sin(a) + yy * cos(a)
            wiggle = 0.06 * np.sin(u * 9.0 + n * 4.0)
            seg = np.exp(-((v - wiggle) / 0.024) ** 2) * np.clip(u * 1.4, 0.0, 1.0)
            line_a = np.maximum(line_a, seg)
        alpha = np.clip(line_a * np.clip(mask * 2.2, 0.0, 1.0) * 1.35, 0.0, 0.94)
        rgba[..., :3] = (0.07, 0.06, 0.05)
        rgba[..., 3] = alpha
        rough[:] = 0.92
    elif dtype in ("dirt_stain", "localized_weathering", "surface_discoloration"):
        alpha = np.clip((n * 0.85 + 0.15) * mask * 1.15, 0.0, 0.88)
        col = (0.24, 0.18, 0.12) if dtype == "dirt_stain" else (0.19, 0.18, 0.15)
        rgba[..., :3] = col
        rgba[..., 3] = alpha
        rough[:] = 0.88
    elif dtype == "moss":
        patches = np.clip((n - 0.32) / 0.38, 0.0, 1.0)
        alpha = np.clip(patches * mask * 0.92, 0.0, 0.95)
        rgba[..., 0] = 0.14 + 0.08 * n
        rgba[..., 1] = 0.28 + 0.14 * n
        rgba[..., 2] = 0.08 + 0.04 * n
        rgba[..., 3] = alpha
        rough[:] = 0.86
    elif dtype == "water_stain":
        ring = np.exp(-((np.hypot(xx, yy) - 0.45) / 0.16) ** 2)
        alpha = np.clip((n * 0.55 + ring * 0.45) * mask * 0.72, 0.0, 0.82)
        rgba[..., :3] = (0.12, 0.13, 0.14)
        rgba[..., 3] = alpha
        rough = np.clip(0.32 + 0.25 * n, 0.18, 0.65)
    elif dtype in ("worn_pavement", "footpath_wear"):
        center = np.clip(1.0 - np.hypot(xx, yy * 1.4), 0.0, 1.0)
        alpha = np.clip((center * 0.7 + n * 0.35) * mask * 0.75, 0.0, 0.85)
        rgba[..., :3] = (0.34, 0.29, 0.23)
        rgba[..., 3] = alpha
        rough[:] = 0.80
    elif dtype == "fallen_leaves":
        leaf_grid = np.zeros_like(xx)
        for _ in range(95):
            lx, ly = rng.uniform(-0.72, 0.72), rng.uniform(-0.72, 0.72)
            a = rng.uniform(0, 2 * np.pi)
            du = (xx - lx) * cos(a) + (yy - ly) * sin(a)
            dv = -(xx - lx) * sin(a) + (yy - ly) * cos(a)
            lmask = ((du / 0.055) ** 2 + (dv / 0.028) ** 2) <= 1.0
            tint = rng.choice([(0.56, 0.27, 0.10), (0.64, 0.42, 0.13), (0.38, 0.18, 0.08), (0.45, 0.35, 0.14)])
            leaf_grid[lmask] = 1.0
            for c_idx in range(3):
                rgba[..., c_idx] = np.where(lmask, tint[c_idx], rgba[..., c_idx])
        rgba[..., 3] = np.clip(leaf_grid * mask, 0.0, 1.0)
        rough[:] = 0.74
    elif dtype == "wheel_tracks":
        band = np.exp(-((np.abs(xx) - 0.38) / 0.12) ** 2)
        edge_f = np.clip(1.0 - np.abs(yy) / 0.92, 0.0, 1.0)
        alpha = np.clip(band * edge_f * (0.65 + 0.35 * n) * 0.82, 0.0, 0.9)
        rgba[..., :3] = (0.18, 0.13, 0.08)
        rgba[..., 3] = alpha
        rough = np.clip(0.55 - 0.20 * band, 0.25, 0.85)
    elif dtype == "decorative_pavement":
        r = np.hypot(xx, yy)
        rings = np.clip(np.exp(-((r - 0.65) / 0.06) ** 2) + np.exp(-((r - 0.32) / 0.05) ** 2), 0.0, 1.0)
        spokes = (np.abs(np.sin(np.arctan2(yy, xx) * 6.0)) > 0.92) & (r < 0.72) & (r > 0.25)
        pat = np.maximum(rings, spokes.astype(np.float32) * 0.85)
        rgba[..., :3] = (0.76, 0.67, 0.48)
        rgba[..., 3] = np.clip(pat * mask * 0.88, 0.0, 0.95)
        rough[:] = 0.54

    _save_png(col_p, rgba)
    _save_png(rgh_p, rough)
    return {"BaseColor": str(col_p), "Roughness": str(rgh_p), "type": dtype}


def build_decal_material(decal_type, *, profile="cinematic_anime"):
    """Build an alpha-blended, weather-aware decal material that prevents self-shadow artifacts."""
    dtype = resolve_decal_type(decal_type)
    prof = resolve_profile(profile)
    name = f"AtelierDecal_{dtype}_{prof['id']}"
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing

    maps = generate_decal_textures(dtype)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    link = nt.links.new

    uv = nt.nodes.new("ShaderNodeTexCoord")
    uv.location = (-600, 0)

    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.location = (-360, 160)
    tex_c.extension = "CLIP"
    tex_c.image = load_image_cached(maps["BaseColor"], "sRGB")
    link(uv.outputs["UV"], tex_c.inputs["Vector"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.location = (-360, -140)
    tex_r.extension = "CLIP"
    tex_r.image = load_image_cached(maps["Roughness"], "Non-Color")
    link(uv.outputs["UV"], tex_r.inputs["Vector"])

    wet_v = nt.nodes.new("ShaderNodeValue")
    wet_v.name = "atelier_weather_wet"
    wet_v.location = (-360, -340)
    wet_v.outputs[0].default_value = 0.0

    wet_mix = nt.nodes.new("ShaderNodeMix")
    wet_mix.data_type = "RGBA"
    wet_mix.blend_type = "MULTIPLY"
    wet_mix.location = (-80, 160)
    wet_mix.inputs[7].default_value = (0.58, 0.59, 0.63, 1.0)
    link(wet_v.outputs[0], wet_mix.inputs["Factor"])
    link(tex_c.outputs["Color"], wet_mix.inputs[6])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-80, -180)
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.015
    link(tex_c.outputs["Alpha"], bump.inputs["Height"])

    pbr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pbr.location = (180, 80)
    link(wet_mix.outputs[2], pbr.inputs["Base Color"])
    link(tex_r.outputs["Color"], pbr.inputs["Roughness"])
    link(bump.outputs["Normal"], pbr.inputs["Normal"])
    pbr.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in pbr.inputs:
        pbr.inputs["Specular IOR Level"].default_value = 0.14

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (180, -140)
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    mix_sh.location = (400, 60)
    link(tex_c.outputs["Alpha"], mix_sh.inputs["Fac"])
    link(transp.outputs["BSDF"], mix_sh.inputs[1])
    link(pbr.outputs["BSDF"], mix_sh.inputs[2])

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (580, 60)
    link(mix_sh.outputs["Shader"], out.inputs["Surface"])

    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    elif hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_skip_stylize"] = True
    mat["atelier_ground_decal"] = dtype
    mat["atelier_ground_surface"] = dtype
    mat["atelier_pbr_has_textures"] = True
    return mat


def _sample_ground_z_and_norm(x, y, heightfield, coords, scene=None):
    """Sample exact rendered ground/road surface via Blender ray_cast, falling back to heightfield."""
    if scene is not None:
        deps = bpy.context.evaluated_depsgraph_get()
        hit, loc, norm, _, obj, _ = scene.ray_cast(deps, Vector((x, y, 250.0)), Vector((0.0, 0.0, -1.0)))
        if hit and obj is not None and not obj.get("atelier_ground_decal"):
            return float(loc.z), (float(norm.x), float(norm.y), float(norm.z))
    if heightfield is not None and coords is not None:
        return coords.sample_height_and_normal(heightfield, x, y)
    return 0.0, (0.0, 0.0, 1.0)


def place_ground_decals(decal_specs, *, coords=None, heightfield=None, scene=None, collection=None, quality="production", profile="cinematic_anime"):
    """Create terrain- and road-conforming surface decal meshes with zero Z-fighting."""
    if (quality or "production").lower() == "draft" or not decal_specs:
        return []
    scene = scene or bpy.context.scene
    col = collection or scene.collection
    placed = []
    sub_n = 6 if quality in ("production", "cinematic") else 3

    for idx, cfg in enumerate(decal_specs):
        dtype = resolve_decal_type(cfg.get("type", "dirt_stain"))
        cx = float(cfg.get("x", cfg.get("center_x", 0.0)))
        cy = float(cfg.get("y", cfg.get("center_y", 0.0)))
        sx = max(0.3, float(cfg.get("width", cfg.get("size", 2.0))))
        sy = max(0.3, float(cfg.get("length", cfg.get("size", 2.0))))
        yaw = radians(float(cfg.get("yaw_deg", 0.0)))
        lift = float(cfg.get("normal_offset", 0.008))

        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        grid = []
        ca, sa = cos(yaw), sin(yaw)
        for iy in range(sub_n + 1):
            row = []
            fy = iy / sub_n
            ly = (fy - 0.5) * sy
            for ix in range(sub_n + 1):
                fx = ix / sub_n
                lx = (fx - 0.5) * sx
                wx = cx + lx * ca - ly * sa
                wy = cy + lx * sa + ly * ca
                wz, wn = _sample_ground_z_and_norm(wx, wy, heightfield, coords, scene=scene)
                v = bm.verts.new((wx + wn[0] * lift, wy + wn[1] * lift, wz + wn[2] * lift))
                row.append((v, fx, fy))
            grid.append(row)

        for r in range(sub_n):
            for c in range(sub_n):
                v00, u00, w00 = grid[r][c]
                v10, u10, w10 = grid[r][c + 1]
                v11, u11, w11 = grid[r + 1][c + 1]
                v01, u01, w01 = grid[r + 1][c]
                f = bm.faces.new([v00, v10, v11, v01])
                f.smooth = True
                for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    loop[uv_layer].uv = uv

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        name = cfg.get("id") or f"Decal_{idx:03d}_{dtype}"
        mesh = bpy.data.meshes.new(f"{name}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(build_decal_material(dtype, profile=profile))

        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        obj.visible_shadow = False
        obj.visible_diffuse = False
        obj.visible_glossy = False
        if hasattr(obj, "visible_transmission"):
            obj.visible_transmission = False
        obj["atelier_ground_decal"] = dtype
        placed.append(obj)
    return placed


def place_crater_decals(crater_result, *, coords=None, scene=None, collection=None, quality="production", profile="cinematic_anime"):
    """Wave 2 hook: place terrain-conforming decals from an ImpactCraterResult."""
    specs = []
    for hook in getattr(crater_result, "decal_hooks", []):
        d = dict(hook)
        d.setdefault("size", round(float(hook.get("radius", crater_result.radius)) * 2.0, 3))
        d.setdefault("yaw_deg", float(hook.get("rotation_deg", 0.0)))
        specs.append(d)
    return place_ground_decals(
        specs,
        coords=coords,
        heightfield=crater_result.heightfield,
        scene=scene,
        collection=collection,
        quality=quality,
        profile=profile,
    )
