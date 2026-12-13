# Even Roses Die — Episode 01 ("The Thorns Beneath the Crown"), Part 01 ("Beneath the Light")

## Delivery Specifications (Verified `ffprobe`)

| Spec | Target | Delivered (`EvenRosesDie_Ep01_Part01_1080x1920.mp4`) |
|---|---|---|
| Format / Codec | H.264 MP4 (`9:16`) | `h264`, `1080×1920`, `76,384,367` bytes (`72.8 MB`) |
| Frame Rate | `24 FPS` | `24/1` (`24 FPS`, 2,772 EEVEE Next frames + 108 title frames) |
| Runtime | `~120.0 s` | `120.000000 s` |
| Audio | `48 kHz` stereo | `aac`, `48000 Hz`, `2` channels (from 4-stem PCM master) |

## Pipeline Modules

- **Audio Master (`production/erd_ep01_part01_audio.py`):** Synthesizes and caches all 18 dialogue and narration lines at `48 kHz` stereo using approved ElevenLabs voices (`Narraror - Even Roses Die`, `Baker - Even Roses Die`, `Elderly Merchant - Even Roses Die`, `Young Boy - Even Roses Die`, `Secret Police #1 - BC Even Roses Die`), mixes 4 isolated stems (`dialogue_stem.wav`, `music_stem.wav`, `ambience_stem.wav`, `sfx_stem.wav`) with dialogue sidechain ducking and a quiet late-scene rose-petal envelope into `build/erd-ep01-part01/audio/part01_master.wav` (`120.0 s`).
- **3D Scene & Animation (`production/erd_ep01_part01.py`):** Builds the persistent Radawn world (`Radawn_World`, `Radawn_Marketplace`, `Radawn_ForestOutskirts`) combining `place_modular_palace_complex`, 10 `place_modular_townhouse` structures, Slavic World FBX architecture/stands/trees relinked to `EA02_LPNP-Slavika_Colorsheet_v2.png` and `Pobbles_Sand_Dirt.png`, an oak plank bread counter (`BreadCounterTable`) with 5 3D bread loaves (`StallBreadLoaf_0..3`, `StolenBreadLoaf`), `fountain.glb`, `carriage.glb`, `horse_rigged.glb`, `crimson_rose.glb`, a sculpted organic falling rose petal (`FinalRoseFallingPetal`), forest moss earth patch (`ForestRoseMossSoil`), relaxed arm postures (`_relax_t_pose`), Doyle's linear skin-preserving dark clothing/hair shader (`_darken_doyle_materials`), Rigging Forge 2.0 (`repair_rig`, `setup_facial_rig`, `inspect_rig`), 18-line WAV lip-sync (`generate_lipsync_tracks` + `add_dialogue_head_acting`), staggered marketplace crowd (`Civ_StrollerA`, `Civ_StrollerB`), Secret Police pursuit blocking, and a dark serif title card (`EVEN ROSES DIE — Part 01 · Beneath the Light`).

## Verification & Honest Capability Notes

- **Stage & Image Inspection (`part01_production_report.json`):** `inspector_report["passed"] = true`, `0` blocking defects, `0` warnings, `0` unresolved image textures across `693` mesh objects and `187` stylized materials, `0.0` magenta ratio, and `0.0` clipped white across the 4 Cycles validation keyframes (`01_Aerial_Radawn.png`, `02_Slavic_Market_Cast.png`, `03_Doyle_Bread_Stall.png`, `04_Forest_Crimson_Rose.png`).
- **Rig Audit:** `doyle`, `vendor`, and `customer` report `ready_for_review`; `Char_SecretPolice1` and `Char_SecretPolice2` (`Meshy_AI_SecretPoliceOfficer_20261213_image-to-3d-texture.glb` and `Meshy_AI_RedStreakOfficer_20261213_image-to-3d-texture.glb`) are unrigged texture meshes (`unrigged_mesh_only`) animated by root path translation with a subtle supernatural smoke emitter (`OfficerDarkAura`) attached to the lead officer during the pursuit beat.
- **Repository Tests:** `python -m unittest discover -s tests -v` ran `93` tests in `44.836 s` with `0` failures.
