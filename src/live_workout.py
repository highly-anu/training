"""A workout a watch is running now, for the phone to follow (docs/watch.md).

Both watches say where their workout stands in one shape — the Apple Watch
straight to the phone over WatchConnectivity, the Garmin through
`PUT /api/user/live-workout`, which the phone reads back with `GET`. The phone
plays the state on its own copy of the watches' engine, so the shape carries
only what the engine cannot work out by itself: which step, how many sets and
rounds are done, what each running clock read, and when that was true (`at`).
Between two states the phone's engine counts the seconds on.

    sessionId    the session's key in today-session ("3-Monday-0")
    date         the athlete's day the session is on (yyyy-MM-dd)
    source       garmin | apple_watch
    startedAt    when the workout began (ISO 8601)
    at           when this state was read (ISO 8601)
    status       running | paused | ended
    elapsedSec   the session's clock, which stands while paused
    step         index of the current step in the session's exercises
    setsDone     sets logged on the step
    rounds       rounds counted on the step (a rounds or for-time screen)
    sideIsLeft   the side being worked on a side-tracked step
    resting      a rest between sets, or after the step's last
    restLeftSec, restTotalSec, restAdvances   that rest; restAdvances when the
                 next step follows it
    stepSec      seconds on the step's own running clock, counted up (a timed
                 block, a for-time piece, a distance, an AMRAP, a hold);
                 absent while that clock has not been started
    interval     {round, work, leftSec}: an interval step that is running

Kept in the process, not in the database: a state is worth seconds, a watch
sends the next one at its next move, and a phone that follows asks every few
seconds — reads that would otherwise all go through the pooler (CLAUDE.md,
egress). It is one more thing that assumes production's one process.
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

SOURCES = ('garmin', 'apple_watch')
STATUSES = ('running', 'paused', 'ended')

# A workout nobody has said anything about for this long is over: a watch
# says where it stands at every move and, between moves, every two minutes
# (a three-hour run is one step). A watch that lost its connection at the end
# would otherwise leave a workout running here that the phone goes on following.
STALE_AFTER = timedelta(minutes=10)
# An ended workout is still answered for this long, so a phone that asks
# every few seconds sees the end.
ENDED_FOR = timedelta(minutes=5)

_INTS = {
    # key: (required, lowest, highest)
    'elapsedSec': (True, 0, 24 * 3600),
    'step': (True, 0, 500),
    'setsDone': (False, 0, 500),
    'rounds': (False, 0, 5000),
    'restLeftSec': (False, 0, 3600),
    'restTotalSec': (False, 0, 7200),
    'stepSec': (False, 0, 24 * 3600),
}
_BOOLS = ('sideIsLeft', 'resting', 'restAdvances')

_lock = threading.Lock()
_states: dict[str, tuple[dict, datetime]] = {}


def _moment(value) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _int(value, low: int, high: int) -> int | None:
    # A watch sends whole seconds; a bool is an int in Python and is not one here.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        return None
    value = int(value)
    return value if low <= value <= high else None


def validate(body) -> tuple[dict | None, list[str]]:
    """The state a watch sent, cleaned, or what is wrong with it."""
    if not isinstance(body, dict):
        return None, ['the body is not an object']
    errors: list[str] = []
    state: dict = {}

    session_id = body.get('sessionId')
    if isinstance(session_id, str) and 0 < len(session_id) <= 120:
        state['sessionId'] = session_id
    else:
        errors.append('sessionId: a session key is required')

    date = body.get('date')
    try:
        datetime.strptime(date if isinstance(date, str) else '', '%Y-%m-%d')
        state['date'] = date
    except ValueError:
        errors.append('date: yyyy-MM-dd is required')

    for key, allowed in (('source', SOURCES), ('status', STATUSES)):
        if body.get(key) in allowed:
            state[key] = body[key]
        else:
            errors.append(f'{key}: one of {", ".join(allowed)}')

    for key in ('startedAt', 'at'):
        if _moment(body.get(key)) is None:
            errors.append(f'{key}: an ISO 8601 time is required')
        else:
            state[key] = body[key]

    for key, (required, low, high) in _INTS.items():
        if body.get(key) is None:
            if required:
                errors.append(f'{key}: required')
            continue
        number = _int(body[key], low, high)
        if number is None:
            errors.append(f'{key}: a whole number from {low} to {high}')
        else:
            state[key] = number

    for key in _BOOLS:
        if body.get(key) is None:
            continue
        if isinstance(body[key], bool):
            state[key] = body[key]
        else:
            errors.append(f'{key}: true or false')

    interval = body.get('interval')
    if interval is not None:
        if not isinstance(interval, dict):
            errors.append('interval: an object')
        else:
            round_ = _int(interval.get('round'), 1, 5000)
            left = _int(interval.get('leftSec'), 0, 24 * 3600)
            work = interval.get('work')
            if round_ is None or left is None or not isinstance(work, bool):
                errors.append('interval: round (from 1), work (true or false) and leftSec are required')
            else:
                state['interval'] = {'round': round_, 'work': work, 'leftSec': left}

    return (None, errors) if errors else (state, [])


def put(user_id: str, state: dict, now: datetime | None = None) -> None:
    """Keep an athlete's state: the newest replaces what was there."""
    now = now or datetime.now(timezone.utc)
    with _lock:
        _states[user_id] = (state, now)


def get(user_id: str, now: datetime | None = None) -> dict | None:
    """The athlete's workout in progress, or one that has just ended; None
    when there is none, or the last word of it is too old to mean anything."""
    now = now or datetime.now(timezone.utc)
    with _lock:
        kept = _states.get(user_id)
        if kept is None:
            return None
        state, received = kept
        limit = ENDED_FOR if state.get('status') == 'ended' else STALE_AFTER
        if now - received > limit:
            del _states[user_id]
            return None
        return dict(state)


def clear(user_id: str | None = None) -> None:
    """Forget one athlete's state, or (the tests) every one."""
    with _lock:
        if user_id is None:
            _states.clear()
        else:
            _states.pop(user_id, None)
