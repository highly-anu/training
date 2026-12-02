"""Temporary changes: a constraint that holds for a period, inside one program.

An athlete travels for two weeks with one kettlebell, or rests a wrist for ten
days. The program's own `constraints` stay what it was built for; the change is
a dated entry beside them (`currentProgram.temporary_changes`) and the days of
its period are written again under `effective(base, changes)`. Only days from
the athlete's today on are ever rewritten, so `program_history.record_version`
carries the block on (`continued`) with every link behind the athlete.

Everything here is pure — no Flask, no database, no generator. The routes in
api.py generate the two tails (the program's own constraints and the period's)
and hand them over; `splice` writes the period's days, `unfit_sessions` names
what the method cannot run in the period, for which the athlete picks a
stand-in (or a rest day). Nothing names a package.

Known limits (docs/logic/temporary_changes.md): the days after a period are
kept as stored, so a training contract whose period changes how many sessions
of a module run reads its later forecasts a step out until the rest is rebuilt
(`after: rebuild_advised`); a profile change adopted during a period does not
reach the period's own days.
"""
from __future__ import annotations

import hashlib
from copy import deepcopy
from datetime import date, timedelta

from src.workout_matcher import DAY_NAMES, session_calendar_date

# What a period may change. `equipment` is the whole set for the period, so a
# change can take away (travel) or add (a visit to a full gym).
CHANGEABLE = ('equipment', 'injury_flags', 'days_per_week', 'session_time_minutes')
MAX_DAYS = 84
REST = 'rest'
KEEP = 'keep'


class Invalid(ValueError):
    """A request that cannot be a temporary change, in words for the athlete."""


def effective(base: dict, changes: dict) -> dict:
    """The program's constraints with the period's changes over them."""
    out = deepcopy(base or {})
    for key in CHANGEABLE:
        if key in (changes or {}):
            out[key] = deepcopy(changes[key])
    return out


def normalise(body: dict, today: date, program_end: date | None = None) -> dict:
    """`{from, until, changes}` checked: the period starts today or later,
    ends on or after its start (None: until the athlete ends it), and changes
    something. `days` or `weeks` say the length where `until` does not."""
    changes = {k: v for k, v in ((body or {}).get('changes') or {}).items() if k in CHANGEABLE}
    if not changes:
        raise Invalid('Say what changes: equipment, injuries, training days or session length.')
    for key in ('equipment', 'injury_flags'):
        if key in changes and not (isinstance(changes[key], list) and all(isinstance(x, str) for x in changes[key])):
            raise Invalid(f'{key} must be a list of ids.')
    for key, low, high in (('days_per_week', 1, 7), ('session_time_minutes', 10, 240)):
        if key in changes:
            value = changes[key]
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise Invalid(f'{key} must be a whole number from {low} to {high}.')
    start = _day(body.get('from')) or today
    if start < today:
        raise Invalid('A temporary change starts today or later; the days behind you stay as they were.')
    until = _day(body.get('until'))
    length = None
    if until is None:
        if body.get('weeks') is not None:
            length = _count(body['weeks'], 'weeks') * 7
        elif body.get('days') is not None:
            length = _count(body['days'], 'days')
        if length is not None:
            until = start + timedelta(days=length - 1)
    if until is not None:
        if until < start:
            raise Invalid('The period ends before it starts.')
        if (until - start).days + 1 > MAX_DAYS:
            raise Invalid(f'A temporary change lasts at most {MAX_DAYS // 7} weeks. '
                          'For longer, change your profile and rebuild the rest.')
    if program_end is not None and start > program_end:
        raise Invalid('The program ends before this period starts.')
    return {'from': start.isoformat(), 'until': until.isoformat() if until else None, 'changes': changes}


def change_id(user: str, change: dict, created_at: str) -> str:
    seed = f"{user}|{change['from']}|{change.get('until')}|{created_at}"
    return 't' + hashlib.sha256(seed.encode()).hexdigest()[:10]


# ── Where a period falls in the program ─────────────────────────────────────

def program_end(start_date: str, weeks: list) -> date | None:
    try:
        return date.fromisoformat(str(start_date)[:10]) + timedelta(days=len(weeks) * 7 - 1)
    except (ValueError, TypeError):
        return None


