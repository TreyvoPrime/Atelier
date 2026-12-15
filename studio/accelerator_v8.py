"""Revision capsules: bounded context, guarded data patches and review accounting."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf8')


def digest(value):
    return sha256(canonical(value)).hexdigest()


def capsule(records, roots, task, *, acknowledged=None, max_bytes=24000):
    """Lossless required closure; references only when receiver explicitly has bytes."""
    if not isinstance(records, dict) or not 1 <= len(records) <= 2048:
        raise ValueError('Invalid registry')
    if not isinstance(task, str) or not task.strip() or not isinstance(roots, list) or not roots:
        raise ValueError('Declare task and complete roots')
    if type(max_bytes) is not int or not 1 <= max_bytes <= 2_000_000:
        raise ValueError('Invalid byte budget')
    acknowledged = {} if acknowledged is None else acknowledged
    if not isinstance(acknowledged, dict): raise ValueError('Invalid receiver acknowledgement')
    chosen = {}; visiting = set()
    def visit(key):
        if not isinstance(key, str) or key in visiting or key not in records:
            raise ValueError('Missing or cyclic dependency: '+str(key))
        if key in chosen: return
        row = records[key]
        if not isinstance(row, dict) or set(row) != {'data','requires'} or not isinstance(row['requires'], list):
            raise ValueError('Invalid context record')
        visiting.add(key)
        for dep in row['requires']: visit(dep)
        visiting.remove(key); chosen[key] = row
    for root in roots: visit(root)
    hashes = {key:digest(row) for key,row in chosen.items()}
    refs = {key:h for key,h in hashes.items() if acknowledged.get(key)==h}
    body = {'version':'atelier.revision-capsule/1','task':task,'roots':roots,
            'records':{key:row for key,row in chosen.items() if key not in refs},'references':refs}
    size = len(canonical(body))
    if size > max_bytes: raise ValueError('Required context exceeds budget; split task, never truncate')
    full = {**body,'records':records,'references':{}}
    return {'packet':body,'packet_sha256':digest(body),'required_hashes':hashes,
            'packet_bytes':size,'full_registry_bytes':len(canonical(full)),
            'reference_count':len(refs),'scope':'Serialized bytes only; acknowledgements require actual receiver-held records, not session guesses.'}


def reconstruct(packet, receiver):
    """Fail closed if a receiver cannot resolve exact acknowledged dependencies."""
    if packet['version']!='atelier.revision-capsule/1': raise ValueError('Unknown capsule')
    rows=deepcopy(packet['records'])
    for key,h in packet['references'].items():
        if key in rows or key not in receiver or digest(receiver[key])!=h:
            raise ValueError('Receiver lacks exact record: '+key)
        rows[key]=deepcopy(receiver[key])
    return capsule(rows,packet['roots'],packet['task'],max_bytes=2_000_000)['packet']['records']


def path_parts(path):
    if not isinstance(path,list) or not 1<=len(path)<=12 or any(type(p) not in (str,int) or (type(p) is int and p<0) or (type(p) is str and not p) for p in path):
        raise ValueError('Use explicit JSON path segments')
    return tuple(path)


def get_at(data,path):
    for p in path:
        if type(p) is int and isinstance(data,list) and p<len(data): data=data[p]
        elif type(p) is str and isinstance(data,dict) and p in data: data=data[p]
        else: raise ValueError('Missing path: '+repr(path))
    return data


def apply_patch(source, expected, edits, allow_paths):
    """Replace only existing, explicitly approved leaves; never edit the input."""
    if digest(source)!=expected: raise ValueError('Stale source revision')
    if not isinstance(edits,list) or not 1<=len(edits)<=32 or not isinstance(allow_paths,list) or not 1<=len(allow_paths)<=256:
        raise ValueError('Explicit edit/allowlist budget required')
    allowed={path_parts(p) for p in allow_paths}; seen=set(); result=deepcopy(source)
    protected={'id','locks','seed','asset_versions','source','sha256','license','revision','file','asset_recipe','characters','blocking'}
    locked=set(source.get('locks',[])) if isinstance(source,dict) else set()
    if isinstance(source,dict) and isinstance(source.get('world'),dict): locked |= set(source['world'].get('locks',[]))
    changes=[]
    for e in edits:
        if not isinstance(e,dict) or set(e)!={'path','before','after'}: raise ValueError('Invalid edit')
        p=path_parts(e['path'])
        if p not in allowed or p in seen or any(x in protected for x in p if isinstance(x,str)) or p[0] in locked or (len(p)>1 and p[0]=='world' and p[1] in locked):
            raise ValueError('Unapproved, protected or duplicate path: '+repr(p))
        if any(p[:len(q)]==q or q[:len(p)]==p for q in seen): raise ValueError('Overlapping edits')
        old=get_at(source,p); new=e['after']
        # Restrict to scalar leaves. Arrays can be edited by explicitly naming indices.
        if isinstance(old,(dict,list)) or isinstance(new,(dict,list)) or type(old) is not type(new) or canonical(old)!=canonical(e['before']) or canonical(old)==canonical(new):
            raise ValueError('Require exact current value and changed scalar of same type')
        parent=get_at(result,p[:-1]); parent[p[-1]]=deepcopy(new); seen.add(p)
        changes.append({'path':list(p),'before':old,'after':new})
    return {'draft':result,'source_sha256':expected,'draft_sha256':digest(result),'changes':changes,
            'state':'draft_requires_normal_validation_and_review','delivery_approved':False}


def revision_gate(history, *, max_attempts=3, usage_ceiling=None, observed_usage=None):
    """Advisory stop gate; never infer provider quota or reset timing."""
    if not isinstance(history,list) or type(max_attempts) is not int or not 1<=max_attempts<=20: raise ValueError('Invalid attempt budget')
    failures=set(); seen=set(); reasons=[]
    for row in history:
        if not isinstance(row,dict) or set(row)!={'draft_sha256','outcome','blocker'} or not isinstance(row['draft_sha256'],str) or not re.fullmatch('[a-f0-9]{64}',row['draft_sha256']) or row['outcome'] not in ('failed','needs_revision','accepted') or not isinstance(row['blocker'],str):
            raise ValueError('Invalid attempt record')
        if row['draft_sha256'] in seen: reasons.append('duplicate_candidate')
        seen.add(row['draft_sha256'])
        if row['outcome']=='failed':
            if not row['blocker'].strip(): raise ValueError('Failure needs blocker identity')
            if row['blocker'] in failures: reasons.append('repeated_blocker')
            failures.add(row['blocker'])
    if len(history)>=max_attempts: reasons.append('attempt_budget')
    if any(r['outcome']=='accepted' for r in history): reasons.append('accepted_stop')
    if (usage_ceiling is None)!=(observed_usage is None): raise ValueError('Usage observations must be paired')
    if usage_ceiling is not None:
        if any(type(x) not in (float,int) or not 0<=x<=100 for x in (usage_ceiling,observed_usage)): raise ValueError('Invalid reported usage percentage')
        if observed_usage>=usage_ceiling: reasons.append('reported_usage_ceiling')
    return {'continue':not reasons,'reasons':sorted(set(reasons)),'attempts':len(history),'remaining_attempts':max(0,max_attempts-len(history)),
            'observed_usage_percent':observed_usage,'scope':'Operator-reported usage, advisory gate, not provider quota API.'}


def image_delta(before, after):
    """Exact local RGB/RGBA difference; diagnostic, never artistic approval."""
    from PIL import Image, ImageChops
    with Image.open(before) as a, Image.open(after) as b:
        if a.size!=b.size or a.mode!=b.mode or a.mode not in ('RGB','RGBA') or a.width*a.height>20_000_000:
            raise ValueError('Compare same bounded RGB/RGBA raster')
        a.load(); b.load(); diff=ImageChops.difference(a,b)
        channels=diff.split(); mask=channels[0]
        for channel in channels[1:]: mask=ImageChops.lighter(mask,channel)
        changed=a.width*a.height-mask.histogram()[0]
        return {'size':list(a.size),'mode':a.mode,'changed_pixels':changed,'changed_fraction':changed/(a.width*a.height),
                'bbox':mask.getbbox(),'before_pixel_sha256':sha256(a.tobytes()).hexdigest(),'after_pixel_sha256':sha256(b.tobytes()).hexdigest(),
                'scope':'Pixel changes only; inspect actual images for artistic quality.'}
