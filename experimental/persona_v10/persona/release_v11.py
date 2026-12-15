"""V11 dev1 native bridge. Existing V10 stays intact. Review-only output."""
import argparse,json,hashlib
from pathlib import Path
from dataclasses import asdict
import numpy as np
from scipy.spatial.transform import Rotation
from . import artistry_v11 as a, motion, performance as p, release_v10
from .run_v9 import build,sheet

def timed_states(profile):
    t=np.linspace(0,4,97,dtype='f');states=[]
    for time in t:
        def env(start,end):return float(a.smooth((time-start)/.12)*a.smooth((end-time)/.12))
        emotion={k:v*env(0,4) for k,v in a.EXPRESSIONS['Hope' if profile.gesture=='thoughtful' else 'Confidence'].items()}
        speech={}
        for start,end,name in [(0.2,.7,'AA'),(.7,1.15,'EE'),(1.15,1.6,'MBP'),(1.6,2.1,'OH'),(2.2,2.8,'FV'),(2.8,3.45,'OO')]:
            if start<=time<=end:speech={k:v*env(start,end) for k,v in a.VISEMES[name].items()}
        blink=max(np.exp(-((time-1.08)/.065)**2),np.exp(-((time-3.3)/.065)**2))
        states.append(a.blend(emotion,speech,{'blink':blink,'gaze_right':.45*env(2.25,3.9)}))
    return t,states

def append_clips(raw,profile):
    b=motion.GLB(raw);g=b.g
    ids={}
    for family,(rough,metal,_) in {**a.FABRIC,'hair':(.64,0,0),'skin':(.72,0,0),'eye':(.33,0,0)}.items():
        ids[family]=len(g['materials']);g['materials'].append({'name':'V11 '+family,'doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':metal,'roughnessFactor':rough}})
    for node in g['nodes']:
        if 'mesh' in node:
            for prim in g['meshes'][node['mesh']]['primitives']:prim['material']=ids[a.material_family(node['name'],profile)]
    def append(name,times,states,bones=None):
        an={'name':name,'samplers':[],'channels':[]};ti=b.accessor(times,'SCALAR',bounds=True)
        def channel(node,path,values,kind):
            ix=len(an['samplers']);an['samplers'].append({'input':ti,'output':b.accessor(values,kind),'interpolation':'LINEAR'});an['channels'].append({'sampler':ix,'target':{'node':node,'path':path}})
        for i,node in enumerate(g['nodes']):
            if 'mesh' in node:
                names=g['meshes'][node['mesh']].get('extras',{}).get('targetNames',[])
                data=np.array([[s.get(k,0) for k in names] for s in states],dtype='f').ravel()
                if len(names) and np.any(data):channel(i,'weights',data,'SCALAR')
            elif bones and node.get('name') in bones:channel(i,'rotation',bones[node['name']],'VEC4')
        if an['channels']:g['animations'].append(an)
    for name,state in {**a.EXPRESSIONS,**a.VISEMES}.items():
        if state:append('V11 '+name,np.array([0.,.4,1.0,1.5]),[{},state,state,{}])
    t,states=timed_states(profile)
    bones={}
    for name,axis,amp in [('head',[0,0,1],3 if profile.gesture=='thoughtful' else 5),('chest',[1,0,0],.8),('hair_secondary',[1,0,0],1.4),('cape',[1,0,0],1.3)]:
        bones[name]=Rotation.from_rotvec(np.radians(amp*np.sin(t*2*np.pi/4))[:,None]*np.asarray(axis)).as_quat()
    append('V11 Timed performance study',t,states,bones)
    g['extras']={'version':a.VERSION,'identity_profile':asdict(profile),'status':'review_only'}
    return b.finish()

def generate(spec,wardrobe,profile,out,repair=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    parts,d,identity,_,_,targets=build(spec,wardrobe)
    repairs=[]
    if repair:
        parts,repairs,_=release_v10.repair(parts,d)
        _,_,targets=release_v10.bind(parts,d)
    baseline={k:a.component_hash(m) for k,m in parts.items()}
    revised,targets=a.revise(parts,profile,targets);targets=a.extra_controls(revised,targets)
    bones=motion.skeleton(d,revised);weights={k:motion.skin_weights(k,m.vertices,d,bones) for k,m in revised.items()}
    report=a.inspect(revised,targets)
    if report['invalid_meshes'] or report['invalid_morphs'] or report['missing_recipe_controls']:raise ValueError(report)
    assert baseline=={k:a.component_hash(m) for k,m in parts.items()}
    raw=append_clips(p.export(revised,d,bones,weights,targets,wardrobe.material),profile)
    (out/'character.glb').write_bytes(raw)
    report.update(version=a.VERSION,profile=asdict(profile),joints=len(bones),clips=len(motion.GLB(raw).g['animations']),repairs=repairs,changed_components=sum(a.component_hash(revised[k])!=baseline[k] for k in revised),sha256=hashlib.sha256(raw).hexdigest(),production_ready=False,artistic_approval=False,blender_verified=False,atelierscene_verified=False,texture_forge_verified=False)
    (out/'report.json').write_text(json.dumps(report,indent=2))
    (out/'component_manifest.json').write_text(json.dumps({k:a.component_hash(m) for k,m in revised.items()},indent=2))
    f=(2.02*d.stature,.89*d.stature)
    sheet([(parts,0,f,'V10 BASELINE'),(revised,0,f,'V11 DEV1'),(revised,35,f,'V11 THREE QUARTER')],out/'comparison.jpg')
    return report

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',type=Path,required=True);parser.add_argument('--wardrobe',type=Path);parser.add_argument('--profile',choices=sorted(a.PROFILES),required=True);parser.add_argument('--out',type=Path,required=True);parser.add_argument('--repair',action='store_true');args=parser.parse_args()
    profile=a.PROFILES[args.profile];ward=p.Wardrobe(**json.loads(args.wardrobe.read_text())) if args.wardrobe else p.Wardrobe(material=profile.fabric if profile.fabric in p.FABRICS else 'linen')
    print(json.dumps(generate(args.spec,ward,profile,args.out,args.repair),indent=2))
if __name__=='__main__':main()
