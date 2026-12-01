"""The pre-workout briefing (src/briefing.py, src/briefing_spec.py): pure.

Sessions are the generator's own (a Wildman General Practice program, a
Starting Strength one, a templated one), the logs written by hand.
"""
from __future__ import annotations

import copy
import os
from datetime import date, timedelta

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''

import api  # noqa: E402
from src import briefing, briefing_spec, training_contract  # noqa: E402

EQUIPMENT = ['kettlebell', 'barbell', 'rack', 'plates', 'pull_up_bar', 'bench', 'open_space', 'rower',
             'dumbbell', 'jump_rope', 'box', 'rings', 'medicine_ball']
START = date(2026, 11, 2)   # a Monday
DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
_PROGRAMS: dict = {}


def program(philosophy: str, level: str, days: int = 4, weeks: int = 4) -> dict:
    key = (philosophy, level, days, weeks)
    if key not in _PROGRAMS:
        r = api.app.test_client().post('/api/programs/generate', json={
            'philosophy_id': philosophy, 'num_weeks': weeks, 'persist': False,
            'constraints': {'training_level': level, 'days_per_week': days, 'session_time_minutes': 60,
                            'equipment': EQUIPMENT, 'injury_flags': []}})
        body = r.get_json()
        assert r.status_code == 200 and body['weeks'], (philosophy, body.get('validation'))
        _PROGRAMS[key] = body
    return copy.deepcopy(_PROGRAMS[key])


def sessions(prog: dict) -> list[dict]:
    """Every session in calendar order: {date, key, session}."""
    out = []
    for wi, w in enumerate(prog['weeks']):
        for day in DAYS:
            for i, s in enumerate((w['schedule'].get(day) or [])):
                out.append({'date': str(START + timedelta(days=wi * 7 + DAYS.index(day))),
                            'key': f"{w['week_number']}-{day}-{i}", 'session': s, 'current': True})
    return out


def with_module(rows: list[dict], module: str) -> list[dict]:
    return [r for r in rows if any(m['id'] == module for m in r['session'].get('modules') or [])]


def confirm(row: dict, clean: bool = True, rpe: int = 6, weight: float | None = None) -> dict:
    outcomes = training_contract.confirmation_outcomes(row['session'], clean, rpe)
    if weight:
        for o in outcomes.values():
            o['weightKg'] = weight
    return dict(row, log={'completedAt': row['date'] + 'T07:00:00Z', 'exercises': outcomes})


def wildman_modules() -> dict:
    by_id = training_contract.modules_for('wildman_kettlebell', ['swing'], 'general_practice')
    return {k: {'name': m['name'], 'progression': m['progression']} for k, m in by_id.items()}


def item(doc: dict, ident: str) -> dict:
    return next(i for i in doc['items'] if i['id'] == ident)


def swing_briefing(history_of, at: int = 3):
    rows = sessions(program('wildman_kettlebell', 'intermediate'))
    swings = with_module(rows, 'swing')
    target = swings[at]
    doc = briefing.build(target['session'], date=target['date'], key=target['key'],
                         history=history_of(swings[:at], rows), modules=wildman_modules())
    return doc, swings, target


# ── The spec ──────────────────────────────────────────────────────────────────

def test_wildman_declares_its_briefing_and_the_defaults_follow():
    spec = briefing_spec.spec_for('wildman_kettlebell')
    assert spec['source'] == 'declared'
    ids = [e['id'] for e in spec['entries']]
    assert ids[:2] == ['density', 'technique'] and ids[-1] == 'default_exercise'


def test_a_package_without_the_file_gets_the_defaults():
    spec = briefing_spec.spec_for('starting_strength')
    assert spec['source'] == 'default'
    assert [e['id'] for e in spec['entries']] == [e['id'] for e in briefing_spec.DEFAULT_ENTRIES]
    assert briefing_spec.spec_for(None)['source'] == 'default'


def test_scope_keys_all_have_to_hold():
    entry = briefing_spec._normal({'id': 'x', 'same_as': 'module',
                                   'scope': {'progression_models': ['density_cycle'], 'slot_types': ['emom']}})
    assert briefing_spec.matches(entry, {'progression_model': 'density_cycle', 'slot_type': 'emom'})
    assert not briefing_spec.matches(entry, {'progression_model': 'density_cycle', 'slot_type': 'sets_reps'})
    named = briefing_spec._normal({'id': 'n', 'same_as': 'archetype', 'scope': {'named_workout': True}})
    assert not briefing_spec.matches(named, {'named_workout': False})


def test_spec_errors_name_what_the_package_lacks():
    doc = {'id': 'other', 'entries': [
        {'id': 'a', 'same_as': 'module', 'scope': {'modules': ['swing', 'nope'], 'exercises': ['ghost']}},
        {'id': 'a', 'same_as': 'exercise'}]}
    problems = briefing_spec.spec_errors(doc, 'pkg', modules={'swing'}, archetypes=set(), exercises=set())
    assert len(problems) == 4, problems


# ── Wildman: a density cycle ─────────────────────────────────────────────────

