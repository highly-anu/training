"""Weeks the source writes day by day (Horsemen's month templates).

A phase may declare `week_templates`: seven days per week of the phase, each
`rest` or one or more day categories of its framework (`categories`). A
category is a pool of named workouts taken in rotation, and the day's session
is the next one the athlete can do as written — level, equipment, injuries,
time — opened by a workout from the framework's `warm_up_category` and closed by
one from its `cool_down_category` (a category may name its own for either). Nothing
here scales a workout: one that does not fit is passed over for the next, then
for the category's declared `fallback`, and the week says so.

The days keep their template positions (the source's six days and a rest day
on the seventh); with fewer training days the phase's `drop_order` says which
go first, and the athlete's preferred and forced-rest days are honoured.
"""
from __future__ import annotations

from copy import deepcopy

REST = 'rest'
# About a week of picks: six days, each a workout and its warm-up.
RECENT = 14


def day_spec(day) -> dict | None:
    """One template day as {categories, warm_up, light}; None for rest."""
    if day == REST:
        return None
    if isinstance(day, str):
        return {'categories': [day], 'warm_up': None, 'cool_down': None, 'light': False}
    if isinstance(day, list):
        return {'categories': list(day), 'warm_up': None, 'cool_down': None, 'light': False}
    return {'categories': list(day['categories']), 'warm_up': day.get('warm_up'),
            'cool_down': day.get('cool_down'),
            'light': bool(day.get('light'))}


def training_days(template: list, days_per_week: int, drop_order: list,
                  categories: dict) -> tuple[list[tuple[int, dict]], list[str]]:
    """The template's training days the athlete keeps, as (weekday 1-7, spec),
    and what was left out. A day goes when its first category is the next in
    `drop_order`, the week's last such day first; past the list, the last day."""
    kept, dropped = split_days(template, days_per_week, drop_order)
    return kept, [' + '.join(categories.get(c, {}).get('name', c) for c in spec['categories'])
                  for _, spec in dropped]


def split_days(template: list, days_per_week: int, drop_order: list) -> tuple[list, list]:
    """`training_days` with the dropped days as [(weekday, spec)], in the order
    they went (what a compressed week folds back in, src/schedule_fit.fold)."""
    kept = [(i + 1, spec) for i, spec in enumerate(day_spec(d) for d in template) if spec]
    dropped = []
    while len(kept) > max(1, days_per_week):
        index = None
        for cat in drop_order:
            hits = [k for k, (_, spec) in enumerate(kept) if spec['categories'][0] == cat]
            if hits:
                index = hits[-1]
                break
        if index is None:
            index = len(kept) - 1
        dropped.append(kept.pop(index))
    return kept, dropped


def place_days(kept: list[tuple[int, dict]], preferred: list[int], forced_rest: list[int],
               minutes: dict | None = None, is_long=lambda spec: False) -> list[tuple[int, dict]]:
    """Weekdays for the kept days, in the template's order: the athlete's
    preferred days when they name as many, else each day's template position,
    moved off a forced rest day (or another day) to the nearest free one.
    With days of different lengths (`minutes`), the days `is_long` says need
    time take the longest ones."""
    if preferred and len(preferred) >= len(kept):
        days = sorted(preferred)[:len(kept)]
    else:
        days, taken = [], set()
        positions = {p for p, _ in kept}
        for position, _ in kept:
            day = position
            if day in forced_rest or day in taken:
                free = [d for d in range(1, 8) if d not in forced_rest and d not in taken
                        and d not in positions - {position}] or \
                    [d for d in range(1, 8) if d not in forced_rest and d not in taken]
                if not free:
                    continue  # more days than the week allows: the last ones go
                day = min(free, key=lambda d: (abs(d - position), d))
            taken.add(day)
            days.append(day)
        days.sort()
    specs = [spec for _, spec in kept][:len(days)]
    if minutes and len({minutes.get(d) for d in days}) > 1:
        longs = [s for s in specs if is_long(s)]
        if longs:
            longest = sorted(sorted(days, key=lambda d: (-(minutes.get(d) or 0), d))[:len(longs)])
            others = [d for d in days if d not in longest]
            out = list(zip(longest, longs)) + list(zip(others, [s for s in specs if not is_long(s)]))
            return sorted(out, key=lambda x: x[0])
    return list(zip(days, specs))


# What opens and what closes a templated day, each a category of its own.
BRACKETS = ('warm_up', 'cool_down')
_BRACKET_NOTE = {'warm_up': 'Warm-up', 'cool_down': 'Cool-down'}


