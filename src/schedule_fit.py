"""Fitting a program to the days an athlete has (roadmap 28, steps 4–6).

`constraints.schedule_fit: {mode}` says how a method written for more days a
week than the athlete trains is run:

    as_written   the default, and what an absent key means: fewer days than the
                 method's least is refused (with compress offered as a fix)
    compress     the same weeks on fewer days: sessions share a day where the
                 method and the athlete's minutes allow, and what cannot is cut
                 — cheapest first, each cut said in the program's compromises

(`stretch` and `condense` are steps 5 and 6.)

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

MODES = ('as_written', 'compress')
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
