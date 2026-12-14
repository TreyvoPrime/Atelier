"""USS V6: durable, explicitly approved review execution and bounded adaptations.
Trusted single-operator local runner. No automatic replay or canonical writes.
"""
import copy, json, time, uuid
from .core import canonical, digest, Message
from .directive import receipt, name, count, MAX_JOBS

class Adaptation:
    def __init__(self, director):
        self.d=director; self.l=director.ledger; self.db=self.l.db
        self.db.executescript('''CREATE TABLE IF NOT EXISTS v6_runs(id TEXT PRIMARY KEY,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v6_cache(key TEXT PRIMARY KEY,body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v6_proposals(id TEXT PRIMARY KEY,body TEXT NOT NULL);''')
    def _plan(self,pid):
        row=self.db.execute('SELECT body FROM v5_plans WHERE id=?',(pid,)).fetchone()
        if not row:raise KeyError('unknown plan')
        p=json.loads(row[0]); body={k:v for k,v in p.items() if k!='id'}
        if p['id']!=pid or digest(body)!=pid:raise ValueError('plan integrity')
        if self.d.compile(p['directive'])['id']!=pid:raise ValueError('stale plan: recompile and approve')
        if p['gaps']:raise ValueError('unresolved requirements')
        return p
    def _save(self,r):
        with self.db:self.db.execute('INSERT OR REPLACE INTO v6_runs VALUES(?,?)',(r['id'],canonical(r)))
    def inspect(self,rid):
        row=self.db.execute('SELECT body FROM v6_runs WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('unknown run')
        return json.loads(row[0])
    def _event(self,r,kind,**data):
        self.l.event('V6_'+kind,{'run':r['id'],'plan':r['plan'],**data})
    def start(self,pid,approved,*,cancel=None):
        if approved!=pid:raise PermissionError('exact plan approval required')
        p=self._plan(pid)
        r={'id':uuid.uuid4().hex,'plan':pid,'status':'running','calls':0,'cache_hits':0,'recovered':0,'jobs':{k:{'status':'pending','attempts':[]} for k in p['order']},'production_approved':False}
        self._save(r);self._event(r,'START');return self._drive(r,p,cancel)
    def recovery_token(self,rid,retry,reason):
        r=self.inspect(rid);name(reason)
        if not isinstance(retry,list) or len(set(retry))!=len(retry) or any(k not in r['jobs'] for k in retry):raise ValueError('invalid retry list')
        return digest(['uss.resume/6',r,sorted(retry),reason])
    def resume(self,rid,approved,*,retry=None,reason='resume pending work',cancel=None):
        retry=[] if retry is None else retry
        if approved!=self.recovery_token(rid,retry,reason):raise PermissionError('exact recovery approval required')
        r=self.inspect(rid);p=self._plan(r['plan']);d=p['directive'];scope=(d['production'],d['scene'])
        if r['status']=='review_complete':raise ValueError('run already complete')
        # Recover completed messages without executing the handler again. Running/failed messages remain uncertain.
        for k in p['order']:
            j=r['jobs'][k]
            if j['status']=='running':
                a=j['attempts'][-1];row=self.db.execute('SELECT status,result,body FROM messages WHERE id=?',(a['message'],)).fetchone()
                if row and row[0]=='done':
                    try:
                        inputs=self._inputs(r,p,k);route=self.d.routes[p['jobs'][k]['capability']]
                        expected=self._key(p,k,inputs);message=json.loads(row[2])
                        if a['key']!=expected or message['receiver']!=route.system or message['capability']!=route.capability or (message['production'],message['scene'])!=scope or message['payload']['inputs']!=inputs or message['payload']['args']!=p['jobs'][k]['args'] or message['payload']['context']!=p['jobs'][k]['context']:raise ValueError('recovery message mismatch')
                        value=json.loads(row[1]);asset=self.d._validate(route,value,*scope,inputs,d['budget']['max_instances'])
                        self._complete(r,k,route,asset,'recovered');r['recovered']+=1;a['outcome']='recovered';self._event(r,'RECOVERED',job=k)
                        self._cache(route,a['key'],value)
                    except Exception as e:j['status']='uncertain';j['error']=str(e)
                else:j['status']='uncertain';j['error']='message outcome not durably complete'
        # Verify existing completed receipts before resuming; invalidate no evidence silently.
        for k in p['order']:
            j=r['jobs'][k]
            if j['status']=='done':
                try:self.d._validate(self.d.routes[p['jobs'][k]['capability']],{'status':'review_complete','asset_id':j['asset_id']},*scope,self._inputs(r,p,k),d['budget']['max_instances'])
                except Exception as e:j['status']='invalid';j['error']=str(e)
        self._save(r)
        for k in retry:
            if r['jobs'][k]['status'] not in ('failed','uncertain','invalid'):raise ValueError('retry requires failed, invalid or uncertain job')
        # Explicit retries cover only named jobs; invalidate downstream done records if required.
        affected=set(retry)
        for k in p['order']:
            if any(x in affected for x in p['jobs'][k]['deps']):affected.add(k)
            j=r['jobs'][k]
            if k in retry or (k in affected and j['status']=='done') or j['status'] in ('blocked','cancelled'):
                j['status']='pending';j.pop('asset_id',None);j.pop('error',None)
        r['status']='running';self._save(r);self._event(r,'RESUME',retry=retry,reason=reason)
        return self._drive(r,p,cancel)
    def _inputs(self,r,p,k):
        deps=p['jobs'][k]['deps']
        if any(r['jobs'][x]['status']!='done' for x in deps):raise ValueError('dependency not complete')
        return {x:r['jobs'][x]['asset_id'] for x in deps}
    def _key(self,p,k,inputs):
        j=p['jobs'][k];d=p['directive']
        # Include objective and protected text conservatively; instance budget affects scene routes.
        return digest(['uss.cache/6',d['production'],d['scene'],j,inputs,d['objectives'],d.get('protected',[]),d['budget']['max_instances'] if j['route']['kind']=='scene' else None])
    def _cache(self,route,key,value):
        if route.cacheable:
            with self.db:self.db.execute('INSERT OR IGNORE INTO v6_cache VALUES(?,?)',(key,canonical(value)))
    def _complete(self,r,k,route,a,source):
        j=r['jobs'][k];j.update(status='done',asset_id=a['id'],source=source,owner=route.owner,qualification=route.qualification);j.pop('error',None)
    def _drive(self,r,p,cancel):
        d=p['directive'];scope=(d['production'],d['scene']);start=time.monotonic()
        for k in p['order']:
            state=r['jobs'][k];j=p['jobs'][k];route=self.d.routes[j['capability']]
            if state['status']!='pending':continue
            if cancel and cancel():state['status']='cancelled';self._save(r);continue
            if any(r['jobs'][x]['status']!='done' for x in j['deps']):state['status']='blocked';self._save(r);continue
            try:
                inputs=self._inputs(r,p,k)
                for aid in inputs.values():receipt(self.l,aid,*scope)
                if self.d.context(*scope,route.context_keys)!=j['context']:raise ValueError('context changed during run')
                key=self._key(p,k,inputs);row=self.db.execute('SELECT body FROM v6_cache WHERE key=?',(key,)).fetchone() if route.cacheable else None
                if row:
                    value=json.loads(row[0]);asset=self.d._validate(route,value,*scope,inputs,d['budget']['max_instances']);r['cache_hits']+=1;self._complete(r,k,route,asset,'reused')
                else:
                    if r['calls']>=d['budget']['max_calls']:raise ValueError('cumulative job-call budget exhausted')
                    m=Message('USS',route.system,'GENERATION_REQUEST',*scope,route.capability,{'args':j['args'],'inputs':inputs,'context':j['context'],'protected':d.get('protected',[]),'budget':{'max_instances':d['budget']['max_instances']} if route.kind=='scene' else {}})
                    r['calls']+=1;state['status']='running';a={'message':m.id,'key':key,'outcome':'started'};state['attempts'].append(a);self._save(r);self._event(r,'ATTEMPT',job=k,message=m.id)
                    value=self.d.bus.dispatch(m);asset=self.d._validate(route,value,*scope,inputs,d['budget']['max_instances'])
                    if self.d.context(*scope,route.context_keys)!=j['context']:raise ValueError('context changed during handler')
                    self._cache(route,key,value);self._complete(r,k,route,asset,'executed');a['outcome']='done'
            except Exception as e:
                state['status']='failed';state['error']=str(e)
                if state['attempts'] and state['attempts'][-1]['outcome']=='started':state['attempts'][-1]['outcome']='failed'
            self._save(r);self._event(r,'JOB',job=k,status=state['status'])
        # Verify completed results once more before declaring success, including inputs that changed during a handler.
        for k in p['order']:
            state=r['jobs'][k]
            if state['status']=='done':
                try:
                    route=self.d.routes[p['jobs'][k]['capability']]
                    if self.d.context(*scope,route.context_keys)!=p['jobs'][k]['context']:raise ValueError('context changed during run')
                    self.d._validate(route,{'status':'review_complete','asset_id':state['asset_id']},*scope,self._inputs(r,p,k),d['budget']['max_instances'])
                except Exception as e:state['status']='invalid';state['error']=str(e)
        r['status']='review_complete' if all(x['status']=='done' for x in r['jobs'].values()) else 'incomplete';r['duration_s']=r.get('duration_s',0)+time.monotonic()-start;self._save(r);self._event(r,'FINISH',status=r['status']);return r
    def impact(self,old,new):
        result=self.d.impact(old,new);changed=set(result['changed'])
        a,b=old['directive'],new['directive']
        if a['objectives']!=b['objectives']:changed.update(new['jobs'])
        if a['budget']['max_instances']!=b['budget']['max_instances']:changed.update(k for k,j in new['jobs'].items() if j['route'] and j['route']['kind']=='scene')
        affected=set(changed)
        for k in new['order']:
            if any(x in affected for x in new['jobs'][k]['deps']):affected.add(k)
        return {'changed':sorted(changed),'affected':sorted(affected),'unaffected':sorted(set(new['jobs'])-affected),'method':'declared graph plus objective and scene budget; verify receipts at execution'}
    def propose_density(self,rid,scene_job,asset_job,arg,target,*,allowed_args,reason):
        """Measured instance-count feedback; operator supplies explicit mapping to a declared Areasona argument.
        Does not place geometry. Proposal requires separate exact plan approval.
        """
        r=self.inspect(rid);p=self._plan(r['plan']);d=p['directive'];name(reason);name(arg);count(target,100000)
        if r['status']!='review_complete':raise ValueError('baseline run not complete')
        j=p['jobs'][scene_job];route=self.d.routes[j['capability']]
        if route.owner!='Areasona' or route.kind!='scene' or asset_job not in j['deps']:raise ValueError('composition ownership or dependency')
        if arg not in allowed_args or arg not in j['args'] or type(j['args'][arg])!=int:raise ValueError('unsupported adaptation argument')
        scope=(d['production'],d['scene']);inputs=self._inputs(r,p,scene_job)
        a=self.d._validate(route,{'status':'review_complete','asset_id':r['jobs'][scene_job]['asset_id']},*scope,inputs,d['budget']['max_instances']);aid=inputs[asset_job]
        actual=sum(i['asset_id']==aid for i in a['metadata']['instances']);other=len(a['metadata']['instances'])-actual
        if target+other>d['budget']['max_instances']:raise ValueError('proposed instance budget exceeded')
        if target==actual:raise ValueError('no measured change needed')
        candidate=copy.deepcopy(d);candidate['jobs'][scene_job]['args'][arg]=target
        q=self.d.compile(candidate)
        body={'schema':'uss.adaptation/6','baseline_run':rid,'baseline_plan':p['id'],'baseline_scene':a['id'],'candidate_plan':q['id'],'scene_job':scene_job,'asset_job':asset_job,'asset_id':aid,'argument':arg,'observed_count':actual,'target_count':target,'reason':reason,'impact':self.impact(p,q),'production_approved':False}
        ident=digest(body);out={'id':ident,**body}
        with self.db:self.db.execute('INSERT OR IGNORE INTO v6_proposals VALUES(?,?)',(ident,canonical(out)))
        self._event(r,'PROPOSAL',proposal=ident);return out
    def evaluate(self,proposal_id,candidate_run):
        row=self.db.execute('SELECT body FROM v6_proposals WHERE id=?',(proposal_id,)).fetchone()
        if not row:raise KeyError('unknown proposal')
        q=json.loads(row[0]);r=self.inspect(candidate_run)
        if digest({k:v for k,v in q.items() if k!='id'})!=proposal_id or q['id']!=proposal_id or r['plan']!=q['candidate_plan']:raise ValueError('proposal/run mismatch')
        p=self._plan(r['plan']);d=p['directive'];scope=(d['production'],d['scene']);scene=q['scene_job'];asset_job=q['asset_job']
        if r['status']!='review_complete':return {'status':'unresolved','proposal':proposal_id,'production_approved':False}
        a=self.d._validate(self.d.routes[p['jobs'][scene]['capability']],{'status':'review_complete','asset_id':r['jobs'][scene]['asset_id']},*scope,self._inputs(r,p,scene),d['budget']['max_instances']);actual=sum(i['asset_id']==r['jobs'][asset_job]['asset_id'] for i in a['metadata']['instances'])
        baseline=self.inspect(q['baseline_run']);unchanged={k:r['jobs'][k]['asset_id']==baseline['jobs'][k]['asset_id'] for k in q['impact']['unaffected']}
        out={'status':'validated_count' if actual==q['target_count'] and all(unchanged.values()) else 'unresolved','proposal':proposal_id,'before':q['observed_count'],'target':q['target_count'],'after':actual,'unaffected_receipts':unchanged,'production_approved':False,'limitations':'instance count and receipt checks only; no artistic or native qualification'}
        self._event(r,'EVALUATION',**out);return out
