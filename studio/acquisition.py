"""Intelligent External Asset Acquisition, Extensible Providers, 12-Factor Compatibility Scoring & Credit Budget Manager."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from time import time
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np
from PIL import Image

from engine.spec import ROOT
from studio.vault import StudioAssetVault
from studio.visual_dna import analyze_reference_images, resolve_visual_dna


SCORE_CLASSIFICATIONS = (
    "Approved",
    "Minor harmonization required",
    "Major harmonization required",
    "Suitable only as a reference",
    "Suitable only for component extraction",
    "Rejected",
)

LOW_VALUE_PAID_CATEGORIES = {
    "basic_wall",
    "wall",
    "simple_roof",
    "roof",
    "window",
    "basic_terrain",
    "terrain",
    "ordinary_rock",
    "rock",
    "simple_furniture",
    "crate",
    "barrel",
    "fence",
    "vegetation_recolor",
}

DEFAULT_SCORE_WEIGHTS = {
    "artistic_compatibility": 0.14,
    "geometry_silhouette": 0.10,
    "texture_compatibility": 0.08,
    "material_compatibility": 0.08,
    "historical_relevance": 0.12,
    "environmental_suitability": 0.08,
    "technical_quality": 0.08,
    "modularity": 0.12,
    "reusability": 0.08,
    "procedural_potential": 0.06,
    "adaptation_requirements": 0.03,
    "rendering_performance": 0.03,
}

APPROVED_SPDX_LICENSES = {
    "cc0",
    "cc-by",
    "cc-by-4.0",
    "mit",
    "apache-2.0",
    "royalty-free",
    "meshy-pro-commercial",
    "quaternius-cc0",
    "project-licensed",
}


def inspect_meshy_capabilities():
    """Truthfully report what official Meshy integration supports vs manual community acquisition."""
    return {
        "official_mcp_tools": [
            "get_account",
            "get_balance",
            "list_tasks",
            "get_task",
            "download_model",
            "text_to_3d_preview",
            "text_to_3d_refine",
            "image_to_3d",
            "texture_model",
            "remesh_model",
            "resize_model",
            "rig_model",
            "animate_model",
        ],
        "community_public_search_api_available": False,
        "community_strategy": (
            "Official Meshy API/MCP lists and downloads account-owned tasks only. Public Meshy community search "
            "pages (e.g. https://www.meshy.ai/search/...) are routed through CommunityManualQueueProvider with "
            "explicit license verification, preview scoring, and watched download auto-ingestion — never bypassing TOS."
        ),
    }


def _evaluate_thumbnail_against_dna(thumbnail_path, visual_dna):
    """Score a candidate thumbnail's visual smoothness and color coherence against Visual DNA."""
    if not thumbnail_path or not Path(thumbnail_path).is_file():
        return None
    stats = analyze_reference_images([thumbnail_path])
    if not stats.get("images_analyzed"):
        return None
    dna_smooth = float(visual_dna.data["texture_characteristics"].get("painterly_smoothing", 0.45))
    edge_diff = abs(stats.get("inferred_smoothness", 0.5) - dna_smooth)
    # Also check extreme neon/desaturation clashes softly
    sat = float(stats.get("mean_saturation", 0.4))
    sat_penalty = 0.0
    if visual_dna.style in ("cinematic_anime", "stylized_fantasy") and sat > 0.78:
        sat_penalty = 0.18
    return max(0.15, min(1.0, 0.92 - edge_diff * 0.65 - sat_penalty))


