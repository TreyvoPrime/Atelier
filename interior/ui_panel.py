"""Interior Forge Blender 3D Viewport Workspace UI & synchronized 2D schematic floor plan renderer."""
import json
from math import cos, radians, sin
from pathlib import Path

import bpy
from PIL import Image, ImageDraw


def render_floorplan_2d(floor_plans, furnishings, nav_contract, output_path, floor_index=0, px_size=720):
    """Render a synchronized top-down 2D architectural schematic PNG from live spatial data."""
    fp = next((f for f in floor_plans if f["floor_index"] == floor_index), floor_plans[0])
    bnd = fp["bounds"]
    span = max(bnd["width"], bnd["length"], 2.0) + 1.4
    cx = 0.5 * (bnd["min_x"] + bnd["max_x"])
    cy = 0.5 * (bnd["min_y"] + bnd["max_y"])
    scale = (px_size - 80) / span

    def to_px(wx, wy):
        return (int(px_size * 0.5 + (wx - cx) * scale), int(px_size * 0.5 - (wy - cy) * scale))

    im = Image.new("RGB", (px_size, px_size), (28, 30, 36))
    draw = ImageDraw.Draw(im)

    # 1. Room fills + labels
    palette = ((48, 56, 68), (52, 66, 60), (66, 56, 52), (58, 54, 72))
    for i, r in enumerate(fp["rooms"]):
        rb = r["bounds"]
        p0 = to_px(rb["min_x"], rb["max_y"])
        p1 = to_px(rb["max_x"], rb["min_y"])
        draw.rectangle([p0, p1], fill=palette[i % len(palette)], outline=(140, 150, 165), width=2)
        tc = to_px(r["center"][0], r["center"][1])
        draw.text((tc[0] - 28, tc[1] - 6), f"{r['name']}\n({r['area_m2']}m2)", fill=(225, 232, 240))

    # 2. Walkable nav dots
    if nav_contract:
        for r in fp["rooms"]:
            rn = nav_contract["rooms"].get(r["id"], {})
            for wx, wy, _ in rn.get("walkable_points", []):
                px, py = to_px(wx, wy)
                draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(80, 190, 125))

    # 3. Furniture footprints
    for it in furnishings["placements"]:
        if it["floor_index"] != fp["floor_index"] or it["support"] in ("ceiling", "tabletop"):
            continue
        ix, iy, _ = it["position"]
        w, d, _ = it["dims"]
        ang = radians(it["rotation_deg"])
        hw, hd = 0.5 * (w * abs(cos(ang)) + d * abs(sin(ang))), 0.5 * (w * abs(sin(ang)) + d * abs(cos(ang)))
        q0 = to_px(ix - hw, iy + hd)
        q1 = to_px(ix + hw, iy - hd)
        col = (180, 130, 82) if it["kind"] != "rug" else (120, 74, 72)
        draw.rectangle([q0, q1], fill=col, outline=(235, 210, 175), width=1)

    # 4. Exterior perimeter & Shared partitions + openings
    pts = fp["footprint"]
    for i in range(len(pts)):
        a = to_px(*pts[i])
        b = to_px(*pts[(i + 1) % len(pts)])
        draw.line([a, b], fill=(240, 240, 244), width=5)
    for part in fp["partitions"]:
        a = to_px(*part["p0"])
        b = to_px(*part["p1"])
        draw.line([a, b], fill=(220, 224, 230), width=4)
    for op in fp["openings"]:
        ox, oy, _ = op["world_center"]
        px, py = to_px(ox, oy)
        r_px = max(6, int(op["width"] * 0.45 * scale))
        col = (95, 215, 255) if op["kind"] == "window" else (255, 200, 90)
        draw.ellipse([px - r_px, py - r_px, px + r_px, py + r_px], outline=col, width=3)

    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    im.save(target)
    return target