def bracket_category(framework: dict, spec: dict, which: str) -> str | None:
    """The category that opens (`warm_up`) or closes (`cool_down`) a day, or
    None. The day says, else its first category does: false for none, a
    category id for its own (a strength day's warm-up is not a conditioning
    day's), true or nothing for the framework's `<which>_category`."""
    categories = framework.get('categories') or {}
    said = spec.get(which)
    if said is None:
        said = (categories.get(spec['categories'][0]) or {}).get(which)
    if said is False:
        return None
    cat = said if isinstance(said, str) else framework.get(f'{which}_category')
    return cat if cat in categories else None


def bracket_categories(framework: dict, which: str | None = None) -> set:
    """Every category of the framework that only opens or closes a day (or
    only `which` of the two): never a day's own workout, never a pool a
    regenerate picks from."""
    kinds = (which,) if which else BRACKETS
    out = {framework.get(f'{w}_category') for w in kinds}
    for cat in (framework.get('categories') or {}).values():
        out |= {cat.get(w) for w in kinds if isinstance(cat.get(w), str)}
    return {c for c in out if c}


def composed_part(role: str | None) -> tuple[str | None, str | None, str]:
    """(bracket, archetype id, bare role) of a composed session's slot role:
    ('warm_up', id, role) for `warm_up__<id>__<role>`, ('cool_down', …) for a
    closing piece, (None, id, role) for a later piece's `<id>__<role>`, and
    (None, None, role) for the first piece's own."""
    parts = str(role or '').split('__')
    if len(parts) == 3 and parts[0] in BRACKETS:
        return parts[0], parts[1], parts[2]
    if len(parts) == 2:
        return None, parts[0], parts[1]
    return None, None, str(role or '')


def advice_for(category: dict, level: str | None) -> str | None:
    """A category's `advice` for the athlete's level: the method's
    recommendation, left to the athlete (when to move up a ladder or to the
    next version), said in the session and never acted on."""
    advice = category.get('advice')
    return advice.get(level) if isinstance(advice, dict) else advice


def _prefixed(arch: dict, prefix: str, note: str = '', light: bool = False, bare: bool = True,
              light_share: float = 0.8,
              advice: str | None = None) -> list[dict]:
    """The archetype's slots under `prefix`, each note led by `note`; a slot
    with no note of its own takes it alone only when `bare` (the warm-up's
    sentence does, a piece's "Meritorious:" does not). `advice` closes the
    first slot's note, once a piece."""
    slots = []
    for k, slot in enumerate(arch.get('slots') or []):
        slot = deepcopy(slot)
        if prefix:
            slot['role'] = prefix + slot['role']
            if slot.get('parent_slot_role'):
                slot['parent_slot_role'] = prefix + slot['parent_slot_role']
            # Rounds of blocks are named by the piece's own id: two pieces' b1 are two.
            if isinstance(slot.get('repeat'), dict) and slot['repeat'].get('id'):
                slot['repeat']['id'] = prefix + slot['repeat']['id']
        if note and (bare or slot.get('notes')):
            slot['notes'] = f"{note}{slot.get('notes') or ''}".strip()
        if advice and k == 0:
            slot['notes'] = f"{slot.get('notes') or ''} {advice}".strip()
        if arch.get('scaling_eligible'):
            # The piece is the authored level's and the levels below scale it
            # (src/level_scaling.py); the flag rides on its own slots, since a
            # composed day mixes pieces.
            slot['scaling_eligible'] = True
        if light and slot.get('slot_type') not in ('time_domain', 'distance', 'skill_practice'):
            written = slot.get('load')
            slot['load'] = 'Light, work on form' + (f' (written: {written})' if written else '')
            if slot.get('start_kg') is not None:
                # A weight the slot writes itself is lifted at a share of it
                # (progression._as_written); a weight in words stays words.
                slot['light_share'] = light_share
        slots.append(slot)
    return slots


