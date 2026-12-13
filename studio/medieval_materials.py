"""Manifest-backed architectural surfaces for Blender and Atelier."""
import argparse
import json
from pathlib import Path

import bpy

from studio.rose_assets import resolve_asset_root
from studio.shading import stylize_material

MAPS = ("BaseColor", "NormalGL", "Roughness", "Height", "AO", "Metallic")
# One repeat in meters, followed by tangent-normal strength.
SURFACES = {
    "Castle_Limestone": ("stone", 2.4, .28),
    "Weathered_Stone": ("stone", 2.1, .34),
    "Red_Brick": ("stone", 1.8, .31),
    "Cobblestone": ("road", 1.8, .38),
    "Palace_Marble": ("stone", 2.2, .13),
    "Ivory_Plaster": ("plaster", 2.7, .19),
    "Dark_Oak_Planks": ("wood", 1.8, .31),
    "Weathered_Timber": ("wood", 1.6, .28),
    "Terracotta_Roof": ("roof", 1.7, .33),
    "Slate_Roof": ("roof", 1.7, .33),
    "Packed_Dirt": ("ground", 3.4, .29),
    "Meadow_Grass": ("ground", 3.4, .22),
    "Burgundy_Cloth": ("cloth", 1.4, .17),
    "Aged_Leather": ("prop", 1.3, .18),
    "Antique_Bronze": ("metal", 1.4, .2),
}
PALETTE = {
    "light": "Ivory_Plaster", "plaster": "Ivory_Plaster", "stone": "Castle_Limestone",
    "roof": "Terracotta_Roof", "slate": "Slate_Roof", "road": "Cobblestone",
    "ground": "Meadow_Grass", "wood": "Dark_Oak_Planks", "cloth": "Burgundy_Cloth",
    "gold": "Antique_Bronze",
}


def registry(root):
    root = Path(root).resolve()
    rows = json.loads((root / "manifest.json").read_text(encoding="utf-8-sig"))
    from studio.pbr_library import load_pbr_manifest
    resolved_manifest = load_pbr_manifest(root)
    result = {}
    for row in rows:
        name = row["name"]
        if name in result or name not in SURFACES or set(row["maps"]) != set(MAPS):
            raise ValueError(f"Invalid material registration: {name}")
        missing = []
        resolved_maps = dict(row["maps"])
        fallback_maps = resolved_manifest.get(name, {}).get("maps", {})
        for kind, relative in row["maps"].items():
            path = (root / relative).resolve()
            if not path.is_relative_to(root):
                raise ValueError(f"Texture path leaves pack: {relative}")
            if not path.is_file():
                if kind in fallback_maps and Path(fallback_maps[kind]).is_file():
                    resolved_maps[kind] = fallback_maps[kind]
                elif kind in ("Roughness", "AO") and "ORM" in fallback_maps and Path(fallback_maps["ORM"]).is_file():
                    resolved_maps["ORM"] = fallback_maps["ORM"]
                elif kind == "Metallic":
                    resolved_maps[kind] = None
                else:
                    missing.append(kind)
        if "ORM" in fallback_maps and "ORM" not in resolved_maps and Path(fallback_maps["ORM"]).is_file():
            resolved_maps["ORM"] = fallback_maps["ORM"]
        role, meters, strength = SURFACES[name]
        result[name] = dict(
            row,
            maps=resolved_maps,
            role=role,
            meters_per_repeat=meters,
            normal_strength=strength,
            missing_maps=missing,
        )
    if result.keys() != SURFACES.keys():
        raise ValueError("Incomplete Medieval Materials manifest")
    return result