def test_the_swing_module_is_one_item_and_its_blocks_around_it_none():
    doc, _, target = swing_briefing(lambda swings, rows: [])
    ids = [i['id'] for i in doc['items']]
    assert 'module:swing' in ids
    assert not any('kb_deadlift' in i['exerciseIds'] or 'wk_kb_halo' in i['exerciseIds'] for i in doc['items'])
    swing = item(doc, 'module:swing')
    assert swing['title'] == 'Nerd Math Two-Hand Swing' and swing['entry'] == 'density'
    assert swing['today']['text'] == '10 × 12 · on the minute', swing['today']
    assert swing['cycle'] == {'step': 4, 'of': 32, 'stage': 1, 'stages': 4, 'text': 'Step 4 of 32 · stage 1 of 4'}
    assert swing['history'] == [] and swing['last'] is None and 'suggestion' not in swing
    assert swing['metric']['id'] == 'total_reps' and swing['today']['values']['total_reps'] == 120
    assert doc['headline'] == 'Nerd Math Two-Hand Swing · 10 × 12 · on the minute'
    assert doc['spec'] == 'declared' and doc['session']['key'] == target['key']


def test_clean_sessions_are_the_history_and_the_step_is_worded():
    doc, swings, _ = swing_briefing(lambda swings, rows: [confirm(r, weight=24) for r in swings])
    swing = item(doc, 'module:swing')
    assert [h['status'] for h in swing['history']] == ['clean'] * 3
    assert [h['values']['reps_per_round'] for h in swing['history']] == [6, 8, 10]
    assert swing['history'][-1]['text'] == '10 × 10 · 24 kg · RPE 6', swing['history'][-1]
    assert swing['last']['date'] == swings[2]['date'] and swing['times'] == 3
    assert swing['suggestion']['kind'] == 'next_step'
    assert swing['suggestion']['text'].startswith('2 more a round than '), swing['suggestion']
    assert doc['pending'] == []


def test_an_unconfirmed_session_is_said_first():
    def history(swings, rows):
        done = [confirm(r) for r in swings[:2]]
        return done + [dict(swings[2], log={'completedAt': swings[2]['date'] + 'T07:00:00Z', 'exercises': {}})]
    doc, swings, _ = swing_briefing(history)
    swing = item(doc, 'module:swing')
    assert [h['status'] for h in swing['history']] == ['clean', 'clean', 'unconfirmed']
    assert swing['suggestion']['kind'] == 'confirm_pending'
    assert 'not confirmed as clean' in swing['suggestion']['text']
    assert [p['sessionKey'] for p in doc['pending']] == [swings[2]['key']]
    assert swing['history'][2]['reason'] == 'unanswered'


def test_a_linked_workout_counts_as_done_but_unconfirmed_and_a_missed_day_as_nothing():
    doc, _, _ = swing_briefing(lambda swings, rows: [dict(swings[0], matched=True), dict(swings[1])])
    swing = item(doc, 'module:swing')
    assert [h['status'] for h in swing['history']] == ['unconfirmed'] and swing['times'] == 1


def test_a_session_that_was_not_clean_is_logged_not_clean():
    doc, _, _ = swing_briefing(lambda swings, rows: [confirm(swings[0], clean=False, rpe=9)], at=1)
    swing = item(doc, 'module:swing')
    assert swing['history'][0]['status'] == 'logged'
    assert swing['suggestion']['kind'] == 'confirm_pending'
    assert swing['history'][0]['reason'] == 'not_clean'


def test_a_clean_session_over_the_module_s_rpe_is_answered_and_said_as_such():
    """Clean at RPE 8 against a ceiling of 7 does not move the module on, and
    it is not a session to confirm: the athlete answered it."""
    def history(swings, rows):
        return [confirm(swings[0], weight=24), confirm(swings[1], rpe=8, weight=24)]
    doc, swings, _ = swing_briefing(history, at=2)
    swing = item(doc, 'module:swing')
    assert [h['status'] for h in swing['history']] == ['clean', 'logged']
    assert swing['history'][1]['reason'] == 'over_rpe' and 'reason' not in swing['history'][0]
    run = swing['exercises'][0]['run']
    assert [r.get('reason') for r in run] == [None, 'over_rpe'], run
    text = swing['suggestion']['text']
    assert swing['suggestion']['kind'] == 'confirm_pending'
    assert 'was clean at RPE 8, over the RPE 7 that moves this on' in text, text
    assert 'not confirmed' not in text and 'A rebuilt program repeats that stage.' in text
    assert doc['pending'] == []


def test_each_reason_a_session_did_not_count_has_its_own_words():
    def said(outcome_of):
        def history(swings, rows):
            row = confirm(swings[0], weight=24)
            for o in row['log']['exercises'].values():
                outcome_of(o)
            return [row]
        doc, swings, _ = swing_briefing(history, at=1)
        return item(doc, 'module:swing'), doc['pending'], swings
    swing, pending, _ = said(lambda o: o.update(clean=False))
    assert 'logged as not clean' in swing['suggestion']['text'] and pending == []
    swing, pending, _ = said(lambda o: o.update(rounds=1))
    assert 'short of what was written' in swing['suggestion']['text'] and pending == []
    swing, pending, swings = said(lambda o: o.pop('rpe'))
    assert 'has no RPE' in swing['suggestion']['text'] and 'RPE 7 or below' in swing['suggestion']['text']
    assert [p['sessionKey'] for p in pending] == [swings[0]['key']]
    swing, pending, swings = said(lambda o: o.pop('clean'))
    assert 'not confirmed as clean' in swing['suggestion']['text']
    assert swing['history'][0]['status'] == 'logged' and swing['history'][0]['reason'] == 'unanswered'
    assert [p['sessionKey'] for p in pending] == [swings[0]['key']]


