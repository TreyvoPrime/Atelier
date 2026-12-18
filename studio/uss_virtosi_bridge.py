"""Pure-Python contract validator for Atelier USS, Genesis genome, and Virtosi workflows.

Ensures AI orchestration workflows discover, fingerprint, and gate promotion across
shared asset contracts without duplicating or conflicting with existing subsystems.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Mapping, Sequence


def compute_genome_fingerprint(recipe: Mapping[str, object]) -> str:
    """Compute a deterministic SHA-256 fingerprint for a Genesis recipe or USS contract."""
    canonical = json.dumps(recipe, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class UssContractCheck:
    asset_id: str
    schema_version: str
    valid: bool
    missing_fields: tuple[str, ...]
    warnings: tuple[str, ...]


_REQUIRED_USS_FIELDS = (
    "asset_id",
    "schema_version",
    "pillar",
    "source_owner",
    "license_status",
    "genome_fingerprint",
    "render_target",
)


def validate_uss_asset_contract(
    contract: Mapping[str, object],
    *,
    allowed_license_statuses: frozenset[str] = frozenset({"owned", "licensed_persistent", "procedural_local"}),
) -> UssContractCheck:
    """Validate that an asset payload satisfies the Atelier USS contract."""
    missing = tuple(
        key for key in _REQUIRED_USS_FIELDS if not contract.get(key)
    )
    warnings: list[str] = []
    license_status = str(contract.get("license_status", ""))
    if license_status and license_status not in allowed_license_statuses:
        warnings.append(
            f"license_status '{license_status}' is outside persistent studio-owned allowlist."
        )
    if str(contract.get("render_target", "")) and "eevee" not in str(contract.get("render_target", "")).lower():
        warnings.append("render_target does not reference EEVEE Next pipeline.")

    valid = (len(missing) == 0) and (
        not license_status or license_status in allowed_license_statuses
    )
    return UssContractCheck(
        asset_id=str(contract.get("asset_id", "unknown")),
        schema_version=str(contract.get("schema_version", "missing")),
        valid=valid,
        missing_fields=missing,
        warnings=tuple(warnings),
    )


def evaluate_virtosi_evidence_bundle(
    bundle: Mapping[str, object],
    *,
    required_capabilities: Sequence[str] = ("headless_pytest", "native_blender_render"),
    expected_recipe_fingerprint: str | None = None,
) -> dict[str, object]:
    """Check whether a Virtosi evidence bundle is pinned, verified, and promotion-ready."""
    pinned_recipe_fp = str(bundle.get("recipe_fingerprint", ""))
    capabilities = bundle.get("verified_capabilities", {})
    if not isinstance(capabilities, Mapping):
        capabilities = {}

    fingerprint_match = (
        True
        if expected_recipe_fingerprint is None
        else (pinned_recipe_fp == expected_recipe_fingerprint)
    )
    missing_caps = [
        cap for cap in required_capabilities if not bool(capabilities.get(cap, False))
    ]
    independent_verified = bool(bundle.get("independently_verified", False))
    promotion_ready = (
        bool(pinned_recipe_fp)
        and fingerprint_match
        and independent_verified
        and len(missing_caps) == 0
    )

    return {
        "bundle_id": str(bundle.get("bundle_id", "unknown")),
        "fingerprint_match": fingerprint_match,
        "independently_verified": independent_verified,
        "missing_capabilities": tuple(missing_caps),
        "promotion_ready": promotion_ready,
    }


def detect_workflow_file_overlaps(
    planned_paths: Sequence[str],
    active_branch_paths: Mapping[str, Sequence[str]],
) -> dict[str, list[str]]:
    """Return any planned paths that collide with files already touched by active branches."""
    planned_norm = {p.strip().lstrip("./") for p in planned_paths if p.strip()}
    overlaps: dict[str, list[str]] = {}
    for branch, paths in active_branch_paths.items():
        branch_norm = {p.strip().lstrip("./") for p in paths if p.strip()}
        hits = sorted(planned_norm & branch_norm)
        if hits:
            overlaps[branch] = hits
    return overlaps
