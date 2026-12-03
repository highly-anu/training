"""What an athlete can add to a day, and on which settings.

An added session (roadmap 17, `POST /sessions/generate {add: true}`) may come
from any package in view. This module is the one reading of "which sessions,
and does each fit": the add route's random pick, a temporary change's
stand-ins and the Add Session sheet's library (`POST /sessions/add-options`)
all ask here, so a session the library says fits is one the route can fill.

- `effective` — the settings a one-off session runs on: the athlete's profile,
  with what the sheet changed for this session laid over it. The profile is
  never written.
- `survey` — every session in view that is not a test, each with why it does
  not fit (`generator._misfit`, the templates' own check) or None.
- `neighbours` / `clash` — what the days around the target day load heavily
  (src/recovery_regions.py), to rank what is offered.
- `document` — the library as the clients draw it: the server's words, the
  fix as a patch (`refusals.apply_patch`'s shape).

No Flask, no database: the routes pass the profile and the program in.
"""
from __future__ import annotations

import hashlib
import json

from . import equipment as _equipment
from . import levels, loader, provenance, recovery_regions, refusals, session_icon, standard_tests
from .generator import _misfit
from .profile_constraints import from_profile
from .selector import populate_session

# What a profile that never chose its equipment is assumed to have — the add
# route's default since it was written (`profile_constraints` names it).
DEFAULT_EQUIPMENT = ('barbell', 'rack', 'plates', 'kettlebell', 'pull_up_bar', 'ruck_pack', 'open_space')
DEFAULT_MINUTES = 60
MINUTES_RANGE = (10, 180)
FATIGUE_STATES = ('fresh', 'normal', 'accumulated', 'overreached')

# The settings a one-off session may change, and nothing else.
OVERRIDE_KEYS = ('equipment', 'injury_flags', 'training_level', 'session_time_minutes', 'fatigue_state')


class Invalid(ValueError):
    """An override no client should send (422)."""


def _minutes(value, fallback: int) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(MINUTES_RANGE[0], min(MINUTES_RANGE[1], n))


def effective(profile: dict | None, overrides: dict | None = None,
              program_constraints: dict | None = None,
              custom_injury_flags: list | None = None) -> dict:
    """The constraints of a one-off session.

    `{constraints, custom_injury_flags, profile, differs, assumed}`:
    `profile` is what the athlete's profile alone gives (the sheet's "Reset to
    profile"), `constraints` that with `overrides` over it, `differs` the keys
    the two disagree on and `assumed` what the profile does not say. The
    session's length is not on the profile: the program's, else an hour.
    """
    base, custom, assumed = from_profile(profile)
    base.pop('weekly_schedule', None)
    assumed = [a for a in assumed if a.get('key') != 'schedule']
    base.setdefault('training_level', levels.default())
    base['equipment'] = _equipment.canonical(base['equipment']) if 'equipment' in base \
        else list(DEFAULT_EQUIPMENT)
    base['session_time_minutes'] = _minutes((program_constraints or {}).get('session_time_minutes'),
                                            DEFAULT_MINUTES)
    base['fatigue_state'] = 'normal'

    overrides = overrides or {}
    out = {**base, 'equipment': list(base['equipment']), 'injury_flags': list(base['injury_flags'])}
    if overrides.get('equipment') is not None:
        if not isinstance(overrides['equipment'], list):
            raise Invalid('equipment is a list of equipment ids')
        out['equipment'] = _equipment.canonical([str(e) for e in overrides['equipment']])
    if overrides.get('injury_flags') is not None:
        if not isinstance(overrides['injury_flags'], list):
            raise Invalid('injury_flags is a list of flag ids')
        out['injury_flags'] = list(dict.fromkeys(str(f) for f in overrides['injury_flags']))
    if overrides.get('training_level') is not None:
        if overrides['training_level'] not in levels.order():
            raise Invalid(f"training_level is one of {', '.join(levels.order())}")
        out['training_level'] = overrides['training_level']
    if overrides.get('session_time_minutes') is not None:
        out['session_time_minutes'] = _minutes(overrides['session_time_minutes'], base['session_time_minutes'])
    if overrides.get('fatigue_state') is not None:
        if overrides['fatigue_state'] not in FATIGUE_STATES:
            raise Invalid(f"fatigue_state is one of {', '.join(FATIGUE_STATES)}")
        out['fatigue_state'] = overrides['fatigue_state']

    # A custom injury the sheet sends stands beside the profile's own; one the
    # sheet switched off (its id no longer among the flags) is left out.
    customs = {f['id']: f for f in list(custom) + [f for f in custom_injury_flags or []
                                                   if isinstance(f, dict) and f.get('id')]}
    customs = [f for fid, f in customs.items() if fid in out['injury_flags']]

    def same(key):
        a, b = base[key], out[key]
        return sorted(a) == sorted(b) if isinstance(a, list) else a == b
    return {'constraints': out, 'custom_injury_flags': customs, 'profile': base,
            'differs': [k for k in OVERRIDE_KEYS if not same(k)], 'assumed': assumed}