def score_asset_candidate(
    candidate,
    visual_dna=None,
    *,
    reference_baseline=None,
    weights=None,
    require_commercial_license=True,
    allow_extractable_assembly=True,
):
    """Evaluate a candidate asset across licensing + 12 technical/artistic/modularity criteria."""
    dna = resolve_visual_dna(visual_dna)
    w = dict(DEFAULT_SCORE_WEIGHTS)
    if weights:
        w.update(weights)
    w_sum = max(1e-6, sum(w.values()))
    w = {k: v / w_sum for k, v in w.items()}

    # Mandatory Independent Licensing & Authorization Gate
    lic = candidate.get("license") or {}
    spdx = str(lic.get("spdx", "")).strip().lower()
    authorized = bool(lic.get("authorized", True))
    commercial_ok = bool(lic.get("commercial_ok", spdx in APPROVED_SPDX_LICENSES))
    license_passed = authorized and (bool(spdx) or bool(lic)) and (not require_commercial_license or commercial_ok)

    title = str(candidate.get("title") or candidate.get("name") or "").lower()
    tags = {str(t).lower() for t in candidate.get("tags", ())}
    text_blob = f"{title} {' '.join(tags)} {candidate.get('description', '')}".lower()

    era_cfg = dna.data.get("historical_culture", {})
    forbidden = {str(k).lower() for k in era_cfg.get("forbidden_keywords", ())}
    anachronisms = [fk for fk in forbidden if fk in text_blob]

    scores = {}
    # 1. Artistic compatibility (visual thumbnail + style hints)
    thumb_score = _evaluate_thumbnail_against_dna(candidate.get("thumbnail_path"), dna)
    cand_style = str(candidate.get("style", "")).lower()
    style_hint = 0.85 if (cand_style and cand_style in dna.style) else (0.72 if "stylized" in text_blob or "anime" in text_blob else 0.58)
    if "photoreal" in text_blob and dna.realism_degree < 0.5:
        style_hint -= 0.25
    scores["artistic_compatibility"] = round(thumb_score if thumb_score is not None else max(0.1, min(1.0, style_hint)), 3)

    # 2. Geometry & silhouette compatibility
    polys = int(candidate.get("poly_count", 4000) or 4000)
    max_polys = int(dna.data["geometry_complexity"].get("target_max_tris_prop", 12000))
    if polys <= max_polys:
        g_score = 0.88
    elif polys <= max_polys * 2.5:
        g_score = 0.65
    else:
        g_score = 0.28
    scores["geometry_silhouette"] = round(g_score, 3)

    # 3 & 4. Texture & Material compatibility
    has_pbr = bool(candidate.get("has_pbr_maps", True))
    scores["texture_compatibility"] = 0.84 if has_pbr else 0.56
    scores["material_compatibility"] = 0.82 if candidate.get("multi_material", True) else 0.60

    # 5. Historical relevance
    eras = [str(e).lower().replace("_", " ") for e in era_cfg.get("eras", ())]
    if anachronisms:
        hist_score = 0.05
    elif any(k in text_blob for k in ("medieval", "village", "castle", "tavern", "timber", "cobalt", "cobble", "knight", "manor")):
        hist_score = 0.90 if any("medieval" in e or "renaissance" in e for e in eras) else 0.62
    else:
        hist_score = 0.68
    scores["historical_relevance"] = round(hist_score, 3)

    # 6. Environmental suitability
    scores["environmental_suitability"] = round(float(candidate.get("environmental_fit", 0.78)), 3)

    # 7. Technical quality
    fmts = {f.lower().lstrip(".") for f in candidate.get("formats", ("glb",))}
    tech = 0.88 if fmts & {"glb", "gltf", "fbx", "blend"} else 0.45
    if candidate.get("has_uvs", True) is False:
        tech -= 0.15
    scores["technical_quality"] = round(max(0.1, tech), 3)

    # 8, 9, 10. Modularity, Reusability, Procedural potential
    is_modular = bool(candidate.get("is_modular")) or any(
        k in text_blob for k in ("modular", "kit", "pack", "wall", "roof", "window", "door", "pillar", "beam", "arch", "tile", "plank", "foliage")
    )
    is_complete_bld = any(k in text_blob for k in ("complete house", "entire castle", "full building", "mansion", "keep", "house")) and not is_modular
    scores["modularity"] = 0.94 if is_modular else (0.38 if is_complete_bld else 0.65)
    scores["reusability"] = 0.90 if is_modular else (0.45 if candidate.get("unique_hero") else 0.74)
    scores["procedural_potential"] = 0.92 if is_modular else 0.52

    # 11 & 12. Adaptation requirements & rendering performance
    scores["adaptation_requirements"] = 0.82 if scores["artistic_compatibility"] >= 0.72 else 0.54
    scores["rendering_performance"] = 0.90 if polys <= max_polys else (0.65 if polys <= max_polys * 3 else 0.25)

    # Reference baseline adjustment if calibrated refs exist
    if reference_baseline and reference_baseline.get("approved_count", 0) > 0:
        scores["artistic_compatibility"] = round(min(1.0, scores["artistic_compatibility"] * 0.9 + 0.08), 3)

    weighted_score = round(sum(scores[k] * w[k] for k in w), 4)

    # Classification decision logic
    reasons = []
    if not license_passed:
        reasons.append("Missing commercial/authorized license")
        classification = "Rejected"
    elif anachronisms:
        reasons.append(f"Historical anachronism detected: {anachronisms}")
        classification = "Rejected"
    elif weighted_score < 0.44 or scores["geometry_silhouette"] < 0.30 and dna.realism_degree < 0.35:
        reasons.append("Incompatible aesthetic/geometry density for Visual DNA")
        classification = "Rejected"
    elif is_complete_bld and allow_extractable_assembly and candidate.get("extractable_parts", True) and scores["modularity"] < 0.50:
        reasons.append("Complete structure contains reusable architectural sub-parts")
        classification = "Suitable only for component extraction" if weighted_score >= 0.58 else "Suitable only as a reference"
    elif candidate.get("reference_only") or (scores["technical_quality"] < 0.55 and scores["artistic_compatibility"] >= 0.68):
        classification = "Suitable only as a reference"
    elif weighted_score >= 0.80 and scores["artistic_compatibility"] >= 0.78 and scores["material_compatibility"] >= 0.72:
        classification = "Approved"
    elif weighted_score >= 0.64:
        classification = "Minor harmonization required"
    else:
        classification = "Major harmonization required"

    return {
        "overall_score": weighted_score,
        "classification": classification,
        "license_ok": license_passed,
        "criteria": scores,
        "anachronisms": anachronisms,
        "reasons": reasons,
    }


