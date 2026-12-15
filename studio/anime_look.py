"""Opt-in Eevee anime look development; all artist bindings are explicit."""
from math import isfinite

# Scene-linear artist multipliers, not display RGB. Three bands with narrow eased edges.
ROLES = {
    'face': ((.45,.28,.32),(.82,.66,.69),(.98,.97,1.0),.25,.55,.025,0.),
    'skin': ((.48,.32,.35),(.81,.68,.70),(1.,.98,.96),.24,.55,.035,0.),
    'hair': ((.31,.33,.48),(.68,.69,.82),(1.,.98,.96),.23,.56,.025,.16),
    'cloth': ((.37,.38,.53),(.71,.72,.83),(1.,.98,.95),.24,.57,.045,.035),
    'metal': ((.29,.35,.48),(.69,.76,.88),(1.,.99,.95),.20,.52,.025,.30),
    'stone': ((.43,.47,.57),(.74,.78,.85),(1.,.97,.92),.23,.55,.065,0.),
    'wood': ((.42,.35,.43),(.77,.69,.70),(1.,.97,.91),.23,.55,.065,0.),
    'foliage': ((.34,.46,.53),(.66,.80,.80),(1.,.99,.92),.20,.52,.055,0.),
    'eye': ((.76,.78,.86),(.91,.93,.98),(1.,1.,1.),.16,.48,.04,0.),
}


def ramp_stops(role):
    dark, mid, lit, a, b, width, _ = ROLES[role]
    return [(0.,dark),(a-width,dark),(a+width,mid),(b-width,mid),(b+width,lit),(1.,lit)]


def face_controls(yaw):
    """Author-supplied head-local light yaw: 0 front, +90 right, -90 left."""
    if type(yaw) not in (int,float) or not isfinite(yaw) or not -180<=yaw<=180:
        raise ValueError('Face light yaw must be -180..180 degrees')
    return abs(yaw)/180., float(yaw>=0)


def validate_recipe(recipe):
    if type(recipe) is not dict or set(recipe)-{'version','stage_sha256','bindings','outline'} or recipe.get('version')!='atelier.anime-look/1':
        raise ValueError('Unknown look recipe')
    sha=recipe.get('stage_sha256','')
    if not isinstance(sha,str) or len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):
        raise ValueError('Pin exact source stage SHA-256')
    rows=recipe.get('bindings'); seen=set()
    if type(rows) is not list or not 1<=len(rows)<=256: raise ValueError('Bind 1..256 material slots')
    for row in rows:
        if type(row) is not dict or set(row)-{'object','slot','material','role','face'} or not {'object','slot','material','role'}<=set(row):
            raise ValueError('Invalid binding keys')
        if any(not isinstance(row[k],str) or not row[k] for k in ('object','material','role')) or type(row['slot']) is not int or row['slot']<0 or row['role'] not in ROLES:
            raise ValueError('Invalid material binding')
        key=(row['object'],row['slot'])
        if key in seen: raise ValueError('Duplicate material slot')
        seen.add(key)
        if 'face' in row:
            f=row['face']
            if row['role']!='face' or type(f) is not dict or set(f)!={'left','right','uv','yaw'} or any(not isinstance(f[k],str) or not f[k] for k in ('left','right','uv')):
                raise ValueError('Face requires two authored threshold images and named UV')
            face_controls(f['yaw'])
    outline=recipe.get('outline')
    if outline is not None:
        if type(outline) is not dict or set(outline)!={'objects','pixels'} or type(outline['objects']) is not list or not outline['objects'] or any(not isinstance(x,str) or not x for x in outline['objects']) or len(set(outline['objects']))!=len(outline['objects']):
            raise ValueError('Explicit outline object list required')
        px=outline['pixels']
        if type(px) not in (int,float) or not isfinite(px) or not .5<=px<=3: raise ValueError('Outline width must be 0.5..3 pixels')
    return recipe


