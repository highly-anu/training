"""Fitting a program to the days an athlete has (roadmap 28, steps 4–6).

`constraints.schedule_fit: {mode}` says how a method written for more days a
week than the athlete trains is run:

    as_written   the default, and what an absent key means: fewer days than the
                 method's least is refused (with compress offered as a fix)
    compress     the same weeks on fewer days: sessions share a day where the
                 method and the athlete's minutes allow, and what cannot is cut
                 — cheapest first, each cut said in the program's compromises

    stretch      every written session kept, in order, on the days there are,
                 over more weeks (never with an event date)

    condense     every written session, in order, on more days a week than
                 written, so it ends sooner — only where the method says it may
                 (`schedule_fit.condense.max_days` on its frameworks; none
                 declared, it runs as written); never with an event date

Compress is two mechanisms, one for each engine:

  * a **templated** week folds a day it would drop into a day it keeps, as one
    more piece of that day's session (`fold`, called by week_template.plan_week);
    a piece the day's minutes do not hold is left out, as any piece is;
  * a **contract** takes the composition's ladder for one track
    (`compress_contract`): modules already share a day where the placement
    allows; past that, optional work goes, then one weekly session of the
    module that runs most, then the weekly volume. A cut that breaks the
    track's own phase rules is undone and never made again. The cuts are
    applied to the contract's data (composition.derived_contract), so the
    engine and its verifier read one contract, and recorded on the program
    (`training_contract.cuts`) so every later reader derives the same one
    (`contract_as_run`).

A track may say what it allows (`schedule_fit.compress` on its framework:
`merge` — the category pairs that may share a day; `never` — categories that
are left out rather than merged). Where a source is silent the defaults here
apply, and are the app's invention, not the method's.

Pure but for the `attempt` callbacks it is handed.
"""
from __future__ import annotations

from copy import deepcopy

MODES = ('as_written', 'compress', 'stretch', 'condense')
# A templated day takes at most this many of the week's own workouts.
MAX_PIECES = 2
_LADDER_STEPS = 24


def mode(constraints: dict | None) -> str:
    """The fit the request asks for; anything unknown is `as_written`."""
    asked = ((constraints or {}).get('schedule_fit') or {})
    asked = asked.get('mode') if isinstance(asked, dict) else asked
    return asked if asked in MODES else 'as_written'


def compress_fix(days: int) -> dict:
    """The alternative a days refusal offers beside "train more days"."""
    return {'text': f"Compress it into your {days} day{'' if days == 1 else 's'}.",
            'note': 'Sessions share a day where they can, and what cannot fit is left out; the preview says which.',
            'patch': {'schedule_fit': {'mode': 'compress'}}}


# ── Templates ────────────────────────────────────────────────────────────────

def _may_share(a: list, b: list, rules: dict) -> bool:
    """Whether a day of categories `a` may take the categories `b`."""
    never = set(rules.get('never') or [])
    if never & set(a) or never & set(b):
        return False
    pairs = rules.get('merge')
    if pairs is None:
        # The source says nothing: two different kinds of day may share one;
        # the same kind twice in a day is not a day the source would write.
        return not set(a) & set(b)
    allowed = {frozenset(p) for p in pairs}
    return all(frozenset((x, y)) in allowed for x in a for y in b)


def fold(kept: list, dropped: list, rules: dict | None, categories: dict) -> tuple[list, list, list]:
    """A templated week's dropped days folded into the days it keeps.

    `kept` and `dropped` are [(weekday position, spec)] (week_template's);
    `rules` the framework's `schedule_fit.compress`. Each dropped day goes to
    the kept day with the fewest pieces that may take it (the nearest in the
    week on a tie), as more pieces after that day's own. Returns (kept with
    the merged specs, [(taken day's name, host day's name)], the days still
    left out as [(position, spec)])."""
    rules = rules or {}
    kept = [(pos, {**spec, 'categories': list(spec['categories'])}) for pos, spec in kept]
    merged, left = [], []

    def name(cats):
        return ' + '.join(categories.get(c, {}).get('name', c) for c in cats)

    for pos, spec in dropped:
        hosts = [k for k, (_, host) in enumerate(kept)
                 if len(host['categories']) + len(spec['categories']) <= MAX_PIECES
                 and _may_share(host['categories'], spec['categories'], rules)]
        if not hosts:
            left.append((pos, spec))
            continue
        k = min(hosts, key=lambda k: (len(kept[k][1]['categories']), abs(kept[k][0] - pos), kept[k][0]))
        host_pos, host = kept[k]
        merged.append((name(spec['categories']), name(host['categories'])))
        kept[k] = (host_pos, {**host, 'categories': host['categories'] + list(spec['categories']),
                              'folded': list(host.get('folded') or []) + list(spec['categories'])})
    return kept, merged, left


