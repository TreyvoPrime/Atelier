"""Opt-in, deterministic production planning and evidence. No Blender import."""
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8') as out:
        json.dump(value, out, indent=2, sort_keys=True, allow_nan=False)


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', value):
        raise ValueError('Invalid identifier: ' + str(value))
    return value


def vec(value):
    v = np.asarray(value, dtype=float)
    if v.shape != (3,) or not np.isfinite(v).all():
        raise ValueError('Expected finite XYZ coordinates')
    return v


def unit(v):
    n = np.linalg.norm(v)
    if n < 1e-8:
        raise ValueError('Degenerate direction')
    return v / n


def segment_hits(a, b, box):
    """Conservative segment/AABB intersection, not mesh raycasting."""
    a, b = vec(a), vec(b)
    lo, hi = (vec(p) for p in box)
    if np.any(lo > hi):
        raise ValueError('Invalid obstacle bounds')
    t0, t1 = 0., 1.
    for i, d in enumerate(b-a):
        if abs(d) < 1e-10:
            if not lo[i] <= a[i] <= hi[i]:
                return False
        else:
            u, v = sorted(((lo[i]-a[i])/d, (hi[i]-a[i])/d))
            t0, t1 = max(t0, u), min(t1, v)
            if t0 > t1:
                return False
    return True


PROFILES = {'wide': (.46, (24, 35)), 'medium': (.68, (35, 50)),
            'close': (.84, (50, 85)), 'detail': (.80, (85, 100))}


def camera_candidates(bounds, *, scale='medium', aspect=16/9, obstacles=(), axis=None):
    """Fit supplied subject bounds; score framing and conservative visibility.

    Bounds describe the intended crop, e.g. head bounds for a close-up.
    Axis is an optional pair of world points defining the dialogue line.
    All cameras are proposals; score is not aesthetic quality.
    """
    lo, hi = (vec(v) for v in bounds)
    if np.any(hi <= lo) or not math.isfinite(aspect) or aspect <= 0:
        raise ValueError('Invalid subject bounds/aspect')
    fill, lenses = PROFILES[scale]
    obstacles = list(obstacles)
    center = (lo+hi)/2
    corners = np.array([[x,y,z] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])])
    rows = []
    for lens in lenses:
        for angle in (-35, 0, 35):
            for height in (.05, .22):
                yaw = math.radians(angle)
                direction = unit(np.array([math.sin(yaw), -math.cos(yaw), height]))
                distance = max((hi[2]-lo[2])*lens*aspect/36/fill,
                               (hi[0]-lo[0])*lens/36/fill) + np.linalg.norm(hi-lo)/2
                pos = center + direction*distance
                forward = unit(center-pos)
                right = unit(np.cross(forward, [0,0,1]))
                up = np.cross(right, forward)
                aim = center - right*distance*36/lens/6
                forward = unit(aim-pos)
                right = unit(np.cross(forward,[0,0,1]))
                up = np.cross(right, forward)
                rel = corners-pos
                depth = rel@forward
                if np.min(depth) <= .01:
                    continue
                uv = np.column_stack((.5+(rel@right)/depth*lens/36,
                                      .5+(rel@up)/depth*lens*aspect/36))
                x0,y0 = uv.min(axis=0)
                x1,y1 = uv.max(axis=0)
                cropped = bool(x0<.02 or y0<.02 or x1>.98 or y1>.98)
                blocked = sum(any(segment_hits(pos,p,box) for box in obstacles) for p in [center,*corners])/9
                side = 0
                if axis is not None:
                    a,b = (vec(p) for p in axis)
                    s = (b[0]-a[0])*(pos[1]-a[1])-(b[1]-a[1])*(pos[0]-a[0])
                    side = int(np.sign(s))
                score = 1-abs((y1-y0)-fill)-2*blocked-(1 if cropped else 0)-abs((x0+x1)/2-2/3)*.5
                rows.append({'id':f'{lens}-{angle}-{height}', 'position':pos.tolist(), 'target':aim.tolist(),
                             'lens_mm':lens, 'sensor_width_mm':36, 'focus_m':float(np.linalg.norm(center-pos)),
                             'frame_bounds':[float(v) for v in (x0,y0,x1,y1)],
                             'occlusion_fraction':blocked, 'cropped':cropped, 'axis_side':side,
                             'score':float(score), 'features':[lens/100, angle/45, height, float(y1-y0), blocked]})
    return sorted(rows,key=lambda r:(-r['score'],r['id']))


