import json, unittest, struct
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from persona import identity,motion
ROOT=Path(__file__).resolve().parent.parent

def read(g,raw,index):
    a=g['accessors'][index];v=g['bufferViews'][a['bufferView']];n={'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];dtype={5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[a['componentType']];return np.frombuffer(raw,dtype=dtype,count=a['count']*n,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,n)

class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d,i=identity.load(json.loads((ROOT/'designs_v7/rosery.json').read_text()));cls.parts,cls.d,*_=identity.generate(d,i);cls.b=motion.skeleton(cls.d,cls.parts);cls.w={k:motion.skin_weights(k,m.vertices,cls.d,cls.b) for k,m in cls.parts.items()};cls.m=motion.morphs(cls.parts,cls.d);cls.raw=motion.export(cls.parts,cls.d,cls.b,cls.w,cls.m);p=motion.GLB(cls.raw);cls.g,cls.bin=p.g,p.bin
    def test_hierarchy(self):
        names=[b[0] for b in self.b];self.assertEqual(len(names),40);self.assertEqual(len(set(names)),len(names));seen=set()
        for n,p,_ in self.b:
            self.assertTrue(p is None or p in seen);seen.add(n)
    def test_weights(self):
        for j,w in self.w.values():
            self.assertTrue((j<len(self.b)).all());self.assertTrue((w>=0).all());np.testing.assert_allclose(w.sum(1),1,atol=1e-6)
    def test_rest_preserves_geometry(self):
        p=motion.deform(self.parts,self.b,self.w,self.m,0,True)
        for k,m in self.parts.items():np.testing.assert_allclose(p[k].vertices,m.vertices,atol=1e-7)
    def test_motion_changes_hand_not_feet(self):
        p=motion.deform(self.parts,self.b,self.w,self.m,1);self.assertGreater(np.linalg.norm(p['palm_R'].vertices-self.parts['palm_R'].vertices,axis=1).mean(),.02);np.testing.assert_allclose(p['sole_L'].vertices,self.parts['sole_L'].vertices,atol=1e-7)
    def test_blink_preserves_neutral_and_hides_iris(self):
        k='iris_L';v=self.parts[k].vertices;d=self.m[k]['blink'];self.assertLess(np.ptp((v+d)[:,2]),.1*np.ptp(v[:,2]));self.assertGreater(d[:,1].min(),.015)
    def test_glb_header_buffer(self):
        magic,version,length=struct.unpack_from('<4sII',self.raw);self.assertEqual((magic,version,length),(b'glTF',2,len(self.raw)));self.assertEqual(self.g['buffers'][0]['byteLength'],len(self.bin))
    def test_export_skin_and_animation(self):
        g=self.g;self.assertEqual(len(g['skins'][0]['joints']),40);self.assertEqual(len(g['animations']),1)
        for n in g['nodes']:
            if 'mesh' not in n:continue
            self.assertEqual(n['skin'],0);p=g['meshes'][n['mesh']]['primitives'][0];a=p['attributes'];j=read(g,self.bin,a['JOINTS_0']);w=read(g,self.bin,a['WEIGHTS_0']);self.assertEqual(len(j),len(read(g,self.bin,a['POSITION'])));self.assertTrue((j<40).all());np.testing.assert_allclose(w.sum(1),1,atol=1e-6)
        for c in g['animations'][0]['channels']:
            s=g['animations'][0]['samplers'][c['sampler']];times=read(g,self.bin,s['input']);self.assertTrue((np.diff(times[:,0])>0).all());o=read(g,self.bin,s['output']);n=g['nodes'][c['target']['node']];expected=len(times)*(len(g['meshes'][n['mesh']]['weights']) if c['target']['path']=='weights' else 1);self.assertEqual(len(o),expected)
    def test_serialized_pose_matches_cpu(self):
        # Independent evaluation of the actual serialized glTF at keyframe 12.
        g=self.g;skin=g['skins'][0];inverse=read(g,self.bin,skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);parent={c:i for i,n in enumerate(g['nodes']) for c in n.get('children',[])};rot={};mw={}
        for c in g['animations'][0]['channels']:
            s=g['animations'][0]['samplers'][c['sampler']];n=c['target']['node'];o=read(g,self.bin,s['output']);
            if c['target']['path']=='rotation':rot[n]=o[12]
            else:mw[n]=o.reshape(25,-1)[12]
        glob={}
        def matrix(i):
            if i in glob:return glob[i]
            n=g['nodes'][i];m=np.eye(4);m[:3,3]=n.get('translation',[0,0,0]);m[:3,:3]=Rotation.from_quat(rot.get(i,n.get('rotation',[0,0,0,1]))).as_matrix();glob[i]=matrix(parent[i])@m if i in parent else m;return glob[i]
        cpu=motion.deform(self.parts,self.b,self.w,self.m,1)
        for i,n in enumerate(g['nodes']):
            if 'mesh' not in n:continue
            p=g['meshes'][n['mesh']]['primitives'][0];a=p['attributes'];v=read(g,self.bin,a['POSITION']).astype(float)
            for target,x in zip(p.get('targets',[]),mw.get(i,[])):v+=read(g,self.bin,target['POSITION'])*x
            v=np.column_stack((v,np.ones(len(v))));j=read(g,self.bin,a['JOINTS_0']);w=read(g,self.bin,a['WEIGHTS_0']);M=np.array([np.linalg.inv(matrix(i))@matrix(ji)@iv for ji,iv in zip(skin['joints'],inverse)]);out=sum(np.einsum('nij,nj->ni',M[j[:,k]],v)[:,:3]*w[:,k,None] for k in range(4));np.testing.assert_allclose(out,cpu[n['name']].vertices,atol=3e-7)
    def test_deterministic(self):self.assertEqual(self.raw,motion.export(self.parts,self.d,self.b,self.w,self.m))
