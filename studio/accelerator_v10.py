"""Frugal production directives and exact local result reuse. No provider calls."""
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re

VERSION = 'atelier.frugal/1'
LIMITS = {'camera.lens': (12, 200), 'camera.aperture': (.1, 128),
          'camera.shift': (-10, 10), 'camera.shift_y': (-10, 10),
          'light.energy': (0, 100000), 'material.roughness': (0, 1),
          'light.radius': (0, 100), 'light.sun_angle': (0, 3.141592653589793),
          'material.metallic': (0, 1), 'material.specular': (0, 1)}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf8')


def digest(value):
    return sha256(canonical(value)).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as f:
        return __import__('hashlib').file_digest(f, 'sha256').hexdigest()


def compile_directive(plan, directive):
    required = {'version', 'objective', 'expected_plan', 'quality', 'asset_regeneration', 'operations', 'max_panels', 'max_frames'}
    if not isinstance(directive, dict) or set(directive) != required or directive['version'] != VERSION:
        raise ValueError('Invalid Frugal directive')
    if directive['quality'] != 'preserve' or directive['asset_regeneration'] is not False:
        raise ValueError('Quality preservation and no regeneration required')
    if not isinstance(directive['objective'], str) or not 1 <= len(directive['objective'].strip()) <= 500:
        raise ValueError('Declare a concise objective')
    if digest(plan) != directive['expected_plan']:
        raise ValueError('Stale plan revision')
    fps = plan['fps']; shots = plan['shots']
    if type(fps) is not int or fps not in (12,24,30) or not isinstance(shots,list) or not 1 <= len(shots) <= 80:
        raise ValueError('Unsupported timeline')
    ids = {}; frames = 0
    for i,s in enumerate(shots):
        k=s['id']; count=round(s['seconds']*fps)
        if not isinstance(k,str) or not re.fullmatch(r'[A-Za-z0-9-]+',k) or k in ids or count<1:
            raise ValueError('Invalid shot ID or duration')
        ids[k]=i; frames+=count
    for key,n,maximum in [('max_panels',len(shots),80),('max_frames',frames,7200)]:
        if type(directive[key]) is not int or not n<=directive[key]<=maximum:
            raise ValueError('Review budget exceeded: '+key)
    ops=directive['operations']
    if not isinstance(ops,list) or not 1<=len(ops)<=32:
        raise ValueError('Declare 1..32 operations')
    draft=deepcopy(plan); seen=set(); static=[]; unresolved=[]; changed=set()
    for op in ops:
        if not isinstance(op,dict) or set(op)!={'op','target','before','after'}:
            raise ValueError('Invalid operation shape')
        kind,target=op['op'],op['target']
        if not isinstance(kind,str) or not isinstance(target,str) or not 1<=len(target)<=200:
            raise ValueError('Invalid operation or target')
        if kind not in LIMITS:
            unresolved.append({'op':kind,'target':target,'reason':'No qualified local adapter'})
            continue
        key=(kind,target)
        if key in seen: raise ValueError('Duplicate property edit')
        seen.add(key); lo,hi=LIMITS[kind]
        before,after=op['before'],op['after']
        if any(type(v) not in (int,float) or not isfinite(v) or not lo<=v<=hi for v in (before,after)) or before==after:
            raise ValueError('Invalid or unchanged property value')
        if kind.startswith('camera.'):
            field=kind.split('.')[1]
            if target not in ids: raise ValueError('Unknown shot')
            shot=draft['shots'][ids[target]]
            if field not in shot or canonical(shot[field])!=canonical(before) or type(shot[field]) is not type(after):
                raise ValueError('Stale, missing or incompatible camera field')
            if field=='lens' and shot.get('projection','PERSP')!='PERSP': raise ValueError('Perspective camera required')
            shot[field]=after; changed.add(target)
        else: static.append(deepcopy(op))
    # Do not partially execute unsupported directives.
    if unresolved:
        return {'route':'operator_required','unresolved':unresolved,'native_operations':0,'paid_api_calls':0,'delivery_approved':False}
    if static:
        history=draft.setdefault('frugal_native_revisions',[])
        if not isinstance(history,list) or len(history)>=64: raise ValueError('Native revision history budget exhausted')
        history.append({'parent':digest(plan),'operations':static})
        changed=set(ids) # light/material changes may affect all shots
    return {'route':'native_candidate','draft':draft,'draft_sha256':digest(draft),'operations':deepcopy(ops),
            'affected_shots':sorted(changed),'review_panels':len(shots),'timeline_frames':frames,
            'native_asset_rebuilds_requested':0,'paid_api_calls':0,'delivery_approved':False}


def artifact_manifest(folder):
    """Hash every regular output file, including sidecars; no symlinks or subdirs."""
    folder=Path(folder)
    files={}
    for p in sorted(folder.iterdir()):
        if p.name=='frugal-receipt.json': continue
        if p.is_symlink() or not p.is_file(): raise ValueError('Unexpected candidate artifact: '+p.name)
        files[p.name]=file_hash(p)
    if not files: raise ValueError('Empty candidate')
    return files


def verified_reuse(folder, identity):
    folder=Path(folder); receipt=folder/'frugal-receipt.json'
    if folder.is_symlink() or receipt.is_symlink() or not receipt.is_file():
        raise ValueError('Incomplete or invalid prior candidate; no automatic retry')
    row=json.loads(receipt.read_text(encoding='utf8'))
    if row.get('identity')!=identity or row.get('key')!=digest(identity) or row.get('state')!='artist_review_required' or row.get('delivery_approved') is not False:
        raise ValueError('Prior result does not match exact approved request')
    if row.get('files')!=artifact_manifest(folder): raise ValueError('Candidate artifact integrity mismatch')
    return {'state':'artist_review_required','route':'verified_reuse','key':row['key'],'candidate':str(folder),
            'new_native_runs':0,'paid_api_calls':0,'delivery_approved':False}


def summarize(compiled, blockers, seconds, candidate):
    if not isinstance(blockers,list) or any(not isinstance(x,str) for x in blockers) or type(seconds) not in (int,float) or not isfinite(seconds) or seconds<0:
        raise ValueError('Invalid result metrics')
    return {'state':'technical_review_blocked' if blockers else 'artist_review_required', 'route':'native_candidate',
            'candidate':str(candidate),'affected_shots':compiled['affected_shots'],'review_panels':compiled['review_panels'],
            'operations':len(compiled['operations']),'blockers':sorted(set(blockers)), 'wall_seconds':seconds,
            'new_native_runs':1,'native_asset_rebuilds_requested':0,'paid_api_calls':0,'delivery_approved':False}