def calibrate_scorer_against_references(approved_samples, rejected_samples, visual_dna):
    """Verify scorer separates approved references cleanly from rejected anachronisms/photoreal rejects."""
    dna = resolve_visual_dna(visual_dna)
    app_scores = [score_asset_candidate(s, dna) for s in approved_samples]
    rej_scores = [score_asset_candidate(s, dna) for s in rejected_samples]
    min_app = min((r["overall_score"] for r in app_scores), default=0.0)
    max_rej = max((r["overall_score"] for r in rej_scores), default=0.0)
    return {
        "min_approved_score": min_app,
        "max_rejected_score": max_rej,
        "separated_cleanly": min_app > max_rej and all(r["classification"] != "Approved" for r in rej_scores),
        "approved_classes": [r["classification"] for r in app_scores],
        "rejected_classes": [r["classification"] for r in rej_scores],
    }


class AssetProvider:
    """Base interface for extensible asset discovery providers."""

    provider_id = "base"

    def search(self, query_spec, *, visual_dna=None):
        raise NotImplementedError


class LocalPackProvider(AssetProvider):
    """Searches approved studio packs & Vault items at zero external credit cost."""

    provider_id = "local_pack"

    def __init__(self, vault=None):
        self.vault = vault or StudioAssetVault()
        if not self.vault.search():
            self.vault.sync_project_assets()

    def search(self, query_spec, *, visual_dna=None):
        hits = self.vault.search(
            category=query_spec.get("category"),
            tags=tuple(query_spec.get("tags", ())),
            query=str(query_spec.get("query") or ""),
        )
        out = []
        for h in hits[:20]:
            out.append({
                "id": h["asset_id"],
                "provider": self.provider_id,
                "title": h["asset_id"],
                "tags": h.get("tags", []),
                "style": "stylized",
                "is_modular": h["category"] == "modular_component",
                "formats": [Path(h["source_file"]).suffix.lstrip(".")] if h.get("source_file") else ["blend"],
                "license": h.get("license", {"spdx": "quaternius-cc0", "commercial_ok": True, "authorized": True}),
                "source_file": h.get("source_file"),
                "acquisition_cost": 0.0,
            })
        return out


