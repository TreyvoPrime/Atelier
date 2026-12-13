"""Interior Forge Orchestrator: stateful generation, selective updates, direct edits, rollback, and rendering."""
from copy import deepcopy
import json
from math import radians
from pathlib import Path
import time

import bpy
from mathutils import Vector

from forge.engine import _clear_collection, _ensure_collection
from interior.assets import InteriorAssetRegistry
from interior.floorplan import ManualFloorPlanEditor, build_floor_plans
from interior.furnishing import solve_and_furnish_interior
from interior.geometry import build_interior_architecture, build_interior_materials
from interior.inputs import apply_nl_edit
from interior.inspector import inspect_interior, repair_interior
from interior.optimization import resolve_interior_hardware_profile, set_selective_room_visibility
from interior.protocols import (
    apply_interior_lighting,
    build_interior_lighting_metadata,
    export_acoustic_contract,
    export_camera_staging_metadata,
    export_navigation_contract,
    place_character_in_interior,
    set_cutaway_mode,
)
from interior.spec import (
    InteriorHistory,
    InteriorSpec,
    SpatialGraph,
    export_shared_spatial_contract,
    import_architecture_contract,
    iter_collection_objects,
)
from interior.styles import resolve_interior_style
from interior.ui_panel import render_floorplan_2d
from studio.art_direction import resolve_profile


