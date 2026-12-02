#!/usr/bin/env python3
"""A program fitted to the days an athlete has: compress (src/schedule_fit.py).

    SUPABASE_URL='' .venv/bin/python test_schedule_fit.py

The pure half (the request's mode, a templated week's fold, the contract's
ladder on a scripted engine), then real tracks through the route: a templated
week whose days share, a contract cut by one session, a track that cannot be
compressed and says why, and a stored program read back as it ran.
"""
import os
import sys
from unittest.mock import patch

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import schedule_fit  # noqa: E402

_failed = 0


def check(name, ok, detail=''):
    global _failed
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f' {detail}' if not ok and detail != '' else ''))
    _failed += 0 if ok else 1


def spec(*cats):
    return {'categories': list(cats), 'warm_up': None, 'cool_down': None, 'light': False}


CATS = {c: {'name': c.title()} for c in ('strength', 'power', 'long', 'recovery')}


def test_mode():
    print('the request')
    check('absent is as written', schedule_fit.mode({}) == 'as_written' and schedule_fit.mode(None) == 'as_written')
    check('compress is read', schedule_fit.mode({'schedule_fit': {'mode': 'compress'}}) == 'compress')
    check('an unknown mode is as written', schedule_fit.mode({'schedule_fit': {'mode': 'squeeze'}}) == 'as_written')


def test_fold():
    print('a templated week folded')
    kept = [(1, spec('strength')), (3, spec('power'))]
    out, merged, left = schedule_fit.fold(kept, [(5, spec('long'))], None, CATS)
    check('a dropped day joins the nearest kept day with the fewest pieces',
          [s['categories'] for _, s in out] == [['strength'], ['power', 'long']] and merged == [('Long', 'Power')]
          and left == [], (out, merged))
    check('the input is left alone', kept[1][1]['categories'] == ['power'])
    out, merged, left = schedule_fit.fold(kept, [(5, spec('strength'))], None, CATS)
    check('the same kind is not done twice in a day',
          [s['categories'] for _, s in out] == [['strength'], ['power', 'strength']], out)
    out, merged, left = schedule_fit.fold([(1, spec('strength'))], [(2, spec('strength'))], None, CATS)
    check('and is left out when no other day can take it', merged == [] and len(left) == 1)
    out, merged, left = schedule_fit.fold(kept, [(4, spec('long')), (5, spec('recovery')), (6, spec('long'))],
                                          None, CATS)
    check('a day takes at most two of the week\'s workouts',
          all(len(s['categories']) <= schedule_fit.MAX_PIECES for _, s in out) and len(left) == 1, (out, left))
    rules = {'merge': [['strength', 'recovery']], 'never': ['long']}
    out, merged, left = schedule_fit.fold(kept, [(5, spec('recovery')), (6, spec('long'))], rules, CATS)
    check('a track\'s own pairs are the only ones that merge, and `never` is left out',
          [s['categories'] for _, s in out] == [['strength', 'recovery'], ['power']]
          and [s['categories'] for _, s in left] == [['long']], (out, left))


class Refuses(Exception):
    def __init__(self, message, cause=None):
        super().__init__(message)
        self.cause = cause


def contract():
    def module(mid, n, **more):
        return {'id': mid, 'name': mid.title(), 'exposures_per_week': n,
                'progression': {'model': more.pop('model', 'skill_hold'), **more.pop('progression', {})}, **more}
    return {'modules': [module('lift', 3), module('run', 2, model='weekly_volume',
                                                   progression={'start_minutes': {'novice': 100}}),
                        module('extras', 1, optional=True)]}


