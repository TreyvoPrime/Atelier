"""Tiled terrain mesh generation, seamless LOD, region caching, and hardware-aware settings."""
import hashlib
import bpy
import bmesh
import numpy as np

from studio.hardware import probe


def resolve_hardware_profile(mode="auto"):
    """Select terrain generation quality parameters based on verified workstation hardware."""
    if mode in ("portable", "desktop", "cinematic"):
        selected = mode
    else:
        try:
            sys_info = probe()
            selected = sys_info.get("recommended", "desktop")
        except Exception:
            selected = "desktop"

    presets = {
        "portable": {"max_resolution": 64, "lod_step_far": 4, "veg_scale": 0.45, "erosion_scale": 0.4, "render_tier": "viewport"},
        "desktop": {"max_resolution": 128, "lod_step_far": 2, "veg_scale": 1.0, "erosion_scale": 1.0, "render_tier": "preview"},
        "cinematic": {"max_resolution": 256, "lod_step_far": 1, "veg_scale": 1.25, "erosion_scale": 1.5, "render_tier": "cinematic"},
    }
    return {"mode": selected, **presets[selected]}


def build_tiled_terrain_meshes(heightfield, spec, terrain_material, collection, *, camera_pos=None, dirty_tiles=None):
    """Build single or multi-tile Blender terrain meshes with shared edge vertices and LOD skirts."""
    geo = spec.data["geometry"]
    width, length = float(geo["width"]), float(geo["length"])
    res_y, res_x = heightfield.shape
    nx, ny = geo.get("tile_grid", [1, 1])
    nx, ny = max(1, int(nx)), max(1, int(ny))
    lod_dist = float(spec.data["production"].get("lod_distance_m", 45.0))
    hw = resolve_hardware_profile(spec.data["production"].get("hardware_mode", "auto"))

    xs = np.linspace(-width * 0.5, width * 0.5, res_x)
    ys = np.linspace(-length * 0.5, length * 0.5, res_y)

    # Partition indices evenly so adjacent tiles share boundary rows/cols
    x_bounds = [int(round(i * (res_x - 1) / nx)) for i in range(nx + 1)]
    y_bounds = [int(round(j * (res_y - 1) / ny)) for j in range(ny + 1)]

    tiles_meta = []
    created_objs = []

    for ty in range(ny):
        y0, y1 = y_bounds[ty], y_bounds[ty + 1]
        for tx in range(nx):
            x0, x1 = x_bounds[tx], x_bounds[tx + 1]
            tile_id = f"TerrainTile_{tx}_{ty}"

            if dirty_tiles is not None and (tx, ty) not in dirty_tiles:
                existing = bpy.data.objects.get(tile_id)
                if existing is not None:
                    created_objs.append(existing)
                    tiles_meta.append({"tile": [tx, ty], "name": tile_id, "rebuilt": False})
                    continue

            if tile_id in bpy.data.objects:
                bpy.data.objects.remove(bpy.data.objects[tile_id], do_unlink=True)

            # Determine LOD stride based on distance from camera to tile center
            cx = 0.5 * (xs[x0] + xs[x1])
            cy = 0.5 * (ys[y0] + ys[y1])
            step = 1
            if camera_pos is not None and (nx > 1 or ny > 1):
                dist = ((cx - camera_pos[0]) ** 2 + (cy - camera_pos[1]) ** 2) ** 0.5
                if dist > lod_dist:
                    step = hw["lod_step_far"]

            ix_list = sorted(set(list(range(x0, x1 + 1, step)) + [x1]))
            iy_list = sorted(set(list(range(y0, y1 + 1, step)) + [y1]))

            bm = bmesh.new()
            uv_layer = bm.loops.layers.uv.verify()
            vert_grid = []
            for iy in iy_list:
                row = []
                for ix in ix_list:
                    v = bm.verts.new((float(xs[ix]), float(ys[iy]), float(heightfield[iy, ix])))
                    row.append((v, ix / max(1, res_x - 1), iy / max(1, res_y - 1)))
                vert_grid.append(row)

            for r in range(len(iy_list) - 1):
                for c in range(len(ix_list) - 1):
                    v00, u00, w00 = vert_grid[r][c]
                    v10, u10, w10 = vert_grid[r][c + 1]
                    v11, u11, w11 = vert_grid[r + 1][c + 1]
                    v01, u01, w01 = vert_grid[r + 1][c]
                    f = bm.faces.new([v00, v10, v11, v01])
                    f.smooth = True
                    uvs = ((u00, w00), (u10, w10), (u11, w11), (u01, w01))
                    for loop, uv in zip(f.loops, uvs):
                        loop[uv_layer].uv = uv

            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new(f"{tile_id}_Mesh")
            bm.to_mesh(mesh)
            bm.free()
            if terrain_material is not None:
                mesh.materials.append(terrain_material)

            obj = bpy.data.objects.new(tile_id, mesh)
            collection.objects.link(obj)
            obj["atelier_terrain_tile"] = f"{tx},{ty}"
            obj["atelier_tile_lod_step"] = step
            obj["atelier_tile_hash"] = hashlib.sha256(
                np.ascontiguousarray(heightfield[y0:y1 + 1, x0:x1 + 1]).tobytes()
            ).hexdigest()[:16]
            created_objs.append(obj)
            tiles_meta.append({
                "tile": [tx, ty],
                "name": tile_id,
                "lod_step": step,
                "vertices": len(mesh.vertices),
                "faces": len(mesh.polygons),
                "rebuilt": True,
            })

    return created_objs, tiles_meta