def compose(pieces: list[tuple[str, dict]], warm: dict | None, light: bool, categories: dict,
            level: str | None = None, light_share: float = 0.8, cool: dict | None = None) -> dict:
    """One session's archetype: the warm-up's slots, then each piece's in the
    day's order, then the cool-down's, each piece's first movement closing with
    its category's advice for the athlete's level. Its id is the first piece's, so rotation,
    history and the analytics read the day's named workout."""
    main = pieces[0][1]
    slots = []
    # A borrowed slot's role names where it came from (`source_slot` reads it
    # back), so a swap finds the slot in its own archetype.
    if warm:
        slots += _prefixed(warm, f"warm_up__{warm['id']}__", f"Warm-up ({warm['name']}). ")
    for k, (cat, arch) in enumerate(pieces):
        slots += _prefixed(arch, '' if k == 0 else f"{arch['id']}__",
                           f"{arch['name']}: " if len(pieces) > 1 else '', light, bare=False,
                           advice=advice_for(categories.get(cat) or {}, level), light_share=light_share)
    if cool:
        slots += _prefixed(cool, f"cool_down__{cool['id']}__", f"Cool-down ({cool['name']}). ")
    minutes = sum(a.get('duration_estimate_minutes') or 0 for _, a in pieces) + \
        ((warm or {}).get('duration_estimate_minutes') or 0) + ((cool or {}).get('duration_estimate_minutes') or 0)
    composed = {**main, 'name': ' + '.join(a['name'] for _, a in pieces), 'slots': slots,
                'duration_estimate_minutes': minutes,
                'required_equipment': sorted({e for _, a in pieces for e in a.get('required_equipment') or []}
                                             | set((warm or {}).get('required_equipment') or [])
                                             | set((cool or {}).get('required_equipment') or []))}
    composed.pop('scaling_eligible', None)    # each slot says, from its own piece
    return composed


