"""Terrain Asset Library, cross-production variant sharing, and multi-format exports."""
import json
from pathlib import Path
import shutil

import bpy

from terrain.landforms import save_heightmap
from terrain.spec import TerrainSpec


def export_terrain(terrain_collection, heightfield, hydro_res, roads_res, output_dir, name="terrain", formats=("blend", "glb", "heightmap", "metadata"), spec=None):
    """Export editable Blender terrain, baked GLB/FBX meshes, 16-bit PNG heightmap, and semantic JSON."""
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = {}

    objs = set(terrain_collection.all_objects)
    for o in bpy.context.scene.objects:
        o.select_set(o in objs)

    for fmt in formats:
        fmt_l = fmt.lower()
        if fmt_l == "blend":
            p = out / f"{name}.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True)
            results["blend"] = {"path": str(p), "bytes": p.stat().st_size, "warnings": []}
        elif fmt_l in ("glb", "gltf"):
            p = out / f"{name}.{fmt_l}"
            bpy.ops.export_scene.gltf(filepath=str(p), use_selection=True, export_format="GLB" if fmt_l == "glb" else "GLTF_SEPARATE")
            results[fmt_l] = {
                "path": str(p),
                "bytes": p.stat().st_size,
                "warnings": ["GLB/glTF bakes heightfield tiles and cannot preserve procedural TerrainSpec layers or erosion history."],
            }
        elif fmt_l == "fbx":
            p = out / f"{name}.fbx"
            bpy.ops.export_scene.fbx(filepath=str(p), use_selection=True)
            results["fbx"] = {
                "path": str(p),
                "bytes": p.stat().st_size,
                "warnings": ["FBX bakes geometry and cannot preserve TerrainSpec procedural masks or Blender splatmap shaders."],
            }
        elif fmt_l == "heightmap":
            p = out / f"{name}_heightmap.png"
            hm = save_heightmap(heightfield, p)
            results["heightmap"] = hm
        elif fmt_l == "metadata":
            p = out / f"{name}_metadata.json"
            payload = {
                "spec": spec.data if spec else None,
                "rivers": [{"id": r["id"], "width": r["width"], "points": r["points"]} for r in hydro_res.get("rivers", [])],
                "lakes": hydro_res.get("lakes", []),
                "road_network": roads_res.get("network", {}),
            }
            p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            results["metadata"] = {"path": str(p)}
    return results


class TerrainLibrary:
    """Indexed, versioned repository of reusable terrain environments and stamps across productions."""

    def __init__(self, root_dir="build/terrain-library"):
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "library.json"
        if not self.index_path.is_file():
            self.index_path.write_text(json.dumps({"version": 1, "environments": {}}, indent=2) + "\n", encoding="utf-8")

    def _load(self):
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _save(self, db):
        self.index_path.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")

    def register(self, spec, blend_path, heightmap_path=None, tags=()):
        db = self._load()
        tid = spec.data["identity"]["id"]
        ver = spec.data["version"]
        entry_dir = self.root / tid / f"v{ver}"
        entry_dir.mkdir(parents=True, exist_ok=True)

        spec_target = spec.save(entry_dir / "terrain.json")
        blend_target = entry_dir / "terrain.blend"
        if Path(blend_path).resolve() != blend_target.resolve():
            shutil.copy2(blend_path, blend_target)
        hm_target = None
        if heightmap_path and Path(heightmap_path).is_file():
            hm_target = entry_dir / Path(heightmap_path).name
            if Path(heightmap_path).resolve() != hm_target.resolve():
                shutil.copy2(heightmap_path, hm_target)

        rec = {
            "id": tid,
            "name": spec.data["identity"]["name"],
            "production": spec.data["identity"]["production"],
            "version": ver,
            "digest": spec.digest(),
            "biomes": spec.data["biomes"]["presets"],
            "tags": sorted(set(tags) | set(spec.data["biomes"]["presets"])),
            "spec_path": str(spec_target),
            "blend_path": str(blend_target),
            "heightmap_path": str(hm_target) if hm_target else None,
        }
        db["environments"][f"{tid}@v{ver}"] = rec
        self._save(db)
        return rec

    def search(self, biome=None, tag=None, query=None):
        db = self._load()
        res = []
        for rec in db["environments"].values():
            if biome and biome not in rec["biomes"]:
                continue
            if tag and tag not in rec["tags"]:
                continue
            if query and query.lower() not in (rec["name"] + " " + rec["id"]).lower():
                continue
            res.append(rec)
        return res

    def fork_variant(self, master_key, new_id, new_production, overrides=None):
        db = self._load()
        if master_key not in db["environments"]:
            raise ValueError(f"Terrain master not found: {master_key}")
        master = db["environments"][master_key]
        spec = TerrainSpec.from_file(master["spec_path"])
        variant = spec.clone({"identity": {"id": new_id, "production": new_production, "source_refs": [master_key]}})
        if overrides:
            variant = variant.clone(overrides)
        return variant