def digest(constraints: dict, customs: list, phase: str) -> str:
    """A key for what `survey` depends on (the view is the store's own)."""
    body = {k: constraints.get(k) for k in ('equipment', 'injury_flags', 'training_level', 'sex')}
    body['equipment'] = sorted(body['equipment'] or [])
    body['injury_flags'] = sorted(body['injury_flags'] or [])
    body['custom'] = sorted(json.dumps(f, sort_keys=True, default=str) for f in customs or [])
    body['phase'] = phase
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()[:24]


def phase_for(arch: dict, phase: str) -> str:
    """The phase kind an added session is filled in: the week's when the
    session is written for it, else the first it names (an extra is not held
    to the week's phase)."""
    kinds = arch.get('applicable_phases') or [phase]
    return phase if phase in kinds else kinds[0]


def survey(data: dict, constraints: dict, injury_flags: dict, phase: str, week_in_phase: int = 1,
           exclude: frozenset = frozenset(), modality: str | None = None) -> list[tuple[dict, str, dict | None]]:
    """`(archetype, phase kind, misfit or None)` for every session in view the
    athlete could add — tests left out (a test is scheduled, never added) —
    of one modality when one is named. A session fits when the athlete can do
    it as written: their level, all its equipment, every movement fillable."""
    goal = {'primary_sources': []}
    policy = provenance.resolve_source_policy(goal)     # empty: every package in view
    lib = provenance.scope(data, policy)
    archetypes = lib['archetypes']

    def probe(a, kind):
        return populate_session({'modality': a.get('modality')}, goal, constraints, lib['exercises'],
                                archetypes, injury_flags, kind, week_in_phase,
                                forced_archetype=a, exercises_by_package=lib.get('exercises_by_package'),
                                policy=policy, level_seeds=lib.get('level_seeds'),
                                exclude_exercise_ids=exclude, pinned_lifts=None, unfilled_cache={})
    out = []
    for a in archetypes:
        if standard_tests.is_test_only(a) or (modality and a.get('modality') != modality):
            continue
        kind = phase_for(a, phase)
        out.append((a, kind, _misfit(a, constraints, kind, lambda x, k=kind: probe(x, k))))
    return out


def neighbours(weeks: list, week_index: int, day: str, modalities: dict) -> list[frozenset]:
    """The heavily loaded regions of each session on the day before and the
    day after, across the week's edge."""
    from .workout_matcher import DAY_NAMES
    if day not in DAY_NAMES:
        return []
    at = week_index * 7 + DAY_NAMES.index(day)
    out = []
    for n in (at - 1, at + 1):
        wi, offset = divmod(n, 7)
        if n < 0 or wi >= len(weeks):
            continue
        for other in (weeks[wi].get('schedule') or {}).get(DAY_NAMES[offset]) or []:
            try:
                out.append(recovery_regions.heavy(recovery_regions.session_load(other, modalities)))
            except Exception:  # noqa: BLE001 — a session with nothing to read loads nothing
                continue
    return out


def clash(arch: dict | None, data: dict, near: list | None) -> int:
    """How many heavily loaded regions a session shares with the days around it."""
    if not arch or not near:
        return 0
    try:
        regions = recovery_regions.heavy(recovery_regions.archetype_load(arch, data['exercises'], data['modalities']))
    except Exception:  # noqa: BLE001
        return 0
    return sum(len(regions & n) for n in near)


def _region_words(regions) -> list[str]:
    """Regions as the commons names them ("Lower body (squat, hinge…)" → "lower body")."""
    labels = recovery_regions.config().get('regions') or {}
    return [str(labels.get(r) or str(r).replace('_', ' ')).split(' (')[0].lower() for r in regions]


