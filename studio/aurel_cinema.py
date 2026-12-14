"""AUREL cinematic extension. Explicit bindings, in-memory review only."""
from math import isfinite
from studio.aurel_motion import number,unit,head_light,expression_plan


def exact(row, required, optional=()):
    if type(row) is not dict or set(required)-set(row) or set(row)-set(required)-set(optional):
        raise ValueError('Unexpected or missing recipe keys: '+str(required))


def object_named(scene,name,kind):
    o=scene.objects.get(name)
    if o is None or o.type!=kind: raise ValueError('Missing '+kind+': '+str(name))
    return o


def anime_material(scene,row,role):
    obj=object_named(scene,row['object'],'MESH')
    index=row['slot']
    if type(index) is not int or not 0<=index<len(obj.material_slots): raise ValueError('Invalid material slot')
    mat=obj.material_slots[index].material
    if mat is None or mat.get('atelier_anime_role') not in role: raise ValueError('Bind an explicit AUREL material')
    return obj,mat


def named_node(mat,label):
    nodes=[n for n in mat.node_tree.nodes if n.label=='Atelier Anime | '+label]
    if len(nodes)!=1: raise ValueError('Missing or ambiguous AUREL node: '+label)
    return nodes[0]


def static_data(data):
    ad=data.animation_data
    if ad and (ad.action or len(ad.drivers) or any(not t.mute and len(t.strips) for t in ad.nla_tracks)):
        raise ValueError('Existing animation/driver conflict: '+data.name)


def hair(scene,row):
    import bpy
    exact(row,('object','slot','uv','mask','strength'))
    obj,mat=anime_material(scene,row,('hair',))
    if not obj.data.uv_layers.get(row['uv']): raise ValueError('Hair flow UV missing')
    im=bpy.data.images[row['mask']]
    if im.colorspace_settings.name!='Non-Color': raise ValueError('Hair highlight mask requires Non-Color')
    strength=number(row['strength'],0,.35)
    tree=mat.node_tree; nodes=tree.nodes; link=tree.links.new
    screen=named_node(mat,'SCREEN')
    uv=nodes.new('ShaderNodeUVMap'); uv.uv_map=row['uv']
    tex=nodes.new('ShaderNodeTexImage'); tex.image=im; tex.extension='EXTEND'; link(uv.outputs['UV'],tex.inputs['Vector'])
    mul=nodes.new('ShaderNodeMath'); mul.operation='MULTIPLY'; link(tex.outputs['Color'],mul.inputs[0]); mul.inputs[1].default_value=strength
    link(mul.outputs[0],screen.inputs[0])


def pigment(scene,row):
    exact(row,('object','slot','scale','strength'))
    _,mat=anime_material(scene,row,('stone','wood','foliage','cloth'))
    scale=number(row['scale'],.05,20); strength=number(row['strength'],0,.18)
    tree=mat.node_tree; nodes=tree.nodes; link=tree.links.new
    emission=named_node(mat,'Anime color'); socket=emission.inputs['Color']; source=socket.links[0].from_socket
    geo=nodes.new('ShaderNodeNewGeometry'); noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=scale; noise.inputs['Detail'].default_value=2
    link(geo.outputs['Position'],noise.inputs['Vector'])
    ramp=nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(1-strength,1-strength,1-strength*.5,1); ramp.color_ramp.elements[1].color=(1,1,1,1); link(noise.outputs['Fac'],ramp.inputs[0])
    mix=nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=1
    link(source,mix.inputs[1]); link(ramp.outputs[0],mix.inputs[2]); link(mix.outputs[0],socket)


MOODS={'daylight':(1.,.9,1.),'golden':(1.08,.74,1.15),'interior':(1.,.65,1.05),'moonlight':(.85,.65,1.15)}
def lighting(scene,cfg):
    exact(cfg,('mood','key','fill','rim'))
    gains=MOODS[cfg['mood']]; seen=set()
    for role,gain in zip(('key','fill','rim'),gains):
        o=object_named(scene,cfg[role],'LIGHT')
        if o.name in seen: raise ValueError('Light roles must be distinct')
        seen.add(o.name); static_data(o.data); o.data=o.data.copy(); o.data.energy*=gain
    return dict(zip(('key','fill','rim'),gains))


def depth_grade(scene,cfg):
    import bpy
    exact(cfg,('start','depth','strength','color'))
    if scene.render.film_transparent: raise ValueError('Depth grade requires an opaque background')
    if len(scene.view_layers)!=1: raise ValueError('One view layer required for depth grade')
    start=number(cfg['start'],0,10000); depth=number(cfg['depth'],.01,10000); strength=number(cfg['strength'],0,.5)
    if len(cfg['color'])!=3: raise ValueError('Expected RGB fog color')
    color=tuple(number(x,0,1) for x in cfg['color'])
    scene.world=scene.world.copy() if scene.world else bpy.data.worlds.new('AUREL World')
    mist=scene.world.mist_settings; mist.start=start; mist.depth=depth; mist.falloff='QUADRATIC'
    scene.view_layers[0].use_pass_mist=True; scene.use_nodes=True
    tree=scene.node_tree; nodes=tree.nodes; link=tree.links.new
    outputs=[n for n in nodes if n.type=='COMPOSITE']; layers=[n for n in nodes if n.type=='R_LAYERS']
    if len(outputs)!=1 or len(layers)!=1: raise ValueError('Expected one compositor output and render-layer node')
    comp,rl=outputs[0],layers[0]
    if rl.scene not in (None,scene) or rl.layer!=scene.view_layers[0].name: raise ValueError('Render-layer mismatch')
    socket=comp.inputs['Image']
    if not socket.is_linked: raise ValueError('Existing compositor image missing')
    source=socket.links[0].from_socket
    scale=nodes.new('CompositorNodeMath'); scale.operation='MULTIPLY'; link(rl.outputs['Mist'],scale.inputs[0]); scale.inputs[1].default_value=strength
    mix=nodes.new('CompositorNodeMixRGB'); mix.blend_type='MIX'; link(scale.outputs[0],mix.inputs[0]); link(source,mix.inputs[1]); mix.inputs[2].default_value=(*color,1)
    link(mix.outputs[0],socket)


