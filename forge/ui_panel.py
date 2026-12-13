"""Blender 3D Viewport UI panel and operators for the Architecture Forge workspace."""
import json
import bpy


class FORGE_PG_Settings(bpy.types.PropertyGroup):
    style_profile: bpy.props.EnumProperty(
        name="Style",
        items=[
            ("rural_timber", "Rural Timber", ""),
            ("urban_commercial", "Urban Commercial", ""),
            ("ornate_fantasy", "Ornate Fantasy", ""),
            ("civic_classical", "Civic Classical", ""),
            ("industrial_mill", "Industrial Mill", ""),
            ("modern_minimal", "Modern Minimal", ""),
            ("scifi_structural", "Sci-Fi Structural", ""),
        ],
        default="rural_timber",
    )
    footprint: bpy.props.EnumProperty(
        name="Footprint",
        items=[
            ("rectangular", "Rectangular", ""),
            ("l_shaped", "L-Shaped", ""),
            ("u_shaped", "U-Shaped", ""),
            ("t_shaped", "T-Shaped", ""),
            ("courtyard", "Courtyard", ""),
            ("asymmetrical", "Asymmetrical", ""),
            ("polygonal", "Polygonal", ""),
        ],
        default="rectangular",
    )
    roof_type: bpy.props.EnumProperty(
        name="Roof",
        items=[
            ("gable", "Gable", ""),
            ("hip", "Hip", ""),
            ("mansard", "Mansard", ""),
            ("gambrel", "Gambrel", ""),
            ("flat", "Flat", ""),
            ("shed", "Shed", ""),
            ("dome", "Dome", ""),
            ("tower", "Tower", ""),
        ],
        default="gable",
    )
    width: bpy.props.FloatProperty(name="Width (m)", default=8.0, min=2.5, max=40.0)
    length: bpy.props.FloatProperty(name="Length (m)", default=6.0, min=2.5, max=40.0)
    floors: bpy.props.IntProperty(name="Floors", default=2, min=1, max=20)
    nl_instruction: bpy.props.StringProperty(name="Edit Command", default="")


class FORGE_OT_Generate(bpy.types.Operator):
    bl_idname = "atelier_forge.generate"
    bl_label = "Generate Building"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from forge.engine import ArchitectureForge
        from forge.inputs import create_from_template

        props = context.scene.atelier_forge
        spec = create_from_template(
            props.style_profile,
            name=f"Forge_{props.style_profile}",
            overrides={
                "dimensions": {
                    "width": props.width,
                    "length": props.length,
                    "floor_count": props.floors,
                },
                "architecture": {
                    "footprint": props.footprint,
                    "roof_type": props.roof_type,
                },
            },
        )
        forge = ArchitectureForge(context.scene)
        res = forge.generate(spec)
        self.report({"INFO"}, f"Generated {res['collection']} (passed={res['validation']['passed']})")
        return {"FINISHED"}


class FORGE_OT_ApplyNLEdit(bpy.types.Operator):
    bl_idname = "atelier_forge.apply_nl_edit"
    bl_label = "Apply Design Edit"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from forge.engine import ArchitectureForge
        from forge.spec import BuildingSpec

        props = context.scene.atelier_forge
        col = next((c for c in context.scene.collection.children if "atelier_building_spec" in c), None)
        if col is None:
            self.report({"WARNING"}, "No generated Architecture Forge building found in scene")
            return {"CANCELLED"}
        spec = BuildingSpec(json.loads(col["atelier_building_spec"]))
        forge = ArchitectureForge(context.scene)
        forge.spec = spec
        forge.root_collection = col
        try:
            forge.edit_nl(props.nl_instruction)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


class FORGE_PT_Workspace(bpy.types.Panel):
    bl_label = "Architecture Forge"
    bl_idname = "FORGE_PT_workspace"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Architecture Forge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.atelier_forge

        box = layout.box()
        box.label(text="Generation Parameters")
        box.prop(props, "style_profile")
        box.prop(props, "footprint")
        box.prop(props, "roof_type")
        box.prop(props, "width")
        box.prop(props, "length")
        box.prop(props, "floors")
        box.operator("atelier_forge.generate", icon="HOME")

        box2 = layout.box()
        box2.label(text="Natural-Language Edit")
        box2.prop(props, "nl_instruction", text="")
        box2.operator("atelier_forge.apply_nl_edit", icon="MODIFIER")

        obj = context.active_object
        if obj is not None:
            insp = layout.box()
            insp.label(text="Component Inspector")
            insp.label(text=f"Object: {obj.name}")
            insp.label(text=f"Role: {obj.get('atelier_forge_role', 'none')}")
            insp.label(text=f"Protected: {bool(obj.get('atelier_protected', False))}")


CLASSES = (FORGE_PG_Settings, FORGE_OT_Generate, FORGE_OT_ApplyNLEdit, FORGE_PT_Workspace)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.atelier_forge = bpy.props.PointerProperty(type=FORGE_PG_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "atelier_forge"):
        del bpy.types.Scene.atelier_forge
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
