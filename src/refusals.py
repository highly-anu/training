"""Why a program was refused, or what a warning is about, in one shape.

Every refusal and warning the generate path answers is one of these:

    {code, message, suggested_fix, severity, cause, needs?, have?, fix?: {text, patch}}

`code`, `message` and `suggested_fix` are what clients have always read. `cause`
names the athlete's choice behind it (or says it is not theirs: `method`,
`request`, `engine`), `needs` / `have` are the numbers or ids the sentence is
about, and `fix.patch` is a change to the constraints that any client can apply
without knowing the cause (`apply_patch`, the one reading of a patch).

Pure: no Flask, no database, no package named.
"""
from __future__ import annotations

from copy import deepcopy

# What a refusal can be about. The first seven are the athlete's own choices;
# `composition` is how several tracks share a week; `method` is something the
# package does not offer (nothing the athlete chose is in the way); `request` is
# a body no client should send; `engine` is ours.
CAUSES = ('equipment', 'injury', 'level', 'proficiency', 'days', 'minutes', 'phase',
          'track', 'composition', 'method', 'request', 'engine')
ATHLETE_CAUSES = ('equipment', 'injury', 'level', 'proficiency', 'days', 'minutes')

# The keys a patch may carry, and nothing else (`apply_patch` raises on another).
PATCH_KEYS = ('equipment_add', 'injury_flags_remove', 'training_level', 'days_per_week',
              'session_time_minutes', 'start_phase', 'track_id', 'confirm', 'schedule_fit')

# What a weekly schedule derives; a patch to the days or the minutes replaces them.
_SCHEDULE_KEYS = ('weekly_schedule', 'day_configs', 'preferred_days', 'forced_rest_days',
                  'weekday_session_minutes', 'weekend_session_minutes', 'allow_split_sessions')


def reason(code: str, message: str, *, cause: str, severity: str = 'error',
           fix: str | None = None, patch: dict | None = None,
           needs: dict | None = None, have: dict | None = None,
           alternatives: list | None = None) -> dict:
    """One refusal or warning. `fix` is the sentence (also `suggested_fix`, the
    key older clients read); `patch` the constraints change that sentence means;
    `alternatives` other ways out, each `{text, patch}` (too few days: train
    more, or compress the program into the days there are)."""
    if cause not in CAUSES:
        raise ValueError(f'unknown refusal cause {cause!r}')
    if patch:
        unknown = set(patch) - set(PATCH_KEYS)
        if unknown:
            raise ValueError(f'unknown patch keys {sorted(unknown)}')
    out = {'code': code, 'message': message, 'suggested_fix': fix,
           'severity': severity, 'cause': cause}
    if needs:
        out['needs'] = needs
    if have:
        out['have'] = have
    if fix or patch:
        out['fix'] = {'text': fix, **({'patch': patch} if patch else {})}
    if alternatives:
        for alt in alternatives:
            unknown = set(alt.get('patch') or {}) - set(PATCH_KEYS)
            if unknown:
                raise ValueError(f'unknown patch keys {sorted(unknown)}')
        out['alternatives'] = list(alternatives)
    return out


def complete(entry: dict, severity: str = 'error') -> dict:
    """An entry written before this shape (`{code, message}`), given the keys
    every reader may count on. What it is about is unknown: `engine`."""
    out = dict(entry)
    out.setdefault('suggested_fix', None)
    out.setdefault('severity', severity)
    out.setdefault('cause', 'engine')
    return out


class Refusal(ValueError):
    """An exception that knows why: raise it where the cause is known, and the
    route answers its `reason`. `ContractError` and the composition's and the
    phases' errors carry the same keyword arguments."""

    code = 'REFUSED'

    def __init__(self, message: str, *, cause: str | None = None, code: str | None = None,
                 fix: str | None = None, patch: dict | None = None,
                 needs: dict | None = None, have: dict | None = None):
        super().__init__(message)
        self.cause, self.fix, self.patch, self.needs, self.have = cause, fix, patch, needs, have
        if code:
            self.code = code


def from_exception(exc: Exception, code: str, default_cause: str = 'engine') -> dict:
    """The reason an exception carries (any exception: one raised without a
    cause is `default_cause`, and an `engine` one is worded as ours)."""
    cause = getattr(exc, 'cause', None) or default_cause
    message = str(exc)
    if cause == 'engine':
        return reason('ENGINE_INVARIANT',
                      f'This program could not be built, and the fault is the app\'s, not your settings ({message})',
                      cause='engine', needs={'was': code})
    return reason(getattr(exc, 'reason_code', None) or code, message, cause=cause,
                  fix=getattr(exc, 'fix', None), patch=getattr(exc, 'patch', None),
                  needs=getattr(exc, 'needs', None), have=getattr(exc, 'have', None),
                  alternatives=getattr(exc, 'alternatives', None))


def apply_patch(constraints: dict, patch: dict) -> dict:
    """The constraints with a fix applied; the input is left alone. A patch to
    the days or the minutes replaces a weekly schedule, which says both."""
    unknown = set(patch) - set(PATCH_KEYS)
    if unknown:
        raise ValueError(f'unknown patch keys {sorted(unknown)}')
    out = deepcopy(constraints)
    if patch.get('equipment_add'):
        have = list(out.get('equipment') or [])
        out['equipment'] = have + [e for e in patch['equipment_add'] if e not in have]
    if patch.get('injury_flags_remove'):
        gone = set(patch['injury_flags_remove'])
        out['injury_flags'] = [f for f in out.get('injury_flags') or [] if f not in gone]
    for key in ('training_level', 'start_phase', 'track_id', 'schedule_fit'):
        if key in patch:
            out[key] = patch[key]
    if 'days_per_week' in patch or 'session_time_minutes' in patch:
        for key in _SCHEDULE_KEYS:
            out.pop(key, None)
        for key in ('days_per_week', 'session_time_minutes'):
            if key in patch:
                out[key] = patch[key]
    # `confirm`: what the athlete says of themselves (movements mastered, how
    # many matching implements) — the builder asks; a patch only names it.
    for key, value in (patch.get('confirm') or {}).items():
        if key == 'mastered_exercises':
            known = list(out.get(key) or [])
            out[key] = known + [e for e in value if e not in known]
        else:
            out[key] = value
    return out


def merge_patches(patches: list[dict]) -> dict:
    """Several fixes as one change (lists joined, a later scalar winning)."""
    out: dict = {}
    for patch in patches:
        for key, value in (patch or {}).items():
            if isinstance(value, list):
                out[key] = list(out.get(key) or []) + [v for v in value if v not in (out.get(key) or [])]
            elif isinstance(value, dict):
                out[key] = merge_patches([out.get(key) or {}, value])   # `confirm`'s lists join too
            else:
                out[key] = value
    return out


def words(items: list[str]) -> str:
    """'a', 'a and b', 'a, b and c'."""
    items = [str(i) for i in items]
    if len(items) <= 1:
        return ''.join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def equipment_names(ids) -> list[str]:
    """Equipment as the athlete reads it (the catalog's labels, lower case)."""
    from . import equipment
    labels = {i['id']: i.get('label') or i['id'] for i in equipment.items()}
    return [str(labels.get(e, str(e).replace('_', ' '))).lower() for e in ids]


def detail(reasons: list[dict]) -> str:
    """The reasons as the one line `detail` has always been."""
    return '; '.join(r['message'] for r in reasons)
