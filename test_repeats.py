"""Rounds of blocks (src/repeats.py): what the watches get, what the volume counts.

    SUPABASE_URL='' .venv/bin/python test_repeats.py            # the checks
    SUPABASE_URL='' .venv/bin/python test_repeats.py --write    # and data/repeat_unroll_fixture.json

The fixture is a stored Fight Gone Bad session and the steps the server
unrolls from it without folding an interval's movements (`spec=0`), for the
phone's offline player (PlayerFallback), which builds its steps the same way
from the stored program and unrolls them alike (RepeatUnrollTests).
"""
from __future__ import annotations

import json
import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _ROOT)
os.environ.setdefault('SUPABASE_URL', '')

from src import fidelity, manual_builder as mb, progression, repeats, summary, week_template  # noqa: E402

FIXTURE = os.path.join(_ROOT, 'data', 'repeat_unroll_fixture.json')
FAILED: list[str] = []


def check(label, ok, detail=None):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}")
    if not ok:
        FAILED.append(label)
        if detail is not None:
            print(f'       {str(detail)[:600]}')


CAT = mb.catalog()
EX = CAT['exercises']
ROW = next(i for i, e in sorted(EX.items()) if 'row' in i and 'aerobic_base' in (e.get('modality') or []))
FGB = {'name': 'Fight Gone Bad', 'modality': 'mixed_modal_conditioning', 'blocks': [
    {'kind': 'practice', 'stage': 'prep', 'minutes': 5, 'movements': [{'exercise_id': 'squat_air'}]},
    {'kind': 'repeat', 'rounds': 3, 'rest_sec': 60, 'rest_after_sec': 120, 'blocks': [
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'wall_ball', 'start_kg': 9}]},
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'box_jump'}]},
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'push_press', 'start_kg': 35}]},
        {'kind': 'interval', 'rounds': 1, 'work_sec': 60, 'rest_sec': 30, 'movements': [
            {'exercise_id': 'burpee', 'reps': 5}, {'exercise_id': 'push_up', 'reps': 5}]},
    ]},
    {'kind': 'sets', 'stage': 'cooldown', 'movements': [{'exercise_id': 'push_up', 'sets': 2, 'reps': 10}]},
]}


def stored_session() -> dict:
    """FGB as a program stores it: each slot's assignment with its as-written load."""
    arch, problems = mb.to_archetype(FGB, 'u1_ms_fgb', CAT)
    assert arch, problems
    exercises = []
    for slot in arch['slots']:
        ex = EX[slot['exercise_filter']['exercise_ids'][0]]
        exercises.append({
            'exercise': {k: ex.get(k) for k in ('id', 'name', 'category', 'movement_patterns', 'equipment')},
            'slot_type': slot['slot_type'], 'slot_role': slot['role'],
            'parent_slot_role': slot.get('parent_slot_role'), 'rest_sec': slot.get('rest_sec'),
            'load': progression.calculate_load(ex, slot, 'as_written', 1, 'build', 'intermediate', False),
        })
    return {'modality': arch['modality'], 'archetype': arch, 'exercises': exercises}


def test_rounds_of():
    print('how many times a slot is done')
    check('once outside rounds', repeats.rounds_of({}) == 1 and repeats.rounds_of(None) == 1)
    check('its rounds inside', repeats.rounds_of({'repeat': {'id': 'b1', 'rounds': 3}}) == 3)
    check('never fewer than once', repeats.rounds_of({'repeat': {'id': 'b1', 'rounds': 0}}) == 1)


def test_unroll():
    print('the watches get every round written out')
    steps = [{'slotRole': 'a', 'focus': 'Easy'},
             {'slotRole': 'b', '_repeat': {'id': 'r', 'rounds': 2, 'rest_sec': 30, 'rest_after_sec': 90}},
             {'slotRole': 'c', 'focus': '2 Clean · 1 Press', 'restAfterSec': 15,
              '_repeat': {'id': 'r', 'rounds': 2, 'rest_sec': 30, 'rest_after_sec': 90}},
             {'slotRole': 'd', '_repeat': {'id': 's', 'rounds': 1, 'for_time': True}}]
    out = repeats.unroll(steps)
    check('a step outside rounds is as it was', out[0] == {'slotRole': 'a', 'focus': 'Easy'}, out[0])
    check('the steps inside, once a round, in order', [s['slotRole'] for s in out] == ['a', 'b', 'c', 'b', 'c', 'd'])
    check('each says its round in its line, before its own',
          [s.get('focus') for s in out[1:5]] == ['Round 1 of 2', 'Round 1 of 2 · 2 Clean · 1 Press',
                                                 'Round 2 of 2', 'Round 2 of 2 · 2 Clean · 1 Press'], out)
    check('…and as data', [(s['round'], s['rounds'], s['repeatId']) for s in out[1:5]]
          == [(1, 2, 'r'), (1, 2, 'r'), (2, 2, 'r'), (2, 2, 'r')])
    check('the rest between rounds after a round, the rest after the last after the last',
          [s.get('restAfterSec') for s in out[1:5]] == [None, 30, None, 90])
    check('one round raced is for time', out[5]['focus'] == 'For time' and out[5]['rounds'] == 1)
    check('no step keeps the rounds', not any(repeats.KEY in s for s in out))
    piece = [{'slotRole': 'p', '_repeat': {'id': 'r', 'rounds': 2, 'rest_sec': 60}},
             {'slotRole': 'p_2', 'parentSlotRole': 'p', '_repeat': {'id': 'r', 'rounds': 2, 'rest_sec': 60}}]
    check('the rest is on a piece, never on its movement, which the clients fold into it',
          [s.get('restAfterSec') for s in repeats.unroll(piece)] == [60, None, None, None])
    check('the steps given are left alone', repeats.KEY in steps[1])


