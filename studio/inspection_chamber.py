"""Asset Inspection Chamber, 3-level environmental assembly validation, and bounded auto-repair (§27-29)."""
from copy import deepcopy
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw

from forge.modular import validate_modular_assembly
from forge.validator import auto_repair, validate_building
from geometry.importers import load_objects
from studio.graphics_engine import configure_render_engine
from studio.harmonizer import harmonize_imported_asset, standardize_asset_geometry
from studio.inspector import inspect_rendered_image, inspect_stage
from studio.lighting_director import LightingDirector
from studio.pbr_library import get_permanent_pbr_material
from studio.visual_dna import resolve_visual_dna


CHAMBER_LIGHTING_MAP = {
    "studio": "studio_subject",
    "daylight": "exterior_daylight",
    "overcast": "exterior_overcast",
    "sunset": "exterior_golden_hour",
    "night": "exterior_moonlit",
    "interior": "interior_practical",
}

CHAMBER_CAMERA_VIEWS = {
    "front": (0.0, -1.0, 0.25),
    "rear": (0.0, 1.0, 0.25),
    "side": (1.0, 0.0, 0.22),
    "overhead": (0.05, -0.25, 1.0),
    "perspective": (0.72, -0.78, 0.42),
}


def _scene_mesh_objects(scene):
    skip_cols = {
        c for name in ("Atelier Atmosphere", "glTF_not_exported", "InspectionChamberStage")
        if (c := bpy.data.collections.get(name)) is not None
    }
    skip_objs = {o for c in skip_cols for o in c.objects}
    return [o for o in scene.objects if o.type == "MESH" and not o.hide_render and o not in skip_objs]


