"""A session of the athlete's own, edited, used on the program's days ahead.

The stored program keeps each session as it was planned: editing the session
it came from (Explore's edit dialog, frontend-design §13.15) — a hand-built
one, or one of a method of the athlete's (src/method_sessions.py) — changes
nothing on a day until the athlete says so. `future_uses` says where the
program has it from today on and which of those days are left alone;
`replace_sessions` writes the new version onto the rest. Pure: the caller says
what is done and how a session is filled again.

A session is on a day as the day's session, or as a part of a day a method
composes (`pieces`, `warm_up`, `cool_down`: src/week_template.py): such a day
is composed again from its parts as they are now (`composed_day`).

Left alone, each with its reason:
- `done`      logged (complete or begun) or matched to a workout: what was
              trained, or is being, stays;
- `temporary` a day of a temporary change (src/temporary_change.py), which
              writes its own days;
- `stand_in`  the session stands in for another one there;
- `laid_out`  a day of a program the athlete laid out by hand (its framework
              is one of "My sessions"'), a light day that is not a composed
              one, or a composed day whose parts are not named: the track
              writes those days — a light day's share, its weeks counted
              through the track — and a lone refill would not.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

from src.program_keys import DAY_NAMES
from src.workout_matcher import session_calendar_date

# What a stored session keeps of its own when it is filled again: where it sits and what it is part of.
# A test (`test`, its `instead_of`) and the day's complementary work are the day's, not the session's.
KEPT_KEYS = ('added', 'phase', 'phase_id', 'framework', 'lane_key', 'provenance', 'light', 'test',
             'complementary_work')


def _archetype_id(session: dict) -> str | None:
    return (session.get('archetype') or {}).get('id') if isinstance(session, dict) else None


def composed_day(session: dict) -> dict | None:
    """The parts a composed day is made of — `{pieces, warm_up, cool_down,
    light}`, each part by its archetype — or None: a session of its own, or a
    composed day whose parts are not all named."""
    pieces = session.get('pieces') if isinstance(session, dict) else None
    if not pieces:
        return None
    if not all(isinstance(p, dict) and p.get('archetype_id') and p.get('category') for p in pieces):
        return None
    return {'pieces': [{'category': p['category'], 'archetype_id': p['archetype_id']} for p in pieces],
            **{k: {'archetype_id': session[k]['archetype_id']} for k in ('warm_up', 'cool_down')
               if isinstance(session.get(k), dict) and session[k].get('archetype_id')},
            **({'light': True} if session.get('light') else {})}


def uses_archetype(session: dict, archetype_id: str) -> bool:
    """Whether the day's session is the archetype, or has it as a part."""
    if _archetype_id(session) == archetype_id:
        return True
    if not isinstance(session, dict):
        return False
    return any(isinstance(p, dict) and p.get('archetype_id') == archetype_id for p in session.get('pieces') or []) \
        or any(isinstance(session.get(k), dict) and session[k].get('archetype_id') == archetype_id
               for k in ('warm_up', 'cool_down'))


def _laid_out(session: dict, week: dict, laid_out_prefix: str | None) -> bool:
    framework = session.get('framework') or week.get('framework')
    if laid_out_prefix and isinstance(framework, str) and framework.startswith(laid_out_prefix):
        return True
    if session.get('pieces'):
        return composed_day(session) is None
    return bool(session.get('light'))


def future_uses(weeks: list, start_date: str | None, archetype_id: str, today: date,
                done: Callable[[int, str, int], bool], laid_out_prefix: str | None = None) -> dict:
    """Every day from `today` on whose session is `archetype_id` or has it as
    a part: `{apply: [...], skipped: [... reason]}`, each `{weekIndex, day,
    index, date, name}`, in the program's order. A program with no start date
    has no days to place, and none is a use. `laid_out_prefix` starts the id
    of every framework of a track the athlete laid out by hand ("My
    sessions"' package id)."""
    apply: list[dict] = []
    skipped: list[dict] = []
    if not start_date:
        return {'apply': apply, 'skipped': skipped}
    for wi, week in enumerate(weeks or []):
        schedule = (week or {}).get('schedule') or {}
        for day in DAY_NAMES:
            for i, session in enumerate(schedule.get(day) or []):
                if not uses_archetype(session, archetype_id):
                    continue
                when = session_calendar_date(start_date, wi, day)
                if not when or date.fromisoformat(when) < today:
                    continue
                row = {'weekIndex': wi, 'day': day, 'index': i, 'date': when,
                       'name': (session.get('archetype') or {}).get('name') or session.get('name')}
                reason = ('done' if done(wi, day, i) else 'temporary' if session.get('temporary')
                          else 'stand_in' if session.get('stands_in_for')
                          else 'laid_out' if _laid_out(session, week, laid_out_prefix) else None)
                if reason:
                    skipped.append({**row, 'reason': reason})
                else:
                    apply.append(row)
    return {'apply': apply, 'skipped': skipped}


def summary(uses: dict) -> dict | None:
    """What a save tells the athlete: `{uses, firstDate, skipped: {reason: n}}`,
    or None when the program has the session on no day ahead."""
    if not uses['apply'] and not uses['skipped']:
        return None
    skipped: dict[str, int] = {}
    for row in uses['skipped']:
        skipped[row['reason']] = skipped.get(row['reason'], 0) + 1
    return {'uses': len(uses['apply']), 'firstDate': uses['apply'][0]['date'] if uses['apply'] else None,
            'skipped': skipped}


def replace_sessions(weeks: list, apply: list[dict], refill: Callable[[dict, dict], dict | None]) -> list[dict]:
    """Write the new version onto each day of `apply` (in place): `refill(week,
    session)` is the session filled again for that week, None when it cannot
    be. Each keeps its own place in the program (`KEPT_KEYS`). Answers the
    days it could not fill."""
    failed = []
    for row in apply:
        sessions = weeks[row['weekIndex']]['schedule'][row['day']]
        old = sessions[row['index']]
        new = refill(weeks[row['weekIndex']], old)
        if new is None:
            failed.append(row)
            continue
        # The answer of an added session's generate: what the old one was is what it keeps.
        new = {k: v for k, v in new.items() if k not in ('added', 'provenance', 'duration_min')}
        for key in KEPT_KEYS:
            if key in old:
                new[key] = old[key]
        sessions[row['index']] = new
    return failed
