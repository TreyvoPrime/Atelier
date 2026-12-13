"""Architecture Forge core orchestrator: generation, selective regeneration, direct editing, and rollback."""
import json
from math import radians
from pathlib import Path

import bpy

from forge.components import (
    build_details,
    build_foundation,
    build_roof,
    build_stairs_and_balconies,
    build_walls_and_openings,
)
from forge.footprints import generate_footprint
from forge.inputs import apply_nl_edit
from forge.interfaces import (
    diff_interior_impact,
    evaluate_terrain_contract,
    export_interior_contract,
    export_settlement_metadata,
)
from forge.spec import BuildingSpec, DependencyGraph, ForgeHistory
from forge.validator import auto_repair, validate_building
from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.material_studio import apply_material_profile, create_material
from studio.pbr_library import (
    build_pbr_material,
    ensure_mesh_uvs,
    get_permanent_pbr_material,
    resolve_pack_material_for_name,
)
from studio.post_process import apply_post_processing


def _ensure_collection(name, parent):
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        parent.children.link(col)
    return col


def _clear_collection(col, preserve_protected=True):
    kept = []
    for obj in list(col.objects):
        if preserve_protected and obj.get("atelier_protected"):
            kept.append(obj.name)
            continue
        bpy.data.objects.remove(obj, do_unlink=True)
    for child in list(col.children):
        kept.extend(_clear_collection(child, preserve_protected=preserve_protected))
        if not child.objects and not child.children:
            bpy.data.collections.remove(child)
    return kept


