"""Structure a session writes only in words.

A step exists on the phone's player and on both watches only where a slot
does, and a clock runs only where a slot's type says so. A package that says
"warm up five minutes first" in a note, or "every minute on the minute" in a
load, has told the athlete and no screen. This module reads one session — as
stored, beside what the watch was sent for it (`api.encode_watch_session`) —
and names each such place.

It reports what the source wrote and nothing else: a session whose package
writes no warm-up has no finding and gets no warm-up.

    warmup_in_prose        the words, and no step in the opening stage
    cooldown_in_prose      the words, and no step in the closing stage
    interval_in_prose      a clock in a slot's words, on a step with no interval clock
    rest_unshown           a rest between rounds its screen never counts down
    superset_unshown       a superset the screens run as one movement after the other
    components_over_three  a round of more movements than its line draws
    duplicate_exercise_id  one exercise on two steps: their logs share a key
    unfilled_dropped       a slot nothing filled: no step, and no word of it

Pure: no loader, no generation. `src/watch_coverage.py` runs it over every
package's programs, the package gate over an athlete's own, and the package
builder shows its findings to the model that wrote the session.
"""
from __future__ import annotations

import re

CODES = ('warmup_in_prose', 'cooldown_in_prose', 'interval_in_prose', 'rest_unshown',
         'superset_unshown', 'components_over_three', 'duplicate_exercise_id', 'unfilled_dropped')

_WARM = re.compile(r'\bwarm(?:ing|ed)?[\s-]?ups?\b', re.I)
_COOL = re.compile(r'\bcool(?:ing|ed)?[\s-]?downs?\b', re.I)
# A clock in words: EMOM, "every minute", "on the minute", Tabata, "20 s on /
# 10 s off", "15 s work, 15 s rest" — two spans, one of them named work or
# rest ("300 seconds on rings" is no clock).
_SECONDS = r'\d+\s*(?:s|sec|secs|seconds?)\b'
_THEN = r'\s*(?:/|,|:|and|then)\s*'
_INTERVAL = re.compile(
    r'(?<!after the )(?<!before the )(?<!-)\bE\d*MOM\b(?!s?\s+(?:is|was|are)\s+(?:done|over|finished))|\bevery\s+(?:\d+\s+)?minutes?\b|\bon\s+the\s+minute\b|\btabata\b'
    rf'|{_SECONDS}\s*(?:on|of\s+work|work){_THEN}{_SECONDS}'
    rf'|{_SECONDS}{_THEN}{_SECONDS}\s*(?:off|of\s+rest|rest)\b',
    re.I)
_REST_BETWEEN = re.compile(r'\brest\b[^.;]*\bbetween\s+(?:rounds|sets|stations|complexes)\b'
                           r'|\bbetween\s+(?:rounds|sets|stations|complexes)\b[^.;]*\brest\b', re.I)

# The templates whose screen counts rounds down and never a rest between them.
_NO_REST_PHASE = ('rounds', 'for_time')
# Movements a round's line draws (both renderers stop at three).
ROUND_LINE = 3

WORDS = {
    'warmup_in_prose': 'A warm-up is written in words only; the session has no warm-up step.',
    'cooldown_in_prose': 'A cool-down is written in words only; the session has no cool-down step.',
    'interval_in_prose': 'The words describe a clock (every minute, seconds on and off) but the '
                         'step has no interval clock.',
    'rest_unshown': 'A rest between rounds is written; this step\'s screen counts no rest.',
    'superset_unshown': 'A superset: the screens run all of one movement, then all of the other.',
    'components_over_three': 'A round of more than three movements; its line draws three.',
    'duplicate_exercise_id': 'One exercise is on two steps of the session; their logs share a key.',
    'unfilled_dropped': 'A slot nothing filled has no step and the screens say nothing of it.',
}


def _texts(*values) -> str:
    return ' '.join(str(v) for v in values if isinstance(v, str) and v)


def _quote(pattern: re.Pattern, text: str, width: int = 70) -> str:
    """The sentence a pattern was found in, shortened."""
    m = pattern.search(text)
    if not m:
        return ''
    start = max(text.rfind('.', 0, m.start()) + 1, 0)
    end = text.find('.', m.end())
    piece = text[start:end + 1 if end >= 0 else len(text)].strip()
    return piece if len(piece) <= width else piece[:width - 1].rstrip() + '…'


