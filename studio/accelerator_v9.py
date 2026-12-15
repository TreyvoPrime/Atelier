"""Compile bounded camera-optics revisions without rebuilding scene assets."""
from math import isfinite
from studio.accelerator_v8 import apply_patch, canonical, digest

LIMITS = {'lens': (12, 200), 'aperture': (.1, 128), 'shift': (-10, 10), 'shift_y': (-10, 10)}


def compile_revision(plan, request):
    if set(request) != {'expected_plan', 'edits', 'max_panels', 'max_frames'}:
        raise ValueError('Declare exact plan, edits and review budgets')
    if digest(plan) != request['expected_plan']:
        raise ValueError('Stale director plan')
    shots = plan['shots']; fps = plan['fps']
    if type(fps) is not int or fps not in (12, 24, 30):
        raise ValueError('Unsupported timeline')
    if not isinstance(shots, list) or not 1 <= len(shots) <= 80:
        raise ValueError('Invalid shot count')
    indices = {}; frames = 0
    for i, shot in enumerate(shots):
        key = shot['id']; count = round(shot['seconds'] * fps)
        if not isinstance(key, str) or not key.isascii() or not key.replace('-', '').isalnum() or key in indices or count < 1:
            raise ValueError('Invalid shot identity or duration')
        indices[key] = i; frames += count
    for name, actual, limit in [('max_panels', len(shots), 80), ('max_frames', frames, 7200)]:
        value = request[name]
        if type(value) is not int or not actual <= value <= limit:
            raise ValueError('Review exceeds declared budget: '+name)
    if not isinstance(request['edits'], list) or not 1 <= len(request['edits']) <= 32:
        raise ValueError('Declare 1..32 edits')
    edits = []; targets = set()
    for edit in request['edits']:
        if set(edit) != {'shot', 'field', 'before', 'after'} or edit['shot'] not in indices or edit['field'] not in LIMITS:
            raise ValueError('Only existing camera optics fields are supported')
        shot = shots[indices[edit['shot']]]; field = edit['field']; lo, hi = LIMITS[field]
        if field not in shot or (field == 'lens' and shot.get('projection', 'PERSP') != 'PERSP'):
            raise ValueError('Optics field unavailable for this shot')
        for v in (edit['before'], edit['after']):
            if type(v) not in (int, float) or not isfinite(v) or not lo <= v <= hi:
                raise ValueError('Optics value outside supported range')
        edits.append({'path': ['shots', indices[edit['shot']], field], 'before': edit['before'], 'after': edit['after']})
        targets.add(edit['shot'])
    result = apply_patch(plan, request['expected_plan'], edits, [e['path'] for e in edits])
    return {'draft': result['draft'], 'draft_sha256': result['draft_sha256'], 'changes': request['edits'],
            'changed_shots': sorted(targets), 'review_panels': len(shots), 'timeline_frames': frames,
            'full_board_required': True, 'native_asset_rebuilds_requested': 0,
            'delivery_approved': False}


def compact_report(compiled, blockers, deltas, seconds):
    if not isinstance(blockers, list) or any(not isinstance(x, str) for x in blockers):
        raise ValueError('Expected technical blocker IDs')
    if type(seconds) not in (int, float) or not isfinite(seconds) or seconds < 0:
        raise ValueError('Invalid measured duration')
    return {'state': 'technical_review_blocked' if blockers else 'artist_review_required',
            'draft_sha256': compiled['draft_sha256'], 'changed_shots': compiled['changed_shots'],
            'review_panels': compiled['review_panels'], 'pixel_changes': deltas,
            'blockers': sorted(set(blockers)), 'wall_seconds': seconds,
            'paid_api_calls': 0, 'delivery_approved': False}
