"""Local-only continuity asset verification, without downloads or regeneration."""
import hashlib
from pathlib import Path
import re


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(root, manifest, plan):
    root = Path(root).resolve(strict=True)
    if manifest.get('version') != 'atelier.reserve-intake/1':
        raise ValueError('Unsupported intake manifest')
    assets = manifest.get('assets')
    if not isinstance(assets, list) or not assets or len(assets) > 1000:
        raise ValueError('Declare existing assets explicitly')
    records = {}
    for a in assets:
        required = ('id', 'kind', 'path', 'sha256', 'author', 'source', 'license', 'revision')
        if not isinstance(a, dict) or any(not isinstance(a.get(k), str) or not a[k].strip() for k in required):
            raise ValueError('Missing asset identity or rights record')
        key = a['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', key) or key in records:
            raise ValueError('Invalid or duplicate asset identity')
        if a['kind'] not in ('character', 'environment', 'prop', 'animation', 'dialogue', 'music', 'sfx'):
            raise ValueError('Unsupported asset kind')
        if not re.fullmatch(r'[0-9a-f]{64}', a['sha256']):
            raise ValueError('Expected pinned SHA-256')
        p = (root / a['path']).resolve(strict=True)
        if Path(a['path']).is_absolute() or not p.is_relative_to(root) or not p.is_file():
            raise ValueError('Asset path must be a local file inside the intake root')
        if sha(p) != a['sha256']:
            raise ValueError('Asset digest mismatch: ' + key)
        if a['kind'] == 'dialogue' and not all(isinstance(a.get(k), str) and a[k].strip() for k in ('speaker', 'voice_profile')):
            raise ValueError('Dialogue needs its established speaker and voice profile')
        records[key] = dict(a)
    shots = plan['shots']
    for shot in shots:
        used = shot.get('asset_ids')
        if not isinstance(used, list) or not used or len(set(used)) != len(used) or any(k not in records for k in used):
            raise ValueError('Missing, duplicate or unknown shot asset IDs: ' + shot['id'])
        if not any(records[k]['kind'] == 'environment' for k in used):
            raise ValueError('Shot needs a pinned environment: ' + shot['id'])
    by_shot = {s['id']: s for s in shots}
    for cue in plan.get('audio', []):
        a = records.get(cue.get('asset_id'))
        if a is None or a['kind'] not in ('dialogue', 'music', 'sfx') or a['id'] not in by_shot[cue['shot']]['asset_ids']:
            raise ValueError('Audio cue must bind a pinned shot asset')
        if Path(a['path']).suffix.lower() != Path(cue['file']).suffix.lower():
            raise ValueError('Audio cue and source file types differ')
    for shot in shots:
        if shot.get('dialogue') and not any(c['shot'] == shot['id'] and records[c['asset_id']]['kind'] == 'dialogue' for c in plan.get('audio', [])):
            raise ValueError('Scripted dialogue has no pinned recording: ' + shot['id'])
    return {'assets': records, 'asset_count': len(records), 'shots': len(shots),
            'status': 'bytes_verified_review_required', 'paid_api_calls': 0,
            'scope': 'File identity only; rights, rig, material, voice and scene equivalence require review.'}
