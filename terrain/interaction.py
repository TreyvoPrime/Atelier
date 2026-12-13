"""Character & Prop Terrain Interaction Engine.

Provides unified ground elevation/surface classification (heightfield + road + bridge raycasts),
accurate character root/foot grounding, terrain-aware walk animation, footstep event detection
for Audio Foley synchronization, dust/splash VFX bursts, and footprints on deformable ground.
"""
from math import atan2, cos, degrees, pi, radians, sin

import bpy
import bmesh
from mathutils import Euler, Vector
import numpy as np

from terrain.decals import place_ground_decals
from terrain.materials import GROUND_MATERIAL_PROFILES


class TerrainSurfaceResolver:
    """Unified surface query over heightfield, surface classification grids, and live scene geometry."""

    def __init__(self, scene=None, heightfield=None, coords=None, *, water_mask=None, slope_deg=None, masks=None):
        self.scene = scene or bpy.context.scene
        self.heightfield = heightfield
        self.coords = coords
        self.water_mask = water_mask
        self.slope_deg = slope_deg
        self.masks = masks or {}

    def query(self, x, y, *, prefer_raycast=True, ignore_objects=()):
        """Sample exact world surface height, normal, walkability, surface type, and foley category."""
        z = None
        norm = (0.0, 0.0, 1.0)
        hit_obj = None
        ignore_set = set(ignore_objects or ())

        if prefer_raycast and self.scene is not None:
            deps = bpy.context.evaluated_depsgraph_get()
            cur_z = 250.0
            for _ in range(8):
                ok, loc, nvec, _, obj, _ = self.scene.ray_cast(
                    deps, Vector((x, y, cur_z)), Vector((0.0, 0.0, -1.0)), distance=500.0
                )
                if not ok or obj is None:
                    break
                if (
                    obj in ignore_set
                    or obj.get("atelier_ground_decal")
                    or obj.get("atelier_scatter_kind")
                    or obj.get("atelier_vegetation")
                    or obj.get("atelier_footstep_vfx")
                    or obj.get("role") == "production character"
                    or (obj.parent and obj.parent in ignore_set)
                ):
                    cur_z = float(loc.z) - 0.02
                    continue
                if (
                    obj.get("atelier_terrain_tile")
                    or obj.get("atelier_road")
                    or obj.get("atelier_ground_surface")
                    or "ground" in obj.name.lower()
                    or "road" in obj.name.lower()
                    or "bridge" in obj.name.lower()
                    or "floor" in obj.name.lower()
                ):
                    z = float(loc.z)
                    norm = (float(nvec.x), float(nvec.y), float(nvec.z))
                    hit_obj = obj
                    break
                cur_z = float(loc.z) - 0.02

        if z is None and self.heightfield is not None and self.coords is not None:
            z, norm = self.coords.sample_height_and_normal(self.heightfield, x, y)
        if z is None:
            z = 0.0

        # Resolve surface type & foley surface
        surface_type = "grass"
        if hit_obj is not None and hit_obj.get("atelier_ground_surface"):
            surface_type = str(hit_obj["atelier_ground_surface"])
        elif hit_obj is not None and getattr(hit_obj.data, "materials", None):
            for mat in hit_obj.data.materials:
                if mat and mat.get("atelier_ground_surface"):
                    surface_type = str(mat["atelier_ground_surface"])
                    break
        elif self.masks and "surface_class_grid" in self.masks and self.coords is not None:
            u, v = self.coords.local_to_grid(x, y)
            idx = int(self.masks["surface_class_grid"][int(round(v)), int(round(u))])
            names = self.masks.get("surface_class_names", ())
            if 0 <= idx < len(names):
                surface_type = str(names[idx])

        water = 0.0
        slope = degrees(atan2((norm[0] ** 2 + norm[1] ** 2) ** 0.5, max(1e-5, norm[2])))
        if self.coords is not None and self.water_mask is not None:
            u, v = self.coords.local_to_grid(x, y)
            water = float(self.water_mask[int(round(v)), int(round(u))])
        if self.coords is not None and self.slope_deg is not None and hit_obj is None:
            u, v = self.coords.local_to_grid(x, y)
            slope = float(self.slope_deg[int(round(v)), int(round(u))])

        wet = 0.0
        if self.masks and "detail_rgba" in self.masks and self.coords is not None:
            u, v = self.coords.local_to_grid(x, y)
            wet = float(self.masks["detail_rgba"][int(round(v)), int(round(u)), 1])

        foley = surface_type
        if water >= 0.25:
            foley = "water"
        elif foley not in GROUND_MATERIAL_PROFILES:
            foley = "stone"

        return {
            "position": [round(x, 3), round(y, 3), round(z, 3)],
            "z": float(z),
            "normal": [round(norm[0], 4), round(norm[1], 4), round(norm[2], 4)],
            "slope_deg": round(slope, 2),
            "walkable": slope <= 34.0 and water < 0.25,
            "in_water": water >= 0.25,
            "surface_type": surface_type,
            "foley_surface": foley,
            "mud_factor": round(wet, 3),
        }


