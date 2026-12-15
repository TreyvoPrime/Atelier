import json
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from studio import virtuoso as v
from studio.core_runtime import Runtime
from production import virtuoso as runner

REV='19f2b0074cef629dec031679d4af6e05053f3e06'


def fixture():
    city=json.loads((Path(__file__).resolve().parents[1]/'benchmarks/environment-v4.json').read_text(encoding='utf-8'))
    world=city['city']['world_revision']
    jobs={'city':{'capability':'genesis4_city','args':city,'deps':[]},
          'audit':{'capability':'environment_city_audit','args':{},'deps':['city']},
          'surface':{'capability':'genesis4_surface','args':{'surface_id':'hall/wall','world_revision':world,
              'material_revision':'study-stone','substrate':'limestone','width':6,'height':3,'age':.8},'deps':[]},
          'landmark':{'capability':'genesis4_monument','args':{'id':'study-hall','width_m':32,'depth_m':18},'deps':[]},
          'timing':{'capability':'motion_timing','args':{'start':1,'stop':48,'steps':4},'deps':[]}}
    return {'version':'atelier.virtuoso/1','production':'studio-study','world_revision':world,'jobs':jobs,
            'beats':[{'id':'study','source':'Synthetic qualification exercise, not episode screenplay',
                      'requirements':[{'id':k,'capability':j['capability'],'job':k} for k,j in jobs.items()]}]}


def compile(r,mode='production'):
    return v.compile_recipe(r,code_revision=REV,mode=mode)