# ── Contracts ────────────────────────────────────────────────────────────────

NO_CUTS = {'optional': False, 'volume': 1.0, 'exposures': {}}


def _derive(contract: dict, cuts: dict, days: int) -> dict:
    """The contract with `cuts` applied, for `days` a week. A module that
    declares its weekly sessions by days (`exposures_by_days`) and none for
    this few takes its smallest table entry: under compress too few days is a
    reason to cut, not to refuse."""
    from .composition import derived_contract
    c = deepcopy(contract)
    for m in c['modules']:
        by_days = m.get('exposures_by_days')
        if by_days:
            counts = {int(k): v for k, v in by_days.items()}
            if days < min(counts):
                m['exposures_per_week'] = counts[min(counts)]
                del m['exposures_by_days']
    return derived_contract(c, cuts, days)


def _next_cut(contract: dict, cuts: dict, days: int, blocked: set) -> tuple | None:
    """The next rung: optional work; then, while the track's essential
    sessions outnumber the days, a session of the module that runs most; else
    the weekly volume; else a session again."""
    from .composition import _VOLUME_FLOOR, _VOLUME_STEP, _exposures
    current = _derive(contract, cuts, days)
    modules = current['modules']
    if not cuts['optional'] and ('optional', None) not in blocked and any(m.get('optional') for m in modules):
        return ('optional', None)
    essential = [m for m in modules if not m.get('optional')]
    cuttable = sorted((m for m in essential if _exposures(m) > 1 and m['id'] != current.get('test_module')
                       and ('exposures', m['id']) not in blocked),
                      key=lambda m: (-_exposures(m), m['id']))
    volume = (('volume', None) not in blocked and cuts['volume'] * _VOLUME_STEP >= _VOLUME_FLOOR - 1e-9
              and any(m['progression']['model'] == 'weekly_volume' for m in essential))
    over = sum(_exposures(m) for m in essential) > days
    if cuttable and (over or not volume):
        return ('exposures', cuttable[0]['id'])
    if volume:
        return ('volume', None)
    return ('exposures', cuttable[0]['id']) if cuttable else None


def compress_contract(contract: dict, days: int, attempt, error) -> tuple[dict, dict]:
    """The track's program on `days` a week, cut as little as it takes.

    `attempt(contract)` builds the program from a (cut) contract and raises
    `error` (ContractError) when it cannot: for the days or minutes
    (`cause` days or minutes) another cut is made; for anything else the last
    cut broke one of the track's own rules, and is undone and blocked.
    Returns (program, cuts); raises the last days refusal when no cut is left."""
    from .composition import _VOLUME_STEP
    cuts = deepcopy(NO_CUTS)
    blocked: set = set()
    history: list = []
    last = None
    for _ in range(_LADDER_STEPS):
        try:
            return attempt(_derive(contract, cuts, days)), cuts
        except error as exc:
            if getattr(exc, 'cause', None) not in ('days', 'minutes'):
                if not history:
                    raise
                kind, mid, before = history.pop()
                cuts = before
                blocked.add((kind, mid))
            else:
                last = exc
        step = _next_cut(contract, cuts, days, blocked)
        if step is None:
            break
        kind, mid = step
        history.append((kind, mid, deepcopy(cuts)))
        if kind == 'optional':
            cuts['optional'] = True
        elif kind == 'volume':
            cuts['volume'] = round(cuts['volume'] * _VOLUME_STEP, 4)
        else:
            cuts['exposures'][mid] = cuts['exposures'].get(mid, 0) + 1
    if last is None:
        raise error('No way to fit this track on the days was found.', cause='days')
    raise last


def cut_costs(contract: dict, cuts: dict, days: int) -> list[dict]:
    """What a contract's cuts cost, in words: [{kind, text}]."""
    out = []
    on = f"to fit your {days} day{'' if days == 1 else 's'}"
    if cuts.get('optional'):
        names = [m.get('name', m['id']) for m in contract['modules'] if m.get('optional')]
        out.append({'kind': 'left_out', 'text': f"Optional work ({', '.join(names)}) is left out {on}."})
    names = {m['id']: m.get('name', m['id']) for m in contract['modules']}
    for mid, n in (cuts.get('exposures') or {}).items():
        if n:
            out.append({'kind': 'cut_session',
                        'text': f"{names.get(mid, mid)}: {n} session{'s' if n > 1 else ''} a week fewer than "
                                f"the method's, {on}."})
    if cuts.get('volume', 1.0) != 1.0:
        out.append({'kind': 'volume',
                    'text': f"The weekly volume runs at {round(cuts['volume'] * 100):g} % of the method's, {on}."})
    return out


