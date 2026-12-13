"""Permanent Studio Asset Vault, Production Reference Library & Shared Asset Request Intelligence."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from time import time

from engine.spec import ROOT


VAULT_CATEGORIES = (
    "architecture",
    "modular_component",
    "terrain",
    "vegetation",
    "character",
    "character_accessory",
    "interior",
    "prop",
    "infrastructure",
    "material",
    "texture",
    "shader",
    "vfx",
    "animation_compatible",
)

REFERENCE_CATEGORIES = (
    "character",
    "building",
    "vegetation",
    "terrain_material",
    "prop",
    "interior",
    "lighting",
    "shader",
    "cinematic_render",
    "vfx",
)

DEFAULT_ACQUISITION_ORDER = (
    "approved_production",
    "existing_studio",
    "recombine_modular",
    "procedural",
    "community_acquire",
    "extract_components",
    "paid_generation",
)


def _file_sha256(path):
    p = Path(path)
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class ProductionReferenceLibrary:
    """Versioned reference library per production; ONLY explicitly approved assets shape visual standards."""

    def __init__(self, root_dir=None):
        self.root = Path(root_dir or (ROOT / "build" / "reference-library")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "references.sqlite"
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS refs ("
                    "production_id TEXT, ref_id TEXT, category TEXT, version INTEGER, "
                    "approved INTEGER, sha256 TEXT, path TEXT, preview_path TEXT, metadata_json TEXT, "
                    "created_ts REAL, PRIMARY KEY(production_id, ref_id, version))"
                )

    def add_reference(
        self,
        production_id,
        ref_id,
        category,
        *,
        asset_path=None,
        preview_path=None,
        approved=False,
        metadata=None,
    ):
        """Register a candidate or approved artistic reference (candidates remain non-authoritative until approved)."""
        cat = str(category).strip().lower()
        if cat not in REFERENCE_CATEGORIES:
            raise ValueError(f"Invalid reference category '{category}'. Expected: {REFERENCE_CATEGORIES}")
        digest = _file_sha256(asset_path) if asset_path else None
        if preview_path and not digest:
            digest = _file_sha256(preview_path)
        meta_json = json.dumps(metadata or {}, sort_keys=True)
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                row = conn.execute(
                    "SELECT COALESCE(MAX(version), 0) FROM refs WHERE production_id=? AND ref_id=?",
                    (production_id, ref_id),
                ).fetchone()
                ver = int(row[0]) + 1
                conn.execute(
                    "INSERT INTO refs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        production_id,
                        ref_id,
                        cat,
                        ver,
                        1 if approved else 0,
                        digest,
                        str(Path(asset_path).resolve()) if asset_path else None,
                        str(Path(preview_path).resolve()) if preview_path else None,
                        meta_json,
                        time(),
                    ),
                )
        return {"production_id": production_id, "ref_id": ref_id, "category": cat, "version": ver, "approved": bool(approved), "sha256": digest}

    def set_approval(self, production_id, ref_id, approved=True, *, version=None):
        """Explicitly approve or revoke a reference version."""
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                if version is None:
                    row = conn.execute(
                        "SELECT MAX(version) FROM refs WHERE production_id=? AND ref_id=?",
                        (production_id, ref_id),
                    ).fetchone()
                    if not row or row[0] is None:
                        raise ValueError(f"Reference '{ref_id}' not found for '{production_id}'")
                    version = int(row[0])
                conn.execute(
                    "UPDATE refs SET approved=? WHERE production_id=? AND ref_id=? AND version=?",
                    (1 if approved else 0, production_id, ref_id, int(version)),
                )
        return {"production_id": production_id, "ref_id": ref_id, "version": int(version), "approved": bool(approved)}

    def list_references(self, production_id, *, category=None, approved_only=True):
        """List references; defaults strictly to approved_only=True so unvetted drafts never pollute standards."""
        clauses = ["production_id=?"]
        params = [production_id]
        if category:
            clauses.append("category=?")
            params.append(str(category).lower())
        if approved_only:
            clauses.append("approved=1")
        q = f"SELECT ref_id, category, version, approved, sha256, path, preview_path, metadata_json FROM refs WHERE {' AND '.join(clauses)} ORDER BY ref_id, version DESC"
        with closing(sqlite3.connect(self.db_path)) as conn:
            rows = conn.execute(q, params).fetchall()
        return [
            {
                "ref_id": r[0],
                "category": r[1],
                "version": r[2],
                "approved": bool(r[3]),
                "sha256": r[4],
                "path": r[5],
                "preview_path": r[6],
                "metadata": json.loads(r[7] or "{}"),
            }
            for r in rows
        ]

    def calibrate_style_baseline(self, production_id):
        """Aggregate palette, shader, material, and scale statistics exclusively from approved references."""
        approved = self.list_references(production_id, approved_only=True)
        previews = [r["preview_path"] for r in approved if r.get("preview_path") and Path(r["preview_path"]).is_file()]
        from studio.visual_dna import analyze_reference_images

        img_stats = analyze_reference_images(previews) if previews else {"images_analyzed": 0, "accent_colors": []}
        shader_models = [r["metadata"].get("shading_model") for r in approved if r["metadata"].get("shading_model")]
        categories_covered = sorted({r["category"] for r in approved})
        return {
            "production_id": production_id,
            "approved_count": len(approved),
            "categories_covered": categories_covered,
            "shader_models": sorted(set(shader_models)),
            "visual_baseline": img_stats,
        }


class StudioAssetVault:
    """Centralized, SHA-256 deduplicated, non-destructive Studio Asset Vault across all Forge systems."""

    def __init__(self, root_dir=None):
        self.root = Path(root_dir or (ROOT / "build" / "asset-vault")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "vault.json"
        if not self.index_path.is_file():
            self._save({"version": 1, "assets": {}, "sha256_map": {}})

    def _load(self):
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _save(self, db):
        tmp = self.index_path.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.index_path)

    def register_asset(
        self,
        asset_id,
        category,
        source_path=None,
        *,
        tags=(),
        license_info=None,
        source_url="",
        creator="",
        acquisition_cost=0.0,
        dimensions=None,
        connection_points=None,
        materials=(),
        procedural_capabilities=(),
        compatibility_scores=None,
        metadata=None,
        approved_productions=(),
        copy_source=False,
    ):
        """Register or update an asset record while preserving original source bytes and full provenance."""
        cat = str(category).strip().lower()
        if cat not in VAULT_CATEGORIES:
            raise ValueError(f"Unsupported vault category '{category}'. Expected: {VAULT_CATEGORIES}")
        db = self._load()

        src_resolved = Path(source_path).resolve() if source_path else None
        digest = _file_sha256(src_resolved) if src_resolved and src_resolved.is_file() else None
        if digest and digest in db["sha256_map"] and db["sha256_map"][digest] != asset_id:
            # Return existing deduplicated ID while updating production pins & tags cleanly
            existing_id = db["sha256_map"][digest]
            rec = db["assets"][existing_id]
            rec["tags"] = sorted(set(rec.get("tags", [])) | set(tags))
            for pid in approved_productions:
                rec["production_pins"].setdefault(pid, {"pinned_variant": "source", "approved": True})
            rec["modification_history"].append({"ts": round(time(), 2), "event": f"dedup_alias:{asset_id}"})
            self._save(db)
            return deepcopy(rec)

        stored_source = str(src_resolved) if src_resolved else None
        if copy_source and src_resolved and src_resolved.is_file():
            dest = self.root / "originals" / cat / f"{asset_id}_{src_resolved.name}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.resolve() != src_resolved:
                shutil.copy2(src_resolved, dest)
            stored_source = str(dest)

        prev = db["assets"].get(asset_id, {})
        ver = int(prev.get("version", 0)) + 1
        rec = {
            "asset_id": asset_id,
            "version": ver,
            "category": cat,
            "sha256": digest,
            "source_file": stored_source,
            "harmonized_versions": prev.get("harmonized_versions", {}),
            "source_url": source_url or prev.get("source_url", ""),
            "creator": creator or prev.get("creator", ""),
            "license": license_info or prev.get("license", {"spdx": "project-licensed", "commercial_ok": True, "attribution_required": True}),
            "acquisition_cost": float(acquisition_cost),
            "tags": sorted(set(prev.get("tags", [])) | {t.lower() for t in tags}),
            "compatibility_scores": compatibility_scores or prev.get("compatibility_scores", {}),
            "material_assignments": list(materials or prev.get("material_assignments", ())),
            "dimensions": list(dimensions or prev.get("dimensions", ())),
            "connection_points": dict(connection_points or prev.get("connection_points", {})),
            "procedural_capabilities": list(procedural_capabilities or prev.get("procedural_capabilities", ())),
            "production_pins": prev.get("production_pins", {}),
            "validation_results": prev.get("validation_results", {}),
            "preview_renders": prev.get("preview_renders", {}),
            "metadata": dict(metadata or prev.get("metadata", {})),
            "import_history": prev.get("import_history", [{"ts": round(time(), 2), "source": stored_source}]),
            "modification_history": prev.get("modification_history", []) + [{"ts": round(time(), 2), "event": f"registered_v{ver}"}],
        }
        for pid in approved_productions:
            rec["production_pins"][pid] = {"pinned_variant": f"v{ver}", "approved": True}

        db["assets"][asset_id] = rec
        if digest:
            db["sha256_map"][digest] = asset_id
        self._save(db)
        return deepcopy(rec)

    def register_harmonized_derivative(
        self,
        asset_id,
        production_id,
        dna_digest,
        derivative_path,
        *,
        pin_version=True,
        validation_report=None,
        preview_render=None,
    ):
        """Attach a non-destructive, Visual-DNA-pinned derivative without altering the original asset or sibling productions."""
        db = self._load()
        if asset_id not in db["assets"]:
            raise ValueError(f"Asset '{asset_id}' not found in vault")
        rec = db["assets"][asset_id]
        key = f"{production_id}:{dna_digest[:12]}"
        rec["harmonized_versions"][key] = {
            "production_id": production_id,
            "dna_digest": dna_digest,
            "path": str(Path(derivative_path).resolve()),
            "sha256": _file_sha256(derivative_path),
            "ts": round(time(), 2),
        }
        if pin_version:
            rec["production_pins"][production_id] = {
                "pinned_variant": key,
                "approved": bool(validation_report.get("passed", True)) if validation_report else True,
            }
        if validation_report is not None:
            rec["validation_results"][key] = validation_report
        if preview_render is not None:
            rec["preview_renders"][key] = str(preview_render)
        rec["modification_history"].append({"ts": round(time(), 2), "event": f"harmonized:{key}"})
        self._save(db)
        return deepcopy(rec["harmonized_versions"][key])

    def get(self, asset_id):
        return deepcopy(self._load()["assets"].get(asset_id))

    def search(self, *, category=None, tags=(), production_id=None, approved_only=False, query=""):
        """Search assets across categories, tags, production pins, and semantic keywords."""
        db = self._load()
        q_low = (query or "").strip().lower()
        want_tags = {t.lower() for t in (tags or ())}
        results = []
        for rec in db["assets"].values():
            if category and rec["category"] != str(category).lower():
                continue
            if want_tags and not (want_tags & set(rec.get("tags", []))):
                continue
            if production_id and approved_only:
                pin = rec.get("production_pins", {}).get(production_id)
                if not pin or not pin.get("approved"):
                    continue
            hay = f"{rec['asset_id']} {' '.join(rec.get('tags', []))} {json.dumps(rec.get('metadata', {}))}".lower()
            if q_low and q_low not in hay:
                continue
            results.append(deepcopy(rec))
        results.sort(key=lambda r: (-len(set(r.get("tags", [])) & want_tags), r["asset_id"]))
        return results

    def sync_project_assets(self, asset_roots=None):
        """Ingest existing studio packs & Forge libraries non-destructively into the unified Studio Vault."""
        from terrain.assets import discover_terrain_assets

        idx = discover_terrain_assets(asset_roots=asset_roots)
        added = 0
        cat_map = {
            "trees": "vegetation",
            "bushes": "vegetation",
            "flowers": "vegetation",
            "grass": "vegetation",
            "petals": "vegetation",
            "foliage": "vegetation",
            "crops": "vegetation",
            "rocks": "terrain",
            "pebbles": "terrain",
            "floors": "modular_component",
            "bridges": "infrastructure",
            "stairs": "modular_component",
            "walls": "modular_component",
            "roofs": "modular_component",
            "architecture": "architecture",
            "props": "prop",
            "characters": "character",
            "materials": "material",
        }
        db = self._load()
        for src_cat, paths in idx.get("models", {}).items():
            v_cat = cat_map.get(src_cat, "prop")
            for p_str in paths:
                p = Path(p_str)
                aid = f"{src_cat}_{p.stem}".lower()
                if aid not in db["assets"]:
                    self.register_asset(
                        aid,
                        v_cat,
                        p,
                        tags=(src_cat, p.parent.name.lower(), p.stem.lower()),
                        creator=p.parts[-3] if len(p.parts) >= 3 else "project_pack",
                    )
                    added += 1
        return {"indexed_models": added, "total_vault_assets": len(self._load()["assets"])}


def request_asset(
    spec,
    *,
    vault=None,
    visual_dna=None,
    acquisition_engine=None,
    hierarchy=None,
):
    """Shared asset-request broker implementing the 7-tier procedural-first acquisition hierarchy."""
    v = vault or StudioAssetVault()
    order = tuple(hierarchy or DEFAULT_ACQUISITION_ORDER)
    prod_id = (visual_dna.production_id if visual_dna else None) or spec.get("production_id", "generic")
    category = str(spec.get("category", "prop")).lower()
    query = str(spec.get("query") or spec.get("archetype") or "")
    tags = tuple(spec.get("tags", ()))
    allow_paid = bool(spec.get("allow_paid_generation", False))

    trace = []
    for step in order:
        if step == "approved_production":
            hits = v.search(category=category, tags=tags, production_id=prod_id, approved_only=True, query=query)
            if hits:
                trace.append({"step": step, "hit": hits[0]["asset_id"]})
                return {"resolution": step, "asset": hits[0], "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "existing_studio":
            hits = v.search(category=category, tags=tags, query=query)
            if hits:
                trace.append({"step": step, "hit": hits[0]["asset_id"]})
                return {"resolution": step, "asset": hits[0], "requires_harmonization": True, "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "recombine_modular":
            mods = v.search(category="modular_component", tags=tags, query=query)
            if mods or spec.get("modular_fallback_ok", True) and category in ("architecture", "building", "furniture"):
                trace.append({"step": step, "hit": f"modular_pool:{len(mods)}"})
                if len(mods) >= 2:
                    return {"resolution": step, "components": mods[:16], "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "procedural":
            proc_cats = {"architecture", "terrain", "vegetation", "interior", "material", "texture", "prop", "modular_component", "infrastructure"}
            if category in proc_cats and not spec.get("disable_procedural"):
                trace.append({"step": step, "hit": f"atelier_procedural:{category}"})
                return {"resolution": step, "generator": f"procedural_{category}", "spec": deepcopy(spec), "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "community_acquire" and acquisition_engine is not None:
            cand = acquisition_engine.find_best_candidate(spec, visual_dna=visual_dna)
            if cand and cand.get("classification") in ("Approved", "Minor harmonization required", "Major harmonization required"):
                trace.append({"step": step, "hit": cand.get("title") or cand.get("id")})
                return {"resolution": step, "candidate": cand, "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "extract_components":
            ext_pool = v.search(category="architecture", query=query)
            if ext_pool:
                trace.append({"step": step, "hit": ext_pool[0]["asset_id"]})
                return {"resolution": step, "source_asset": ext_pool[0], "credits_spent": 0.0, "trace": trace}
            trace.append({"step": step, "hit": None})

        elif step == "paid_generation":
            trace.append({"step": step, "hit": "authorization_required" if not allow_paid else "ready_for_authorized_generation"})
            return {
                "resolution": "paid_generation_pending_auth" if not allow_paid else "paid_generation_authorized",
                "authorization_required": not allow_paid,
                "estimated_credits": spec.get("estimated_credits", 20),
                "credits_spent": 0.0,
                "trace": trace,
            }

    return {"resolution": "unresolved", "credits_spent": 0.0, "trace": trace}
