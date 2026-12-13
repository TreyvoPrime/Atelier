"""Procedural Vegetation Forge: instancing, branching, harmonization, clustering, ecosystem logic, wind sway, and LOD."""
from math import cos, pi, radians, sin
from pathlib import Path
from random import Random

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
import numpy as np

from forge.components import _assign_box_uvs
from geometry.importers import load_objects
from studio.art_direction import resolve_profile
from studio.material_studio import apply_profile_to_scene_materials, classify_material_region, create_material
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


NATURE_REL = "Stylized Nature MegaKit[Standard]/FBX"

SPECIES_FILES = {
    "deciduous": [f"{NATURE_REL}/CommonTree_1.fbx", f"{NATURE_REL}/CommonTree_2.fbx", f"{NATURE_REL}/CommonTree_3.fbx"],
    "conifer": [f"{NATURE_REL}/Pine_1.fbx", f"{NATURE_REL}/Pine_2.fbx", f"{NATURE_REL}/Pine_3.fbx"],
    "twisted": [f"{NATURE_REL}/TwistedTree_1.fbx", f"{NATURE_REL}/TwistedTree_2.fbx"],
    "dead_tree": [f"{NATURE_REL}/DeadTree_1.fbx"],
    "bush": [f"{NATURE_REL}/Bush_Common.fbx", f"{NATURE_REL}/Bush_Common_Flowers.fbx"],
    "grass": [f"{NATURE_REL}/Grass_Common_Short.fbx", f"{NATURE_REL}/Grass_Wispy_Short.fbx"],
    "flower": [f"{NATURE_REL}/Flower_3_Group.fbx", f"{NATURE_REL}/Flower_4_Group.fbx"],
    "mushroom": [f"{NATURE_REL}/Mushroom_Common.fbx"],
}


_SPECIES_FOLIAGE_PALETTE = {
    "deciduous": (0.18, 0.42, 0.12, 1.0),
    "sapling": (0.24, 0.50, 0.14, 1.0),
    "conifer": (0.09, 0.25, 0.11, 1.0),
    "twisted": (0.22, 0.34, 0.14, 1.0),
    "dead_tree": (0.26, 0.20, 0.14, 1.0),
    "bush": (0.19, 0.40, 0.13, 1.0),
    "fern": (0.14, 0.44, 0.14, 1.0),
    "vine": (0.16, 0.38, 0.12, 1.0),
    "grass": (0.24, 0.46, 0.14, 1.0),
    "flower": (0.82, 0.42, 0.56, 1.0),
    "mushroom": (0.68, 0.54, 0.38, 1.0),
}

_SEASON_FOLIAGE_SHIFT = {
    "spring": (0.94, 1.12, 0.90),
    "summer": (1.00, 1.00, 1.00),
    "autumn": (1.68, 0.78, 0.45),
    "winter": (0.72, 0.78, 0.88),
}


def _dna_profile_and_shift(visual_dna=None, profile=None, season="summer"):
    if profile is None and visual_dna is not None:
        prof_dict = visual_dna.to_art_direction_profile() if hasattr(visual_dna, "to_art_direction_profile") else resolve_profile("stylized_fantasy")
    else:
        prof_dict = profile or resolve_profile("stylized_fantasy")
    dna_data = visual_dna.data if (visual_dna is not None and hasattr(visual_dna, "data")) else (visual_dna or {})
    shift = list(_SEASON_FOLIAGE_SHIFT.get(season, (1.0, 1.0, 1.0)))
    # Preserve conifer evergreens in autumn/winter while allowing frosty/muted tones
    palette = dna_data.get("color_palette", {})
    foliage_dna = palette.get("foliage")
    return prof_dict, shift, foliage_dna