def _ensure_gn_detail_group():
    name = "AtelierForge_SurfaceDetail"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    smooth = ng.nodes.new("GeometryNodeSetShadeSmooth")
    smooth.inputs["Shade Smooth"].default_value = False
    ng.links.new(gi.outputs["Geometry"], smooth.inputs["Geometry"])
    ng.links.new(smooth.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def _apply_architectural_modifiers(obj, quality):
    if obj.type != "MESH" or quality in ("blockout", "preview"):
        return
    role = obj.get("atelier_forge_role", "")
    if role in ("foundation", "wall", "roof", "details") and "ForgeGN" not in obj.modifiers:
        mod = obj.modifiers.new(name="ForgeGN", type="NODES")
        mod.node_group = _ensure_gn_detail_group()
    if quality == "cinematic" and role in ("foundation", "wall", "details") and "ForgeBevel" not in obj.modifiers:
        bev = obj.modifiers.new(name="ForgeBevel", type="BEVEL")
        bev.width = 0.012
        bev.segments = 1
        bev.limit_method = "ANGLE"
        bev.angle_limit = radians(35.0)


class ArchitectureForge:
    """Editable, transactional, style-independent architectural production session."""

    def __init__(self, scene=None, history_db=None):
        self.scene = scene or bpy.context.scene
        self.history = ForgeHistory(history_db) if history_db else None
        self.spec = None
        self.root_collection = None
        self.footprint = None
        self.terrain_contract = None
        self.interior_contract = None
        self.settlement_contract = None
        self.materials = {}
        self._floor_meta = []
        self._openings_meta = []
        self._stair_meta = []
        self._base_z = 0.0
        self._top_z = 0.0

    def _build_materials(self, spec, art_profile, quality):
        mats = {}
        mat_specs = spec.data["visual"]["materials"]
        render_q = "final" if quality in ("production", "cinematic") else "preview"
        bid = spec.data["identity"]["id"]
        for slot, cfg in mat_specs.items():
            mat_name = f"{bid} | {cfg.get('name', slot)}"
            mclass = cfg.get("class", "stone")
            mat = None
            if quality != "blockout" and mclass not in ("glass", "water", "emissive"):
                pbr_fam = cfg.get("pbr_family")
                try:
                    pack_mat = cfg.get("pbr_material") or resolve_pack_material_for_name(
                        f"{slot} {cfg.get('name', '')}", mclass
                    )
                    variant = "pbr" if art_profile["name"] == "realistic_pbr" else "cinematic_anime"
                    mat = build_pbr_material(
                        pack_mat,
                        variant=variant,
                        profile=art_profile,
                        tint=cfg.get("color"),
                        mat_name=mat_name,
                    )
                except FileNotFoundError:
                    if pbr_fam:
                        variant_map = {
                            "realistic_pbr": "realistic_weathered",
                            "stylized_fantasy": "painterly_anime",
                            "cinematic_anime": "painterly_anime",
                            "illustrative_toon": "cartoon_simplified",
                        }
                        mat = get_permanent_pbr_material(
                            pbr_fam,
                            variant=variant_map.get(art_profile["name"], "painterly_anime"),
                            profile=art_profile,
                            tint=cfg.get("color"),
                            mat_name=mat_name,
                        )
                    else:
                        mat = None
            if mat is None:
                mat = bpy.data.materials.get(mat_name)
                if mat is None:
                    mat = create_material(
                        mat_name,
                        mat_class=mclass,
                        base_color=cfg.get("color", [0.6, 0.6, 0.6, 1.0]),
                        profile=art_profile,
                    )
                else:
                    mat.diffuse_color = tuple(cfg.get("color", [0.6, 0.6, 0.6, 1.0]))
                    mat["atelier_orig_color"] = list(mat.diffuse_color[:4])
                    apply_material_profile(mat, profile=art_profile, mat_class=mclass, quality=render_q)
            if quality == "blockout":
                mat.use_nodes = False
                mat["atelier_stylized"] = False
            mats[slot] = mat
        return mats

    def generate(self, spec, terrain=None, origin=(0.0, 0.0), quality=None, note="generate"):
        """Generate a full hierarchical editable 3D building from a BuildingSpec."""
        spec = spec if isinstance(spec, BuildingSpec) else BuildingSpec(spec)
        q = quality or spec.data["visual"].get("quality_tier", "production")
        spec.data["visual"]["quality_tier"] = q
        art_profile = resolve_profile(spec.data["identity"].get("art_direction", "stylized_fantasy"))

        fp = generate_footprint(spec)
        terrain_contract = evaluate_terrain_contract(terrain, fp, origin=origin)

        # Transactional backup before mutating Blender scene
        prev_spec = self.spec
        if self.history is not None:
            self.history.commit(spec, note=note)

        try:
            col_name = f"Forge | {spec.data['identity']['name']}"
            root = _ensure_collection(col_name, self.scene.collection)
            protected = _clear_collection(root, preserve_protected=True)

            found_col = _ensure_collection(f"{col_name} | Foundation", root)
            floors_root = _ensure_collection(f"{col_name} | Floors", root)
            roof_col = _ensure_collection(f"{col_name} | Roof", root)
            stairs_col = _ensure_collection(f"{col_name} | Stairs", root)
            bal_col = _ensure_collection(f"{col_name} | Balconies", root)
            det_col = _ensure_collection(f"{col_name} | Details", root)

            floor_cols, wall_cols, open_cols = [], [], []
            for idx in range(spec.data["dimensions"]["floor_count"]):
                fl_col = _ensure_collection(f"{col_name} | Floor_{idx:02d}", floors_root)
                floor_cols.append(fl_col)
                wall_cols.append(_ensure_collection(f"{col_name} | Floor_{idx:02d} | Walls", fl_col))
                open_cols.append(_ensure_collection(f"{col_name} | Floor_{idx:02d} | Openings", fl_col))

            materials = self._build_materials(spec, art_profile, q)
            _, base_z = build_foundation(spec, fp, materials, found_col, terrain_info=terrain_contract, quality=q)
            _, top_z, floor_meta, openings_meta = build_walls_and_openings(
                spec,
                fp,
                materials,
                {"floors": floor_cols, "walls": wall_cols, "openings": open_cols},
                base_z,
                quality=q,
            )
            _, roof_warnings = build_roof(spec, fp, materials, roof_col, top_z, quality=q)
            _, stair_meta = build_stairs_and_balconies(
                spec,
                fp,
                materials,
                {"stairs": stairs_col, "balconies": bal_col},
                base_z,
                quality=q,
            )
            build_details(spec, fp, materials, det_col, base_z, top_z, quality=q)

            # Position building at origin & orientation_deg via parent anchor or object transform
            ox, oy = origin
            yaw = radians(spec.data["dimensions"].get("orientation_deg", 0.0))
            for obj in root.all_objects:
                if obj.type == "MESH":
                    ensure_mesh_uvs(obj)
                    _apply_architectural_modifiers(obj, q)
                if obj.parent is None and (ox != 0.0 or oy != 0.0):
                    obj.location.x += ox
                    obj.location.y += oy

            interior_contract = export_interior_contract(spec, fp, floor_meta, openings_meta, stair_meta)
            settlement_contract = export_settlement_metadata(spec, fp, openings_meta, terrain_contract=terrain_contract)

            # Persist serialized spec & hierarchy inside Blender scene metadata
            root["atelier_building_spec"] = spec.to_json()
            root["atelier_hierarchy"] = json.dumps(DependencyGraph.export_hierarchy(spec))

            self.spec = spec
            self.root_collection = root
            self.footprint = fp
            self.terrain_contract = terrain_contract
            self.interior_contract = interior_contract
            self.settlement_contract = settlement_contract
            self.materials = materials
            self._floor_meta = floor_meta
            self._openings_meta = openings_meta
            self._stair_meta = stair_meta
            self._base_z = base_z
            self._top_z = top_z

            validation = validate_building(spec, root, terrain_contract=terrain_contract, quality=q)
            validation["roof_warnings"] = roof_warnings
            validation["preserved_protected_components"] = protected
            spec.data["metadata"]["validation_status"] = "passed" if validation["passed"] else "failed"
            return {
                "spec": spec,
                "collection": root.name,
                "footprint": fp,
                "terrain_contract": terrain_contract,
                "interior_contract": interior_contract,
                "settlement_contract": settlement_contract,
                "validation": validation,
            }
        except Exception:
            self.spec = prev_spec
            raise

    def update(self, new_spec, terrain=None, unlock=(), note="selective_update"):
        """Selectively regenerate only components affected by parameter changes while respecting locks."""
        if self.spec is None or self.root_collection is None:
            return self.generate(new_spec, terrain=terrain, note=note)

        new_spec = new_spec if isinstance(new_spec, BuildingSpec) else BuildingSpec(new_spec)
        self.spec.check_locks_against(new_spec, unlock=unlock)
        affected = DependencyGraph.affected_components(self.spec, new_spec)
        if not affected:
            return {"affected_components": [], "interior_impact": {"has_conflicts": False}, "validation": validate_building(self.spec, self.root_collection)}

        old_interior = self.interior_contract
        q = new_spec.data["visual"].get("quality_tier", "production")
        art_profile = resolve_profile(new_spec.data["identity"].get("art_direction", "stylized_fantasy"))
        col_name = self.root_collection.name

        if self.history is not None:
            self.history.commit(new_spec, note=note)

        # Case 1: Only materials changed -> update shaders in place without touching geometry!
        if affected == ["materials"]:
            self.materials = self._build_materials(new_spec, art_profile, q)
            self.spec = new_spec
            self.root_collection["atelier_building_spec"] = new_spec.to_json()
            return {
                "affected_components": ["materials"],
                "geometry_rebuilt": False,
                "interior_impact": {"has_conflicts": False, "details": []},
                "validation": validate_building(new_spec, self.root_collection, terrain_contract=self.terrain_contract, quality=q),
            }

        # Case 2: Only roof (and downstream details) changed -> preserve foundation, floors, walls, openings!
        if set(affected) <= {"roof", "details", "interior_interface"}:
            roof_col = _ensure_collection(f"{col_name} | Roof", self.root_collection)
            det_col = _ensure_collection(f"{col_name} | Details", self.root_collection)
            _clear_collection(roof_col, preserve_protected=True)
            _clear_collection(det_col, preserve_protected=True)
            self.materials = self._build_materials(new_spec, art_profile, q)
            build_roof(new_spec, self.footprint, self.materials, roof_col, self._top_z, quality=q)
            build_details(new_spec, self.footprint, self.materials, det_col, self._base_z, self._top_z, quality=q)
            for obj in list(roof_col.all_objects) + list(det_col.all_objects):
                if obj.type == "MESH":
                    _apply_architectural_modifiers(obj, q)
            self.spec = new_spec
            self.interior_contract = export_interior_contract(new_spec, self.footprint, self._floor_meta, self._openings_meta, self._stair_meta)
            impact = diff_interior_impact(old_interior, self.interior_contract)
            self.root_collection["atelier_building_spec"] = new_spec.to_json()
            return {
                "affected_components": affected,
                "geometry_rebuilt": True,
                "preserved_collections": ["Foundation", "Walls", "Openings"],
                "interior_impact": impact,
                "validation": validate_building(new_spec, self.root_collection, terrain_contract=self.terrain_contract, quality=q),
            }

        # Case 3: Major footprint/wall/floor/opening change -> full structural rebuild + interior impact diff
        result = self.generate(new_spec, terrain=terrain, quality=q, note=note)
        result["affected_components"] = affected
        result["interior_impact"] = diff_interior_impact(old_interior, self.interior_contract)
        return result

    def edit_nl(self, instruction, unlock=()):
        """Apply a natural-language architectural edit through selective regeneration."""
        if self.spec is None:
            raise ValueError("Generate a building before applying natural-language edits")
        proposed, proposal = apply_nl_edit(self.spec, instruction)
        res = self.update(proposed, unlock=unlock, note=f"nl: {instruction}")
        res["nl_proposal"] = proposal
        return res

    def direct_edit(self, component_name, *, location_delta=None, scale_factor=None, material_slot=None):
        """Directly modify a live Blender component and record the override."""
        obj = bpy.data.objects.get(component_name)
        if obj is None:
            raise ValueError(f"Component not found: {component_name}")
        if location_delta is not None:
            obj.location.x += location_delta[0]
            obj.location.y += location_delta[1]
            obj.location.z += location_delta[2]
        if scale_factor is not None:
            obj.scale = tuple(s * f for s, f in zip(obj.scale, scale_factor))
        if material_slot and material_slot in self.materials and obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(self.materials[material_slot])
        obj["atelier_protected"] = True
        if self.spec:
            self.spec.data["metadata"]["protected_components"].append(component_name)
        return obj

    def repair(self):
        if self.root_collection is None:
            raise ValueError("No building generated to repair")
        return auto_repair(self.root_collection, terrain_contract=self.terrain_contract)

    def rollback(self, revision, terrain=None):
        if self.history is None or self.spec is None:
            raise ValueError("History database is not configured")
        prev = self.history.rollback(self.spec.data["identity"]["id"], revision)
        return self.generate(prev, terrain=terrain, note=f"rollback_to_v{revision}")

    def setup_preview_studio(self, output_image=None, tier="preview", camera_pos=(11.5, -13.5, 6.2), lighting_mode="exterior_daylight"):
        """Set up Art Direction rendering, camera, LightingDirector, and optionally render a preview."""
        if self.spec is None:
            raise ValueError("Generate a building before setting up preview")
        profile = resolve_profile(self.spec.data["identity"].get("art_direction", "stylized_fantasy"))
        configure_render_engine(self.scene, profile, tier="cinematic" if tier == "cinematic" else "preview")

        cam_data = bpy.data.cameras.new("ForgePreviewCam")
        cam_data.lens = 36.0
        cam = bpy.data.objects.new("ForgePreviewCam", cam_data)
        self.scene.collection.objects.link(cam)
        cam.location = camera_pos
        aim_z = sum(self.spec.data["dimensions"]["floor_heights"]) * 0.55
        from mathutils import Vector
        cam.rotation_euler = (Vector((0, 0, aim_z)) - Vector(camera_pos)).to_track_quat("-Z", "Y").to_euler()
        self.scene.camera = cam

        LightingDirector(self.scene).build_rig("ForgePreviewRig", mode=lighting_mode, profile=profile, camera=cam)
        apply_post_processing(self.scene, profile, camera=cam)

        if output_image is not None:
            out_path = Path(output_image).resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            self.scene.render.filepath = str(out_path)
            bpy.ops.render.render(write_still=True)
            return out_path
        return cam
