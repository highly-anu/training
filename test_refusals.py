#!/usr/bin/env python3
"""Why a program is refused: the shape, the patch, and the routes that answer it.

    SUPABASE_URL='' .venv/bin/python test_refusals.py            # check
    SUPABASE_URL='' .venv/bin/python test_refusals.py --write    # re-record data/refusal_fixture.json

The sweep over every track and profile is tools/check_refusals.py; this is the
pure half (src/refusals.py, constraint_impact.follow_fixes) and one refusal of
each cause through the routes, recorded for the clients' decoders.
"""
import json
import os
import sys
from unittest.mock import patch

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import constraint_impact, refusals  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'refusal_fixture.json')
_failed = 0


def check(name, ok, detail=''):
    global _failed
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f' {detail}' if not ok and detail != '' else ''))
    _failed += 0 if ok else 1


def test_shape():
    print('the shape')
    r = refusals.reason('X', 'Needs a barbell.', cause='equipment', fix='Add a barbell.',
                        patch={'equipment_add': ['barbell']}, needs={'equipment': ['barbell']})
    check('the keys clients have always read are kept',
          (r['code'], r['message'], r['suggested_fix']) == ('X', 'Needs a barbell.', 'Add a barbell.'))
    check('with the cause, the severity and the fix a client applies',
          r['cause'] == 'equipment' and r['severity'] == 'error'
          and r['fix'] == {'text': 'Add a barbell.', 'patch': {'equipment_add': ['barbell']}}, r)
    check('no needs, have or fix where none is given',
          set(refusals.reason('Y', 'm', cause='method')) == {'code', 'message', 'suggested_fix', 'severity', 'cause'})
    for bad in (dict(cause='weather'), dict(cause='days', patch={'sleep_more': True})):
        try:
            refusals.reason('Z', 'm', **bad)
            check(f'refuses {bad}', False)
        except ValueError:
            check(f'refuses {sorted(bad)[-1]} it does not know', True)
    old = refusals.complete({'code': 'OLD', 'message': 'm'})
    check('an entry from before the shape is completed, as the engine\'s',
          old['cause'] == 'engine' and old['severity'] == 'error' and old['suggested_fix'] is None)


def test_patch():
    print('a patch')
    athlete = {'equipment': ['kettlebell'], 'injury_flags': ['a', 'b'], 'days_per_week': 2,
               'weekly_schedule': {'Monday': {}}, 'day_configs': {1: {}}, 'preferred_days': [1],
               'weekday_session_minutes': 40, 'mastered_exercises': ['swing']}
    out = refusals.apply_patch(athlete, {'equipment_add': ['barbell', 'kettlebell']})
    check('adds equipment once, and leaves the input alone',
          out['equipment'] == ['kettlebell', 'barbell'] and athlete['equipment'] == ['kettlebell'])
    check('removes the named flags only',
          refusals.apply_patch(athlete, {'injury_flags_remove': ['a']})['injury_flags'] == ['b'])
    days = refusals.apply_patch(athlete, {'days_per_week': 4})
    check('days replace the weekly schedule and what it derives',
          days['days_per_week'] == 4 and not {'weekly_schedule', 'day_configs', 'preferred_days',
                                              'weekday_session_minutes'} & set(days), sorted(days))
    confirmed = refusals.apply_patch(athlete, {'confirm': {'kettlebell_count': 2, 'mastered_exercises': ['jerk']}})
    check('confirming joins what is learned and sets a count',
          confirmed['mastered_exercises'] == ['swing', 'jerk'] and confirmed['kettlebell_count'] == 2)
    merged = refusals.merge_patches([{'equipment_add': ['a'], 'confirm': {'mastered_exercises': ['x']}},
                                     {'equipment_add': ['b', 'a'], 'days_per_week': 3,
                                      'confirm': {'mastered_exercises': ['y'], 'kettlebell_count': 2}}])
    check('patches merge: lists join (inside confirm too), a later number wins',
          merged == {'equipment_add': ['a', 'b'], 'days_per_week': 3,
                     'confirm': {'mastered_exercises': ['x', 'y'], 'kettlebell_count': 2}}, merged)
    try:
        refusals.apply_patch(athlete, {'nope': 1})
        check('an unknown patch key raises', False)
    except ValueError:
        check('an unknown patch key raises', True)