def plan_week(entry: dict, framework: dict, constraints: dict, archetypes: dict,
              rotation: dict, fits, recent: list | None = None,
              left_out: dict | None = None, trace: dict | None = None) -> tuple[dict, list[str]]:
    """The week's sessions, {weekday: [session]}, and its compromises.

    `archetypes` is the allowed library by id, `rotation` each category's next
    position (kept across weeks by the caller), `fits(arch, minutes)` whether
    the athlete can do an archetype as written in that many minutes, and
    `recent` the last week or so of picks (kept by the
    caller): a workout two pools share is not repeated within a week while
    another fits. `left_out` collects the days nothing fitted, {weekday:
    category}, where a phase's test may still go. `trace`, when given, is
    filled with what the week decided — the days kept and dropped, and for
    each day every pool it asked: where the rotation stood, which workouts
    were passed over (and why: done in the last week, or does not fit as
    written), which was taken. The week is the same with or without it."""
    recent = recent if recent is not None else []
    categories = framework.get('categories') or {}
    # A week its author laid on its days (a track built by hand) runs on them:
    # no day is dropped for a shorter week or moved to a preferred one.
    fixed = bool(framework.get('fixed_days'))
    days = 7 if fixed else constraints.get('days_per_week', 6)
    kept, dropped = training_days(entry['week_template'], days, entry.get('drop_order') or [], categories)
    notes = []
    from . import schedule_fit
    if dropped and not fixed and schedule_fit.mode(constraints) == 'compress':
        # Asked to compress: a day the week would drop shares a day it keeps,
        # as one more piece of that day's session (a piece the day's minutes
        # do not hold is left out below, as any piece is).
        kept_specs, dropped_specs = split_days(entry['week_template'], days, entry.get('drop_order') or [])
        kept, merged, left = schedule_fit.fold(kept_specs, dropped_specs,
                                               (framework.get('schedule_fit') or {}).get('compress'), categories)
        dropped = [' + '.join(categories.get(c, {}).get('name', c) for c in spec['categories']) for _, spec in left]
        for taken, host in merged:
            notes.append(f"With {days} training days, {taken} and {host} share a day "
                         f"(the source trains them on separate days).")
    if dropped:
        notes.append(f"With {days} training days the week leaves out: {', '.join(dropped)} "
                     f"(the source trains {len(kept) + len(dropped)} days).")
    total = len([d for d in entry['week_template'] if d != REST])
    if days > total and not fixed:
        notes.append(f"The source trains {total} days a week and rests the others; "
                     f"{days - total} of your days stay rest days.")
    cap = constraints.get('session_time_minutes', 60)
    day_configs = constraints.get('day_configs') or {}
    day_minutes = {d: cap if fixed else min(cap, (day_configs.get(d) or {}).get('minutes', cap)) for d in range(1, 8)}
    placed = list(kept) if fixed else place_days(
        kept, sorted(constraints.get('preferred_days') or []),
        sorted(constraints.get('forced_rest_days') or []), day_minutes,
        lambda spec: categories.get(spec['categories'][0], {}).get('long_day', False))
    schedule: dict = {}
    asking: list[dict] = []   # every pool asked for the day in hand (the trace)
    if trace is not None:
        trace.update({'training_days': days, 'source_days': total, 'dropped': list(dropped),
                      'placed': {day: list(spec['categories']) for day, spec in placed}, 'days': {}})

    def own(cat: str, minutes: float) -> dict | None:
        """The next workout of the category's own pool that fits, a fresh one
        (not picked in the last week) first."""
        spec = categories.get(cat)
        if spec is None:
            return None
        pool = [aid for aid in spec['archetypes'] if aid in archetypes]
        start = rotation.get(cat, 0)
        passed: dict[str, str] = {}
        record = {'category': cat, 'pool': len(pool), 'rotation_at': start, 'minutes': minutes, 'picked': None,
                  'passed_over': []}
        if trace is not None:
            asking.append(record)
        for fresh_only in (True, False):
            for k in range(len(pool)):
                aid = pool[(start + k) % len(pool)]
                if fresh_only and aid in recent[-RECENT:]:
                    passed.setdefault(aid, 'done in the last week')
                    continue
                if fits(archetypes[aid], minutes):
                    rotation[cat] = (start + k + 1) % len(pool)
                    recent.append(aid)
                    passed.pop(aid, None)
                    record.update(picked=aid, passed_over=[{'id': i, 'why': w} for i, w in passed.items()])
                    return archetypes[aid]
                passed[aid] = 'does not fit as written'
        record['passed_over'] = [{'id': i, 'why': w} for i, w in passed.items()]
        return None

    def fallback(cat: str, minutes: float) -> tuple[str, dict] | None:
        """The category's declared fallbacks, breadth first; the week says so once."""
        queue, seen = list((categories.get(cat) or {}).get('fallback') or []), {cat}
        while queue:
            other = queue.pop(0)
            if other in seen or other not in categories:
                continue
            seen.add(other)
            found = own(other, minutes)
            if found:
                notes.append(f"No {categories[cat]['name']} workout fits as written (equipment, injuries or "
                             f"{minutes:g} minutes); {categories[other]['name']} in its place.")
                return other, found
            queue += categories[other].get('fallback') or []
        return None

    for day, spec in placed:
        if entry.get('light_week'):
            # A deload week of a framework that says its deloads are light days.
            spec = {**spec, 'light': True}
        limit = day_minutes[day]
        if trace is not None:
            asking = trace['days'].setdefault(day, {'categories': list(spec['categories']), 'minutes': limit,
                                                    'asked': [], 'left_out': False})['asked']
        warm_cat = bracket_category(framework, spec, 'warm_up')
        cool_cat = bracket_category(framework, spec, 'cool_down')

        def shortest(cat: str | None) -> float | None:
            """The shortest workout of an opening or closing pool this athlete
            can do: what the day keeps free for it."""
            return min((archetypes[a].get('duration_estimate_minutes') or 0
                        for a in (categories.get(cat) or {}).get('archetypes', [])
                        if a in archetypes and fits(archetypes[a], limit)), default=None)

        warm_min, cool_min = shortest(warm_cat), shortest(cool_cat)
        wants_warm, wants_cool = warm_min is not None, cool_min is not None
        pieces = []
        left = limit - (warm_min or 0) - (cool_min or 0)
        for cat in spec['categories']:
            name = categories.get(cat, {}).get('name', cat)
            arch = own(cat, left)
            found = (cat, arch) if arch is not None else None
            if found is None and (wants_warm or wants_cool) and not pieces:
                # The written workout before its warm-up and cool-down: without
                # room for all, the athlete does those on their own.
                arch = own(cat, limit)
                if arch is not None:
                    lost = ' or '.join(w for w, on in (('warm-up', wants_warm), ('cool-down', wants_cool)) if on)
                    own_words = ' and '.join(w for w, on in (('warm up', wants_warm), ('cool down', wants_cool)) if on)
                    found, wants_warm, wants_cool, left = (cat, arch), False, False, limit
                    notes.append(f"{arch['name']} fills {limit:g} minutes; its day has no "
                                 f'{lost} from the list — {own_words} on your own.')
            if found is None:
                found = fallback(cat, left)
            if found is None:
                notes.append(f"No {name} workout fits as written (equipment, injuries or {left:g} minutes); "
                             + (f"the day does {pieces[0][1]['name']} alone." if pieces else 'the day is left out.'))
                continue
            pieces.append(found)
            left -= found[1].get('duration_estimate_minutes') or 0
        if not pieces:
            if left_out is not None:
                left_out[day] = spec['categories'][0]
            if trace is not None:
                trace['days'][day]['left_out'] = True
            continue
        warm = cool = None
        used = sum(a.get('duration_estimate_minutes') or 0 for _, a in pieces)
        if wants_warm:
            warm = own(warm_cat, limit - used - (cool_min or 0 if wants_cool else 0))
            if warm is None:
                notes.append(f"No warm-up fits in {limit:g} minutes beside the day's workout; warm up on your own.")
        if wants_cool:
            cool = own(cool_cat, limit - used - ((warm or {}).get('duration_estimate_minutes') or 0))
            if cool is None:
                notes.append(f"No cool-down fits in {limit:g} minutes beside the day's workout; cool down on your own.")
        cat = pieces[0][0]
        schedule[day] = [{
            'modality': categories[cat]['modality'],
            'category': cat,
            'category_name': ' + '.join(categories[c]['name'] for c, _ in pieces),
            'pieces': [{'category': c, 'archetype_id': a['id'], 'name': a['name']} for c, a in pieces],
            **({'warm_up': {'archetype_id': warm['id'], 'name': warm['name']}} if warm else {}),
            **({'cool_down': {'archetype_id': cool['id'], 'name': cool['name']}} if cool else {}),
            **({'light': True} if spec['light'] else {}),
            '_forced_archetype': compose(pieces, warm, spec['light'], categories, constraints.get('training_level'),
                                         float((framework.get('progression_defaults') or {}).get('light_share', 0.8)),
                                         cool=cool),
        }]
    return schedule, list(dict.fromkeys(notes))