def test_history_crosses_programs_by_module_and_keeps_to_the_entry_s_count():
    earlier = sessions(program('wildman_kettlebell', 'intermediate'))
    old = []
    for n, row in enumerate(with_module(earlier, 'swing')[:7]):
        on = str(START - timedelta(days=70 - n * 3))
        old.append(dict(confirm(dict(row, date=on)), current=False, key=None))
    doc, _, _ = swing_briefing(lambda swings, rows: old, at=0)
    swing = item(doc, 'module:swing')
    assert swing['times'] == 7 and len(swing['history']) == 6           # the file's `history: 6`
    assert all(h['sessionKey'] is None for h in swing['history'])
    assert doc['pending'] == [] and swing['suggestion']['kind'] == 'next_step'
    assert [h['date'] for h in swing['history']] == sorted(h['date'] for h in swing['history'])


def test_the_run_is_every_time_and_the_history_the_entry_s_count():
    earlier = sessions(program('wildman_kettlebell', 'intermediate'))
    old = []
    for n, row in enumerate(with_module(earlier, 'swing')[:7]):
        on = str(START - timedelta(days=70 - n * 3))
        old.append(dict(confirm(dict(row, date=on)), current=False, key=None))
    doc, _, _ = swing_briefing(lambda swings, rows: old, at=0)
    swing = item(doc, 'module:swing')
    (own,) = swing['exercises']
    assert len(swing['history']) == 6 == len(own['history']) and len(own['run']) == 7 == own['times'] == swing['times']
    assert [p['date'] for p in own['run']] == sorted(o['date'] for o in old)
    # One number a time: the file's chart, reps in all.
    assert own['metric'] == swing['metric'] and own['metric']['id'] == 'total_reps'
    assert all(p['value'] == h['values']['total_reps'] for p, h in zip(own['run'][1:], swing['history']))
    assert set(own['run'][0]) == {'date', 'dayText', 'status', 'isDeload', 'sessionKey', 'text', 'value', 'rpe'}
    assert own['run'][-1]['text'] == swing['history'][-1]['text']
    assert own['today']['value'] == swing['today']['values']['total_reps']
    assert own['timesText'] == '7 sessions'
    first, _, _ = swing_briefing(lambda swings, rows: [], at=0)
    assert item(first, 'module:swing')['exercises'][0]['timesText'] == 'First time'


def test_each_exercise_of_a_module_has_its_own_run_in_its_own_number():
    rows = sessions(program('bjj', 'elite', days=5))
    strength = [r for r in rows if any(ea['exercise']['id'] == 'trap_bar_deadlift' for ea in r['session']['exercises'])]
    first, again = strength[0], next(r for r in strength[1:] if r['session']['modules'][0].get('variant')
                                     == strength[0]['session']['modules'][0].get('variant'))
    done = dict(first, log={'completedAt': first['date'] + 'T07:00:00Z', 'exercises': {
        'trap_bar_deadlift': {'sets': [{'setIndex': k, 'repsActual': 5, 'weightKg': 100, 'completed': True}
                                       for k in range(4)]}}})
    doc = briefing.build(again['session'], date=again['date'], history=[done])
    it = next(i for i in doc['items'] if 'trap_bar_deadlift' in i['exerciseIds'])
    lift = next(e for e in it['exercises'] if e['exerciseId'] == 'trap_bar_deadlift')
    assert [p['text'] for p in lift['run']] == ['4 × 5 · 100 kg'] and lift['times'] == 1
    # What moves leads: the weight that was logged, not the count of sets.
    assert lift['metric']['id'] == 'weight' and lift['run'][0]['value'] == 100, lift
    assert 'value' not in lift['today']                              # today's weight is the athlete's own
    # Reps written in words leave the sets to count.
    pull = next(e for e in it['exercises'] if e['exerciseId'] == 'pull_up')
    assert pull['metric']['id'] == 'sets' and pull['times'] == 1 and pull['run'][0]['text'] == '3 × max'
    split = next(e for e in it['exercises'] if e['exerciseId'] != 'trap_bar_deadlift' and e['today']['values'].get('reps'))
    assert split['metric']['id'] == 'reps', split


def test_a_lift_s_run_is_drawn_in_its_weight():
    _, squats = _lift_rows()
    first, second = squats[0], squats[1]
    made = dict(first, log={'completedAt': first['date'] + 'T07:00:00Z', 'exercises': {
        'back_squat': {'made': True, 'weightKg': 60}}})
    squat = item(briefing.build(second['session'], date=second['date'], history=[made]), 'exercise:back_squat')
    (own,) = squat['exercises']
    assert own['metric']['id'] == 'weight' and [p['value'] for p in own['run']] == [60]
    assert own['run'][0]['status'] == 'made' and 'run' not in squat


