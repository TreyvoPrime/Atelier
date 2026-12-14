"""Persona V10 RC1: targeted repairs, timed performance and immutable asset vault.
Requires the complete V9 source tree. No network or paid provider calls.
"""
import argparse, hashlib, json, math, os, platform, tempfile
from dataclasses import asdict
from pathlib import Path
import numpy as np
import scipy, trimesh, PIL
from . import motion, performance as p, identity, harmony
from .audit import inside, samples, eye_audit
from .run_v9 import build, sheet

VERSION = '10.0.0-rc1'
POSES = (0., .5, 1., 1.25, 1.6, 2.)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def coat_counts(parts):
    if 'coat_skirt' not in parts:
        return {}
    points = samples(parts['coat_skirt'], 400)
    return {k: int(inside(points, parts[k]).sum()) for k in ('trouser_L', 'trouser_R') if k in parts}


def bind(parts, d):
    bones = motion.skeleton(d, parts)
    weights = {k: motion.skin_weights(k, m.vertices, d, bones) for k, m in parts.items()}
    targets = p.cloth_targets(parts, d, p.face_targets(parts, d))
    return bones, weights, targets


def hair_counts(parts, d, poses=POSES):
    b, w, t = bind(parts, d)
    rows = [motion.clearance(parts, b, w, t, time) for time in poses]
    return rows


def score(rows):
    return sum(sum(r['collision_samples'].values()) + sum(e['blocked'] for e in r['eye_visibility']) for r in rows)


def repair(parts, d):
    """Conservative, reversible edits. Inspect before accepting; no global face edits."""
    parts = dict(parts)
    log = []
    before = coat_counts(parts)
    if sum(before.values()):
        original = parts['coat_skirt']
        candidate = original.copy()
        keep = np.ptp(candidate.vertices[candidate.faces][:, :, 2], axis=1) > 1e-8
        candidate.update_faces(keep)
        candidate.remove_unreferenced_vertices()
        trial = {**parts, 'coat_skirt': candidate}
        after = coat_counts(trial)
        accept = bool(len(candidate.faces) and sum(after.values()) < sum(before.values()) and np.all(candidate.area_faces > 1e-12))
        log.append(dict(component='coat_skirt', method='open_horizontal_caps', before=before, after=after, accepted=accept))
        if accept:
            parts = trial
    rows = hair_counts(parts, d)
    keys = sorted({k.split('/')[0] for r in rows for k, n in r['collision_samples'].items() if n and k.startswith('hair_side_')})
    for k in keys:
        original = parts[k]
        old = score(rows)
        for amount in (.006, .012, .018, .024):
            mesh = original.copy()
            v = mesh.vertices.copy()
            f = np.clip((1.56 - v[:, 2] / d.stature) / .22, 0, 1) ** 1.2
            sign = -1 if '_L_' in k else 1
            v[:, 0] += sign * amount * f * d.stature
            mesh.vertices = v
            trial = {**parts, k: mesh}
            result = hair_counts(trial, d)
            new = score(result)
            accepted = new < old and mesh.is_watertight and np.all(mesh.area_faces > 1e-12)
            commit = accepted and (new == 0 or amount == .024)
            log.append(dict(component=k, method='outward_tip_clearance', amount_m=amount*d.stature, before=old, after=new, accepted=bool(commit)))
            if commit:
                parts, rows = trial, result
                break
    return parts, log, rows


def cue_states(cues, duration, fps=24):
    """Blend external, timestamped visemes and expression cues. Not audio recognition."""
    if not isinstance(cues, list) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0 < duration <= 60 or fps not in (24, 30):
        raise ValueError('cue duration or fps')
    if len(cues) > 500:
        raise ValueError('too many cues')
    parsed = []
    for c in cues:
        if not isinstance(c, dict) or set(c) != {'start', 'end', 'kind', 'name'}:
            raise ValueError('cue schema')
        a, b = c['start'], c['end']
        if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (a,b)) or not 0 <= a < b <= duration:
            raise ValueError('cue bounds')
        library = {'speech': p.VISEMES, 'expression': p.EXPRESSIONS}.get(c['kind'])
        if library is None or c['name'] not in library:
            raise ValueError('unknown cue')
        parsed.append((a, b, c['kind'], library[c['name']]))
    times = np.linspace(0, duration, math.ceil(duration * fps) + 1)
    states = []
    for time in times:
        state = {}
        for a, b, kind, controls in parsed:
            if not a <= time <= b:
                continue
            ramp = min(.09, (b-a)/2)
            gain = max(0., min(1., (time-a)/ramp, (b-time)/ramp))
            gain = gain*gain*(3-2*gain)
            for n, value in controls.items():
                state[n] = max(state.get(n, 0.), gain*value)
        states.append(state)
    return times, states


def append_performance(raw, cues, duration):
    times, states = cue_states(cues, duration)
    b = motion.GLB(raw)
    g = b.g
    animation = {'name': 'PersonaV10_TimedPerformance', 'samplers': [], 'channels': []}
    ti = b.accessor(times, 'SCALAR', bounds=True)
    for i, node in enumerate(g['nodes']):
        if 'mesh' not in node:
            continue
        names = g['meshes'][node['mesh']].get('extras', {}).get('targetNames', [])
        if not names:
            continue
        values = [s.get(n, 0.) for s in states for n in names]
        if not any(values):
            continue
        j = len(animation['samplers'])
        animation['samplers'].append({'input': ti, 'output': b.accessor(values, 'SCALAR'), 'interpolation': 'LINEAR'})
        animation['channels'].append({'sampler': j, 'target': {'node': i, 'path': 'weights'}})
    if not animation['channels']:
        raise ValueError('performance has no non-neutral channels')
    g['animations'].append(animation)
    return b.finish()


