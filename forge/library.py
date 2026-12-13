"""Architecture Asset Library, cross-production variant sharing, and multi-format export."""
import json
from pathlib import Path
import shutil

import bpy

from forge.spec import BuildingSpec


def export_building(root_collection, output_path, fmt="glb", spec=None):
    """Export an editable building to BLEND, FBX, or GLB/GLTF with truthful structure warnings."""
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fmt = fmt.lower().lstrip(".")

    def walk_objs(col):
        res = list(col.objects)
        for ch in col.children:
            res.extend(walk_objs(ch))
        return res

    building_objs = set(walk_objs(root_collection))
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in building_objs)

    warnings = []
    if fmt == "blend":
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    elif fmt in ("glb", "gltf"):
        bpy.ops.export_scene.gltf(
            filepath=str(target),
            use_selection=True,
            export_format="GLB" if fmt == "glb" else "GLTF_SEPARATE",
        )
        warnings.append(
            "GLB/glTF export bakes procedural bmesh geometry and loses editable BuildingSpec parameters and Blender shader node specifics; keep the .blend master authoritative."
        )
    elif fmt == "fbx":
        bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True)
        warnings.append(
            "FBX export converts meshes and object hierarchy but cannot preserve Blender procedural node networks or BuildingSpec locks; keep the .blend master authoritative."
        )
    else:
        raise ValueError(f"Unsupported export format: {fmt}. Supported: blend, glb, gltf, fbx.")

    return {
        "path": str(target),
        "format": fmt,
        "bytes": target.stat().st_size,
        "exported_objects": len(building_objs),
        "spec_id": spec.data["identity"]["id"] if spec else None,
        "warnings": warnings,
    }


def reuse_building_in_scene(blend_path, collection_name=None, location=(0, 0, 0), rotation_deg=0.0, link=False):
    """Append or link a saved Architecture Forge .blend building into the active Blender scene."""
    from math import radians
    source = Path(blend_path).resolve()
    if not source.is_file():
        raise ValueError(f"Building blend not found: {source}")

    with bpy.data.libraries.load(str(source), link=link) as (src, dst):
        if collection_name and collection_name in src.collections:
            dst.collections = [collection_name]
        else:
            # Append all top-level building collections
            dst.collections = [c for c in src.collections if c.startswith("Forge | ")]

    if not dst.collections:
        raise ValueError(f"No Architecture Forge collection found in {source.name}")

    scene = bpy.context.scene
    anchor = bpy.data.objects.new(f"Instance_{source.stem}", None)
    scene.collection.objects.link(anchor)
    anchor.location = location
    anchor.rotation_euler.z = radians(rotation_deg)

    linked_cols = []
    for col in dst.collections:
        if col is None:
            continue
        scene.collection.children.link(col)
        linked_cols.append(col.name)
        for obj in col.all_objects:
            if obj.parent is None:
                obj.parent = anchor
    return {"anchor": anchor.name, "collections": linked_cols, "source": str(source)}


class ArchitectureLibrary:
    """Indexed, versioned repository of reusable architectural buildings across productions."""

    def __init__(self, root_dir="build/architecture-library"):
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "library.json"
        if not self.index_path.is_file():
            self.index_path.write_text(json.dumps({"version": 1, "assets": {}}, indent=2) + "\n", encoding="utf-8")

    def _load(self):
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _save(self, db):
        self.index_path.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")

    def register(self, spec, blend_path, thumbnail_path=None, approval_status="draft", tags=()):
        """Store a building master version inside the library without overwriting other productions."""
        db = self._load()
        bid = spec.data["identity"]["id"]
        ver = spec.data["version"]
        entry_dir = self.root / bid / f"v{ver}"
        entry_dir.mkdir(parents=True, exist_ok=True)

        spec_target = spec.save(entry_dir / "building.json")
        blend_target = entry_dir / "building.blend"
        if Path(blend_path).resolve() != blend_target.resolve():
            shutil.copy2(blend_path, blend_target)

        thumb_target = None
        if thumbnail_path and Path(thumbnail_path).is_file():
            thumb_target = entry_dir / Path(thumbnail_path).name
            shutil.copy2(thumbnail_path, thumb_target)

        record = {
            "id": bid,
            "name": spec.data["identity"]["name"],
            "category": spec.data["identity"]["category"],
            "style_profile": spec.data["identity"]["style_profile"],
            "production": spec.data["identity"]["production"],
            "version": ver,
            "digest": spec.digest(),
            "approval_status": approval_status,
            "tags": sorted(set(tags) | {spec.data["identity"]["category"], spec.data["identity"]["style_profile"]}),
            "dependencies": spec.data["identity"].get("dependencies", []),
            "spec_path": str(spec_target),
            "blend_path": str(blend_target),
            "thumbnail_path": str(thumb_target) if thumb_target else None,
        }
        db["assets"][f"{bid}@v{ver}"] = record
        self._save(db)
        return record

    def search(self, category=None, style=None, tag=None, query=None):
        db = self._load()
        results = []
        for rec in db["assets"].values():
            if category and rec["category"] != category:
                continue
            if style and rec["style_profile"] != style:
                continue
            if tag and tag not in rec["tags"]:
                continue
            if query and query.lower() not in (rec["name"] + " " + rec["id"]).lower():
                continue
            results.append(rec)
        return results

    def fork_variant(self, master_key, new_id, new_production, overrides=None):
        """Create an independent production-specific variant from a shared master asset."""
        db = self._load()
        if master_key not in db["assets"]:
            raise ValueError(f"Master asset not found in library: {master_key}")
        master = db["assets"][master_key]
        master_spec = BuildingSpec.from_file(master["spec_path"])
        variant_overrides = {
            "identity": {
                "id": new_id,
                "name": f"{master_spec.data['identity']['name']} ({new_production})",
                "production": new_production,
                "dependencies": [master_key],
            }
        }
        variant_spec = master_spec.clone(variant_overrides)
        if overrides:
            variant_spec = variant_spec.clone(overrides)
        return variant_spec