def test_exceptions():
    print('exceptions')
    from src.training_contract import ContractError
    known = refusals.from_exception(
        ContractError('Needs rings.', cause='equipment', fix='Add rings.', patch={'equipment_add': ['rings']}),
        'TRAINING_CONTRACT_UNFULFILLED')
    check('a contract refusal with a cause keeps its code, cause and patch',
          known['code'] == 'TRAINING_CONTRACT_UNFULFILLED' and known['cause'] == 'equipment'
          and known['fix']['patch'] == {'equipment_add': ['rings']})
    ours = refusals.from_exception(ContractError('A module cursor was advanced.'), 'TRAINING_CONTRACT_UNFULFILLED')
    check('one without is the engine\'s, and says the fault is the app\'s',
          ours['code'] == 'ENGINE_INVARIANT' and ours['cause'] == 'engine' and "app's" in ours['message'], ours)


def test_follow():
    print('following fixes')
    # A refusal names one thing at a time: days first, then the barbell.
    def answer(constraints):
        if constraints.get('days_per_week', 0) < 3:
            return {'weeks': [], 'refusal': {'reasons': [refusals.reason(
                'D', 'Needs 3 days.', cause='days', fix='Train 3 days.', patch={'days_per_week': 3})]}}
        if 'barbell' not in constraints.get('equipment', []):
            return {'weeks': [], 'refusal': {'reasons': [refusals.reason(
                'E', 'Needs a barbell.', cause='equipment', fix='Add a barbell.',
                patch={'equipment_add': ['barbell']})]}}
        return {'weeks': [{}]}

    def run(athlete, **kw):
        return constraint_impact.follow_fixes(
            answer(athlete), lambda fix: answer(refusals.apply_patch(athlete, fix)), **kw)

    one = run({'days_per_week': 2, 'equipment': ['barbell']})
    check('one fix that reaches a program is that dimension alone',
          one['generates'] and constraint_impact.unblocked_by_fixes(one) == [{
              'cause': 'schedule', 'kind': 'days', 'text': 'Train 3 days.', 'patch': {'days_per_week': 3}}],
          constraint_impact.unblocked_by_fixes(one))
    two = run({'days_per_week': 2, 'equipment': []})
    said = constraint_impact.unblocked_by_fixes(two)
    check('a fix that uncovers the next is followed, and said as both together',
          two['generates'] and said[0]['cause'] == 'combined' and said[0]['kinds'] == ['days', 'equipment']
          and said[0]['patch'] == {'days_per_week': 3, 'equipment_add': ['barbell']}, said)
    check('the steps run out', not run({'days_per_week': 2, 'equipment': []}, max_steps=1)['generates'])
    dead = constraint_impact.follow_fixes(
        {'weeks': [], 'refusal': {'reasons': [refusals.reason('M', 'No such session.', cause='method')]}},
        lambda fix: {'weeks': []})
    check('a refusal with no fix reaches nothing, and tries nothing',
          not dead['generates'] and dead['steps'] == [] and constraint_impact.unblocked_by_fixes(dead) == [])
    stuck = constraint_impact.follow_fixes(
        answer({'days_per_week': 2}), lambda fix: answer({'days_per_week': 2}))
    check('a fix that changes nothing stops', not stuck['generates'] and len(stuck['steps']) == 2, stuck)


# One refusal of each kind, through the route. The fixture is these answers'
# reasons: what a client decodes.
CASES = {
    'equipment': {'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
                  'constraints': {'training_level': 'novice', 'days_per_week': 3, 'equipment': ['kettlebell']}},
    'injury': {'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
               'constraints': {'training_level': 'novice', 'days_per_week': 3,
                               'injury_flags': ['shoulder_impingement']}},
    'level': {'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
              'constraints': {'training_level': 'intermediate', 'days_per_week': 3}},
    'proficiency': {'philosophy_id': 'wildman_kettlebell', 'track_id': 'pentathlon', 'num_weeks': 2,
                    'constraints': {'days_per_week': 4, 'equipment': ['kettlebell']}},
    'days': {'philosophy_id': 'crossfit', 'track_id': 'constantly_varied', 'num_weeks': 2,
             'constraints': {'days_per_week': 3}},
    'minutes': {'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
                'constraints': {'training_level': 'novice', 'days_per_week': 3, 'session_time_minutes': 30}},
    'track': {'philosophy_id': 'crossfit', 'track_id': 'no_such_track', 'constraints': {'days_per_week': 5}},
    'request': {'philosophy_id': 'crossfit', 'constraints': {'weekly_schedule': {'Funday': {}}}},
}


