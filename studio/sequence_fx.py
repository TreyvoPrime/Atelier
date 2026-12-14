"""Deterministic, shot-bounded decorative FX cue compiler; no Blender required."""
from math import cos, sin, pi, isfinite
from random import Random
import re

KINDS = {'ripple', 'halo', 'glimmers', 'ribbon', 'canopy'}


def number(x, lo, hi):
    if type(x) not in (int, float) or not isfinite(x) or not lo <= x <= hi:
        raise ValueError('Invalid FX numeric value')
    return float(x)


def vec(x, n, lo, hi):
    if not isinstance(x, (list, tuple)) or len(x) != n:
        raise ValueError('Invalid FX vector')
    return tuple(number(v, lo, hi) for v in x)


def compile_cues(recipe):
    if recipe.get('version') != 'atelier.sequence-fx/1':
        raise ValueError('Unknown FX recipe version')
    fps = recipe['fps']; end = recipe['end']
    if type(fps) is not int or fps not in (24, 30) or type(end) is not int or not 1 <= end <= 7200:
        raise ValueError('Invalid FX timeline')
    shots = {}; cursor = 1
    for s in recipe['shots']:
        name, a, b = s['id'], s['start'], s['end']
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', name) or name in shots or type(a) is not int or type(b) is not int or a != cursor or not a <= b <= end:
            raise ValueError('Shots must cover timeline exactly')
        if not isinstance(s.get('world'), str) or not s['world'].strip():
            raise ValueError('Declare each shot world')
        shots[name] = s; cursor = b + 1
    if cursor != end + 1:
        raise ValueError('Incomplete shot coverage')
    cues = recipe['cues']
    if not isinstance(cues, list) or len(cues) > 64:
        raise ValueError('FX cue budget exceeded')
    ids = set(); objects = []; total = 0
    for c in cues:
        name = c['id']; shot = shots.get(c['shot']); a, b = c['start'], c['end']; kind = c['kind']
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', name) or name in ids or kind not in KINDS:
            raise ValueError('Invalid FX identity or kind')
        ids.add(name)
        if shot is None or type(a) is not int or type(b) is not int or not shot['start'] <= a < b <= shot['end'] or not 6 <= b-a <= fps*12:
            raise ValueError('Cue must remain in one shot and last 6 frames to 12 seconds')
        center = vec(c['center'], 3, -10000, 10000)
        color = vec(c['color'], 3, 0, 1)
        radius = number(c.get('radius', 1), .05, 20)
        width = number(c.get('width', .04), .005, .25)
        strength = number(c.get('strength', 1), .1, 3)
        count = c.get('count', 1); seed = c.get('seed', 1)
        if type(count) is not int or not 1 <= count <= (24 if kind == 'glimmers' else 3) or type(seed) is not int:
            raise ValueError('Invalid FX count or seed')
        total += count * (b-a+3)
        if len(objects)+count > 160 or total > 24000:
            raise ValueError('FX object/key budget exceeded')
        rng = Random(seed)
        for i in range(count):
            angle = rng.uniform(0, 2*pi); phase = rng.uniform(.4, 1.)
            frames = []
            for f in range(a, b+1):
                t = (f-a)/(b-a); envelope = max(.001, sin(pi*t)**2)
                if kind == 'glimmers':
                    pos = (center[0]+radius*phase*cos(angle+t*.4), center[1]+radius*phase*sin(angle+t*.4), center[2]+radius*t*.6)
                    scale = (width*envelope,)*3
                else:
                    pos = (center[0], center[1], center[2]+(i*.04 if kind != 'ripple' else 0))
                    r = radius*(.25+.75*t)*(1-.12*i) if kind == 'ripple' else radius*(.85+.15*envelope)*(1-.12*i)
                    scale = (r, r, max(.001, r*envelope))
                    if kind in ('ribbon', 'canopy'): scale = (r, r, r)
                frames.append({'frame': f, 'position': pos, 'scale': scale})
            objects.append({'id': name+'-'+str(i), 'kind': kind, 'world': shot['world'], 'shot': c['shot'],
                            'start': a, 'end': b, 'color': color, 'strength': strength,
                            'width_ratio': min(.25, width/radius), 'frames': frames})
    return {'fps': fps, 'end': end, 'objects': objects, 'keys_budget_used': total,
            'worlds': sorted({s['world'] for s in shots.values()}), 'paid_api_calls': 0,
            'status': 'review_only'}