def week_index_of(start_date: str, day: str | date, count: int) -> int:
    """The array index of the week `day` falls in, held inside the program."""
    first = date.fromisoformat(str(start_date)[:10])
    at = day if isinstance(day, date) else date.fromisoformat(str(day)[:10])
    return max(0, min((at - first).days // 7, max(count - 1, 0)))


def in_period(day: str, change: dict) -> bool:
    return bool(day) and change['from'] <= day and (change.get('until') is None or day <= change['until'])


def period_days(start_date: str, weeks: list, change: dict, first_index: int = 0):
    """(week index, day name, date) for each day of the period, in order."""
    for wi in range(first_index, len(weeks)):
        for name in DAY_NAMES:
            day = session_calendar_date(start_date, wi, name)
            if in_period(day, change):
                yield wi, name, day


def live(changes: list | None, today: date) -> list:
    """The entries still in force or still ahead."""
    at = today.isoformat()
    return [c for c in changes or [] if c.get('until') is None or c['until'] >= at]


def overlapping(changes: list | None, change: dict, today: date) -> dict | None:
    """A live entry whose period meets this one's: one change at a time."""
    for other in live(changes, today):
        if other.get('id') == change.get('id'):
            continue
        a_end = change.get('until') or '9999-12-31'
        b_end = other.get('until') or '9999-12-31'
        if change['from'] <= b_end and other['from'] <= a_end:
            return other
    return None


# ── The request that builds the rest of the program ─────────────────────────

def tail_body(envelope: dict, week_index: int, recipe: dict | None) -> dict | None:
    """Generate's body for the weeks from `week_index` on, resuming each track
    in its own phase that week, with the program's own constraints — the
    server's reading of lib/programSource.tailResume. `recipe` is
    sharing.program_recipe(envelope): which methods and tracks. None when the
    program names no method."""
    if not recipe:
        return None
    program = envelope.get('currentProgram') or {}
    weeks = program.get('weeks') or []
    if not 0 <= week_index < len(weeks):
        return None
    week = weeks[week_index]
    constraints = deepcopy(program.get('constraints') or {})
    for key in ('module_progression_state', 'start_phase', 'training_phase', 'periodization_week', 'track_id'):
        constraints.pop(key, None)
    body: dict = {'num_weeks': len(weeks) - week_index, 'week_in_program': week_index + 1}
    if envelope.get('eventDate'):
        body['event_date'] = envelope['eventDate']
    lanes = recipe.get('lanes')
    if lanes:
        at = {l.get('lane_key'): l for l in week.get('lanes') or []}
        composed = {l.get('key'): l for l in (program.get('composition') or {}).get('lanes') or []}
        out = []
        for lane in lanes:
            key = next((k for k, c in composed.items()
                        if c.get('philosophy_id') == lane.get('philosophy_id')
                        and c.get('track_id') == lane.get('track_id')), None)
            here = at.get(key) or {}
            resumed = {k: v for k, v in lane.items() if k != 'start_phase'}
            if here.get('phase_id'):
                resumed['start_phase'] = here['phase_id']
                if here.get('week_in_phase'):
                    resumed['periodization_week'] = here['week_in_phase']
            out.append(resumed)
        body['lanes'] = out
    else:
        for key in ('philosophy_id', 'philosophy_ids', 'philosophy_weights'):
            if key in recipe:
                body[key] = recipe[key]
        track = week.get('track_id') or recipe.get('track_id')
        if track:
            constraints['track_id'] = track
        if week.get('phase_id'):
            constraints['start_phase'] = week['phase_id']
        elif week.get('phase'):
            constraints['training_phase'] = week['phase']
        constraints['periodization_week'] = week.get('week_in_phase') or 1
    body['constraints'] = constraints
    return body


# ── Writing the period's days ───────────────────────────────────────────────

def _signature(session: dict) -> tuple:
    arch = session.get('archetype') or {}
    return (session.get('modality'), arch.get('id'),
            tuple((ea.get('exercise') or {}).get('id') for ea in session.get('exercises') or []),
            tuple(_load_key(ea.get('load')) for ea in session.get('exercises') or []))


def _load_key(load) -> str:
    return repr(sorted((load or {}).items(), key=lambda kv: kv[0])) if isinstance(load, dict) else repr(load)


def changed_days(before_tail: list | None, after_tail: list, first_index: int,
                 start_date: str, change: dict) -> set[tuple[int, str]]:
    """The period's days the change plans differently: the tail built with the
    period's constraints against the one built with the program's own, so the
    athlete's swaps and whatever the generator does differently since the
    program was built are no part of it. With no comparison (`before_tail`
    None: the program as it stands no longer builds) every day of the period."""
    out: set[tuple[int, str]] = set()
    for offset, week in enumerate(after_tail):
        wi = first_index + offset
        base = (before_tail[offset].get('schedule') or {}) if before_tail and offset < len(before_tail) else None
        for name in DAY_NAMES:
            if not in_period(session_calendar_date(start_date, wi, name), change):
                continue
            new = (week.get('schedule') or {}).get(name) or []
            if base is None:
                out.add((wi, name))
                continue
            old = base.get(name) or []
            if [_signature(s) for s in old] != [_signature(s) for s in new]:
                out.add((wi, name))
    return out


def splice(weeks: list, after_tail: list, first_index: int, days: set[tuple[int, str]],
           mark: str | None) -> list:
    """The stored weeks with each of `days` taken from the period's tail, its
    sessions marked `temporary: <id>` (no mark for `None`: the method's own
    days, written again). Every other day is the stored one."""
    out = deepcopy(weeks)
    for wi, name in sorted(days, key=lambda d: (d[0], DAY_NAMES.index(d[1]))):
        offset = wi - first_index
        if not 0 <= offset < len(after_tail) or wi >= len(out):
            continue
        sessions = deepcopy((after_tail[offset].get('schedule') or {}).get(name) or [])
        for session in sessions:
            if mark:
                session['temporary'] = mark
        schedule = out[wi].setdefault('schedule', {})
        if sessions:
            schedule[name] = sessions
        else:
            schedule.pop(name, None)
    return out


def key_of(week_index: int, day: str, index: int) -> str:
    """A session of the stored program, by array index (never week_number)."""
    return f'{week_index}-{day}-{index}'


def _gaps(session: dict) -> list[dict]:
    """The slots of a session nothing fills, with why."""
    out = []
    for ea in session.get('exercises') or []:
        if ea.get('exercise') is not None:
            continue
        blocked = ea.get('blocked_by') or {}
        if blocked or ea.get('coverage_gap') or ea.get('equipment_gap'):
            out.append(blocked or {'cause': 'equipment' if ea.get('equipment_gap') else 'coverage'})
    return out


def unfit_sessions(weeks: list, after_tail: list | None, first_index: int, start_date: str,
                   change: dict, refusal: str | None = None, reason_for=None) -> list[dict]:
    """The stored sessions of the period the method cannot run under the
    change: all of them when the period's tail was refused (`refusal`: why),
    else each whose day lost it though the days a week did not change, and
    each the tail leaves with a slot nothing fills that the stored one had."""
    out = []
    days_changed = 'days_per_week' in (change.get('changes') or {})
    for wi, name, day in period_days(start_date, weeks, change, first_index):
        stored = (weeks[wi].get('schedule') or {}).get(name) or []
        new = None
        if after_tail is not None and 0 <= wi - first_index < len(after_tail):
            new = (after_tail[wi - first_index].get('schedule') or {}).get(name) or []
        for si, session in enumerate(stored):
            if session.get('added'):
                continue
            reason = None
            if new is None:
                # Its own reason where it has one (`reason_for`: what this
                # session needs that the period lacks), else the method's.
                reason = (reason_for(session) if reason_for else None) \
                    or refusal or 'The method cannot run with these settings.'
            elif si >= len(new):
                if not days_changed:
                    reason = 'Nothing the method writes for this day fits the period.'
            else:
                gaps = _gaps(new[si])
                if gaps and len(gaps) > len(_gaps(session)):
                    reason = _gap_words(gaps)
                elif new[si].get('substituted_for'):
                    reason = 'The method has no session of this kind that fits the period.'
            if reason:
                arch = session.get('archetype') or {}
                out.append({'key': key_of(wi, name, si), 'weekIndex': wi, 'day': name, 'index': si,
                            'date': day, 'name': arch.get('name') or session.get('modality') or 'Session',
                            'modality': session.get('modality'),
                            'minutes': arch.get('duration_estimate_minutes'),
                            'reason': reason, 'canKeep': new is not None and si < len(new)})
    return out


def session_reason(session: dict, period: dict, base: dict, catalog: dict, labels: dict | None = None) -> str | None:
    """Why this session cannot run in the period, read off its own movements:
    equipment they need that the period lacks, else a movement an injury of
    the period rules out. None when neither says (the days, the minutes: the
    method's own reason then stands). `catalog`: exercise id → exercise."""
    labels = labels or {}
    have = set(period.get('equipment') or []) | {'none', 'open_space'}
    had = set(base.get('equipment') or []) | {'none', 'open_space'}
    flags = [f for f in period.get('injury_flags') or [] if f not in (base.get('injury_flags') or [])]
    missing: list[str] = []
    ruled: list[tuple[str, str]] = []
    for ea in session.get('exercises') or []:
        stored = ea.get('exercise') or {}
        exercise = catalog.get(stored.get('id')) or stored
        for item in exercise.get('equipment') or []:
            if item not in have and item in had and item not in missing:
                missing.append(item)
        for flag in flags:
            if flag in (exercise.get('contraindicated_with') or []):
                ruled.append((flag, exercise.get('name') or stored.get('name') or 'a movement'))
    if missing:
        return f"Needs {_listed([labels.get(e, e.replace('_', ' ')).lower() for e in missing])}, " \
               'which you will not have.'
    if ruled:
        flag, name = ruled[0]
        more = len({n for _, n in ruled}) - 1
        also = f' and {more} more' if more > 0 else ''
        return f"{labels.get(flag, flag.replace('_', ' ')).capitalize()} rules out {name}{also}."
    return None


def days_after(start_date: str, weeks: list, until: str, others: list | None = None) -> set[tuple[int, str]]:
    """Every day of the program after `until` that no other live period
    covers: what a rebuild after a period may write."""
    out = set()
    for wi in range(len(weeks)):
        for name in DAY_NAMES:
            day = session_calendar_date(start_date, wi, name)
            if day and day > until and not any(in_period(day, o) for o in others or []):
                out.add((wi, name))
    return out


def module_counts(week: dict, start_date: str, week_index: int, until: str) -> dict[str, int]:
    """How many advancing sessions of each contract module a week places on
    days up to `until`: what a rebuild from the day after must not count."""
    out: dict[str, int] = {}
    for name in DAY_NAMES:
        if session_calendar_date(start_date, week_index, name) > until:
            continue
        for session in (week.get('schedule') or {}).get(name) or []:
            if session.get('test'):
                continue
            for module in session.get('modules') or []:
                if not module.get('deload', session.get('is_deload')):
                    out[module.get('id')] = out.get(module.get('id'), 0) + 1
    return out


def through_period(weeks: list, start_date: str, first: str, until: str) -> list:
    """The weeks cut to the days from `first` to `until`, numbered by array
    index — what `training_contract.confirmed_state` walks to forecast where
    a period leaves each module."""
    out = []
    for wi, week in enumerate(weeks):
        schedule = {name: deepcopy(sessions) for name, sessions in (week.get('schedule') or {}).items()
                    if first <= session_calendar_date(start_date, wi, name) <= until}
        if schedule:
            out.append({'week_number': wi, 'schedule': schedule})
    return out


def _gap_words(gaps: list[dict]) -> str:
    causes = {g.get('cause') for g in gaps}
    n = len(gaps)
    what = 'One movement has' if n == 1 else f'{n} movements have'
    if causes == {'equipment'}:
        return f'{what} nothing that fits the equipment of the period.'
    if causes == {'injury'}:
        return f'{what} nothing that fits the injuries of the period.'
    return f'{what} nothing that fits the period.'


def apply_choices(weeks: list, unfit: list[dict], choices: dict, stand_ins: dict, mark: str) -> list:
    """The spliced weeks with the athlete's answer for each unfit session:
    `rest` takes it off its day, `keep` leaves what the splice wrote (the
    period's version, or the stored session when the period has none), an
    archetype id puts `stand_ins[key]` — a session already filled — in its
    place, marked `stands_in_for`. Highest index first, so a removal never
    moves a session another answer names."""
    out = deepcopy(weeks)
    for item in sorted(unfit, key=lambda u: (u['weekIndex'], DAY_NAMES.index(u['day']), -u['index'])):
        choice = choices.get(item['key'])
        if choice in (None, KEEP):
            continue
        schedule = out[item['weekIndex']].setdefault('schedule', {})
        original = (weeks[item['weekIndex']].get('schedule') or {}).get(item['day']) or []
        sessions = list(schedule.get(item['day']) or [])
        if not sessions and item['index'] < len(original) and not item.get('canKeep'):
            # A refused period wrote nothing: the answer is on the stored day.
            sessions = deepcopy(original)
        present = item['index'] < len(sessions)
        if choice == REST:
            if present:
                sessions.pop(item['index'])
        else:
            session = deepcopy(stand_ins[item['key']])
            session.pop('added', None)   # it stands in for a planned session: it counts as one
            session['temporary'] = mark
            session['stands_in_for'] = {'archetype_id': ((original[item['index']].get('archetype') or {}).get('id')
                                                         if item['index'] < len(original) else None),
                                        'name': item['name']}
            if present:
                sessions[item['index']] = session
            else:
                sessions.append(session)   # the period's tail dropped it from the day
        if sessions:
            schedule[item['day']] = sessions
        else:
            schedule.pop(item['day'], None)
    return out


def missing_choices(unfit: list[dict], choices: dict) -> list[str]:
    return [u['key'] for u in unfit if not (choices or {}).get(u['key'])]


# ── What changed, and how it is said ────────────────────────────────────────

def changed_sessions(before: list, after: list, start_date: str, change: dict) -> list[dict]:
    """Each session of the period that differs between the stored weeks and
    the spliced ones: `{key, date, day, weekIndex, before, after, change}`."""
    out = []
    for wi, name, day in period_days(start_date, before, change):
        old = (before[wi].get('schedule') or {}).get(name) or []
        new = (after[wi].get('schedule') or {}).get(name) or [] if wi < len(after) else []
        for si in range(max(len(old), len(new))):
            a = old[si] if si < len(old) else None
            b = new[si] if si < len(new) else None
            if a is not None and b is not None and _signature(a) == _signature(b) \
                    and not b.get('stands_in_for'):
                continue
            kind = ('removed' if b is None else 'added' if a is None
                    else 'stand_in' if b.get('stands_in_for')
                    else 'session' if (a.get('archetype') or {}).get('id') != (b.get('archetype') or {}).get('id')
                    else 'exercises')
            out.append({'key': key_of(wi, name, si), 'weekIndex': wi, 'day': name, 'date': day,
                        'before': _name(a), 'after': _name(b), 'change': kind})
    return out


def _name(session: dict | None) -> str | None:
    if session is None:
        return None
    return (session.get('archetype') or {}).get('name') or session.get('modality')


def planned_count(weeks: list, start_date: str, change: dict) -> int:
    return sum(len((weeks[wi].get('schedule') or {}).get(name) or [])
               for wi, name, _ in period_days(start_date, weeks, change))


def describe(change: dict, base: dict, labels: dict | None = None) -> str:
    """One line for a change: what, then until when ("No barbell, rack ·
    4 days a week · until 16 Dec"). `labels`: equipment and injury names."""
    labels = labels or {}
    changes = change.get('changes') or {}
    parts = []
    if 'equipment' in changes:
        had = [e for e in base.get('equipment') or [] if e not in ('open_space', 'none')]
        now = [e for e in changes['equipment'] if e not in ('open_space', 'none')]
        gone = [e for e in had if e not in now]
        new = [e for e in now if e not in had]
        if not now:
            parts.append('No equipment')
        elif gone and len(now) <= 2:
            parts.append(_listed([labels.get(e, e) for e in now]) + ' only')
        elif gone:
            parts.append('No ' + _listed([labels.get(e, e).lower() for e in gone]))
        if new and not (gone and len(now) <= 2):
            parts.append('With ' + _listed([labels.get(e, e).lower() for e in new]))
    if 'injury_flags' in changes:
        had = set(base.get('injury_flags') or [])
        new = [f for f in changes['injury_flags'] if f not in had]
        gone = [f for f in had if f not in changes['injury_flags']]
        if new:
            parts.append(_listed([labels.get(f, f.replace('_', ' ')).capitalize() for f in new]))
        if gone:
            parts.append('Without ' + _listed([labels.get(f, f.replace('_', ' ')).lower() for f in sorted(gone)]))
    if 'days_per_week' in changes:
        n = changes['days_per_week']
        parts.append(f"{n} day{'s' if n != 1 else ''} a week")
    if 'session_time_minutes' in changes:
        parts.append(f"{changes['session_time_minutes']} min sessions")
    what = ' · '.join(parts) or 'Changed settings'
    return f'{what} · {period_words(change)}'


def period_words(change: dict) -> str:
    if not change.get('until'):
        return 'until you end it'
    return 'until ' + _short(change['until'])


def _listed(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 2:
        return ' and '.join(items)
    return f"{items[0]}, {items[1]} and {len(items) - 2} more"


def _short(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.day} {d.strftime('%b')}"


def _day(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise Invalid('Dates are written YYYY-MM-DD.') from None


def _count(value, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise Invalid(f'{name} must be a whole number of at least 1.')
    return value


# ── A training contract after the period ────────────────────────────────────

def contract_drift(before: list, after: list) -> bool:
    """Whether the spliced weeks run a contract module's sessions in another
    number or order than the stored ones: the days after the period then
    forecast from a step the period no longer reaches, and the rest wants a
    rebuild once the period is over (`after: rebuild_advised`)."""
    def steps(weeks):
        out: dict[str, list] = {}
        for week in weeks:
            schedule = week.get('schedule') or {}
            for name in DAY_NAMES:
                for session in schedule.get(name) or []:
                    for module in session.get('modules') or []:
                        if module.get('deload', session.get('is_deload')):
                            continue
                        out.setdefault(module.get('id'), []).append(module.get('forecast_step'))
        return out
    return steps(before) != steps(after)