class MeshyAccountProvider(AssetProvider):
    """Reads user-owned Meshy API account task caches (never scrapes community or spends credits)."""

    provider_id = "meshy_account"

    def __init__(self, tasks_cache=()):
        self.tasks = list(tasks_cache)

    def load_tasks_json(self, json_path):
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        self.tasks = data.get("tasks", data if isinstance(data, list) else [])

    def search(self, query_spec, *, visual_dna=None):
        q = str(query_spec.get("query") or "").lower()
        out = []
        for t in self.tasks:
            blob = json.dumps(t).lower()
            if q and q not in blob:
                continue
            out.append({
                "id": t.get("task_id", ""),
                "provider": self.provider_id,
                "title": t.get("prompt") or t.get("task_id", ""),
                "tags": [t.get("task_type", ""), t.get("animation_type", "")],
                "formats": t.get("formats", ["glb"]),
                "thumbnail_url": t.get("thumbnail_url"),
                "preview_glb_url": t.get("preview_glb_url"),
                "license": {"spdx": "meshy-pro-commercial", "commercial_ok": True, "authorized": True},
                "acquisition_cost": 0.0,  # Already paid/generated task reuse
            })
        return out


class CommunityManualQueueProvider(AssetProvider):
    """Intelligent discovery & manual acquisition queue for external community libraries (e.g. Meshy Web)."""

    provider_id = "community_queue"

    def __init__(self, root_dir=None, watch_dir=None):
        self.root = Path(root_dir or (ROOT / "build" / "asset-acquisition")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.watch_dir = Path(watch_dir or (self.root / "downloads")).resolve()
        self.watch_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "queue.sqlite"
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS queue ("
                    "candidate_id TEXT PRIMARY KEY, source_url TEXT, title TEXT, status TEXT, "
                    "classification TEXT, score REAL, meta_json TEXT, imported_path TEXT, created_ts REAL)"
                )

    @staticmethod
    def build_search_url(query, *, provider="meshy", kind="model"):
        """Construct clean external browse links for curated operator download (no unapproved scraping)."""
        from urllib.parse import quote
        q = quote(str(query or "").strip())
        if provider == "meshy":
            return f"https://www.meshy.ai/search/{q}?kind={kind}"
        return f"https://www.meshy.ai/search/{q}?kind={kind}"

    def parse_search_url(self, url):
        parsed = urlparse(url)
        parts = [unquote(s) for s in parsed.path.split("/") if s]
        qs = parse_qs(parsed.query)
        return {
            "host": parsed.netloc,
            "query": parts[-1] if parts else "",
            "kind": qs.get("kind", ["model"])[0],
            "url": url,
        }

    def enqueue_candidate(self, candidate, *, visual_dna=None, vault=None):
        """Evaluate & queue an authorized community asset candidate awaiting download or already downloaded."""
        eval_res = score_asset_candidate(candidate, visual_dna=visual_dna)
        cid = str(candidate.get("id") or hashlib.sha256(str(candidate.get("source_url") or candidate.get("title")).encode("utf-8")).hexdigest()[:12])
        status = "rejected" if eval_res["classification"] == "Rejected" else "queued_for_manual_download"
        payload = {**candidate, "evaluation": eval_res}
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO queue VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        cid,
                        candidate.get("source_url", ""),
                        candidate.get("title", cid),
                        status,
                        eval_res["classification"],
                        eval_res["overall_score"],
                        json.dumps(payload),
                        candidate.get("local_file"),
                        time(),
                    ),
                )
        return {"candidate_id": cid, "status": status, "evaluation": eval_res}

    def list_queue(self, status=None):
        with closing(sqlite3.connect(self.db_path)) as conn:
            if status:
                rows = conn.execute("SELECT candidate_id, source_url, title, status, classification, score, imported_path, meta_json FROM queue WHERE status=? ORDER BY score DESC", (status,)).fetchall()
            else:
                rows = conn.execute("SELECT candidate_id, source_url, title, status, classification, score, imported_path, meta_json FROM queue ORDER BY score DESC").fetchall()
        return [
            {
                "candidate_id": r[0],
                "source_url": r[1],
                "title": r[2],
                "status": r[3],
                "classification": r[4],
                "score": r[5],
                "imported_path": r[6],
                "meta": json.loads(r[7] or "{}"),
            }
            for r in rows
        ]

    def ingest_downloaded_file(self, candidate_id, file_path, *, vault=None, visual_dna=None):
        """Verify, register in StudioAssetVault, and optionally harmonize an operator-downloaded file."""
        p = Path(file_path).resolve()
        if not p.is_file():
            raise ValueError(f"Downloaded asset missing: {file_path}")
        with closing(sqlite3.connect(self.db_path)) as conn:
            row = conn.execute("SELECT title, source_url, meta_json, classification FROM queue WHERE candidate_id=?", (candidate_id,)).fetchone()
        if not row:
            raise ValueError(f"Queued candidate '{candidate_id}' not found")
        title, src_url, meta_json, cls_name = row
        if cls_name == "Rejected":
            raise ValueError(f"Cannot ingest rejected candidate '{candidate_id}'")
        meta = json.loads(meta_json or "{}")
        v = vault or StudioAssetVault()
        v_rec = v.register_asset(
            f"comm_{candidate_id}_{p.stem}".lower(),
            meta.get("category", "prop"),
            p,
            tags=tuple(meta.get("tags", ())) + ("community",),
            license_info=meta.get("license"),
            source_url=src_url,
            creator=meta.get("creator", "community_creator"),
            compatibility_scores=meta.get("evaluation", {}),
            copy_source=True,
        )
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute("UPDATE queue SET status='imported', imported_path=? WHERE candidate_id=?", (str(p), candidate_id))
        return {"candidate_id": candidate_id, "vault_asset": v_rec}

    def search(self, query_spec, *, visual_dna=None):
        q = str(query_spec.get("query") or "").lower()
        return [
            {**item["meta"], "id": item["candidate_id"], "status": item["status"], "provider": self.provider_id}
            for item in self.list_queue()
            if not q or q in item["title"].lower() or q in json.dumps(item["meta"]).lower()
        ]


