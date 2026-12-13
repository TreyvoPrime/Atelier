# Atelier Universal Asset Harmonization, Procedural World Construction & Intelligent Asset Acquisition Engine

## Overview

This system establishes a permanent, production-agnostic world construction, material library, asset harmonization, inspection, and acquisition infrastructure across `studio/`, `forge/`, and `terrain/`, operating through a single structured `VisualDNA` identity per production.

## Subsystem Map

| Subsystem | Module(s) | Core Capabilities |
|---|---|---|
| Production Visual DNA | [studio/visual_dna.py](file:///C:/Users/trey2/Atelier/studio/visual_dna.py), [studio/art_direction.py](file:///C:/Users/trey2/Atelier/studio/art_direction.py) | 20-facet versioned `VisualDNA`, built-in style presets (`cinematic_anime`, `stylized_fantasy`, `illustrative_toon`, `realistic_pbr`), image-reference analysis (`analyze_reference_images`), and bidirectional bridge to `studio.art_direction`. |
| Reference Library & Studio Vault | [studio/vault.py](file:///C:/Users/trey2/Atelier/studio/vault.py) | SQLite-backed `ProductionReferenceLibrary` (approved-only gating across 10 reference categories), `StudioAssetVault` (SHA-256 deduplication, non-destructive harmonized derivatives pinned per `(production_id, dna_digest)`), and 7-tier `request_asset(...)` resolution hierarchy. |
| Permanent PBR Library & Harmonizer | [studio/material_studio.py](file:///C:/Users/trey2/Atelier/studio/material_studio.py), [studio/pbr_library.py](file:///C:/Users/trey2/Atelier/studio/pbr_library.py), [studio/harmonizer.py](file:///C:/Users/trey2/Atelier/studio/harmonizer.py) | 25 material classes (`MATERIAL_CLASSES`), 5 production material variants (`PRODUCTION_VARIANTS`), uncertainty-flagged `classify_material_region`, `get_permanent_pbr_material` (bridging local PBR packs, Atelier Terrain ground maps, and procedural shaders), non-destructive cached texture harmonization, rig-safe `standardize_asset_geometry`, and `harmonize_imported_asset`. |
| Asset Acquisition & Credit Conservation | [studio/acquisition.py](file:///C:/Users/trey2/Atelier/studio/acquisition.py) | Honest capability check (`inspect_meshy_capabilities`), independent mandatory license/commercial authorization gate + era filter + 12-criterion `score_asset_candidate`, `LocalPackProvider` / `MeshyAccountProvider` / `CommunityManualQueueProvider`, `AcquisitionEngine`, and idempotent `GenerationBudgetManager` distinguishing estimated procedural/reuse savings from live account credits. |
| Modular Architecture, Extraction & Settlements | [forge/modular.py](file:///C:/Users/trey2/Atelier/forge/modular.py), [forge/styles.py](file:///C:/Users/trey2/Atelier/forge/styles.py), [forge/spec.py](file:///C:/Users/trey2/Atelier/forge/spec.py), [forge/engine.py](file:///C:/Users/trey2/Atelier/forge/engine.py), [forge/settlement.py](file:///C:/Users/trey2/Atelier/forge/settlement.py) | Typed architectural socket rules & `connect_modular_components` / `validate_modular_assembly`, non-destructive loose-island `extract_architectural_components` (explicitly rejecting fused single shells as `retain_as_complete_asset`), 16+ parameterized archetypes via `build_archetype_spec`, and terrain-grounded organic settlement planner & builder (`plan_organic_settlement`, `build_settlement_on_terrain`). |
| Procedural Vegetation & Ecology | [terrain/vegetation.py](file:///C:/Users/trey2/Atelier/terrain/vegetation.py) | Articulated multi-branch `build_procedural_tree` / `build_procedural_shrub` / `build_procedural_groundcover`, seasonal/species palette harmonization (`harmonize_vegetation_object`), bark/canopy split extraction (`extract_vegetation_parts`), and ecosystem placement aware of terrain slope, canopy undergrowth, clearings, and directional wind phase. |
| Inspection Chamber & 3-Level Validator | [studio/inspection_chamber.py](file:///C:/Users/trey2/Atelier/studio/inspection_chamber.py) | Multi-lighting & multi-angle `AssetInspectionChamber` producing before/after comparison sheets and objective `inspect_stage` audits, plus 3-level `validate_and_repair_environment` (asset -> structure -> full environment) with bounded retry non-paid repairs. |
| Cross-Engine Integration Bridges | [studio/pipeline_integration.py](file:///C:/Users/trey2/Atelier/studio/pipeline_integration.py) | `sync_environmental_effects` (Effects/Atmosphere/Weather/Wind), `apply_intensity_state` (DNA-clamped Intensity Forge bridge), `apply_director_visibility_priorities` (camera-distance LOD/subdiv control), `configure_post_passes` (`Z`, `Mist`, `IndexOB`, `IndexMA`), and `integrate_characters_environment`. |

## External Meshy Integration Constraints (Verified)

Inspection of the official `meshy_meshy` MCP server showed account-level generation and task inspection (`get_balance` = 754 credits, 49 account tasks via `list_tasks`, `ui_enabled: false`) and **no public community search or public catalog download API**. Public community discovery (such as browsing search URLs) is therefore routed through `CommunityManualQueueProvider` with explicit license verification and watch/import registration rather than scraping or bypassing authentication. Paid generation remains blocked on low-value assets (`wall`, `roof`, `rock`, etc.) and requires explicit user authorization (`approved_by_user=True`).

## Part XIII Acceptance Benchmarks

Executed headless on RX 6600 (`BLENDER_EEVEE_NEXT`, `640x360`, preview/viewport tiers, local `.venv` Python 3.11.9 + Blender 4.5.3 LTS), outputs written to `build/master-acceptance/` (excluded from Git via `.gitignore`):

| Acceptance Scenario | Verified Artifact | Timing | Credits Spent | Result |
|---|---|---|---|---|
| Modular Street & Terrain Integration (§42) | `build/master-acceptance/01_modular_street.png` | 12.65 s | 0.0 | Approved (`4` buildings) |
| Community Harmonization Before/After (§43) | `build/master-acceptance/02_harmonization_before_after.png` | 1.02 s | 0.0 | Passed |
| Multi-Camera Procedural Valley (§44) | `build/master-acceptance/03_multicamera_sheet.png` | 7.85 s | 0.0 | Passed (`3` buildings, 3 angles) |
| Multi-Production Style Adaptation (§45) | `build/master-acceptance/04_multistyle_anime_vs_illustrative.png` | 3.12 s | 0.0 | Passed |
| Character Environmental Integration (§46) | `build/master-acceptance/05_character_integration_day_sunset.png` | 0.75 s | 0.0 | Passed |
| End-to-End Sequence + Audio Foley (§47) | `build/master-acceptance/06_cinematic_sequence.mp4` & `06_sequence_contact_sheet.png` | 4.38 s | 0.0 | Passed (`24` frames @ `12` fps, FFmpeg H.264/AAC) |

## Verification & Known Boundaries

- Full repository unit test suite: `77` tests passed in `35.723 s` (`python -m unittest discover -s tests -v`), including [tests/test_master_directive.py](file:///C:/Users/trey2/Atelier/tests/test_master_directive.py).
- **Verified boundaries / open items:**
  - `extract_architectural_components` accurately detects and rejects fused single-shell meshes (`retain_as_complete_asset`) rather than attempting destructive Boolean cutting on arbitrary fused AI geometry.
  - Community Meshy assets still require manual download via browser before ingestion into `CommunityManualQueueProvider` because no public community search API exists.
  - Full-episode production shots with high-poly hero GLTF rigs at 1080p/4K production sample counts remain a shot-time artist/director render pass rather than pre-baked in this fast benchmark run.
