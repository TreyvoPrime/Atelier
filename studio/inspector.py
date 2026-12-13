"""Objective Graphics & Visual Quality Inspector for Atelier 3D stages and renders."""
import json
from pathlib import Path

import bpy
from PIL import Image


def inspect_rendered_image(image_path):
    """Measure objective pixel diagnostics on a rendered frame without fabricating scores."""
    path = Path(image_path)
    if not path.is_file():
        return {"file": str(path), "exists": False, "magenta_ratio": 0.0, "luma_mean": 0.0, "luma_std": 0.0}
    with Image.open(path) as img:
        rgb = img.convert("RGB")
        # Downsample slightly for fast deterministic inspection on 4K/1080p renders.
        rgb.thumbnail((480, 480))
        pixels = list(rgb.getdata())
    total = max(1, len(pixels))
    magenta = 0
    lumas = []
    clipped_white = 0
    clipped_black = 0
    for r, g, b in pixels:
        if r > 175 and b > 175 and g < 45 and abs(r - b) < 55:
            magenta += 1
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        lumas.append(luma)
        if luma > 248:
            clipped_white += 1
        elif luma < 8:
            clipped_black += 1
    mean = sum(lumas) / total
    var = sum((x - mean) ** 2 for x in lumas) / total
    return {
        "file": path.name,
        "exists": True,
        "magenta_ratio": round(magenta / total, 5),
        "luma_mean": round(mean / 255.0, 4),
        "luma_std": round((var ** 0.5) / 255.0, 4),
        "clipped_white_ratio": round(clipped_white / total, 4),
        "clipped_black_ratio": round(clipped_black / total, 4),
    }


