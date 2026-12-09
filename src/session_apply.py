"""A hand-built session, edited, used on the program's days ahead.

The stored program keeps each session as it was planned: editing the session
it came from (Explore's edit dialog, frontend-design §13.15) changes nothing
on a day until the athlete says so. `future_uses` says where the program has
it from today on and which of those days are left alone; `replace_sessions`
writes the new version onto the rest. Pure: the caller says what is done and
how a session is filled again.

Left alone, each with its reason:
- `done`      logged complete or matched to a workout: what was trained stays;
- `temporary` a day of a temporary change (src/temporary_change.py), which
              writes its own days;
- `stand_in`  the session stands in for another one there.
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


def future_uses(weeks: list, start_date: str | None, archetype_id: str, today: date,
                done: Callable[[int, str, int], bool]) -> dict:
    """Every day from `today` on whose session is `archetype_id`:
    `{apply: [...], skipped: [... reason]}`, each `{weekIndex, day, index,
    date, name}`, in the program's order. A program with no start date has no
    days to place, and none is a use."""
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
                          else 'stand_in' if session.get('stands_in_for') else None)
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
        new = {k: v for k, v in new.items() if k != 'added'}
        for key in KEPT_KEYS:
            if key in old:
                new[key] = old[key]
        sessions[row['index']] = new
    return failed