def test_ladder():
    print('a contract cut to fit')

    def fits_when(test):
        seen = []

        def attempt(c):
            seen.append(c)
            if not test(c):
                raise Refuses('does not fit', cause='days')
            return {'weeks': [1]}
        return attempt, seen

    by_id = lambda c: {m['id']: m for m in c['modules']}  # noqa: E731
    attempt, seen = fits_when(lambda c: True)
    _, cuts = schedule_fit.compress_contract(contract(), 3, attempt, Refuses)
    check('what fits is not cut', not schedule_fit.has_cuts(cuts) and len(seen) == 1)

    attempt, _ = fits_when(lambda c: 'extras' not in by_id(c))
    _, cuts = schedule_fit.compress_contract(contract(), 3, attempt, Refuses)
    check('optional work goes first', cuts == {'optional': True, 'volume': 1.0, 'exposures': {}}, cuts)

    attempt, _ = fits_when(lambda c: 'extras' not in by_id(c) and by_id(c)['lift']['exposures_per_week'] <= 2)
    _, cuts = schedule_fit.compress_contract(contract(), 3, attempt, Refuses)
    check('then a session of the module that runs most, while sessions outnumber the days',
          cuts['exposures'] == {'lift': 1} and cuts['volume'] == 1.0, cuts)

    attempt, _ = fits_when(lambda c: by_id(c)['run']['progression']['start_minutes']['novice'] < 70)
    _, cuts = schedule_fit.compress_contract(contract(), 6, attempt, Refuses)
    check('with days to spare the volume gives way before a session',
          cuts['volume'] == 0.64 and cuts['exposures'] == {}, cuts)

    def rules(c):
        if by_id(c)['lift']['exposures_per_week'] < 3:
            raise Refuses('the lift leads the week')          # no cause: the track's own rule
        if by_id(c)['run']['exposures_per_week'] > 1:
            raise Refuses('does not fit', cause='days')
        return {'weeks': [1]}
    _, cuts = schedule_fit.compress_contract(contract(), 3, rules, Refuses)
    check('a cut that breaks the track\'s own rule is undone, and another is made',
          cuts['exposures'] == {'run': 1}, cuts)

    try:
        schedule_fit.compress_contract(contract(), 1, fits_when(lambda c: False)[0], Refuses)
        check('nothing left to cut refuses with the days', False)
    except Refuses as exc:
        check('nothing left to cut refuses with the days', exc.cause == 'days')

    costs = schedule_fit.cut_costs(contract(), {'optional': True, 'volume': 0.8, 'exposures': {'lift': 2}}, 2)
    check('each cut is said', [c['kind'] for c in costs] == ['left_out', 'cut_session', 'volume']
          and 'Lift: 2 sessions a week fewer' in costs[1]['text'] and '80 %' in costs[2]['text'], costs)

    program = {'training_contract': {'id': 'x', 'days': 3, 'cuts': {'optional': True, 'exposures': {'lift': 1}}}}
    ran = schedule_fit.contract_as_run(program, contract())
    check('a stored program is read against the contract it ran',
          by_id(ran)['lift']['exposures_per_week'] == 2 and 'extras' not in by_id(ran)
          and schedule_fit.contract_as_run({'training_contract': {'id': 'x'}}, contract()) == contract())


def test_stretch():
    print('a templated phase stretched')
    R = 'rest'
    phase = {'phase_id': 'p', 'name': 'P', 'weeks': 2, 'drop_order': ['b'],
             'week_templates': [['a', 'b', R, 'c', R, R, R], ['d', R, ['e', 'f'], R, 'g', R, R]],
             'tests': [{'archetype': 't', 'week': 1}, {'archetype': 'u', 'week': 'last'}]}
    out = schedule_fit.stretch_phase(phase, 2)
    run = [d for w in out['week_templates'] for d in w if d != R]
    check('every written day is kept, in order, two to a week',
          run == ['a', 'b', 'c', 'd', ['e', 'f'], 'g'] and out['weeks'] == 3 and out['written_weeks'] == 2
          and all(sum(1 for d in w if d != R) <= 2 for w in out['week_templates']), out['week_templates'])
    check('nothing is dropped any more, and the input is left alone',
          out['drop_order'] == [] and phase['weeks'] == 2 and len(phase['week_templates']) == 2)
    check('a numbered test moves to the week that holds its written week\'s last day; `last` stays last',
          out['tests'] == [{'archetype': 't', 'week': 2}, {'archetype': 'u', 'week': 'last'}], out['tests'])
    check('a phase that already fits the days is untouched', schedule_fit.stretch_phase(phase, 3) is phase)
    repeating = {'phase_id': 'q', 'weeks': 4, 'week_templates': [['a', 'b', 'c', R, R, R, R]]}
    check('templates repeat as the phase does: four weeks of three days on two is six weeks',
          schedule_fit.stretch_phase(repeating, 2)['weeks'] == 6)
    seq, cost = schedule_fit.stretch_phases([phase, repeating], 2)
    check('the track\'s cost is its weeks, phase by phase',
          cost['written_weeks'] == 6 and cost['weeks'] == 9
          and [(p['phase_id'], p['written_weeks'], p['weeks']) for p in cost['phases']] == [('p', 2, 3), ('q', 4, 6)])
    check('nothing to stretch costs nothing', schedule_fit.stretch_phases([phase], 4)[1] is None)
    check('written weeks asked for become calendar weeks: whole phases, part of one, past the end',
          schedule_fit.stretched_weeks([phase, repeating], seq, 'p', 6, 2) == 9
          and schedule_fit.stretched_weeks([phase, repeating], seq, 'p', 1, 2) == 2
          and schedule_fit.stretched_weeks([phase, repeating], seq, 'q', 2, 2) == 3
          and schedule_fit.stretched_weeks([phase, repeating], seq, 'p', 8, 2) == 12)
    check('a track with a phase that is not written week by week cannot be stretched',
          schedule_fit.can_stretch([phase]) and not schedule_fit.can_stretch([phase, {'phase_id': 'c', 'weeks': 4}])
          and schedule_fit.stretch_fix([{'phase_id': 'c', 'weeks': 4}], 2) is None)
    fix = schedule_fit.stretch_fix([phase, repeating], 2)
    check('the fix says the weeks', '9 weeks instead of 6' in fix['text']
          and fix['patch'] == {'schedule_fit': {'mode': 'stretch'}}, fix)
    check('a rebuild of a stretched program counts its own weeks',
          schedule_fit.counted_in_calendar_weeks({'schedule_fit': {'mode': 'stretch', 'counted': 'calendar'}})
          and not schedule_fit.counted_in_calendar_weeks({'schedule_fit': {'mode': 'stretch'}}))