def ground_character_root_on_terrain(char_dict, resolver, *, frame=None, contact_offset=0.0):
    """Snap a character root precisely to local ground at its XY position using evaluated mesh bounds."""
    root = char_dict["root"] if isinstance(char_dict, dict) else char_dict
    meshes = char_dict.get("meshes", []) if isinstance(char_dict, dict) else [
        o for o in bpy.data.objects if o.parent == root and o.type == "MESH"
    ]
    if frame is not None:
        bpy.context.scene.frame_set(int(frame))
    deps = bpy.context.evaluated_depsgraph_get()
    pts_z = []
    for o in meshes:
        eo = o.evaluated_get(deps)
        pts_z.extend((eo.matrix_world @ Vector(c)).z for c in eo.bound_box)
    min_z = min(pts_z) if pts_z else float(root.location.z)
    info = resolver.query(float(root.location.x), float(root.location.y), ignore_objects=[root, *meshes])
    dz = info["z"] + float(contact_offset) - min_z
    root.location.z += dz
    return info


def _spawn_step_vfx_burst(x, y, z, frame, kind, collection):
    """Spawn a compact animated dust puff or water ripple ring keyed around a single footstep frame."""
    if collection is None:
        return None
    bm = bmesh.new()
    if kind == "water":
        bmesh.ops.create_circle(bm, cap_ends=False, radius=0.14, segments=16)
        bmesh.ops.extrude_edge_only(bm, edges=bm.edges[:])
        for v in bm.verts[16:]:
            v.co.xy *= 1.35
        bmesh.ops.contextual_create(bm, geom=bm.faces[:] or bm.edges[:]) if not bm.faces else None
    else:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.085)
    mesh = bpy.data.meshes.new(f"FootVFX_{kind}_{frame}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mat_name = f"AtelierFootVFX_{kind}"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    pbr = mat.node_tree.nodes.get("Principled BSDF")
    if pbr:
        pbr.inputs["Base Color"].default_value = (0.72, 0.84, 0.94, 1.0) if kind == "water" else (0.52, 0.45, 0.35, 1.0)
        pbr.inputs["Roughness"].default_value = 0.25 if kind == "water" else 0.92
        pbr.inputs["Alpha"].default_value = 0.55 if kind == "water" else 0.35
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_skip_stylize"] = True
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(f"FootVFX_{kind}_{frame}", mesh)
    obj.location = (x, y, z + 0.03)
    obj["atelier_footstep_vfx"] = kind
    obj.visible_shadow = False
    collection.objects.link(obj)

    obj.scale = (0.01, 0.01, 0.01)
    obj.keyframe_insert("scale", frame=max(1, frame - 1))
    obj.scale = (1.15, 1.15, 0.65 if kind != "water" else 0.25)
    obj.keyframe_insert("scale", frame=frame + 2)
    obj.scale = (2.1, 2.1, 0.01)
    obj.keyframe_insert("scale", frame=frame + 9)
    return obj


def animate_terrain_aware_walk(
    char_dict,
    waypoints,
    start_frame,
    end_frame,
    resolver,
    *,
    facing_offset_deg=-90.0,
    stride_step_m=0.68,
    sample_step_frames=2,
    enable_footprints=True,
    enable_vfx=True,
    collection=None,
    fps=24,
):
    """Animate character motion densely over uneven terrain with slope lean, footprints, dust/splashes, and foley events."""
    if len(waypoints) < 2:
        return {"footsteps": [], "vfx": 0, "footprints": 0}
    root = char_dict["root"] if isinstance(char_dict, dict) else char_dict
    meshes = char_dict.get("meshes", []) if isinstance(char_dict, dict) else [
        o for o in bpy.data.objects if o.parent == root and o.type == "MESH"
    ]
    ignore = [root, *meshes]
    col = collection or bpy.context.scene.collection

    # Calibrate local foot offset once relative to root origin
    bpy.context.view_layer.update()
    pts_z = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    root_to_sole = float(root.location.z) - min(pts_z) if pts_z else 0.0

    # Arc-length table over waypoints
    cum = [0.0]
    for i in range(1, len(waypoints)):
        dx = float(waypoints[i][0]) - float(waypoints[i - 1][0])
        dy = float(waypoints[i][1]) - float(waypoints[i - 1][1])
        cum.append(cum[-1] + (dx * dx + dy * dy) ** 0.5)
    total_len = max(0.001, cum[-1])

    def _interp_xy(u_dist):
        for i in range(len(cum) - 1):
            if u_dist <= cum[i + 1] or i == len(cum) - 2:
                seg = max(1e-5, cum[i + 1] - cum[i])
                t = max(0.0, min(1.0, (u_dist - cum[i]) / seg))
                x = float(waypoints[i][0]) + t * (float(waypoints[i + 1][0]) - float(waypoints[i][0]))
                y = float(waypoints[i][1]) + t * (float(waypoints[i + 1][1]) - float(waypoints[i][1]))
                dx = float(waypoints[i + 1][0]) - float(waypoints[i][0])
                dy = float(waypoints[i + 1][1]) - float(waypoints[i][1])
                return x, y, dx, dy
        return float(waypoints[-1][0]), float(waypoints[-1][1]), 1.0, 0.0

    n_steps = max(2, int((end_frame - start_frame) / max(1, sample_step_frames)))
    footsteps = []
    footprints_decal = []
    next_step_dist = stride_step_m * 0.45
    foot_side = 0
    vfx_count = 0

    for step_idx in range(n_steps + 1):
        frac = step_idx / n_steps
        fr = int(round(start_frame + frac * (end_frame - start_frame)))
        dist_m = frac * total_len
        x, y, dx, dy = _interp_xy(dist_m)
        g = resolver.query(x, y, ignore_objects=ignore)

        root.location = (x, y, g["z"] + root_to_sole)
        root.keyframe_insert("location", frame=fr)

        yaw = atan2(dy, dx) if abs(dx) + abs(dy) > 1e-4 else 0.0
        # Subtle uphill/downhill pitch lean aligned cleanly to forward motion
        mag_xy = max(1e-5, (dx * dx + dy * dy) ** 0.5)
        slope_proj = (g["normal"][0] * dx + g["normal"][1] * dy) / mag_xy
        pitch_lean = max(radians(-6.5), min(radians(6.5), -slope_proj * 0.35))
        root.rotation_euler = Euler((pitch_lean, 0.0, yaw + radians(facing_offset_deg)))
        root.keyframe_insert("rotation_euler", frame=fr)

        if dist_m >= next_step_dist and step_idx > 0:
            side_name = "L" if foot_side % 2 == 0 else "R"
            lat = 0.11 if side_name == "L" else -0.11
            fx = x - sin(yaw) * lat
            fy = y + cos(yaw) * lat
            fg = resolver.query(fx, fy, ignore_objects=ignore)
            ev = {
                "frame": fr,
                "time_s": round((fr - start_frame) / max(1.0, float(fps)), 4),
                "kind": "footstep",
                "foot": side_name,
                "x": round(fx, 3),
                "y": round(fy, 3),
                "z": round(fg["z"], 3),
                "surface": fg["foley_surface"],
                "surface_type": fg["surface_type"],
            }
            footsteps.append(ev)

            if enable_footprints and fg["surface_type"] in ("mud", "snow", "sand", "loose_soil", "packed_dirt"):
                footprints_decal.append({
                    "type": "water_stain" if fg["mud_factor"] > 0.3 else "dirt_stain",
                    "x": fx,
                    "y": fy,
                    "width": 0.24,
                    "length": 0.34,
                    "yaw_deg": degrees(yaw),
                })

            if enable_vfx:
                if fg["in_water"] or fg["mud_factor"] > 0.45:
                    if _spawn_step_vfx_burst(fx, fy, fg["z"], fr, "water", col):
                        vfx_count += 1
                elif fg["surface_type"] in ("packed_dirt", "loose_soil", "gravel", "sand"):
                    if _spawn_step_vfx_burst(fx, fy, fg["z"], fr, "dust", col):
                        vfx_count += 1

            foot_side += 1
            next_step_dist += stride_step_m

    placed_fp = []
    if footprints_decal:
        placed_fp = place_ground_decals(
            footprints_decal[:32],
            coords=resolver.coords,
            heightfield=resolver.heightfield,
            scene=resolver.scene,
            collection=col,
            quality="preview",
        )

    return {"footsteps": footsteps, "vfx": vfx_count, "footprints": len(placed_fp)}


def ground_object_on_terrain(obj, resolver, *, sink_bias=0.02, align_to_normal=0.35):
    """Seat any prop/wagon/furniture item cleanly onto sampled surface height and optional normal slope."""
    if obj is None or obj.type != "MESH":
        return None
    deps = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(deps)
    pts_z = [(eo.matrix_world @ Vector(c)).z for c in eo.bound_box]
    min_z = min(pts_z) if pts_z else float(obj.location.z)
    info = resolver.query(float(obj.location.x), float(obj.location.y), ignore_objects=[obj])
    obj.location.z += info["z"] - float(sink_bias) - min_z
    if align_to_normal > 0.0:
        up = Vector((0.0, 0.0, 1.0))
        target_n = up.lerp(Vector(info["normal"]), min(1.0, max(0.0, float(align_to_normal)))).normalized()
        q = up.rotation_difference(target_n)
        yaw = obj.rotation_euler.z
        obj.rotation_euler = q.to_euler()
        obj.rotation_euler.z = yaw
    return info
