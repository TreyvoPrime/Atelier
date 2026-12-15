"""Demand-driven, value-addressed execution of trusted local JSON operations."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import perf_counter

VERSION = 'atelier.accelerator.graph/4'
MAX_NODES = 512
MAX_INPUT = 4_000_000
MAX_VALUE = 16_000_000
MAX_RUN_BYTES = 128_000_000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf8')


def digest(data):
    return sha256(canonical(data)).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as f:
        return __import__('hashlib').file_digest(f, 'sha256').hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', value):
        raise ValueError('Invalid identifier')
    return value


@dataclass(frozen=True)
class Handler:
    revision: str
    domain: str
    call: object


def compile_graph(spec, handlers, runtime):
    """Validate every node, then demand-select only target dependency closure."""
    if not isinstance(spec, dict) or set(spec) != {'version', 'nodes', 'targets'} or spec['version'] != VERSION:
        raise ValueError('Invalid graph contract')
    if len(canonical(spec)) > MAX_INPUT or not isinstance(spec['nodes'], list) or not 1 <= len(spec['nodes']) <= MAX_NODES:
        raise ValueError('Graph input budget exceeded')
    nodes = {}
    for row in spec['nodes']:
        if not isinstance(row, dict) or set(row) != {'id', 'op', 'params', 'needs'}:
            raise ValueError('Invalid node shape')
        key = identifier(row['id']); op = identifier(row['op'])
        if key in nodes or op not in handlers or not isinstance(row['params'], dict) or not isinstance(row['needs'], dict):
            raise ValueError('Duplicate ID or unsupported operation/arguments')
        if set(row['params']) & set(row['needs']):
            raise ValueError('Dependency argument conflicts with parameter')
        for name, dep in row['needs'].items():
            identifier(name); identifier(dep)
        nodes[key] = json.loads(canonical(row))
    targets = spec['targets']
    if not isinstance(targets, list) or not targets or any(not isinstance(t, str) or t not in nodes for t in targets) or len(set(targets)) != len(targets):
        raise ValueError('Declare unique known targets')
    ordered = []; active = set(); done = set()
    def visit(key):
        if key in active: raise ValueError('Dependency cycle: ' + key)
        if key in done: return
        if key not in nodes: raise ValueError('Unknown dependency: ' + key)
        active.add(key)
        for dep in sorted(set(nodes[key]['needs'].values())): visit(dep)
        active.remove(key); done.add(key); ordered.append(key)
    for t in targets: visit(t)
    selected = ordered[:]
    for key in sorted(nodes): visit(key)
    pins = {op: {'revision': handlers[op].revision, 'domain': handlers[op].domain} for op in sorted({nodes[k]['op'] for k in selected})}
    body = {'version': VERSION, 'nodes': [nodes[k] for k in selected], 'targets': targets, 'pins': pins, 'runtime': runtime}
    # Full source recipe is approved, including dormant nodes; only selected nodes execute.
    approval = digest({'source': spec, 'body': body})
    return {**body, 'approval_digest': approval, 'skipped': sorted(set(nodes) - set(selected)), 'max_new_calls': len(selected)}


class Store:
    """Single-writer immutable cache. Corruption is an error, never a hit."""
    def __init__(self, root):
        self.root = Path(root).resolve(); self.root.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def locked(self):
        if (self.root/'INVALID').exists(): raise ValueError('Cache invalidated; quarantine it')
        lock = self.root/'worker.lock'
        try: lock.mkdir()
        except FileExistsError: raise RuntimeError('Cache locked; verify worker is gone before clearing lock')
        try: yield
        finally: lock.rmdir()

    def path(self, key):
        if not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{64}', key): raise ValueError('Invalid cache key')
        return self.root/key[:2]/(key+'.json')

    def read(self, key, identity):
        p = self.path(key)
        if not p.exists(): return None
        try:
            if p.stat().st_size > MAX_VALUE+MAX_INPUT+8192: raise ValueError('Receipt too large')
            r = json.loads(p.read_bytes())
            if set(r) != {'key', 'identity', 'value', 'value_sha256'} or r['key'] != key or r['identity'] != identity or digest(r['value']) != r['value_sha256']:
                raise ValueError('Receipt identity or value mismatch')
            if len(canonical(r['value'])) > MAX_VALUE: raise ValueError('Value too large')
            return r
        except (OSError, KeyError, TypeError, ValueError) as e:
            raise ValueError('Corrupt receipt; quarantine ' + str(p)) from e

    def put(self, key, receipt):
        p = self.path(key); p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists(): raise FileExistsError(p)
        temp = None
        try:
            with NamedTemporaryFile(dir=p.parent, delete=False) as f:
                temp = Path(f.name); f.write(canonical(receipt)); f.flush(); os.fsync(f.fileno())
            os.replace(temp, p)
        finally:
            if temp is not None: temp.unlink(missing_ok=True)


def execute(spec, handlers, runtime, store, approval, max_new, *, reuse=True):
    """Do not execute arbitrary code from recipes. Only trusted registered handlers."""
    t0 = perf_counter(); plan = compile_graph(spec, handlers, runtime)
    if plan['approval_digest'] != approval: raise ValueError('Exact reviewed graph digest required')
    if type(max_new) is not int or not 0 <= max_new <= MAX_NODES: raise ValueError('Explicit new-call budget required')
    by_id = {}; seen = {}; stats = []; calls = 0; retained = 0
    with store.locked():
        for row in plan['nodes']:
            started = perf_counter(); op = row['op']; handler = handlers[op]
            deps = {arg: by_id[dep] for arg, dep in row['needs'].items()}
            identity = {'version': VERSION, 'op': op, 'pin': plan['pins'][op], 'runtime': runtime,
                        'params': row['params'], 'inputs': {arg: r['value_sha256'] for arg, r in deps.items()}}
            key = digest(identity); status = 'computed'
            record = seen.get(key) if reuse else None
            if record is not None: status = 'in_run_reuse'
            elif reuse:
                record = store.read(key, identity)
                if record is not None: status = 'disk_reuse'
            if record is None:
                if calls >= max_new: raise RuntimeError('New-call budget exhausted; completed cache entries retained')
                calls += 1
                # Isolate handler arguments so it cannot mutate shared upstream values.
                args = json.loads(canonical({**row['params'], **{arg:r['value'] for arg,r in deps.items()}}))
                value = handler.call(**args); data = canonical(value)
                if len(data) > MAX_VALUE: raise ValueError('Operation output budget exceeded')
                record = {'key': key, 'identity': identity, 'value': json.loads(data), 'value_sha256': sha256(data).hexdigest()}
                if reuse: store.put(key, record)
            if not reuse or key not in seen:
                retained += len(canonical(record['value'])) + len(canonical(identity))
                if retained > MAX_RUN_BYTES: raise ValueError('Run memory payload budget exceeded')
            if reuse: seen[key] = record
            by_id[row['id']] = record
            stats.append({'id':row['id'],'op':op,'domain':handler.domain,'status':status,'value_sha256':record['value_sha256'],'seconds':perf_counter()-started})
    totals = Counter(s['status'] for s in stats); domains = {}
    for s in stats:
        d = domains.setdefault(s['domain'], {'computed':0,'reused':0,'seconds':0.0})
        d['computed'] += s['status']=='computed'; d['reused'] += s['status']!='computed'; d['seconds'] += s['seconds']
    return {'state':'local_results_review_required','approval_digest':approval,'reuse':reuse,'targets':{k:by_id[k]['value'] for k in plan['targets']},
            'target_hashes':{k:by_id[k]['value_sha256'] for k in plan['targets']},'nodes':stats,'counts':dict(totals),'domains':domains,
            'skipped':plan['skipped'],'new_calls':calls,'wall_seconds':perf_counter()-t0,'paid_api_calls':0,'delivery_approved':False}


def compare_runs(baseline, candidate):
    """Matched graph and all demanded node values; no quality/cost claims from proxies."""
    def values(run): return {n['id']:(n['op'], n['value_sha256']) for n in run['nodes']}
    if baseline['approval_digest'] != candidate['approval_digest'] or not values(baseline) or values(baseline) != values(candidate) or baseline['target_hashes'] != candidate['target_hashes']:
        raise ValueError('Graph or output mismatch; cannot qualify speedup')
    if baseline['reuse'] or not candidate['reuse'] or baseline['new_calls'] != len(baseline['nodes']):
        raise ValueError('Require no-reuse baseline and reuse candidate')
    if set(baseline['domains']) != set(candidate['domains']): raise ValueError('Domain mismatch')
    def speed(a,b):
        if not 0 < a or not 0 < b: raise ValueError('Invalid measured time')
        return a/b
    domains={k: speed(baseline['domains'][k]['seconds'],candidate['domains'][k]['seconds']) for k in baseline['domains']}
    wall=speed(baseline['wall_seconds'],candidate['wall_seconds'])
    return {'exact_json_values':True,'wall_speedup':wall,'domain_speedups':domains,'all_measured_domains_5x':all(x>=5 for x in domains.values()),
            'wall_5x':wall>=5,'new_calls_saved':baseline['new_calls']-candidate['new_calls'],
            'scope':'Measured demanded local JSON operations only; not native rendering, artistic equivalence or provider billing.'}
