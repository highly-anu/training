"""A hand-built session, edited, used on the program's days ahead.

The stored program keeps each session as it was planned: editing the session
it came from (Explore's edit dialog, frontend-design §13.15) changes nothing
on a day until the athlete says so. `future_uses` says where the program has
it from today on and which of those days are left alone; `replace_sessions`
writes the new version onto the rest. Pure: the caller says what is done and
how a session is filled again.

Left alone, each with its reason:
- `done`      logged (complete or begun) or matched to a workout: what was
              trained, or is being, stays;
- `temporary` a day of a temporary change (src/temporary_change.py), which
              writes its own days;
- `stand_in`  the session stands in for another one there;
- `laid_out`  a day of a program the athlete laid out by hand (its framework
              is one of theirs) or a day of several pieces: the track writes
              those days — a light day's share, its weeks counted through the
              track, the day's other session — and a lone refill would not.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

from src.program_keys import DAY_NAMES
from src.workout_matcher import session_calendar_date

# What a stored session keeps of its own when it is filled again: where it sits and what it is part of.
KEPT_KEYS = ('added', 'phase', 'phase_id', 'framework', 'lane_key', 'provenance')


def _archetype_id(session: dict) -> str | None:
    return (session.get('archetype') or {}).get('id') if isinstance(session, dict) else None


def _laid_out(session: dict, week: dict, own_prefix: str | None) -> bool:
    if session.get('pieces') or session.get('light'):
        return True
    framework = session.get('framework') or week.get('framework')
    return bool(own_prefix) and isinstance(framework, str) and framework.startswith(own_prefix)


def future_uses(weeks: list, start_date: str | None, archetype_id: str, today: date,
                done: Callable[[int, str, int], bool], own_prefix: str | None = None) -> dict:
    """Every day from `today` on whose session is `archetype_id`:
    `{apply: [...], skipped: [... reason]}`, each `{weekIndex, day, index,
    date, name}`, in the program's order. A program with no start date has no
    days to place, and none is a use. `own_prefix` is the athlete's id prefix:
    a week built on a framework of theirs is a track they laid out."""
    apply: list[dict] = []
    skipped: list[dict] = []
    if not start_date:
        return {'apply': apply, 'skipped': skipped}
    for wi, week in enumerate(weeks or []):
        schedule = (week or {}).get('schedule') or {}
        for day in DAY_NAMES:
            for i, session in enumerate(schedule.get(day) or []):
                if _archetype_id(session) != archetype_id:
                    continue
                when = session_calendar_date(start_date, wi, day)
                if not when or date.fromisoformat(when) < today:
                    continue
                row = {'weekIndex': wi, 'day': day, 'index': i, 'date': when,
                       'name': (session.get('archetype') or {}).get('name') or session.get('name')}
                reason = ('done' if done(wi, day, i) else 'temporary' if session.get('temporary')
                          else 'stand_in' if session.get('stands_in_for')
                          else 'laid_out' if _laid_out(session, week, own_prefix) else None)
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
        new = {k: v for k, v in new.items() if k not in ('added', 'provenance')}
        for key in KEPT_KEYS:
            if key in old:
                new[key] = old[key]
        sessions[row['index']] = new
    return failed
