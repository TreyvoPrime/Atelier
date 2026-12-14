"""Bake simulated garment positions into a portable glTF clip.
Existing clips are padded so morph target cardinality remains valid.
"""
from pathlib import Path
import argparse,json,hashlib
import numpy as np
from scipy.spatial.transform import Rotation
from . import wardrobe4 as w4, wardrobe5 as w5, identity, motion, release_v10 as rc

def read_scalar(g,index):
    a=g.g['accessors'][index];v=g.g['bufferViews'][a['bufferView']];off=v.get('byteOffset',0)+a.get('byteOffset',0)
    assert a['componentType']==5126 and a['type']=='SCALAR';return np.frombuffer(g.bin,dtype='<f4',count=a['count'],offset=off).copy()

def bake(raw,parts,bones,weights,frames,poses,fps=24):
    g=motion.GLB(raw);doc=g.g;ts=np.arange(len(poses),dtype=np.float32)/fps;time=g.accessor(ts,'SCALAR',bounds=True);animation={'name':'Wardrobe5_physics_baked','samplers':[],'channels':[]};err=0.
    def channel(node,path,acc):
        s=len(animation['samplers']);animation['samplers'].append({'input':time,'output':acc,'interpolation':'LINEAR'});animation['channels'].append({'sampler':s,'target':{'node':node,'path':path}})
    for idx,node in enumerate(doc['nodes']):
        k=node.get('name','')
        if 'mesh' not in node:
            if k in {b[0] for b in bones} and any(k in a for a in poses):channel(idx,'rotation',g.accessor(Rotation.from_euler('xyz',[a.get(k,(0,0,0)) for a in poses],degrees=True).as_quat(),'VEC4'))
            continue
        if k not in frames:continue
        m=doc['meshes'][node['mesh']];pr=m['primitives'][0];existing=m.get('weights',[]);n=len(existing);j,w=weights[k];base=parts[k].vertices;new=[]
        for frame in range(1,len(poses)):
            matrices=motion.transforms(bones,poses[frame]);M=np.einsum('nk,nkij->nij',w,matrices[j]);local=np.linalg.solve(M[:,:3,:3],(frames[k][frame]-M[:,:3,3])[:,:,None])[:,:,0];delta=(local-base).astype(np.float32);recon=np.einsum('nij,nj->ni',M[:,:3,:3],base+delta)+M[:,:3,3];err=max(err,float(np.abs(recon-frames[k][frame]).max()));new.append({'POSITION':g.accessor(delta,'VEC3',5126,34962,bounds=True)})
        extra=len(new)
        for a in doc['animations']:
            for ch in a['channels']:
                if ch['target']!={'node':idx,'path':'weights'}:continue
                sm=a['samplers'][ch['sampler']];old=read_scalar(g,sm['output']);assert len(old)%n==0;old=old.reshape(-1,n);sm['output']=g.accessor(np.pad(old,((0,0),(0,extra))).ravel(),'SCALAR')
        pr.setdefault('targets',[]).extend(new);m['weights']=existing+[0.]*extra;m.setdefault('extras',{}).setdefault('targetNames',[]).extend([f'physics_frame_{i:03d}' for i in range(1,len(poses))]);values=np.zeros((len(poses),n+extra),np.float32);values[1:,n:]=np.eye(extra);channel(idx,'weights',g.accessor(values.ravel(),'SCALAR'))
    doc['animations'].append(animation);return g.finish(),err

def run(character,pattern,out,support=False):
    out=Path(out);d,i=identity.load(json.loads(Path(character).read_text()));base,d,_,_=identity.generate(d,i);from dataclasses import replace
    c=w4.Composer(d,replace(w4.Costume(**json.loads(Path(pattern).read_text())),detail='support' if support else 'hero'));parts=c.build(base);b,w,t=rc.bind(parts,d)
    if support:parts,w,t,_=w5.lod(parts,c,b,w,t)
    with np.load(out/'cloth_cache.npz') as f:frames={k:f[k] for k in f.files}
    poses=json.loads((out/'motion.json').read_text())['poses'];raw,err=bake((out/'character.glb').read_bytes(),parts,b,w,frames,poses);(out/'character_physics.glb').write_bytes(raw);report=json.loads((out/'report.json').read_text());report.update(physics_glb_clips=len(motion.GLB(raw).g['animations']),physics_glb_max_reconstruction_error_m=err,physics_glb_sha256=hashlib.sha256(raw).hexdigest());(out/'report.json').write_text(json.dumps(report,indent=2));return report

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--character',required=True);ap.add_argument('--pattern',required=True);ap.add_argument('--out',required=True);ap.add_argument('--support',action='store_true');a=ap.parse_args();print(json.dumps(run(a.character,a.pattern,a.out,a.support),indent=2))
