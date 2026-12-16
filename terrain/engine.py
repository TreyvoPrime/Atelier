"""Terrain Forge Orchestrator coordinating landforms, sculpting, erosion, hydrology, biomes, vegetation, roads, tiling, and graphics."""
import json
from pathlib import Path
import time

import bpy
import numpy as np
from mathutils import Vector

from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.post_process import apply_post_processing
from terrain.biomes import evaluate_biomes
from terrain.decals import place_ground_decals
from terrain.erosion import ErosionCache
from terrain.geology import populate_geology
from terrain.hydrology import apply_hydrology, build_water_meshes
from terrain.inputs import apply_terrain_nl_edit
from terrain.inspector import inspect_terrain, repair_terrain
from terrain.integration import (
    TerrainFieldSource,
    export_lighting_metadata,
    export_settlement_suitability,
    grade_building_pads,
    integrate_architecture_grounding,
    propagate_terrain_update,
    query_ground,
)
from terrain.landforms import compose_landforms, compute_terrain_derivatives
from terrain.roads import apply_roads, build_road_meshes
from terrain.scatter import compute_canopy_mask, populate_ground_scatter
from terrain.sculpt import LayerStack, TerrainStamp, apply_sculpt_brush
from terrain.spec import TerrainHistory, TerrainSpec
from terrain.surfaces import build_terrain_material, compute_multilayer_terrain_masks, compute_surface_splatmap
from terrain.tiling import build_tiled_terrain_meshes, resolve_hardware_profile, resolve_terrain_quality
from terrain.vegetation import populate_vegetation
from terrain.weather import apply_weather_to_terrain_materials


def _protected_region_mask(shape, coords, protected_regions):
    """Build a boolean mask covering all locked circular protection regions."""
    xs = np.linspace(-coords.width * 0.5, coords.width * 0.5, shape[1])
    ys = np.linspace(-coords.length * 0.5, coords.length * 0.5, shape[0])
    gx, gy = np.meshgrid(xs, ys)
    mask = np.zeros(shape, dtype=bool)
    for reg in protected_regions:
        cx = float(reg.get("center_x", 0.0))
        cy = float(reg.get("center_y", 0.0))
        rad = max(0.5, float(reg.get("radius", 5.0)))
        mask |= ((gx - cx) ** 2 + (gy - cy) ** 2) <= rad ** 2
    return mask


def _ensure_collection(name, parent):
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        parent.children.link(col)
    return col


def _clear_collection(col):
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for child in list(col.children):
        _clear_collection(child)
        bpy.data.collections.remove(child)