def atmosphere(scene,cfg):
    import bpy
    exact(cfg,('center','size','density','anisotropy','color'))
    if len(cfg['center'])!=3 or len(cfg['size'])!=3 or len(cfg['color'])!=3: raise ValueError('Expected three-dimensional volume')
    center=tuple(number(x,-10000,10000) for x in cfg['center']); size=tuple(number(x,.1,500) for x in cfg['size'])
    density=number(cfg['density'],0,.015); anisotropy=number(cfg['anisotropy'],0,.7)
    color=tuple(number(x,0,1) for x in cfg['color'])
    verts=[(x*size[0]/2,y*size[1]/2,z*size[2]/2) for x,y,z in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    mesh=bpy.data.meshes.new('AUREL Atmosphere Bounds'); mesh.from_pydata(verts,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]); mesh.update()
    obj=bpy.data.objects.new('AUREL Scattering',mesh); scene.collection.objects.link(obj); obj.location=center
    mat=bpy.data.materials.new('AUREL Scattering'); mat.use_nodes=True; tree=mat.node_tree; tree.nodes.clear()
    vol=tree.nodes.new('ShaderNodeVolumeScatter'); vol.inputs['Density'].default_value=density; vol.inputs['Anisotropy'].default_value=anisotropy; vol.inputs['Color'].default_value=(*color,1)
    out=tree.nodes.new('ShaderNodeOutputMaterial'); tree.links.new(vol.outputs[0],out.inputs['Volume']); mesh.materials.append(mat)


class Extension:
    def __init__(self,cfg):
        exact(cfg,(),('head_lights','hair','pigment','lighting','depth','atmosphere','expressions'))
        self.cfg=cfg; self.faces=[]; self.expressions=[]; self.report={}

    def prepare(self,scene):
        for row in self.cfg.get('head_lights',[]):
            exact(row,('object','slot','rig','bone','key','forward','right'))
            _,mat=anime_material(scene,row,('face',))
            rig=object_named(scene,row['rig'],'ARMATURE'); bone=rig.pose.bones.get(row['bone'])
            if bone is None: raise ValueError('Head bone missing')
            key=object_named(scene,row['key'],'LIGHT')
            unit(row['forward']); unit(row['right']); head_light(row['forward'],row['forward'],row['right'])
            smooth=named_node(mat,'Controlled face terminator')
            # The upstream field selector is the authored left/right map mix.
            field=smooth.inputs['Value'].links[0].from_node
            self.faces.append((rig,bone.name,key,row,smooth,field))
        for row in self.cfg.get('hair',[]): hair(scene,row)
        for row in self.cfg.get('pigment',[]): pigment(scene,row)
        if 'lighting' in self.cfg: self.report['light_gains']=lighting(scene,self.cfg['lighting'])
        if 'depth' in self.cfg: depth_grade(scene,self.cfg['depth'])
        if 'atmosphere' in self.cfg: atmosphere(scene,self.cfg['atmosphere'])
        seen=set()
        for row in self.cfg.get('expressions',[]):
            exact(row,('object','start','end','cues'),('groups','correctives','step','protected'))
            obj=object_named(scene,row['object'],'MESH'); keys=obj.data.shape_keys
            if not keys or not keys.use_relative or keys.users!=1 or keys.name in seen: raise ValueError('Unique relative shape-key data required')
            seen.add(keys.name); static_data(keys)
            if not scene.frame_start<=row['start']<=row['end']<=scene.frame_end: raise ValueError('Expression outside stage')
            plan=expression_plan(row['start'],row['end'],row['cues'],row.get('groups',[]),row.get('correctives',[]),row.get('step',1),row.get('protected',[]))
            names=set(next(iter(plan.values())))
            if any(n not in keys.key_blocks or n==keys.reference_key.name for n in names): raise ValueError('Missing authored shape key')
            base={n:keys.key_blocks[n].value for n in names}
            if any(not keys.key_blocks[n].slider_min<=0<=1<=keys.key_blocks[n].slider_max for n in names): raise ValueError('Expected 0..1 shape ranges')
            self.expressions.append((keys,plan,base))

    def frame(self,scene,f):
        import bpy
        from mathutils import Vector
        graph=bpy.context.evaluated_depsgraph_get()
        rows=[]
        for rig,bone_name,key,row,smooth,field in self.faces:
            r=rig.evaluated_get(graph); b=r.pose.bones[bone_name]; k=key.evaluated_get(graph)
            world=r.matrix_world@b.matrix; orientation=world.to_quaternion()
            direction=-(k.matrix_world.to_quaternion()@Vector((0,0,-1))) if k.data.type=='SUN' else k.matrix_world.translation-world.translation
            local=orientation.inverted()@direction
            yaw,cut,side=head_light(tuple(local),row['forward'],row['right'])
            smooth.inputs['From Min'].default_value=cut-.025; smooth.inputs['From Max'].default_value=cut+.025; field.inputs[0].default_value=side
            rows.append({'object':row['object'],'yaw':yaw,'cutoff':cut})
        for keys,plan,base in self.expressions:
            for name,value in plan.get(f,base).items(): keys.key_blocks[name].value=value
        bpy.context.view_layer.update()
        return {'face_lights':rows,'expression_sets':len(self.expressions)}
