"""Canonical story-state transactions, independent of Blender and AI providers."""
import hashlib
import json
import sqlite3
from copy import deepcopy
from pathlib import Path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def apply_events(state, events):
    """Pure projection: changes only a copy; no renderer or agent owns canon."""
    out = deepcopy(state)
    for e in events:
        op, eid = e['op'], e['entity']
        if not isinstance(eid, str) or not eid.strip():
            raise ValueError('Entity needs a stable ID')
        if op == 'create':
            if eid in out or e['kind'] not in ('character', 'prop', 'location', 'creature') or not e['asset_revision']:
                raise ValueError('Duplicate entity or missing identity revision')
            out[eid] = {'kind': e['kind'], 'asset_revision': e['asset_revision'],
                        'components': deepcopy(e.get('components', {})), 'relations': {}}
            continue
        if eid not in out:
            raise ValueError('Unknown entity: '+eid)
        row = out[eid]
        if op == 'component':
            if not isinstance(e['name'], str) or not e['name']:
                raise ValueError('Component name required')
            if row['components'].get(e['name']) != e['previous']:
                raise ValueError('Component precondition failed')
            row['components'][e['name']] = deepcopy(e['value'])
        elif op == 'asset_revision':
            if row['asset_revision'] != e['previous'] or not e['value']:
                raise ValueError('Asset revision precondition failed')
            row['asset_revision'] = e['value']
        elif op == 'relate':
            name, target = e['name'], e['target']
            kinds = {'held_by': ('character', 'creature'), 'owned_by': ('character', 'creature'),
                     'supported_by': ('prop', 'location'), 'located_in': ('location',),
                     'relationship': ('character', 'creature')}
            if name not in kinds or row['relations'].get(name) != e['previous']:
                raise ValueError('Relation precondition failed')
            if target is not None and (target == eid or target not in out or out[target]['kind'] not in kinds[name]):
                raise ValueError('Invalid relation target')
            if name in ('held_by', 'supported_by') and row['kind'] != 'prop':
                raise ValueError('Only props use possession/support relations')
            if name == 'supported_by' and target is not None:
                cursor = target
                seen = {eid}
                while cursor is not None:
                    if cursor in seen:
                        raise ValueError('Cyclic support')
                    seen.add(cursor)
                    cursor = out[cursor]['relations'].get('supported_by')
            other = {'held_by': 'supported_by', 'supported_by': 'held_by'}.get(name)
            if target is not None and other and row['relations'].get(other) is not None:
                raise ValueError('Release previous physical contact explicitly')
            row['relations'][name] = target
        else:
            raise ValueError('Unsupported canonical event: '+str(op))
    canonical(out)
    return out


def compile_timeline(initial, cues, frames):
    """Completion-time narrative IR; not an interpolated physical simulation."""
    if type(frames) is not int or frames < 1:
        raise ValueError('Invalid frame count')
    claims = {}
    ordered = []
    for i, cue in enumerate(cues):
        a, b, e = cue['start'], cue['end'], cue['event']
        if type(a) is not int or type(b) is not int or not 1 <= a <= b <= frames:
            raise ValueError('Invalid cue timing')
        op = e['op']
        if op == 'create':
            raise ValueError('Register entities before compiling action cues')
        name = e.get('name', op)
        if op == 'relate' and name in ('held_by', 'supported_by'):
            name = 'physical_contact'
        key = (e['entity'], op, name)
        if any(a <= end and start <= b for start, end in claims.get(key, [])):
            raise ValueError('Overlapping state writers: '+str(key))
        claims.setdefault(key, []).append((a, b))
        ordered.append((b, i, e))
    state = deepcopy(initial)
    transitions = []
    for frame, _, e in sorted(ordered):
        state = apply_events(state, [e])
        transitions.append({'frame': frame, 'event': deepcopy(e)})
    result = {'version': 'atelier.canonical/1', 'frames': frames,
              'initial_hash': digest(initial), 'transitions': transitions,
              'final_hash': digest(state)}
    return {**result, 'fingerprint': digest(result)}


def state_at(initial, plan, frame):
    if digest(initial) != plan['initial_hash'] or not 0 <= frame <= plan['frames']:
        raise ValueError('Wrong initial state or frame')
    return apply_events(initial, [r['event'] for r in plan['transitions'] if r['frame'] <= frame])


class WorldLedger:
    """One local production/branch per SQLite file; append-only approved events.

    Tick is a director-defined absolute story time, not edit order. Approval
    fields are local operator attestations, not authenticated signatures.
    """
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS events(
            revision INTEGER PRIMARY KEY, tick INTEGER NOT NULL, parent TEXT NOT NULL,
            hash TEXT NOT NULL UNIQUE, body TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS events_tick ON events(tick, revision);
            CREATE TABLE IF NOT EXISTS snapshots(revision INTEGER PRIMARY KEY, state TEXT NOT NULL);
            INSERT OR IGNORE INTO snapshots VALUES(0, '{}');''')

    def close(self):
        self.db.close()

    def read(self, tick=None):
        where, args = ('', ()) if tick is None else (' WHERE tick <= ?', (tick,))
        head = self.db.execute('SELECT revision,tick,hash FROM events'+where+' ORDER BY revision DESC LIMIT 1', args).fetchone()
        revision, time, key = head or (0, -1, 'genesis')
        snap_rev, raw = self.db.execute('SELECT revision,state FROM snapshots WHERE revision <= ? ORDER BY revision DESC LIMIT 1', (revision,)).fetchone()
        state = json.loads(raw)
        for (body,) in self.db.execute('SELECT body FROM events WHERE revision > ? AND revision <= ? ORDER BY revision', (snap_rev, revision)):
            state = apply_events(state, json.loads(body)['events'])
        return {'revision': revision, 'tick': time, 'hash': key, 'entities': state}

    def commit(self, expected_revision, tick, events, *, operator, evidence):
        if type(tick) is not int or tick < 0 or not events or not operator or not evidence:
            raise ValueError('Require explicit story time, events, operator and evidence')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            head = self.read()
            if head['revision'] != expected_revision or tick < head['tick']:
                raise ValueError('Stale revision or out-of-order story time')
            state = apply_events(head['entities'], events)
            revision = expected_revision+1
            body = {'events': events, 'operator': operator, 'evidence': evidence}
            key = digest([revision, tick, head['hash'], body])
            self.db.execute('INSERT INTO events VALUES(?,?,?,?,?)', (revision, tick, head['hash'], key, canonical(body)))
            if revision % 16 == 0:
                self.db.execute('INSERT INTO snapshots VALUES(?,?)', (revision, canonical(state)))
            self.db.commit()
            return {'revision': revision, 'tick': tick, 'hash': key, 'entities': state}
        except BaseException:
            self.db.rollback()
            raise
