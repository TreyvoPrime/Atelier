"""USS V1 local, single-operator communication and review ledger."""
from dataclasses import dataclass, asdict, field
from pathlib import Path
import hashlib, json, sqlite3, time, uuid, math

PROTOCOL = 'sona.link/1'
TYPES = frozenset('SYSTEM_REGISTER CAPABILITY_QUERY CAPABILITY_RESPONSE GENERATION_REQUEST GENERATION_RESPONSE CONTEXT_REQUEST CONTEXT_RESPONSE ASSET_AVAILABLE DEPENDENCY_REQUEST ASSISTANCE_REQUEST ASSISTANCE_RESPONSE REVISION_NOTICE VALIDATION_RESULT STATUS_UPDATE ERROR_REPORT'.split())
def canonical(x): return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()
def file_hash(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()
def safe_path(root, name):
    root=Path(root).resolve(); p=Path(name)
    if p.is_absolute(): raise ValueError('absolute asset path')
    p=(root/p).resolve()
    if not p.is_relative_to(root): raise ValueError('asset path escapes root')
    if not p.is_file(): raise FileNotFoundError(p)
    return p

def require_hash(root,name,expected):
    p=safe_path(root,name)
    if file_hash(p)!=expected: raise ValueError('asset hash mismatch: '+name)
    return p

@dataclass(frozen=True)
class Message:
    sender:str; receiver:str; kind:str; production:str; scene:str; capability:str
    payload:dict=field(default_factory=dict)
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    correlation:str=field(default_factory=lambda:uuid.uuid4().hex)
    version:str=PROTOCOL
    priority:int=0
    def __post_init__(self):
        if self.version!=PROTOCOL or self.kind not in TYPES: raise ValueError('unsupported message')
        for x in (self.sender,self.receiver,self.production,self.scene,self.capability,self.id,self.correlation):
            if not isinstance(x,str) or not x.strip() or len(x)>256: raise ValueError('invalid message field')
        if type(self.priority)!=int or not 0<=self.priority<=9 or not isinstance(self.payload,dict): raise ValueError('invalid payload/priority')
        if len(canonical(asdict(self)).encode())>1024*1024: raise ValueError('message too large')

class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS contexts(scope TEXT,revision INTEGER, data TEXT, actor TEXT, PRIMARY KEY(scope,revision));
        CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY,body TEXT);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,stamp REAL,kind TEXT,body TEXT);
        CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,body TEXT,status TEXT,result TEXT);''')
    def event(self,kind,body):
        with self.db: self.db.execute('INSERT INTO events(stamp,kind,body) VALUES(?,?,?)',(time.time(),kind,canonical(body)))
    def trace(self): return [dict(seq=s,stamp=t,kind=k,body=json.loads(b)) for s,t,k,b in self.db.execute('SELECT * FROM events ORDER BY seq')]
    def context(self,scope):
        row=self.db.execute('SELECT revision,data FROM contexts WHERE scope=? ORDER BY revision DESC LIMIT 1',(scope,)).fetchone()
        return (row[0],json.loads(row[1])) if row else (0,{})
    def revise(self,scope,expected,changes,actor):
        if actor!='director': raise PermissionError('director owns creative context')
        if not isinstance(changes,dict): raise ValueError('context object required')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE'); rev,old=self.context(scope)
            if rev!=expected: raise ValueError('stale context')
            new={**old,**changes}; self.db.execute('INSERT INTO contexts VALUES(?,?,?,?)',(scope,rev+1,canonical(new),actor))
        self.event('REVISION_NOTICE',{'scope':scope,'revision':rev+1,'actor':actor}); return rev+1
    def asset(self,id):
        row=self.db.execute('SELECT body FROM assets WHERE id=?',(id,)).fetchone()
        if not row: raise KeyError('unknown asset '+id)
        a=json.loads(row[0]); self.verify(a); return a
    @staticmethod
    def verify(a):
        if not a.get('files'): raise ValueError('asset needs files')
        for name,h in a['files'].items(): require_hash(a['root'],name,h)
    def register(self,a):
        a={**a,'production_approved':False}; self.verify(a)
        for dep in a.get('dependencies',[]): self.asset(dep)
        key=digest(a); a={**a,'id':key}
        with self.db: self.db.execute('INSERT OR IGNORE INTO assets VALUES(?,?)',(key,canonical(a)))
        self.event('ASSET_AVAILABLE',{'id':key,'owner':a['owner'],'dependencies':a.get('dependencies',[])})
        return a

@dataclass(frozen=True)
class Manifest:
    name:str; version:str; capabilities:tuple; provenance:str; protocol:str=PROTOCOL
    input_formats:tuple=('json',); output_formats:tuple=('json',); status:str='available'

class Bus:
    def __init__(self,ledger,max_depth=8): self.ledger=ledger; self.routes={}; self.systems={}; self.stack=[]; self.max_depth=max_depth
    def register(self,manifest,handlers):
        if manifest.protocol!=PROTOCOL or manifest.name in self.systems or set(manifest.capabilities)!=set(handlers) or not all(callable(h) for h in handlers.values()): raise ValueError('invalid registration')
        self.systems[manifest.name]=manifest
        for c,h in handlers.items(): self.routes.setdefault(c,{})[manifest.name]=h
        self.ledger.event('SYSTEM_REGISTER',asdict(manifest))
    def discover(self,capability):
        return sorted(n for n in self.routes.get(capability,{}) if self.systems[n].status=='available')
    def request(self,sender,capability,payload,production,scene,receiver=None,kind='GENERATION_REQUEST',correlation=None):
        options=self.discover(capability); receiver=receiver or (options[0] if len(options)==1 else 'unresolved')
        rev,context=self.ledger.context(production+'/'+scene)
        payload={**payload,'_context':{'revision':rev,'data':context}}
        m=Message(sender,receiver,kind,production,scene,capability,payload,correlation=correlation or uuid.uuid4().hex)
        return self.dispatch(m)
    def dispatch(self,m):
        body=canonical(asdict(m)); row=self.ledger.db.execute('SELECT body,status,result FROM messages WHERE id=?',(m.id,)).fetchone()
        if row:
            if row[0]!=body: raise ValueError('message ID collision')
            if row[1]=='done':
                result=json.loads(row[2]); self.ledger.event('REUSE',{'id':m.id}); return result
            raise RuntimeError('request already failed or interrupted; explicitly retry with a new id')
        if m.receiver not in self.discover(m.capability):
            self.ledger.event('ERROR_REPORT',{'id':m.id,'error':'unsupported or ambiguous capability'}); raise LookupError(m.capability)
        frame=(m.receiver,m.capability)
        if frame in self.stack or len(self.stack)>=self.max_depth: raise RuntimeError('assistance cycle/depth')
        with self.ledger.db: self.ledger.db.execute('INSERT INTO messages VALUES(?,?,?,NULL)',(m.id,body,'running'))
        self.stack.append(frame); start=time.monotonic(); self.ledger.event(m.kind,asdict(m))
        try:
            result=self.routes[m.capability][m.receiver](m,self); encoded=canonical(result)
            with self.ledger.db: self.ledger.db.execute('UPDATE messages SET status=?,result=? WHERE id=?',('done',encoded,m.id))
            self.ledger.event('ASSISTANCE_RESPONSE' if m.kind=='ASSISTANCE_REQUEST' else 'GENERATION_RESPONSE',{'request':m.id,'correlation':m.correlation,'sender':m.receiver,'receiver':m.sender,'duration_s':time.monotonic()-start,'result':result}); return result
        except Exception as e:
            with self.ledger.db: self.ledger.db.execute('UPDATE messages SET status=? WHERE id=?',('failed',m.id))
            self.ledger.event('ERROR_REPORT',{'id':m.id,'error':type(e).__name__,'detail':str(e)}); raise
        finally: self.stack.pop()
    def assist(self,m,capability,payload):
        return self.request(m.receiver,capability,payload,m.production,m.scene,kind='ASSISTANCE_REQUEST',correlation=m.correlation)

def plan(jobs,bus):
    if not isinstance(jobs,dict) or not jobs: raise ValueError('jobs required')
    order=[]; active=set(); done=set()
    def visit(k):
        if k in done:return
        if k in active:raise ValueError('dependency cycle')
        if k not in jobs:raise ValueError('missing dependency '+k)
        active.add(k); j=jobs[k]
        if set(j)-{'capability','deps','payload'}: raise ValueError('unknown job fields')
        for d in j.get('deps',[]):visit(d)
        active.remove(k); done.add(k); order.append(k)
    for k in jobs:visit(k)
    return {'order':order,'gaps':[k for k in order if len(bus.discover(jobs[k]['capability']))!=1]}

def execute(jobs,bus,production,scene):
    p=plan(jobs,bus); results={}
    for k in p['order']:
        j=jobs[k]; deps=j.get('deps',[])
        if any(results[d]['status']!='done' for d in deps):results[k]={'status':'blocked'}; continue
        if k in p['gaps']:results[k]={'status':'unsupported'};continue
        try:
            result=bus.request('USS',j['capability'],{**j.get('payload',{}),'inputs':{d:results[d]['result'] for d in deps}},production,scene)
            results[k]={'status':'done','result':result}
        except Exception as e:results[k]={'status':'failed','error':str(e)}
    return {'plan':p,'jobs':results,'complete':all(r['status']=='done' for r in results.values()),'production_approved':False}
