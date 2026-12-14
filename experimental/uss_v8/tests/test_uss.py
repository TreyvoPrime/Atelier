import json, tempfile, unittest
from pathlib import Path
from uss.core import *
from uss.adapters import register, persona, environment, creature

class TestUSS(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.l=Ledger(self.root/'test.sqlite'); self.b=Bus(self.l)
    def tearDown(self):self.l.db.close(); self.temp.cleanup()
    def reg(self,name,cap,fn,status='available'):
        self.b.register(Manifest(name,'1',(cap,),'test fixture',status=status),{cap:fn})
    def test_schema(self):
        with self.assertRaises(ValueError): Message('a','b','bad','p','s','c')
        with self.assertRaises(ValueError): Message('a','b','GENERATION_REQUEST','p','s','c',{'n':float('nan')})
    def test_route_duplicate(self):
        calls=[]; self.reg('A','x',lambda m,b:calls.append(m.id) or {'value':7}); m=Message('USS','A','GENERATION_REQUEST','p','s','x'); self.assertEqual(self.b.dispatch(m),self.b.dispatch(m)); self.assertEqual(len(calls),1)
        with self.assertRaises(ValueError):self.b.dispatch(Message('USS','A','GENERATION_REQUEST','p','s','x',{'different':1},id=m.id))
    def test_ambiguous(self):
        self.reg('A','x',lambda m,b:1); self.reg('B','x',lambda m,b:2)
        with self.assertRaises(LookupError):self.b.request('USS','x',{},'p','s')
    def test_unavailable(self):
        self.reg('A','x',lambda m,b:1,'unavailable');self.assertEqual(self.b.discover('x'),[])
    def test_assistance(self):
        self.reg('A','x',lambda m,b:b.assist(m,'y',{'n':4}));self.reg('B','y',lambda m,b:m.payload['n']+1);self.assertEqual(self.b.request('USS','x',{},'p','s'),5)
        trace=self.l.trace();req=[e['body'] for e in trace if e['kind']=='ASSISTANCE_REQUEST'][0]; resp=[e['body'] for e in trace if e['kind']=='ASSISTANCE_RESPONSE'][0];self.assertEqual(req['correlation'],resp['correlation']);self.assertEqual(req['sender'],'A')
    def test_cycle(self):
        self.reg('A','x',lambda m,b:b.assist(m,'y',{}));self.reg('B','y',lambda m,b:b.assist(m,'x',{}))
        with self.assertRaises(RuntimeError):self.b.request('USS','x',{},'p','s')
    def test_context(self):
        self.assertEqual(self.l.revise('p/s',0,{'style':'cel'},'director'),1)
        with self.assertRaises(ValueError):self.l.revise('p/s',0,{},'director')
        with self.assertRaises(PermissionError):self.l.revise('p/s',1,{},'A')
        l=Ledger(self.root/'test.sqlite');self.assertEqual(l.context('p/s'),(1,{'style':'cel'}));l.db.close()
    def test_asset_integrity(self):
        f=self.root/'x';f.write_bytes(b'a');a=self.l.register({'root':str(self.root),'owner':'A','files':{'x':file_hash(f)},'dependencies':[]});self.assertEqual(self.l.asset(a['id']),a);f.write_bytes(b'b')
        with self.assertRaises(ValueError):self.l.asset(a['id'])
        with self.assertRaises(ValueError):safe_path(self.root,'../outside')
    def test_dependency_failures(self):
        def fail(m,b):raise ValueError('broken')
        self.reg('A','x',fail);self.reg('B','y',lambda m,b:3)
        r=execute({'a':{'capability':'x'},'b':{'capability':'y','deps':['a']},'c':{'capability':'y'}},self.b,'p','s');self.assertEqual([r['jobs'][x]['status'] for x in 'abc'],['failed','blocked','done']);self.assertFalse(r['complete'])
    def test_plan_cycle(self):
        with self.assertRaises(ValueError):plan({'a':{'capability':'x','deps':['a']}},self.b)
    def test_persona_buildsona_fursona_contract_fixtures(self):
        # Synthetic byte fixtures exercise exact source contract shapes, NOT native geometry.
        req={'spec':{'identity':{'name':'test'}},'source':'test-source'}; key=digest(req);p=self.root/key;p.mkdir()
        (p/'character.glb').write_bytes(b'fixture');(p/'review.jpg').write_bytes(b'fixture');(p/'report.json').write_text('{}');(p/'manifest.json').write_text(canonical({'key':key,'request':req,'status':'review_only','files':{n:file_hash(p/n) for n in ('character.glb','review.jpg','report.json')}}))
        env=self.root/'env';env.mkdir();(env/'courtyard_lod0.glb').write_bytes(b'fixture');(env/'courtyard.json').write_text(canonical({'name':'courtyard','revision':'test','units':'meters','file_up':'Y','authoring_up':'Z','doors':[{'id':'door_00','clear_frame_width':1.12,'clear_frame_height':2.32}],'lods':[{'file':'courtyard_lod0.glb','sha256':file_hash(env/'courtyard_lod0.glb')}]}))
        f=self.root/'fur';f.mkdir();(f/'creature.ply').write_bytes(b'fixture');files={'creature.ply':file_hash(f/'creature.ply')};m={'schema':'atelier.asset/0.1','generator':'fursona','units':'m','coordinate_system':'+Y forward,+Z up','revision':digest(files),'bounds_m':[[0,0,0],[.5,.7,1.0]],'files':files};(f/'asset.json').write_text(canonical(m))
        register(self.b,{'persona_vault':str(p),'buildsona_assets':str(env),'fursona_bundle':str(f)})
        r=execute({'character':{'capability':'character.retrieve'},'environment':{'capability':'environment.retrieve'},'creature':{'capability':'creature.retrieve','deps':['environment']}},self.b,'p','s');self.assertTrue(r['complete']);self.assertEqual(r['jobs']['creature']['result']['dependencies'],[r['jobs']['environment']['result']['id']]);self.assertTrue(any(e['kind']=='ASSISTANCE_REQUEST' for e in self.l.trace()))
        m['bounds_m'][1][1]=2.;(f/'asset.json').write_text(canonical(m));r=execute({'environment':{'capability':'environment.retrieve'},'creature':{'capability':'creature.retrieve','deps':['environment']}},self.b,'p','s');self.assertEqual(r['jobs']['creature']['status'],'failed')
    def test_unsupported(self):
        r=execute({'a':{'capability':'missing'}},self.b,'p','s');self.assertEqual(r['jobs']['a']['status'],'unsupported')
    def test_version(self):
        with self.assertRaises(ValueError):self.b.register(Manifest('A','1',('x',),'test',protocol='bad'),{'x':lambda m,b:1})
    def test_interrupted(self):
        self.reg('A','x',lambda m,b:3);m=Message('USS','A','GENERATION_REQUEST','p','s','x');self.l.db.execute('INSERT INTO messages VALUES(?,?,?,NULL)',(m.id,canonical(asdict(m)),'running'));self.l.db.commit()
        with self.assertRaises(RuntimeError):self.b.dispatch(m)
if __name__=='__main__':unittest.main()