def test_routes():
    print('the routes')
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    recorded = {}
    with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
        for cause, body in CASES.items():
            r = client.post('/api/programs/generate', json={**body, 'persist': False})
            answer = r.get_json()
            reasons = answer.get('reasons') if r.status_code == 422 else (answer.get('refusal') or {}).get('reasons')
            recorded[cause] = {'status': r.status_code, 'reasons': reasons}
            check(f'{cause}: refused for that cause, with words',
                  bool(reasons) and reasons[0]['cause'] == cause and bool(reasons[0]['message'])
                  and reasons[0]['message'] in (answer.get('detail') or ''),
                  (r.status_code, reasons))
            if r.status_code == 200:
                check(f'{cause}: the validation errors are the same reasons, and nothing was built',
                      answer['validation']['errors'] == reasons and answer['weeks'] == []
                      and answer['validation']['feasible'] is False)
        for name, body in (('a length that is no number', {**CASES['days'], 'num_weeks': 'twelve'}),
                           ('a session kind nobody knows',
                            {'philosophy_id': 'crossfit',
                             'constraints': {'weekly_schedule': {'Monday': {'session1': 'nap'}}}})):
            r = client.post('/api/programs/generate', json={**body, 'persist': False})
            check(f'{name} is a 422 with a reason, not a 500',
                  r.status_code == 422 and r.get_json()['reasons'][0]['cause'] == 'request', r.status_code)
        r = client.post('/api/programs/generate', json={
            'philosophy_id': 'crossfit', 'num_weeks': 1, 'persist': False,
            'constraints': {'days_per_week': 5, 'equipment': ['barbell', 'hoverboard'],
                            'injury_flags': ['bruised_ego']}})
        codes = {w['code'] for w in r.get_json()['validation']['warnings']}
        check('an implement or a flag nothing defines is said, not read as nothing',
              {'UNKNOWN_EQUIPMENT', 'UNKNOWN_INJURY_FLAG'} <= codes, sorted(codes))

        # More days than the method is written for is not a refusal.
        many = client.post('/api/programs/generate', json={
            'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
            'persist': False, 'constraints': {'training_level': 'novice', 'days_per_week': 6}}).get_json()
        trained = [sum(1 for sessions in w['schedule'].values() if sessions) for w in many['weeks']]
        check('more days than written builds, on the written days',
              trained == [3, 3] and many['constraints']['days_per_week'] == 6, (trained, many.get('detail')))
        check('and says the other days rest: a note, the first compromise, schedule_fit',
              any(i['code'] == 'EXTRA_DAYS_REST' and i['cause'] == 'days' for i in many['validation']['info'])
              and 'at most 4 training days' in many['compromises'][0]
              and many['schedule_fit'] == {'mode': 'as_written', 'written_days': 4, 'days': 6,
                                           'text': many['compromises'][0]}, many.get('schedule_fit'))

        # What would let it build is the refusal's own fix, with its patch.
        impact = client.post('/api/programs/impact', json=CASES['equipment']).get_json()
        check('impact: the fix that unblocks it carries its patch',
              impact['feasible'] is False and impact['unblocked_by'][0]['cause'] == 'equipment'
              and set(impact['unblocked_by'][0]['patch']['equipment_add']) >= {'barbell', 'rack', 'plates'}
              and impact['refused']['reasons'][0]['cause'] == 'equipment', impact.get('unblocked_by'))
        impact = client.post('/api/programs/impact', json=CASES['track'])
        check('impact: a request refused with a status is explained, not passed through',
              impact.status_code == 200 and impact.get_json()['feasible'] is False
              and impact.get_json()['refused']['reasons'][0]['cause'] == 'track', impact.status_code)
        base = {'training_level': 'novice', 'days_per_week': 3}
        change = client.post('/api/programs/constraint-change', json={
            'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
            'baseline_constraints': base, 'constraints': {**base, 'equipment': ['kettlebell']}}).get_json()
        check('constraint-change: settings that refuse the program say so, with why',
              change.get('refused') is True and change['reasons'][0]['cause'] == 'equipment', change.get('reasons'))
    if '--write' in sys.argv:
        with open(FIXTURE, 'w') as f:
            json.dump(recorded, f, indent=1, sort_keys=True)
            f.write('\n')
        print(f'  wrote {os.path.relpath(FIXTURE)}')
    else:
        with open(FIXTURE) as f:
            check('the recorded fixture is current (re-record: --write)', json.load(f) == recorded)


if __name__ == '__main__':
    test_shape()
    test_patch()
    test_exceptions()
    test_follow()
    test_routes()
    print(f'\n{_failed} failed' if _failed else '\nall passed')
    sys.exit(1 if _failed else 0)
