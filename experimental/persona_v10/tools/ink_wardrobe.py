"""Opt-in EEVEE material adapter for imported Wardrobe fabric meshes.
Retains a PBR branch, embedded normal maps and base color textures.
Unqualified until a native scene review passes.
"""
import bpy

def apply(objects):
    copies={};converted=[]
    for obj in objects:
        if obj.type!='MESH':continue
        for slot in obj.material_slots:
            original=slot.material
            if not original or not original.name.startswith('Wardrobe4_') or not original.use_nodes:continue
            if original in copies:slot.material=copies[original];continue
            mat=original.copy();mat.name='PersonaInk5_'+original.name;copies[original]=mat;slot.material=mat;nt=mat.node_tree;n=nt.nodes;links=nt.links
            bsdf=next((x for x in n if x.type=='BSDF_PRINCIPLED'),None);out=next((x for x in n if x.type=='OUTPUT_MATERIAL' and x.is_active_output),None)
            if not bsdf or not out:continue
            diffuse=n.new('ShaderNodeBsdfDiffuse');diffuse.inputs['Color'].default_value=(1,1,1,1);diffuse.inputs['Roughness'].default_value=.45
            normal=bsdf.inputs['Normal'];
            if normal.is_linked:links.new(normal.links[0].from_socket,diffuse.inputs['Normal'])
            rgb=n.new('ShaderNodeShaderToRGB');links.new(diffuse.outputs[0],rgb.inputs[0]);ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.interpolation='EASE';e=ramp.color_ramp.elements;e[0].position=.20;e[0].color=(.52,.48,.58,1);e[1].position=.75;e[1].color=(1,1,1,1);mid=e.new(.48);mid.color=(.79,.77,.83,1);links.new(rgb.outputs['Color'],ramp.inputs['Fac'])
            mul=n.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1.;base=bsdf.inputs['Base Color'];
            if base.is_linked:links.new(base.links[0].from_socket,mul.inputs[1])
            else:mul.inputs[1].default_value=base.default_value
            links.new(ramp.outputs['Color'],mul.inputs[2]);em=n.new('ShaderNodeEmission');links.new(mul.outputs[0],em.inputs['Color']);mix=n.new('ShaderNodeMixShader');mix.inputs[0].default_value=.25;links.new(em.outputs[0],mix.inputs[1]);links.new(bsdf.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],out.inputs['Surface']);converted.append(mat.name)
    return converted
