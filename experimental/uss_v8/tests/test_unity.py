import copy,json,math,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np,trimesh as tr
from uss.core import Ledger,digest,file_hash
from uss.convergence import HANDOFF,BUILD_PIN,AREA_PIN,glb,compare_handoffs
from uss.unity import *

class UnityTests(unittest.TestCase):
    """Synthetic assets; mocked source and runtime probes. Never a native qualification."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.root=self.base/'areasona/v3';self.root.mkdir(parents=True);(self.root/'inputs').mkdir();(self.root/'models').mkdir();(self.root/'source').mkdir()
        for p in ('source/v3.py','source/areasona.py','source/verify.py','source/render_support.py','requirements.txt'):(self.root/p).touch()
        self.config={'schema':SCHEMA,'production':'even-roses-die','scene':'lakstin','input_origin':'operator-attested-native','areasona':{'checkout':str(self.base),'root':str(self.root)},'inputs':{},'buildsona_research':{'decision':'baseline-only','approved_commit':BUILD_PIN}}
        self.m={};self.src=tr.Scene();self.src.add_geometry(tr.creation.box(),node_name='mesh',geom_name='mesh');raw=self.src.export(file_type='glb')
        for f in sorted(REQUIRED|{f'fixture_extra_{i}.glb' for i in range(40-len(REQUIRED))}):
            p=self.root/'inputs'/f;p.write_bytes(raw);owner=KNOWN.get(f,'Vegasona');m={'schema':HANDOFF,'owner':owner,'entity':p.stem,'commit':BUILD_PIN if owner=='Buildsona' else 'a'*40,'native_revision':'synthetic','files':{f:file_hash(p)},'geometry':f,'coordinates':'Y-up GLB metres','provenance':'operator attestation simulated in test','metadata':{}};self.m[f]=m;self.write_entry(f)
        # All three mocks are deliberate: no real source checkout, runtime or native shape qualification.
        for target,kw in [('uss.unity.verify_checkout',{'side_effect':lambda path,pin:{'path':str(Path(path).resolve()),'commit':pin}}),('uss.unity.verify_area_checkout',{'side_effect':lambda path,pin,**kwargs:{'path':str(Path(path).resolve()),'commit':pin}}),('uss.convergence.verify_checkout',{'side_effect':lambda path,pin:{'path':str(Path(path).resolve()),'commit':pin}}),('uss.unity.runtime_versions',{'return_value':{k:{'required':v,'installed':v,'matches':True} for k,v in VERSIONS.items()}}),('uss.unity.native_shape',{'return_value':True}),('uss.unity.importlib.import_module',{'return_value':None})]:
            x=patch(target,**kw);x.start();self.addCleanup(x.stop)
        self.l=Ledger(self.base/'review.sqlite');self.addCleanup(self.l.db.close);self.addCleanup(self.tmp.cleanup)
    def write_entry(self,f):
        mp=self.root/'inputs'/(f+'.json');mp.write_text(json.dumps(self.m[f]));self.config['inputs'][f]={'format':'handoff','root':str(mp.parent),'manifest':mp.name,'manifest_sha256':file_hash(mp),'checkout':str(self.base)}
    def pre(self):return preflight(self.config)[0]
    def block(self,report,check):self.assertIn(check,[x['check'] for x in report['blockers']]);self.assertFalse(report['ready_to_attempt_generation'])
    def output(self):
        s=tr.Scene();placements=[];up=tr.transformations.rotation_matrix(-math.pi/2,[1,0,0]);inv=np.linalg.inv(up)
        for ident,asset,cat,pos,yaw,scale in [('B1','kordian_cottage','building',[2.,3.,.2],25.,1.),('T1','young_oak_variant1','tree',[5.,1.,.2],12.,.8)]:
            src=glb(self.root/'inputs'/(asset+'.glb'));mat=tr.transformations.rotation_matrix(math.radians(yaw),[0,0,1]);mat[:3,:3]*=scale;mat[:3,3]=pos;s.graph.update(frame_to=ident,matrix=up@mat@inv)
            for node in src.graph.nodes_geometry:
                nm,g=src.graph.get(node);s.add_geometry(src.geometry[g],node_name=ident+'::'+node,geom_name=ident+'::'+g,parent_node_name=ident,transform=nm)
            placements.append({'id':ident,'asset':asset,'category':cat,'position_m':pos,'yaw_deg':yaw,'scale':scale})
        scene=self.root/'models/lakstin_village_v3.glb';s.export(scene);layout=self.root/'layout.json';layout.write_text(json.dumps({'schema':'areasona-spatial-v3','units':'m','internal_up':'Z','export_up':'Y','input_sha256':{f:m['files'][f] for f,m in self.m.items()},'placements':placements,'buildings':[{'id':'B1'}]}));verify=self.root/'post_export_tests.json';verify.write_text(json.dumps({'status':'PASS','glb_sha256':file_hash(scene),'input_hashes_match':40,'instance_transforms_checked':2,'building_geometry_and_door_hierarchy_preserved':1,'foundation_supports_pass':1,'floor_conflict_triangles':0,'building_footprint_overlaps':0,'vegetation_and_props_clear_of_reserved_footprints':1}));return {'layout_sha256':file_hash(layout),'scene_sha256':file_hash(scene),'verification_sha256':file_hash(verify)}
    def test_preflight_fixture_determinism(self):
        a=self.pre();b=self.pre();self.assertTrue(a['ready_to_attempt_generation']);self.assertEqual(a['input_snapshot'],b['input_snapshot']);self.assertFalse(a['production_approved']);self.assertEqual(len([x for x in a['checks'] if x['check'].startswith('input:')]),40)
    def test_missing_source_attestation(self):
        self.config['input_origin']='fixture';self.block(self.pre(),'configuration')
    def test_missing_input(self):
        f='kordian_cottage.glb';(self.root/'inputs'/f).unlink();r=self.pre();self.block(r,'input_coverage');self.block(r,'input:'+f)
    def test_tamper_input(self):
        f='kordian_cottage.glb';(self.root/'inputs'/f).write_bytes(b'invalid');self.block(self.pre(),'input:'+f)
    def test_wrong_owner(self):
        f='terrain_lakstin.glb';self.m[f]['owner']='Vegasona';self.write_entry(f);self.block(self.pre(),'input:'+f)
    def test_explicit_fixture_rejected(self):
        f='kordian_cottage.glb';self.m[f]['metadata']['synthetic']=True;self.write_entry(f);self.block(self.pre(),'input:'+f)
    def test_unreviewed_buildsona_pin(self):
        f='kordian_cottage.glb';self.m[f]['commit']='b'*40;self.write_entry(f);self.block(self.pre(),'buildsona_research')
    def test_new_buildsona_exact_diff_approval(self):
        old=[copy.deepcopy(m) for m in self.m.values() if m['owner']=='Buildsona'];p=self.base/'baseline.json';p.write_text(json.dumps(old));new=[]
        for f,m in self.m.items():
            if m['owner']=='Buildsona':m['commit']='b'*40;self.write_entry(f);new.append(m)
        self.config['buildsona_research']={'decision':'reviewed-new-research','approved_commit':'b'*40,'baseline_root':str(self.base),'baseline_manifest':p.name,'baseline_sha256':file_hash(p)}
        self.block(self.pre(),'buildsona_research');self.config['buildsona_research']['approved_diff_digest']=digest(compare_handoffs(old,new));r=self.pre();self.assertTrue(r['ready_to_attempt_generation']);self.assertFalse(r['buildsona_research_merged'])
    def test_existing_outputs_block(self):
        (self.root/'layout.json').touch();self.block(self.pre(),'fresh_output_destination')
    def test_review_fixture_and_stale_preflight(self):
        pre=self.pre();out=self.output();r=review(self.config,pre,self.l,out);self.assertEqual(r['status'],'environment_review_candidate');self.assertFalse(r['production_approved']);self.assertEqual(r['scene_receipt']['metadata']['geometry_node_checks'],2)
        self.config['buildsona_research']['extra']='changed';self.assertRaisesRegex(ValueError,'changed or unqualified',review,self.config,pre,self.l,out)
    def test_stale_upstream_report(self):
        pre=self.pre();out=self.output();p=self.root/'post_export_tests.json';v=json.loads(p.read_text());v['foundation_supports_pass']=0;p.write_text(json.dumps(v));out['verification_sha256']=file_hash(p);self.assertRaisesRegex(ValueError,'verification report',review,self.config,pre,self.l,out)
    def test_mismatched_layout_input(self):
        pre=self.pre();out=self.output();p=self.root/'layout.json';v=json.loads(p.read_text());v['input_sha256']['terrain_lakstin.glb']='0'*64;p.write_text(json.dumps(v));out['layout_sha256']=file_hash(p);self.assertRaisesRegex(ValueError,'approved input hashes',review,self.config,pre,self.l,out)

class CheckoutTests(unittest.TestCase):
    def test_only_generated_reports_may_change_after_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);area=root/'areasona/v3';area.mkdir(parents=True)
            for n in ('validation.json','post_export_tests.json','source.py'):(area/n).write_text('original')
            def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True,stderr=subprocess.STDOUT).strip()
            git('init');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','fixture');pin=git('rev-parse','HEAD')
            self.assertEqual(verify_area_checkout(root,pin)['commit'],pin)
            (area/'validation.json').write_text('generated');(area/'post_export_tests.json').write_text('generated')
            self.assertRaises(ValueError,verify_area_checkout,root,pin)
            self.assertEqual(verify_area_checkout(root,pin,post_export=True)['commit'],pin)
            (area/'source.py').write_text('changed');self.assertRaisesRegex(ValueError,'tracked source changes',verify_area_checkout,root,pin,post_export=True)

class NativeShapeTests(unittest.TestCase):
    def test_door_missing(self):
        s=tr.Scene(tr.creation.box());self.assertRaisesRegex(ValueError,'door_00',native_shape,'stone_cottage.glb',s)
    def test_terrain_nodes_missing(self):
        s=tr.Scene(tr.creation.box());self.assertRaisesRegex(ValueError,'terrain_0',native_shape,'terrain_lakstin.glb',s)
    def test_door_node_present(self):
        s=tr.Scene(tr.creation.box());s.graph.update(frame_to='door_00',matrix=np.eye(4));self.assertTrue(native_shape('stone_cottage.glb',s))
if __name__=='__main__':unittest.main()
