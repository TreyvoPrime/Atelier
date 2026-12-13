# Atelier Critical Quality Overhaul & 10-Second 1920×1080 Showcase

## 1. Rejected Benchmark Postmortem (`build/rejected-benchmarks/erd-ep01-part01-v1/`)
The previous `Even Roses Die` Ep01 Part 01 render (`1080×1920`, `76.4 MB`) was archived as a regression benchmark (`rejection_postmortem.json`) after sampling frames directly from the encoded video:
- **Slavic World failures (`rej_5s.png`, `rej_30s.png`):** Unlinked/low-poly blocky stall meshes bisecting NPCs and flat orange/brown texture banding.
- **Destructive shading (`studio/shading.py`):** `stylize_material` replaced `Principled BSDF` with `Diffuse -> ShaderToRGB -> Emission`, discarding authored `Roughness`, `Metallic`, `Normal`, and `Bump` detail.
- **Unobstructed camera gate missing (`rej_75s.png`):** Mid-pan camera entered a solid brown wall while `inspect_stage` only checked 4 manually-selected still frames.
- **Unrigged principal motion (`rej_96s.png`):** Static `Char_SecretPolice1` / `Char_SecretPolice2` translated through world coordinates without skeletal armatures.

## 2. Engine Fixes Implemented
- **Slavic World Revoked:** Excluded `slavic` / `slavica` paths from `terrain/assets.py`, `forge/modular_kitbash.py`, and `studio/shading.py` (`build_texture_index(..., include_inactive=False)`), while preserving original files in inactive storage. Archived `production/erd_ep01_part01.py` v1.
- **1920×1080 16:9 @ 24 FPS Primary Delivery:** Updated `PartSpec.delivery_format` (`storyforge/hierarchy.py`), `PostDeliveryConfig` (`storyforge/canon_world_creatures.py`), and `DEFAULT_PROFILE["delivery"]` (`studio/art_direction.py`) to `1920×1080` widescreen `24 FPS` with optional captions; portrait `9:16` remains an opt-in secondary format.
- **Non-Destructive PBR Preservation (`studio/shading.py`):** `stylize_material(..., preserve_pbr=True)` now keeps authored `Principled BSDF` graphs (`Normal`, `Roughness`, `Metallic`, `Alpha`, procedural ramps) intact while injecting subtle AO crevice darkening and non-plastic roughness bounds.
- **Genuine Quality Gates (`studio/inspector.py` & `rigging/validation.py`):**
  - `inspect_camera_path_obstructions()` checks lens clearance rays and solid mesh interiors across the animated timeline.
  - `inspect_stage()` blocks `unrigged_principal_motion`, `camera_obstruction`, `deprecated_pack_dependency`, and `severe_underexposure`, while separating `technical_validation` from `artistic_review`.
  - `repair_rig()` preserves placed world elevation for characters standing on elevated plazas/terraces instead of dropping them to `Z = 0.0`.

## 3. 10-Second `1920×1080` Showcase (`production/erd_quality_showcase_10s.py`)
- **Delivered:** [EvenRosesDie_QualityShowcase_10s_1920x1080.mp4](file:///C:/Users/trey2/Atelier/build/quality-showcase-10s/EvenRosesDie_QualityShowcase_10s_1920x1080.mp4) (`h264`, `1920×1080`, `24 FPS`, `10.000000 s`, `15,103,482` bytes, `aac` `48000 Hz` stereo), [before_after_overhaul.png](file:///C:/Users/trey2/Atelier/build/quality-showcase-10s/comparisons/before_after_overhaul.png), and [showcase_report.json](file:///C:/Users/trey2/Atelier/build/quality-showcase-10s/showcase_report.json).
- **Verification:** Passed `inspect_stage(..., quality="production")` with `0` camera obstructions across `240` frames, `0` unrigged moving principals, `0` revoked Slavic assets, and `0` missing textures; inspected `mp4_4.5s.png` and `mp4_9.2s.png` directly from the final MP4.