def test_the_last_step_of_a_cycle_says_so():
    rows = sessions(program('wildman_kettlebell', 'intermediate'))
    target = copy.deepcopy(with_module(rows, 'swing')[0])
    for m in target['session']['modules']:
        if m['id'] == 'swing':
            m['forecast_step'] = 31
    doc = briefing.build(target['session'], date=target['date'], history=[], modules=wildman_modules())
    swing = item(doc, 'module:swing')
    assert swing['cycle']['step'] == 32 and swing['suggestion']['kind'] == 'cycle_end'


def test_two_modules_on_one_day_are_two_items_each_with_its_own_history():
    rows = sessions(program('wildman_kettlebell', 'intermediate'))
    shared = [r for r in rows if len(r['session'].get('modules') or []) > 1]
    assert shared, 'the program shares no day'
    target = shared[-1]
    doc = briefing.build(target['session'], date=target['date'], key=target['key'], modules=wildman_modules(),
                         history=[confirm(r) for r in rows if r['date'] < target['date']])
    mods = [m['id'] for m in target['session']['modules']]
    assert [i['id'] for i in doc['items']] == [f'module:{m}' for m in mods]
    for m in mods:
        assert item(doc, f'module:{m}')['times'] == len(
            [r for r in with_module(rows, m) if r['date'] < target['date']])


def test_a_module_of_two_exercises_is_read_exercise_by_exercise():
    rows = sessions(program('wildman_kettlebell', 'intermediate'))
    cp = with_module(rows, 'clean_press')
    done = [confirm(r) for r in cp[:2]]
    done[0]['log']['exercises']['wk_kb_clean_single']['weightKg'] = 20
    done[0]['log']['exercises']['wk_kb_press_single']['weightKg'] = 16
    target = cp[2]
    doc = briefing.build(target['session'], date=target['date'], history=done, modules=wildman_modules())
    it = item(doc, 'module:clean_press')
    assert [e['exerciseId'] for e in it['exercises']] == ['wk_kb_clean_single', 'wk_kb_press_single']
    clean, press = it['exercises']
    # Each arm inside every minute (the block's `each_side`): the count is one side's.
    assert clean['today']['text'] == '5 × 3 each side · on the minute', clean['today']
    assert clean['today']['values'] == {'rounds': 5, 'reps_per_round': 3, 'interval': 60, 'total_reps': 15}, clean['today']
    assert [h['text'] for h in clean['history']] == ['5 × 1 each side · 20 kg · RPE 6', '5 × 2 each side · RPE 6'], clean['history']
    assert [h['text'] for h in press['history']] == ['5 × 1 each side · 16 kg · RPE 6', '5 × 2 each side · RPE 6'], press['history']
    assert all(h['status'] == 'clean' for h in clean['history'] + press['history'])
    # The item's own row is one exercise's line, never the two joined.
    assert ';' not in it['history'][0]['text'] and 'Kettlebell' not in it['history'][0]['text']


def test_a_new_stage_is_said_as_one_not_as_a_sum_of_differences():
    rows = sessions(program('wildman_kettlebell', 'intermediate'))
    cp = with_module(rows, 'clean_press')
    last, target = copy.deepcopy(cp[0]), copy.deepcopy(cp[1])
    for row, (rounds, reps) in ((last, (5, 5)), (target, (10, 1))):
        for ea in row['session']['exercises']:
            if ea['load'].get('advances_module'):
                ea['load'].update(target_rounds=rounds, reps_per_round=reps)
        for m in row['session']['modules']:
            m['rounds'] = rounds
            m['requirements'] = {e: {'rounds': rounds, 'duration_sec': 0} for e in m['exercise_ids']}
    doc = briefing.build(target['session'], date=target['date'], history=[confirm(last)], modules=wildman_modules())
    text = item(doc, 'module:clean_press')['suggestion']['text']
    # Each side is said once, with today's numbers.
    assert text.startswith('A new stage: 10 × 1 each side. ') and text.endswith(' was 5 × 5.'), text
    assert 'fewer' not in text and 'more' not in text


# ── A loaded lift, a named workout, a standard ───────────────────────────────

def _lift_rows():
    rows = sessions(program('starting_strength', 'novice', days=3))
    squats = [r for r in rows if any(ea['exercise']['id'] == 'back_squat' for ea in r['session']['exercises'])]
    return rows, squats


def test_a_lift_is_followed_by_exercise_across_workouts_a_and_b():
    _, squats = _lift_rows()
    first, second = squats[0], squats[1]
    made = dict(first, log={'completedAt': first['date'] + 'T07:00:00Z', 'exercises': {
        'back_squat': {'made': True, 'weightKg': 60}}})
    doc = briefing.build(second['session'], date=second['date'], history=[made])
    squat = item(doc, 'exercise:back_squat')
    assert squat['entry'] == 'default_lift' and doc['spec'] == 'default'
    assert squat['history'][0]['status'] == 'made' and squat['history'][0]['values']['weight'] == 60
    missed = dict(made, log={'completedAt': made['log']['completedAt'], 'exercises': {
        'back_squat': {'made': False, 'weightKg': 60}}})
    assert item(briefing.build(second['session'], date=second['date'], history=[missed]),
                'exercise:back_squat')['history'][0]['status'] == 'missed'
    # The accessory that carries no progress makes no item.
    assert not any(i['id'] == 'exercise:chin_up' for i in doc['items'])