def shader(material, role, face=None):
    """Work on a material copy. Preserve original node graph, albedo and opacity."""
    tree=material.node_tree; nodes=tree.nodes; link=tree.links.new
    outputs=[n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
    pbrs=[n for n in nodes if n.type=='BSDF_PRINCIPLED']
    if len(outputs)!=1 or len(pbrs)!=1: raise ValueError('Expected one active output and one Principled source')
    out,pbr=outputs[0],pbrs[0]
    def node(kind,label):
        n=nodes.new(kind); n.label='Atelier Anime | '+label; return n
    def transfer(source,target):
        if source.is_linked: link(source.links[0].from_socket,target)
        else: target.default_value=source.default_value
    def mix(a,b,kind='MIX',factor=1.):
        n=node('ShaderNodeMixRGB',kind); n.blend_type=kind; n.inputs[0].default_value=factor
        for value,socket in ((a,n.inputs[1]),(b,n.inputs[2])):
            if isinstance(value,tuple): socket.default_value=value
            else: link(value,socket)
        return n.outputs[0]
    diffuse=node('ShaderNodeBsdfDiffuse','Light response'); diffuse.inputs['Color'].default_value=(1,1,1,1)
    # Facial normals are deliberately not driven by normal textures.
    if role not in ('face','eye') and pbr.inputs['Normal'].is_linked: transfer(pbr.inputs['Normal'],diffuse.inputs['Normal'])
    rgb=node('ShaderNodeShaderToRGB','Eevee illumination'); link(diffuse.outputs[0],rgb.inputs[0])
    ramp=node('ShaderNodeValToRGB',role+' bands'); stops=ramp.color_ramp; stops.interpolation='EASE'
    values=ramp_stops(role)
    for i,(position,color) in enumerate(values):
        el=stops.elements[0] if i==0 else stops.elements[-1] if i==len(values)-1 else stops.elements.new(position)
        el.position=position; el.color=(*color,1)
    link(rgb.outputs[0],ramp.inputs[0]); tint=ramp.outputs[0]
    if face:
        import bpy
        uv=node('ShaderNodeUVMap','Authored face UV'); uv.uv_map=face['uv']
        images=[]
        for name in ('left','right'):
            im=bpy.data.images[face[name]]
            if im.colorspace_settings.name!='Non-Color': raise ValueError('Face thresholds must use Non-Color data')
            tex=node('ShaderNodeTexImage',name+' face threshold'); tex.image=im; tex.extension='EXTEND'; link(uv.outputs['UV'],tex.inputs['Vector']); images.append(tex.outputs['Color'])
        cutoff,side=face_controls(face['yaw']); field=mix(*images,factor=side)
        smooth=node('ShaderNodeMapRange','Controlled face terminator'); smooth.clamp=True; smooth.interpolation_type='SMOOTHSTEP'
        link(field,smooth.inputs['Value']); smooth.inputs['From Min'].default_value=cutoff-.025; smooth.inputs['From Max'].default_value=cutoff+.025
        dark,_,lit,*_=ROLES[role]; n=node('ShaderNodeMixRGB','Face shadow palette')
        link(smooth.outputs['Result'],n.inputs[0]); n.inputs[1].default_value=(*dark,1); n.inputs[2].default_value=(*lit,1)
        # Retain some actual scene-light modulation so face and set share a lighting context.
        tint=mix(n.outputs[0],tint,'MULTIPLY',.30)
    base=node('ShaderNodeMixRGB','Original albedo × bands'); base.blend_type='MULTIPLY'; base.inputs[0].default_value=1
    transfer(pbr.inputs['Base Color'],base.inputs[1]); link(tint,base.inputs[2]); color=base.outputs[0]
    strength=ROLES[role][-1]
    if strength:
        gloss=node('ShaderNodeBsdfGlossy','Controlled specular'); gloss.inputs['Roughness'].default_value=.30 if role=='hair' else .38
        if pbr.inputs['Normal'].is_linked: transfer(pbr.inputs['Normal'],gloss.inputs['Normal'])
        g=node('ShaderNodeShaderToRGB','Highlight response'); link(gloss.outputs[0],g.inputs[0])
        r=node('ShaderNodeValToRGB','Highlight band'); r.color_ramp.interpolation='EASE'; r.color_ramp.elements[0].position=.48; r.color_ramp.elements[1].position=.64; link(g.outputs[0],r.inputs[0])
        color=mix(color,r.outputs[0],'SCREEN',strength)
    e=node('ShaderNodeEmission','Anime color'); link(color,e.inputs['Color'])
    # Preserve texture opacity; keep all previous nodes and their links except the active surface output.
    alpha=node('ShaderNodeMixShader','Original opacity'); transfer(pbr.inputs['Alpha'],alpha.inputs[0]); link(node('ShaderNodeBsdfTransparent','Transparency').outputs[0],alpha.inputs[1]); link(e.outputs[0],alpha.inputs[2]); link(alpha.outputs[0],out.inputs['Surface'])
    material['atelier_anime_role']=role
    return material