DEMO = [{'start':0., 'end':1.8, 'kind':'expression', 'name':'determination'},
        {'start':.15, 'end':.55, 'kind':'speech', 'name':'AA'},
        {'start':.55, 'end':.90, 'kind':'speech', 'name':'EE'},
        {'start':.90, 'end':1.25, 'kind':'speech', 'name':'MBP'},
        {'start':1.25, 'end':1.70, 'kind':'speech', 'name':'OH'}]


def source_digest():
    root = Path(__file__).parent
    return digest(canonical({x.name:digest(x.read_bytes()) for x in sorted(root.glob('*.py'))}))


def read_record(path):
    record = json.loads((path/'manifest.json').read_text())
    if record['key'] != path.name or digest(canonical(record['request'])) != path.name or set(record['files']) != {'character.glb','report.json','review.jpg'} or record['status'] != 'review_only':
        raise ValueError('vault key mismatch')
    for name, expected in record['files'].items():
        if Path(name).name != name or digest((path/name).read_bytes()) != expected:
            raise ValueError('vault content mismatch: '+name)
    return record


def generate(spec, wardrobe, vault, cues=DEMO, duration=1.8):
    spec, vault = Path(spec), Path(vault)
    raw_spec = json.loads(spec.read_text())
    wardrobe.validate()
    cue_states(cues, duration)
    request = dict(version=VERSION, source=source_digest(), spec=raw_spec, wardrobe=asdict(wardrobe), cues=cues, duration=duration,
                   runtime=[platform.python_version(), np.__version__, scipy.__version__, trimesh.__version__, PIL.__version__])
    key = digest(canonical(request))
    vault.mkdir(parents=True, exist_ok=True)
    dest = vault/key
    if dest.exists():
        record = read_record(dest)
        if digest(canonical(record['request'])) != key:
            raise ValueError('vault request mismatch')
        return dest, True
    parts, d, i, _, _, _ = build(spec, wardrobe)
    parts, repairs, rows = repair(parts, d)
    b, w, t = bind(parts, d)
    raw = append_performance(p.export(parts,d,b,w,t,wardrobe.material), cues, duration)
    g = motion.GLB(raw).g
    rest = p.deform(parts,b,w,t)
    rest_error = max(float(np.abs(rest[k].vertices-m.vertices).max()) for k,m in parts.items())
    coat = coat_counts(parts)
    eyes = eye_audit(parts)
    motion_issues = score(rows)
    invalid = [k for k,m in parts.items() if not np.isfinite(m.vertices).all() or (m.area_faces <= 1e-12).any()]
    triangles = sum(len(m.faces) for m in parts.values())
    report = dict(version=VERSION, character=i.name, reference_status=i.reference_status, triangles=triangles, joints=len(b),
                  clips=len(g['animations']), rest_error_m=rest_error, coat_samples=coat, gesture_samples=rows, eye_samples=eyes, repairs=repairs,
                  invalid_meshes=invalid, mesh_credits=0, native_renderer_verified=False, artistic_approval=False, production_ready=False,
                  gates={'sampled_mesh':not invalid, 'sampled_coat':not any(coat.values()), 'sampled_gesture':motion_issues==0,
                         'neutral_skinning':rest_error<1e-7, 'sampled_eyes':not any(e['hair_blocked_samples'] for e in eyes),
                         'triangle_target':triangles<=25000, 'blender':False, 'atelier':False, 'walking':False, 'full_cloth_physics':False, 'human_review':False})
    with tempfile.TemporaryDirectory(dir=vault, prefix='.stage-') as temp:
        stage = Path(temp)/'asset'
        stage.mkdir()
        (stage/'character.glb').write_bytes(raw)
        (stage/'report.json').write_bytes(canonical(report))
        frame = (2.02*d.stature,.89*d.stature)
        sheet([(parts,0,frame,'REST'),(p.deform(parts,b,w,t,angles=motion.pose(1)),35,frame,'GESTURE'),
               (p.deform(parts,b,w,t,p.EXPRESSIONS['gentle_smile']),0,(.32*d.stature,1.625*d.stature),'EXPRESSION')],stage/'review.jpg',300)
        record = dict(key=key, request=request, files={x.name:digest(x.read_bytes()) for x in sorted(stage.iterdir())}, status='review_only')
        (stage/'manifest.json').write_bytes(canonical(record))
        try:
            os.rename(stage,dest)
        except OSError:
            if not dest.is_dir():
                raise
    read_record(dest)
    return dest, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', type=Path, required=True)
    ap.add_argument('--wardrobe', type=Path)
    ap.add_argument('--vault', type=Path, required=True)
    ap.add_argument('--cues', type=Path)
    ap.add_argument('--duration', type=float, default=1.8)
    a = ap.parse_args()
    wardrobe = p.Wardrobe(**json.loads(a.wardrobe.read_text())) if a.wardrobe else p.Wardrobe()
    path, hit = generate(a.spec, wardrobe, a.vault, json.loads(a.cues.read_text()) if a.cues else DEMO, a.duration)
    print(json.dumps({'asset':str(path), 'cache_hit':hit, 'report':json.loads((path/'report.json').read_text())['gates']},indent=2))


if __name__ == '__main__':
    main()
