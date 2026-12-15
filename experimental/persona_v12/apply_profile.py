"""Reproduce the V12 Dev2 profile revision from a V12 Dev1 benchmark GLB."""
import argparse, hashlib, json, struct
from pathlib import Path
import numpy as np
import trimesh
from profilecraft import profile, warp, normals, side_colors


def revise(src, dest, name):
    raw=Path(src).read_bytes(); n=struct.unpack_from('<I',raw,12)[0]
    g=json.loads(raw[20:20+n]); b=bytearray(raw[28+n:]); original=bytes(b)
    def arr(i):
        a=g['accessors'][i]; v=g['bufferViews'][a['bufferView']]
        dt={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        return np.frombuffer(b,dtype=dt,count=a['count']*k,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a['count'],k).copy()
    def replace(i,val):
        a=g['accessors'][i]; v=g['bufferViews'][a['bufferView']]
        val=np.ascontiguousarray(val,dtype={5126:'<f4',5121:'u1'}[a['componentType']]); off=v.get('byteOffset',0)+a.get('byteOffset',0)
        assert val.nbytes==arr(i).nbytes; b[off:off+val.nbytes]=val.tobytes()
        if 'min' in a:a.update(min=val.min(0).tolist(),max=val.max(0).tolist())
    parts={}; targets={}
    for m in g['meshes']:
        k=m['name']; pr=m['primitives'][0]; a=pr['attributes']
        parts[k]=trimesh.Trimesh(arr(a['POSITION']),arr(pr['indices']).reshape(-1,3),vertex_colors=arr(a['COLOR_0']),process=False)
        parts[k].metadata['export_normals']=arr(a['NORMAL'])
        targets[k]={nm:arr(mt['POSITION']) for nm,mt in zip(m.get('extras',{}).get('targetNames',[]),pr.get('targets',[]))}
    p=profile(parts,name); changed=[]
    for m in g['meshes']:
        k=m['name']; pr=m['primitives'][0]; at=pr['attributes']; old=parts[k]; q=old.copy(); q.vertices=warp(k,old.vertices,p)
        if np.array_equal(q.vertices.astype('f'),old.vertices.astype('f')):continue
        assert np.isfinite(q.vertices).all() and np.all(q.area_faces>1e-12)
        if k=='face':assert np.array_equal(q.vertices[:,[0,2]],old.vertices[:,[0,2]])
        changed.append(k); replace(at['POSITION'],q.vertices); replace(at['NORMAL'],normals(k,q,old.metadata['export_normals']))
        if k=='hair_base':replace(at['COLOR_0'],side_colors(k,q))
        for nm,mt in zip(m.get('extras',{}).get('targetNames',[]),pr.get('targets',[])):replace(mt['POSITION'],warp(k,old.vertices+targets[k][nm],p)-q.vertices)
    for an in g['animations']:
        for sm in an['samplers']:
            for i in (sm['input'],sm['output']):
                v=g['bufferViews'][g['accessors'][i]['bufferView']]; off=v.get('byteOffset',0); ln=v['byteLength']; assert bytes(b[off:off+ln])==original[off:off+ln]
    g['asset']['generator']='Persona V12 Dev2 / ProfileCraft depth revision';g['extras'].update(version='12.0.0-dev2',status='review_only')
    while len(b)%4:b.append(0)
    g['buffers'][0]['byteLength']=len(b); j=json.dumps(g,separators=(',',':')).encode(); j+=b' '*((-len(j))%4)
    dest=Path(dest); dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(b),0x004e4942)+b)
    scene=trimesh.load(dest,force='scene',process=False); triangles=sum(len(m.faces) for m in scene.geometry.values())
    assert triangles==sum(len(m.faces) for m in parts.values())
    return {'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'triangles':triangles,'changed_components':len(changed),'animation_buffers_preserved':True,'production_ready':False}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('character',choices=['kordian','flamora','miller','merchant']);ap.add_argument('source');ap.add_argument('destination');a=ap.parse_args();print(json.dumps(revise(a.source,a.destination,a.character),indent=2))