def make_surface(root, row, anime, quality="preview"):
    name, strength = row["name"], row["normal_strength"]
    if row["missing_maps"]:
        raise ValueError(f"Incomplete texture set for {name}: {row['missing_maps']}")
    if row.get("role") in ("ground", "road"):
        from terrain.materials import build_ground_material

        mat_name = name + (" | Anime" if anime else " | PBR")
        profile = "cinematic_anime" if anime else "realistic_pbr"
        material = build_ground_material(
            name,
            profile=profile,
            quality=quality,
            mat_name=mat_name,
            use_uv=True,
            scale_mult=1.0,
        )
        material["atelier_custom_surface_shader"] = True
        material["atelier_role"] = row["role"]
        material["atelier_pack_entry"] = name
        return material
    material = bpy.data.materials.new(name + (" | Anime" if anime else " | PBR"))
    material.use_nodes = True
    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    images = {}
    for kind, relative in row["maps"].items():
        if not relative:
            continue
        p = Path(relative)
        target = p if p.is_absolute() else (root / p).resolve()
        if not target.is_file():
            continue
        image = bpy.data.images.load(str(target), check_existing=True)
        image.colorspace_settings.name = "sRGB" if kind == "BaseColor" else "Non-Color"
        images[kind] = image
    pbr = nodes.get("Principled BSDF")
    for kind, socket in (("BaseColor", "Base Color"), ("NormalGL", "Normal")):
        if kind not in images:
            continue
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = images[kind]
        links.new(tex.outputs["Color"], pbr.inputs[socket])
    if anime:
        stylize_material(material, role=row["role"], quality=quality)
        pbr = nodes.new("ShaderNodeBsdfPrincipled")
        for node in nodes:
            if node.type == "NORMAL_MAP":
                node.inputs["Strength"].default_value = strength
    else:
        for socket in ("Base Color", "Normal"):
            if pbr.inputs[socket].is_linked:
                nodes.remove(pbr.inputs[socket].links[0].from_node)
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    uv = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeVectorMath")
    mapping.operation = "SCALE"
    mapping.inputs["Scale"].default_value = 1 / row["meters_per_repeat"]
    links.new(uv.outputs["UV"], mapping.inputs[0])
    for node in nodes:
        if node.type == "TEX_IMAGE":
            links.new(mapping.outputs[0], node.inputs["Vector"])
    textures = {}
    for kind, image in images.items():
        tex = nodes.new("ShaderNodeTexImage")
        tex.label = kind
        tex.image = image
        textures[kind] = tex.outputs["Color"]
        links.new(mapping.outputs[0], tex.inputs["Vector"])
    orm_sep = None
    if "ORM" in textures:
        orm_sep = nodes.new("ShaderNodeSeparateColor")
        links.new(textures["ORM"], orm_sep.inputs["Color"])
    ao_sock = textures.get("AO") or (orm_sep.outputs["Red"] if orm_sep is not None else None)
    if "BaseColor" in textures and ao_sock is not None:
        ao = nodes.new("ShaderNodeMixRGB")
        ao.blend_type = "MULTIPLY"
        ao.inputs[0].default_value = .28
        links.new(textures["BaseColor"], ao.inputs[1])
        links.new(ao_sock, ao.inputs[2])
        links.new(ao.outputs[0], pbr.inputs["Base Color"])
    elif "BaseColor" in textures:
        links.new(textures["BaseColor"], pbr.inputs["Base Color"])
    rough_sock = textures.get("Roughness") or (orm_sep.outputs["Green"] if orm_sep is not None else None)
    if rough_sock is not None:
        links.new(rough_sock, pbr.inputs["Roughness"])
    metal_sock = textures.get("Metallic") or (orm_sep.outputs["Blue"] if orm_sep is not None else None)
    if metal_sock is not None:
        links.new(metal_sock, pbr.inputs["Metallic"])
    else:
        pbr.inputs["Metallic"].default_value = 0.0
    if "NormalGL" in textures:
        normal = nodes.new("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value = strength
        links.new(textures["NormalGL"], normal.inputs["Color"])
        if "Height" in textures:
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = .13
            bump.inputs["Distance"].default_value = .028
            links.new(normal.outputs[0], bump.inputs["Normal"])
            links.new(textures["Height"], bump.inputs["Height"])
            links.new(bump.outputs[0], pbr.inputs["Normal"])
        else:
            links.new(normal.outputs[0], pbr.inputs["Normal"])
    if anime:
        cel = output.inputs["Surface"].links[0].from_socket
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = .60
        links.new(pbr.outputs[0], mix.inputs[1])
        links.new(cel, mix.inputs[2])
        links.new(mix.outputs[0], output.inputs["Surface"])
    else:
        links.new(pbr.outputs[0], output.inputs["Surface"])
    material["atelier_custom_surface_shader"] = True
    material["atelier_role"] = row["role"]
    material["atelier_pack_entry"] = name
    return material


def apply_palette(objects, materials, assignments=None):
    """Replace Kit surfaces and project their UV coordinates in local meters."""
    assignments = PALETTE if assignments is None else assignments
    meshes = {}
    for obj in objects:
        if obj.type != "MESH" or " | " not in obj.data.name:
            continue
        shape, role = obj.data.name.split(" | ", 1)
        role = role.split(".", 1)[0]
        if shape not in {"box", "roof", "round", "spire", "leaf"} or role not in assignments:
            continue
        scale = tuple(obj.scale)
        key = obj.data, scale
        if key not in meshes:
            mesh = obj.data.copy()
            mesh.materials.clear()
            mesh.materials.append(materials[assignments[role]])
            uv = mesh.uv_layers.new(name="Atelier meters")
            mesh.uv_layers.active = uv
            uv.active_render = True
            for poly in mesh.polygons:
                # Dominant face axis keeps texel density stable on each plane.
                axis = max(range(3), key=lambda i: abs(poly.normal[i]))
                u, v = ((1, 2), (0, 2), (0, 1))[axis]
                for index in poly.loop_indices:
                    point = mesh.vertices[mesh.loops[index].vertex_index].co
                    uv.data[index].uv = point[u] * abs(scale[u]), point[v] * abs(scale[v])
            meshes[key] = mesh
        obj.data = meshes[key]


def apply_medieval_pack(scene, assignments=None, quality="preview"):
    root = resolve_asset_root() / "Atelier_Medieval_Materials"
    entries = registry(root)
    anime = scene.render.engine == "BLENDER_EEVEE_NEXT"
    palette = PALETTE if assignments is None else assignments
    palette = {role: name for role, name in palette.items() if not entries[name]["missing_maps"]}
    materials = {name: make_surface(root, entries[name], anime, quality)
                 for name in sorted(set(palette.values()))}
    apply_palette(scene.objects, materials, palette)
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.stage.resolve()), use_scripts=False)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 12

    def render(label):
        for frame, shot in ((35, "city"), (220, "market")):
            scene.frame_set(frame)
            scene.render.filepath = str((args.output / f"{shot}-{label}.png").resolve())
            bpy.ops.render.render(write_still=True)

    render("before")
    root = resolve_asset_root() / "Atelier_Medieval_Materials"
    entries = registry(root)
    (args.output / "registry.json").write_text(json.dumps(entries, indent=2), encoding="utf-8")
    materials = {}
    for name, row in entries.items():
        if row["missing_maps"]:
            continue
        make_surface(root, row, False).use_fake_user = True
        materials[name] = make_surface(root, row, True)
        materials[name].use_fake_user = True
    apply_palette(scene.objects, materials, {role: name for role, name in PALETTE.items()
                                            if name in materials} | {"stone": "Palace_Marble"})
    bpy.ops.file.pack_all()
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str((args.output / "medieval-study.blend").resolve()))
    render("after")


if __name__ == "__main__":
    main()