def test_stretch_routes():
    print('stretched through the route')
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    gym = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'rower', 'box', 'ghd',
           'medicine_ball', 'rope', 'jump_rope', 'open_space', 'sandbag', 'sled', 'tire']

    def post(body):
        with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
            return client.post('/api/programs/generate', json={**body, 'persist': False}).get_json()

    # Long enough for the track's endurance day, so every written day is a session.
    base = {'equipment': gym, 'days_per_week': 4, 'session_time_minutes': 240}
    body = {'philosophy_id': 'gym_jones', 'track_id': 'operator_fitness'}
    refused = post({**body, 'constraints': base})
    modes = [a['patch']['schedule_fit']['mode'] for a in refused['refusal']['reasons'][0]['alternatives']]
    check('as written it is refused, offering compress and stretch', refused['weeks'] == []
          and modes == ['compress', 'stretch'], modes)
    dated = post({**body, 'event_date': '2027-06-01', 'constraints': base})
    modes = [a['patch']['schedule_fit']['mode'] for a in dated['refusal']['reasons'][0]['alternatives']]
    check('with an event date stretch is not offered', modes == ['compress'], modes)

    written = post({**body, 'constraints': {**base, 'days_per_week': 6}})
    stretched = post({**body, 'num_weeks': 4, 'constraints': {**base, 'schedule_fit': {'mode': 'stretch'}}})

    def workouts(program):
        return [s['archetype']['id'] for w in program['weeks']
                for day in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
                for s in w['schedule'].get(day, [])]

    # (One written day a week, the long endurance day, fits neither athlete as
    # written and is left out of both: the sessions are the same either way.)
    check('four written weeks of six days run six weeks of at most four',
          len(stretched['weeks']) == 6 and len(written['weeks']) == 4
          and max(sum(1 for s in w['schedule'].values() if s) for w in stretched['weeks']) == 4
          and len(workouts(stretched)) == len(workouts(written)))
    check('with every written workout, in the written order', workouts(stretched) == workouts(written),
          (workouts(stretched)[:6], workouts(written)[:6]))
    fit = stretched['schedule_fit']
    check('and says so: schedule_fit, the first compromise, the phases as it runs them',
          fit['mode'] == 'stretch' and (fit['written_weeks'], fit['weeks']) == (4, 6)
          and '6 weeks instead of 4' in stretched['compromises'][0]
          and stretched['goal']['phase_sequence'][0]['weeks'] == 6
          and stretched['constraints']['schedule_fit'] == {'mode': 'stretch', 'counted': 'calendar'}, fit)

    # A rebuild of its rest, as a client sends it: the program's own constraints
    # (counted in calendar weeks), from its fourth week.
    tail = post({**body, 'num_weeks': 3, 'week_in_program': 4,
                 'constraints': {**stretched['constraints'], 'start_phase': 'foundation', 'periodization_week': 4}})
    check('a rebuild from week 4 is the same three weeks',
          len(tail['weeks']) == 3 and workouts(tail) == workouts({'weeks': stretched['weeks'][3:]})
          and [w['week_number'] for w in tail['weeks']] == [4, 5, 6], [w['week_number'] for w in tail['weeks']])

    dated = post({**body, 'event_date': '2027-06-01', 'constraints': {**base, 'schedule_fit': {'mode': 'stretch'}}})
    why = dated['refusal']['reasons'][0]
    check('asked for with an event date, it is refused saying why', dated['weeks'] == []
          and why['code'] == 'STRETCH_WITH_EVENT_DATE' and why['cause'] == 'days', why)

    contract = post({'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
                     'constraints': {**base, 'days_per_week': 2, 'training_level': 'novice',
                                     'schedule_fit': {'mode': 'stretch'}}})
    why = contract['refusal']['reasons'][0]
    modes = [a['patch']['schedule_fit']['mode'] for a in why.get('alternatives') or []]
    check('a contract track is not stretched: refused for the days, offering compress only',
          contract['weeks'] == [] and why['cause'] == 'days' and modes == ['compress'], why)


