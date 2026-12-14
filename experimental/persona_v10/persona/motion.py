"""Persona V8: deterministic multipart skinning and animated GLB export.
Z-up modeling coordinates are converted to glTF Y-up by a common scene root.
No Blender dependency; diagnostic pose evaluation uses the same joint matrices.
"""
import json, struct, math
import numpy as np
from scipy.spatial.transform import Rotation
from .core import scene

EYE_PREFIX=('eye_white_','iris_','pupil_','glint_','upper_lid_','lower_lid_')

def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)

def skeleton(d,parts):
    S=d.stature; bones=[]
    def add(n,p,v): bones.append((n,p,np.array(v,float)*S))
    add('root',None,[0,0,0]);add('hips','root',[0,.012,.98]);add('spine','hips',[0,.012,1.11]);add('chest','spine',[0,.012,1.30]);add('neck','chest',[0,.01,1.445]);add('head','neck',[0,.01,1.51]);add('cape','chest',[0,.15,1.38]);add('hair_secondary','head',[0,.065,1.60])
    for side,sgn in [('L',-1),('R',1)]:
        sw=d.shoulder_width; wz=1.36-.44*d.limb_length
        add('upper_arm_'+side,'chest',[sgn*.215*sw,.014,1.30]);add('forearm_'+side,'upper_arm_'+side,[sgn*.285*sw,.01,1.14]);add('hand_'+side,'forearm_'+side,[sgn*.352*sw,-.014,wz]);
        for name in ['thumb_'+side]+[f'finger_{side}_{i}' for i in range(4)]:
            v=parts[name].vertices/S;n=8; centers=v[:-2].reshape(-1,n,3).mean(axis=1);add(name,'hand_'+side,centers[0]);add(name+'_tip',name,centers[1])
        x=sgn*.085*d.hip_width;fx=sgn*.112*d.hip_width
        add('thigh_'+side,'hips',[x,.014,.94]);add('shin_'+side,'thigh_'+side,[fx,.01,.53]);add('foot_'+side,'shin_'+side,[fx,.017,.15])
    return bones

def skin_weights(name,v,d,bones):
    ids={b[0]:i for i,b in enumerate(bones)}; S=d.stature;z=v[:,2]/S; N=len(v);j=np.zeros((N,4),np.uint16);w=np.zeros((N,4),np.float32)
    def put(names,weights):
        j.fill(0);w.fill(0)
        for k,(n,x) in enumerate(zip(names,weights)):j[:,k]=ids[n];w[:,k]=x
    def rigid(n):put([n],[1.])
    def blend(a,b,t):put([a,b],[1-t,t])
    if name.startswith(('finger_','thumb_')):
        a=next(b[2] for b in bones if b[0]==name);b=next(b[2] for b in bones if b[0]==name+'_tip');t=smooth(((v-a)@(b-a)/max(np.dot(b-a,b-a),1e-12)-.55)/.9);blend(name,name+'_tip',t)
    elif name.startswith(('palm_',)):rigid('hand_'+name[-1])
    elif name.startswith(('sleeve_','shoulder_panel_','cuff_')):
        side=name[-1];t=smooth((1.23-z)/.16);blend('upper_arm_'+side,'forearm_'+side,t)
        if name.startswith('cuff_'):rigid('forearm_'+side)
    elif name.startswith('trouser_'):
        side=name[-1];blend('thigh_'+side,'shin_'+side,smooth((.63-z)/.20))
    elif name.startswith(('boot_','sole_')):
        side=name.split('_')[2] if name.startswith('boot_strap') else name[-1];blend('foot_'+side,'shin_'+side,smooth((z-.12)/.15))
    elif name.startswith(('hair_back_','hair_side_')):blend('head','hair_secondary',smooth((1.61-z)/.22)*.65)
    elif name=='cape':blend('chest','cape',smooth((1.36-z)/.46)*.85)
    elif name=='neck':blend('neck','head',smooth((z-1.45)/.08))
    elif name.startswith(('face','ear','eye','iris','pupil','glint','upper_lid','lower_lid','brow','lip','hair','bang','identity_flower')):rigid('head')
    elif name.startswith(('skirt','coat_skirt','overskirt','hem_trim','apron','identity_skirt','identity_vine','identity_belt','identity_buckle','belt','buckle','identity_satchel_body','identity_satchel_flap','identity_satchel_clasp','identity_mend')):rigid('hips')
    else:
        a=smooth((z-1.03)/.19);b=smooth((z-1.17)/.15);put(['hips','spine','chest'],[1-a,a*(1-b),a*b])
    assert np.allclose(w.sum(1),1) and np.isfinite(w).all() and (w>=0).all()
    return j,w