def _seasonal_species_color(species, season="summer", visual_dna=None, seed=42):
    base = list(_SPECIES_FOLIAGE_PALETTE.get(species, (0.20, 0.42, 0.13, 1.0)))
    _, shift, dna_fol = _dna_profile_and_shift(visual_dna=visual_dna, season=season)
    rng = Random(seed)
    jitter = rng.uniform(0.92, 1.08)
    if species == "conifer" and season == "autumn":
        shift = [0.92, 0.96, 0.92]
    elif species == "flower":
        shift = [1.0, 1.0, 1.0]
    col = [max(0.02, min(0.95, base[i] * shift[i] * jitter)) for i in range(3)]
    if dna_fol is not None and species not in ("flower", "mushroom", "dead_tree") and season == "summer":
        col = [round(col[i] * 0.70 + float(dna_fol[i]) * 0.30, 4) for i in range(3)]
    return (col[0], col[1], col[2], 1.0)


def _add_tapered_limb(bm, points, radii, radial_segs=7, mat_index=0):
    rings = []
    for idx, (pt, rad) in enumerate(zip(points, radii)):
        if idx < len(points) - 1:
            tangent = (points[idx + 1] - pt).normalized()
        else:
            tangent = (pt - points[idx - 1]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side_a = tangent.cross(ref).normalized()
        side_b = tangent.cross(side_a).normalized()
        ring = []
        for s in range(radial_segs):
            ang = 2.0 * pi * (s / radial_segs)
            off = side_a * (cos(ang) * rad) + side_b * (sin(ang) * rad)
            ring.append(bm.verts.new(pt + off))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(radial_segs):
            ns = (s + 1) % radial_segs
            f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
            f.material_index = mat_index
    # Cap tip
    if len(rings[-1]) >= 3:
        cap = bm.faces.new(rings[-1])
        cap.material_index = mat_index


def build_procedural_tree(
    species="deciduous",
    *,
    age=1.0,
    season="summer",
    seed=42,
    profile=None,
    visual_dna=None,
    lod=0,
):
    """Construct an articulated multi-branching 3D procedural tree with UVs, bark, and seasonal foliage clusters."""
    prof, _, _ = _dna_profile_and_shift(visual_dna=visual_dna, profile=profile, season=season)
    rng = Random(seed)
    scale_age = max(0.35, min(1.5, float(age)))
    bm = bmesh.new()

    bark_tone = 0.85 if species != "dead_tree" else 0.72
    trunk_mat = create_material(
        f"ProcVeg_{species}_{seed}_Bark",
        "bark",
        (0.26 * bark_tone, 0.16 * bark_tone, 0.10 * bark_tone, 1.0),
        prof,
    )
    leaf_col = _seasonal_species_color(species, season=season, visual_dna=visual_dna, seed=seed)
    leaf_mat = create_material(f"ProcVeg_{species}_{season}_{seed}_Leaf", "foliage", leaf_col, prof)

    rad_segs = 8 if lod == 0 else (6 if lod == 1 else 4)
    trunk_h = (3.4 if species != "conifer" else 4.6) * scale_age * rng.uniform(0.88, 1.15)
    base_r = (0.28 if species != "conifer" else 0.22) * scale_age
    lean_x = rng.uniform(-0.28, 0.28) if species != "twisted" else rng.uniform(-0.65, 0.65)
    lean_y = rng.uniform(-0.28, 0.28) if species != "twisted" else rng.uniform(-0.65, 0.65)

    trunk_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((lean_x * 0.2, lean_y * 0.2, trunk_h * 0.28)),
        Vector((lean_x * 0.65, lean_y * 0.65, trunk_h * 0.62)),
        Vector((lean_x, lean_y, trunk_h)),
    ]
    trunk_rads = [base_r * 1.25, base_r * 0.78, base_r * 0.52, base_r * 0.18]
    _add_tapered_limb(bm, trunk_pts, trunk_rads, radial_segs=rad_segs, mat_index=0)

    # Branch growth hierarchy & canopy attachment tips
    canopy_centers = []
    if species == "conifer":
        tiers = 5 if lod == 0 else 3
        for t_idx in range(tiers):
            frac = 0.28 + 0.65 * (t_idx / max(1, tiers - 1))
            z = trunk_h * frac
            tier_r = (1.65 - frac * 1.15) * scale_age
            boughs = 5 if lod == 0 else 4
            for b in range(boughs):
                ang = (2.0 * pi * b / boughs) + t_idx * 0.6 + rng.uniform(-0.2, 0.2)
                bx = trunk_pts[2].x * frac + cos(ang) * tier_r
                by = trunk_pts[2].y * frac + sin(ang) * tier_r
                p0 = Vector((trunk_pts[2].x * frac * 0.4, trunk_pts[2].y * frac * 0.4, z))
                p1 = Vector((bx * 0.65, by * 0.65, z - 0.18 * scale_age))
                p2 = Vector((bx, by, z - 0.25 * scale_age))
                _add_tapered_limb(bm, [p0, p1, p2], [base_r * 0.26, base_r * 0.14, base_r * 0.05], radial_segs=max(4, rad_segs - 2), mat_index=0)
                if season != "winter" or species == "conifer":
                    canopy_centers.append((p1.lerp(p2, 0.55), 0.72 * tier_r + 0.35))
        canopy_centers.append((trunk_pts[-1] + Vector((0, 0, 0.35 * scale_age)), 0.55 * scale_age))
    else:
        num_boughs = 4 if species != "sapling" else 2
        if lod >= 2:
            num_boughs = 3
        for b in range(num_boughs):
            ang = (2.0 * pi * b / num_boughs) + rng.uniform(-0.35, 0.35)
            start_pt = trunk_pts[2].lerp(trunk_pts[3], rng.uniform(0.1, 0.85))
            reach = rng.uniform(1.05, 1.75) * scale_age
            mid_pt = start_pt + Vector((cos(ang) * reach * 0.55, sin(ang) * reach * 0.55, rng.uniform(0.45, 0.85) * scale_age))
            tip_pt = start_pt + Vector((cos(ang) * reach, sin(ang) * reach, rng.uniform(0.85, 1.45) * scale_age))
            _add_tapered_limb(bm, [start_pt, mid_pt, tip_pt], [base_r * 0.38, base_r * 0.20, base_r * 0.08], radial_segs=max(4, rad_segs - 2), mat_index=0)
            canopy_centers.append((tip_pt, rng.uniform(0.75, 1.05) * scale_age))
            # Secondary twigs
            if lod == 0:
                for sub in (-0.65, 0.65):
                    sub_ang = ang + sub
                    sub_tip = mid_pt + Vector((cos(sub_ang) * 0.8 * scale_age, sin(sub_ang) * 0.8 * scale_age, 0.6 * scale_age))
                    _add_tapered_limb(bm, [mid_pt, sub_tip], [base_r * 0.18, base_r * 0.05], radial_segs=4, mat_index=0)
                    canopy_centers.append((sub_tip, rng.uniform(0.55, 0.82) * scale_age))
        canopy_centers.append((trunk_pts[-1] + Vector((0, 0, 0.55 * scale_age)), 0.95 * scale_age))

    if species != "dead_tree" and not (species == "deciduous" and season == "winter"):
        subdiv = 2 if lod == 0 else 1
        for c_pt, c_rad in canopy_centers:
            if species == "conifer":
                res = bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    segments=6 if lod > 0 else 8,
                    radius1=c_rad * 0.95,
                    radius2=0.12 * scale_age,
                    depth=max(0.5, c_rad * 1.15),
                    matrix=Matrix.Translation(c_pt) @ Euler((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(0, 6.28))).to_matrix().to_4x4(),
                )
            else:
                sx, sy, sz = rng.uniform(0.85, 1.18), rng.uniform(0.85, 1.18), rng.uniform(0.68, 0.92)
                rot = Euler((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 6.28))).to_matrix().to_4x4()
                res = bmesh.ops.create_icosphere(
                    bm,
                    subdivisions=subdiv,
                    radius=max(0.28, c_rad),
                    matrix=Matrix.Translation(c_pt) @ rot @ Matrix.Diagonal((sx, sy, sz, 1.0)),
                )
            for v in res["verts"]:
                if species != "conifer":
                    v.co += Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.06))) * c_rad
                for f in v.link_faces:
                    f.material_index = 1

    _assign_box_uvs(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"ProcVeg_{species}_{season}_{seed}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(trunk_mat)
    mesh.materials.append(leaf_mat)
    obj = bpy.data.objects.new(mesh.name, mesh)
    harmonize_vegetation_object(obj, visual_dna=visual_dna, species=species, season=season)
    return obj


def build_procedural_shrub(species="bush", *, season="summer", seed=42, profile=None, visual_dna=None):
    """Construct organic foliage shrubs, ferns, or hanging vines."""
    prof, _, _ = _dna_profile_and_shift(visual_dna=visual_dna, profile=profile, season=season)
    rng = Random(seed)
    bm = bmesh.new()
    stem_mat = create_material(f"ProcVeg_{species}_{seed}_Stem", "bark", (0.24, 0.17, 0.10, 1.0), prof)
    leaf_mat = create_material(f"ProcVeg_{species}_{season}_{seed}_Leaf", "foliage", _seasonal_species_color(species, season=season, visual_dna=visual_dna, seed=seed), prof)

    if species == "fern":
        for i in range(7):
            ang = 2.0 * pi * (i / 7.0) + rng.uniform(-0.2, 0.2)
            ca, sa = cos(ang), sin(ang)
            pts = [
                bm.verts.new((ca * 0.04, sa * 0.04, 0.05)),
                bm.verts.new((ca * 0.35 - sa * 0.10, sa * 0.35 + ca * 0.10, 0.42)),
                bm.verts.new((ca * 0.72, sa * 0.72, 0.28)),
                bm.verts.new((ca * 0.35 + sa * 0.10, sa * 0.35 - ca * 0.10, 0.40)),
            ]
            f = bm.faces.new(pts)
            f.material_index = 1
    else:
        for lobe in range(4):
            off = Vector((rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28), rng.uniform(0.25, 0.48)))
            res = bmesh.ops.create_icosphere(
                bm,
                subdivisions=1,
                radius=rng.uniform(0.32, 0.48),
                matrix=Matrix.Translation(off) @ Matrix.Diagonal((1.0, 1.0, 0.78, 1.0)),
            )
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = 1

    _assign_box_uvs(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"ProcVeg_{species}_{season}_{seed}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(stem_mat)
    mesh.materials.append(leaf_mat)
    obj = bpy.data.objects.new(mesh.name, mesh)
    harmonize_vegetation_object(obj, visual_dna=visual_dna, species=species, season=season)
    return obj


def build_procedural_groundcover(species="grass", *, season="summer", seed=42, profile=None, visual_dna=None):
    """Construct tufted 3D grass blades, flowers, or mushroom clusters."""
    prof, _, _ = _dna_profile_and_shift(visual_dna=visual_dna, profile=profile, season=season)
    rng = Random(seed)
    bm = bmesh.new()
    stem_mat = create_material(f"ProcVeg_{species}_{seed}_Stem", "foliage", (0.20, 0.38, 0.12, 1.0), prof)
    cap_mat = create_material(f"ProcVeg_{species}_{season}_{seed}_Accent", "foliage", _seasonal_species_color(species, season=season, visual_dna=visual_dna, seed=seed), prof)

    if species == "mushroom":
        for off_x, off_y, sc in ((0.0, 0.0, 1.0), (0.14, 0.08, 0.7), (-0.11, 0.06, 0.55)):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.03 * sc, radius2=0.02 * sc, depth=0.18 * sc, matrix=Matrix.Translation((off_x, off_y, 0.09 * sc)))
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.09 * sc, matrix=Matrix.Translation((off_x, off_y, 0.19 * sc)) @ Matrix.Diagonal((1.0, 1.0, 0.55, 1.0)))
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = 1
    else:
        blades = 6 if species == "grass" else 4
        for idx in range(blades):
            ang = 2.0 * pi * (idx / blades) + rng.uniform(-0.25, 0.25)
            ox, oy = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)
            ca, sa = cos(ang), sin(ang)
            h = rng.uniform(0.28, 0.52)
            v0 = bm.verts.new((ox - sa * 0.03, oy + ca * 0.03, 0.0))
            v1 = bm.verts.new((ox + sa * 0.03, oy - ca * 0.03, 0.0))
            v2 = bm.verts.new((ox + ca * 0.14, oy + sa * 0.14, h))
            f = bm.faces.new((v0, v1, v2))
            f.material_index = 1 if species == "grass" else 0
            if species == "flower":
                res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.075, matrix=Matrix.Translation((ox + ca * 0.14, oy + sa * 0.14, h + 0.02)) @ Matrix.Diagonal((1.0, 1.0, 0.5, 1.0)))
                for v in res["verts"]:
                    for f in v.link_faces:
                        f.material_index = 1

    _assign_box_uvs(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"ProcVeg_{species}_{season}_{seed}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(stem_mat)
    mesh.materials.append(cap_mat)
    obj = bpy.data.objects.new(mesh.name, mesh)
    harmonize_vegetation_object(obj, visual_dna=visual_dna, species=species, season=season)
    return obj


def harmonize_vegetation_object(
    obj,
    visual_dna=None,
    *,
    species="deciduous",
    season="summer",
    foliage_tint=None,
    wind_strength=0.35,
):
    """Standardize foliage translucency, bark roughness, color harmony, and wind metadata on a vegetation asset."""
    if obj is None or obj.type != "MESH" or obj.data is None:
        return {"harmonized": False, "reason": "not_mesh"}

    prof, _, _ = _dna_profile_and_shift(visual_dna=visual_dna, season=season)
    target_leaf = tuple(foliage_tint) if foliage_tint else _seasonal_species_color(species, season=season, visual_dna=visual_dna)
    updated = []
    for idx, mat in enumerate(obj.data.materials):
        if mat is None:
            continue
        cls_info = classify_material_region(mat)
        m_class = cls_info["material_class"]
        low = mat.name.lower()
        is_leaf = m_class in ("foliage", "grass", "vegetation") or any(k in low for k in ("leaf", "leaves", "foliage", "canopy", "needle", "frond", "bush", "flower"))
        is_bark = m_class in ("bark", "wood") or any(k in low for k in ("bark", "trunk", "wood", "branch", "stem")) or (not is_leaf and idx == 0 and len(obj.data.materials) >= 2)

        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            if is_leaf and not is_bark:
                # Preserve species & season differentiation while unifying roughness & translucent foliage bounce
                has_tex = any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes)
                if not has_tex:
                    cur = list(mat.get("atelier_orig_color", bsdf.inputs["Base Color"].default_value)[:4])
                    blended = [round(float(cur[i]) * 0.35 + float(target_leaf[i]) * 0.65, 4) for i in range(3)] + [1.0]
                    mat.diffuse_color = tuple(blended)
                    mat["atelier_orig_color"] = blended
                    bsdf.inputs["Base Color"].default_value = tuple(blended)
                    for rnode in mat.node_tree.nodes:
                        if rnode.type == "VALTORGB" and len(rnode.color_ramp.elements) >= 2:
                            rnode.color_ramp.elements[0].color = (blended[0] * 0.58, blended[1] * 0.58, blended[2] * 0.62, 1.0)
                            rnode.color_ramp.elements[-1].color = tuple(blended)
                if "Roughness" in bsdf.inputs:
                    bsdf.inputs["Roughness"].default_value = max(0.48, min(0.84, bsdf.inputs["Roughness"].default_value))
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.28
                if "Subsurface Weight" in bsdf.inputs:
                    bsdf.inputs["Subsurface Weight"].default_value = 0.28
                mat["atelier_veg_role"] = "foliage"
            else:
                if "Roughness" in bsdf.inputs:
                    bsdf.inputs["Roughness"].default_value = max(0.76, bsdf.inputs["Roughness"].default_value)
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.20
                mat["atelier_veg_role"] = "bark"
        else:
            if is_leaf and not is_bark:
                mat.diffuse_color = tuple(target_leaf)
                mat["atelier_orig_color"] = list(target_leaf)
                mat["atelier_veg_role"] = "foliage"
                apply_profile_to_scene_materials(prof)
        updated.append(mat.name)

    obj["atelier_veg_harmonized"] = True
    obj["atelier_species"] = species
    obj["atelier_season"] = season
    obj["atelier_wind_strength"] = float(wind_strength)
    return {"harmonized": True, "object": obj.name, "materials": updated, "season": season}