class TerrainForge:
    """Coordinated, non-destructive, art-direction-independent landscape generation session."""

    def __init__(self, scene=None, history_db=None, cache_dir="build/.erosion_cache"):
        self.scene = scene or bpy.context.scene
        self.history = TerrainHistory(history_db) if history_db else None
        self.erosion_cache = ErosionCache(cache_dir)
        self.spec = None
        self.coords = None
        self.base_heightfield = None
        self.heightfield = None
        self.derivatives = None
        self.hydro_res = None
        self.roads_res = None
        self.biome_res = None
        self.masks = None
        self.splat_rgba = None
        self.veg_stats = None
        self.scatter_stats = None
        self.decals_stats = None
        self.geo_stats = None
        self.root_collection = None
        self.surface_collection = None
        self.water_collection = None
        self.roads_collection = None
        self.veg_collection = None
        self.scatter_collection = None
        self.decals_collection = None
        self.geo_collection = None
        self.sculpt_strokes = []
        self.stamps = []
        self.painted_biomes = {}
        self.placed_buildings = []
        self._last_height_digest = None

    def generate(
        self,
        spec,
        *,
        external_heightfield=None,
        building_placements=(),
        camera_pos=None,
        note="generate",
    ):
        """Run the full 13-subsystem pipeline deterministically from a TerrainSpec."""
        t0 = time.perf_counter()
        spec = spec if isinstance(spec, TerrainSpec) else TerrainSpec(spec)
        hw = resolve_hardware_profile(spec.data["production"].get("hardware_mode", "auto"))
        coords = spec.coordinates()
        geo = spec.data["geometry"]

        prev_heightfield = self.heightfield
        if self.history is not None:
            self.history.commit(spec, note=note)

        # 1-2. Base landforms or imported heightfield
        if external_heightfield is not None:
            h = external_heightfield.copy()
        else:
            h = compose_landforms(spec)
        self.base_heightfield = h.copy()

        # 3. Sculpt stamps & strokes + protected regions
        prot = spec.data["production"].get("protected_regions", [])
        prot_mask = None
        if prev_heightfield is not None and prev_heightfield.shape == h.shape and prot:
            prot_mask = _protected_region_mask(h.shape, coords, prot)
            h = np.where(prot_mask, prev_heightfield, h)
        for stamp_cfg in self.stamps:
            st = stamp_cfg["stamp"]
            h = st.apply(
                h,
                coords.width,
                coords.length,
                center=stamp_cfg.get("center", (0, 0)),
                scale_xy=stamp_cfg.get("scale_xy", 16.0),
                scale_z=stamp_cfg.get("scale_z", 4.0),
                rotation_deg=stamp_cfg.get("rotation_deg", 0.0),
                blend=stamp_cfg.get("blend", "add"),
                protected_regions=prot,
            )
        for stroke in self.sculpt_strokes:
            h = apply_sculpt_brush(h, coords.width, coords.length, protected_regions=prot, **stroke)

        # 4. Erosion (cached by heightfield + erosion params + seed)
        erosion_cfg = spec.data.get("erosion", {})
        erosion_res = None
        if erosion_cfg.get("enabled", False):
            erosion_res = self.erosion_cache.get_or_run(
                h,
                coords.width,
                coords.length,
                erosion_cfg,
                seed=spec.data["identity"]["seed"],
            )
            h = erosion_res["heightfield"]
            if prot_mask is not None:
                # Re-lock protected regions so eroded neighboring slopes cannot shift locked elevation
                h = np.where(prot_mask, prev_heightfield, h)

        # 5. Hydrology (rivers, lakes, shorelines, waterfalls)
        hydro_res = apply_hydrology(h, spec, coords)
        h = hydro_res["heightfield"]

        # 6. Roads & Building Pads
        roads_res = apply_roads(h, hydro_res["water_mask"], spec, coords)
        h = roads_res["heightfield"]

        pads_res = grade_building_pads(h, building_placements, coords)
        h = pads_res["heightfield"]

        # 7. Terrain Derivatives & Biomes
        derivs = compute_terrain_derivatives(h, coords.width, coords.length)
        biome_res = evaluate_biomes(
            h,
            derivs["slope_deg"],
            hydro_res["water_mask"],
            hydro_res["shore_mask"],
            spec,
            painted_masks=self.painted_biomes,
        )

        # 8. Collections hierarchy
        art_profile = spec.data["production"].get("art_direction", "stylized_fantasy")
        q_cfg = resolve_terrain_quality(spec)
        t_quality = q_cfg["name"]

        col_name = f"Terrain | {spec.data['identity']['name']}"
        root = _ensure_collection(col_name, self.scene.collection)
        surf_col = _ensure_collection(f"{col_name} | Surface", root)
        water_col = _ensure_collection(f"{col_name} | Water", root)
        roads_col = _ensure_collection(f"{col_name} | Roads", root)
        veg_col = _ensure_collection(f"{col_name} | Vegetation", root)
        scatter_col = _ensure_collection(f"{col_name} | Scatter", root)
        decals_col = _ensure_collection(f"{col_name} | Decals", root)
        geo_col = _ensure_collection(f"{col_name} | Geology", root)

        for c in (surf_col, water_col, roads_col, veg_col, scatter_col, decals_col, geo_col):
            _clear_collection(c)

        # 9. Vegetation & Geology (run before mask generation so tree canopies enrich fallen_leaves mask!)
        exclusions = list(pads_res["exclusion_zones"])
        frame_count = int(spec.data["production"].get("frame_count", 1))
        fps = int(spec.data["production"].get("fps", 24))
        veg_stats = populate_vegetation(
            h,
            derivs["slope_deg"],
            hydro_res["water_mask"],
            roads_res["road_mask"],
            biome_res,
            spec,
            coords,
            veg_col,
            exclusion_zones=exclusions,
            camera_pos=camera_pos,
            hardware_mode=hw["mode"],
            frame_count=frame_count,
            fps=fps,
        )
        canopy_mask = compute_canopy_mask(veg_col, h, coords)

        # 10. Multilayer Splat, Environmental Masks & Terrain Material
        masks = compute_multilayer_terrain_masks(
            h,
            derivs["slope_deg"],
            hydro_res["water_mask"],
            hydro_res["shore_mask"],
            roads_res["road_mask"],
            biome_res,
            spec,
            building_placements=building_placements,
            canopy_mask=canopy_mask,
        )
        splat_rgba = masks["splat_rgba"]
        weather_cfg = spec.data.get("weather", {})
        terrain_mat = build_terrain_material(
            f"TerrainMat_{spec.data['identity']['id']}",
            splat_rgba,
            spec,
            art_profile=art_profile,
            quality=t_quality,
            detail_rgba=masks["detail_rgba"],
            layer_palette=masks["layer_palette"],
            region_mask=masks["region_mask"],
            weather=weather_cfg,
        )

        # 11. Tiled Terrain Meshes, Water, 3D Roads, Grounding, Scatter, Decals & Weather
        tile_objs, tiles_meta = build_tiled_terrain_meshes(h, spec, terrain_mat, surf_col, camera_pos=camera_pos, quality=t_quality)
        build_water_meshes(hydro_res, spec, water_col, art_profile)
        build_road_meshes(roads_res, spec, roads_col, art_profile, quality=t_quality)

        if building_placements:
            integrate_architecture_grounding(
                building_placements,
                h,
                coords,
                decals_col,
                art_profile=art_profile,
                quality=t_quality,
                weather=weather_cfg,
            )

        scatter_stats = populate_ground_scatter(
            h,
            derivs["slope_deg"],
            hydro_res["water_mask"],
            roads_res["road_mask"],
            masks["detail_rgba"],
            spec,
            coords,
            scatter_col,
            building_placements=building_placements,
            quality=t_quality,
        )
        placed_decals = place_ground_decals(
            spec.data.get("decals", []),
            coords=coords,
            heightfield=h,
            scene=self.scene,
            collection=decals_col,
            quality=t_quality,
            profile=art_profile,
        )
        apply_weather_to_terrain_materials(weather_cfg, scene=self.scene)
        geo_stats = populate_geology(
            h,
            derivs["slope_deg"],
            hydro_res["shore_mask"],
            roads_res["road_mask"],
            spec,
            coords,
            geo_col,
            hardware_mode=hw["mode"],
        )

        # Persist metadata inside Blender collection
        root["atelier_terrain_spec"] = spec.to_json()
        elapsed = time.perf_counter() - t0

        self.spec = spec
        self.coords = coords
        self.heightfield = h
        self.derivatives = derivs
        self.hydro_res = hydro_res
        self.roads_res = roads_res
        self.biome_res = biome_res
        self.masks = masks
        self.splat_rgba = splat_rgba
        self.veg_stats = veg_stats
        self.scatter_stats = scatter_stats
        self.decals_stats = {"placed": len(placed_decals)}
        self.geo_stats = geo_stats
        self.root_collection = root
        self.surface_collection = surf_col
        self.water_collection = water_col
        self.roads_collection = roads_col
        self.veg_collection = veg_col
        self.scatter_collection = scatter_col
        self.decals_collection = decals_col
        self.geo_collection = geo_col
        self._last_height_digest = spec.heightfield_digest()

        building_conflicts = (
            propagate_terrain_update(prev_heightfield, h, coords, self.placed_buildings)
            if prev_heightfield is not None and self.placed_buildings
            else {"has_conflicts": False, "conflicts": []}
        )

        inspection = inspect_terrain(
            self.scene,
            h,
            coords,
            hydro_res,
            roads_res,
            surf_col,
            veg_collection=veg_col,
            generation_seconds=elapsed,
            quality=hw["render_tier"],
            masks=masks,
            scatter_collection=scatter_col,
            decals_collection=decals_col,
            building_placements=building_placements,
        )

        return {
            "spec": spec,
            "collection": root.name,
            "hardware": hw,
            "tiles": tiles_meta,
            "erosion_cache_hit": erosion_res["cache_hit"] if erosion_res else None,
            "hydrology": {"rivers": len(hydro_res["rivers"]), "lakes": len(hydro_res["lakes"]), "waterfalls": len(hydro_res["waterfalls"]), "flow_valid": hydro_res["flow_valid"]},
            "roads": roads_res["network"],
            "bridge_links": roads_res["bridge_links"],
            "vegetation": veg_stats,
            "scatter": scatter_stats,
            "decals": self.decals_stats,
            "geology": geo_stats,
            "building_conflicts": building_conflicts,
            "settlement_suitability": export_settlement_suitability(h, derivs["slope_deg"], hydro_res["water_mask"], roads_res["road_mask"], coords),
            "lighting_metadata": export_lighting_metadata(h, hydro_res, veg_stats, spec),
            "inspection": inspection,
        }

    def update_presentation(self, new_art_direction, quality="preview"):
        """Switch Art Direction Profile (materials/lighting/post) without rebuilding terrain geometry or vegetation!"""
        if self.spec is None:
            raise ValueError("Generate terrain before updating presentation.")
        self.spec = self.spec.clone({"production": {"art_direction": new_art_direction}})
        art_profile = resolve_profile(new_art_direction)
        terrain_mat = build_terrain_material(
            f"TerrainMat_{self.spec.data['identity']['id']}",
            self.splat_rgba,
            self.spec,
            art_profile=art_profile,
            quality="final" if quality == "cinematic" else "preview",
        )
        for obj in self.surface_collection.objects:
            if obj.type == "MESH":
                obj.data.materials.clear()
                obj.data.materials.append(terrain_mat)
        from studio.material_studio import apply_profile_to_scene_materials
        apply_profile_to_scene_materials(art_profile, quality="final" if quality == "cinematic" else "preview")
        self.root_collection["atelier_terrain_spec"] = self.spec.to_json()
        return {"art_direction": new_art_direction, "geometry_rebuilt": False}

    def edit_nl(self, instruction, building_placements=()):
        if self.spec is None:
            raise ValueError("Generate terrain before applying natural-language edits.")
        new_spec, proposal = apply_terrain_nl_edit(self.spec, instruction)
        res = self.generate(new_spec, building_placements=building_placements, note=f"nl: {instruction}")
        res["nl_proposal"] = proposal
        return res

    def sculpt(self, op, center=(0.0, 0.0), radius=8.0, strength=1.0, **kwargs):
        self.sculpt_strokes.append({"op": op, "center": center, "radius": radius, "strength": strength, **kwargs})
        if self.spec is not None:
            return self.generate(self.spec, note=f"sculpt: {op}")
        return None

    def add_stamp(self, stamp, center=(0.0, 0.0), scale_xy=16.0, scale_z=4.0, rotation_deg=0.0, blend="add"):
        self.stamps.append({"stamp": stamp, "center": center, "scale_xy": scale_xy, "scale_z": scale_z, "rotation_deg": rotation_deg, "blend": blend})
        if self.spec is not None:
            return self.generate(self.spec, note=f"stamp: {stamp.stamp_id}")
        return None

    def field_source(self):
        if self.spec is None or self.heightfield is None:
            raise ValueError("Generate terrain first.")
        return TerrainFieldSource(self.spec.data["identity"]["id"], self.heightfield, self.coords)

    def surface_resolver(self):
        if self.spec is None or self.heightfield is None:
            raise ValueError("Generate terrain first.")
        from terrain.interaction import TerrainSurfaceResolver
        return TerrainSurfaceResolver(
            self.scene,
            self.heightfield,
            self.coords,
            water_mask=self.hydro_res.get("water_mask") if self.hydro_res else None,
            slope_deg=self.derivatives.get("slope_deg") if self.derivatives else None,
            masks=self.masks,
        )

    def query_ground(self, x, y):
        return query_ground(self.heightfield, self.hydro_res["water_mask"], self.derivatives["slope_deg"], self.coords, x, y)

    def repair(self):
        return repair_terrain(self.heightfield, self.coords, self.veg_collection, self.roads_res["road_mask"])

    def rollback(self, revision):
        if self.history is None or self.spec is None:
            raise ValueError("TerrainHistory not configured.")
        prev = self.history.rollback(self.spec.data["identity"]["id"], revision)
        return self.generate(prev, note=f"rollback_to_v{revision}")

    def render_view(self, output_path, camera_pos=(0.0, -52.0, 26.0), aim_pos=(0.0, 0.0, 4.0), lighting_mode="exterior_daylight", tier="preview", lens=34.0):
        if self.spec is None:
            raise ValueError("Generate terrain before rendering.")
        profile = resolve_profile(self.spec.data["production"].get("art_direction", "stylized_fantasy"))
        configure_render_engine(self.scene, profile, tier=tier)

        cam_data = bpy.data.cameras.new("TerrainCam")
        cam_data.lens = lens
        cam = bpy.data.objects.new("TerrainCam", cam_data)
        self.scene.collection.objects.link(cam)
        cam.location = camera_pos
        cam.rotation_euler = (Vector(aim_pos) - Vector(camera_pos)).to_track_quat("-Z", "Y").to_euler()
        self.scene.camera = cam

        LightingDirector(self.scene).build_rig("TerrainRig", mode=lighting_mode, profile=profile, camera=cam)
        apply_post_processing(self.scene, profile, camera=cam)

        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        self.scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        return out

    def build_anime_battle_arena(self, battle_spec=None, *, name="AnimeBattleTerrain", step=1, fog_profile=None, camera_eye=(0.0, -14.0, 3.0)):
        """Wave 2 hook: build stylized anime battle terrain mesh and depth-fog layers."""
        from terrain.anime_battle_bpy import apply_depth_fog_to_scene_bpy, build_anime_battle_mesh_bpy

        res = build_anime_battle_mesh_bpy(self.scene, battle_spec, name=name, step=step, collection=self.root_collection)
        self.heightfield = res["heightfield"]
        self.masks = res["masks"]
        fog = apply_depth_fog_to_scene_bpy(self.scene, camera_eye=camera_eye, profile=fog_profile)
        res["depth_fog"] = fog
        return res

    def apply_battle_crater(self, center_xy, *, radius=4.0, depth=1.2, rim_height=0.45, terrain_obj=None, quality="production", profile="cinematic_anime"):
        """Wave 2 hook: carve an impact crater into active heightfield and place crater decals."""
        from terrain.anime_battle_bpy import apply_crater_and_decals_bpy

        if self.heightfield is None:
            raise ValueError("Generate terrain or build_anime_battle_arena before applying a crater.")
        width = float(self.spec.data["geometry"]["width"]) if self.spec else 120.0
        length = float(self.spec.data["geometry"]["length"]) if self.spec else 120.0
        res = apply_crater_and_decals_bpy(
            self.heightfield,
            width,
            length,
            center_xy,
            radius=radius,
            depth=depth,
            rim_height=rim_height,
            scene=self.scene,
            collection=self.root_collection,
            quality=quality,
            profile=profile,
            terrain_obj=terrain_obj,
        )
        self.heightfield = res["crater"].heightfield
        return res
