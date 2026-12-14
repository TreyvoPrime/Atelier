"""Local, fixed-handler DAG executor with verifiable artifacts and review gates."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter, process_time
from studio.core_state import canonical, digest


def compile_jobs(plan, *, code_revision, world_revision):
    """Adapt existing Ascension jobs, or an explicit jobs mapping, to Core IR."""
    if not code_revision or world_revision is None:
        raise ValueError('Pin code and world revision')
    jobs, pending = {}, dict(plan['jobs'])
    blockers = set(plan.get('blockers', ()))
    if blockers-set(pending):
        raise ValueError('Unknown blocker')
    while pending:
        progress = False
        for name, row in list(pending.items()):
            deps = row['deps']
            if len(set(deps)) != len(deps) or any(d not in plan['jobs'] for d in deps):
                raise ValueError('Invalid dependencies')
            if not all(d in jobs for d in deps):
                continue
            payload = row['payload']
            stage = payload.get('stage', 'asset')
            # Global editorial data is relevant to audio/assembly, not every shot.
            context = plan.get('audio_plan') if stage in ('audio', 'assemble') else None
            if stage == 'assemble':
                context = [context, plan.get('scenes')]
            key = digest(['atelier.core/1', name, code_revision, world_revision, payload,
                          [jobs[d]['key'] for d in deps], context])
            jobs[name] = {'key': key, 'deps': deps, 'payload': payload, 'stage': stage,
                          'manual': bool(payload.get('manual') or stage == 'creator_review')}
            del pending[name]
            progress = True
        if not progress:
            raise ValueError('Cyclic job graph')
    return {'version': 'atelier.core/1', 'jobs': jobs, 'order': list(jobs), 'blockers': sorted(blockers)}


class Runtime:
    """Single local operator. Handlers are trusted Python functions, never strings.

    A handler returns bytes; this runtime is intentionally not a process sandbox
    or a distributed renderer. Failed jobs do not release dependents.
    """
    def __init__(self, root, handlers):
        self.root = Path(root)
        self.handlers = dict(handlers)
        for folder in ('artifacts', 'receipts', 'failures'):
            (self.root/folder).mkdir(parents=True, exist_ok=True)

    def _atomic(self, path, data):
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            f.write(data)
            temp = Path(f.name)
        try:
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def _store(self, data):
        if not isinstance(data, bytes) or not data:
            raise ValueError('Handler must return nonempty artifact bytes')
        key = hashlib.sha256(data).hexdigest()
        self._atomic(self.root/'artifacts'/key, data)
        return key

    def _artifact(self, key):
        if not isinstance(key, str) or len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
            raise ValueError('Invalid artifact hash')
        data = (self.root/'artifacts'/key).read_bytes()
        if hashlib.sha256(data).hexdigest() != key:
            raise ValueError('Artifact checksum mismatch')
        return data

    def _key(self, job, deps):
        return digest([job['key'], [[name, deps[name]['artifact']] for name in job['deps']]])

    def _receipt(self, key, manual):
        try:
            r = json.loads((self.root/'receipts'/(key+'.json')).read_text(encoding='utf-8'))
            if r['key'] != key or r['status'] != ('approved' if manual else 'completed') or (manual and not r.get('operator')):
                return None
            self._artifact(r['artifact'])
            return r
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def inspect(self, plan):
        done, status, keys = {}, {}, {}
        for name in plan['order']:
            job = plan['jobs'][name]
            if name in plan['blockers']:
                status[name] = 'blocked'
            elif not all(d in done for d in job['deps']):
                status[name] = 'waiting'
            else:
                key = self._key(job, done)
                keys[name] = key
                r = self._receipt(key, job['manual'])
                if r:
                    done[name] = r
                    status[name] = r['status']
                elif job['manual']:
                    status[name] = 'review_required'
                elif job['stage'] not in self.handlers:
                    status[name] = 'unsupported'
                else:
                    status[name] = 'ready'
        return status, done, keys

    def approve(self, plan, name, *, operator, evidence):
        status, _, keys = self.inspect(plan)
        if status.get(name) != 'review_required' or not operator:
            raise ValueError('Only ready manual reviews can be approved')
        key = keys[name]
        r = {'key': key, 'status': 'approved', 'operator': operator, 'artifact': self._store(evidence)}
        self._atomic(self.root/'receipts'/(key+'.json'), canonical(r).encode())
        return r

    def run(self, plan, *, max_jobs=20, instrument=False, priority=None):
        """Incremental ready queue; verify cached receipts and actual dependency reads.

        Only a single trusted local operator may mutate the runtime during a run.
        The final inspect independently verifies all eligible receipts. Measurements
        are outside artifact identity and include failed attempts.
        """
        if type(max_jobs) is not int or not 1 <= max_jobs <= 1000:
            raise ValueError('Invalid job budget')
        order=list(plan['order'] if priority is None else priority)
        if len(order)!=len(plan['jobs']) or set(order)!=set(plan['jobs']):
            raise ValueError('Invalid ready queue order')
        failures, done, executed, reused, rows = {}, {}, [], [], []
        pending=set(order); blockers=set(plan['blockers']); attempts=0
        start=perf_counter(); cpu_start=process_time()
        while pending:
            name=next((n for n in order if n in pending and n not in blockers and
                       all(d in done for d in plan['jobs'][n]['deps'])),None)
            if name is None: break
            pending.remove(name); job=plan['jobs'][name]; key=self._key(job,done)
            cached=self._receipt(key,job['manual'])
            if cached:
                done[name]=cached; reused.append(name); continue
            if job['manual'] or job['stage'] not in self.handlers: continue
            if attempts>=max_jobs: continue
            attempts+=1; t=perf_counter(); c=process_time(); size=None
            try:
                data = self.handlers[job['stage']](job['payload'], {d: self._artifact(done[d]['artifact']) for d in job['deps']})
                r = {'key': key, 'status': 'completed', 'artifact': self._store(data)}
                self._atomic(self.root/'receipts'/(key+'.json'), canonical(r).encode())
                done[name]=r; executed.append(name); size=len(data)
            except Exception as exc:
                failures[name] = type(exc).__name__+': '+str(exc)
                self._atomic(self.root/'failures'/(key+'.json'), canonical({'key': key, 'error': failures[name]}).encode())
            if instrument:
                rows.append({'job':name,'stage':job['stage'],'execution_key':key,
                             'status':'failed' if name in failures else 'completed',
                             'wall_seconds':perf_counter()-t,'parent_cpu_seconds':process_time()-c,
                             'artifact_bytes':size,'device':None,'energy_kwh':None,'external_usd':None})
        status, verified, _ = self.inspect(plan)
        status.update({name: 'failed' for name in failures})
        result={'status':status,'executed':executed,'failures':failures}
        if instrument:
            result['telemetry']={'wall_seconds':perf_counter()-start,'parent_cpu_seconds':process_time()-cpu_start,
                'attempted':attempts,'reused':[n for n in reused if n in verified],'operations':rows,
                'scope':'single-process wall and parent CPU times; excludes child CPU accounting, energy and billing'}
        return result