def morphs(parts,d):
    result={};S=d.stature
    for name,m in parts.items():
        v=m.vertices; delta={}
        if name.startswith(EYE_PREFIX):
            side=name.split('_')[-2] if name.startswith('glint') else name.split('_')[-1]
            eye=parts['eye_white_'+side].vertices; center=(eye.min(0)+eye.max(0))/2
            # Preserve the neutral shape, collapse aperture toward the center for blink.
            dd=np.zeros_like(v);dd[:,2]=(center[2]-v[:,2])*.94
            if not name.startswith(('upper_lid_','lower_lid_')):dd[:,1]=.022*S
            else:
                from .audit import depth_hits
                end=v+dd; depth=depth_hits(end,parts['face'].triangles);valid=np.isfinite(depth);dd[valid,1]=depth[valid]-v[valid,1]-(.0018 if name.startswith('upper_lid_') else .0008)*S
            delta['blink']=dd
        elif name.startswith('lip') or name=='face':
            x,y,z=(v/S).T;f=np.exp(-((x/.025)**2+((z-1.53)/.024)**2))*np.clip(-y/.06,0,1)
            dd=np.zeros_like(v);dd[:,2]=-S*.010*f*smooth((1.534-z)/.017)
            if name=='lip_lower':dd[:,2]-=S*.003
            delta['mouth_open']=dd
            dd2=np.zeros_like(v);dd2[:,2]=S*.005*f*np.clip((x/.020)**2,0,1);delta['smile']=dd2
        if delta:result[name]=delta
    return result

def pose(frame):
    # Short bounded expression/gesture demo, intentionally not a walking or speech rig.
    t=float(frame);a=math.sin(math.pi*np.clip(t/2,0,1))
    return {'head':(0,0,12*a),'chest':(0,0,-3*a),'upper_arm_R':(0,-13*a,0),'forearm_R':(-15*a,-12*a,0),'hand_R':(0,0,5*a),'cape':(4*a,0,0),'hair_secondary':(2*a,0,-3*a),**{f'finger_R_{i}_tip':(8*a,0,0) for i in range(4)}}

def facial(t):
    return {'blink':max(0,1-abs(t-.5)/.16), 'mouth_open':.6*max(0,1-abs(t-1.25)/.35),'smile':.45*max(0,1-abs(t-1.6)/.4)}

def transforms(bones,angles):
    out={};rest={}
    for name,parent,p in bones:
        rel=p-(rest[parent] if parent else 0);m=np.eye(4);m[:3,3]=rel;m[:3,:3]=Rotation.from_euler('xyz',angles.get(name,(0,0,0)),degrees=True).as_matrix();out[name]=(out[parent]@m if parent else m);rest[name]=p
    mats=[]
    for n,_,p in bones:
        inv=np.eye(4);inv[:3,3]=-p;mats.append(out[n]@inv)
    return np.array(mats)

def deform(parts,bones,weights,targets,t,neutral=False):
    matrices=transforms(bones,{} if neutral else pose(t));f={} if neutral else facial(t);out={}
    for k,m in parts.items():
        v=m.vertices.copy()
        for n,delta in targets.get(k,{}).items():v+=delta*f.get(n,0)
        j,w=weights[k];v4=np.column_stack((v,np.ones(len(v))));result=np.zeros((len(v),3))
        for col in range(4):result+=np.einsum('nij,nj->ni',matrices[j[:,col]],v4)[:,:3]*w[:,col,None]
        mm=m.copy();mm.vertices=result;out[k]=mm
    return out

