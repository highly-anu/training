"""Every session of every package as the watches and the phone's player get it.

Generates each package's tracks on the fidelity profiles (the ideal athlete,
and for a contract each level it is written for), encodes every session as
`GET /user/today-session?spec=1` does and keeps one copy of each distinct
session shape: its steps with the screen each resolves to and the stage it is
sent with, and what the session writes only in words (src/prose_structure.py).
A package's `watch.yaml` entry that no generated session reached is a dead
override — a screen written for a role no program has.

`tools/print_watch_steps.py` prints it for reading; `test_watch_coverage.py`
ratchets its counts.
"""
from __future__ import annotations

import json

from src import loader, prose_structure, watch_spec

PROFILES = ('ideal', 'level-')


def _shape(session: dict, encoded: dict) -> tuple:
    return ((session.get('archetype') or {}).get('id'),
            tuple((e.get('slotRole'), e.get('slotType'), e.get('exerciseId')) for e in encoded['exercises']))


def _step(e: dict, table: dict) -> dict:
    spec = table.get(e.get('screen')) or {}
    return {
        'name': e.get('name'), 'role': e.get('slotRole'), 'slot_type': e.get('slotType'),
        'template': spec.get('template'), 'a': spec.get('a'), 'b': spec.get('b'), 'lines': spec.get('lines'),
        'stage': e.get('stage') or 'main', 'meta': bool(e.get('isMeta')),
        'parent': e.get('parentSlotRole'), 'load': e.get('loadDescription'),
        'cue': bool(e.get('coachingCue')), 'load_note': bool(e.get('loadNote')),
        'focus': e.get('focus'),
    }


def _category_text(session: dict, frameworks: dict) -> str:
    """A templated day's category advice: prose of the session that reaches a
    slot's note only when the day is composed."""
    out = []
    for fw in frameworks.values():
        cat = (fw.get('categories') or {}).get(session.get('category') or '')
        if cat and any(p.get('archetype_id') in (cat.get('archetypes') or []) for p in session.get('pieces') or []):
            advice = cat.get('advice')
            out += list(advice.values()) if isinstance(advice, dict) else [advice]
    return ' '.join(a for a in out if isinstance(a, str))


def review(package: str | None = None, max_weeks: int | None = None) -> dict:
    """{package id: {'sessions': [...], 'counts': {code: n}, 'dead': [...],
    'programs': n, 'refused': [...]}}. A session: {archetype_id, name, track,
    phase, profile, package (its screens' owner), steps, findings,
    screens_bytes}."""
    import api                                    # the encoder and the stored shape are the route's own
    from tools import check_fidelity as cf

    out: dict = {}
    reached: dict = {}                            # owner package → {(archetype id, role)}
    for prefix in PROFILES:
        for rec in cf.iter_programs(package, profile_prefix=prefix, max_weeks=max_weeks):
            pkg = rec['phil']['id']
            entry = out.setdefault(pkg, {'sessions': [], 'programs': 0, 'refused': [], '_seen': set()})
            program = rec['program']
            if not program or not program.get('weeks'):
                entry['refused'].append(f"{rec['track']['id']} — {rec['profile']}")
                continue
            entry['programs'] += 1
            stored = api._transform_program(program, rec['goal'], rec['constraints'], rec['validation'])
            for week in stored['weeks']:
                for sessions in (week.get('schedule') or {}).values():
                    for session in sessions:
                        if not session.get('archetype'):
                            continue
                        encoded = api.encode_watch_session(session, 'k', spec_level=1)
                        owner = encoded.get('packageId')
                        arch_id = encoded.get('archetypeId')
                        reached.setdefault(owner, set()).update(
                            {(arch_id, None)} | {(arch_id, e.get('slotRole')) for e in encoded['exercises']})
                        shape = _shape(session, encoded)
                        if shape in entry['_seen']:
                            continue
                        entry['_seen'].add(shape)
                        findings = prose_structure.session_findings(
                            session, encoded, _category_text(session, rec['frameworks']))
                        entry['sessions'].append({
                            'archetype_id': arch_id, 'name': encoded.get('archetypeName'),
                            'track': rec['track']['id'], 'phase': week.get('phase_id'), 'profile': rec['profile'],
                            'package': owner, 'icon': encoded.get('icon'),
                            'steps': [_step(e, encoded.get('screens') or {}) for e in encoded['exercises']],
                            'findings': findings,
                            'screens_bytes': len(json.dumps(encoded.get('screens') or {}, separators=(',', ':'))),
                        })
    for pkg, entry in out.items():
        entry.pop('_seen')
        entry['dead'] = dead_overrides(pkg, reached.get(pkg) or set())
        entry['counts'] = prose_structure.counts([f for s in entry['sessions'] for f in s['findings']])
        entry['counts']['dead_override'] = len(entry['dead'])
    return out


def dead_overrides(package: str, reached: set) -> list[str]:
    """The entries of the package's watch.yaml no generated session reached:
    an archetype no program runs, a slot role no session of it has. The screen
    it writes is drawn for nobody."""
    spec = watch_spec.package_spec(package)
    dead = []
    every_role = {role for _, role in reached if role}
    for key in spec.get('roles') or {}:
        if not any(watch_spec.role_matches(key, role) for role in every_role):
            dead.append(f'roles.{key}: no step has this role')
    for arch_id, entry in (spec.get('archetypes') or {}).items():
        if (arch_id, None) not in reached:
            dead.append(f'{arch_id}: no generated session')
            continue
        roles = {role for a, role in reached if a == arch_id and role}
        for key in entry.get('slots') or {}:
            if not any(watch_spec.role_matches(key, role) for role in roles):
                dead.append(f'{arch_id}.{key}: no step has this role')
    return dead


def baseline_counts(result: dict) -> dict:
    return {pkg: {k: v for k, v in sorted(entry['counts'].items()) if v} for pkg, entry in sorted(result.items())}


def packages() -> list[str]:
    return sorted(p['id'] for p in loader.load_philosophies())