def visual_metrics(image, mask=None):
    """Bounded RGB preview metrics; no semantic or depth inference."""
    with Image.open(image) as im:
        rgb = np.asarray(im.convert('RGB').resize((256,144)), dtype=float)/255
    luma = rgb@np.array([.2126,.7152,.0722])
    selected = luma
    if mask is not None:
        with Image.open(mask) as m:
            selection = np.asarray(m.convert('L').resize((256,144),Image.Resampling.NEAREST))>127
        if not selection.any():
            raise ValueError('Empty subject mask')
        selected = luma[selection]
    h = np.histogram(luma,bins=16,range=(0,1))[0]/luma.size
    return {'mean_luma':float(luma.mean()), 'contrast':float(luma.std()),
            'shadow_fraction':float((luma<.02).mean()), 'highlight_fraction':float((luma>.98).mean()),
            'subject_luma':float(selected.mean()), 'edge_density':float((abs(np.diff(luma,axis=1))>.08).mean()),
            'mean_rgb':rgb.mean(axis=(0,1)).tolist(), 'histogram':h.tolist()}


def compare_visual(a,b):
    """Matched frame comparisons only; flag measurable changes, not beauty."""
    return {'luma_delta':b['mean_luma']-a['mean_luma'],
            'histogram_distance':sum(abs(x-y) for x,y in zip(a['histogram'],b['histogram']))/2,
            'rgb_distance':math.dist(a['mean_rgb'],b['mean_rgb']),
            'shadow_delta':b['shadow_fraction']-a['shadow_fraction'],
            'highlight_delta':b['highlight_fraction']-a['highlight_fraction']}


def frame_sequence(paths, cuts=()):
    previous = None
    results = []
    for i,path in enumerate(paths,1):
        with Image.open(path) as im:
            sample = np.asarray(im.convert('RGB').resize((96,54)),dtype=float)/255
        if previous is not None and i not in cuts:
            delta = float(np.abs(sample-previous).mean())
            results.append({'frame':i,'difference':delta,'near_repeat':delta<.0001})
        previous = sample
    return results


def compile_production(spec):
    """Compile director-authored structured screenplay; never infer missing plot."""
    if spec.get('version') != 'atelier.ascension/1' or spec.get('fps') != 24:
        raise ValueError('Expected ascension/1 at 24 fps')
    identifier(spec['id'])
    assets = spec['assets']
    if not isinstance(assets,dict):
        raise ValueError('Expected asset dictionary')
    for k,v in assets.items():
        identifier(k)
        if not isinstance(v,dict) or v['kind'] not in ('character','location','prop','effect','audio'):
            raise ValueError('Unknown asset kind')
    scenes, jobs, cues, blockers = [], {}, [], []
    def task(key,deps,payload):
        if key in jobs:
            raise ValueError('Duplicate task '+key)
        jobs[key] = {'deps':list(deps),'payload':payload}
    cursor = 1
    seen = set()
    camera_plans = {}
    performance_scores = {}
    profile = spec.get('art_profile')
    if profile is not None and (not isinstance(profile,dict) or not profile.get('id')):
        raise ValueError('Expected explicit art profile identity')
    for scene in spec['scenes']:
        sid = identifier(scene['id'])
        loc = scene['location']
        if loc not in assets or assets[loc]['kind']!='location' or not scene['shots']:
            raise ValueError('Unknown location or empty scene')
        if sid in seen:
            raise ValueError('Duplicate scene')
        seen.add(sid)
        shots = []
        for shot in scene['shots']:
            key = sid+'--'+identifier(shot['id'])
            n = shot['frames']
            if type(n) is not int or not 1<=n<=1440 or not isinstance(shot['intent'],str) or not shot['intent'].strip():
                raise ValueError('Invalid shot duration or intent')
            required = sorted(set([loc,*shot['assets']]))
            if any(a not in assets for a in required):
                raise ValueError('Unresolved shot asset')
            for asset in required:
                ak = 'asset:'+asset
                if ak not in jobs:
                    task(ak,[],assets[asset])
                    if assets[asset].get('status')!='approved' or not assets[asset].get('revision'):
                        blockers.append(ak)
            local_audio = []
            for line in shot.get('dialogue',[]):
                speaker, start, end = line['speaker'],line['start'],line['end']
                if speaker not in required or assets[speaker]['kind']!='character' or type(start) is not int or type(end) is not int or not 1<=start<=end<=n or not line['text'].strip():
                    raise ValueError('Invalid dialogue timing or speaker')
                if any(x['speaker']==speaker and x['start']<=end and start<=x['end'] for x in local_audio):
                    raise ValueError('Overlapping dialogue for speaker')
                local_audio.append(line)
                cues.append({**line,'shot':key,'global_start':cursor+start-1,'global_end':cursor+end-1})
            if 'camera' in shot:
                camera_plans[key]=camera_candidates(**shot['camera'])
                if not any(not c['cropped'] and c['occlusion_fraction']==0 for c in camera_plans[key]):
                    blockers.append(key+':camera')
            if 'score' in shot:
                from director.score import compile_score
                score=shot['score']
                if score['recipe']['frames']!=n or score['recipe']['fps']!=24:
                    raise ValueError('Performance score does not match shot timeline')
                performance_scores[key]=compile_score(score['recipe'],score['bindings']).fingerprint
            deps=['asset:'+a for a in required]
            for stage in ('world','character','animation','lighting','camera','effects','audio'):
                k=key+':'+stage
                task(k,deps,{'stage':stage,'shot':shot,'location':loc,'art_profile':profile})
                deps=[k]
            task(key+':preview',deps,{'stage':'preview','frames':n})
            task(key+':review',[key+':preview'],{'stage':'creator_review','manual':True})
            task(key+':final',[key+':review'],{'stage':'final','frames':n})
            shots.append({'id':key,'start':cursor,'end':cursor+n-1,'intent':shot['intent'],'assets':required})
            cursor+=n
        scenes.append({'id':sid,'location':loc,'shots':shots})
    if not scenes:
        raise ValueError('Empty production')
    task('assemble',[s['id']+':final' for scene in scenes for s in scene['shots']],{'stage':'assemble'})
    hashes={}
    for k,j in jobs.items():
        hashes[k]=digest([j['payload'],[hashes[d] for d in j['deps']]])
        j['key']=hashes[k]
    return {'version':spec['version'],'id':spec['id'],'source_hash':digest(spec),'fps':24,
            'frames':cursor-1,'scenes':scenes,'audio_cues':cues,'jobs':jobs,'blockers':blockers,
            'camera_plans':camera_plans,'performance_scores':performance_scores,
            'art_profile_hash':digest(profile) if profile is not None else None,
            'audio_plan':audio_cues(cues,cursor-1,silence=spec.get('silence',[]))}