def has_cuts(cuts: dict | None) -> bool:
    return bool(cuts) and (bool(cuts.get('optional')) or cuts.get('volume', 1.0) != 1.0
                           or any((cuts.get('exposures') or {}).values()))


def contract_as_run(program: dict, contract: dict | None) -> dict | None:
    """The contract a stored program was built from: the installed one with
    the cuts the program records (`training_contract.cuts`). Every reader that
    checks a program against its contract goes through this."""
    record = (program or {}).get('training_contract') or {}
    cuts = record.get('cuts')
    if contract is None or not has_cuts(cuts):
        return contract
    return _derive(contract, {**deepcopy(NO_CUTS), **cuts}, int(record.get('days') or 7))


# ── Stretch ──────────────────────────────────────────────────────────────────
#
# Every written session kept, on the days the athlete has, over more weeks. A
# templated phase is one ordered run of its written training days (its week
# templates, taken in order and repeating as the phase does), laid so many a
# week: the phase's weeks grow, and its templates, tests and length are the
# stretched phase's from then on — nothing downstream knows the difference.
# Phases stay week-aligned: each starts on a new week.
#
# A contract track is stretched another way, after it is built (below).

# Where a stretched week's days sit when the athlete names no days of their own.
_SPREAD = {1: [1], 2: [1, 4], 3: [1, 3, 5], 4: [1, 2, 4, 5], 5: [1, 2, 3, 5, 6], 6: [1, 2, 3, 4, 5, 6],
           7: [1, 2, 3, 4, 5, 6, 7]}
_REST = 'rest'


def _written_weeks(phase: dict) -> list[list]:
    """The phase's weeks as written: its templates in order, repeating."""
    templates = phase.get('week_templates') or []
    return [templates[k % len(templates)] for k in range(int(phase.get('weeks') or 1))] if templates else []


def _training(week: list) -> list:
    return [d for d in week if d != _REST]


def can_stretch(phase_sequence: list, contract: dict | None = None) -> bool:
    """Whether the track can be stretched: every phase written week by week
    (laid out before it is built), or a training contract (re-laid after)."""
    if not phase_sequence:
        return False
    if contract:
        return True
    if not all(p.get('week_templates') for p in phase_sequence):
        return False
    # A week laid out by hand runs on its own days, and its steps and lighter
    # weeks count the weeks as laid (`fixed_days`): never re-laid.
    from . import loader
    for p in phase_sequence:
        try:
            if loader.load_framework(p.get('framework_id')).get('fixed_days'):
                return False
        except (FileNotFoundError, TypeError):
            continue
    return True