def session_findings(session: dict, encoded: dict, extra_text: str = '') -> list[dict]:
    """What `session` (stored shape, its archetype with its slots) writes in
    words that `encoded` (the watch's session, `?spec=1`) has no step or clock
    for. Each finding: {code, role, text} — `role` the slot it is about, None
    for the session; `text` the source's own words where there are any.
    `extra_text` is prose that belongs to the session and travels elsewhere (a
    templated category's advice, a contract block's note)."""
    arch = session.get('archetype') if isinstance(session.get('archetype'), dict) else {}
    slots = {s.get('role'): s for s in arch.get('slots') or [] if isinstance(s, dict) and s.get('role')}
    steps = encoded.get('exercises') or []
    screens = encoded.get('screens') or {}
    by_role = {e.get('slotRole'): e for e in steps}
    out: list[dict] = []

    def add(code: str, role: str | None = None, text: str = '') -> None:
        out.append({'code': code, 'role': role, 'text': text})

    # ── The session's words against its stages ──────────────────────────────
    said = {None: _texts(arch.get('notes'), arch.get('description'), extra_text)}
    for ea in session.get('exercises') or []:
        if isinstance(ea, dict) and ea.get('slot_role'):
            slot = slots.get(ea['slot_role']) or {}
            said[ea['slot_role']] = _texts(ea.get('notes'), ea.get('load_note'), slot.get('notes'),
                                           slot.get('load') if isinstance(slot.get('load'), str) else None)
    staged = {e.get('stage') for e in steps}
    for code, pattern, stage in (('warmup_in_prose', _WARM, 'prep'), ('cooldown_in_prose', _COOL, 'cooldown')):
        if stage in staged:
            continue
        hit = next(((role, text) for role, text in said.items() if pattern.search(text)), None)
        if hit:
            add(code, hit[0], _quote(pattern, hit[1]))

    # ── Each step's words against its screen ─────────────────────────────────
    folded_parents = {e.get('parentSlotRole') for e in steps if e.get('parentSlotRole')}
    children: dict = {}
    for e in steps:
        if e.get('parentSlotRole') in by_role and e.get('slotType') == 'amrap_movement':
            children.setdefault(e['parentSlotRole'], []).append(e)
    for e in steps:
        role = e.get('slotRole')
        template = (screens.get(e.get('screen')) or {}).get('template')
        text = said.get(role, '')
        slot = slots.get(role) or {}
        parent_tpl = (screens.get((by_role.get(e.get('parentSlotRole')) or {}).get('screen')) or {}).get('template')
        if template != 'interval' and parent_tpl != 'interval' and _INTERVAL.search(text):
            add('interval_in_prose', role, _quote(_INTERVAL, text))
        if template in _NO_REST_PHASE and not e.get('parentSlotRole'):
            rest = slot.get('rest_sec')
            if (isinstance(rest, (int, float)) and rest > 0) or _REST_BETWEEN.search(text):
                add('rest_unshown', role, _quote(_REST_BETWEEN, text) or f'rest_sec: {rest:g}')
        if template in _NO_REST_PHASE and role in folded_parents:
            counted = len(children.get(role) or []) + (1 if e.get('repsPerRound') or e.get('repScheme') else 0)
            if counted > ROUND_LINE:
                add('components_over_three', role, f'{counted} movements a round')
    groups = {}
    for role, slot in slots.items():
        group = slot.get('group')
        if isinstance(group, dict) and group.get('kind') == 'superset' and role in by_role:
            groups.setdefault(group.get('id'), []).append(role)
    for gid, roles in groups.items():
        if len(roles) > 1:
            add('superset_unshown', roles[0], ' + '.join(by_role[r].get('name') or r for r in roles))

    # ── Steps that share an exercise, slots that became no step ─────────────
    seen: dict = {}
    for e in steps:
        ex = e.get('exerciseId')
        if ex and ex in seen and seen[ex] != e.get('slotRole'):
            add('duplicate_exercise_id', e.get('slotRole'), f"{e.get('name')} (also {seen[ex]})")
        elif ex:
            seen[ex] = e.get('slotRole')
    for ea in session.get('exercises') or []:
        if not isinstance(ea, dict) or ea.get('exercise') or ea.get('meta') or ea.get('skip_exercise'):
            continue
        if ea.get('injury_skip'):
            continue
        add('unfilled_dropped', ea.get('slot_role'), '')
    return out


# What a package's author can put right in the files, and what is the
# screens' own limit today (said to an author, never held against a package).
AUTHORING = ('warmup_in_prose', 'cooldown_in_prose', 'interval_in_prose')
FIX = {
    'warmup_in_prose': 'Write the warm-up as slots that open the session (`stage: prep`), or as a warm-up '
                       "category the framework's days open with (`warm_up_category`, or a category's own "
                       '`warm_up: <category id>`); a note is shown on no watch during the step.',
    'cooldown_in_prose': 'Write the cool-down as slots that close the session (`stage: cooldown`), or as a '
                         "category the framework's days close with (`cool_down_category`).",
    'interval_in_prose': 'Make the slot an `emom` with `rounds`, `work_sec` and `rest_sec` (every minute on the '
                         'minute for 20 minutes is rounds: 20, work_sec: 60, rest_sec: 0; the movements of each '
                         'round are `amrap_movement` slots under it), so the clock runs it — or reword the text if '
                         'it describes no clock.',
}


def counts(findings: list[dict]) -> dict:
    """{code: n} over findings, every code present."""
    out = {c: 0 for c in CODES}
    for f in findings:
        out[f['code']] = out.get(f['code'], 0) + 1
    return out


def say(finding: dict) -> str:
    """One finding in a sentence, for a gate's warnings and the builder."""
    where = f" ({finding['role']})" if finding.get('role') else ''
    quote = f" — “{finding['text']}”" if finding.get('text') else ''
    return f"{WORDS[finding['code']]}{where}{quote}"
