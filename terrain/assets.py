"""Asset-first terrain asset discovery, non-destructive map derivation, and tileable PBR texture cache."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path

import numpy as np
try:
    from PIL import Image, ImageFilter
except ImportError:
    Image = None
    ImageFilter = None

from engine.spec import ROOT
from studio.asset_inventory import inventory


DEFAULT_TEXTURE_CACHE_DIR = ROOT / "build" / ".terrain_textures"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".bmp", ".webp"}
MODEL_EXTS = {".fbx", ".glb", ".gltf", ".blend", ".obj"}

# Categorized asset filename stem patterns for Quaternius & studio packs
MODEL_CATEGORY_RULES = (
    ("cobblestone_tile", ("floor_unevenbrick", "rockpath_round_wide", "rockpath_square_wide")),
    ("flagstone_tile", ("floor_brick", "floor_squarelarge", "floor_squares", "floor_standard", "floor_diamond")),
    ("brick_tile", ("floor_redbrick",)),
    ("wood_tile", ("floor_wooddark", "floor_woodlight")),
    ("stairs", ("stairs_exterior_straight", "stairs_exterior_platform", "stairs_exterior_sides", "stairs", "stairs_2")),
    ("bridge", ("bridgesection", "column_bridgesupport")),
    ("stepping_stones", ("rockpath_round_small", "rockpath_square_small", "rockpath_round_thin", "rockpath_square_thin")),
    ("pebbles", ("pebble_round", "pebble_square")),
    ("petals_leaves", ("petal_",)),
    ("grass", ("grass_common_short", "grass_common_tall", "grass_wispy_short", "grass_wispy_tall", "clover_1", "clover_2", "grass")),
    ("ferns_plants", ("fern_1", "plant_1", "plant_7")),
    ("flowers", ("flower_3_group", "flower_4_group", "flower_3_single", "flower_4_single", "bush_common_flowers")),
    ("mushrooms", ("mushroom_common", "mushroom_laetiporus")),
    ("rocks", ("rock_medium_",)),
    ("debris_bricks", ("prop_brick", "bricks", "brick")),
    ("vines", ("prop_vine",)),
    ("crops", ("wheat_1", "wheat_2", "wheat_3", "wheat_4", "wheat_crop", "corn_1", "corn_crop", "carrot_crop", "pumpkin_crop", "beet_crop", "lettuce_crop")),
    ("trees", ("commontree_", "pine_", "twistedtree_", "deadtree_", "tree_")),
    ("bushes", ("bush_common", "bush_")),
)


def default_asset_roots():
    """Return existing project asset roots to inspect in priority order."""
    candidates = []
    env_multi = os.environ.get("ATELIER_ASSET_ROOTS", "")
    for item in env_multi.split(os.pathsep):
        if item.strip():
            candidates.append(Path(item.strip()))
    env_erd = os.environ.get("EVEN_ROSES_ASSETS", "")
    if env_erd.strip():
        candidates.append(Path(env_erd.strip()))
    desktop_erd = Path.home() / "Desktop" / "Even Roses Die"
    candidates.append(desktop_erd)
    candidates.append(ROOT / "assets")

    seen = []
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except Exception:
            continue
        if resolved.is_dir() and resolved not in seen:
            seen.append(resolved)
    return seen


def _is_preferred_path(rel_posix):
    low = rel_posix.casefold()
    if "unity" in low or "unreal" in low or "godot" in low:
        return 2
    if "/fbx/" in low or "/textures/" in low or low.startswith("textures/"):
        return 0
    return 1


def discover_terrain_assets(asset_roots=None, force_refresh=False):
    """Recursively index terrain textures, PBR material packs, modular floors, roads, crops, and scatter."""
    roots = [Path(r).resolve() for r in (asset_roots if asset_roots is not None else default_asset_roots()) if Path(r).is_dir()]
    key = tuple(str(r) for r in roots)
    if force_refresh:
        _discover_cached.cache_clear()
    return _discover_cached(key)


@lru_cache(maxsize=8)
def _discover_cached(roots_key):
    roots = [Path(r) for r in roots_key]
    pbr_packs = {}
    texture_files = {}
    models = {cat: [] for cat, _ in MODEL_CATEGORY_RULES}
    all_models_by_name = {}

    for root in roots:
        # 1. Check manifest-backed PBR packs (e.g., Atelier_Medieval_Materials)
        for manifest_path in sorted(root.rglob("manifest.json")):
            pack_root = manifest_path.parent
            try:
                entries = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            if not isinstance(entries, list):
                continue
            for entry in entries:
                name = entry.get("name")
                if not name:
                    continue
                maps = {}
                for mkey, rel in entry.get("maps", {}).items():
                    fp = (pack_root / rel).resolve()
                    if fp.is_file():
                        maps[mkey] = str(fp)
                if maps:
                    pbr_packs[name] = {
                        "name": name,
                        "root": str(pack_root),
                        "resolution": int(entry.get("resolution", 1024)),
                        "maps": maps,
                    }

        # 2. Inventory images and models recursively via studio.asset_inventory
        records = list(inventory(root))
        img_records = []
        mod_records = []
        for rel_path, kind in records:
            if "slavic" in rel_path.as_posix().casefold():
                continue
            if kind == "image":
                img_records.append((_is_preferred_path(rel_path.as_posix()), len(str(rel_path)), rel_path))
            elif kind == "model":
                mod_records.append((_is_preferred_path(rel_path.as_posix()), len(str(rel_path)), rel_path))

        img_records.sort(key=lambda x: (x[0], x[1], x[2].as_posix().casefold()))
        for _, _, rel_path in img_records:
            stem_key = rel_path.name.casefold()
            if stem_key not in texture_files:
                texture_files[stem_key] = str((root / rel_path).resolve())

        mod_records.sort(key=lambda x: (x[0], x[1], x[2].as_posix().casefold()))
        for _, _, rel_path in mod_records:
            # Skip raw FBX (Unity) or glTF duplicates when standard FBX exists
            rel_low = rel_path.as_posix().casefold()
            if "fbx (unity)" in rel_low:
                continue
            ext = rel_path.suffix.casefold()
            if ext not in {".fbx", ".glb", ".gltf", ".blend"}:
                continue
            stem = rel_path.stem.casefold()
            name_low = rel_path.name.casefold()
            full_str = str((root / rel_path).resolve())
            if name_low not in all_models_by_name or ext == ".fbx":
                all_models_by_name[name_low] = full_str
            for cat, prefixes in MODEL_CATEGORY_RULES:
                if any(stem == p or stem.startswith(p) for p in prefixes):
                    if full_str not in models[cat]:
                        models[cat].append(full_str)
                    break

    # 3. Assemble semantic PBR texture sets from discovered images
    texture_sets = {}

    def _find_tex(*names):
        for n in names:
            p = texture_files.get(n.casefold())
            if p:
                return p
        return None

    quaternius_sets = {
        "uneven_brick": ("T_UnevenBrick_BaseColor.png", "T_UnevenBrick_Normal.png", "T_UnevenBrick_Roughness.png"),
        "brick": ("T_Brick_BaseColor.png", "T_Brick_Normal.png", "T_Brick_Roughness.png"),
        "red_brick": ("T_RedBrick_BaseColor.png", "T_Brick_Normal.png", "T_Brick_Roughness.png"),
        "rock_trim": ("T_RockTrim_BaseColor.png", "T_RockTrim_Normal.png", "T_RockTrim_ORM.png"),
        "wood_trim": ("T_WoodTrim_BaseColor.png", "T_WoodTrim_Normal.png", "T_WoodTrim_Roughness.png"),
        "plaster": ("T_Plaster_BaseColor.png", "T_Plaster_Normal.png", "T_Plaster_ORM.png"),
        "round_tiles": ("T_RoundTiles_BaseColor.png", "T_RoundTiles_Normal.png", "T_RoundTiles_Roughness.png"),
    }
    for sid, (bc, nm, rg) in quaternius_sets.items():
        bc_p = _find_tex(bc)
        if bc_p:
            entry = {"BaseColor": bc_p}
            nm_p = _find_tex(nm)
            rg_p = _find_tex(rg)
            if nm_p:
                entry["NormalGL"] = nm_p
            if rg_p:
                if "orm" in rg.lower():
                    entry["ORM"] = rg_p
                else:
                    entry["Roughness"] = rg_p
            texture_sets[sid] = entry

    for helper_key, fname in (
        ("noise_terrain", "T_Noise_Terrain.png"),
        ("bottom_wear", "T_BottomWear.png"),
        ("top_wear", "T_TopWear.png"),
        ("brushed_noise", "T_BrushedNoise.png"),
    ):
        fp = _find_tex(fname)
        if fp:
            texture_sets[helper_key] = {"BaseColor": fp}

    return {
        "roots": [str(r) for r in roots],
        "pbr_packs": pbr_packs,
        "texture_sets": texture_sets,
        "texture_files": texture_files,
        "models": models,
        "models_by_name": all_models_by_name,
    }


def _periodic_fbm(shape, octaves=5, base_freq=4, seed=101, lacunarity=2.0, gain=0.5, stretch=(1.0, 1.0)):
    """Generate strictly seamless tileable 2D FBM noise in [0, 1] using periodic trigonometric harmonics."""
    h, w = shape
    rng = np.random.default_rng(seed)
    # Build seamless periodic noise directly in Fourier frequency space!
    fy = np.fft.fftfreq(h) * h
    fx = np.fft.rfftfreq(w) * w
    kx, ky = np.meshgrid(fx * stretch[0], fy * stretch[1])
    k2 = kx * kx + ky * ky
    field = np.zeros((h, w), dtype=np.float64)

    amp = 1.0
    norm_sum = 0.0
    for oct_idx in range(octaves):
        freq_band = base_freq * (lacunarity ** oct_idx)
        # Band-limited radial Gaussian spectrum centered near freq_band
        sigma = max(1.0, freq_band * 0.55)
        band = np.exp(-0.5 * ((np.sqrt(k2) - freq_band) / sigma) ** 2)
        band[0, 0] = 0.0
        phase = rng.uniform(0.0, 2.0 * np.pi, size=band.shape)
        spec = band * (np.cos(phase) + 1j * np.sin(phase))
        comp = np.fft.irfft2(spec, s=(h, w))
        std = float(comp.std())
        if std > 1e-8:
            comp = comp / std
        field += comp * amp
        norm_sum += amp
        amp *= gain

    field /= max(1e-6, norm_sum)
    lo, hi = np.percentile(field, 1.5), np.percentile(field, 98.5)
    return np.clip((field - lo) / max(1e-6, hi - lo), 0.0, 1.0)


def _periodic_voronoi(shape, num_pts=48, seed=202, jitter=0.85, aspect=(1.0, 1.0), warp_xy=None):
    """Generate strictly periodic toroidal Voronoi distance fields (F1, F2-F1, cell_id) with optional warp."""
    h, w = shape
    rng = np.random.default_rng(seed)
    nx = max(2, int(round(np.sqrt(num_pts * aspect[0] / aspect[1]))))
    ny = max(2, int(round(num_pts / nx)))

    pts_y = []
    pts_x = []
    for j in range(ny):
        for i in range(nx):
            px = (i + 0.5 + rng.uniform(-0.5 * jitter, 0.5 * jitter)) / nx
            py = (j + 0.5 + rng.uniform(-0.5 * jitter, 0.5 * jitter)) / ny
            pts_x.append(px % 1.0)
            pts_y.append(py % 1.0)
    pts_x = np.asarray(pts_x, dtype=np.float32)
    pts_y = np.asarray(pts_y, dtype=np.float32)

    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    gx /= float(w)
    gy /= float(h)
    if warp_xy is not None:
        wx, wy = warp_xy
        gx = (gx + wx) % 1.0
        gy = (gy + wy) % 1.0

    f1 = np.full((h, w), 9e9, dtype=np.float32)
    f2 = np.full((h, w), 9e9, dtype=np.float32)
    best_id = np.zeros((h, w), dtype=np.int32)

    for idx in range(len(pts_x)):
        dx = np.abs(gx - pts_x[idx])
        dx = np.minimum(dx, 1.0 - dx) * aspect[0]
        dy = np.abs(gy - pts_y[idx])
        dy = np.minimum(dy, 1.0 - dy) * aspect[1]
        d = np.sqrt(dx * dx + dy * dy)
        m1 = d < f1
        f2 = np.where(m1, f1, np.minimum(f2, d))
        f1 = np.where(m1, d, f1)
        best_id = np.where(m1, idx, best_id)

    scale = max(1e-4, 1.0 / np.sqrt(max(1, len(pts_x))))
    return (
        np.clip(f1 / scale, 0.0, 1.5),
        np.clip((f2 - f1) / scale, 0.0, 1.5),
        best_id,
    )


def _hash_cid(cid):
    """Uniform [0..1] avalanche hash for integer cell IDs (avoids modulo grid striping)."""
    x = np.uint32(cid) + np.uint32(1)
    x ^= x >> np.uint32(16)
    x *= np.uint32(0x7FEB352D)
    x ^= x >> np.uint32(15)
    x *= np.uint32(0x846CA68B)
    x ^= x >> np.uint32(16)
    return (x & np.uint32(0xFFFF)).astype(np.float64) / 65535.0


def _height_to_normal_gl(height, strength=3.0):
    """Convert periodic [0..1] heightfield to OpenGL (+Y up) RGB tangent normal map [0..255]."""
    # Toroidal roll derivatives so edges match seamlessly!
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    # Notice numpy axis 0 increases downward in image coordinates, while OpenGL +Y is upward!
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([
        np.clip((nx / mag) * 0.5 + 0.5, 0.0, 1.0),
        np.clip((ny / mag) * 0.5 + 0.5, 0.0, 1.0),
        np.clip((nz / mag) * 0.5 + 0.5, 0.0, 1.0),
    ], axis=-1)
    return (rgb * 255.0).round().astype(np.uint8)


def _save_png(arr, path, mode="RGB"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.png")
    Image.fromarray(arr).save(tmp)
    tmp.replace(path)
    return str(path)


def derive_height_and_ao_from_pack(base_color_path, normal_path, out_dir, prefix, size=1024):
    """Non-destructively derive Height and AO maps from existing pack BaseColor + NormalGL maps."""
    out_root = Path(out_dir).resolve()
    h_path = out_root / f"{prefix}_Height.png"
    ao_path = out_root / f"{prefix}_AO.png"
    if h_path.is_file() and ao_path.is_file():
        return {"Height": str(h_path), "AO": str(ao_path)}

    with Image.open(base_color_path) as im:
        bc = np.asarray(im.convert("RGB").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    luma = 0.2126 * bc[..., 0] + 0.7152 * bc[..., 1] + 0.0722 * bc[..., 2]

    # Combine normalized luminance with integrated normal curvature if normal map present
    height = luma.copy()
    if normal_path and Path(normal_path).is_file():
        with Image.open(normal_path) as nim:
            nm = np.asarray(nim.convert("RGB").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        nx = nm[..., 0] * 2.0 - 1.0
        ny = -(nm[..., 1] * 2.0 - 1.0)
        # Integrate gradients in Fourier domain for seamless height estimate
        ky = np.fft.fftfreq(size)[:, None]
        kx = np.fft.fftfreq(size)[None, :]
        denom = (kx * kx + ky * ky)
        denom[0, 0] = 1.0
        fh = (-1j * kx * np.fft.fft2(nx) - 1j * ky * np.fft.fft2(ny)) / (2.0 * np.pi * denom)
        fh[0, 0] = 0.0
        int_h = np.real(np.fft.ifft2(fh))
        lo, hi = np.percentile(int_h, 2.0), np.percentile(int_h, 98.0)
        int_h = np.clip((int_h - lo) / max(1e-6, hi - lo), 0.0, 1.0)
        height = np.clip(0.55 * int_h + 0.45 * luma, 0.0, 1.0)

    # Derive AO emphasizing recessed mortar joints / cavities
    blur_h = np.asarray(
        Image.fromarray((height * 255.0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=max(3, size // 96))),
        dtype=np.float32,
    ) / 255.0
    cavity = np.clip(height - blur_h + 0.65, 0.0, 1.0)
    ao = np.clip(0.35 + 0.65 * np.minimum(height * 1.15, cavity), 0.20, 1.0)

    _save_png((np.clip(height, 0.0, 1.0) * 255.0).round().astype(np.uint8), h_path, mode="L")
    _save_png((np.clip(ao, 0.0, 1.0) * 255.0).round().astype(np.uint8), ao_path, mode="L")
    return {"Height": str(h_path), "AO": str(ao_path)}


def derive_wood_plank_maps(wood_bc_path, wood_nm_path, wood_rg_path, out_dir, size=1024):
    """Extract seamless wood-plank maps non-destructively from T_WoodTrim_* upper plank strip."""
    out_root = Path(out_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    paths = {k: out_root / f"Wooden_Flooring_{k}.png" for k in ("BaseColor", "NormalGL", "Roughness", "Height", "AO")}
    if all(p.is_file() for p in paths.values()):
        return {k: str(v) for k, v in paths.items()}

    def _tile_plank_band(src_path, mode="RGB"):
        with Image.open(src_path) as im:
            w, h = im.size
            # Top 26% of T_WoodTrim is clean horizontal warm oak plank texture; crop & mirror-tile vertically for seamless planks
            band = im.convert(mode).crop((0, int(h * 0.03), w, int(h * 0.26)))
            bw, bh = band.size
            # Stack 4 shifted plank courses vertically so planks stagger naturally
            canvas = Image.new(mode, (size, size))
            row_h = size // 4
            for row in range(4):
                r_img = band.resize((size, row_h), Image.Resampling.LANCZOS)
                arr = np.asarray(r_img)
                shift = (row * (size // 3)) % size
                arr = np.roll(arr, shift, axis=1)
                # Subtle dark plank seam at row boundary
                if row_h > 4:
                    arr = arr.astype(np.float32)
                    arr[0:2] *= 0.45 if mode == "RGB" else 0.7
                    arr[-2:] *= 0.55 if mode == "RGB" else 0.75
                    arr = np.clip(arr, 0, 255).astype(np.uint8)
                canvas.paste(Image.fromarray(arr), (0, row * row_h))
            return canvas

    bc_im = _tile_plank_band(wood_bc_path, "RGB")
    bc_im.save(paths["BaseColor"])
    if wood_nm_path and Path(wood_nm_path).is_file():
        nm_im = _tile_plank_band(wood_nm_path, "RGB")
        nm_im.save(paths["NormalGL"])
    else:
        arr = np.asarray(bc_im, dtype=np.float32).mean(axis=2) / 255.0
        _save_png(_height_to_normal_gl(arr, 2.5), paths["NormalGL"], mode="RGB")

    if wood_rg_path and Path(wood_rg_path).is_file():
        rg_im = _tile_plank_band(wood_rg_path, "L")
        rg_arr = np.clip(np.asarray(rg_im, dtype=np.float32) * 0.85 + 32.0, 120.0, 240.0).astype(np.uint8)
        _save_png(rg_arr, paths["Roughness"], mode="L")
    else:
        _save_png(np.full((size, size), 188, dtype=np.uint8), paths["Roughness"], mode="L")

    derived = derive_height_and_ao_from_pack(paths["BaseColor"], paths["NormalGL"], out_root, "Wooden_Flooring", size=size)
    return {k: str(v) for k, v in paths.items()} | derived


def generate_tileable_surface_maps(surface_type, out_dir=None, size=1024, seed=404):
    """Generate and cache strictly tileable BaseColor, NormalGL, Roughness, Height, and AO maps."""
    key = surface_type.lower()
    cache_root = Path(out_dir or DEFAULT_TEXTURE_CACHE_DIR).resolve() / f"{key}_{size}"
    expected = {k: cache_root / f"{key}_{k}.png" for k in ("BaseColor", "NormalGL", "Roughness", "Height", "AO")}
    if all(p.is_file() for p in expected.values()):
        return {k: str(v) for k, v in expected.items()}

    shape = (size, size)
    sh = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) ^ int(seed)
    n_macro = _periodic_fbm(shape, octaves=4, base_freq=3, seed=sh + 1)
    n_mid = _periodic_fbm(shape, octaves=5, base_freq=8, seed=sh + 2)
    n_fine = _periodic_fbm(shape, octaves=4, base_freq=22, seed=sh + 3)

    # Default fallbacks
    height = 0.5 + 0.25 * (n_mid - 0.5) + 0.15 * (n_fine - 0.5)
    rough = np.full(shape, 0.82, dtype=np.float64)
    ao = np.clip(0.65 + 0.35 * height, 0.25, 1.0)
    rgb = np.zeros((size, size, 3), dtype=np.float64)
    normal_gain = 3.2

    if key in ("cobblestone", "flagstone", "brick_pavement"):
        if key == "cobblestone":
            f1, edge, cid = _periodic_voronoi(shape, num_pts=64, seed=sh + 10, jitter=0.82)
            stone_mask = np.clip((edge - 0.055) / 0.075, 0.0, 1.0)
            crown = np.clip(1.0 - (f1 * 0.65) ** 2, 0.0, 1.0) * stone_mask
            height = np.clip(0.14 + 0.72 * crown + 0.14 * n_fine * stone_mask - 0.06 * (1.0 - stone_mask), 0.0, 1.0)
            base_a, base_b, mortar = np.array([0.36, 0.34, 0.32]), np.array([0.48, 0.44, 0.39]), np.array([0.24, 0.20, 0.16])
            rough = np.where(stone_mask > 0.5, 0.66 + 0.18 * n_fine, 0.92)
            normal_gain = 4.6
        elif key == "flagstone":
            # Staggered stone slabs via rectangular grid + subtle edge wear
            gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
            rows, cols = 6.0, 4.0
            ry = gy * rows
            r_idx = np.floor(ry)
            rx = (gx * cols + (r_idx % 2) * 0.5) % cols
            fx = np.minimum(rx % 1.0, 1.0 - (rx % 1.0)) * 2.0
            fy = np.minimum(ry % 1.0, 1.0 - (ry % 1.0)) * 2.0
            edge = np.minimum(fx, fy) + (n_fine - 0.5) * 0.09
            stone_mask = np.clip((edge - 0.045) / 0.06, 0.0, 1.0)
            cid = (r_idx * 17 + np.floor(rx)).astype(np.int32)
            height = np.clip(0.16 + 0.68 * stone_mask + 0.14 * n_mid * stone_mask, 0.0, 1.0)
            base_a, base_b, mortar = np.array([0.42, 0.41, 0.39]), np.array([0.52, 0.50, 0.46]), np.array([0.27, 0.24, 0.21])
            rough = np.where(stone_mask > 0.5, 0.68 + 0.18 * n_fine, 0.93)
            normal_gain = 3.8
        else:  # brick_pavement
            gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
            rows, cols = 10.0, 5.0
            ry = gy * rows
            r_idx = np.floor(ry)
            rx = (gx * cols + (r_idx % 2) * 0.5) % cols
            fx = np.minimum(rx % 1.0, 1.0 - (rx % 1.0)) * 2.0
            fy = np.minimum(ry % 1.0, 1.0 - (ry % 1.0)) * 2.0
            edge = np.minimum(fx, fy) + (n_fine - 0.5) * 0.07
            stone_mask = np.clip((edge - 0.05) / 0.06, 0.0, 1.0)
            cid = (r_idx * 23 + np.floor(rx)).astype(np.int32)
            height = np.clip(0.15 + 0.70 * stone_mask + 0.12 * n_fine * stone_mask, 0.0, 1.0)
            base_a, base_b, mortar = np.array([0.48, 0.24, 0.17]), np.array([0.58, 0.31, 0.21]), np.array([0.33, 0.29, 0.24])
            rough = np.where(stone_mask > 0.5, 0.72 + 0.16 * n_fine, 0.94)
            normal_gain = 3.8

        cell_var = _hash_cid(cid)
        tone = np.clip(0.45 * cell_var + 0.35 * n_mid + 0.20 * n_fine, 0.0, 1.0)
        stone_col = base_a * (1.0 - tone[..., None]) + base_b * tone[..., None]
        # Subtle anime painterly rim edge highlight on stone bevels
        bevel_hi = np.clip(1.0 - np.abs(edge - 0.11) / 0.045, 0.0, 1.0) * 0.09
        stone_col = np.clip(stone_col + bevel_hi[..., None], 0.0, 1.0)
        rgb = mortar * (1.0 - stone_mask[..., None]) + stone_col * stone_mask[..., None]
        ao = np.clip(0.32 + 0.68 * stone_mask * (0.75 + 0.25 * n_mid), 0.25, 1.0)

    elif key == "marble_flooring":
        gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
        warp = _periodic_fbm(shape, octaves=4, base_freq=3, seed=sh + 11)
        vein = np.abs(np.sin((gx * 3.0 + gy * 2.0 + warp * 2.6) * np.pi))
        vein_line = np.clip(1.0 - vein / 0.18, 0.0, 1.0)
        # Large polished slab seams (2x2 per repeat)
        fx = np.minimum((gx * 2.0) % 1.0, 1.0 - ((gx * 2.0) % 1.0)) * 2.0
        fy = np.minimum((gy * 2.0) % 1.0, 1.0 - ((gy * 2.0) % 1.0)) * 2.0
        seam = np.clip(np.minimum(fx, fy) / 0.025, 0.0, 1.0)
        rgb = np.array([0.84, 0.81, 0.76])[None, None, :] * (0.94 + 0.06 * n_macro[..., None])
        rgb = rgb * (1.0 - 0.28 * vein_line[..., None]) + np.array([0.52, 0.49, 0.46])[None, None, :] * (0.28 * vein_line[..., None])
        rgb *= (0.62 + 0.38 * seam[..., None])
        height = 0.75 * seam + 0.15 * n_mid
        rough = np.where(seam > 0.7, 0.34 + 0.16 * n_mid + 0.10 * vein_line, 0.76)
        ao = 0.55 + 0.45 * seam
        normal_gain = 1.6

    elif key == "gravel":
        wx = (n_mid - 0.5) * 0.028
        wy = (n_fine - 0.5) * 0.028
        f1a, edge_a, cid_a = _periodic_voronoi(shape, num_pts=420, seed=sh + 20, jitter=0.92, warp_xy=(wx, wy))
        f1b, edge_b, cid_b = _periodic_voronoi(shape, num_pts=160, seed=sh + 21, jitter=0.90, warp_xy=(-wy, wx))
        stone_a = np.clip((edge_a - 0.03) / 0.09, 0.0, 1.0) * np.clip(1.0 - f1a * 0.65, 0.15, 1.0)
        stone_b = np.clip((edge_b - 0.04) / 0.10, 0.0, 1.0) * np.clip(1.0 - f1b * 0.70, 0.15, 1.0)
        pebble_h = np.maximum(stone_a * 0.88, stone_b)
        height = np.clip(0.12 + 0.74 * pebble_h + 0.14 * n_fine, 0.0, 1.0)
        v1 = _hash_cid(cid_a)
        v2 = _hash_cid(cid_b)
        t = np.clip(0.38 * v1 + 0.24 * v2 + 0.22 * n_mid + 0.16 * n_fine, 0.0, 1.0)
        col_grit = np.array([0.22, 0.20, 0.17])
        col_dark, col_light = np.array([0.33, 0.31, 0.28]), np.array([0.56, 0.52, 0.46])
        stone_col = col_dark * (1.0 - t[..., None]) + col_light * t[..., None]
        stone_col = stone_col * (0.78 + 0.22 * pebble_h[..., None])
        pebble_mask = np.clip((pebble_h - 0.12) / 0.25, 0.0, 1.0)
        rgb = col_grit * (1.0 - pebble_mask[..., None]) + stone_col * pebble_mask[..., None]
        rough = np.where(pebble_mask > 0.5, 0.74 + 0.18 * n_fine, 0.94)
        ao = np.clip(0.32 + 0.68 * pebble_h, 0.25, 1.0)
        normal_gain = 4.6

    elif key in ("packed_dirt", "loose_soil", "mud"):
        n_streak = _periodic_fbm(shape, octaves=4, base_freq=5, seed=sh + 30, stretch=(1.0, 3.2))
        if key == "packed_dirt":
            f1d, _, cid_d = _periodic_voronoi(shape, num_pts=240, seed=sh + 31, jitter=0.92)
            peb = np.clip(1.0 - f1d * 2.1, 0.0, 1.0) * (_hash_cid(cid_d) > 0.74)
            height = np.clip(0.42 * n_streak + 0.32 * n_mid + 0.18 * n_fine + 0.18 * peb, 0.0, 1.0)
            c_lo, c_hi, c_peb = np.array([0.27, 0.20, 0.13]), np.array([0.45, 0.34, 0.22]), np.array([0.49, 0.45, 0.39])
            t = np.clip(0.45 * n_macro + 0.35 * n_streak + 0.20 * n_fine, 0.0, 1.0)
            rgb = (c_lo * (1.0 - t[..., None]) + c_hi * t[..., None]) * (1.0 - 0.6 * peb[..., None]) + c_peb * (0.6 * peb[..., None])
            rough = 0.78 + 0.18 * n_fine
            ao = 0.52 + 0.48 * height
            normal_gain = 2.9
        elif key == "loose_soil":
            wx = (n_mid - 0.5) * 0.03
            wy = (n_fine - 0.5) * 0.03
            f1c, _, _ = _periodic_voronoi(shape, num_pts=260, seed=sh + 32, jitter=0.92, warp_xy=(wx, wy))
            clumps = np.clip(1.0 - f1c * 0.9, 0.0, 1.0)
            height = np.clip(0.42 * clumps + 0.36 * n_mid + 0.22 * n_fine, 0.0, 1.0)
            c_lo, c_hi = np.array([0.16, 0.11, 0.08]), np.array([0.30, 0.22, 0.15])
            t = np.clip(0.4 * n_macro + 0.4 * clumps + 0.2 * n_fine, 0.0, 1.0)
            rgb = c_lo * (1.0 - t[..., None]) + c_hi * t[..., None]
            rough = 0.84 + 0.14 * n_fine
            ao = 0.38 + 0.62 * height
            normal_gain = 3.8
        else:  # mud
            puddle_mask = np.clip((0.46 - n_macro) / 0.14, 0.0, 1.0)
            height = np.clip((0.50 * n_mid + 0.25 * n_fine) * (1.0 - 0.85 * puddle_mask), 0.0, 1.0)
            c_dry, c_wet = np.array([0.22, 0.16, 0.11]), np.array([0.10, 0.08, 0.06])
            rgb = (c_dry * (0.75 + 0.25 * n_mid[..., None])) * (1.0 - puddle_mask[..., None]) + c_wet * puddle_mask[..., None]
            rough = np.where(puddle_mask > 0.45, 0.14 + 0.12 * (1.0 - puddle_mask), 0.68 + 0.22 * n_fine)
            ao = 0.42 + 0.58 * height
            normal_gain = 2.8

    elif key in ("grass", "moss"):
        # Multi-directional layered painterly grass tufts + clover patches (never uniform stripes or neon!)
        b1 = _periodic_fbm(shape, octaves=5, base_freq=16, seed=sh + 40, stretch=(2.4, 0.72))
        b2 = _periodic_fbm(shape, octaves=5, base_freq=18, seed=sh + 43, stretch=(0.72, 2.4))
        blades = 0.55 * np.maximum(b1, b2) + 0.45 * (0.5 * b1 + 0.5 * b2)
        tufts = _periodic_fbm(shape, octaves=4, base_freq=7, seed=sh + 41)
        if key == "grass":
            f1g, _, cid_g = _periodic_voronoi(shape, num_pts=140, seed=sh + 44, jitter=0.92, warp_xy=((n_mid - 0.5) * 0.05, (n_fine - 0.5) * 0.05))
            clover = np.clip(1.0 - f1g * 1.35, 0.0, 1.0) * (_hash_cid(cid_g) > 0.70)
            height = np.clip(0.32 * tufts + 0.48 * blades + 0.20 * n_fine, 0.0, 1.0)
            c_deep = np.array([0.13, 0.23, 0.09])   # Shaded chlorophyll
            c_mid = np.array([0.21, 0.34, 0.12])    # Rich meadow green
            c_warm = np.array([0.34, 0.40, 0.16])   # Sun-warmed blade tips / dry grass
            c_clover = np.array([0.25, 0.39, 0.15])
            t1 = np.clip(0.52 * n_macro + 0.48 * tufts, 0.0, 1.0)
            t2 = np.clip((blades - 0.54) / 0.38, 0.0, 1.0)
            base_g = c_deep * (1.0 - t1[..., None]) + c_mid * t1[..., None]
            rgb = base_g * (1.0 - 0.52 * t2[..., None]) + c_warm * (0.52 * t2[..., None])
            rgb = rgb * (1.0 - 0.42 * clover[..., None]) + c_clover * (0.42 * clover[..., None])
            rough = 0.70 + 0.24 * (1.0 - blades)
            ao = 0.44 + 0.56 * height
            normal_gain = 3.4
        else:  # moss
            wx = (n_mid - 0.5) * 0.06
            wy = (n_fine - 0.5) * 0.06
            f1m, edge_m, _ = _periodic_voronoi(shape, num_pts=88, seed=sh + 42, jitter=0.88, warp_xy=(wx, wy))
            cushions = np.clip(1.0 - f1m * 0.72, 0.0, 1.0) * np.clip(edge_m / 0.08, 0.25, 1.0)
            height = np.clip(0.54 * cushions + 0.26 * n_fine + 0.20 * blades, 0.0, 1.0)
            c_crev, c_lo, c_hi = np.array([0.07, 0.13, 0.05]), np.array([0.12, 0.23, 0.09]), np.array([0.26, 0.38, 0.14])
            t = np.clip(0.50 * cushions + 0.30 * n_macro + 0.20 * n_fine, 0.0, 1.0)
            rgb = c_lo * (1.0 - t[..., None]) + c_hi * t[..., None]
            crev = np.clip(edge_m / 0.09, 0.0, 1.0)
            rgb = c_crev * (1.0 - crev[..., None]) + rgb * crev[..., None]
            rough = 0.80 + 0.16 * n_fine
            ao = 0.35 + 0.65 * cushions
            normal_gain = 3.8

    elif key == "sand":
        gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
        ripples = 0.5 + 0.5 * np.sin((gx * 16.0 + gy * 4.0 + n_macro * 2.4) * np.pi)
        height = np.clip(0.58 * ripples + 0.24 * n_mid + 0.18 * n_fine, 0.0, 1.0)
        c_lo, c_hi = np.array([0.52, 0.43, 0.29]), np.array([0.68, 0.58, 0.41])
        t = np.clip(0.5 * height + 0.35 * n_macro + 0.15 * n_fine, 0.0, 1.0)
        rgb = c_lo * (1.0 - t[..., None]) + c_hi * t[..., None]
        rough = 0.72 + 0.20 * n_fine
        ao = 0.68 + 0.32 * ripples
        normal_gain = 2.4

    elif key == "snow":
        drift = _periodic_fbm(shape, octaves=4, base_freq=4, seed=sh + 50, stretch=(1.8, 0.8))
        height = np.clip(0.65 * drift + 0.22 * n_mid + 0.13 * n_fine, 0.0, 1.0)
        c_shad, c_lit = np.array([0.64, 0.72, 0.84]), np.array([0.85, 0.88, 0.93])
        t = np.clip(0.55 * drift + 0.30 * n_mid + 0.15 * n_fine, 0.0, 1.0)
        rgb = c_shad * (1.0 - t[..., None]) + c_lit * t[..., None]
        rough = 0.58 + 0.26 * n_fine
        ao = 0.74 + 0.26 * height
        normal_gain = 1.8

    elif key == "forest_floor":
        # Rich pine-needle humus + hash-scattered fallen russet/ochre leaves + moss patches + twigs
        needles = _periodic_fbm(shape, octaves=5, base_freq=22, seed=sh + 60, stretch=(1.7, 0.9))
        needles2 = _periodic_fbm(shape, octaves=5, base_freq=20, seed=sh + 62, stretch=(0.8, 1.9))
        humus = 0.5 * needles + 0.5 * needles2
        wx = (n_mid - 0.5) * 0.06
        wy = (n_fine - 0.5) * 0.06
        f1l, edge_l, cid_l = _periodic_voronoi(shape, num_pts=165, seed=sh + 61, jitter=0.92, warp_xy=(wx, wy))
        leaf_hash = _hash_cid(cid_l)
        is_leaf = (leaf_hash > 0.62).astype(np.float64)
        leaf_patch = np.clip(1.0 - f1l * 1.35, 0.0, 1.0) * is_leaf
        height = np.clip(0.42 * n_mid + 0.33 * humus + 0.25 * leaf_patch, 0.0, 1.0)
        c_soil = np.array([0.16, 0.11, 0.07])
        c_moss = np.array([0.15, 0.25, 0.10])
        c_leaf_a = np.array([0.44, 0.23, 0.10])
        c_leaf_b = np.array([0.52, 0.34, 0.13])
        leaf_col = c_leaf_a * (1.0 - leaf_hash[..., None]) + c_leaf_b * leaf_hash[..., None]
        m_moss = np.clip((n_macro - 0.58) / 0.24, 0.0, 1.0) * 0.55
        rgb = c_soil * (0.72 + 0.28 * humus[..., None])
        rgb = rgb * (1.0 - m_moss[..., None]) + c_moss * m_moss[..., None]
        rgb = rgb * (1.0 - 0.78 * leaf_patch[..., None]) + leaf_col * (0.78 * leaf_patch[..., None])
        rough = 0.76 + 0.18 * n_fine
        ao = 0.40 + 0.60 * height
        normal_gain = 3.6

    elif key == "rocky_terrain":
        # Natural warped strata + jagged irregular fractures (never straight stained-glass lines!)
        strata = _periodic_fbm(shape, octaves=5, base_freq=5, seed=sh + 70, stretch=(0.55, 2.3))
        wx = (n_mid - 0.5) * 0.12 + (n_fine - 0.5) * 0.035
        wy = (strata - 0.5) * 0.12 + (n_fine - 0.5) * 0.035
        f1r, edge_r, cid_r = _periodic_voronoi(shape, num_pts=28, seed=sh + 71, jitter=0.92, warp_xy=(wx, wy))
        # Jagged fracture ridge from warped Voronoi + secondary fine crack noise
        crack_w = np.clip((edge_r + (n_fine - 0.5) * 0.05) / 0.075, 0.0, 1.0)
        r_var = _hash_cid(cid_r)
        height = np.clip(0.46 * strata + 0.34 * crack_w + 0.20 * n_fine, 0.0, 1.0)
        c_crk = np.array([0.14, 0.14, 0.17])
        c_rock_a = np.array([0.28, 0.27, 0.30])
        c_rock_b = np.array([0.45, 0.42, 0.38])
        t = np.clip(0.40 * strata + 0.22 * r_var + 0.22 * n_mid + 0.16 * n_fine, 0.0, 1.0)
        rock_base = c_rock_a * (1.0 - t[..., None]) + c_rock_b * t[..., None]
        # Subtle mineral lichen/moss tint in deep sheltered ledges
        lichen = np.clip((n_macro - 0.68) / 0.20, 0.0, 1.0) * 0.28
        rock_base = rock_base * (1.0 - lichen[..., None]) + np.array([0.24, 0.28, 0.18]) * lichen[..., None]
        rgb = c_crk * (1.0 - crack_w[..., None]) + rock_base * crack_w[..., None]
        rough = np.where(crack_w > 0.5, 0.68 + 0.22 * n_fine, 0.94)
        ao = 0.28 + 0.72 * crack_w
        normal_gain = 4.8

    elif key == "wooden_flooring":
        gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
        planks = 6.0
        py = gy * planks
        r_idx = np.floor(py)
        fy = np.minimum(py % 1.0, 1.0 - (py % 1.0)) * 2.0
        seam_y = np.clip(fy / 0.05, 0.0, 1.0)
        grain = _periodic_fbm(shape, octaves=4, base_freq=10, seed=sh + 80, stretch=(0.28, 3.6))
        cid = r_idx.astype(np.int32)
        pvar = _hash_cid(cid)
        height = np.clip(seam_y * (0.55 + 0.35 * grain + 0.10 * n_fine), 0.0, 1.0)
        c_lo, c_hi = np.array([0.24, 0.15, 0.09]), np.array([0.40, 0.27, 0.17])
        t = np.clip(0.55 * grain + 0.30 * pvar + 0.15 * n_macro, 0.0, 1.0)
        rgb = (c_lo * (1.0 - t[..., None]) + c_hi * t[..., None]) * (0.45 + 0.55 * seam_y[..., None])
        rough = np.where(seam_y > 0.6, 0.62 + 0.24 * (1.0 - grain), 0.90)
        ao = 0.38 + 0.62 * seam_y
        normal_gain = 3.0

    elif key == "agricultural_field":
        gy, gx = np.mgrid[0:size, 0:size].astype(np.float64) / float(size)
        furrow = 0.5 + 0.5 * np.sin((gx * 8.0 + n_macro * 0.45) * 2.0 * np.pi)
        clumps = _periodic_fbm(shape, octaves=5, base_freq=14, seed=sh + 90)
        height = np.clip(0.65 * furrow + 0.25 * clumps + 0.10 * n_fine, 0.0, 1.0)
        c_trough, c_ridge, c_straw = np.array([0.16, 0.11, 0.07]), np.array([0.33, 0.23, 0.14]), np.array([0.48, 0.41, 0.22])
        rgb = c_trough * (1.0 - furrow[..., None]) + c_ridge * furrow[..., None]
        straw_m = np.clip((n_fine - 0.72) / 0.18, 0.0, 1.0) * 0.45
        rgb = rgb * (1.0 - straw_m[..., None]) + c_straw * straw_m[..., None]
        rough = 0.84 + 0.14 * n_fine
        ao = 0.35 + 0.65 * furrow
        normal_gain = 4.2

    else:
        # Generic earthy/stone fallback
        height = np.clip(0.45 * n_macro + 0.35 * n_mid + 0.20 * n_fine, 0.0, 1.0)
        c_lo, c_hi = np.array([0.32, 0.30, 0.28]), np.array([0.48, 0.45, 0.42])
        rgb = c_lo * (1.0 - height[..., None]) + c_hi * height[..., None]
        rough = 0.76 + 0.18 * n_fine
        ao = 0.50 + 0.50 * height

    _save_png((np.clip(rgb, 0.0, 1.0) * 255.0).round().astype(np.uint8), expected["BaseColor"], mode="RGB")
    _save_png(_height_to_normal_gl(height, strength=normal_gain), expected["NormalGL"], mode="RGB")
    _save_png((np.clip(rough, 0.05, 0.99) * 255.0).round().astype(np.uint8), expected["Roughness"], mode="L")
    _save_png((np.clip(height, 0.0, 1.0) * 255.0).round().astype(np.uint8), expected["Height"], mode="L")
    _save_png((np.clip(ao, 0.0, 1.0) * 255.0).round().astype(np.uint8), expected["AO"], mode="L")
    return {k: str(v) for k, v in expected.items()}


def resolve_ground_texture_maps(surface_type, asset_index=None, *, resolution=1024, cache_dir=None):
    """Resolve asset-first PBR maps for any ground surface type, deriving missing Height/AO cleanly."""
    idx = asset_index or discover_terrain_assets()
    cache_root = Path(cache_dir or DEFAULT_TEXTURE_CACHE_DIR).resolve()
    key = surface_type.lower()

    pbr_packs = idx.get("pbr_packs", {})
    tex_sets = idx.get("texture_sets", {})

    # 1. Verified Atelier_Medieval_Materials pack entries
    pack_alias = {
        "marble_flooring": "Palace_Marble",
        "palace_marble": "Palace_Marble",
        "ivory_plaster": "Ivory_Plaster",
    }.get(key)
    if pack_alias and pack_alias in pbr_packs:
        return {**pbr_packs[pack_alias]["maps"], "source": f"pack:{pack_alias}"}

    # 2. Discovered Quaternius / Medieval Village MegaKit seamless texture sets
    q_alias = {
        "cobblestone": "uneven_brick",
        "flagstone": "brick",
        "brick_pavement": "red_brick",
    }.get(key)
    if q_alias and q_alias in tex_sets:
        tset = dict(tex_sets[q_alias])
        derived = derive_height_and_ao_from_pack(
            tset["BaseColor"],
            tset.get("NormalGL"),
            cache_root / f"derived_{key}_{resolution}",
            key,
            size=resolution,
        )
        return {**tset, **derived, "source": f"quaternius:{q_alias}"}

    if key == "wooden_flooring" and "wood_trim" in tex_sets:
        wt = tex_sets["wood_trim"]
        w_maps = derive_wood_plank_maps(
            wt["BaseColor"],
            wt.get("NormalGL"),
            wt.get("Roughness"),
            cache_root / f"derived_wood_{resolution}",
            size=resolution,
        )
        return {**w_maps, "source": "quaternius:wood_trim_derived"}

    # 3. Synthesized deterministic tileable multi-channel maps (cached non-destructively)
    synth = generate_tileable_surface_maps(key, out_dir=cache_root, size=resolution)
    return {**synth, "source": f"atelier_terrain_synth:{key}"}
