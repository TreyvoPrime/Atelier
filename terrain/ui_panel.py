"""Blender 3D Viewport World Editor workspace panel and operators for Terrain Forge."""
import json
import bpy


class TERRAIN_PG_Settings(bpy.types.PropertyGroup):
    landform: bpy.props.EnumProperty(
        name="Landform",
        items=[
            ("rolling_hills", "Rolling Hills", ""),
            ("mountain_range", "Mountain Range", ""),
            ("sharp_peaks", "Sharp Peaks", ""),
            ("terraces", "Terraced Cliffs", ""),
            ("canyon", "Canyon", ""),
            ("island", "Island", ""),
            ("coastal_plain", "Coastal Plain", ""),
        ],
        default="rolling_hills",
    )
    width: bpy.props.FloatProperty(name="Width (m)", default=120.0, min=20.0, max=2000.0)
    length: bpy.props.FloatProperty(name="Length (m)", default=120.0, min=20.0, max=2000.0)
    amplitude: bpy.props.FloatProperty(name="Height (m)", default=14.0, min=1.0, max=120.0)
    resolution: bpy.props.IntProperty(name="Resolution", default=64, min=16, max=512)
    enable_erosion: bpy.props.BoolProperty(name="Hydraulic & Thermal Erosion", default=False)
    vegetation_density: bpy.props.FloatProperty(name="Vegetation Density", default=0.7, min=0.0, max=1.5)
    hardware_mode: bpy.props.EnumProperty(
        name="Quality Mode",
        items=[("auto", "Auto", ""), ("portable", "Portable", ""), ("desktop", "Desktop", ""), ("cinematic", "Cinematic", "")],
        default="auto",
    )
    nl_instruction: bpy.props.StringProperty(name="NL Edit", default="")


class TERRAIN_OT_Generate(bpy.types.Operator):
    bl_idname = "atelier_terrain.generate"
    bl_label = "Generate World"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from terrain.engine import TerrainForge
        from terrain.spec import TerrainSpec

        props = context.scene.atelier_terrain
        spec = TerrainSpec({
            "geometry": {"width": props.width, "length": props.length, "resolution": props.resolution},
            "landforms": [{"id": "ui_primary", "type": props.landform, "enabled": True, "amplitude": props.amplitude, "frequency": 0.024, "octaves": 4}],
            "erosion": {"enabled": props.enable_erosion},
            "vegetation": {"density": props.vegetation_density},
            "production": {"hardware_mode": props.hardware_mode},
        })
        forge = TerrainForge(context.scene)
        res = forge.generate(spec)
        self.report({"INFO"}, f"Generated {res['collection']} (passed={res['inspection']['passed']})")
        return {"FINISHED"}


class TERRAIN_OT_NLEdit(bpy.types.Operator):
    bl_idname = "atelier_terrain.apply_nl_edit"
    bl_label = "Apply Terrain Edit"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from terrain.engine import TerrainForge
        from terrain.spec import TerrainSpec

        props = context.scene.atelier_terrain
        col = next((c for c in context.scene.collection.children if "atelier_terrain_spec" in c), None)
        if col is None:
            self.report({"WARNING"}, "No Terrain Forge landscape in scene")
            return {"CANCELLED"}
        forge = TerrainForge(context.scene)
        forge.spec = TerrainSpec(json.loads(col["atelier_terrain_spec"]))
        try:
            forge.edit_nl(props.nl_instruction)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


class TERRAIN_PT_Workspace(bpy.types.Panel):
    bl_label = "Terrain Forge"
    bl_idname = "TERRAIN_PT_workspace"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Terrain Forge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.atelier_terrain

        gen = layout.box()
        gen.label(text="Generate & Optimize")
        gen.prop(props, "landform")
        gen.prop(props, "width")
        gen.prop(props, "length")
        gen.prop(props, "amplitude")
        gen.prop(props, "resolution")
        gen.prop(props, "enable_erosion")
        gen.prop(props, "vegetation_density")
        gen.prop(props, "hardware_mode")
        gen.operator("atelier_terrain.generate", icon="MESH_GRID")

        nl = layout.box()
        nl.label(text="Natural-Language World Edit")
        nl.prop(props, "nl_instruction", text="")
        nl.operator("atelier_terrain.apply_nl_edit", icon="MODIFIER")


CLASSES = (TERRAIN_PG_Settings, TERRAIN_OT_Generate, TERRAIN_OT_NLEdit, TERRAIN_PT_Workspace)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.atelier_terrain = bpy.props.PointerProperty(type=TERRAIN_PG_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "atelier_terrain"):
        del bpy.types.Scene.atelier_terrain
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