def stretch_phase(phase: dict, days: int, condense: bool = False) -> dict:
    """The phase on `days` a week: unchanged when no written week trains more,
    else its training days in order, `days` to a week, with `written_weeks`
    (what it was) and any test's numbered week moved to the week that now
    holds that written week's last day. `condense` is the other way: laid on
    more days than its weeks train (unchanged when none trains fewer)."""
    written = _written_weeks(phase)
    days = max(1, min(int(days), 7))
    if not written:
        return phase
    if condense and min(len(_training(w)) for w in written) >= days:
        return phase
    if not condense and max(len(_training(w)) for w in written) <= days:
        return phase
    run = [d for w in written for d in _training(w)]
    weeks = []
    for k in range(0, len(run), days):
        chunk = run[k:k + days]
        week = [_REST] * 7
        for position, day in zip(_SPREAD[len(chunk)], chunk):
            week[position - 1] = day
        weeks.append(week)
    out = {**phase, 'weeks': len(weeks), 'week_templates': weeks, 'drop_order': [],
           'written_weeks': len(written)}
    if phase.get('tests'):
        ends, total = [], 0
        for w in written:
            total += len(_training(w))
            ends.append(max(1, -(-total // days)))     # the stretched week its last day falls in
        tests = []
        for t in phase['tests']:
            if isinstance(t.get('week'), int) and 1 <= t['week'] <= len(ends):
                t = {**t, 'week': ends[t['week'] - 1]}
            tests.append(t)
        out['tests'] = tests
    return out


def stretch_phases(phase_sequence: list, days: int, condense: bool = False) -> tuple[list, dict | None]:
    """The track stretched (or condensed) onto `days` a week, and what that cost
    (None when nothing changed): {written_weeks, weeks, phases: [{phase_id, name,
    written_weeks, weeks}]}."""
    out = [stretch_phase(p, days, condense) for p in phase_sequence]
    changed = [(p, q) for p, q in zip(phase_sequence, out) if q is not p]
    if not changed:
        return list(phase_sequence), None
    return out, {
        'written_weeks': sum(int(p.get('weeks') or 1) for p in phase_sequence),
        'weeks': sum(int(p.get('weeks') or 1) for p in out),
        'phases': [{'phase_id': p.get('phase_id'), 'name': p.get('name') or p.get('phase_id'),
                    'written_weeks': int(p.get('weeks') or 1), 'weeks': int(q['weeks'])} for p, q in changed]}


def stretched_weeks(written: list, stretched: list, start_phase: str | None, num_weeks: int, days: int) -> int:
    """How many calendar weeks `num_weeks` written weeks take, from the start
    phase: whole phases as stretched, a phase cut short by the days its first
    weeks hold, and weeks past the track's end at the last phase's rate."""
    ids = [p.get('phase_id') for p in written]
    at = ids.index(start_phase) if start_phase in ids else 0
    left, total = int(num_weeks), 0
    for p, q in zip(written[at:], stretched[at:]):
        own = int(p.get('weeks') or 1)
        if left >= own:
            total += int(q.get('weeks') or 1)
            left -= own
        else:
            if q is p:
                total += left
            else:
                held = sum(len(_training(w)) for w in _written_weeks(p)[:left])
                total += max(1, -(-held // max(1, days)))
            left = 0
        if left <= 0:
            return total
    last_w, last_s = written[-1], stretched[-1]
    rate = int(last_s.get('weeks') or 1) / max(1, int(last_w.get('weeks') or 1))
    return total + max(1, -(-int(left * rate * 1000) // 1000))


def stretch_fix(phase_sequence: list, days: int, contract: dict | None = None,
                least: int | None = None, level: str | None = None) -> dict | None:
    """The alternative a days refusal offers when the track can be stretched."""
    if not can_stretch(phase_sequence, contract):
        return None
    if contract:
        _, cost = stretch_contract_phases(phase_sequence, contract, least or 1, days, level)
    else:
        _, cost = stretch_phases(phase_sequence, days)
    if not cost:
        return None
    return {'text': f"Stretch it over {cost['weeks']} weeks instead of {cost['written_weeks']}.",
            'note': f"Every session is kept, in order, on your {days} day{'' if days == 1 else 's'} a week; "
                    'the program ends later.',
            'patch': {'schedule_fit': {'mode': 'stretch'}}}


def stretch_cost_text(cost: dict, days: int) -> str:
    return (f"Stretched onto {days} training day{'' if days == 1 else 's'} a week: every written session is kept, "
            f"in order, over {cost['weeks']} weeks instead of {cost['written_weeks']}.")


def counted_in_calendar_weeks(constraints: dict | None) -> bool:
    """Whether the request's `num_weeks` and week positions already speak the
    stretched program's own weeks (a rebuild of a stretched program: its
    stored `schedule_fit.counted` is `calendar`) rather than the method's."""
    fit = (constraints or {}).get('schedule_fit')
    return isinstance(fit, dict) and fit.get('counted') == 'calendar'


# ── Stretch, contract tracks ─────────────────────────────────────────────────
#
# A contract's deloads, periods and volume ramps count the method's weeks, and
# its sessions are placed a whole week at a time. So a contract is stretched
# after it is built: the program is generated exactly as written (on the least
# days the track is written for), and its sessions are then laid, in order, on
# the days the athlete has — `relay`. Every session is the written one, with
# the written week's loads, deload and cycle position; only its day and its
# calendar week differ. Each session keeps where it was written
# (`written: {week, day}`) and the program its written weeks, so a reader that
# checks the program against its contract reads it back as written
# (`as_written_view`). Phases stay week-aligned: each starts on a new week.

def contract_sessions(contract: dict, phase_id: str | None, days: int, level: str | None = None) -> int:
    """How many sessions a written week of the contract holds in a phase on
    `days` a week (its essential modules' exposures; modules share a day past
    `days`): what the estimates of a stretched program's length are made of."""
    total = 0
    for m in contract.get('modules') or []:
        if m.get('optional') or m.get('when_mastered'):
            continue
        if level and m.get('training_levels') and level not in m['training_levels']:
            continue
        if m.get('phases') and phase_id not in m['phases']:
            continue
        n = (m.get('exposures_by_phase') or {}).get(phase_id)
        if n is None:
            by_days = {int(k): v for k, v in (m.get('exposures_by_days') or {}).items()}
            fitting = [k for k in by_days if k <= days]
            n = by_days[max(fitting)] if fitting else m.get('exposures_per_week') or 1
        total += n
    return max(1, min(total, days))


def stretch_contract_phases(phase_sequence: list, contract: dict, least: int, days: int,
                            level: str | None = None, condense: bool = False) -> tuple[list, dict | None]:
    """The track's phases with the weeks a stretched program takes (an
    estimate before it is built: optional work can add a session), and the
    cost as `stretch_phases` says it. None when the days are enough.
    `condense`: built on `least` days and laid on `days` (more), fewer weeks."""
    days = max(1, int(days))
    if not condense and days >= least:
        return list(phase_sequence), None
    out, changed = [], []
    for p in phase_sequence:
        written = int(p.get('weeks') or 1)
        per_week = contract_sessions(contract, p.get('phase_id'), least, level)
        laid = -(-written * per_week // days)
        weeks = min(written, max(1, laid)) if condense else max(written, laid)
        q = {**p, 'weeks': weeks, 'written_weeks': written} if weeks != written else p
        out.append(q)
        if q is not p:
            changed.append({'phase_id': p.get('phase_id'), 'name': p.get('name') or p.get('phase_id'),
                            'written_weeks': written, 'weeks': weeks})
    if not changed:
        return list(phase_sequence), None
    return out, {'written_weeks': sum(int(p.get('weeks') or 1) for p in phase_sequence),
                 'weeks': sum(int(p.get('weeks') or 1) for p in out), 'phases': changed}


def written_position(contract: dict, phase: dict, least: int, days: int, calendar_week: int,
                     level: str | None = None) -> int:
    """The written week of a phase that a stretched program's calendar week
    falls in (a rebuild of its rest starts the method's clock there)."""
    per_week = contract_sessions(contract, phase.get('phase_id'), least, level)
    done = max(0, int(calendar_week) - 1) * max(1, int(days))
    return max(1, min(int(phase.get('weeks') or 1), done // per_week + 1))


def relay(program: dict, days: int, pool: list | None = None, first_week_number: int = 1,
          first_week_in_phase: int = 1) -> dict:
    """A program built as written, its sessions laid in order on `days` a week.

    `pool` is the weekdays to use (the athlete's own when they name enough,
    else an even spread). Returns a new program: calendar weeks numbered from
    `first_week_number`, each phase starting a new week (the first phase's
    `week_in_phase` from `first_week_in_phase`), every session with `written:
    {week, day}`, and `written_weeks` — each written week's own fields, for
    `as_written_view`."""
    days = max(1, min(int(days), 7))
    pool = sorted(pool)[:days] if pool and len(pool) >= days else list(_SPREAD[days])
    runs: list[list] = []        # one a phase: [(written week, day, session)]
    for week in program.get('weeks') or []:
        if not runs or runs[-1][0][0].get('phase_id') != week.get('phase_id'):
            runs.append([])
        for day in sorted(week.get('schedule') or {}):
            for session in week['schedule'][day]:
                runs[-1].append((week, day, session))
        if not runs[-1]:
            runs.pop()
    weeks, number = [], int(first_week_number)
    for r, run in enumerate(runs):
        in_phase = int(first_week_in_phase) if r == 0 else 1
        noted: set = set()
        for k in range(0, len(run), days):
            chunk = run[k:k + days]
            first = chunk[0][0]
            schedule = {}
            for weekday, (written, day, session) in zip(pool, chunk):
                schedule[weekday] = [{**session, 'written': {'week': written['week_number'], 'day': day}}]
            out = {'week_number': number, 'week_in_phase': in_phase, 'schedule': schedule,
                   'is_deload': all(s.get('is_deload') for _, _, s in chunk),
                   **{key: first[key] for key in ('phase', 'phase_id', 'phase_name', 'track_id', 'framework')
                      if key in first}}
            # What a written week left out is said where that week begins.
            for written, _, _ in chunk:
                if written['week_number'] in noted:
                    continue
                noted.add(written['week_number'])
                for key in ('modules_skipped', 'tests_skipped'):
                    if written.get(key):
                        out[key] = list(out.get(key) or []) + list(written[key])
            weeks.append(out)
            number += 1
            in_phase += 1
    meta = [{k: v for k, v in week.items() if k != 'schedule'} for week in program.get('weeks') or []]
    return {**program, 'weeks': weeks, 'written_weeks': meta}


def as_written_view(program: dict) -> dict:
    """A stretched contract program as it was written: its sessions back in
    their written weeks and days. A program that was not re-laid is itself."""
    meta = program.get('written_weeks')
    if not meta:
        return program
    by_number = {m['week_number']: {**m, 'schedule': {}} for m in meta}
    for week in program.get('weeks') or []:
        for sessions in (week.get('schedule') or {}).values():
            for session in sessions:
                at = session.get('written') or {}
                home = by_number.get(at.get('week'))
                if home is not None:
                    home['schedule'].setdefault(at.get('day'), []).append(
                        {k: v for k, v in session.items() if k != 'written'})
    weeks = [w for w in (by_number[m['week_number']] for m in meta) if w['schedule']]
    return {**{k: v for k, v in program.items() if k != 'written_weeks'}, 'weeks': weeks}


# ── A rebuild on other days ──────────────────────────────────────────────────

def counted_days(constraints: dict | None) -> int | None:
    """The days a week a stretched program's own weeks were counted on (its
    stored `schedule_fit.days`), when the request speaks those weeks."""
    fit = (constraints or {}).get('schedule_fit')
    if counted_in_calendar_weeks(constraints) and isinstance(fit.get('days'), int):
        return fit['days']
    return None


def rebase(week: int, num_weeks: int, was: int, now: int) -> tuple[int, int]:
    """A position and a length in a program stretched onto `was` sessions a
    week, as the same sessions on `now` a week: (the week that holds the first
    session not yet reached, the weeks the rest takes). What a rebuild of a
    stretched program's rest needs when the athlete's days have changed — its
    weeks were counted on the old days."""
    was, now = max(1, int(was)), max(1, int(now))
    done = max(0, int(week) - 1) * was
    left = max(1, int(num_weeks)) * was
    return done // now + 1, max(1, -(-left // now))


# ── Condense ─────────────────────────────────────────────────────────────────
#
# The written sessions on more days a week, so the program ends sooner. A
# method's recovery is its own business: this is offered only where the method
# says how many days it may be done on (`schedule_fit.condense.max_days` on the
# framework of every phase). The engine infers nothing — with no declaration a
# request to condense runs as written. The laying is stretch's, the other way.

def condense_limit(framework_id: str | None) -> int | None:
    """The most days a week the framework says its weeks may be condensed onto."""
    from . import loader
    try:
        framework = loader.load_framework(framework_id)
    except (FileNotFoundError, TypeError):
        return None
    limit = ((framework.get('schedule_fit') or {}).get('condense') or {}).get('max_days')
    return int(limit) if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 else None


def condense_days(phase_sequence: list, days: int) -> int | None:
    """The days a week a condensed program is laid on: the athlete's, up to the
    least any phase allows. None when a phase's framework does not say."""
    limits = [condense_limit(p.get('framework_id')) for p in phase_sequence or []]
    if not limits or any(limit is None for limit in limits):
        return None
    return max(1, min(int(days), *limits, 7))


def fit_cost_text(fit_mode: str, cost: dict, days: int) -> str:
    """What a stretched or condensed program says of itself."""
    if fit_mode == 'condense':
        return (f"Condensed onto {days} training days a week, as the method allows: every written session, "
                f"in order, over {cost['weeks']} weeks instead of {cost['written_weeks']}.")
    return stretch_cost_text(cost, days)


def condense_fix(phase_sequence: list, days: int, contract: dict | None = None,
                 built_on: int | None = None, level: str | None = None) -> dict | None:
    """The option a track offers an athlete with more days than it is written
    for, when it may be condensed and that would shorten it."""
    lay = condense_days(phase_sequence, days)
    if not lay:
        return None
    if contract:
        _, cost = stretch_contract_phases(phase_sequence, contract, built_on or lay, lay, level, condense=True)
    else:
        _, cost = stretch_phases(phase_sequence, lay, condense=True)
    if not cost or cost['weeks'] >= cost['written_weeks']:
        return None
    return {'text': f"Finish sooner: {cost['weeks']} weeks instead of {cost['written_weeks']}.",
            'note': f"The method allows it: every session, in order, on {lay} days a week.",
            'patch': {'schedule_fit': {'mode': 'condense'}}}
