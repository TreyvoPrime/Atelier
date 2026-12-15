"""Actors Guilde V1: deterministic, rig-independent cinematic performance curves."""
import argparse
import hashlib
import json
import math
import random
from pathlib import Path

VERSION = 'atelier.actors-guilde/1'
CHANNELS = ('mouthSmile', 'mouthFrown', 'browInnerUp', 'browDownL', 'browDownR',
            'eyeSquintL', 'eyeSquintR', 'eyeBlinkL', 'eyeBlinkR', 'jawOpen',
            'breath', 'head_nod', 'head_tilt')
# Small illustrative artistic defaults, not a physiological emotion model.
EMOTIONS = {
    'neutral': {}, 'warm': {'mouthSmile': .30, 'eyeSquintL': .12, 'eyeSquintR': .12},
    'grief': {'mouthFrown': .30, 'browInnerUp': .42, 'head_nod': .18},
    'concern': {'browInnerUp': .28, 'browDownL': .13, 'head_tilt': .12},
    'resolve': {'browDownL': .23, 'browDownR': .23, 'head_nod': -.10},
    'relief': {'mouthSmile': .20, 'browInnerUp': .12, 'head_nod': .08},
}
PROFILES = {'reserved': (.65, .22, 4.4), 'warm': (.9, .26, 3.7),
            'commanding': (.8, .23, 4.9), 'energetic': (1.15, .33, 3.1)}


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _smooth(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def compile_performance(spec):
    """Compile inclusive scene frames into normalized controls and semantic gaze cues.

    Inputs are authored and bounded. No inferred lip sync, rig motion or artistic approval.
    A speaking cue requires explicit per-frame jaw keys from an aligned take.
    """
    _require(isinstance(spec, dict) and set(spec) == {'version', 'fps', 'frames', 'actors', 'beats'}, 'invalid scene fields')
    _require(spec['version'] == VERSION, 'invalid version')
    fps, frames = spec['fps'], spec['frames']
    _require(type(fps) is int and 12 <= fps <= 60 and type(frames) is int and 2 <= frames <= fps*300, 'invalid timeline')
    actors, beats = spec['actors'], spec['beats']
    _require(isinstance(actors, dict) and 1 <= len(actors) <= 16, 'invalid cast')
    _require(isinstance(beats, list) and len(beats) <= 512, 'invalid beats')
    for actor, profile in actors.items():
        _require(isinstance(actor, str) and bool(actor.strip()) and isinstance(profile, str) and profile in PROFILES, 'invalid actor profile')
    groups = {a: [] for a in actors}
    for b in beats:
        _require(isinstance(b, dict) and {'actor','start','end','emotion','intent'} <= set(b) <= {'actor','start','end','emotion','intent','strength','gaze','still','jaw_keys'}, 'invalid beat fields')
        a, start, end = b['actor'], b['start'], b['end']
        _require(isinstance(a, str) and a in actors and type(start) is int and type(end) is int and 1 <= start < end <= frames, 'invalid beat range or actor')
        _require(isinstance(b['emotion'], str) and b['emotion'] in EMOTIONS and b['intent'] in ('listen','speak','reflect','react','rest'), 'invalid emotion or intent')
        strength = b.get('strength', 1.)
        _require(_number(strength) and 0 <= strength <= 1 and type(b.get('still', False)) is bool, 'invalid beat controls')
        gaze = b.get('gaze')
        _require(gaze is None or isinstance(gaze, str) and gaze in actors and gaze != a, 'gaze must name another actor')
        keys = b.get('jaw_keys', [])
        _require(isinstance(keys, list), 'jaw_keys must be a list')
        if b['intent'] == 'speak':
            _require(len(keys) >= 2, 'speech requires authored aligned jaw keys')
            previous = start - 1
            for key in keys:
                _require(isinstance(key, list) and len(key) == 2 and type(key[0]) is int and previous < key[0] <= end and key[0] >= start and _number(key[1]) and 0 <= key[1] <= 1, 'invalid jaw key')
                previous = key[0]
            _require(keys[0] == [start, 0] and keys[-1] == [end, 0], 'speech must close jaw at boundaries')
        else:
            _require(not keys, 'jaw keys only supported for speech')
        groups[a].append(b)
    result = {}
    for a in sorted(actors):
        scale, rate, interval = PROFILES[actors[a]]
        rows = sorted(groups[a], key=lambda b: b['start'])
        _require(all(x['end'] < y['start'] for x,y in zip(rows,rows[1:])), 'overlapping actor beats')
        rng = random.Random(int(hashlib.sha256(a.encode()).hexdigest()[:16], 16))
        phase = rng.uniform(0, math.tau)
        centers = []
        t = rng.uniform(1.2, 2.8)
        while t <= frames/fps:
            centers.append(t)
            t += interval*rng.uniform(.82, 1.18)
        samples, i, k = [], 0, 0
        for frame in range(1, frames+1):
            sec = (frame-1)/fps
            while i < len(rows) and rows[i]['end'] < frame:
                i += 1
            b = rows[i] if i < len(rows) and rows[i]['start'] <= frame else None
            while k+1 < len(centers) and centers[k+1] <= sec:
                k += 1
            blink = max((max(0., 1-abs(sec-c)/.095) for c in centers[max(0,k-1):k+2]), default=0.)
            v = dict.fromkeys(CHANNELS, 0.)
            v['breath'] = .12*math.sin(math.tau*rate*sec+phase)
            v['eyeBlinkL'] = v['eyeBlinkR'] = blink
            if b:
                fade = min(_smooth((frame-b['start'])/(fps*.22)), _smooth((b['end']-frame)/(fps*.28)))
                weight = fade*b.get('strength',1.)*scale
                for ch, val in EMOTIONS[b['emotion']].items():
                    v[ch] = val*weight
                if b.get('still', False):
                    v['breath'] *= 1-fade*.95
                    v['eyeBlinkL'] *= 1-fade
                    v['eyeBlinkR'] *= 1-fade
                if b['intent'] == 'speak':
                    keys = b['jaw_keys']
                    for (f0,x0),(f1,x1) in zip(keys,keys[1:]):
                        if f0 <= frame <= f1:
                            v['jawOpen'] = x0+(x1-x0)*(frame-f0)/(f1-f0)
                            break
            for ch in CHANNELS:
                lo = -1. if ch in ('breath','head_nod','head_tilt') else 0.
                v[ch] = round(max(lo,min(1.,v[ch])),6)
            samples.append({'frame':frame,'controls':v,'gaze':b.get('gaze') if b else None,'intent':b['intent'] if b else 'rest'})
        result[a] = samples
    payload = {'version':VERSION,'fps':fps,'frames':frames,'actors':result}
    return {**payload,'fingerprint':_digest(payload),'status':'planned_not_rendered'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    plan = compile_performance(json.loads(args.scene.read_text(encoding='utf-8')))
    # Exclusive output: never overwrite a reviewed performance file.
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(plan,out,indent=2,allow_nan=False)
        out.write('\n')


if __name__ == '__main__':
    main()
