"""How each profile choice bears on one track, read from the package's data.

For the track an athlete has selected: every implement the catalog knows, every
injury flag, every level and the days and minutes — each with what it does to
this track's program, in words, *before* anything is generated:

    equipment[]: {id, label, status: essential | used | unused, sessions, of, text}
    injuries[]:  {id, name,  status: blocks | changes | none,   sessions, of, text}
    levels[]:    {id, label, status: written | other_track | not_written, text, track_id?}
    days, minutes: {written, min, max} — what the track's first framework is written for

It iterates the commons' and the packages' own vocabulary (equipment.items(),
loader.load_injury_flags(), levels.order()), so a new implement or flag is
answered with no code. Nothing here generates: a track is read as its
**units** — a contract's modules, a templated track's named workouts — each
with the slots it must fill and the exercises each slot may take, and a choice
is judged by which units it takes out. `tools/check_refusals.py` holds the
judgement to the generator: an implement said `essential`, or a flag said to
`block`, is refused for that cause when it alone is changed, and no other is.

Pure over package data; kept per view (`loader.scoped_cache`).
"""
from __future__ import annotations

from . import blockers, equipment as _equipment, levels as _levels, loader, refusals

_NOT_EQUIPMENT = {'open_space', 'none'}


def _needs(ex: dict) -> set:
    return set(ex.get('equipment') or []) - _NOT_EQUIPMENT


def _contract_units(contract: dict, exercises: dict, level: str) -> list[dict]:
    """A contract's modules at one level: a module that is not optional is one
    the track cannot run without, and each of its blocks one it must fill. A
    block that is `optional` is left out, and said so, when nothing fits; a
    module that says `drop_when_injured` leaves a lift an injury rules out and
    keeps the rest (`must_for_injury` False) — missing equipment still stops it."""
    from .training_contract import block_options
    out = []
    for m in contract.get('modules') or []:
        if m.get('training_levels') and level not in m['training_levels']:
            continue
        slots = []
        for b in m.get('blocks') or []:
            options = [exercises[e] for e in block_options(b) if e in exercises]
            if options:
                slots.append({'must': not b.get('optional'), 'options': options,
                              'must_for_injury': not b.get('optional') and not m.get('drop_when_injured')})
        out.append({'id': m['id'], 'name': m.get('name', m['id']), 'levels': m.get('training_levels') or [],
                    'must': not m.get('optional') and not m.get('when_mastered'),
                    'required': set(), 'slots': slots})
    return out


def _template_units(phil: dict, track: dict, archetypes: dict, exercises: dict, philosophies: dict) -> list[dict]:
    """A templated track's named workouts: every archetype of every pool its
    phases' frameworks draw a day's own workout from (the pools that only open
    or close a day are left out: a day runs without its warm-up)."""
    from . import explore_links, week_template
    policy = explore_links.policy_for(phil['id'], philosophies)
    seen, out = set(), []
    for phase in track.get('phases') or []:
        try:
            framework = loader.load_framework(phase['framework_id'])
        except FileNotFoundError:
            continue
        brackets = week_template.bracket_categories(framework)
        for cat_id, cat in (framework.get('categories') or {}).items():
            if cat_id in brackets:
                continue
            for aid in cat.get('archetypes') or []:
                arch = archetypes.get(aid)
                if arch is None or aid in seen:
                    continue
                seen.add(aid)
                slots = []
                for slot in arch.get('slots') or []:
                    if slot.get('skip_exercise'):
                        continue
                    options, _listed = explore_links.slot_exercises(slot, arch.get('modality'), exercises, policy)
                    slots.append({'must': True, 'options': options, 'slot': slot})
                out.append({'id': aid, 'name': arch.get('name', aid), 'levels': arch.get('training_levels') or [],
                            'must': False, 'slots': slots,
                            'required': set(arch.get('required_equipment') or []) - {'open_space'}})
    return out