def extract_vegetation_parts(source_path, *, output_dir=None):
    """Non-destructively separate trunk/branch structure from canopy foliage clusters for modular recombination."""
    src = Path(source_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Vegetation asset not found: {src}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    meshes = [o for o in load_objects(src) if o.type == "MESH" and len(o.data.polygons) > 0]
    if not meshes:
        return {"source": str(src), "extractable": False, "parts": []}

    out_root = Path(output_dir) if output_dir else Path("build") / "extracted_vegetation" / src.stem
    out_root.mkdir(parents=True, exist_ok=True)
    parts = []
    for o_idx, obj in enumerate(meshes):
        # Split by material slot so bark and foliage clusters stay distinct modular pieces
        if len(obj.data.materials) > 1:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.mesh.separate(type="MATERIAL")
            sub_objs = [o for o in bpy.context.selected_objects if o.type == "MESH"]
        else:
            sub_objs = [obj]
        for s_idx, sub in enumerate(sub_objs):
            mname = sub.data.materials[0].name.lower() if sub.data.materials and sub.data.materials[0] else ""
            role = "foliage_cluster" if any(k in mname for k in ("leaf", "foliage", "canopy")) or s_idx > 0 else "trunk_structure"
            sub["atelier_veg_part_role"] = role
            part_path = out_root / f"{src.stem}_{role}_{o_idx}_{s_idx}.blend"
            bpy.data.libraries.write(str(part_path), {sub, sub.data}, fake_user=True)
            parts.append({"role": role, "blend_path": str(part_path), "faces": len(sub.data.polygons)})

    return {"source": str(src), "extractable": len(parts) > 1, "parts": parts}


def _procedural_fallback_template(species, profile, *, season="summer", visual_dna=None, seed=42):
    """Build articulated procedural stylized foliage prototypes when external asset packs are absent."""
    if species in ("deciduous", "conifer", "twisted", "dead_tree", "sapling"):
        return [build_procedural_tree(species, season=season, seed=seed, profile=profile, visual_dna=visual_dna)]
    if species in ("bush", "fern", "vine"):
        return [build_procedural_shrub(species, season=season, seed=seed, profile=profile, visual_dna=visual_dna)]
    return [build_procedural_groundcover(species, season=season, seed=seed, profile=profile, visual_dna=visual_dna)]


def _load_veg_templates(species_list, profile, *, season="summer", visual_dna=None, seed=42):
    cache = {}
    root = None
    tex_idx = {}
    try:
        root = resolve_asset_root()
        tex_idx = build_texture_index(root)
    except ValueError:
        root = None

    for sp in species_list:
        files = SPECIES_FILES.get(sp, [])
        loaded_variants = []
        if root is not None:
            for rel in files:
                path = (root / rel).resolve()
                if path.is_file():
                    objs = [o for o in load_objects(path) if o.type == "MESH"]
                    for o in objs:
                        for parent in list(o.users_collection):
                            parent.objects.unlink(o)
                        harmonize_vegetation_object(o, visual_dna=visual_dna, species=sp, season=season)
                    if objs:
                        loaded_variants.append(objs)
        if not loaded_variants:
            for v_idx in range(2):
                loaded_variants.append(
                    _procedural_fallback_template(sp, profile, season=season, visual_dna=visual_dna, seed=seed + v_idx * 13)
                )
        cache[sp] = loaded_variants

    if tex_idx:
        relink_images(tex_idx)
    apply_profile_to_scene_materials(profile)
    return cache


def _point_in_exclusion(x, y, exclusion_zones):
    for zone in exclusion_zones or ():
        if "polygon" in zone:
            pts = zone["polygon"]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            pad = float(zone.get("clearance", 1.5))
            if min(xs) - pad <= x <= max(xs) + pad and min(ys) - pad <= y <= max(ys) + pad:
                return True
        else:
            cx, cy = float(zone.get("center_x", 0.0)), float(zone.get("center_y", 0.0))
            rad = float(zone.get("radius", 3.0))
            if (x - cx) ** 2 + (y - cy) ** 2 <= rad ** 2:
                return True
    return False


def populate_vegetation(
    heightfield,
    slope_deg,
    water_mask,
    road_mask,
    biome_res,
    spec,
    coords,
    collection,
    *,
    exclusion_zones=(),
    camera_pos=None,
    hardware_mode="desktop",
    frame_count=1,
    fps=12,
    season=None,
    visual_dna=None,
    clearings=(),
    wind_direction_deg=25.0,
):
    """Scatter instanced, collision-cleared, biome- & ecosystem-aware vegetation with wind wave & LOD."""
    v_cfg = spec.data.get("vegetation", {})
    if not v_cfg.get("enabled", True):
        return {"placed": 0, "trees": 0, "shrubs": 0, "groundcover": 0, "lod_culled": 0}

    profile = resolve_profile(spec.data["production"].get("art_direction", "stylized_fantasy"))
    active_season = season or v_cfg.get("season", "summer")
    seed = int(spec.data["identity"]["seed"]) + 505
    rng = Random(seed)

    # Determine species pool from active biomes
    from terrain.biomes import BUILTIN_BIOMES
    species_pool = set()
    for bid in biome_res["biome_ids"]:
        if bid in BUILTIN_BIOMES:
            species_pool.update(BUILTIN_BIOMES[bid]["species_palette"])
    if not species_pool:
        species_pool = {"deciduous", "bush", "grass"}

    templates = _load_veg_templates(
        sorted(species_pool),
        profile,
        season=active_season,
        visual_dna=visual_dna,
        seed=seed,
    )

    density = float(v_cfg.get("density", 0.7))
    hw_scale = 0.45 if hardware_mode == "portable" else (1.25 if hardware_mode == "cinematic" else 1.0)
    area_ha = (coords.width * coords.length) / 10000.0
    max_trees = int(round(95 * area_ha * density * hw_scale))
    max_shrubs = int(round(75 * area_ha * density * hw_scale))
    max_ground = int(round(110 * area_ha * density * hw_scale))

    lod_dist = float(spec.data["production"].get("lod_distance_m", 45.0))
    road_pad_m = float(v_cfg.get("road_clearance_m", 2.5))
    wind_strength = float(v_cfg.get("wind_strength", 0.35))
    clustering = float(v_cfg.get("clustering", 0.6))

    # Generate cluster centers for natural groves
    clusters = [
        (rng.uniform(-coords.width * 0.44, coords.width * 0.44), rng.uniform(-coords.length * 0.44, coords.length * 0.44))
        for _ in range(max(4, int(10 * area_ha)))
    ]

    placed_xy = []
    stats = {"placed": 0, "trees": 0, "shrubs": 0, "groundcover": 0, "lod_culled": 0, "species_used": sorted(templates.keys())}

    def _grid_sample(mask, lx, ly):
        u, v = coords.local_to_grid(lx, ly)
        return float(mask[int(round(v)), int(round(u))])

    def _place_category(target_count, species_choices, dens_map, min_spacing, scale_range, cat_key, is_detail=False):
        avail = [sp for sp in species_choices if sp in templates]
        if not avail or target_count <= 0:
            return
        attempts = target_count * 6
        for idx in range(attempts):
            if stats[cat_key] >= target_count:
                break
            if rng.random() < clustering and clusters:
                cx, cy = rng.choice(clusters)
                lx = cx + rng.gauss(0.0, 9.0)
                ly = cy + rng.gauss(0.0, 9.0)
                if abs(lx) > coords.width * 0.47 or abs(ly) > coords.length * 0.47:
                    continue
            else:
                lx = rng.uniform(-coords.width * 0.47, coords.width * 0.47)
                ly = rng.uniform(-coords.length * 0.47, coords.length * 0.47)

            if _point_in_exclusion(lx, ly, list(exclusion_zones) + list(v_cfg.get("exclusion_zones", [])) + list(clearings)):
                continue
            if _grid_sample(water_mask, lx, ly) > 0.08:
                continue
            if _grid_sample(road_mask, lx, ly) > 0.05:
                continue

            h, normal = coords.sample_height_and_normal(heightfield, lx, ly)
            slp = _grid_sample(slope_deg, lx, ly)
            if slp > (26.0 if cat_key == "trees" else 32.0):
                continue

            local_d = _grid_sample(dens_map, lx, ly)
            # Canopy undergrowth ecology: mushrooms/ferns thrive near trees; sun flowers prefer open ground
            near_tree = any((lx - px) ** 2 + (ly - py) ** 2 < 16.0 for px, py in placed_xy)
            if cat_key == "groundcover" and near_tree:
                local_d = min(1.0, local_d * 1.35)
            if rng.random() > local_d:
                continue

            if min_spacing > 0 and any((lx - px) ** 2 + (ly - py) ** 2 < min_spacing ** 2 for px, py in placed_xy):
                continue

            # Camera distance LOD reduction for fine groundcover
            if is_detail and camera_pos is not None:
                cam_d = ((lx - camera_pos[0]) ** 2 + (ly - camera_pos[1]) ** 2) ** 0.5
                if cam_d > lod_dist:
                    stats["lod_culled"] += 1
                    continue

            sp = rng.choice(avail)
            variant_objs = rng.choice(templates[sp])
            scl = rng.uniform(*scale_range)
            rot_z = rng.uniform(0, 360)

            anchor = bpy.data.objects.new(f"Veg_{cat_key}_{stats[cat_key]:03d}", None)
            collection.objects.link(anchor)
            anchor.location = (lx, ly, h - 0.05)
            anchor.rotation_euler.z = radians(rot_z)
            anchor.scale = (scl, scl, scl)
            anchor["atelier_vegetation"] = cat_key
            anchor["atelier_species"] = sp

            for tmpl in variant_objs:
                inst = bpy.data.objects.new(f"{anchor.name}_{tmpl.name}", tmpl.data)
                inst.location = tmpl.location.copy()
                inst.rotation_euler = tmpl.rotation_euler.copy()
                inst.scale = tmpl.scale.copy()
                collection.objects.link(inst)
                inst.parent = anchor

            if frame_count > 1 and wind_strength > 0:
                amp = radians((0.7 if cat_key == "trees" else 1.2) * wind_strength)
                wx, wy = cos(radians(wind_direction_deg)), sin(radians(wind_direction_deg))
                phase = ((lx * wx + ly * wy) * 0.32) % 6.28
                for fr in range(1, frame_count + 1, max(1, fps // 4)):
                    t = (fr - 1) / max(1, fps)
                    anchor.rotation_euler.x = amp * sin(t * 1.8 + phase)
                    anchor.rotation_euler.y = amp * 0.6 * cos(t * 1.4 + phase)
                    anchor.keyframe_insert("rotation_euler", frame=fr)
                anchor.rotation_euler.x = 0.0
                anchor.rotation_euler.y = 0.0

            if cat_key == "trees":
                placed_xy.append((lx, ly))
            stats[cat_key] += 1
            stats["placed"] += 1

    _place_category(max_trees, ("deciduous", "conifer", "twisted", "dead_tree"), biome_res["tree_density_map"], 3.2, (0.85, 1.35), "trees", is_detail=False)
    _place_category(max_shrubs, ("bush",), biome_res["shrub_density_map"], 1.5, (0.75, 1.15), "shrubs", is_detail=False)
    _place_category(max_ground, ("grass", "flower", "mushroom"), biome_res["grass_density_map"], 0.0, (0.35, 0.72), "groundcover", is_detail=True)
    return stats