def inspect_stage(scene, rendered_paths=(), quality="preview", profile=None):
    """Audit Blender stage data and rendered frames for objective technical defects."""
    blocking_defects = []
    warnings = []
    diagnostics = []

    # 1. Missing textures in bpy.data.images
    missing_images = []
    for img in bpy.data.images:
        if img.packed_file is not None or img.source in {"GENERATED", "VIEWER"}:
            continue
        abspath = Path(bpy.path.abspath(img.filepath)) if img.filepath else None
        if not abspath or not abspath.is_file():
            missing_images.append(img.name)
    if missing_images:
        blocking_defects.append({
            "check": "missing_textures",
            "detail": f"{len(missing_images)} unresolved image(s): {missing_images[:8]}",
        })

    # 2. Missing/invalid materials on meshes & flat shading check
    hidden_cols = {
        c for name in ("Atelier Atmosphere", "glTF_not_exported")
        if (c := bpy.data.collections.get(name)) is not None
    }
    atm_objs = {obj for c in hidden_cols for obj in c.objects}
    particle_protos = {
        ps.settings.instance_object
        for o in scene.objects
        for ps in getattr(o, "particle_systems", ())
        if getattr(ps.settings, "instance_object", None) is not None
    }
    meshes = [
        obj for obj in scene.objects
        if obj.type == "MESH" and not obj.hide_render and obj not in particle_protos and obj not in atm_objs
    ]
    unassigned_meshes = [obj.name for obj in meshes if not obj.data.materials or any(m is None for m in obj.data.materials)]
    if unassigned_meshes:
        blocking_defects.append({
            "check": "missing_materials",
            "detail": f"{len(unassigned_meshes)} mesh(es) have empty material slots: {unassigned_meshes[:6]}",
        })

    skip_mats = {
        m for obj in (particle_protos | atm_objs)
        if obj.data and hasattr(obj.data, "materials")
        for m in obj.data.materials if m
    }
    env_mats = []
    broken_shaders = []
    for m in bpy.data.materials:
        if m.get("atelier_skip_stylize") or m in skip_mats or m.name == "Atmospheric scattering":
            continue
        if m.use_nodes and m.node_tree:
            out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
            if out is None or (not out.inputs["Surface"].is_linked and not out.inputs["Volume"].is_linked):
                broken_shaders.append(m.name)
            if out and not out.inputs["Surface"].is_linked and out.inputs["Volume"].is_linked:
                continue
        env_mats.append(m)

    if broken_shaders:
        blocking_defects.append({
            "check": "broken_shaders",
            "detail": f"{len(broken_shaders)} material(s) lack a connected Output node: {broken_shaders[:6]}",
        })

    flat_mats = [m.name for m in env_mats if not m.use_nodes or not m.get("atelier_stylized")]
    if flat_mats:
        msg = f"{len(flat_mats)} environment material(s) lack Studio shader setup: {flat_mats[:8]}"
        if quality in ("final", "cinematic"):
            blocking_defects.append({"check": "flat_shading", "detail": msg})
        else:
            warnings.append({"check": "flat_shading", "detail": msg})

    # 3. Contact shadows / AO, lighting & engine feature checks
    ao_nodes = sum(
        1 for m in env_mats if m.use_nodes and any(n.type == "AMBIENT_OCCLUSION" for n in m.node_tree.nodes)
    )
    is_pbr_profile = bool(profile and profile["environment_shading"]["model"] == "pbr")
    if env_mats and ao_nodes == 0 and not is_pbr_profile and scene.render.engine == "BLENDER_EEVEE_NEXT":
        blocking_defects.append({
            "check": "missing_contact_shadows",
            "detail": "No ShaderNodeAmbientOcclusion nodes found in stylized EEVEE environment materials.",
        })

    active_lights = [obj for obj in scene.objects if obj.type == "LIGHT" and not obj.hide_render]
    if not active_lights:
        blocking_defects.append({"check": "missing_lighting", "detail": "No active render lights in scene."})
    else:
        if scene.render.engine == "BLENDER_EEVEE_NEXT" and any(
            getattr(l.light_linking, "receiver_collection", None) or getattr(l.light_linking, "blocker_collection", None)
            for l in active_lights if hasattr(l, "light_linking")
        ):
            warnings.append({
                "check": "light_linking_engine_mismatch",
                "detail": "Light linking collections are set on lights, but EEVEE Next ignores light linking (Cycles required).",
            })
        if scene.render.engine == "BLENDER_EEVEE_NEXT" and not scene.eevee.use_shadows:
            blocking_defects.append({
                "check": "shadows_disabled",
                "detail": "EEVEE render shadows are disabled on scene.",
            })

    # 3b. Color management & profile consistency checks
    if profile is not None:
        expected_vt = profile["color_management"]["view_transform"]
        if scene.view_settings.view_transform != expected_vt:
            warnings.append({
                "check": "color_management_mismatch",
                "detail": f"Scene view_transform '{scene.view_settings.view_transform}' differs from profile '{expected_vt}'.",
            })
        expected_model = profile["environment_shading"]["model"]
        mismatched = [
            m.name for m in env_mats
            if m.get("atelier_shading_model") and m.get("atelier_shading_model") != expected_model
            and m.get("atelier_material_class") != "emissive"
        ]
        if mismatched:
            warnings.append({
                "check": "material_profile_mismatch",
                "detail": f"{len(mismatched)} material(s) do not match profile shading model '{expected_model}'.",
            })

    # 3c. Post-processing check
    if scene.get("atelier_post_processing"):
        try:
            post_meta = json.loads(scene["atelier_post_processing"])
            if post_meta.get("bloom_strength", 0.0) > 0.30 and post_meta.get("bloom_threshold", 1.0) < 0.85:
                warnings.append({
                    "check": "excessive_post_processing",
                    "detail": "High bloom strength with low threshold may obscure underlying assets.",
                })
        except Exception:
            pass

    # 4. Environment density & primitive check
    dressing_objs = [obj for obj in scene.objects if any("dressing" in c.name.lower() for c in obj.users_collection)]
    asset_objs = [obj for obj in scene.objects if obj.get("atelier_asset")]
    if len(meshes) < 10:
        diagnostics.append(f"Compact scene geometry ({len(meshes)} visible meshes).")
    if quality in ("final", "cinematic") and not dressing_objs and not asset_objs and len(meshes) < 6:
        warnings.append({
            "check": "primitive_environment",
            "detail": "Final-quality stage has minimal geometry and no modular assets or dressing.",
        })

    # 5. Character/environment integration check
    prod_chars = [obj for obj in scene.objects if obj.get("role") == "production character"]
    if prod_chars:
        char_mats = [m for m in bpy.data.materials if m.get("atelier_skip_stylize") or m.get("atelier_character_material")]
        if not char_mats:
            warnings.append({"check": "character_shading", "detail": "Production character has no shaded materials."})

    if prod_chars and scene.get("atelier_integration"):
        from studio.integration import contact_report
        settings = json.loads(scene["atelier_integration"])["settings"]
        if settings["enabled"]:
            for rig in prod_chars:
                contact = contact_report(scene, rig, settings["contact_tolerance"])
                if contact["issue"]:
                    warnings.append({"check": "character_contact", "detail": f"{rig.name}: {contact}"})
                materials = {mat for obj in scene.objects
                             if obj.type == "MESH" and obj.find_armature() == rig
                             for mat in obj.data.materials if mat}
                if not materials or any(not mat.get("atelier_integrated") for mat in materials):
                    warnings.append({"check": "character_style", "detail": f"Review material bindings on {rig.name}"})
            if not any(obj.type == "LIGHT" and not obj.hide_render and obj.data.energy > 0
                       for obj in scene.objects):
                warnings.append({"check": "character_light", "detail": "Check world-only character lighting"})

    # 5b. SIACE Architectural Structural Gate (prevents incomplete roofs or floating building components in final renders)
    if quality in ("production", "final", "cinematic"):
        bld_cols = [c for c in bpy.data.collections if c.get("atelier_building_spec")]
        if bld_cols:
            from forge.spec import BuildingSpec
            from forge.building_inspector import inspect_building_siace
            for bcol in bld_cols:
                try:
                    spec_obj = BuildingSpec(json.loads(bcol["atelier_building_spec"]))
                    s_rep = inspect_building_siace(spec_obj, bcol, quality=quality)
                    if not s_rep["passed"]:
                        blocking_defects.append({
                            "check": "siace_structural_failure",
                            "collection": bcol.name,
                            "detail": s_rep["blocking_defects"][:4],
                        })
                except Exception as exc:
                    blocking_defects.append({
                        "check": "siace_structural_failure",
                        "collection": bcol.name,
                        "detail": str(exc),
                    })

    # 5c. Effects Forge inspection when active
    if bpy.data.collections.get("Atelier EffectsForge"):
        from studio.effects_forge import inspect_effects_stage
        fx_rep = inspect_effects_stage(scene)
        if not fx_rep["passed"]:
            blocking_defects.extend(fx_rep["blocking_defects"])

    # 5d. Rigging Forge 2.0 inspection when upgraded rigs are present
    rigged_objs = [o for o in scene.objects if o.type == "ARMATURE" and o.get("atelier_rig_standard") == "rigging_forge_2.0"]
    if rigged_objs and quality in ("production", "final", "cinematic"):
        from rigging.validation import inspect_rig
        for r_obj in rigged_objs:
            r_rep = inspect_rig(r_obj, run_pose_tests=False)
            if not r_rep["passed"]:
                blocking_defects.append({
                    "check": "rigging_forge_failure",
                    "armature": r_obj.name,
                    "detail": r_rep["defects"],
                })

    # 6. Rendered image pixel checks
    image_reports = []
    for path in rendered_paths:
        rep = inspect_rendered_image(path)
        image_reports.append(rep)
        if not rep["exists"]:
            blocking_defects.append({"check": "missing_render", "detail": f"Rendered image missing: {path}"})
            continue
        if rep["magenta_ratio"] > 0.002:
            blocking_defects.append({
                "check": "magenta_texture_artifact",
                "detail": f"{rep['file']} has {rep['magenta_ratio']*100:.2f}% magenta pixels (missing texture).",
            })
        if rep["luma_std"] < 0.045:
            warnings.append({
                "check": "low_contrast",
                "detail": f"{rep['file']} has low luminance contrast (std={rep['luma_std']}).",
            })
        if rep["luma_mean"] < 0.07 or rep["clipped_black_ratio"] > 0.70:
            warnings.append({
                "check": "underexposure",
                "detail": f"{rep['file']} appears underexposed (luma_mean={rep['luma_mean']}, black={rep['clipped_black_ratio']*100:.1f}%).",
            })
        if rep["luma_mean"] > 0.88 or rep["clipped_white_ratio"] > 0.35:
            warnings.append({
                "check": "overexposure",
                "detail": f"{rep['file']} has excessive highlights/overexposure (luma_mean={rep['luma_mean']}, white={rep['clipped_white_ratio']*100:.1f}%).",
            })

    return {
        "passed": len(blocking_defects) == 0,
        "quality_tier": quality,
        "engine": scene.render.engine,
        "view_transform": scene.view_settings.view_transform,
        "metrics": {
            "mesh_objects": len(meshes),
            "environment_materials": len(env_mats),
            "stylized_materials": len(env_mats) - len(flat_mats),
            "ao_materials": ao_nodes,
            "active_lights": len(active_lights),
            "modular_assets": len(asset_objs),
            "dressing_instances": len(dressing_objs),
            "production_characters": len(prod_chars),
            "missing_image_files": len(missing_images),
        },
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "diagnostics": diagnostics,
        "renders": image_reports,
        "artistic_review_required": [
            "Verify visual identity matches the intended Art Direction Profile.",
            "Verify character-environment integration, framing, and emotional tone for the scene beat.",
            "Confirm shadow placement, contrast, and atmospheric depth read cleanly at delivery scale.",
        ],
    }
