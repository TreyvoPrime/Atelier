"""Scene-level character illumination and contact controls."""

import json
from math import isfinite

from engine.spec import read


def resolve_integration(world, plan):
    defaults = read("cinematography/integration.json")
    values = defaults.copy()
    for layer in (world, plan):
        overrides = layer.get("integration", {})
        if not isinstance(overrides, dict) or overrides.keys() - defaults.keys():
            raise ValueError("Unknown character integration settings")
        values.update(overrides)
    for key, value in values.items():
        if key == "enabled":
            if type(value) is not bool:
                raise ValueError("Invalid integration switch")
        elif (
            type(value) not in (int, float)
            or not isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError(f"Invalid integration setting {key}")
    return values


def configure(scene, world, plan):
    settings = resolve_integration(world, plan)
    atmosphere = json.loads(scene.get("atelier_atmosphere", "{}"))
    scene["atelier_integration"] = json.dumps(
        dict(settings=settings, atmosphere=atmosphere, location=world.get("id"))
    )
    if settings["enabled"] and scene.render.engine == "BLENDER_EEVEE_NEXT":
        scene.eevee.use_raytracing = True
        share_illumination(scene)
    return settings


def supports(scene, center, reach):
    """Build a local list of evaluated surfaces, excluding actors and atmosphere."""
    import bpy
    from mathutils import Vector

    graph = bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if (
            obj.type != "MESH"
            or obj.hide_render
            or obj.find_armature()
            or not obj.get("walkable", True)
            or obj.name.startswith("Low atmosphere")
        ):
            continue
        ev = obj.evaluated_get(graph)
        matrix = ev.matrix_world
        bounds = [matrix @ Vector(c) for c in ev.bound_box]
        if any(
            min(p[i] for p in bounds) > center[i] + reach
            or max(p[i] for p in bounds) < center[i] - reach
            for i in range(3)
        ):
            continue
        yield ev, matrix.inverted_safe()


def surface_at(candidates, pos, reach):
    from mathutils import Vector

    start = Vector(pos)
    start.z += reach
    best = None
    for obj, inverse in candidates:
        direction = inverse.to_3x3() @ Vector((0, 0, -1))
        hit, point, normal, _ = obj.ray_cast(
            inverse @ start,
            direction.normalized(),
            distance=2 * reach * direction.length,
        )
        if hit and (inverse.to_3x3().transposed() @ normal).normalized().z > 0.55:
            z = (obj.matrix_world @ point).z
            if best is None or z > best:
                best = z
    return best


def ground(scene, pos, reach):
    return surface_at(supports(scene, pos, reach), pos, reach)


def foot_bones(rig):
    import re

    explicit = json.loads(rig.get("foot_bindings", "{}"))
    if explicit:
        return {side: rig.pose.bones[name] for side, name in explicit.items()}
    result = {}
    for bone in rig.pose.bones:
        key = re.sub("[^a-z]", "", bone.name.lower())
        for side, word in (("L", "left"), ("R", "right")):
            if key.endswith(
                (word + "foot", side.lower() + "foot", "foot" + side.lower())
            ):
                result[side] = bone
    return result


def contact_report(scene, rig, tolerance):
    """Sample the sole contact patch on each side, including heel and toe."""
    import bpy

    graph = bpy.context.evaluated_depsgraph_get()
    feet = {
        side: rig.matrix_world @ bone.head for side, bone in foot_bones(rig).items()
    }
    clouds = {side: [] for side in feet} or {"root": []}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render or obj.find_armature() != rig:
            continue
        ev = obj.evaluated_get(graph)
        matrix = ev.matrix_world
        limit = max((p.z for p in feet.values()), default=float("inf")) + 0.12
        for vertex in ev.data.vertices:
            point = matrix @ vertex.co
            if point.z <= limit:
                side = (
                    min(feet, key=lambda k: (feet[k] - point).length_squared)
                    if feet
                    else "root"
                )
                clouds[side].append(point)
    gaps = {}
    for side, points in clouds.items():
        if not points:
            continue
        low = min(points, key=lambda p: p.z)
        surfaces = list(supports(scene, low, 0.55))
        patch = sorted((p for p in points if p.z <= low.z + 0.025), key=lambda p: p.z)
        samples = patch[:: max(1, len(patch) // 32)]
        distances = [
            p.z - z for p in samples if (z := surface_at(surfaces, p, 0.45)) is not None
        ]
        if distances:
            gaps[side] = round(min(distances), 6)
    issue = None
    if len(gaps) != len(clouds):
        issue = "Missing foot support"
    elif any(abs(gap) > tolerance for gap in gaps.values()):
        issue = "Check floating or penetration"
    return {"feet": gaps, "gap_m": min(gaps.values(), default=None), "issue": issue}


def settle(scene, rig, settings):
    """Move the root onto the lower support and bend the higher leg as needed."""
    import bpy
    from mathutils import Vector

    report = contact_report(scene, rig, settings["contact_tolerance"])
    gaps = report["feet"]
    if not gaps or max(map(abs, gaps.values())) > settings["ground_search"]:
        return report
    matrix = rig.matrix_world.copy()
    matrix.translation.z -= max(gaps.values())
    rig.matrix_world = matrix
    bpy.context.view_layer.update()
    for side, bone in foot_bones(rig).items():
        lift = max(gaps.values()) - gaps.get(side, max(gaps.values()))
        if lift < 0.002 or not bone.parent or not bone.parent.parent:
            continue
        # Imported glTF bone tails can point away from their child joints.
        # Solve using joint heads and retain the original ankle orientation.
        from math import sqrt
        from mathutils import Matrix

        shin = bone.parent
        thigh = shin.parent
        hip, knee, ankle = (joint.head.copy() for joint in (thigh, shin, bone))
        target = ankle + rig.matrix_world.inverted().to_3x3() @ Vector((0, 0, lift))
        axis = target - hip
        distance = axis.length
        upper, lower = (knee - hip).length, (ankle - knee).length
        if not abs(upper - lower) < distance < upper + lower:
            continue
        axis.normalize()
        bend = knee - hip
        bend -= axis * bend.dot(axis)
        if bend.length < 1e-5:
            bend = Vector((0, -1, 0))
            bend -= axis * bend.dot(axis)
        along = (upper**2 - lower**2 + distance**2) / (2 * distance)
        new_knee = (
            hip + axis * along + bend.normalized() * sqrt(max(0, upper**2 - along**2))
        )
        ankle_matrix = bone.matrix.copy()
        for joint, origin, goal, child in (
            (thigh, hip, new_knee, shin),
            (shin, new_knee, target, bone),
        ):
            rotation = (child.head - joint.head).rotation_difference(goal - origin)
            transform = Matrix.Translation(origin) @ rotation.to_matrix().to_4x4()
            joint.matrix = transform @ Matrix.Translation(-joint.head) @ joint.matrix
            bpy.context.view_layer.update()
        ankle_matrix.translation = target
        bone.matrix = ankle_matrix
        bpy.context.view_layer.update()
    bpy.context.view_layer.update()
    return contact_report(scene, rig, settings["contact_tolerance"])


def share_illumination(scene):
    # Apply the same diffuse light response to Atelier's existing cel surfaces.
    materials = {
        m
        for obj in scene.objects
        if obj.type == "MESH"
        for m in obj.data.materials
        if m and m.get("atelier_stylized")
    }
    for mat in materials:
        if mat.get("atelier_shared_light") or not mat.use_nodes:
            continue
        tree = mat.node_tree
        rgb = next((n for n in tree.nodes if n.type == "SHADERTORGB"), None)
        emission = next((n for n in tree.nodes if n.type == "EMISSION"), None)
        if rgb is None or emission is None or not emission.inputs[0].is_linked:
            continue
        source = emission.inputs[0].links[0].from_socket
        response = tree.nodes.new("ShaderNodeMixRGB")
        response.inputs[0].default_value = 0.78
        response.inputs[1].default_value = (1, 1, 1, 1)
        tree.links.new(rgb.outputs[0], response.inputs[2])
        multiply = tree.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1
        tree.links.new(source, multiply.inputs[1])
        tree.links.new(response.outputs[0], multiply.inputs[2])
        tree.links.new(multiply.outputs[0], emission.inputs[0])
        mat["atelier_shared_light"] = True


def light_review(path, bounds):
    """Flag extreme brightness differences between a projected torso and its surroundings."""
    from PIL import Image, ImageStat

    with Image.open(path) as source:
        image = source.convert("L")
    left, bottom, right, top = bounds
    w, h = image.size
    x, y = (left + right) * w / 2, (1 - (top + bottom) / 2) * h
    radius = min((right - left) * w * 0.16, (top - bottom) * h * 0.12)
    if radius < 2 or not (radius <= x <= w - radius and radius <= y <= h - radius):
        return {"review": "Torso sample outside frame or too small"}

    def sample(center):
        return ImageStat.Stat(
            image.crop((center - radius, y - radius, center + radius, y + radius))
        ).mean[0]

    sides = [
        sample(c)
        for c in (left * w - radius, right * w + radius)
        if radius <= c <= w - radius
    ]
    if not sides:
        return {"review": "Insufficient adjacent environment"}
    ratio = (sample(x) + 8) / (sum(sides) / len(sides) + 8)
    return {
        "torso_to_surround_luma": round(ratio, 3),
        "review": "Check lighting contrast" if ratio > 4 or ratio < 0.25 else None,
    }


def cloth_motion(scene, rig, entry, wind):
    """Layer wind over authored animation using additive bone-local rotations."""
    import bpy
    import re

    names = entry.get("cloth_bones")
    if names is None:
        names = [
            b.name
            for b in rig.pose.bones
            if re.search(r"(skirt|cape|coat|ribbon)", b.name, re.I)
            and not b.name.lower().endswith("end")
        ]
    if not names:
        return
    if "atmosphere_wind" not in scene:
        scene["atmosphere_wind"] = wind
    for index, name in enumerate(names):
        bone = rig.pose.bones[name]
        if bone.constraints.get("Atelier garment"):
            continue
        target = bpy.data.objects.new(f"{rig.name} fabric {name}", None)
        scene.collection.objects.link(target)
        target.empty_display_size = 0.01
        target.hide_select = True
        controls = entry.get("fabric", {})
        tuning = controls.get(name, controls.get("default", {}))
        amplitude = tuning.get("sway", 1.0)
        frequency = tuning.get("frequency", 1.0)
        if not 0 <= amplitude <= 3 or not .1 <= frequency <= 4:
            raise ValueError("Invalid garment sway or frequency")
        phase = index * 0.43
        for axis, rate, weight in ((0, 2.2, 0.041), (2, 3.1, 0.022)):
            rate *= frequency
            weight *= amplitude
            driver = target.driver_add("rotation_euler", axis).driver
            for var, path in (
                ("wind", '["atmosphere_wind"]'),
                ("fps", "render.fps"),
                ("base", "render.fps_base"),
            ):
                item = driver.variables.new()
                item.name = var
                item.targets[0].id_type = "SCENE"
                item.targets[0].id = scene
                item.targets[0].data_path = path
            driver.expression = (
                f"{weight}*max(-2,min(2,wind))*"
                f"(sin(frame*base/fps*{rate}+{phase})+.3*sin(frame*base/fps*5.1+{phase}))"
            )
        constraint = bone.constraints.new("COPY_ROTATION")
        constraint.name = "Atelier garment"
        constraint.target = target
        constraint.owner_space = "LOCAL"
        constraint.target_space = "WORLD"
        constraint.mix_mode = "AFTER"


def garment_physics(scene, rig, entry):
    """Opt-in Blender cloth for separate, pinned garments and named colliders."""
    for binding in entry.get("garments", []):
        garment = scene.objects[binding["mesh"]]
        if garment.type != "MESH" or garment.find_armature() != rig:
            raise ValueError("Garment must be a mesh bound to the current character")
        pins = garment.vertex_groups[binding["pin_group"]]
        if not any(
            g.group == pins.index and g.weight > 0
            for v in garment.data.vertices
            for g in v.groups
        ):
            raise ValueError("The garment pin group needs positive weights")
        colliders = [scene.objects[name] for name in binding["colliders"]]
        if any(o == garment or o.type != "MESH" for o in colliders):
            raise ValueError("Select separate mesh colliders")
        for obj in colliders:
            if not any(m.type == "COLLISION" for m in obj.modifiers):
                obj.modifiers.new("Atelier contact", "COLLISION")
                obj.collision.thickness_outer = 0.004
        cloth = garment.modifiers.new("Atelier fabric", "CLOTH")
        cloth.settings.vertex_group_mass = pins.name
        cloth.settings.quality = 6
        for field, default, low, high in (
            ("mass", .3, .01, 5), ("bending_stiffness", .5, 0, 100),
            ("air_damping", 1, 0, 10), ("tension_stiffness", 15, 0, 1000),
        ):
            value = binding.get(field, default)
            if not low <= value <= high:
                raise ValueError(f"Invalid cloth {field}")
            setattr(cloth.settings, field, value)
        cloth.collision_settings.use_self_collision = binding.get("self_collision", False)
        cloth.collision_settings.use_collision = True
        cloth.collision_settings.distance_min = 0.004
        cloth.collision_settings.collision_quality = 4
        cloth.point_cache.frame_start = scene.frame_start
        cloth.point_cache.frame_end = scene.frame_end