class AcquisitionEngine:
    """Unified multi-provider candidate discovery, ranking, and acquisition broker."""

    def __init__(self, providers=()):
        self.providers = list(providers)

    def find_candidates(self, query_spec, *, visual_dna=None, reference_baseline=None):
        dna = resolve_visual_dna(visual_dna)
        ranked = []
        for prov in self.providers:
            for cand in prov.search(query_spec, visual_dna=dna):
                ev = score_asset_candidate(cand, dna, reference_baseline=reference_baseline)
                ranked.append({**cand, **ev})
        ranked.sort(key=lambda r: (r["classification"] != "Rejected", r["overall_score"]), reverse=True)
        return ranked

    def find_best_candidate(self, query_spec, *, visual_dna=None, reference_baseline=None):
        ranked = self.find_candidates(query_spec, visual_dna=visual_dna, reference_baseline=reference_baseline)
        return ranked[0] if ranked else None


class GenerationBudgetManager:
    """Credit preservation ledger distinguishing verified account credits from estimated procedural/reuse savings."""

    def __init__(self, root_dir=None, *, max_budget_credits=100):
        self.root = Path(root_dir or (ROOT / "build" / "asset-acquisition")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "budget.sqlite"
        self.max_budget_credits = float(max_budget_credits)
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS ledger ("
                    "request_id TEXT PRIMARY KEY, action TEXT, category TEXT, est_credits REAL, "
                    "actual_credits REAL, saved_credits_est REAL, authorized INTEGER, status TEXT, note TEXT, ts REAL)"
                )

    def record_resolution_savings(self, request_id, resolution, asset_category, *, equivalent_credits=20.0):
        """Record estimated credit savings when procedural/vault/modular/community resolution avoids paid gen."""
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "INSERT OR IGNORE INTO ledger VALUES (?, ?, ?, 0.0, 0.0, ?, 1, 'saved', ?, ?)",
                    (str(request_id), resolution, str(asset_category), float(equivalent_credits), f"resolved via {resolution}", time()),
                )

    def authorize_paid_generation(
        self,
        request_id,
        *,
        asset_category,
        estimated_credits,
        approved_by_user=False,
        allow_low_value_override=False,
        live_account_balance=None,
    ):
        """Enforce idempotency, low-value conservation, explicit authorization, and credit ceiling."""
        cat = str(asset_category).lower()
        est = float(estimated_credits)
        with closing(sqlite3.connect(self.db_path)) as conn:
            existing = conn.execute("SELECT status, authorized, actual_credits FROM ledger WHERE request_id=?", (str(request_id),)).fetchone()
            if existing:
                return {"allowed": False, "reason": f"idempotent_duplicate_guard:{existing[0]}", "request_id": request_id}
            spent = float(conn.execute("SELECT COALESCE(SUM(actual_credits), 0.0) FROM ledger WHERE status IN ('authorized','succeeded')").fetchone()[0])

        if cat in LOW_VALUE_PAID_CATEGORIES and not allow_low_value_override:
            return {"allowed": False, "reason": f"conserve_credits:use_procedural_or_kit_for_{cat}"}
        if not approved_by_user:
            return {"allowed": False, "reason": "explicit_user_authorization_required", "estimated_credits": est}
        if spent + est > self.max_budget_credits:
            return {"allowed": False, "reason": f"budget_cap_exceeded ({spent + est} > {self.max_budget_credits})"}
        if live_account_balance is not None and est > float(live_account_balance):
            return {"allowed": False, "reason": f"insufficient_live_credits ({est} > {live_account_balance})"}

        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "INSERT INTO ledger VALUES (?, 'paid_generation', ?, ?, ?, 0.0, 1, 'authorized', 'user_approved', ?)",
                    (str(request_id), cat, est, est, time()),
                )
        return {"allowed": True, "request_id": request_id, "authorized_credits": est}

    def summary(self, live_account_balance=None):
        with closing(sqlite3.connect(self.db_path)) as conn:
            spent = float(conn.execute("SELECT COALESCE(SUM(actual_credits), 0.0) FROM ledger WHERE status IN ('authorized','succeeded')").fetchone()[0])
            saved = float(conn.execute("SELECT COALESCE(SUM(saved_credits_est), 0.0) FROM ledger WHERE status='saved'").fetchone()[0])
            failed = int(conn.execute("SELECT COUNT(*) FROM ledger WHERE status='failed'").fetchone()[0])
            retries = int(conn.execute("SELECT COUNT(*) FROM ledger WHERE status LIKE 'retry%'").fetchone()[0])
        return {
            "verified_live_account_balance": live_account_balance,
            "configured_budget_cap": self.max_budget_credits,
            "actual_credits_spent": spent,
            "estimated_credits_saved": saved,
            "failed_generations": failed,
            "retry_attempts": retries,
        }