class INTERIOR_PG_Settings(bpy.types.PropertyGroup):
    category: bpy.props.EnumProperty(
        name="Building Category",
        items=[
            ("residential", "Residential", ""),
            ("commercial", "Commercial", ""),
            ("civic", "Civic", ""),
            ("hospital", "Hospital", ""),
            ("school", "School", ""),
            ("office", "Office", ""),
            ("monumental", "Monumental Palace", ""),
            ("industrial", "Industrial", ""),
            ("scifi", "Sci-Fi Starship", ""),
        ],
        default="residential",
    )
    style_profile: bpy.props.EnumProperty(
        name="Style Profile",
        items=[
            ("residential_rustic", "Residential Rustic", ""),
            ("residential_noble", "Residential Noble", ""),
            ("commercial_tavern_shop", "Commercial Tavern/Shop", ""),
            ("historic_palace", "Historic Palace", ""),
            ("institutional_civic", "Institutional Civic", ""),
            ("modern_contemporary", "Modern Contemporary", ""),
            ("industrial_workshop", "Industrial Workshop", ""),
            ("scifi_starship", "Sci-Fi Starship", ""),
        ],
        default="residential_rustic",
    )
    width: bpy.props.FloatProperty(name="Width (m)", default=9.0, min=3.0, max=40.0)
    length: bpy.props.FloatProperty(name="Length (m)", default=7.0, min=3.0, max=40.0)
    floors: bpy.props.IntProperty(name="Floors", default=1, min=1, max=12)
    detail_density: bpy.props.FloatProperty(name="Detail Density", default=0.72, min=0.0, max=1.0)
    narrative_context: bpy.props.EnumProperty(
        name="Narrative Context",
        items=[
            ("neutral", "Neutral", ""),
            ("recently_occupied", "Recently Occupied", ""),
            ("carefully_maintained", "Carefully Maintained", ""),
            ("heavily_used", "Heavily Used", ""),
            ("abandoned", "Abandoned", ""),
            ("minimalist", "Minimalist", ""),
            ("luxurious", "Luxurious", ""),
        ],
        default="neutral",
    )
    cutaway_enabled: bpy.props.BoolProperty(name="Cutaway Preview", default=False)
    nl_instruction: bpy.props.StringProperty(name="NL Edit", default="")


class INTERIOR_OT_Generate(bpy.types.Operator):
    bl_idname = "atelier_interior.generate"
    bl_label = "Generate Interior"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from interior.engine import InteriorForge
        from interior.spec import InteriorSpec

        props = context.scene.atelier_interior
        hw, hd = props.width * 0.5, props.length * 0.5
        floors = [
            {
                "floor_index": i,
                "elevation_z": i * 3.0,
                "ceiling_height": 3.0,
                "footprint": [[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]],
            }
            for i in range(props.floors)
        ]
        spec = InteriorSpec({
            "identity": {
                "name": f"Interior_{props.category}",
                "category": props.category,
                "style_profile": props.style_profile,
                "narrative_context": props.narrative_context,
            },
            "geometry": {"floors": floors},
            "appearance": {"detail_density": props.detail_density},
        })
        forge = InteriorForge(context.scene)
        res = forge.generate(spec)
        self.report({"INFO"}, f"Generated interior '{res['collection']}' ({len(res['furnishings']['placements'])} items)")
        return {"FINISHED"}


class INTERIOR_OT_ToggleCutaway(bpy.types.Operator):
    bl_idname = "atelier_interior.toggle_cutaway"
    bl_label = "Toggle Cutaway View"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from interior.protocols import set_cutaway_mode

        props = context.scene.atelier_interior
        col = next((c for c in context.scene.collection.children if "atelier_interior_spec" in c), None)
        if col is None:
            self.report({"WARNING"}, "No generated Interior Forge collection found")
            return {"CANCELLED"}
        props.cutaway_enabled = not props.cutaway_enabled
        set_cutaway_mode(col, enabled=props.cutaway_enabled)
        return {"FINISHED"}


class INTERIOR_OT_NLEdit(bpy.types.Operator):
    bl_idname = "atelier_interior.apply_nl_edit"
    bl_label = "Apply Interior Edit"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from interior.engine import InteriorForge
        from interior.spec import InteriorSpec

        props = context.scene.atelier_interior
        col = next((c for c in context.scene.collection.children if "atelier_interior_spec" in c), None)
        if col is None:
            self.report({"WARNING"}, "No Interior Forge scene found")
            return {"CANCELLED"}
        spec = InteriorSpec.from_json(col["atelier_interior_spec"])
        forge = InteriorForge(context.scene)
        forge.spec = spec
        forge.root_collection = col
        try:
            forge.edit_nl(props.nl_instruction)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


class INTERIOR_PT_Workspace(bpy.types.Panel):
    bl_label = "Interior Forge"
    bl_idname = "INTERIOR_PT_workspace"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Interior Forge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.atelier_interior
        layout.prop(props, "category")
        layout.prop(props, "style_profile")
        row = layout.row(align=True)
        row.prop(props, "width")
        row.prop(props, "length")
        layout.prop(props, "floors")
        layout.prop(props, "detail_density")
        layout.prop(props, "narrative_context")
        layout.operator("atelier_interior.generate", icon="HOME")
        layout.operator("atelier_interior.toggle_cutaway", icon="MOD_BOOLEAN")
        layout.separator()
        layout.prop(props, "nl_instruction")
        layout.operator("atelier_interior.apply_nl_edit", icon="SHADERFX")


CLASSES = (
    INTERIOR_PG_Settings,
    INTERIOR_OT_Generate,
    INTERIOR_OT_ToggleCutaway,
    INTERIOR_OT_NLEdit,
    INTERIOR_PT_Workspace,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.atelier_interior = bpy.props.PointerProperty(type=INTERIOR_PG_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "atelier_interior"):
        del bpy.types.Scene.atelier_interior
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