def ready_jobs(plan, evidence):
    """Only matching reviewed receipts satisfy dependencies; no execution."""
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def complete(k):
        r=evidence.get(k,{})
        return (k not in plan['blockers'] and r.get('key')==plan['jobs'][k]['key']
                and r.get('status')=='approved' and bool(r.get('evidence'))
                and all(complete(d) for d in plan['jobs'][k]['deps']))
    return [k for k,j in plan['jobs'].items() if k not in plan['blockers'] and not complete(k)
            and all(complete(d) for d in j['deps'])]


def remember(root, record):
    """Immutable content-addressed records; approvals never overwrite trials."""
    root=Path(root)
    identifier(record['production']); identifier(record['category'])
    if record['status'] not in ('experimental','technical','reviewed','approved','rejected'):
        raise ValueError('Invalid knowledge status')
    if not record.get('provenance') or not record.get('evidence') or not record.get('operator'):
        raise ValueError('Require provenance, operator and evidence')
    key=digest(record)
    root.mkdir(parents=True,exist_ok=True)
    p=root/(key+'.json')
    if p.exists():
        if digest(read(p))!=key:
            raise ValueError('Corrupt memory record')
    else:
        write_new(p,record)
    return key


def recall(root, production, category, status='approved'):
    out=[]
    for p in sorted(Path(root).glob('*.json')):
        r=read(p)
        if digest(r)!=p.stem:
            raise ValueError('Corrupt memory record')
        if (r['production'],r['category'],r['status'])==(production,category,status):
            out.append({'key':p.stem,'record':r})
    return out


def fit_preferences(groups, labels):
    """Pairwise regularized ranking; training only, no synthetic labels."""
    if any(g['split'] not in ('train','holdout') for g in groups.values()):
        raise ValueError('Invalid Academy split')
    rows=[]; seen=set(); used=set()
    for r in labels:
        group=groups[r['group']]
        if group['split']!='train':
            continue
        a,b=r['winner'],r['loser']
        key=(r['group'],*sorted((a,b)))
        if a==b or key in seen:
            raise ValueError('Repeated or invalid preference')
        x=np.asarray(group['candidates'][a])-np.asarray(group['candidates'][b])
        if x.ndim!=1 or not np.isfinite(x).all():
            raise ValueError('Invalid candidate features')
        rows.append(x); seen.add(key); used.add(r['group'])
    if len(rows)<5 or len(used)<2:
        raise ValueError('Require five real comparisons across two training groups')
    x=np.stack(rows); w=np.zeros(x.shape[1])
    for _ in range(400):
        w+=.08*((x.T@(1/(1+np.exp(np.clip(x@w,-50,50)))))/len(x)-.05*w)
    return {'weights':w.tolist(),'catalog_hash':digest(groups),'training_labels':len(rows)}