def prior_entries(phase_sequence: list, first_entry: dict) -> list[dict]:
    """The templated week entries a track ran before `first_entry`, from its
    first phase: what a regenerate replays to resume each pool's rotation."""
    from .phases import week_entry
    out, n = [], 1
    target = first_entry.get('phase_id')
    for ph in phase_sequence or []:
        last = ph.get('phase_id') == target
        weeks = (first_entry.get('week_in_phase', 1) - 1) if last else int(ph.get('weeks') or 1)
        for wip in range(1, weeks + 1):
            entry = week_entry(ph, wip, n)
            n += 1
            if entry.get('week_template'):
                out.append(entry)
        if last:
            break
    else:
        return []  # the first week's phase is not in this track
    return out


def regenerate_day(framework: dict, category: str | None, modality: str, constraints: dict,
                   archetypes: dict, fits, choose, exclude: set = frozenset()) -> dict | None:
    """One templated day picked afresh (a single-session regenerate): another
    workout of the day's category the athlete can do as written — the
    category the client names, else the first whose modality matches — opened
    by a warm-up that fits beside it. `choose` picks among the candidates (the
    route passes random.choice, so a regenerate gives something new)."""
    categories = framework.get('categories') or {}
    brackets = bracket_categories(framework)
    if category not in categories:
        category = next((c for c, spec in categories.items()
                         if c not in brackets and spec['modality'] == modality), None)
    if category is None:
        return None
    spec = categories[category]
    limit = constraints.get('session_time_minutes', 60)
    pool = [archetypes[a] for a in spec['archetypes'] if a in archetypes and a not in exclude]
    found = [a for a in pool if fits(a, limit)] or \
        [archetypes[a] for a in spec['archetypes'] if a in archetypes and fits(archetypes[a], limit)]
    if not found:
        return None
    main = choose(found)
    day = {'categories': [category]}
    left = limit - (main.get('duration_estimate_minutes') or 0)
    picked = {}
    for which in BRACKETS:
        cat = bracket_category(framework, day, which)
        fitting = [archetypes[a] for a in (categories.get(cat) or {}).get('archetypes', [])
                   if a in archetypes and fits(archetypes[a], left)]
        if fitting:
            picked[which] = choose(fitting)
            left -= picked[which].get('duration_estimate_minutes') or 0
    warm, cool = picked.get('warm_up'), picked.get('cool_down')
    return {'modality': spec['modality'], 'category': category, 'category_name': spec['name'],
            'pieces': [{'category': category, 'archetype_id': main['id'], 'name': main['name']}],
            **({'warm_up': {'archetype_id': warm['id'], 'name': warm['name']}} if warm else {}),
            **({'cool_down': {'archetype_id': cool['id'], 'name': cool['name']}} if cool else {}),
            '_forced_archetype': compose([(category, main)], warm, False, categories,
                                         constraints.get('training_level'), cool=cool)}


def source_slot(archetype_id: str, role: str) -> tuple[str, str]:
    """(archetype id, role) of a composed session's slot: a warm-up's
    `warm_up__<id>__<role>`, a cool-down's `cool_down__<id>__<role>`, a second
    piece's `<id>__<role>`, else as given."""
    _, source, bare = composed_part(role)
    return source or archetype_id, bare