def test_a_lift_with_no_weight_yet_is_a_work_up():
    _, squats = _lift_rows()
    doc = briefing.build(squats[0]['session'], date=squats[0]['date'], history=[])
    assert item(doc, 'exercise:back_squat')['suggestion'] == {
        'kind': 'next_load', 'text': 'No weight yet: work up to a heavy set today and log it.'}


def test_a_named_workout_is_followed_by_its_archetype_and_its_warm_up_left_out():
    rows = sessions(program('horsemen_gpp', 'intermediate', days=5))
    target = next(r for r in rows if r['session'].get('pieces'))
    piece = target['session']['pieces'][0]
    earlier = dict(copy.deepcopy(target), date=str(START - timedelta(days=30)), current=False, key=None)
    lead = next(ea for ea in earlier['session']['exercises']
                if not str(ea.get('slot_role')).startswith('warm_up__'))
    earlier['log'] = {'completedAt': earlier['date'] + 'T07:00:00Z',
                      'exercises': {lead['exercise']['id']: {'rounds': 7}}}
    doc = briefing.build(target['session'], date=target['date'], history=[earlier])
    named = item(doc, f"archetype:{piece['archetype_id']}")
    assert named['title'] == piece['name'] and named['entry'] == 'default_named'
    assert named['history'][0]['status'] == 'logged'
    # Many movements have many numbers: none of them is "the number to beat".
    assert 'suggestion' not in named
    assert [e['exerciseId'] for e in named['exercises']] == named['exerciseIds'] and len(named['exercises']) > 1
    warm = (target['session'].get('warm_up') or {}).get('archetype_id')
    assert warm is None or not any(i['id'] == f'archetype:{warm}' for i in doc['items'])


def test_a_workout_with_one_result_has_a_number_to_beat():
    session = {'modality': 'conditioning', 'pieces': [{'category': 'girls', 'archetype_id': 'w_fran', 'name': 'Fran'}],
               'archetype': {'id': 'w_fran', 'name': 'Fran', '_package': 'p'},
               'exercises': [
                   {'exercise': {'id': 'thruster', 'name': 'Thruster'}, 'slot_type': 'for_time', 'slot_role': 'thruster',
                    'load': {'target_rounds': 3}},
                   {'exercise': {'id': 'pull_up', 'name': 'Pull-Up'}, 'slot_type': 'amrap_movement',
                    'slot_role': 'pull_up', 'load': {}}]}
    earlier = {'date': '2026-10-01', 'session': copy.deepcopy(session), 'current': False,
               'log': {'completedAt': '2026-10-01T07:00:00Z', 'exercises': {'thruster': {'durationSec': 372}}}}
    fran = item(briefing.build(session, date='2026-11-10', history=[earlier]), 'archetype:w_fran')
    assert fran['entry'] == 'default_named' and fran['suggestion']['kind'] == 'beat_last', fran
    assert fran['suggestion']['text'].endswith('on 1 Oct — the number to beat.'), fran['suggestion']


def test_a_contract_session_with_nothing_to_earn_is_read_as_written():
    rows = sessions(program('bjj', 'elite', days=5))
    strength = [r for r in rows if any(ea['exercise']['id'] == 'trap_bar_deadlift' for ea in r['session']['exercises'])]
    first, again = strength[0], next(r for r in strength[1:] if r['session']['modules'][0].get('variant')
                                     == strength[0]['session']['modules'][0].get('variant'))
    done = dict(first, log={'completedAt': first['date'] + 'T07:00:00Z', 'exercises': {
        'trap_bar_deadlift': {'sets': [{'setIndex': k, 'repsActual': 5, 'weightKg': 100, 'completed': True}
                                       for k in range(4)]}}})
    doc = briefing.build(again['session'], date=again['date'], history=[done])
    it = next(i for i in doc['items'] if 'trap_bar_deadlift' in i['exerciseIds'])
    assert it['entry'] == 'default_as_written' and it['kind'] == 'module'
    assert 'suggestion' not in it and doc['pending'] == []        # nothing to confirm, nothing to earn
    lift = next(e for e in it['exercises'] if e['exerciseId'] == 'trap_bar_deadlift')
    assert lift['today']['text'] == '4 × 5' and lift['history'][-1]['text'] == '4 × 5 · 100 kg', lift
    pull = next(e for e in it['exercises'] if e['exerciseId'] == 'pull_up')
    assert pull['today']['text'] == '3 × max', pull['today']          # the source's own words for the reps