def day_loaded(near: list | None) -> dict:
    """What the days around the target day load heavily, in words: the sheet's
    line under the day and the composer's brief."""
    regions = sorted(set().union(*near)) if near else []
    names = _region_words(regions)
    text = f"Heavy on the days around it: {'; '.join(names)}." if names else None
    return {'regions': regions, 'text': text}


def why_not(misfit: dict, constraints: dict, flag_names: dict) -> dict:
    """A misfit in the athlete's words: `{cause, text, fix?: {text, patch}}`.
    Only missing equipment has a fix — a session is never offered by setting an
    injury aside."""
    cause = misfit.get('cause')
    if cause == 'equipment':
        missing = [e for e in misfit.get('equipment') or []]
        names = refusals.equipment_names(missing)
        out = {'cause': 'equipment', 'text': f'Needs {refusals.words(names)}' if names else 'Needs equipment you do not have'}
        if missing:
            out['fix'] = {'text': f'Add {refusals.words(names)} for this session',
                          'patch': {'equipment_add': missing}}
        return out
    if cause == 'level':
        written = [levels.label(lv).lower() for lv in misfit.get('training_levels') or []]
        return {'cause': 'level', 'text': f'Written for {refusals.words(written)}' if written
                else 'Above your level'}
    if cause == 'injury':
        names = [flag_names.get(f, str(f).replace('_', ' ')) for f in misfit.get('flags') or []]
        return {'cause': 'injury', 'text': f'Ruled out by {refusals.words(names)}' if names
                else 'Ruled out by an injury'}
    return {'cause': 'method', 'text': 'A movement it names cannot be filled'}


def document(found: list, data: dict, constraints: dict, flag_names: dict, package_names: dict,
             program_packages: list, own_packages: set, near: list | None = None) -> dict:
    """The library: `{sessions, kinds, packages}`.

    Each session `{archetype_id, name, modality, category, minutes, package,
    packageName, icon, yours, inProgram, fits, long, reason?, why?}`, those
    that fit first — fewest regions shared with the days around the day, the
    ones within the session's time before the longer, by name. `kinds` and
    `packages` count what fits, in the order the sheet lists them."""
    minutes = constraints.get('session_time_minutes') or DEFAULT_MINUTES
    in_program = set(program_packages or [])
    rows = []
    for arch, _kind, misfit in found:
        pkg = arch.get('_package')
        length = arch.get('duration_estimate_minutes') or 0
        hits = clash(arch, data, near) if misfit is None else 0
        row = {'archetype_id': arch.get('id'), 'name': arch.get('name') or arch.get('id'),
               'modality': arch.get('modality'), 'category': arch.get('category'),
               'minutes': length or None, 'package': pkg,
               'packageName': package_names.get(pkg) or (pkg or '').replace('_', ' ').title() or None,
               'icon': session_icon.for_archetype_record(arch),
               'yours': pkg in own_packages, 'inProgram': pkg in in_program,
               'fits': misfit is None, 'long': bool(length and length > minutes)}
        if misfit is not None:
            row['reason'] = why_not(misfit, constraints, flag_names)
        elif hits:
            row['why'] = 'Loads what the days around it load'
        rows.append((0 if misfit is None else 1, hits, row['long'], str(row['name']).lower(), row))
    rows.sort(key=lambda r: r[:4])
    sessions = [r[4] for r in rows]

    kinds: dict[str, int] = {}
    packages: dict[str, dict] = {}
    for s in sessions:
        if s['package'] and s['package'] not in packages:
            packages[s['package']] = {'id': s['package'], 'name': s['packageName'], 'count': 0,
                                      'yours': s['yours'], 'inProgram': s['inProgram']}
        kinds.setdefault(s['modality'], 0)
        if s['fits']:
            kinds[s['modality']] += 1
            if s['package']:
                packages[s['package']]['count'] += 1
    return {
        'sessions': sessions,
        'kinds': [{'modality': m, 'count': n} for m, n in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))],
        'packages': sorted(packages.values(),
                           key=lambda p: (not p['inProgram'], not p['yours'], str(p['name']).lower())),
    }


def own_package_ids() -> set:
    """The ids of the packages the caller's overlay adds (their own methods)."""
    try:
        return set(loader.overlay_packages())
    except Exception:  # noqa: BLE001 — no overlay, nothing of the athlete's own
        return set()
