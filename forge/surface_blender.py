"""Opt-in native facade material adapter. Existing albedo/normal links remain inputs."""
from math import degrees
from forge.surface_memory import surface_fields,digest


def facade_material(base,spec,*,f_idx,w_idx,yaw,length,z,height,base_z,openings,quality):
    import bpy
    if not base.use_nodes or quality=='blockout': return base
    state=spec.data['visual']['surface_memory']
    mat_spec=spec.data['visual']['materials']['wall']
    substrate=state.get('substrate',mat_spec.get('pbr_family','limestone'))
    substrate={'stone':'limestone','wood':'timber','metal':'iron'}.get(substrate,substrate)
    record={**state,'surface_id':spec.data['identity']['id']+f'/F{f_idx}/E{w_idx}',
            'material_revision':digest(mat_spec),'substrate':substrate,
            'width':length,'height':height,'yaw':degrees(yaw)-90+state.get('building_yaw',0),
            'height_above_ground':max(0,z-base_z),
            'openings':[[o['u0'],o['u1'],max(0.,o['z0']-z),min(height,o['z1']-z)] for o in openings]}
    res={'preview':16,'production':32,'cinematic':48}[quality]
    field=surface_fields(record,resolution=res)
    # Work on a private material copy, never mutate cached or approved base.
    mat=base.copy(); mat.name=record['surface_id']+' | weather'
    nt=mat.node_tree; n,l=nt.nodes,nt.links
    shaders=[node for node in n if node.bl_idname=='ShaderNodeBsdfPrincipled']
    cel=[node for node in n if node.label=='Atelier albedo lighting multiply']
    color_inputs=[p.inputs['Base Color'] for p in shaders]+[p.inputs[1] for p in cel]
    if not color_inputs:
        bpy.data.materials.remove(mat)
        raise ValueError('No supported albedo input for '+record['surface_id'])
    im=bpy.data.images.new(record['surface_id']+' | masks',width=res,height=res,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set([v for pixel in field['masks'] for v in (*pixel,1.)])
    im.update(); im.pack()
    def math(op,a,b):
        node=n.new('ShaderNodeMath'); node.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): node.inputs[i].default_value=v
            else: l.new(v,node.inputs[i])
        return node.outputs[0]
    tex=n.new('ShaderNodeTexCoord'); sep=n.new('ShaderNodeSeparateXYZ'); l.new(tex.outputs['Object'],sep.inputs[0])
    uv=n.new('ShaderNodeCombineXYZ')
    l.new(math('DIVIDE',sep.outputs['X'],length),uv.inputs['X'])
    l.new(math('DIVIDE',math('SUBTRACT',sep.outputs['Z'],z),height),uv.inputs['Y'])
    mask=n.new('ShaderNodeTexImage'); mask.image=im; mask.extension='EXTEND'; l.new(uv.outputs[0],mask.inputs['Vector'])
    rgb=n.new('ShaderNodeSeparateColor'); l.new(mask.outputs['Color'],rgb.inputs['Color'])
    layers=[(rgb.outputs['Blue'],(.28,.42,.33,1) if substrate=='copper' else (.48,.40,.32,1)),
            (rgb.outputs['Red'],(.24,.20,.15,1)),
            (rgb.outputs['Green'],(.18,.27,.10,1))]
    for socket in color_inputs:
        old=socket.links[0].from_socket if socket.is_linked else tuple(socket.default_value)
        for factor,tint in layers:
            mix=n.new('ShaderNodeMixRGB'); mix.blend_type='MIX'
            l.new(factor,mix.inputs[0])
            if isinstance(old,tuple): mix.inputs[1].default_value=old
            else: l.new(old,mix.inputs[1])
            mix.inputs[2].default_value=tint; old=mix.outputs[0]
        l.new(old,socket)
    for node in shaders:
        rough=node.inputs['Roughness']; prior=rough.links[0].from_socket if rough.is_linked else rough.default_value
        val=math('ADD',prior,math('MULTIPLY',rgb.outputs['Red'],.20))
        l.new(math('MINIMUM',val,1.),rough)
    for node in shaders+[p for p in n if p.bl_idname=='ShaderNodeBsdfDiffuse']:
        normal=node.inputs['Normal']; prior=normal.links[0].from_socket if normal.is_linked else None
        bump=n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.25
        bump.inputs['Distance'].default_value=.025
        l.new(rgb.outputs['Red'],bump.inputs['Height'])
        if prior is not None: l.new(prior,bump.inputs['Normal'])
        l.new(bump.outputs['Normal'],normal)
    mat['atelier_surface_id']=record['surface_id']
    mat['atelier_surface_revision']=field['input_revision']
    mat['atelier_mean_moisture']=field['mean_moisture']
    return mat