def test_a_made_lift_says_the_next_weight_the_stored_program_does_not_carry_yet():
    _, squats = _lift_rows()
    first, second = copy.deepcopy(squats[0]), copy.deepcopy(squats[1])
    for row in (first, second):
        for ea in row['session']['exercises']:
            if ea['exercise']['id'] == 'back_squat':
                ea['load'].pop('weight_kg', None)
                ea['load']['work_up'] = False
    step = next(ea['load']['increment_kg'] for ea in first['session']['exercises']
                if ea['exercise']['id'] == 'back_squat')
    made = dict(first, log={'completedAt': first['date'] + 'T07:00:00Z', 'exercises': {
        'back_squat': {'made': True, 'weightKg': 60}}})
    text = item(briefing.build(second['session'], date=second['date'], history=[made]),
                'exercise:back_squat')['suggestion']['text']
    assert text.endswith(f'with the usual {step:g} kg step, {60 + step:g} kg today.'), text


def test_a_scored_slot_says_its_standard():
    session = {'modality': 'conditioning', 'archetype': {'id': 'row_test', 'name': '2 km row', '_package': 'p'},
               'exercises': [{'exercise': {'id': 'row', 'name': 'Row'}, 'slot_type': 'for_time',
                              'slot_role': 'main', 'standard': {'id': 'row_2k', 'result': 'duration'},
                              'load': {'distance_m': 2000}}]}
    doc = briefing.build(session, date='2026-11-10', history=[],
                         standards={'row_2k': {'id': 'row_2k', 'name': '2 km row', 'best': '7:40',
                                               'target': '7:30 for intermediate'}})
    row = item(doc, 'exercise:row')
    assert row['standard']['best'] == '7:40'
    assert row['suggestion'] == {'kind': 'standard_target', 'text': 'Your best is 7:40; 7:30 for intermediate.'}


def test_nothing_after_the_day_or_on_it_is_history():
    doc, _, target = swing_briefing(
        lambda swings, rows: [confirm(dict(r, date=target_date)) for r, target_date in
                              zip(swings[:2], ['2099-01-01', '2026-11-12'])], at=3)
    assert item(doc, 'module:swing')['times'] <= 1


# ── The route ─────────────────────────────────────────────────────────────────

def test_the_route_answers_from_the_stored_program():
    from src import db
    prog = program('wildman_kettlebell', 'intermediate')
    rows = sessions(prog)
    swings = with_module(rows, 'swing')
    logs = {r['key']: confirm(r, weight=24)['log'] for r in swings[:2]}
    stored = {'programStartDate': str(START), 'currentProgram': prog}
    keep = (db.get_user_program, api._health.get_session_logs, api._health.get_session_logs_by_uid,
            api._health.get_matches, api._today_for, api._active_version_or_none)
    db.get_user_program = lambda uid: stored
    api._health.get_session_logs = lambda uid: logs
    api._health.get_session_logs_by_uid = lambda uid: {}
    api._health.get_matches = lambda uid: []
    api._today_for = lambda tz: date.fromisoformat(swings[2]['date'])
    api._active_version_or_none = lambda uid: None
    try:
        client = api.app.test_client()
        r = client.get(f"/api/sessions/briefing?key={swings[2]['key']}")
        assert r.status_code == 200, r.get_data(as_text=True)
        doc = r.get_json()
        swing = item(doc, 'module:swing')
        assert swing['title'] == 'Nerd Math Two-Hand Swing' and swing['cycle']['step'] == 3
        assert [h['status'] for h in swing['history']] == ['clean', 'clean']
        assert doc['session']['date'] == swings[2]['date'] and doc['session']['packageId'] == 'wildman_kettlebell'
        assert client.get('/api/sessions/briefing?key=99-Monday-0').status_code == 404
        assert client.get('/api/sessions/briefing').status_code == 404
    finally:
        (db.get_user_program, api._health.get_session_logs, api._health.get_session_logs_by_uid,
         api._health.get_matches, api._today_for, api._active_version_or_none) = keep


# ── The session in parts, against last time ───────────────────────────────────

def _fran():
    return {'modality': 'conditioning', 'pieces': [{'category': 'girls', 'archetype_id': 'w_fran', 'name': 'Fran'}],
            'archetype': {'id': 'w_fran', 'name': 'Fran', '_package': 'p', 'duration_estimate_minutes': 15},
            'exercises': [
                {'exercise': {'id': 'row', 'name': 'Row'}, 'slot_type': 'time_domain',
                 'slot_role': 'warm_up__w_row__row', 'load': {'duration_minutes': 5}},
                {'exercise': {'id': 'thruster', 'name': 'Thruster'}, 'slot_type': 'for_time', 'slot_role': 'thruster',
                 'load': {'target_rounds': 3}},
                {'exercise': {'id': 'pull_up', 'name': 'Pull-Up'}, 'slot_type': 'amrap_movement',
                 'slot_role': 'pull_up', 'parent_slot_role': 'thruster', 'load': {}}]}