def _unit_out(unit: dict, usable, must: str = 'must') -> bool:
    """Whether a unit cannot run: a slot it must fill has no usable exercise."""
    return any(s.get(must, s['must']) and not any(usable(ex) for ex in s['options']) for s in unit['slots'])


def _judge(units: list[dict], contract: bool, usable, touched, must: str = 'must') -> tuple[str, int]:
    """(status, units taken out): `stops` when the track cannot run at all — a
    contract loses a module it must run, a templated track every workout —
    `changes` when it loses some or a slot takes another movement, else `none`."""
    out = [u for u in units if _unit_out(u, usable, must)]
    if (contract and any(u['must'] for u in out)) or (not contract and units and len(out) == len(units)):
        return 'stops', len(out)
    if out or any(touched(ex) for u in units for s in u['slots'] for ex in s['options']):
        return 'changes', len(out)
    return 'none', 0


def _count(n: int, of: int, contract: bool) -> str:
    noun = 'session' if contract else 'named workout'
    if n == of:
        return f"all {of} of its {noun}s" if of != 1 else f"its {noun}"
    return f"{n} of its {of} {noun}s"


def effects(philosophy_id: str, track_id: str | None = None, level: str | None = None) -> dict | None:
    """The document for one track (the primary one when none is named) at one
    level (the first it is written for when none is named: a contract's
    modules differ by level), or None when the philosophy or track does not exist."""
    from . import explore_links, phases
    from .training_contract import ContractError, load_contract
    try:
        phil = loader.load_philosophy(philosophy_id)
    except FileNotFoundError:
        return None
    tracks = phases.tracks_of(phil)
    track = next((t for t in tracks if t['id'] == track_id), None) if track_id else \
        next((t for t in tracks if t.get('primary')), tracks[0] if tracks else None)
    if track is None:
        return None
    data = loader.load_all_data()
    exercises = data['exercises']
    archetypes = {a['id']: a for a in data['archetypes'] if a.get('id')}
    philosophies = {p['id']: p for p in loader.load_philosophies()}
    try:
        contract = load_contract(philosophy_id, track['id'])
    except ContractError:
        contract = None
    is_contract = bool(contract)
    if is_contract:
        written = contract.get('training_levels') or list(_levels.order())
        level = level if level in written else written[0]
        # The package's own copy of each movement, as the contract reads it.
        units = _contract_units(contract, data['exercises_by_package'].get(philosophy_id) or exercises, level)
    else:
        level = level or _levels.default()
        units = _template_units(phil, track, archetypes, exercises, philosophies)
    total = len(units)
    name = track.get('name', track['id'])

    # ── Equipment ────────────────────────────────────────────────────────────
    catalog = list(_equipment.items())
    every = {i['id'] for i in catalog}
    equipment = []
    for item in catalog:
        eid = item['id']
        if eid in _NOT_EQUIPMENT:
            continue
        label = (item.get('label') or eid).lower()
        without = every - {eid}
        users = [u for u in units if eid in u['required']
                 or any(eid in _needs(ex) for s in u['slots'] for ex in s['options'])]
        status, n = _judge(
            [{**u, 'slots': u['slots'] + ([{'must': True, 'options': []}] if eid in u['required'] else [])}
             for u in units],
            is_contract, lambda ex: _needs(ex) <= without, lambda ex: eid in _needs(ex))
        if status == 'stops':
            entry = {'status': 'essential', 'text': f"Needed: {name} cannot run without {label}."}
        elif status == 'changes':
            entry = {'status': 'used', 'text': (
                f"Without {label}, {_count(n, total, is_contract)} "
                f"{'is' if n == 1 else 'are'} left out." if n else
                f"Used by {_count(len(users), total, is_contract)}; without it that movement is left out "
                f"or another takes its place.")}
        else:
            entry = {'status': 'unused', 'text': f"Not used by {name}."}
        equipment.append({'id': eid, 'label': item.get('label') or eid, 'sessions': len(users), 'of': total,
                          'out': n, **entry})

    # ── Injuries ─────────────────────────────────────────────────────────────
    flags = loader.load_injury_flags()
    injuries = []
    for fid, flag in flags.items():
        def hit(ex, fid=fid):
            return bool(blockers.flag_hits(ex, [fid], flags))

        def usable(ex, flag=flag):
            # Both engines run a movement as written or not at all: a flag's
            # substitute (`modified_exercises`) fills an open slot of the
            # modality scheduler, never a contract's block or a named workout.
            return not hit(ex)
        # A slot whose own movement pattern the flag excludes is skipped
        # whatever it lists (selector._slot_injury_blocked).
        from .selector import _slot_injury_blocked
        excluded = set(flag.get('excluded_movement_patterns') or [])
        seen_by_flag = [{**u, 'slots': [
            {**sl, 'options': []} if sl.get('slot') and _slot_injury_blocked(sl['slot'], excluded) else sl
            for sl in u['slots']]} for u in units]
        status, n = _judge(seen_by_flag, is_contract, usable, hit, 'must_for_injury')
        touched = [u for u in units if any(hit(ex) for s in u['slots'] for ex in s['options'])]
        label = flag.get('name') or fid.replace('_', ' ')
        if status == 'stops':
            entry = {'status': 'blocks', 'text': f"{name} cannot run with {label} marked: "
                     f"it rules out a movement the track cannot leave out."
                     if is_contract else f"{name} cannot run with {label} marked: "
                     f"every named workout has a movement it rules out."}
        elif status == 'changes':
            entry = {'status': 'changes', 'text': (
                f"With {label} marked, {_count(n, total, is_contract)} "
                f"{'is' if n == 1 else 'are'} left out." if n else
                f"With {label} marked, {_count(len(touched), total, is_contract)} "
                f"{'takes' if len(touched) == 1 else 'take'} another movement.")}
        else:
            entry = {'status': 'none', 'text': f"Changes nothing in {name}."}
        injuries.append({'id': fid, 'name': label, 'sessions': len(touched), 'of': total, 'out': n, **entry})

    # ── Levels ───────────────────────────────────────────────────────────────
    levels = []
    for lv in _levels.order():
        if contract:
            fits = lv in (contract.get('training_levels') or [])
        else:
            fits = any(not u['levels'] or lv in u['levels'] for u in units) or bool(track.get('authored_level'))
        entry = {'id': lv, 'label': _levels.label(lv)}
        if fits:
            levels.append({**entry, 'status': 'written', 'text': f"{name} is written for this level."
                           if not track.get('authored_level') or lv == track['authored_level']
                           else f"{name} is done at a share of what is written at this level."})
            continue
        other = None
        for t in tracks:
            if t['id'] == track['id']:
                continue
            try:
                oc = load_contract(philosophy_id, t['id'])
            except ContractError:
                oc = None
            if oc and lv in (oc.get('training_levels') or []):
                other = t
                break
        if other:
            levels.append({**entry, 'status': 'other_track', 'track_id': other['id'],
                           'text': f"At this level {other.get('name', other['id'])} is the track for you."})
        else:
            levels.append({**entry, 'status': 'not_written', 'text': f"{name} is not written for this level."})

    # ── Days and minutes ─────────────────────────────────────────────────────
    days = minutes = None
    try:
        framework = loader.load_framework(track['phases'][0]['framework_id'])
    except (FileNotFoundError, KeyError, IndexError):
        framework = None
    if framework:
        exp, when = framework.get('expectations') or {}, framework.get('applicable_when') or {}
        days = {'written': exp.get('ideal_days_per_week'), 'min': when.get('days_per_week_min'),
                'max': when.get('days_per_week_max')}
        minutes = {'written': exp.get('ideal_session_minutes'), 'min': exp.get('min_session_minutes'),
                   'long': exp.get('ideal_long_session_minutes')}
    return {'philosophy_id': philosophy_id, 'track_id': track['id'], 'track_name': name, 'level': level,
            'engine': 'contract' if is_contract else 'template', 'units': total,
            'equipment': equipment, 'injuries': injuries, 'levels': levels, 'days': days, 'minutes': minutes,
            'fit': _fit(track, framework, name, contract, level)}


