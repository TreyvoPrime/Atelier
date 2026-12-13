# Rigging Forge 2.0 — Anatomical, Facial, Garment & Creature Rigging

**Rigging Forge 2.0** ([rigging/](../rigging/__init__.py)) transforms imported Meshy, glTF, FBX, and Blender assets into versioned, anatomically validated, reusable digital actors without modifying source files.

## Module Architecture

1. **Inspection, Preservation & Semantic Classification ([rigging/inspection.py](../rigging/inspection.py)):**
   - `load_model_non_destructive`: Loads `.glb`, `.gltf`, `.fbx`, and `.blend` files with SHA256 source digests, strips Meshy helper icospheres, preserves materials/UVs/morphs/clips, and records non-destructive reference metadata.
   - `inspect_model`: Audits connected components, duplicate vertices, zero-area faces, inward normal suspects, ground offset, unweighted vertices, `> 4` glTF influence violations, shape keys, and Blender/Rigify backend availability; classifies anatomy across `humanoid`, `quadruped`, `bird`, `winged_creature`, `reptile`, `multi_legged`, and `unsupported`.
   - `classify_mesh_regions`: Assigns vertices across `SEMANTIC_REGIONS` (head, face, neck, torso, arms, hands, pelvis, legs, feet, short/long hair, shirts, coat tails, skirts/dresses, capes, belts, boots, gloves, ribbons, accessories, wings, tails) with editable `region_overrides`.

2. **Skeletons, Weighting, Garments, Hair & Creatures ([rigging/skeleton.py](../rigging/skeleton.py)):**
   - `generate_humanoid_skeleton`: Creates `root`, `pelvis`, segmented spine, `chest`, `neck`, `head`, `jaw`, `eye.L/R`, `clavicle.L/R`, arms, wrists, 5-finger chains (`thumb`–`pinky` `.01..03`), twist helpers, legs/toes, `LIMIT_ROTATION` joint constraints, and non-deforming IK/pole targets separated cleanly into `Deform` and `Control` bone collections across `preview`, `standard`, and `cinematic` tiers.
   - `generate_creature_skeleton`: Builds species-appropriate hierarchies (`quadruped`, `bird`/`winged_creature` with 3-joint folding wings and primary/secondary feather chains, `reptile`, `multi_legged`) and rejects `unsupported` anatomies for manual review rather than forcing humanoid skeletons.
   - `apply_semantic_skin_weights` & `repair_skin_weights`: Isolates anatomical/garment regions so arm/hand bones never drag lower skirts or coat tails below the waist, normalizes weights, and prunes influences to `<= 4` per vertex for glTF/WebGL runtime playback.
   - `rig_garments`, `rig_hair`, `create_collision_proxies`, `SecondaryMotionController` & `AccessorySocketSystem`: Adds multi-bone garment (`coat_tail_*`, `skirt_*`, `cape_*`) and hair (`hair_back`, `hair_L/R`) chains, hidden body collision proxies, deterministic baked bone keyframes for cloth/hair GLB survival, and 7 standardized accessory sockets.

3. **Facial Rigging, Lip-Sync, Gaze, Performance, Locomotion & Interaction ([rigging/performance_rig.py](../rigging/performance_rig.py)):**
   - `setup_facial_rig`: Creates/validates 14 anime-safe morph targets (`jawOpen`, `mouthClose`, `mouthFunnel`, `mouthSmile`, `mouthFrown`, `browInnerUp`, `browDownL/R`, `eyeBlinkL/R`, `eyeSquintL/R`, `cheekPuff`, `asymmetrySmirk`) + hybrid jaw/eye bones, reporting `full_morph_hybrid`, `jaw_bone_only`, `partial_morphs`, or `unrigged_face_topology` honestly.
   - `generate_lipsync_tracks`: Drives coarticulated visemes (`sil`, `PP`, `AA`, `EE`, `OO`, `FF`, `TH`, `CH`) and jaw motion from WAV/audio envelopes and transcript alignment.
   - `GazeController`, `MovementProfile` (`reserved`, `energetic`, `commanding`, `warm_conversational`), `PerformanceLayerBlender`, `HandPoseLibrary`, `retarget_animation`, `LocomotionSolver` (terrain-height-aware foot placement), and `EnvironmentalInteractionRig` (chair seating + hand-to-surface prop transfer).

4. **Manifest, Validation, Repair, GLB Round-Trip & Render Gate ([rigging/validation.py](../rigging/validation.py), [studio/inspector.py](../studio/inspector.py)):**
   - `RigManifest` persists versioned capability JSON across the 7 lifecycle states (`imported` → `production_approved`).
   - `inspect_rig` & `repair_rig` validate standardized poses, skin weights, `> 4` bone limits, lower skirt/coat arm-weight leaks, and ground contact, applying bounded repair and recording versioned history.
   - `roundtrip_export_verify` validates `.glb` export and clean re-import of bones, meshes, and morph targets.
   - `studio/inspector.py` Step 5d automatically validates `atelier_rig_standard == "rigging_forge_2.0"` armatures in `production`/`final`/`cinematic` renders.