def test_the_parts_are_the_session_s_blocks_each_movement_pointing_at_its_item():
    doc, _, target = swing_briefing(lambda swings, rows: [confirm(r, weight=24) for r in swings])
    parts = doc['parts']
    assert parts and {p['stage'] for p in parts} >= {'main'}, [p['stage'] for p in parts]
    assert all(p['headline'] is not None and p['stageLabel'] for p in parts)
    # Every movement names the exercise prescribed for its slot.
    by_role = {ea['slot_role']: ea['exercise']['id'] for ea in target['session']['exercises'] if ea.get('exercise')}
    for p in parts:
        for m in p['movements']:
            assert m['exerciseId'] == by_role.get(m['role']), m
    followed = [m for p in parts for m in p['movements'] if m['itemId']]
    assert {m['itemId'] for m in followed} == {i['id'] for i in doc['items']}
    assert all(p['stage'] not in ('prep', 'cooldown') for p in parts for m in p['movements'] if m['itemId'])
    # What opens and closes the module is a part of the session and nobody's item.
    assert any(m['itemId'] is None for p in parts for m in p['movements'])


def test_a_package_with_no_file_of_its_own_has_parts_and_a_warm_up_nobody_follows():
    doc = briefing.build(_fran(), date='2026-11-10', history=[])
    assert doc['spec'] == 'default'
    stages = [p['stage'] for p in doc['parts']]
    assert stages[0] == 'prep' and 'main' in stages, stages
    warm = doc['parts'][0]['movements'][0]
    assert warm['exerciseId'] == 'row' and warm['itemId'] is None
    main = next(p for p in doc['parts'] if p['stage'] == 'main')
    assert [m['itemId'] for m in main['movements']] == ['archetype:w_fran'] * len(main['movements'])
    assert all((e['change'] == {'direction': 'new', 'text': 'First time'}) for e in doc['items'][0]['exercises'])
    assert doc['session']['summary']['text'] == '2 new' and 'last' not in doc['session']


def test_today_against_last_time_is_a_direction_and_a_few_words():
    doc, swings, _ = swing_briefing(lambda swings, rows: [confirm(r, weight=24) for r in swings])
    change = item(doc, 'module:swing')['exercises'][0]['change']
    assert change['direction'] == 'up' and change['text'] == '+2 a round', change
    assert change['against']['text'] == '10 × 10 · 24 kg · RPE 6' and change['against']['date'] == swings[2]['date']
    assert 'assumed' not in change
    summary = doc['session']['summary']
    assert summary['up'] >= 1 and summary['text'].startswith(f"{summary['up']} up")


def test_a_change_against_an_unconfirmed_session_says_it_assumes():
    doc, _, _ = swing_briefing(lambda swings, rows: [confirm(r) for r in swings[:2]]
                               + [dict(swings[2], matched=True)])
    change = item(doc, 'module:swing')['exercises'][0]['change']
    assert change['assumed'] is True and change['against']['status'] == 'unconfirmed', change


def test_each_direction_has_its_words():
    def row(values, status='clean', deload=False):
        return {'date': '2026-11-01', 'dayText': '1 Nov', 'status': status, 'isDeload': deload,
                '_parts': {'x': {'text': 'was', 'values': values}}}
    def change(today, was, **kw):
        return briefing._change(today, [row(was, **kw)], 'x', False)
    assert change({'weight': 60.0}, {'weight': 62.5})['text'] == '−2.5 kg'
    assert change({'weight': 60.0}, {'weight': 62.5})['direction'] == 'down'
    assert change({'rounds': 6.0}, {'rounds': 5.0})['text'] == '+1 round'
    assert change({'sets': 3.0, 'reps': 5.0, 'weight': 60.0}, {'sets': 3.0, 'reps': 5.0, 'weight': 60.0}) \
        == {'against': {'date': '2026-11-01', 'dayText': '1 Nov', 'text': 'was', 'status': 'clean'},
            'direction': 'same', 'text': 'Same'}
    # One number up and another down is a new stage, not a step.
    assert change({'rounds': 10.0, 'reps_per_round': 1.0}, {'rounds': 5.0, 'reps_per_round': 5.0})['direction'] == 'changed'
    # A weight found on the day compares with nothing: the last time is still said.
    worked_up = change({'sets': None, 'weight': None}, {'weight': 60.0})
    assert 'direction' not in worked_up and worked_up['against']['text'] == 'was'
    # The last time that was not a deload is the one to compare with.
    both = briefing._change({'weight': 60.0}, [row({'weight': 57.5}), row({'weight': 40.0}, deload=True)], 'x', False)
    assert both['text'] == '+2.5 kg'


def test_a_workout_done_for_time_is_drawn_in_its_clock_and_prescribes_no_change():
    session = _fran()
    earlier = [{'date': f'2026-{m}-01', 'session': copy.deepcopy(session), 'current': False,
                'log': {'completedAt': f'2026-{m}-01T07:00:00Z', 'exercises': {'thruster': {'durationSec': sec}}}}
               for m, sec in (('09', 372), ('10', 342))]
    fran = item(briefing.build(session, date='2026-11-10', history=earlier), 'archetype:w_fran')
    thruster = fran['exercises'][0]
    assert thruster['metric']['id'] == 'time' and [p['value'] for p in thruster['run']] == [6.2, 5.7], thruster
    assert 'direction' not in thruster['change'] and thruster['change']['against']['dayText'] == '1 Oct'