def _fit(track: dict, framework: dict | None, name: str, contract: dict | None = None,
         level: str | None = None) -> dict | None:
    """How the track can be fitted to each number of days a week
    (src/schedule_fit.py): for every count from 1 to 7 the ways it can run —
    `as_written` (with `refused` when it is under the track's least days),
    `compress` and `stretch` where they would change anything — each with the
    server's sentence. What the builder offers before the first generate."""
    from . import phases, schedule_fit
    if not framework:
        return None
    seq = phases.phase_sequence_for(track)
    when = framework.get('applicable_when') or {}
    least, most = when.get('days_per_week_min') or 1, when.get('days_per_week_max') or 7
    templated = schedule_fit.can_stretch(seq)
    written = max((len([d for d in w if d != 'rest']) for p in seq for w in p.get('week_templates') or []),
                  default=None) if templated else None
    by_days = {}
    for n in range(1, 8):
        options = []
        short = n < least
        if short:
            options.append({'mode': 'as_written', 'refused': True,
                            'text': f"{name} needs at least {least} training days a week as written."})
        elif n > most:
            options.append({'mode': 'as_written',
                            'text': f"Runs as written on the best spaced of your {n} days; the others stay rest days."})
        elif written and n < written:
            options.append({'mode': 'as_written',
                            'text': f"Runs as written, leaving out {written - n} of the week's {written} days."})
        else:
            options.append({'mode': 'as_written', 'text': 'Runs as written.'})
        # Compress and stretch change something only under the days the source trains.
        if short or (written and n < written):
            fix = schedule_fit.compress_fix(n)
            options.append({'mode': 'compress', 'text': fix['text'], 'note': fix['note']})
            stretch = schedule_fit.stretch_fix(seq, n, contract, least, level)
            if stretch:
                options.append({'mode': 'stretch', 'text': stretch['text'], 'note': stretch['note']})
        # More days than it trains: finishing sooner, only where the method says so.
        if not short and (n > most or (written and n > written) or contract):
            sooner = schedule_fit.condense_fix(seq, n, contract, min(n, most), level)
            if sooner:
                options.append({'mode': 'condense', 'text': sooner['text'], 'note': sooner['note']})
        by_days[str(n)] = options
    return {'least_days': least, 'most_days': most, 'written_days': written, 'by_days': by_days}


