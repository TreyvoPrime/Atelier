"""Local, deterministic portrait episode staging and caption contracts."""
from hashlib import sha256
from math import hypot, isfinite
from pathlib import Path
import json
import re
import textwrap


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as f:
        return __import__('hashlib').file_digest(f, 'sha256').hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', value):
        raise ValueError('Invalid ID')
    return value


def number(value, lo, hi):
    if type(value) not in (float, int) or not isfinite(value) or not lo <= value <= hi:
        raise ValueError('Invalid numeric value')
    return float(value)


def position(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError('Expected authored XYZ location')
    return [number(x, -100000, 100000) for x in value]


def timeline(spec):
    if spec.get('fps') != 30 or type(spec.get('fps')) is not int:
        raise ValueError('RC requires 30 fps')
    cursor=1; shots={}
    for shot in spec['shots']:
        key=identifier(shot['id']); world=identifier(shot['world']); count=shot['frames']
        if key in shots or type(count) is not int or not 8 <= count <= 1800:
            raise ValueError('Invalid shot duration/ID')
        shots[key]={'start':cursor,'end':cursor+count-1,'world':world}
        cursor+=count
    if not shots or cursor>7201:
        raise ValueError('Invalid episode length')
    return shots


def compile_scene(spec, root):
    """Validate existing collection assets and bounded authored instances."""
    shots=timeline(spec); root=Path(root).resolve(strict=True)
    records={}; hashed={}
    for a in spec['library']:
        key=identifier(a['id'])
        if key in records or a['kind'] not in ('world','performance','crowd'):
            raise ValueError('Invalid library identity or kind')
        for field in ('collection','author','source','license','revision'):
            if not isinstance(a.get(field),str) or not a[field].strip():
                raise ValueError('Missing library provenance or binding')
        if a['kind'] in ('performance','crowd') and (not a.get('species') or not a.get('action')):
            raise ValueError('Declare the approved species and authored animation label')
        rel=Path(a['path']); path=(root/rel).resolve(strict=True)
        if rel.is_absolute() or not path.is_relative_to(root) or path.suffix.lower()!='.blend' or not path.is_file():
            raise ValueError('Use a pinned local blend collection library')
        if path not in hashed: hashed[path]=file_hash(path)
        if hashed[path]!=a['sha256']: raise ValueError('Library file changed: '+key)
        records[key]={**a,'path':str(path)}
    if not 1<=len(records)<=128: raise ValueError('Library budget exceeded')
    instances=[]; used=set(); worlds={s['world'] for s in shots.values()}; coverage={w:0 for w in worlds}
    for p in spec['instances']:
        key=identifier(p['id']); asset=records[p['asset']]; world=p['world']
        if key in used or world not in worlds: raise ValueError('Duplicate instance or unknown world')
        used.add(key)
        selected=p.get('shots',[n for n,s in shots.items() if s['world']==world])
        if not selected or len(set(selected))!=len(selected) or any(n not in shots or shots[n]['world']!=world for n in selected):
            raise ValueError('Instance visibility must match its world and shots')
        if asset['kind']=='world':
            expected={n for n,s in shots.items() if s['world']==world}
            if set(selected)!=expected: raise ValueError('World must cover every matching shot')
            coverage[world]+=1
        pos=position(p['position']); scale=number(p.get('scale',1),.01,1000)
        radius=number(p.get('footprint_radius',0),0,10000)
        if asset['kind']=='crowd' and radius<=0: raise ValueError('Crowd requires authored clearance radius')
        if asset['kind']=='crowd':
            for other in instances:
                if other['kind']=='crowd' and other['world']==world and set(selected)&set(other['shots']):
                    if hypot(pos[0]-other['position'][0],pos[1]-other['position'][1]) < radius+other['radius']:
                        raise ValueError('Crowd footprint overlap: '+key+' / '+other['id'])
        instances.append({'id':key,'asset':p['asset'],'kind':asset['kind'],'world':world,'shots':selected,
                          'position':pos,'scale':scale,'radius':radius,'yaw':number(p.get('yaw',0),-360,360)})
        if len(instances)>600: raise ValueError('Instance budget exceeded')
    if any(n!=1 for n in coverage.values()): raise ValueError('Each world needs exactly one reusable collection instance')
    return {'shots':shots,'frames':max(s['end'] for s in shots.values()),'library':records,'instances':instances,
            'unique_files':len(hashed),'unique_collections':len({(a['path'],a['collection']) for a in records.values()}),
            'crowd_instances':sum(p['kind']=='crowd' for p in instances),'paid_api_calls':0}


def visibility(shots, selected):
    """Boundary-only visibility keys; contiguous active shots stay active."""
    active=set(selected); keys=[]; old=None
    for name,shot in shots.items():
        hidden=name not in active
        if hidden!=old: keys.append((shot['start'],hidden)); old=hidden
    return keys


def timecode(frame, ass=False):
    # Frame offsets are zero-based and end exclusive. Round to nearest unit.
    units=round(frame*(100 if ass else 1000)/30); base=100 if ass else 1000
    sec,part=divmod(units,base); minute,sec=divmod(sec,60); hour,minute=divmod(minute,60)
    return f'{hour}:{minute:02}:{sec:02}.{part:02}' if ass else f'{hour:02}:{minute:02}:{sec:02},{part:03}'


def captions(spec, cues):
    shots=timeline(spec); rows=[]; ends={'dialogue':0,'intro':0}
    for cue in sorted(cues,key=lambda x:(x['start'],x['track'])):
        track=cue['track']; a,b=cue['start'],cue['end']; shot=shots[cue['shot']]
        if track not in ends or type(a) is not int or type(b) is not int or not shot['start']<=a<b<=shot['end']+1 or a<ends[track]:
            raise ValueError('Caption outside shot or overlaps same track')
        text=cue['text']
        if not isinstance(text,str) or not text.strip() or any(c in text for c in '\\{}<>\r\n'):
            raise ValueError('Expected plain caption text')
        lines=textwrap.wrap(text,width=36,break_long_words=False,break_on_hyphens=False)
        if len(lines)>2 or any(len(x)>36 for x in lines): raise ValueError('Split long caption into two-line cues')
        ends[track]=b; rows.append((track,a-1,b-1,lines))
    srt=[]; ass=[]
    for track,a,b,lines in rows:
        if track=='dialogue': srt.append(f'{len(srt)+1}\n{timecode(a)} --> {timecode(b)}\n'+ '\n'.join(lines)+'\n')
        ass.append(f'Dialogue: 0,{timecode(a,True)},{timecode(b,True)},{"Dialogue" if track=="dialogue" else "Intro"},,0,0,0,,'+r'\N'.join(lines))
    header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Dialogue,Arial,54,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,0,0,1,3,1,2,100,100,360,1
Style: Intro,Arial,48,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,0,0,1,3,1,8,100,100,240,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    return '\n'.join(srt),header+'\n'.join(ass)+'\n'


def canopy_geometry(width):
    """Decorative hemisphere lattice, not a simulation or collision surface."""
    from math import sin, cos, pi
    width=number(width,.00001,.25)
    verts=[]; faces=[]; segments=48
    def sphere(a,b): return (cos(a)*cos(b),cos(a)*sin(b),sin(a))
    def strip(curve):
        base=len(verts)
        for i in range(segments+1): verts.extend(curve(i/segments))
        for i in range(segments):
            j=base+2*i; faces.append((j,j+1,j+3,j+2))
    for latitude in (0,.18,.36,.58,.8):
        a=latitude*pi/2
        strip(lambda t,a=a:(sphere(a,2*pi*t),sphere(a+width,2*pi*t)))
    for i in range(8):
        b=2*pi*i/8
        strip(lambda t,b=b:(sphere(t*pi/2,b),sphere(t*pi/2,b+width)))
    return verts,faces