class VirtuosoTests(unittest.TestCase):
    def test_registered_handlers_and_receipts(self):
        c=compile(fixture())
        with tempfile.TemporaryDirectory() as d:
            result=runner.execute(c,d)
            self.assertEqual(len(result['run']['executed']),5)
            self.assertEqual(result['audit']['receipt_count'],5)
            self.assertTrue(result['audit']['all_declared_complete'])
            self.assertFalse(result['audit']['delivery_authorized'])
            self.assertEqual(runner.execute(c,d)['run']['executed'],[])
    def test_selective_and_fresh(self):
        r=fixture(); a=compile(r); changed=deepcopy(r); changed['jobs']['surface']['args']['maintenance']=.95
        b=compile(changed); diff=v.revision_diff(r,changed,code_revision=REV)
        self.assertEqual(diff['invalidated'],['surface'])
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as e:
            runner.execute(a,d); second=runner.execute(b,d); fresh=runner.execute(b,e)
            self.assertEqual(second['run']['executed'],['surface'])
            get=lambda x:{k:r['receipt']['artifact'] for k,r in x['audit']['operations'].items()}
            self.assertEqual(get(second),get(fresh))
    def test_unknown_handler(self):
        r=fixture(); r['jobs']['city']['capability']='unregistered'
        with self.assertRaises(ValueError): compile(r)
    def test_manifest_cannot_choose_mode(self):
        r=fixture(); r['mode']='engineering'
        with self.assertRaises(ValueError): compile(r)
    def test_unexpected_argument(self):
        r=fixture(); r['jobs']['surface']['args']['command']='synthetic prohibited field'
        with self.assertRaises(ValueError): compile(r)
    def test_wrong_world(self):
        r=fixture(); r['jobs']['city']['args']['city']['world_revision']='different'
        with self.assertRaises(ValueError): compile(r)
    def test_dependency_kind(self):
        r=fixture(); r['jobs']['audit']['deps']=['surface']
        with self.assertRaises(ValueError): compile(r)
    def test_unreferenced_job(self):
        r=fixture(); r['beats'][0]['requirements'].pop()
        with self.assertRaises(ValueError): compile(r)
    def test_gap_blocks_execution(self):
        r=fixture(); r['beats'][0]['requirements'].append({'id':'acting','capability':'anima_act'})
        c=compile(r); self.assertEqual(len(c['gaps']),1)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): runner.execute(c,d)
            self.assertFalse((Path(d)/'receipts').exists())
    def test_native_mode_and_no_blender(self):
        r=fixture(); r['jobs']['preview']={'capability':'genesis4_preview','args':{},'deps':['city','audit']}
        r['beats'][0]['requirements'].append({'id':'preview','capability':'genesis4_preview','job':'preview'})
        with self.assertRaises(ValueError): compile(r)
        with self.assertRaises(ValueError): compile(r,'engineering')
        c=compile(r,'research')
        with tempfile.TemporaryDirectory() as d,patch.object(runner.importlib.util,'find_spec',return_value=None):
            result=runner.execute(c,d)
            self.assertEqual(result['run']['status']['preview'],'failed')
            self.assertEqual(result['audit']['completed_native_reviews'],0)
            self.assertFalse(result['audit']['all_declared_complete'])
            self.assertEqual(result['audit']['receipt_count'],5)
    def test_corrupted_cache(self):
        c=compile(fixture())
        with tempfile.TemporaryDirectory() as d:
            result=runner.execute(c,d); record=result['audit']['operations']['city']['receipt']
            (Path(d)/'artifacts'/record['artifact']).write_bytes(b'corrupt')
            a=v.audit(c,Runtime(d,runner.handlers()))
            self.assertEqual(a['operations']['city']['status'],'ready')
            self.assertEqual(a['operations']['audit']['status'],'waiting')
            self.assertFalse(a['all_declared_complete'])
    def test_handler_failure_blocks_dependents(self):
        r=fixture(); r['jobs']['city']['args']['city']['nodes']['isolated']=[400,400]
        with tempfile.TemporaryDirectory() as d:
            result=runner.execute(compile(r),d)
            self.assertEqual(result['run']['status']['city'],'failed')
            self.assertEqual(result['run']['status']['audit'],'waiting')
            self.assertEqual(result['audit']['receipt_count'],3)
    def test_protected_fixture_unchanged(self):
        path=Path(__file__).resolve().parents[1]/'benchmarks/environment-v4.json'; original=path.read_bytes()
        with tempfile.TemporaryDirectory() as d: runner.execute(compile(fixture()),d)
        self.assertEqual(path.read_bytes(),original)
    def test_output_boundary(self):
        with self.assertRaises(ValueError): runner.cache_path('../outside')
        with self.assertRaises(ValueError): runner.cache_path('C:outside')
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'recipe.json'; p.write_text('{"jobs":{},"jobs":{}}')
            with self.assertRaises(ValueError): runner.read(p)


def planning_fixture():
    r=fixture()
    extra={
        'camera':('camera_candidates',{'bounds':[[-.4,-.3,0],[.4,.3,1.8]],'scale':'wide'},[]),
        'camera-review':('camera_diagnostics',{},['camera']),
        'effect':('effect_envelope',{'start':1,'end':48,'attack':8,'release':8},[]),
        'audio':('audio_windows',{'lines':[{'global_start':5,'global_end':20}],'frames':48,'silence':[[30,48]]},[]),
        'world':('world_state',{'schedule':{'actor':[{'start':1,'end':48,'activity':'idle'}]},'frame':24},[]),
        'rig':('rig_qualification',{'inventory':{'bones':['root','spine']},'required':{'bones':{'root':'root','torso':'spine'}}},[]),
        'budget':('render_budget',{'plan':{'frames':48},'seconds_per_frame':2,'bytes_per_frame':1000,'free_bytes':2**32},[]),
    }
    for key,(cap,args,deps) in extra.items():
        r['jobs'][key]={'capability':cap,'args':args,'deps':deps}
        r['beats'][0]['requirements'].append({'id':key,'capability':cap,'job':key})
    return r