def _bounds_for_objects(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((2, 2, 2)), Vector((0, 0, 1))
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return bmin, bmax, (bmin + bmax) * 0.5


def _build_chamber_pedestal(scene, extent):
    col = bpy.data.collections.get("InspectionChamberStage")
    if col is None:
        col = bpy.data.collections.new("InspectionChamberStage")
        scene.collection.children.link(col)
    rad = max(3.5, extent * 3.2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=rad, depth=0.12, location=(0.0, 0.0, -0.06))
    ped = bpy.context.active_object
    ped.name = "ChamberPedestal"
    for c in list(ped.users_collection):
        c.objects.unlink(ped)
    col.objects.link(ped)
    mat = bpy.data.materials.new("ChamberMattePedestal")
    mat.use_nodes = True
    mat["atelier_skip_stylize"] = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.16, 0.17, 0.19, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.88
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.15
    ped.data.materials.append(mat)
    return ped


def _point_camera(cam_obj, target, direction_xyz, dist):
    vec = Vector(direction_xyz).normalized()
    cam_obj.location = Vector(target) + vec * dist
    aim = Vector(target) - cam_obj.location
    cam_obj.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()


def _make_comparison_sheet(image_paths, labels, dest_path):
    valid = [(Path(p), lbl) for p, lbl in zip(image_paths, labels) if Path(p).is_file()]
    if not valid:
        return None
    opened = []
    for p, lbl in valid:
        with Image.open(p) as im:
            opened.append((im.convert("RGB"), lbl))
    w, h = opened[0][0].size
    cols = min(3, len(opened))
    rows = (len(opened) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for idx, (im, lbl) in enumerate(opened):
        r, c = divmod(idx, cols)
        resized = im.resize((w, h)) if im.size != (w, h) else im
        sheet.paste(resized, (c * w, r * h))
        draw.rectangle((c * w + 6, r * h + 6, c * w + 8 + len(lbl) * 7, r * h + 26), fill=(12, 12, 16))
        draw.text((c * w + 10, r * h + 10), lbl, fill=(240, 240, 240))
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    return str(dest)


class AssetInspectionChamber:
    """Standardized virtual chamber for multi-lighting, multi-view asset evaluation and before/after harmonization comparison."""

    def inspect_asset(
        self,
        source_path,
        visual_dna=None,
        *,
        output_dir=None,
        conditions=("studio", "daylight", "sunset"),
        views=("perspective",),
        harmonize=True,
        render_frames=True,
        quality="viewport",
        expected_height_m=None,
        role="prop",
        ref_library=None,
    ):
        src = Path(source_path).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Asset file not found for inspection: {src}")

        dna = resolve_visual_dna(visual_dna)
        prof = dna.to_art_direction_profile()
        out_root = Path(output_dir) if output_dir else Path("build") / "inspection_chamber" / src.stem
        out_root.mkdir(parents=True, exist_ok=True)

        renders = []
        render_labels = []
        stage_reports = {}
        phases = ("before", "after") if harmonize else ("before",)

        for phase in phases:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene = bpy.context.scene
            tier_name = "final" if quality in ("production", "final") else (quality if quality in ("viewport", "preview", "cinematic") else "preview")
            configure_render_engine(scene, profile=prof, tier=tier_name)

            if phase == "before":
                objs = load_objects(src)
                meshes = [o for o in objs if o.type == "MESH"]
                # Normalize raw scale minimally only so extreme cm models fit chamber view
                geom_info = standardize_asset_geometry(
                    objs,
                    visual_dna=dna,
                    expected_height_m=expected_height_m,
                    center_ground_pivot=True,
                    generate_uvs=False,
                    create_lods=False,
                )
            else:
                h_res = harmonize_imported_asset(
                    src,
                    dna,
                    collection=scene.collection,
                    expected_height_m=expected_height_m,
                    role=role,
                    quality="production" if quality in ("production", "cinematic") else "preview",
                )
                objs = h_res["objects"]
                meshes = [o for o in objs if o.type == "MESH"]
                geom_info = h_res["geometry"]

            bmin, bmax, center = _bounds_for_objects(meshes)
            extent = max(1.2, (bmax - bmin).length)
            _build_chamber_pedestal(scene, extent)

            cam_data = bpy.data.cameras.new("ChamberCam")
            cam_data.lens = 50.0
            cam_obj = bpy.data.objects.new("ChamberCam", cam_data)
            scene.collection.objects.link(cam_obj)
            scene.camera = cam_obj

            director = LightingDirector(scene)
            rendered_phase_paths = []
            if render_frames:
                for cond in conditions:
                    mode = CHAMBER_LIGHTING_MAP.get(cond, "studio_subject")
                    director.build_rig(rig_name=f"Chamber_{cond}", mode=mode, profile=prof, camera=cam_obj, clear_others=True)
                    for vw in views:
                        vec = CHAMBER_CAMERA_VIEWS.get(vw, CHAMBER_CAMERA_VIEWS["perspective"])
                        _point_camera(cam_obj, center, vec, dist=max(2.6, extent * 1.45))
                        out_img = out_root / f"{phase}_{cond}_{vw}.png"
                        scene.render.filepath = str(out_img)
                        bpy.ops.render.render(write_still=True)
                        renders.append(str(out_img))
                        rendered_phase_paths.append(str(out_img))
                        render_labels.append(f"{phase}:{cond}:{vw}")

            stage_rep = inspect_stage(scene, rendered_paths=rendered_phase_paths, quality=quality, profile=prof)
            stage_reports[phase] = {
                "passed": stage_rep["passed"],
                "blocking_defects": stage_rep["blocking_defects"],
                "warnings": stage_rep["warnings"],
                "geometry": geom_info,
                "grounding_min_z": round(bmin.z, 4),
                "dimensions": [round(bmax.x - bmin.x, 3), round(bmax.y - bmin.y, 3), round(bmax.z - bmin.z, 3)],
                "renders": stage_rep["renders"],
            }

        sheet_path = _make_comparison_sheet(renders, render_labels, out_root / "comparison_sheet.png") if renders else None

        ref_comparison = None
        if ref_library is not None:
            baseline = ref_library.calibrate_style_baseline(dna.production_id)
            ref_comparison = {"approved_reference_count": baseline.get("count", 0), "baseline": baseline}

        final_phase = "after" if harmonize else "before"
        final_rep = stage_reports[final_phase]
        all_defects = list(final_rep["blocking_defects"])
        if not final_rep["geometry"].get("valid", True):
            all_defects.append({"check": "geometry_integrity", "detail": final_rep["geometry"].get("issues")})
        if abs(final_rep["grounding_min_z"]) > 0.15:
            all_defects.append({"check": "grounding", "detail": f"Asset base min_z={final_rep['grounding_min_z']}m is off ground plane."})

        return {
            "source": str(src),
            "production_id": dna.production_id,
            "dna_digest": dna.digest,
            "passed": len(all_defects) == 0,
            "blocking_defects": all_defects,
            "phases": stage_reports,
            "comparison_sheet": sheet_path,
            "renders": renders,
            "reference_comparison": ref_comparison,
            "subjective_art_review_required": True,
        }


def _raycast_or_sample_z(terrain, x, y):
    if terrain is None:
        return 0.0
    if hasattr(terrain, "sample") and callable(terrain.sample):
        return float(terrain.sample(x, y))
    if callable(terrain):
        return float(terrain(x, y))
    if isinstance(terrain, dict) and callable(terrain.get("height_fn")):
        return float(terrain["height_fn"](x, y))
    if isinstance(terrain, bpy.types.Object) and terrain.type == "MESH":
        inv = terrain.matrix_world.inverted()
        hit, pt, _, _ = terrain.ray_cast(inv @ Vector((float(x), float(y), 500.0)), (inv.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized(), distance=1000.0)
        return float((terrain.matrix_world @ pt).z) if hit else 0.0
    return 0.0


def validate_and_repair_environment(
    scene=None,
    *,
    visual_dna=None,
    terrain=None,
    building_collections=(),
    building_specs=(),
    settlement_plan=None,
    rendered_paths=(),
    quality="preview",
    max_retries=2,
):
    """Run 3-level assembly validation (asset -> structure -> environment) with bounded non-paid repair."""
    scene = scene or bpy.context.scene
    dna = resolve_visual_dna(visual_dna)
    prof = dna.to_art_direction_profile()
    repair_log = []

    def _run_three_levels():
        bpy.context.view_layer.update()
        l1_defects, l2_defects, l3_defects = [], [], []
        warnings = []

        # Level 1: Individual asset health in scene
        stage_rep = inspect_stage(scene, rendered_paths=rendered_paths, quality=quality, profile=prof)
        for bd in stage_rep["blocking_defects"]:
            l1_defects.append(bd)
        warnings.extend(stage_rep["warnings"])

        meshes = _scene_mesh_objects(scene)
        for m_obj in meshes:
            if any(s <= 0.0 for s in m_obj.scale):
                l1_defects.append({"check": "negative_scale", "object": m_obj.name, "detail": f"Invalid scale {tuple(m_obj.scale)}"})
            if not m_obj.data.uv_layers:
                warnings.append({"check": "missing_uvs", "object": m_obj.name, "detail": f"{m_obj.name} has no UV map."})

        # Level 2: Assembled structures
        for idx, col in enumerate(building_collections):
            if idx < len(building_specs) and building_specs[idx] is not None:
                b_rep = validate_building(building_specs[idx], col, quality=quality)
                if not b_rep["passed"]:
                    for bd in b_rep["blocking_defects"]:
                        l2_defects.append({"structure": col.name, **bd})
            else:
                all_col_objs = list(col.all_objects) if hasattr(col, "all_objects") else list(col.objects)
                m_rep = validate_modular_assembly(all_col_objs)
                if not m_rep["valid"]:
                    for d in m_rep["defects"]:
                        l2_defects.append({"structure": col.name, "check": "modular_assembly", "detail": d})

        # Level 3: Full environment consistency (terrain contacts, roads, vegetation, characters)
        terrain_obj = terrain if isinstance(terrain, bpy.types.Object) else next(
            (o for o in scene.objects if o.type == "MESH" and (o.get("atelier_terrain") or "terrain" in o.name.lower())),
            None,
        )
        t_sampler = terrain if terrain is not None else terrain_obj
        for obj in scene.objects:
            if obj.get("atelier_vegetation"):
                bmin, _, _ = _bounds_for_objects([obj] + [c for c in obj.children_recursive if c.type == "MESH"])
                if not (obj.children_recursive or obj.type == "MESH"):
                    continue
                gz = _raycast_or_sample_z(t_sampler, obj.matrix_world.translation.x, obj.matrix_world.translation.y)
                if bmin.z - gz > 0.35:
                    l3_defects.append({"check": "floating_vegetation", "object": obj.name, "detail": f"{bmin.z - gz:.2f}m above terrain"})
            if obj.type == "ARMATURE":
                char_meshes = [c for c in scene.objects if c.type == "MESH" and c.find_armature() == obj]
                if char_meshes:
                    cmin, _, _ = _bounds_for_objects(char_meshes)
                    gz = _raycast_or_sample_z(t_sampler, obj.matrix_world.translation.x, obj.matrix_world.translation.y)
                    if abs(cmin.z - gz) > 0.28:
                        l3_defects.append({"check": "ungrounded_character", "object": obj.name, "detail": f"Soles at {cmin.z:.2f}m vs ground {gz:.2f}m"})

        if settlement_plan and not any(o.get("atelier_settlement_road") for o in scene.objects):
            l3_defects.append({"check": "missing_roads", "detail": "Settlement plan specifies roads but none found in scene."})

        return {
            "level_1_assets": {"passed": len(l1_defects) == 0, "defects": l1_defects},
            "level_2_structures": {"passed": len(l2_defects) == 0, "defects": l2_defects},
            "level_3_environment": {"passed": len(l3_defects) == 0, "defects": l3_defects},
            "warnings": warnings,
            "all_defects": l1_defects + l2_defects + l3_defects,
        }

    report = _run_three_levels()
    attempts = 0
    while report["all_defects"] and attempts < int(max_retries):
        attempts += 1
        fixed_any = False

        # Targeted Level 1 repair: negative scales + empty material slots (no paid generation!)
        for m_obj in _scene_mesh_objects(scene):
            if any(s <= 0.0 for s in m_obj.scale):
                m_obj.scale = tuple(abs(s) if abs(s) > 1e-4 else 1.0 for s in m_obj.scale)
                repair_log.append(f"Attempt {attempts}: Normalized scale on {m_obj.name}")
                fixed_any = True
            if not m_obj.data.materials or any(m is None for m in m_obj.data.materials):
                fallback_mat = get_permanent_pbr_material("stone", profile=prof, mat_name=f"AutoRepair_{m_obj.name}")
                if not m_obj.data.materials:
                    m_obj.data.materials.append(fallback_mat)
                else:
                    for idx, m in enumerate(m_obj.data.materials):
                        if m is None:
                            m_obj.data.materials[idx] = fallback_mat
                repair_log.append(f"Attempt {attempts}: Assigned permanent PBR fallback material on {m_obj.name}")
                fixed_any = True

        # Targeted Level 2 repair: run structural auto_repair on building collections
        for col in building_collections:
            res = auto_repair(col)
            if res["repaired_count"] > 0:
                repair_log.extend(f"Attempt {attempts} ({col.name}): {r}" for r in res["repairs"])
                fixed_any = True

        # Targeted Level 3 repair: seat floating vegetation or armatures down onto terrain surface
        terrain_obj = terrain if isinstance(terrain, bpy.types.Object) else next(
            (o for o in scene.objects if o.type == "MESH" and (o.get("atelier_terrain") or "terrain" in o.name.lower())),
            None,
        )
        t_sampler = terrain if terrain is not None else terrain_obj
        for d in report["level_3_environment"]["defects"]:
            obj_name = d.get("object")
            obj = scene.objects.get(obj_name) if obj_name else None
            if obj is not None and d["check"] in ("floating_vegetation", "ungrounded_character"):
                gz = _raycast_or_sample_z(t_sampler, obj.matrix_world.translation.x, obj.matrix_world.translation.y)
                targets = [c for c in scene.objects if c.type == "MESH" and c.find_armature() == obj] if obj.type == "ARMATURE" else ([obj] + [c for c in obj.children_recursive if c.type == "MESH"])
                bmin, _, _ = _bounds_for_objects(targets)
                delta = bmin.z - gz
                if abs(delta) > 0.02:
                    obj.location.z -= delta
                    bpy.context.view_layer.update()
                    repair_log.append(f"Attempt {attempts}: Seated {obj.name} by {-delta:.3f}m onto ground")
                    fixed_any = True

        if not fixed_any:
            break
        report = _run_three_levels()

    passed = len(report["all_defects"]) == 0
    if passed and not repair_log:
        status = "approved"
    elif passed:
        status = "repaired_and_approved"
    else:
        status = "rejected_escalate_manual"

    return {
        "passed": passed,
        "status": status,
        "attempts": attempts,
        "max_retries": int(max_retries),
        "repairs": repair_log,
        **report,
    }


def _mean_luma_grid(image_path, size=(64, 36)):
    with Image.open(image_path) as im:
        rgb = im.convert("RGB").resize(size, Image.Resampling.BILINEAR)
        return [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in rgb.getdata()]


def inspect_temporal_flicker(
    frame_paths, *, impact_frames=(), frame_numbers=None, cut_frames=(),
    max_luma_jump=0.18, max_flicker_ratio=0.15,
):
    """Screen for transient luminance changes within a shot; not motion-compensated."""
    paths = [Path(p) for p in frame_paths]
    numbers = list(range(1, len(paths) + 1)) if frame_numbers is None else list(frame_numbers)
    if len(numbers) != len(paths) or any(b <= a for a, b in zip(numbers, numbers[1:])):
        raise ValueError("Frame numbers must be strictly increasing and match paths")
    missing = [str(p) for p in paths if not p.is_file()]
    if missing or len(paths) < 3:
        return {"passed": False, "status": "insufficient_evidence",
                "frames_checked": 0, "missing_frames": missing,
                "flicker_events": [], "flicker_ratio": 0.0}
    exempt = {int(f) + d for f in impact_frames for d in (-1, 0, 1, 2)}
    cuts = set(cut_frames)
    try:
        grids = [_mean_luma_grid(p) for p in paths]
    except (OSError, ValueError) as exc:
        return {"passed": False, "status": "unreadable_frame", "error": str(exc),
                "frames_checked": 0, "flicker_events": [], "flicker_ratio": 0.0}
    events, deltas = [], []
    for i in range(1, len(grids) - 1):
        if (numbers[i] in exempt or numbers[i] in cuts or numbers[i+1] in cuts
                or numbers[i] - numbers[i-1] != numbers[i+1] - numbers[i]):
            continue
        a, b, c = grids[i-1:i+2]
        # A global brightness reversal distinguishes flashes from sustained changes.
        before = (sum(b) - sum(a)) / (255.0 * len(b))
        after = (sum(c) - sum(b)) / (255.0 * len(b))
        delta = min(abs(before), abs(after)) if before * after < 0 else 0.0
        deltas.append(delta)
        if delta > max_luma_jump:
            events.append({"frame_index": numbers[i], "file": paths[i].name,
                           "luma_delta": round(delta, 4)})
    ratio = len(events) / max(1, len(deltas))
    passed = bool(deltas) and ratio <= max_flicker_ratio and not any(
        e["luma_delta"] > max_luma_jump * 1.5 for e in events)
    return {"passed": passed, "status": "screened" if deltas else "insufficient_evidence",
            "frames_checked": len(paths), "eligible_frames": len(deltas),
            "mean_luma_delta": round(sum(deltas)/max(1, len(deltas)), 4),
            "max_luma_delta": round(max(deltas, default=0.0), 4),
            "flicker_ratio": round(ratio, 4), "exempt_impact_frames": sorted(exempt),
            "flicker_events": events[:12]}
