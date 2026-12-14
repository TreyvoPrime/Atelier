import copy,json,math,tempfile,unittest
from pathlib import Path
import numpy as np,trimesh as tr
from uss.core import Ledger,Bus,file_hash
from uss.directive import Director
from uss.adaptation import Adaptation
from uss.convergence import *

class ConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);(self.root/'inputs').mkdir();(self.root/'models').mkdir();self.l=Ledger(self.root/'ledger.sqlite')
        self.src=self.root/'inputs/house.glb';sc=tr.Scene();sc.add_geometry(tr.creation.box(),node_name='wall',geom_name='wall');sc.export(self.src)
        self.m={'schema':HANDOFF,'owner':'Buildsona','entity':'house','commit':BUILD_PIN,'native_revision':'rc2-review','files':{'house.glb':file_hash(self.src)},'geometry':'house.glb','coordinates':'Y-up GLB metres','provenance':'synthetic test','metadata':{}}
    def tearDown(self):self.l.db.close();self.t.cleanup()
    def asset(self):return intake(self.l,self.root/'inputs',self.m,'p','s')
    def layout(self,offset=0):
        pos=[1.,2.,3.];yaw=30.;scale=1.2;src=glb(self.src);s=tr.Scene();up=tr.transformations.rotation_matrix(-math.pi/2,[1,0,0]);inv=np.linalg.inv(up);m=tr.transformations.rotation_matrix(math.radians(yaw),[0,0,1]);m[:3,:3]*=scale;m[:3,3]=pos;mat=up@m@inv;mat[0,3]+=offset
        s.graph.update(frame_to='B1',matrix=mat)
        for node in src.graph.nodes_geometry:
            nm,g=src.graph.get(node);s.add_geometry(src.geometry[g],node_name='B1::'+node,geom_name='house::'+g,parent_node_name='B1',transform=nm)
        sp=self.root/'models/lakstin_village_v3.glb';s.export(sp);lp=self.root/'layout.json';lp.write_text(json.dumps({'schema':'areasona-spatial-v3','units':'m','internal_up':'Z','export_up':'Y','input_sha256':{'house.glb':file_hash(self.src)},'placements':[{'id':'B1','asset':'house','category':'building','position_m':pos,'yaw_deg':yaw,'scale':scale}]}))
        return {'layout_sha':file_hash(lp),'scene_sha':file_hash(sp)}
    def test_legacy_buildsona_unknown_recipe(self):
        p=self.root/'inputs/house.json';p.write_text(json.dumps({'name':'house','revision':'r1','units':'meters','file_up':'Y','authoring_up':'Z','lods':[{'file':'house.glb','sha256':file_hash(self.src)}]}));m=legacy_buildsona(p.parent,p.name,file_hash(p));self.assertEqual(m['entity'],'house');self.assertEqual(intake(self.l,p.parent,m,'p','s')['metadata']['geometry_stats']['triangles'],12)
    def test_intake_tamper(self):
        self.src.write_bytes(b'bad');self.assertRaises(ValueError,self.asset)
    def test_geometry_not_fixture_bytes(self):
        self.src.write_bytes(b'not glb');self.m['files']['house.glb']=file_hash(self.src);self.assertRaises(ValueError,self.asset)
    def test_handoff_diff(self):
        m=copy.deepcopy(self.m);m['native_revision']='r2';self.assertEqual(compare_handoffs([self.m],[m])['entries'][0]['status'],'changed');self.assertFalse(compare_handoffs([self.m],[m])['automatic_merge']);self.assertRaises(ValueError,compare_handoffs,[self.m,self.m],[m])
    def test_actual_glb_transforms(self):
        a=self.asset();kwargs=self.layout();r=area_review(self.l,self.root,'p','s',input_receipts={'house.glb':a['id']},**kwargs);self.assertEqual(r['metadata']['geometry_node_checks'],1);self.assertEqual(r['metadata']['instances'][0]['yaw_deg'],30.);self.assertEqual(r['metadata']['instances'][0]['scale'],1.2);self.assertFalse(r['production_approved'])
    def test_transform_mismatch(self):
        a=self.asset();kwargs=self.layout(.1);self.assertRaisesRegex(ValueError,'transform mismatch',area_review,self.l,self.root,'p','s',input_receipts={'house.glb':a['id']},**kwargs)
    def test_scope_mismatch(self):
        a=self.asset();kwargs=self.layout();self.assertRaisesRegex(ValueError,'scope',area_review,self.l,self.root,'other','s',input_receipts={'house.glb':a['id']},**kwargs)
    def test_missing_input(self):
        kwargs=self.layout();self.assertRaisesRegex(ValueError,'coverage',area_review,self.l,self.root,'p','s',input_receipts={},**kwargs)
    def test_native_approval_denied(self):
        a=self.asset();kwargs=self.layout();self.assertRaisesRegex(ValueError,'unsupported Areasona',area_review,self.l,self.root,'p','s',input_receipts={'house.glb':a['id']},commit='0'*40,**kwargs)
    def test_route_through_v6(self):
        d=Director(Bus(self.l));register_intake(d,'architecture.retrieve',self.root/'inputs',self.m);p=d.compile({'schema':'uss.directive/5','id':'test','production':'p','scene':'s','objectives':['review fixed asset'],'jobs':{'a':{'capability':'architecture.retrieve','deps':[],'args':{}}},'budget':{'max_calls':1,'max_instances':1}});a=Adaptation(d);r=a.start(p['id'],p['id']);self.assertEqual(r['status'],'review_complete');self.assertEqual(r['jobs']['a']['qualification'],'native_unqualified');self.assertEqual(r['calls'],1)
    def test_route_protection(self):
        d=Director(Bus(self.l));register_intake(d,'architecture.retrieve',self.root/'inputs',self.m);p=d.compile({'schema':'uss.directive/5','id':'test','production':'p','scene':'s','objectives':['review fixed asset'],'protected':['unverified requirement'],'jobs':{'a':{'capability':'architecture.retrieve','deps':[],'args':{}}},'budget':{'max_calls':1,'max_instances':1}});r=Adaptation(d).start(p['id'],p['id']);self.assertEqual(r['status'],'incomplete')
if __name__=='__main__':unittest.main()
