"""Wave 2 Blender (bpy) Adapter for terrain.anime_battle -> terrain.engine & terrain.decals."""
from mathutils import Vector
import bpy
import bmesh

from terrain.anime_battle import (
    AnimeBattleTerrainSpec,
    AnimeDepthFogProfile,
    apply_impact_crater,
    compute_depth_fog_layers,
    decimate_to_stylized_grid,
    generate_battle_terrain,
)
from terrain.decals import place_ground_decals
from terrain.spec import TerrainCoordinates


def build_anime_battle_mesh_bpy(
    scene=None,
    spec: AnimeBattleTerrainSpec | None = None,
    *,
    name="AnimeBattleTerrain",
    step=1,
    collection=None,
):
    """Build a stylized low-to-mid poly cel-friendly terrain mesh object in Blender."""
    scene = scene or bpy.context.scene
    col = collection or scene.collection
    spec = spec or AnimeBattleTerrainSpec()
    gen = generate_battle_terrain(spec)
    mesh_data = decimate_to_stylized_grid(gen["heightfield"], spec.width, spec.length, step=step)

    bm = bmesh.new()
    bm_verts = [bm.verts.new(tuple(float(c) for c in v)) for v in mesh_data["vertices"]]
    bm.verts.ensure_lookup_table()
    for tri in mesh_data["faces"]:
        f = bm.faces.new([bm_verts[int(tri[0])], bm_verts[int(tri[1])], bm_verts[int(tri[2])]])
        f.smooth = False  # Crisp flat-faceted cel shading
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj["atelier_anime_battle_terrain"] = True
    obj["atelier_poly_count"] = mesh_data["poly_count"]
    return {
        "object": obj,
        "heightfield": gen["heightfield"],
        "masks": gen["masks"],
        "spec": spec,
        "poly_count": mesh_data["poly_count"],
    }


def apply_crater_and_decals_bpy(
    heightfield,
    width,
    length,
    center_xy,
    *,
    radius=4.0,
    depth=1.2,
    rim_height=0.45,
    fracture_rays=6,
    seed=7,
    scene=None,
    collection=None,
    quality="production",
    profile="cinematic_anime",
    terrain_obj=None,
):
    """Carve an impact crater, optionally update terrain_obj vertices, and place ground decals."""
    res = apply_impact_crater(
        heightfield,
        width,
        length,
        center_xy,
        radius=radius,
        depth=depth,
        rim_height=rim_height,
        fracture_rays=fracture_rays,
        seed=seed,
    )

    if terrain_obj is not None and hasattr(terrain_obj, "data") and hasattr(terrain_obj.data, "vertices"):
        flat_z = res.heightfield.ravel()
        verts = terrain_obj.data.vertices
        if len(verts) == len(flat_z):
            for i, v in enumerate(verts):
                v.co.z = float(flat_z[i])
            if hasattr(terrain_obj.data, "update"):
                terrain_obj.data.update()

    decal_specs = []
    for hook in res.decal_hooks:
        d = dict(hook)
        d.setdefault("size", round(float(hook.get("radius", radius)) * 2.0, 3))
        d.setdefault("yaw_deg", float(hook.get("rotation_deg", 0.0)))
        decal_specs.append(d)

    coords = TerrainCoordinates(width, length, res.heightfield.shape[1])
    placed = place_ground_decals(
        decal_specs,
        coords=coords,
        heightfield=res.heightfield,
        scene=scene,
        collection=collection,
        quality=quality,
        profile=profile,
    )
    return {"crater": res, "decals": placed}


def apply_depth_fog_to_scene_bpy(
    scene=None,
    camera_eye=(0.0, -12.0, 3.0),
    sample_points=None,
    profile: AnimeDepthFogProfile | None = None,
):
    """Apply Wave 2 depth-fog layering metadata and Blender mist/world volume settings."""
    scene = scene or bpy.context.scene
    profile = profile or AnimeDepthFogProfile()
    pts = sample_points if sample_points is not None else [[0.0, 0.0, 0.0], [0.0, 40.0, 2.0], [0.0, 90.0, 8.0]]
    fog_res = compute_depth_fog_layers(camera_eye, pts, profile)

    world = getattr(scene, "world", None)
    if world is None and hasattr(bpy.data, "worlds"):
        world = bpy.data.worlds.new("Wave2World")
        scene.world = world
    if world is not None and hasattr(world, "mist_settings"):
        world.mist_settings.use_mist = True
        world.mist_settings.start = float(profile.near_clear_m)
        world.mist_settings.depth = float(max(1.0, profile.far_haze_m - profile.near_clear_m))
        world.mist_settings.falloff = "QUADRATIC"

    scene["atelier_wave2_depth_fog"] = {
        "near_clear_m": profile.near_clear_m,
        "mid_start_m": profile.mid_start_m,
        "far_haze_m": profile.far_haze_m,
        "atmosphere_recipe": fog_res["atmosphere_recipe"],
    }
    return fog_res