class GLB:
    def __init__(self,raw):
        n,typ=struct.unpack_from('<II',raw,12);assert typ==0x4e4f534a;self.g=json.loads(raw[20:20+n]);p=20+n;ln,typ=struct.unpack_from('<II',raw,p);assert typ==0x004e4942;self.bin=bytearray(raw[p+8:p+8+ln]);
    def accessor(self,a,kind,ct=5126,target=None,bounds=False):
        dtype={5126:'<f4',5123:'<u2'}[ct];a=np.asarray(a,dtype=dtype);self.bin.extend(b'\0'*((-len(self.bin))%4));off=len(self.bin);raw=a.tobytes();self.bin.extend(raw);g=self.g;view={'buffer':0,'byteOffset':off,'byteLength':len(raw)}
        if target:view['target']=target
        vi=len(g['bufferViews']);g['bufferViews'].append(view);acc={'bufferView':vi,'componentType':ct,'count':len(a),'type':kind}
        if bounds:acc.update(min=np.atleast_1d(a.min(0)).tolist(),max=np.atleast_1d(a.max(0)).tolist())
        idx=len(g['accessors']);g['accessors'].append(acc);return idx
    def finish(self):
        self.bin.extend(b'\0'*((-len(self.bin))%4));self.g['buffers'][0]['byteLength']=len(self.bin);j=json.dumps(self.g,separators=(',',':')).encode();j+=b' '*((-len(j))%4);return struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(self.bin))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(self.bin),0x004e4942)+self.bin

def export(parts,d,bones,weights,targets):
    b=GLB(scene(parts).export(file_type='glb',include_normals=False));g=b.g;nodes=g['nodes'];original=list(nodes[1:]);ids={};rest={};joint_ids=[];inv=[]
    # Single parent coordinate conversion, shared by geometry and joints.
    nodes[0]['rotation']=[-math.sqrt(.5),0,0,math.sqrt(.5)]
    for name,parent,p in bones:
        idx=len(nodes);ids[name]=idx;joint_ids.append(idx);rel=p-(rest[parent] if parent else 0);nodes.append({'name':name,'translation':rel.tolist()});nodes[ids[parent] if parent else 0].setdefault('children',[]).append(idx);rest[name]=p;M=np.eye(4);M[:3,3]=-p;inv.append(M.T.reshape(-1))
    g['skins']=[{'name':'PersonaV8','joints':joint_ids,'skeleton':ids['root'],'inverseBindMatrices':b.accessor(inv,'MAT4')}]
    # Stock glTF viewers import a material and preserved vertex colors. No custom shader.
    g['materials']=[{'name':'PersonaVertexColor','doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':.86}}]
    anim={'name':'PersonaGestureAndExpression','samplers':[],'channels':[]};times=np.linspace(0,2,25,dtype=np.float32);ti=b.accessor(times,'SCALAR',bounds=True)
    def channel(node,path,acc):
        s=len(anim['samplers']);anim['samplers'].append({'input':ti,'output':acc,'interpolation':'LINEAR'});anim['channels'].append({'sampler':s,'target':{'node':node,'path':path}})
    for name in pose(1):
        q=Rotation.from_euler('xyz',[pose(t)[name] for t in times],degrees=True).as_quat();channel(ids[name],'rotation',b.accessor(q,'VEC4'))
    for idx,node in enumerate(original,1):
        k=node['name'];node['skin']=0;mesh=g['meshes'][node['mesh']];prim=mesh['primitives'][0];j,w=weights[k];assert len(j)==g['accessors'][prim['attributes']['POSITION']]['count'];prim['attributes']['JOINTS_0']=b.accessor(j,'VEC4',5123,34962);prim['attributes']['WEIGHTS_0']=b.accessor(w,'VEC4',5126,34962);prim['attributes']['NORMAL']=b.accessor(parts[k].vertex_normals,'VEC3',5126,34962);prim['material']=0
        if k in targets:
            names=list(targets[k]);prim['targets']=[{'POSITION':b.accessor(targets[k][n],'VEC3',5126,34962,bounds=True)} for n in names];mesh['weights']=[0.]*len(names);mesh.setdefault('extras',{})['targetNames']=names;channel(idx,'weights',b.accessor([facial(t).get(n,0) for t in times for n in names],'SCALAR'))
    g['animations']=[anim];return b.finish()

