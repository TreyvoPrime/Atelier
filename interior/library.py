"""Interior Asset Library, cross-production sharing, variant forking, and multi-format export."""
import json
from math import radians
from pathlib import Path
import shutil

import bpy

from interior.spec import InteriorSpec, iter_collection_objects


def export_interior(root_collection, output_dir, spec, *, spatial_contract=None, acoustic_contract=None, nav_contract=None, formats=("blend", "glb")):
    """Export master .blend interior, exchange meshes, and versioned contracts with transparent loss warnings."""
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    iid = spec.data["identity"]["id"]

    all_objs = set(iter_collection_objects(root_collection))
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in all_objs)

    results = {}
    for fmt in formats:
        fmt_low = fmt.lower().lstrip(".")
        target = out / f"{iid}.{fmt_low}"
        warnings = []
        if fmt_low == "blend":
            bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
        elif fmt_low in ("glb", "gltf"):
            bpy.ops.export_scene.gltf(
                filepath=str(target),
                use_selection=True,
                export_format="GLB" if fmt_low == "glb" else "GLTF_SEPARATE",
            )
            warnings.append("GLB/glTF export bakes procedural bmesh geometry and loses editable InteriorSpec constraints and Blender shader graphs; keep .blend authoritative.")
        elif fmt_low == "fbx":
            bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True)
            warnings.append("FBX export preserves object hierarchy and transforms but cannot store SpatialGraph locks or Blender shader node trees.")
        else:
            raise ValueError(f"Unsupported export format: {fmt}")
        results[fmt_low] = {"path": str(target), "bytes": target.stat().st_size, "objects": len(all_objs), "warnings": warnings}

    # Always serialize contracts beside exports so external systems receive complete semantic data
    for cname, payload in (
        ("spatial_contract", spatial_contract),
        ("acoustic_contract", acoustic_contract),
        ("navigation_contract", nav_contract),
    ):
        if payload is not None:
            cp = out / f"{iid}_{cname}.json"
            cp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            results[cname] = {"path": str(cp), "bytes": cp.stat().st_size}

    spec_path = out / f"{iid}_spec.json"
    spec_path.write_text(spec.to_json() + "\n", encoding="utf-8")
    results["spec"] = {"path": str(spec_path)}
    return results


def reuse_interior_in_scene(blend_path, collection_name=None, location=(0.0, 0.0, 0.0), rotation_deg=0.0, link=False):
    """Append or link an approved Interior Forge .blend room/building collection into a new Blender scene cleanly."""
    source = Path(blend_path).resolve()
    if not source.is_file():
        raise ValueError(f"Saved interior blend not found: {source}")

    with bpy.data.libraries.load(str(source), link=link) as (src, dst):
        if collection_name and collection_name in src.collections:
            dst.collections = [collection_name]
        else:
            dst.collections = [c for c in src.collections if c.startswith("Interior | ") and c.count("|") == 1]
    if not dst.collections:
        raise ValueError(f"No top-level Interior Forge collection found in {source.name}")

    scene = bpy.context.scene
    anchor = bpy.data.objects.new(f"InteriorInstance_{source.stem}", None)
    scene.collection.objects.link(anchor)
    anchor.location = location
    anchor.rotation_euler.z = radians(rotation_deg)

    linked_cols = []
    imported_objs = []
    for col in dst.collections:
        if col is None:
            continue
        scene.collection.children.link(col)
        linked_cols.append(col.name)
        for obj in iter_collection_objects(col):
            if obj.parent is None:
                obj.parent = anchor
            imported_objs.append(obj.name)
    return {
        "anchor": anchor.name,
        "collections": linked_cols,
        "imported_objects": len(imported_objs),
        "source": str(source),
    }


class InteriorLibrary:
    """Indexed repository for reusable rooms, furniture layouts, and cross-production variants."""

    def __init__(self, root_dir="build/interior-library"):
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "library.json"
        if not self.index_path.is_file():
            self.index_path.write_text(json.dumps({"version": 1, "interiors": {}}, indent=2) + "\n", encoding="utf-8")

    def _read_index(self):
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _write_index(self, data):
        self.index_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def register(self, spec, blend_path, *, tags=(), approved=True):
        idx = self._read_index()
        iid = spec.data["identity"]["id"]
        ver = len([k for k in idx["interiors"] if k.startswith(f"{iid}@")]) + 1
        key = f"{iid}@v{ver}"
        dest = self.root / iid / f"v{ver}"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(blend_path, dest / Path(blend_path).name)
        (dest / "spec.json").write_text(spec.to_json() + "\n", encoding="utf-8")
        record = {
            "key": key,
            "id": iid,
            "version": ver,
            "name": spec.data["identity"]["name"],
            "category": spec.data["identity"]["category"],
            "style_profile": spec.data["identity"]["style_profile"],
            "production": spec.data["identity"]["production"],
            "tags": list(tags),
            "approved": bool(approved),
            "blend": str(dest / Path(blend_path).name),
            "spec_file": str(dest / "spec.json"),
        }
        idx["interiors"][key] = record
        self._write_index(idx)
        return record

    def search(self, *, category=None, style=None, tag=None):
        idx = self._read_index()
        res = []
        for rec in idx["interiors"].values():
            if category and rec["category"] != category:
                continue
            if style and rec["style_profile"] != style:
                continue
            if tag and tag not in rec["tags"]:
                continue
            res.append(rec)
        return res

    def fork_variant(self, master_key, new_id, new_production, *, overrides=None):
        """Fork an isolated production variant without altering the registered master interior."""
        idx = self._read_index()
        if master_key not in idx["interiors"]:
            raise ValueError(f"Master interior '{master_key}' not found in library")
        master = InteriorSpec.from_json(Path(idx["interiors"][master_key]["spec_file"]).read_text(encoding="utf-8"))
        forked = master.clone({"identity": {"id": new_id, "production": new_production}})
        if overrides:
            forked = forked.clone(overrides)
        return forked