class InteriorForge:
    """Editable, dependency-aware, style-independent interior production environment."""

    def __init__(self, scene=None, history_db=None, asset_dirs=()):
        self.scene = scene or bpy.context.scene
        self.history = InteriorHistory(history_db) if history_db else None
        self.asset_dirs = tuple(asset_dirs)
        self.spec = None
        self.root_collection = None
        self.collections = {}
        self.mats = {}
        self.room_mats = {}
        self.registry = None
        self.floor_plans = []
        self.connectivity = None
        self.spatial_graph = None
        self.furnishings = {"placements": [], "relations": [], "objects": {}, "candidates_by_room": {}, "collision_rects": {}}
        self.spatial_contract = None
        self.acoustic_contract = None
        self.nav_contract = None
        self.camera_contract = None
        self.lighting_meta = None
        self.last_inspection = None

    def generate(self, spec, *, note="generate", camera_pos=None):
        """Run full deterministic Interior Forge pipeline from an InteriorSpec."""
        t0 = time.perf_counter()
        spec = spec if isinstance(spec, InteriorSpec) else InteriorSpec(spec)
        prev_spec = self.spec
        if self.history is not None:
            self.history.commit(spec, note=note)

        try:
            ident = spec.data["identity"]
            iid = ident["id"]
            hw = resolve_interior_hardware_profile(spec.data["generation"].get("hardware_mode", "auto"))
            art_profile = resolve_profile(ident.get("art_direction", "stylized_fantasy"))

            col_name = f"Interior | {ident['name']}"
            root = _ensure_collection(col_name, self.scene.collection)
            sub_names = {
                "shell": f"{col_name} | Shell",
                "partitions": f"{col_name} | Partitions",
                "ceilings": f"{col_name} | Ceilings",
                "stairs": f"{col_name} | Stairs",
                "details": f"{col_name} | Details",
                "furniture": f"{col_name} | Furniture",
                "decor": f"{col_name} | Decor",
            }
            cols = {k: _ensure_collection(v, root) for k, v in sub_names.items()}
            protected_kept = []
            for c in cols.values():
                protected_kept.extend(_clear_collection(c, preserve_protected=True))

            mats, room_mats = build_interior_materials(spec, art_profile=art_profile)
            registry = InteriorAssetRegistry(spec, mats, art_profile=art_profile, asset_dirs=self.asset_dirs)
            floor_plans, connectivity = build_floor_plans(spec)
            spatial_graph = SpatialGraph(iid)
            spatial_graph.register(iid, "interior", ident["name"], category=ident["category"])

            arch_objs = build_interior_architecture(spec, floor_plans, cols, mats, room_mats)
            furn = solve_and_furnish_interior(spec, floor_plans, cols, registry, spatial_graph)

            # Register walls/openings into SpatialGraph cleanly
            for fp in floor_plans:
                for p in fp["partitions"]:
                    spatial_graph.register(p["entity_id"], "partition_wall", p["wall_id"], parent_id=iid, wall_id=p["wall_id"])
                    for op in p["openings"]:
                        spatial_graph.register(op["entity_id"], "opening", op["id"], parent_id=p["entity_id"], wall_id=p["wall_id"])

            # Apply building-level world origin and orientation offset cleanly
            ox, oy, oz = [float(v) for v in spec.data["geometry"]["origin"]]
            yaw_rad = radians(float(spec.data["geometry"].get("orientation_deg", 0.0)))
            if ox != 0.0 or oy != 0.0 or oz != 0.0 or abs(yaw_rad) > 1e-4:
                root_anchor = bpy.data.objects.new(f"InteriorRoot_{iid}", None)
                root.objects.link(root_anchor)
                root_anchor.location = (ox, oy, oz)
                root_anchor.rotation_euler.z = yaw_rad
                for obj in iter_collection_objects(root):
                    if obj is not root_anchor and obj.parent is None:
                        obj.parent = root_anchor

            spatial_contract = export_shared_spatial_contract(spec, floor_plans, spatial_graph, connectivity)
            acoustic_contract = export_acoustic_contract(spec, floor_plans, furn)
            nav_contract = export_navigation_contract(spec, floor_plans, connectivity, furn)
            cam_contract = export_camera_staging_metadata(spec, floor_plans, furn)
            light_meta = build_interior_lighting_metadata(spec, floor_plans, furn)

            apply_interior_lighting(self.scene, spec, floor_plans, furn, camera=self.scene.camera)
            if camera_pos is not None:
                set_selective_room_visibility(root, camera_pos=camera_pos, prop_cull_distance=hw["presets"]["prop_cull_distance"])

            elapsed = time.perf_counter() - t0
            inspection = inspect_interior(self.scene, spec, root, floor_plans, connectivity, furn, nav_contract=nav_contract, generation_seconds=elapsed)
            inspection["preserved_protected_objects"] = protected_kept
            spec.data["generation"]["validation_status"] = "passed" if inspection["passed"] else "failed"
            root["atelier_interior_spec"] = spec.to_json()

            self.spec = spec
            self.root_collection = root
            self.collections = cols
            self.mats = mats
            self.room_mats = room_mats
            self.registry = registry
            self.floor_plans = floor_plans
            self.connectivity = connectivity
            self.spatial_graph = spatial_graph
            self.furnishings = furn
            self.spatial_contract = spatial_contract
            self.acoustic_contract = acoustic_contract
            self.nav_contract = nav_contract
            self.camera_contract = cam_contract
            self.lighting_meta = light_meta
            self.last_inspection = inspection

            return {
                "spec": spec,
                "collection": root.name,
                "floor_plans": floor_plans,
                "architecture_objects": arch_objs,
                "furnishings": furn,
                "connectivity": connectivity.to_dict(),
                "spatial_contract": spatial_contract,
                "acoustic_contract": acoustic_contract,
                "navigation_contract": nav_contract,
                "camera_contract": cam_contract,
                "lighting_meta": light_meta,
                "inspection": inspection,
            }
        except Exception:
            self.spec = prev_spec
            raise

    def generate_from_building(self, arch_forge_or_contract, *, style_profile=None, category=None, art_direction=None, narrative_context=None, overrides=None, note="from_building"):
        """Synchronize interior geometry directly with an Architecture Forge building shell."""
        contract = arch_forge_or_contract.interior_contract if hasattr(arch_forge_or_contract, "interior_contract") else arch_forge_or_contract
        base_spec = import_architecture_contract(contract)
        ident_upd = {}
        if style_profile:
            ident_upd["style_profile"] = style_profile
        if category:
            ident_upd["category"] = category
        if art_direction:
            ident_upd["art_direction"] = art_direction
        if narrative_context:
            ident_upd["narrative_context"] = narrative_context
        if ident_upd:
            base_spec = base_spec.clone({"identity": ident_upd})
        if overrides:
            base_spec = base_spec.clone(overrides)
        return self.generate(base_spec, note=note)

    def _changed_aspects(self, old_spec, new_spec):
        aspects = ("layout", "walls", "doors", "windows", "furniture", "materials", "decorations", "style", "lighting")
        return [a for a in aspects if old_spec.aspect_digest(a) != new_spec.aspect_digest(a)]

    def update(self, new_spec, *, unlock=(), note="selective_update"):
        """Selectively update materials, lighting, or affected structural regions while honoring locks."""
        if self.spec is None or self.root_collection is None:
            return self.generate(new_spec, note=note)
        new_spec = new_spec if isinstance(new_spec, InteriorSpec) else InteriorSpec(new_spec)
        self.spec.check_locks_against(new_spec, unlock=unlock)
        changed = self._changed_aspects(self.spec, new_spec)
        if not changed:
            return {"affected_aspects": [], "geometry_rebuilt": False, "inspection": self.last_inspection}

        if self.history is not None:
            self.history.commit(new_spec, note=note)

        # Case 1: Only materials changed -> update room/floor/wall materials cleanly without moving furniture!
        if changed == ["materials"]:
            art_profile = resolve_profile(new_spec.data["identity"].get("art_direction", "stylized_fantasy"))
            mats, room_mats = build_interior_materials(new_spec, art_profile=art_profile)
            for obj in iter_collection_objects(self.root_collection):
                if obj.type != "MESH" or obj.get("atelier_protected"):
                    continue
                role = obj.get("atelier_interior_role", "")
                rid = obj.get("atelier_room_id")
                if role == "room_floor":
                    m = room_mats.get(rid, {}).get("floor", mats["floor"])
                    obj.data.materials.clear()
                    obj.data.materials.append(m)
            self.mats = mats
            self.room_mats = room_mats
            self.spec = new_spec
            self.acoustic_contract = export_acoustic_contract(new_spec, self.floor_plans, self.furnishings)
            self.root_collection["atelier_interior_spec"] = new_spec.to_json()
            self.last_inspection = inspect_interior(self.scene, new_spec, self.root_collection, self.floor_plans, self.connectivity, self.furnishings, self.nav_contract)
            return {
                "affected_aspects": ["materials"],
                "geometry_rebuilt": False,
                "furniture_preserved": True,
                "inspection": self.last_inspection,
            }

        # Case 2: Only lighting changed -> rebuild LightingDirector rig in place without altering meshes
        if changed == ["lighting"]:
            apply_interior_lighting(self.scene, new_spec, self.floor_plans, self.furnishings, camera=self.scene.camera)
            self.lighting_meta = build_interior_lighting_metadata(new_spec, self.floor_plans, self.furnishings)
            self.spec = new_spec
            self.root_collection["atelier_interior_spec"] = new_spec.to_json()
            return {
                "affected_aspects": ["lighting"],
                "geometry_rebuilt": False,
                "furniture_preserved": True,
                "lighting_meta": self.lighting_meta,
            }

        # Case 3: Layout / walls / openings / style change -> regenerate with protected/override preservation & dependency diff
        res = self.generate(new_spec, note=note)
        res["affected_aspects"] = changed
        res["geometry_rebuilt"] = True
        return res

    def move_furniture(self, item_id, new_position, rotation_deg=None, *, propagate_children=True):
        """Surgically move a single piece of furniture (+ its tabletop children) without touching the rest of the room."""
        if self.spec is None:
            raise ValueError("Generate an interior first")
        obj = self.furnishings["objects"].get(item_id)
        if obj is None:
            raise ValueError(f"Furniture object not found: {item_id}")
        old_pos = Vector(obj.location)
        delta = Vector(new_position) - old_pos
        obj.location = tuple(new_position)
        if rotation_deg is not None:
            obj.rotation_euler.z = radians(float(rotation_deg))
        obj["atelier_protected"] = True

        moved_children = []
        if propagate_children:
            for rel in self.furnishings["relations"]:
                if rel["parent"] == item_id and rel["relation"] in ("rests_on", "grouped_with"):
                    ch = self.furnishings["objects"].get(rel["child"])
                    if ch is not None:
                        ch.location.x += delta.x
                        ch.location.y += delta.y
                        ch.location.z += delta.z
                        moved_children.append(rel["child"])

        # Persist override inside spec cleanly
        ov = deepcopy(self.spec.data["generation"].get("manual_overrides", {}))
        f_ov = ov.setdefault("furniture", {})
        entry = {"position": [round(float(v), 4) for v in obj.location]}
        if rotation_deg is not None:
            entry["rotation_deg"] = round(float(rotation_deg), 2)
        f_ov[item_id] = entry
        prot = list(set(self.spec.data["generation"].get("protected_entities", [])) | {obj.get("atelier_entity_id", item_id)})
        self.spec = self.spec.clone({"generation": {"manual_overrides": ov, "protected_entities": prot}})
        for it in self.furnishings["placements"]:
            if it["id"] == item_id:
                it["position"] = entry["position"]
                if rotation_deg is not None:
                    it["rotation_deg"] = entry["rotation_deg"]
        if self.root_collection:
            self.root_collection["atelier_interior_spec"] = self.spec.to_json()
        return {"moved_item": item_id, "delta": [round(delta.x, 3), round(delta.y, 3), round(delta.z, 3)], "moved_children": moved_children}

    def replace_furniture(self, item_id, new_kind):
        """Replace a single piece of furniture in place without rebuilding walls, floors, or other rooms."""
        if self.spec is None or self.registry is None:
            raise ValueError("Generate an interior first")
        obj = self.furnishings["objects"].get(item_id)
        if obj is None:
            raise ValueError(f"Furniture object not found: {item_id}")
        tpl = self.registry.get_template(new_kind)
        obj.data = tpl["mesh"]
        obj["atelier_furniture_kind"] = new_kind
        for it in self.furnishings["placements"]:
            if it["id"] == item_id:
                it["kind"] = new_kind
                it["dims"] = list(tpl["dims"])
        self.last_inspection = inspect_interior(self.scene, self.spec, self.root_collection, self.floor_plans, self.connectivity, self.furnishings, self.nav_contract)
        return {"replaced_item": item_id, "new_kind": new_kind, "mesh": tpl["mesh"].name}

    def move_wall(self, axis, coord_old, delta, floor_index=0):
        """Shift an interior partition using ManualFloorPlanEditor and selectively regenerate."""
        editor = ManualFloorPlanEditor(self.spec)
        new_spec = editor.move_partition(axis, coord_old, delta, floor_index=floor_index)
        return self.update(new_spec, note=f"move_wall_{axis}_{coord_old}")

    def add_doorway(self, world_center, normal=(1.0, 0.0, 0.0), width=1.1, floor_index=0):
        """Cut a new doorway on a partition or shell wall and update room connectivity."""
        editor = ManualFloorPlanEditor(self.spec)
        new_spec = editor.add_opening("door", world_center, normal=normal, width=width, floor_index=floor_index)
        return self.update(new_spec, note="add_doorway")

    def update_ceiling_height(self, new_height, floor_index=0):
        """Update room ceiling height and cascade upper floor elevations safely."""
        editor = ManualFloorPlanEditor(self.spec)
        new_spec = editor.set_ceiling_height(floor_index, new_height)
        return self.update(new_spec, note=f"ceiling_{new_height}m")

    def set_cutaway(self, enabled=True, hide_ceilings=True, hide_front_walls_below_y=None):
        """Toggle non-destructive cutaway camera preview without deleting structure."""
        if self.root_collection is None:
            raise ValueError("Generate an interior first")
        return set_cutaway_mode(self.root_collection, enabled=enabled, hide_ceilings=hide_ceilings, hide_front_walls_below_y=hide_front_walls_below_y)

    def place_character(self, asset_path, *, room_id=None, facing_deg=0.0):
        """Stage a real Blender character asset onto a validated interior walkable spot."""
        if self.nav_contract is None:
            raise ValueError("Generate an interior first")
        return place_character_in_interior(self.scene, asset_path, self.spec, self.floor_plans, self.nav_contract, room_id=room_id, facing_deg=facing_deg)

    def edit_nl(self, instruction, *, unlock=()):
        """Apply a natural-language interior editing command cleanly."""
        if self.spec is None:
            raise ValueError("Generate an interior first")
        updated, proposal = apply_nl_edit(self.spec, instruction, unlock=unlock)
        # Execute live object relocate if flip_opposite_wall was queued cleanly on existing scene
        flips = proposal["updates"].get("generation", {}).get("manual_overrides", {}).get("furniture_move_requests", [])
        if flips and self.furnishings["placements"]:
            bookshelf = next((it for it in self.furnishings["placements"] if it["kind"] == "bookshelf"), None)
            if bookshelf is not None:
                room = next(r for fp in self.floor_plans for r in fp["rooms"] if r["id"] == bookshelf["room_id"])
                rcx, rcy = room["center"]
                bx, by, bz = bookshelf["position"]
                nx = rcx + (rcx - bx)
                ny = rcy + (rcy - by)
                res_move = self.move_furniture(bookshelf["id"], (nx, ny, bz), rotation_deg=(bookshelf["rotation_deg"] + 180.0) % 360.0)
                return {"nl_proposal": proposal, "affected_aspects": ["furniture"], "geometry_rebuilt": False, "moved": res_move}
        res = self.update(updated, unlock=unlock, note=f"nl: {instruction}")
        res["nl_proposal"] = proposal
        return res

    def rollback(self, revision):
        if self.history is None or self.spec is None:
            raise ValueError("InteriorHistory is not configured")
        prev = self.history.rollback(self.spec.data["identity"]["id"], revision)
        return self.generate(prev, note=f"rollback_v{revision}")

    def repair(self):
        if self.root_collection is None:
            raise ValueError("Generate an interior first")
        return repair_interior(self.root_collection, self.spec, self.floor_plans, self.furnishings)

    def render_floorplan(self, output_path, floor_index=0):
        return render_floorplan_2d(self.floor_plans, self.furnishings, self.nav_contract, output_path, floor_index=floor_index)

    def render_view(self, output_image, *, camera_pos=None, aim_pos=None, lens_mm=26.0, cutaway=True, hide_front_y=None):
        """Render the interior using LightingDirector + GraphicsEngine and optional non-destructive cutaway."""
        if cutaway:
            self.set_cutaway(True, hide_ceilings=True, hide_front_walls_below_y=hide_front_y)

        if camera_pos is None or aim_pos is None:
            cams = self.camera_contract["staging_cameras"]
            c0 = cams[0] if cams else {"eye": [-3.0, -3.0, 2.2], "aim": [1.0, 1.0, 1.0], "lens_mm": 26.0}
            camera_pos = camera_pos or c0["eye"]
            aim_pos = aim_pos or c0["aim"]
            lens_mm = c0.get("lens_mm", lens_mm)

        cam_data = bpy.data.cameras.get("InteriorCam") or bpy.data.cameras.new("InteriorCam")
        cam_data.lens = float(lens_mm)
        cam_obj = bpy.data.objects.get("InteriorCam")
        if cam_obj is None:
            cam_obj = bpy.data.objects.new("InteriorCam", cam_data)
            self.scene.collection.objects.link(cam_obj)
        cam_obj.location = camera_pos
        cam_obj.rotation_euler = (Vector(aim_pos) - Vector(camera_pos)).to_track_quat("-Z", "Y").to_euler()
        self.scene.camera = cam_obj

        apply_interior_lighting(self.scene, self.spec, self.floor_plans, self.furnishings, camera=cam_obj)
        target = Path(output_image).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        self.scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)

        if cutaway:
            self.set_cutaway(False)
        return target