def clearance(parts,bones,weights,targets,t):
    # Sample selected collision pairs; preserve intended contacts/overlaps by reporting deltas.
    from .audit import inside,samples,depth_hits,hair_parts
    p=deform(parts,bones,weights,targets,t)
    pairs={}
    for k in hair_parts(p):
        if k.startswith(('hair_back_','hair_side_')):pairs[k+'/bodice']=int(inside(samples(p[k],80),p['bodice']).sum())
    for side in ('L','R'):
        for k in ['palm_'+side,'thumb_'+side]+[f'finger_{side}_{i}' for i in range(4)]:pairs[k+'/bodice']=int(inside(samples(p[k],80),p['bodice']).sum())
    # Transform into the posed head coordinate frame to keep the front/angled views meaningful.
    hidx=next(i for i,b in enumerate(bones) if b[0]=='head');inv=np.linalg.inv(transforms(bones,pose(t))[hidx]);local={}
    for k,m in p.items():
        if k.startswith(('hair_','bang_','identity_flower','iris_','pupil_','face','upper_lid_','lower_lid_')):
            local[k]=m.copy();local[k].apply_transform(inv)
    cover=np.concatenate([m.triangles for k,m in local.items() if k.startswith(('hair_','bang_','identity_flower'))]);eye=[]
    if facial(t)['blink']<.1:
        for side in ('L','R'):
            pts=np.concatenate([samples(local['iris_'+side],48),samples(local['pupil_'+side],24)])
            baseline=np.concatenate([local[k].triangles for k in ('face','upper_lid_'+side,'lower_lid_'+side)])
            for angle in (-35,0,35):
                th=np.deg2rad(angle);dep=-np.sin(th)*pts[:,0]+np.cos(th)*pts[:,1];vis=depth_hits(pts,baseline,angle)>=dep-.0007;blocked=(depth_hits(pts,cover,angle)<dep-.0007)&vis
                eye.append({'eye':side,'angle':angle,'visible':int(vis.sum()),'blocked':int(blocked.sum())})
    return {'t':t,'collision_samples':pairs,'eye_visibility':eye}

def diagnostics(parts,bones,weights,targets):
    rest=deform(parts,bones,weights,targets,0,True);err=max(float(np.abs(rest[k].vertices-m.vertices).max()) for k,m in parts.items());samples=[]
    for t in [0,.5,1,1.25,1.6,2]:
        p=deform(parts,bones,weights,targets,t);bad=[];maxratio=0
        for k,m in parts.items():
            e=m.edges_unique;orig=np.linalg.norm(m.vertices[e[:,0]]-m.vertices[e[:,1]],axis=1);new=np.linalg.norm(p[k].vertices[e[:,0]]-p[k].vertices[e[:,1]],axis=1);ratio=new/np.maximum(orig,1e-9);maxratio=max(maxratio,float(ratio.max()));
            # blinking intentionally compresses eye geometry; report separately from skin stretch
            if not k.startswith(EYE_PREFIX) and (ratio>1.8).any():bad.append(k)
        samples.append({'t':t,'finite':all(np.isfinite(m.vertices).all() for m in p.values()),'stretch_warning_parts':bad,'max_edge_ratio_including_face':maxratio,'minimum_z':min(float(m.bounds[0,2]) for m in p.values())})
    clear=[clearance(parts,bones,weights,targets,t) for t in (0,1,1.6)];baseline=clear[0]['collision_samples'];
    for c in clear:c['new_collision_samples']={k:v-baseline[k] for k,v in c['collision_samples'].items() if v>baseline[k]}
    return {'joints':len(bones),'skinned_components':len(parts),'morph_components':len(targets),'rest_max_error_m':err,'pose_samples':samples,'sampled_clearance':clear,'notes':['Sampled edge stretch and ground bounds only; no exhaustive collision validation.','Garments below waist use rigid hips; not a walking-qualified rig.','Facial morphs are stylized approximations, not speech or anatomical eyelid simulation.']}
