"""USS V5: trusted single-operator directive compilation and governed execution.
No arbitrary executable paths, native generator claims, or canonical writes.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import json, math, time, uuid
from .core import digest, canonical, Manifest, Message, file_hash

SCHEMA='uss.directive/5'
LAYOUT_CAPS={'scene.compose','scene.revise','environment.layout','population.place'}
MAX_JOBS=128
MAX_BYTES=1024*1024

def obj(x,fields,required=None):
    if not isinstance(x,dict) or set(x)-set(fields) or not set(fields if required is None else required)<=set(x):raise ValueError('invalid object fields')
    if len(canonical(x).encode())>MAX_BYTES:raise ValueError('object budget')
    return x

def name(x):
    if not isinstance(x,str) or not x.strip() or len(x)>128:raise ValueError('invalid identifier')
    return x

def count(x,limit=MAX_JOBS):
    if type(x)!=int or not 0<=x<=limit:raise ValueError('invalid budget')
    return x

def scope(p,s):return 'directive:'+digest([name(p),name(s)])

def receipt(ledger,aid,p,s,owner=None,seen=None,active=None):
    name(aid);seen=set() if seen is None else seen;active=set() if active is None else active
    if aid in active:raise ValueError('asset dependency cycle')
    if aid in seen:return
    if len(seen)+len(active)>=256:raise ValueError('asset dependency budget')
    a=ledger.asset(aid)
    if a.get('metadata',{}).get('scope')!=[p,s] or (owner and a['owner']!=owner):raise ValueError('receipt scope or owner mismatch')
    if digest({k:v for k,v in a.items() if k!='id'})!=aid:raise ValueError('receipt digest mismatch')
    active.add(aid)
    for d in a.get('dependencies',[]):receipt(ledger,d,p,s,seen=seen,active=active)
    active.remove(aid);seen.add(aid);return a

@dataclass(frozen=True)
class Route:
    capability:str
    system:str
    owner:str
    revision:str
    kind:str='asset'
    context_keys:tuple=()
    cacheable:bool=False
    qualification:str='review'

class Director:
    def __init__(self,bus):
        self.bus=bus;self.ledger=bus.ledger;self.routes={}
        self.ledger.db.executescript('''CREATE TABLE IF NOT EXISTS v5_plans(id TEXT PRIMARY KEY,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v5_runs(id TEXT PRIMARY KEY,plan TEXT NOT NULL,status TEXT NOT NULL,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v5_cache(key TEXT PRIMARY KEY,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v5_knowledge(scope TEXT,key TEXT,rev INTEGER,body TEXT,PRIMARY KEY(scope,key,rev));''')
    def register(self,r):
        for x in (r.capability,r.system,r.owner,r.revision):name(x)
        if r.kind not in {'asset','scene'} or r.qualification not in {'fixture','review','native_unqualified'}:raise ValueError('route contract')
        if (r.kind=='scene' or r.capability in LAYOUT_CAPS) and (r.owner!='Areasona' or r.kind!='scene'):raise ValueError('Areasona owns environment composition')
        if r.capability in self.routes or r.system not in self.bus.discover(r.capability):raise ValueError('missing or duplicate trusted route')
        if not isinstance(r.context_keys,tuple) or len(set(r.context_keys))!=len(r.context_keys):raise ValueError('context declaration')
        for k in r.context_keys:name(k)
        self.routes[r.capability]=r
    def remember(self,p,s,key,value,expected,actor='director',provenance='operator review'):
        """Review-only knowledge; canon authority remains Core. Optimistic revision."""
        if actor!='director':raise PermissionError('director-owned review knowledge')
        name(key);name(provenance);sc=scope(p,s);count(expected,2**31-1)
        body={'value':value,'provenance':provenance,'authority':'review_only'}
        if len(canonical(body).encode())>MAX_BYTES:raise ValueError('knowledge budget')
        with self.ledger.db:
            self.ledger.db.execute('BEGIN IMMEDIATE')
            old=self.ledger.db.execute('SELECT max(rev) FROM v5_knowledge WHERE scope=? AND key=?',(sc,key)).fetchone()[0] or 0
            if old!=expected:raise ValueError('stale knowledge')
            self.ledger.db.execute('INSERT INTO v5_knowledge VALUES(?,?,?,?)',(sc,key,old+1,canonical(body)))
        self.ledger.event('V5_KNOWLEDGE',{'scope':sc,'key':key,'revision':old+1});return old+1
    def context(self,p,s,keys):
        result={}
        for k in keys:
            r=self.ledger.db.execute('SELECT rev,body FROM v5_knowledge WHERE scope=? AND key=? ORDER BY rev DESC LIMIT 1',(scope(p,s),k)).fetchone()
            if r:result[k]={'revision':r[0],**json.loads(r[1])}
        if len(canonical(result).encode())>MAX_BYTES:raise ValueError('context capsule budget')
        return result
    def compile(self,d):
        obj(d,('schema','id','production','scene','objectives','jobs','budget','unresolved','protected'),('schema','id','production','scene','objectives','jobs','budget'))
        if d['schema']!=SCHEMA:raise ValueError('directive schema')
        p,s=name(d['production']),name(d['scene']);name(d['id'])
        for field in ('objectives','unresolved','protected'):
            values=d.get(field,[])
            if not isinstance(values,list) or len(values)>128 or not all(isinstance(v,str) and 0<len(v)<=1000 for v in values):raise ValueError('intent fields')
        if not d['objectives']:raise ValueError('objectives required')
        budget=obj(d['budget'],('max_calls','max_instances'));count(budget['max_calls']);count(budget['max_instances'],100000)
        jobs=d['jobs']
        if not isinstance(jobs,dict) or not 1<=len(jobs)<=MAX_JOBS:raise ValueError('job count')
        active=set();done=set();order=[];rows={};gaps=list(d.get('unresolved',[]))
        def visit(k):
            name(k)
            if k in active:raise ValueError('dependency cycle')
            if k in done:return
            if k not in jobs:raise ValueError('missing dependency '+k)
            active.add(k);j=obj(jobs[k],('capability','deps','args'));cap=name(j['capability'])
            if not isinstance(j['deps'],list) or len(j['deps'])>MAX_JOBS or len(set(j['deps']))!=len(j['deps']) or not isinstance(j['args'],dict):raise ValueError('invalid job')
            for dep in j['deps']:visit(dep)
            r=self.routes.get(cap);ctx=self.context(p,s,r.context_keys) if r else {}
            if not r or r.system not in self.bus.discover(cap):gaps.append(k+': unavailable capability')
            elif set(ctx)!=set(r.context_keys):gaps.append(k+': missing required context')
            rows[k]={'capability':cap,'deps':j['deps'],'args':j['args'],'route':asdict(r) if r else None,'context':ctx}
            order.append(k);active.remove(k);done.add(k)
        for k in sorted(jobs):visit(k)
        # V5 direct dispatch uses only scoped capsules, not V1 full context injection.
        body={'schema':'uss.plan/5','directive':d,'order':order,'jobs':rows,'gaps':gaps,'production_approved':False}
        body=json.loads(canonical(body));pid=digest(body);plan={'id':pid,**body}
        with self.ledger.db:self.ledger.db.execute('INSERT OR IGNORE INTO v5_plans VALUES(?,?)',(pid,canonical(plan)))
        self.ledger.event('V5_COMPILE',{'plan':pid,'gaps':gaps,'jobs':order});return plan
    def _validate(self,r,result,p,s,inputs,max_instances):
        obj(result,('status','asset_id'),('status','asset_id'))
        if result['status']!='review_complete':raise ValueError('handler reported unresolved')
        a=receipt(self.ledger,result['asset_id'],p,s,r.owner)
        if not set(inputs.values())<=set(a.get('dependencies',[])):raise ValueError('missing direct input receipts')
        if r.kind=='scene':
            meta=a['metadata'];instances=meta.get('instances');
            from .core import require_hash
            candidates=[n for n in a['files'] if n.endswith('.json')]
            if len(candidates)!=1:raise ValueError('scene contract needs one JSON artifact')
            raw=json.loads(require_hash(a['root'],candidates[0],a['files'][candidates[0]]).read_text())
            if raw!=meta or meta.get('schema')!='uss.scene/1' or meta.get('production_approved') is not False:raise ValueError('scene artifact and receipt disagree')
            if not isinstance(instances,list) or len(instances)>max_instances:raise ValueError('instance budget')
            ids=set(); allowed=set(inputs.values());represented=set()
            # Validate identity, explicit transforms and input receipts; not visual/physical qualification.
            for i in instances:
                obj(i,('id','asset_id','xyz_m'));ident=name(i['id']);aid=i['asset_id'];xyz=i['xyz_m']
                if ident in ids or aid not in allowed or not isinstance(xyz,list) or len(xyz)!=3 or not all(type(v) in (int,float) and math.isfinite(v) for v in xyz):raise ValueError('invalid scene instance')
                ids.add(ident);represented.add(aid);receipt(self.ledger,aid,p,s)
            # Dressed actor replaces body; no double-body assembly.
            replaced=set()
            for aid in allowed:
                dep=receipt(self.ledger,aid,p,s)
                if dep['owner']=='Wardrobe' and dep.get('metadata',{}).get('combined_character'):
                    replaced.update(x for x in dep.get('dependencies',[]) if x in allowed and receipt(self.ledger,x,p,s)['owner']=='Persona')
            if represented & replaced or not (allowed-replaced)<=represented:raise ValueError('scene coverage or duplicate body')
            if meta.get('coordinate_system')!='Z-up metres':raise ValueError('scene coordinate convention')
        return a
    def run(self,pid,approved,*,cancel=None):
        if approved!=pid:raise PermissionError('explicit exact plan approval required')
        row=self.ledger.db.execute('SELECT body FROM v5_plans WHERE id=?',(pid,)).fetchone()
        if not row:raise KeyError('unknown plan')
        plan=json.loads(row[0]);body={k:v for k,v in plan.items() if k!='id'}
        if digest(body)!=pid:raise ValueError('plan integrity')
        d=plan['directive'];p,s=d['production'],d['scene'];fresh=self.compile(d)
        if fresh['id']!=pid:raise ValueError('stale plan: recompile and approve')
        if plan['gaps']:raise ValueError('unresolved requirements: execution denied')
        run=uuid.uuid4().hex;results={};calls=hits=0;start=time.monotonic()
        def save(status):
            out={'id':run,'plan':pid,'status':status,'jobs':results,'calls':calls,'cache_hits':hits,'duration_s':time.monotonic()-start,'production_approved':False}
            with self.ledger.db:self.ledger.db.execute('INSERT OR REPLACE INTO v5_runs VALUES(?,?,?,?)',(run,pid,status,canonical(out)))
            return out
        save('running')
        for k in plan['order']:
            j=plan['jobs'][k];r=self.routes[j['capability']]
            if cancel and cancel():results[k]={'status':'cancelled'};save('running');continue
            if any(results[x]['status']!='done' for x in j['deps']):results[k]={'status':'blocked'};save('running');continue
            inputs={x:results[x]['asset_id'] for x in j['deps']}
            try:
                for aid in inputs.values():receipt(self.ledger,aid,p,s)
                if self.context(p,s,r.context_keys)!=j['context']:raise ValueError('context changed during run')
                # Protected directives are visible to every handler; changing them invalidates reuse.
                key=digest([p,s,j['route'],j['args'],j['context'],inputs,d.get('protected',[]),d['budget']['max_instances'] if r.kind=='scene' else None])
                cache=self.ledger.db.execute('SELECT body FROM v5_cache WHERE key=?',(key,)).fetchone() if r.cacheable else None
                if cache:
                    value=json.loads(cache[0]);a=self._validate(r,value,p,s,inputs,d['budget']['max_instances']);hits+=1;source='reused'
                else:
                    if calls>=d['budget']['max_calls']:raise ValueError('job-call budget exhausted')
                    calls+=1
                    # Explicit scoped context; direct dispatch avoids V1's full-context injection.
                    msg=Message('USS',r.system,'GENERATION_REQUEST',p,s,r.capability,{'args':j['args'],'inputs':inputs,'context':j['context'],'protected':d.get('protected',[]),'budget':{'max_instances':d['budget']['max_instances']} if r.kind=='scene' else {}})
                    value=self.bus.dispatch(msg);a=self._validate(r,value,p,s,inputs,d['budget']['max_instances']);source='executed'
                    if r.cacheable:
                        with self.ledger.db:self.ledger.db.execute('INSERT OR IGNORE INTO v5_cache VALUES(?,?)',(key,canonical(value)))
                results[k]={'status':'done','asset_id':a['id'],'owner':r.owner,'source':source,'qualification':r.qualification}
            except Exception as exc:results[k]={'status':'failed','error':str(exc)}
            self.ledger.event('V5_JOB',{'run':run,'job':k,**results[k]});save('running')
        return save('review_complete' if all(x['status']=='done' for x in results.values()) else 'incomplete')
    def impact(self,old,new):
        if old['directive']['production']!=new['directive']['production'] or old['directive']['scene']!=new['directive']['scene']:raise ValueError('different scope')
        changed=set(old['jobs'])^set(new['jobs']);changed.update(k for k in set(old['jobs'])&set(new['jobs']) if old['jobs'][k]!=new['jobs'][k])
        if old['directive'].get('protected',[])!=new['directive'].get('protected',[]):changed.update(new['jobs'])
        affected=set(changed)
        for k in new['order']:
            if any(x in affected for x in new['jobs'][k]['deps']):affected.add(k)
        return {'changed':sorted(changed),'affected':sorted(affected),'unaffected':sorted(set(new['jobs'])-affected),'method':'declared dependencies; actual cache verified at execution'}