def summary(document: dict, constraints: dict) -> list[dict]:
    """The document against one athlete's choices: a `refusals.reason` for
    each choice that stops the track (the implement they lack that it needs,
    the flag they have that blocks it, a level it is not written for)."""
    have = set(constraints.get('equipment') or [])
    out = []
    missing = [e for e in document['equipment'] if e['status'] == 'essential' and e['id'] not in have]
    if missing:
        names = refusals.words([e['label'].lower() for e in missing])
        out.append(refusals.reason(
            'PROFILE_EQUIPMENT', f"{document['track_name']} needs {names}, which is not in your equipment.",
            cause='equipment', fix=f"Add {names} to your equipment.",
            patch={'equipment_add': [e['id'] for e in missing]}))
    blocking = [f for f in document['injuries'] if f['status'] == 'blocks'
                and f['id'] in (constraints.get('injury_flags') or [])]
    if blocking:
        names = refusals.words([f['name'] for f in blocking])
        out.append(refusals.reason(
            'PROFILE_INJURY', f"{document['track_name']} cannot run with {names} marked.", cause='injury',
            patch={'injury_flags_remove': [f['id'] for f in blocking]},
            fix=f"This track cannot run with {names} marked."))
    level = next((lv for lv in document['levels'] if lv['id'] == constraints.get('training_level')), None)
    if level and level['status'] != 'written':
        out.append(refusals.reason(
            'PROFILE_LEVEL', level['text'], cause='level',
            **({'patch': {'track_id': level['track_id']}, 'fix': level['text']}
               if level.get('track_id') else {})))
    return out