def test_payload(write: bool = False):
    print("today-session's steps: Fight Gone Bad on the watch")
    import api
    session = stored_session()
    body = api.encode_watch_session(session, '1-Monday-0', spec_level=1)
    steps = body['exercises']
    names = [s['name'] for s in steps]
    check('the warm-up, four stations three times, the cool-down', len(steps) == 1 + 4 * 3 + 1, names)
    stations = steps[1:13]
    check('a station is a timed step of a minute that asks for its reps', all(
        s.get('maxReps') and s.get('durationMinutes') == 1 and s.get('logs') == ['reps']
        for s in stations if s['slotType'] == 'amrap'), stations[0])
    check('…its screen a countdown', body['screens'][stations[0]['screen']]['template'] == 'timed',
          body['screens'][stations[0]['screen']])
    check('the interval inside is one step a round, its movements in its line',
          [s['focus'].split(' · ')[:3] for s in stations if s['slotType'] == 'emom']
          == [[f'Round {r} of 3', '5 Burpee', f"5 {EX['push_up']['name']}"] for r in (1, 2, 3)],
          [s.get('focus') for s in stations if s['slotType'] == 'emom'])
    check('a minute between rounds, two after the last', [s.get('restAfterSec') for s in stations]
          == [None, None, None, 60] * 2 + [None, None, None, 120], [s.get('restAfterSec') for s in stations])
    check('each step says its round', [s['round'] for s in stations] == [1] * 4 + [2] * 4 + [3] * 4)
    check('the steps outside are not in rounds', 'round' not in steps[0] and 'round' not in steps[-1])
    check('no step carries the server\'s own keys', not any(k.startswith('_') for s in steps for k in s), steps[1])
    plain = api.encode_watch_session(session, '1-Monday-0', spec_level=0)['exercises']
    check('an older build gets the rounds too (its interval unfolded)',
          [s['round'] for s in plain if s.get('round') and s['slotType'] != 'amrap_movement']
          == [s['round'] for s in stations], [s.get('round') for s in plain])
    if write:
        with open(FIXTURE, 'w', encoding='utf-8') as fh:
            json.dump({'session': session, 'steps': [{k: s.get(k) for k in (
                'exerciseId', 'slotRole', 'round', 'rounds', 'repeatId', 'restAfterSec', 'focus')}
                for s in plain]}, fh, indent=1, sort_keys=True)
            fh.write('\n')
        print(f'  wrote {os.path.relpath(FIXTURE, _ROOT)}')
    with open(FIXTURE, encoding='utf-8') as fh:
        recorded = json.load(fh)
    check('the phone\'s fixture is what the server unrolls (test_repeats.py --write)', recorded['steps'] == [
        {k: s.get(k) for k in ('exerciseId', 'slotRole', 'round', 'rounds', 'repeatId', 'restAfterSec',
                               'focus')} for s in plain])


def test_volume():
    print('what the volume counts: each round')
    session = stored_session()
    once = {**session, 'exercises': [{**ea, 'load': {k: v for k, v in ea['load'].items() if k != 'repeat'}}
                                     for ea in session['exercises']]}
    import api
    week = lambda s: {'week_number': 1, 'schedule': {'Monday': [s]}}  # noqa: E731
    thrice, single = api._week_volume(week(session)), api._week_volume(week(once))
    check('the week\'s minutes count the stations three times',
          thrice['total_minutes'] - single['total_minutes'] == 2 * 3, (thrice, single))
    timed = lambda s: {**s, 'exercises': [ea for ea in s['exercises'] if ea['slot_type'] != 'sets_reps']}  # noqa: E731
    check('fidelity\'s minutes too', fidelity.session_minutes(timed(session)) - fidelity.session_minutes(timed(once))
          == 2 * (3 + 2), (fidelity.session_minutes(timed(session)), fidelity.session_minutes(timed(once))))
    strength = {**session, 'modality': 'max_strength'}
    check('and the sets', summary._week_metrics(week(strength))['strength_sets']
          == summary._week_metrics(week({**once, 'modality': 'max_strength'}))['strength_sets'])


def test_composed_day():
    print("a composed day keeps two pieces' rounds apart")
    arch, _ = mb.to_archetype(FGB, 'u1_ms_fgb', CAT)
    slots = week_template._prefixed(arch, 'p1__')
    check('the rounds are named with the piece', {s['repeat']['id'] for s in slots if s.get('repeat')} == {'p1__b2'},
          [s.get('repeat') for s in slots])
    check('the archetype is left alone', {s['repeat']['id'] for s in arch['slots'] if s.get('repeat')} == {'b2'})


if __name__ == '__main__':
    test_rounds_of()
    test_unroll()
    test_payload(write='--write' in sys.argv)
    test_volume()
    test_composed_day()
    if FAILED:
        print(f'\nFAILED: {", ".join(FAILED)}')
        sys.exit(1)
    print('\nall passed')