def test_a_cap_is_never_drawn_as_a_clock():
    session = _fran()
    session['exercises'][1]['load']['time_minutes'] = 10
    matched = {'date': '2026-09-01', 'session': copy.deepcopy(session), 'current': False, 'log': None,
               'matched': True}
    logged = {'date': '2026-10-01', 'session': copy.deepcopy(session), 'current': False,
              'log': {'completedAt': '2026-10-01T07:00:00Z', 'exercises': {'thruster': {'durationSec': 342}}}}
    only_matched = item(briefing.build(session, date='2026-11-10', history=[matched]), 'archetype:w_fran')
    thruster = only_matched['exercises'][0]
    assert (thruster.get('metric') or {}).get('id') != 'time', thruster.get('metric')
    assert all(p.get('value') != 10 for p in thruster['run']) and thruster['today'].get('value') != 10, thruster
    both = item(briefing.build(session, date='2026-11-10', history=[matched, logged]), 'archetype:w_fran')
    thruster = both['exercises'][0]
    assert thruster['metric']['id'] == 'time' and [p.get('value') for p in thruster['run']] == [None, 5.7], thruster
    assert 'value' not in thruster['today'], thruster['today']


def _lifts(*ids):
    return {'modality': 'strength', 'archetype': {'id': 'a_' + '_'.join(ids), 'name': 'Lifts', '_package': 'p'},
            'exercises': [{'exercise': {'id': i, 'name': i.title()}, 'slot_type': 'sets_reps', 'slot_role': i,
                           'load': {'sets': 3, 'reps': 5, 'weight_kg': 60}} for i in ids]}


def test_last_done_is_the_day_with_the_most_of_today_and_its_effort_today_s_exercises():
    def done(day, ids, rpes):
        return {'date': day, 'session': _lifts(*ids), 'current': False,
                'log': {'completedAt': day + 'T07:00:00Z', 'exercises': {
                    i: {'sets': [{'setIndex': 0, 'repsActual': 5, 'weightKg': 60, 'rpe': r, 'completed': True}]}
                    for i, r in zip(ids, rpes)}}}
    earlier = [done('2026-11-05', ('squat', 'bench'), (7, 6)), done('2026-11-09', ('squat', 'deadlift'), (7, 10))]
    last = briefing.build(_lifts('squat', 'bench'), date='2026-11-10', history=earlier)['session']['last']
    assert last['date'] == '2026-11-05' and last['rpe'] == 7, last
    # With only the other day behind it, that day is the last time, by today's lift alone.
    last = briefing.build(_lifts('squat', 'bench'), date='2026-11-10', history=earlier[1:])['session']['last']
    assert last['date'] == '2026-11-09' and last['rpe'] == 7, last


def test_the_session_says_when_it_was_last_done_and_how_hard():
    def logged(swings, rows):
        done = [confirm(r, rpe=6, weight=24) for r in swings]
        done[-1]['log']['avgHR'] = 141.6
        return done
    doc, swings, _ = swing_briefing(logged)
    last = doc['session']['last']
    assert last['date'] == swings[2]['date'] and last['rpe'] == 6 and last['avgHr'] == 142, last
    assert last['text'] == f"Last done {last['dayText']} · RPE 6 · 142 bpm"
    first, _, _ = swing_briefing(lambda swings, rows: [], at=0)
    assert 'last' not in first['session']
    assert first['session']['icon'] and first['session']['minutes']


def test_the_week_is_worded_for_the_header():
    doc = briefing.build(_fran(), date='2026-11-10', week={'index': 7, 'of': 16, 'phaseName': 'Build'})
    assert doc['session']['weekText'] == 'Week 8 of 16 · Build'
    assert 'weekText' not in briefing.build(_fran(), date='2026-11-10')['session']
    absolute = briefing.build(_fran(), date='2026-11-10', week={'index': 0, 'of': 16, 'number': 16, 'phaseName': 'Base'})
    assert absolute['session']['weekText'] == 'Week 16 · Base'
    same = briefing.build(_fran(), date='2026-11-10', week={'index': 7, 'of': 16, 'number': 8})
    assert same['session']['weekText'] == 'Week 8 of 16'


# ── The fixture the phone decodes ─────────────────────────────────────────────

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'briefing_fixture.json')


def fixture_document() -> dict:
    """A Wildman day with three earlier sessions — two clean, the last one
    done but unconfirmed, with a heart rate — as the route answers it."""
    def history(swings, rows):
        done = [confirm(r, rpe=6, weight=24) for r in swings[:2]] + [dict(swings[2], matched=True)]
        done[1]['log']['avgHR'] = 141.6
        return done
    doc, _, _ = swing_briefing(history)
    doc['session']['weekText'] = 'Week 2 of 4 · General Practice'
    return doc


def test_the_fixture_is_what_the_server_answers():
    import json
    with open(FIXTURE) as f:
        assert json.load(f) == json.loads(json.dumps(fixture_document())), \
            'data/briefing_fixture.json is stale: test_briefing.py --write'


if __name__ == '__main__':
    import sys
    if '--write' in sys.argv:
        import json
        with open(FIXTURE, 'w') as f:
            json.dump(fixture_document(), f, indent=1, ensure_ascii=False)
            f.write('\n')
        print(f'wrote {FIXTURE}')
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print(f'ok    {name}')
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f'FAIL  {name}: {type(e).__name__}: {e}')
    raise SystemExit(1 if failed else 0)