def freeze_predictions(groups, model):
    if model['catalog_hash']!=digest(groups):
        raise ValueError('Catalog changed')
    w=np.asarray(model['weights'])
    return {'catalog_hash':digest(groups),'model_hash':digest(model),'scores':{
        k:{name:float(np.asarray(x)@w) for name,x in g['candidates'].items()}
        for k,g in groups.items() if g['split']=='holdout'}}


def world_state(schedule, frame, *, fps=24, wind=(.3,0,0), seed=0):
    """Absolute-time seeded background schedules; never reset at a cut."""
    if type(frame) is not int or frame<1 or fps<=0:
        raise ValueError('Invalid world time')
    result={}
    for actor,entries in sorted(schedule.items()):
        identifier(actor)
        previous=0
        for e in entries:
            a,b=e['start'],e['end']
            if type(a) is not int or type(b) is not int or not previous<a<=b or not e['activity']:
                raise ValueError('Overlapping or invalid world activity')
            previous=b
            if a<=frame<=b:
                result[actor]={'activity':e['activity'],'phase':(frame-a)/max(1,b-a)}
    phase=int(digest([seed,'wind'])[:8],16)/2**32*2*math.pi
    gust=1+.15*math.sin(phase+(frame-1)/fps*.8)
    return {'frame':frame,'actors':result,'wind':(vec(wind)*gust).tolist()}


def rig_qualification(inventory, required):
    """Explicit semantic bone/morph qualification; not mesh quality approval."""
    bones=set(inventory['bones']); morphs=set(inventory.get('morphs',[]))
    mapping=required.get('bones',{}); faces=required.get('morphs',{})
    missing=[k for k,v in mapping.items() if v not in bones]
    missing+=['face:'+k for k,v in faces.items() if v not in morphs]
    duplicate=len(set(mapping.values()))!=len(mapping)
    return {'missing':sorted(missing),'duplicate_bone_bindings':duplicate,
            'ready_for_binding_review':not missing and not duplicate}


def effect_envelope(start,end,attack,release):
    """Bounded smooth effect intensity, usable for existing effect emitters."""
    if any(type(v) is not int for v in (start,end,attack,release)) or not 1<=start<end or min(attack,release)<1 or attack+release>end-start:
        raise ValueError('Invalid effect envelope')
    def smooth(x):
        x=max(0,min(1,x)); return x*x*(3-2*x)
    return [{'frame':f,'intensity':min(smooth((f-start)/attack),smooth((end-f)/release))}
            for f in range(start,end+1)]


def audio_cues(lines, frames, *, fps=24, sample_rate=48000, silence=(), duck_db=-9):
    """Exact frame/sample windows; authored timing, not speech alignment."""
    if type(frames) is not int or frames<1 or type(sample_rate) is not int or sample_rate<1 or fps!=24 or not math.isfinite(duck_db) or not -40<=duck_db<=0:
        raise ValueError('Invalid audio timebase')
    windows=[]
    for line in lines:
        a,b=line['global_start'],line['global_end']
        if not 1<=a<=b<=frames:
            raise ValueError('Dialogue outside timeline')
        if any(not 1<=s<=t<=frames or a<=t and s<=b for s,t in silence):
            raise ValueError('Invalid silence or speech overlaps silence')
        windows.append({'start_sample':round((a-1)*sample_rate/fps),
                        'end_sample_exclusive':round(b*sample_rate/fps),'gain_db':duck_db})
    if any(type(s) is not int or type(t) is not int or not 1<=s<=t<=frames for s,t in silence):
        raise ValueError('Silence outside timeline')
    return {'sample_rate':sample_rate,'samples':round(frames*sample_rate/fps),
            'duck_windows':windows,'silence_windows':[[round((s-1)*sample_rate/fps),round(t*sample_rate/fps)] for s,t in silence]}


def render_budget(plan, *, seconds_per_frame, bytes_per_frame, free_bytes, reserve_bytes=2**30):
    """Explicit measured rates, no assumed GPU or speed improvement."""
    if not all(math.isfinite(v) and v>=0 for v in (seconds_per_frame,bytes_per_frame,free_bytes,reserve_bytes)):
        raise ValueError('Invalid measured resource rates')
    n=plan['frames']; size=math.ceil(n*bytes_per_frame)
    return {'frames':n,'estimated_seconds':n*seconds_per_frame,'estimated_bytes':size,
            'disk_ok':size+reserve_bytes<=free_bytes,'excludes':'intermediate files, retries, audio and encoder overhead'}