class PlanningRoutesTests(unittest.TestCase):
    def test_all_planning_routes(self):
        with tempfile.TemporaryDirectory() as d:
            r=runner.execute(compile(planning_fixture()),d)
            self.assertTrue(r['audit']['all_declared_complete'],r['run'])
            self.assertEqual(r['audit']['receipt_count'],12)
            self.assertFalse(r['audit']['delivery_authorized'])
    def test_negative_gates(self):
        r=planning_fixture()
        r['jobs']['rig']['args']['inventory']['bones']=[]
        r['jobs']['budget']['args']['free_bytes']=0
        r['jobs']['camera']['args']['obstacles']=[[[-100,-100,-100],[100,100,100]]]
        with tempfile.TemporaryDirectory() as d:
            result=runner.execute(compile(r),d)
            for job in ('rig','budget','camera-review'):
                self.assertEqual(result['run']['status'][job],'failed')
            self.assertFalse(result['audit']['all_declared_complete'])
    def test_camera_revision_reuses_other_jobs(self):
        a=planning_fixture(); b=deepcopy(a); b['jobs']['camera']['args']['scale']='medium'
        self.assertEqual(set(v.revision_diff(a,b,code_revision=REV)['invalidated']),{'camera','camera-review'})
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as e:
            runner.execute(compile(a),d)
            revised=runner.execute(compile(b),d); fresh=runner.execute(compile(b),e)
            self.assertEqual(set(revised['run']['executed']),{'camera','camera-review'})
            get=lambda x:{k:r['receipt']['artifact'] for k,r in x['audit']['operations'].items()}
            self.assertEqual(get(revised),get(fresh))
    def test_catalog_contract_and_discovery(self):
        with patch.object(v,'find_spec',side_effect=lambda k:None if k=='bpy' else object()):
            catalog=v.catalog('research')
            self.assertEqual(catalog['camera_candidates']['contract']['required_args'],['bounds','scale'])
            self.assertFalse(catalog['genesis4_preview']['runtime_available'])
            self.assertNotIn('genesis4_preview',[r['id'] for r in v.discover('genesis4 preview native','research')])
            self.assertIn('camera_candidates',[r['id'] for r in v.discover('camera','production')])
    def test_mandatory_context(self):
        cap=v.context(compile(planning_fixture()),'camera-review',budget=16000)
        encoded=json.dumps(cap)
        self.assertIn('job:camera',encoded); self.assertIn('cap:camera_candidates',encoded)
        with self.assertRaises(ValueError): v.context(compile(planning_fixture()),'camera-review',budget=1)
    def test_preflight_limits(self):
        for job,key,val in [('camera','obstacles',[[]]*65),('audio','fps',30),('effect','end',9999999),('budget','free_bytes',-1)]:
            r=planning_fixture(); r['jobs'][job]['args'][key]=val
            with self.assertRaises(ValueError): compile(r)
    def test_legacy_camera_route(self):
        from production.synapse_departments import camera
        bounds=[[-.4,-.3,0],[.4,.3,1.8]]
        old={'scope':'c','inputs':{'c.bounds':bounds,'c.scale':'wide'}}
        new={'scope':'c','inputs':{'c.camera':{'bounds':bounds,'scale':'wide'}}}
        self.assertEqual(camera(old,{}),camera(new,{}))


class ApprovalTests(unittest.TestCase):
    def test_pin_exact_recipe_mode_and_revision(self):
        r=fixture(); a=compile(r); v.require_approval(a,a['approval_digest'])
        b=deepcopy(r); b['beats'][0]['source']='Different reviewed intent'
        for candidate in (compile(b),compile(r,'research'),v.compile_recipe(r,code_revision='a'*40)):
            with self.assertRaises(ValueError): v.require_approval(candidate,a['approval_digest'])
    def test_audit_dependency_provenance(self):
        c=compile(fixture())
        with tempfile.TemporaryDirectory() as d:
            a=runner.execute(c,d)['audit']; rows=a['operations']
            self.assertEqual(a['approval_digest'],c['approval_digest'])
            self.assertEqual(rows['audit']['dependency_artifacts'],{'city':rows['city']['receipt']['artifact']})
            self.assertEqual(rows['audit']['execution_key'],rows['audit']['receipt']['key'])