def test_routes():
    print('real tracks')
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    gym = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'rower', 'box', 'ghd',
           'medicine_ball', 'rope', 'jump_rope', 'open_space', 'sandbag', 'sled', 'tire']

    def generate(pid, track, days, fit=None, **more):
        constraints = {'equipment': gym, 'days_per_week': days, 'session_time_minutes': 120, **more,
                       **({'schedule_fit': {'mode': fit}} if fit else {})}
        with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
            return client.post('/api/programs/generate', json={
                'philosophy_id': pid, 'track_id': track, 'num_weeks': 2, 'persist': False,
                'constraints': constraints}).get_json()

    def trained(answer):
        return [sum(1 for s in w['schedule'].values() if s) for w in answer['weeks']]

    refused = generate('crossfit', 'constantly_varied', 3)
    reason = refused['refusal']['reasons'][0]
    check('too few days is still refused as written, and offers both ways out',
          refused['weeks'] == [] and reason['fix']['patch'] == {'days_per_week': 5}
          and reason['alternatives'][0]['patch'] == {'schedule_fit': {'mode': 'compress'}}, reason)

    folded = generate('crossfit', 'constantly_varied', 3, 'compress')
    pieces = [len(s.get('pieces') or []) for w in folded['weeks'] for ss in w['schedule'].values() for s in ss]
    check('compressed, a templated week trains the days asked for, its days sharing',
          trained(folded) == [3, 3] and max(pieces) == 2, (trained(folded), pieces))
    check('and says so: schedule_fit, a note, the compromises',
          folded['schedule_fit']['mode'] == 'compress' and folded['schedule_fit']['costs']
          and any(i['code'] == 'DAYS_COMPRESSED' for i in folded['validation']['info'])
          and any('share a day' in c for c in folded['compromises']), folded.get('schedule_fit'))

    cut = generate('starting_strength', 'linear_progression', 2, 'compress', training_level='novice')
    check('a contract is cut by one session, and records the cut',
          trained(cut) == [2, 2] and cut['training_contract']['cuts']['exposures'] == {'novice_lp': 1}
          and cut['schedule_fit']['costs'][0]['kind'] == 'cut_session'
          and 'fewer' in cut['compromises'][0], (trained(cut), cut.get('training_contract')))

    from src import fidelity, loader, phases
    phil = loader.load_philosophy('starting_strength')
    track = next(t for t in phases.tracks_of(phil) if t['id'] == 'linear_progression')
    from src.generator import generate as build
    from src import goals
    goal = goals.philosophy_to_goal('starting_strength', list(loader.load_all_frameworks().values()),
                                    track_id='linear_progression')
    constraints = {'equipment': gym, 'days_per_week': 2, 'session_time_minutes': 120, 'training_level': 'novice',
                   'injury_flags': [], 'schedule_fit': {'mode': 'compress'}}
    raw = build(goal_id=goal['id'], goal_dict=goal, constraints=constraints, num_weeks=2, output_format='dict')
    found = fidelity.check_program(raw, phil, track, constraints, loader.load_all_frameworks(),
                                   loader.load_all_data())
    broken = [f for f in found if f.rule == 'training_contract']
    check('the stored program verifies against the contract it ran', raw['weeks'] and not broken, broken)

    stuck = generate('starting_strength', 'texas_method', 2, 'compress', training_level='intermediate')
    why = stuck['refusal']['reasons'][0]
    check('a track that cannot be compressed says so, with the fewest days it can',
          stuck['weeks'] == [] and why['cause'] == 'days' and 'cannot be compressed into 2' in why['message']
          and why['fix']['patch'] == {'days_per_week': 3} and 'alternatives' not in why, why)

    same = generate('crossfit', 'constantly_varied', 6, 'compress')
    plain = generate('crossfit', 'constantly_varied', 6)
    check('asking to compress changes nothing on the days the source trains',
          same['weeks'] == plain['weeks'] and 'schedule_fit' not in same)
    five = generate('crossfit', 'constantly_varied', 5, 'compress')
    check('one day short of the source (which as written leaves a day out), the sixth day shares one',
          trained(five) == [5, 5] and any('share a day' in c for c in five['compromises'])
          and not any('leaves out' in c for c in five['compromises']), five['compromises'][:3])


if __name__ == '__main__':
    test_mode()
    test_fold()
    test_ladder()
    test_stretch()
    test_routes()
    test_stretch_routes()
    print(f'\n{_failed} failed' if _failed else '\nall passed')
    sys.exit(1 if _failed else 0)
