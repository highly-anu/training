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
          and stretched['constraints']['schedule_fit'] == {'mode': 'stretch', 'counted': 'calendar', 'days': 4}, fit)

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



def test_relay():
    print('a contract program re-laid')

    def session(name, deload=False):
        return {'archetype': {'name': name}, 'is_deload': deload, 'modules': [{'id': name}]}

    def week(n, phase, sessions, **more):
        return {'week_number': n, 'week_in_phase': n, 'phase': 'build', 'phase_id': phase, 'framework': 'fw',
                'is_deload': all(s['is_deload'] for s in sessions.values()),
                'schedule': {d: [s] for d, s in sessions.items()}, **more}

    written = {'module_state': {'m': 1}, 'weeks': [
        week(1, 'p', {1: session('a'), 3: session('b'), 5: session('c')}),
        week(2, 'p', {1: session('d', True), 3: session('e', True), 5: session('f', True)},
             modules_skipped=[{'name': 'x'}]),
        week(3, 'q', {2: session('g')})]}
    out = schedule_fit.relay(written, 2)
    laid = [(w['week_number'], w['week_in_phase'], w['phase_id'], d, s[0]['archetype']['name'], s[0]['written'])
            for w in out['weeks'] for d, s in sorted(w['schedule'].items())]
    check('every session, in order, two to a week on spread days, each remembering where it was written',
          [(n, d, name) for n, _, _, d, name, _ in laid] == [
              (1, 1, 'a'), (1, 4, 'b'), (2, 1, 'c'), (2, 4, 'd'), (3, 1, 'e'), (3, 4, 'f'), (4, 1, 'g')]
          and laid[3][5] == {'week': 2, 'day': 1}, laid)
    check('a phase starts on a new week, counting its own weeks',
          [(n, wip, ph) for n, wip, ph, *_ in laid][-1] == (4, 1, 'q') and laid[4][1] == 3)
    check('a week is a deload when all its sessions are; what a written week skipped is said where it begins',
          [w['is_deload'] for w in out['weeks']] == [False, False, True, False]
          and out['weeks'][1].get('modules_skipped') == [{'name': 'x'}]
          and 'modules_skipped' not in out['weeks'][2], [w.get('modules_skipped') for w in out['weeks']])
    check('the athlete\'s own days are used when they name enough',
          sorted(schedule_fit.relay(written, 2, [2, 6, 7])['weeks'][0]['schedule']) == [2, 6])
    back = schedule_fit.as_written_view(out)
    check('and it reads back as it was written',
          back['weeks'] == written['weeks'] and back['module_state'] == {'m': 1} and 'written_weeks' not in back)
    check('a program that was not re-laid is itself', schedule_fit.as_written_view(written) is written)
    tail = schedule_fit.relay(written, 2, first_week_number=9, first_week_in_phase=5)
    check('a rebuild numbers its weeks from where it stands',
          [(w['week_number'], w['week_in_phase']) for w in tail['weeks']] == [(9, 5), (10, 6), (11, 7), (12, 1)])


def test_stretch_contract_routes():
    print('a contract stretched through the route')
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    gym = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'rower', 'box', 'ghd',
           'medicine_ball', 'rope', 'jump_rope', 'open_space', 'sandbag', 'sled', 'tire']

    def post(body):
        with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
            return client.post('/api/programs/generate', json={**body, 'persist': False}).get_json()

    base = {'equipment': gym, 'session_time_minutes': 120, 'training_level': 'intermediate', 'injury_flags': []}
    body = {'philosophy_id': 'starting_strength', 'track_id': 'texas_method'}
    refused = post({**body, 'num_weeks': 4, 'constraints': {**base, 'days_per_week': 2}})
    modes = [a['patch']['schedule_fit']['mode'] for a in refused['refusal']['reasons'][0]['alternatives']]
    check('as written two days are refused, offering compress and stretch', modes == ['compress', 'stretch'], modes)

    written = post({**body, 'num_weeks': 4, 'constraints': {**base, 'days_per_week': 3}})
    stretched = post({**body, 'num_weeks': 4,
                      'constraints': {**base, 'days_per_week': 2, 'schedule_fit': {'mode': 'stretch'}}})

    def sessions(program):
        return [(s['archetype']['name'], [(e['exercise']['id'], e['load'].get('weight_kg'), e['load'].get('sets'),
                                           e['load'].get('reps')) for e in s['exercises'] if e.get('exercise')])
                for w in program['weeks']
                for day in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
                for s in w['schedule'].get(day, [])]

    check('four weeks of three days run six weeks of two',
          len(written['weeks']) == 4 and len(stretched['weeks']) == 6
          and {sum(1 for s in w['schedule'].values() if s) for w in stretched['weeks']} == {2})
    check('with the written sessions and loads, in the written order (volume, light, intensity)',
          sessions(stretched) == sessions(written)
          and [n for n, _ in sessions(stretched)][:4] == ['Volume Day', 'Light Day', 'Intensity Day', 'Volume Day'])
    fit = stretched['schedule_fit']
    check('and says so, counting its own weeks from here on',
          fit['mode'] == 'stretch' and fit['written_days'] == 3 and '18 weeks instead of 12' in stretched['compromises'][0]
          and stretched['constraints']['schedule_fit'] == {'mode': 'stretch', 'counted': 'calendar', 'days': 2}
          and stretched['goal']['phase_sequence'][0]['weeks'] == 18, fit)

    # The engine's own program: it verifies as written, and progress is read off it in order.
    from src import fidelity, goals, loader, phases, training_contract
    from src.generator import generate as build
    phil = loader.load_philosophy('starting_strength')
    track = next(t for t in phases.tracks_of(phil) if t['id'] == 'texas_method')
    goal = goals.philosophy_to_goal('starting_strength', list(loader.load_all_frameworks().values()),
                                    track_id='texas_method')
    constraints = {**base, 'days_per_week': 2, 'schedule_fit': {'mode': 'stretch'}}
    raw = build(goal_id=goal['id'], goal_dict=goal, constraints=constraints, num_weeks=4, output_format='dict')
    found = fidelity.check_program(raw, phil, track, constraints, loader.load_all_frameworks(),
                                   loader.load_all_data())
    check('the stretched program verifies against its contract, read as written',
          len(raw['weeks']) == 6 and not [f for f in found if f.rule == 'training_contract'],
          [f.detail for f in found if f.rule == 'training_contract'])
    names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    logs = {}
    for w in raw['weeks'][:2]:
        for day in w['schedule']:
            logs[f"{w['week_number']}-{names[day - 1]}-0"] = {'completedAt': '2026-12-01T10:00:00Z'}
    state = training_contract.confirmed_state(raw, logs, goal['training_contract'])
    done = sum(s.get('completed', 0) for s in state.values())
    check('four sessions logged over its first two weeks are four exposures earned', done == 4, state)

    tail = post({**body, 'num_weeks': 3, 'week_in_program': 4,
                 'constraints': {**stretched['constraints'], 'start_phase': 'texas_method', 'periodization_week': 4}})
    check('a rebuild of its rest is three weeks of two days, numbered on',
          [w['week_number'] for w in tail['weeks']] == [4, 5, 6]
          and [w['week_in_phase'] for w in tail['weeks']] == [4, 5, 6]
          and {sum(1 for s in w['schedule'].values() if s) for w in tail['weeks']} == {2}
          and tail['schedule_fit']['mode'] == 'stretch', [w['week_number'] for w in tail['weeks']])

    dated = post({**body, 'event_date': '2027-06-01',
                  'constraints': {**base, 'days_per_week': 2, 'schedule_fit': {'mode': 'stretch'}}})
    check('refused with an event date', dated['weeks'] == []
          and dated['refusal']['reasons'][0]['code'] == 'STRETCH_WITH_EVENT_DATE', dated.get('detail'))
    enough = post({**body, 'num_weeks': 2,
                   'constraints': {**base, 'days_per_week': 3, 'schedule_fit': {'mode': 'stretch'}}})
    check('on the days it is written for, asking to stretch changes nothing',
          sessions(enough) == sessions(post({**body, 'num_weeks': 2, 'constraints': {**base, 'days_per_week': 3}}))
          and 'schedule_fit' not in enough)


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


def test_review_fixes():
    """What the review of the stack found (2026-12-02), each pinned."""
    print('what the review found')
    check('a position and a length on other days: the same sessions, re-counted',
          schedule_fit.rebase(4, 3, 4, 6) == (3, 2) and schedule_fit.rebase(6, 4, 3, 2) == (8, 6)
          and schedule_fit.rebase(1, 5, 3, 3) == (1, 5))
    check('the days a stretched program was counted on are read only from a program that says so',
          schedule_fit.counted_days({'schedule_fit': {'mode': 'stretch', 'counted': 'calendar', 'days': 3}}) == 3
          and schedule_fit.counted_days({'schedule_fit': {'mode': 'stretch', 'days': 3}}) is None
          and schedule_fit.counted_days({}) is None)

    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    gym = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'rower', 'box', 'ghd',
           'medicine_ball', 'rope', 'jump_rope', 'open_space', 'sandbag', 'sled', 'tire']

    def post(body, path='/api/programs/generate'):
        with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
            return client.post(path, json={**body, 'persist': False}).get_json()

    base = {'equipment': gym, 'session_time_minutes': 240, 'injury_flags': []}
    gj = {'philosophy_id': 'gym_jones', 'track_id': 'operator_fitness'}
    stretch = {'schedule_fit': {'mode': 'stretch'}}

    impact = post({**gj, 'num_weeks': 4, 'constraints': {**base, 'days_per_week': 4, **stretch}},
                  '/api/programs/impact')
    # (The reference, with nothing in the way, also fits the long day this
    # athlete's level leaves out: six weeks of four against six of at most four.)
    check('Held back on a stretched draft compares programs of the same length',
          impact.get('feasible') is True and impact['sessions']['reference'] == 24
          and impact['sessions']['total'] == 24, impact.get('sessions'))

    stretched = post({**gj, 'num_weeks': 4, 'constraints': {**base, 'days_per_week': 4, **stretch}})
    check('the program says the days its weeks were counted on',
          stretched['constraints']['schedule_fit'] == {'mode': 'stretch', 'counted': 'calendar', 'days': 4})
    # Its rest from week 4, after the athlete went up to the six days it is written for:
    # three weeks of four are twelve days done — written week 3 — and twelve left: two weeks.
    more = post({**gj, 'num_weeks': 3, 'week_in_program': 4,
                 'constraints': {**stretched['constraints'], 'days_per_week': 6, 'start_phase': 'foundation',
                                 'periodization_week': 4}})
    check('a rebuild on more days starts where the sessions stand, and counts the method\'s weeks again',
          [w['week_in_phase'] for w in more['weeks']] == [3, 4] and more['constraints']['schedule_fit'] == {'mode': 'stretch'}
          and 'schedule_fit' not in more, ([w['week_in_phase'] for w in more['weeks']], more['constraints'].get('schedule_fit')))
    fewer = post({**gj, 'num_weeks': 3, 'week_in_program': 4,
                  'constraints': {**stretched['constraints'], 'days_per_week': 3, 'start_phase': 'foundation',
                                  'periodization_week': 4}})
    check('and on fewer: twelve days done is week 5 of three, twelve left is four weeks',
          [w['week_in_phase'] for w in fewer['weeks']] == [5, 6, 7, 8]
          and fewer['constraints']['schedule_fit']['days'] == 3, [w['week_in_phase'] for w in fewer['weeks']])

    dated = post({**gj, 'event_date': '2027-06-01', 'constraints': {**base, 'days_per_week': 6, **stretch}})
    check('a stored fit beside an event date refuses nothing when the days are the source\'s',
          bool(dated['weeks']), dated.get('detail'))

    day = {'session1': 'rest', 'session2': 'rest', 'session3': 'rest', 'session4': 'rest'}
    week = {d: dict(day) for d in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')}
    week['Tuesday']['session1'], week['Saturday']['session1'] = 'long', 'short'
    short = post({'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
                  'constraints': {'equipment': gym, 'training_level': 'novice', 'weekly_schedule': week, **stretch}})
    why = (short.get('refusal') or {}).get('reasons') or [{}]
    check('a stretched contract\'s sessions must fit the shortest day they land on',
          short['weeks'] == [] and why[0].get('cause') == 'minutes', why[0])

    hurt = post({'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 2,
                 'constraints': {'equipment': gym, 'training_level': 'novice', 'days_per_week': 3,
                                 'injury_flags': ['shoulder_impingement']}})
    fix = hurt['refusal']['reasons'][0]['fix']
    check('an injury\'s fix says what pressing it does, and when',
          fix['text'].startswith('Build it without Shoulder Impingement') and 'no longer applies' in fix['text']
          and fix['patch'] == {'injury_flags_remove': ['shoulder_impingement']}, fix)

    odd = client.post('/api/programs/generate', json={
        'philosophy_id': 'crossfit', 'num_weeks': 1, 'persist': False,
        'constraints': {'days_per_week': 5, 'equipment': [{'a': 1}]}})
    check('an implement that is not even a name is a 422 with a reason, not a 500', odd.status_code == 422
          and odd.get_json()['reasons'][0]['cause'] == 'request', odd.status_code)

    from src import sharing
    recipe = sharing.program_recipe({'sourceGoalIds': ['gym_jones'], 'currentProgram': {
        'weeks': stretched['weeks'], 'goal': stretched['goal'], 'schedule_fit': stretched['schedule_fit']}})
    check('a shared stretched program\'s recipe speaks the method\'s weeks', recipe['num_weeks'] == 4, recipe)


def test_condense():
    print('condense: only where the method says so')
    R = 'rest'
    phase = {'phase_id': 'p', 'weeks': 4, 'framework_id': 'fw', 'week_templates': [['a', R, 'b', R, 'c', R, R]],
             'tests': [{'archetype': 't', 'week': 2}]}
    out = schedule_fit.stretch_phase(phase, 5, condense=True)
    check('four weeks of three days on five are three weeks, every day kept in order',
          out['weeks'] == 3 and out['written_weeks'] == 4
          and [d for w in out['week_templates'] for d in w if d != R] == ['a', 'b', 'c'] * 4
          and out['tests'] == [{'archetype': 't', 'week': 2}], out['week_templates'])
    check('on the days it trains, or fewer, nothing is condensed',
          schedule_fit.stretch_phase(phase, 3, condense=True) is phase
          and schedule_fit.stretch_phase(phase, 2, condense=True) is phase)
    check('and stretching is still the other way only', schedule_fit.stretch_phase(phase, 5) is phase)
    with patch.object(schedule_fit, 'condense_limit', lambda fid: None):
        check('a method that does not say is not condensed',
              schedule_fit.condense_days([phase], 6) is None and schedule_fit.condense_fix([phase], 6) is None)
    with patch.object(schedule_fit, 'condense_limit', lambda fid: 5):
        check('the athlete\'s days, up to what the method allows',
              schedule_fit.condense_days([phase], 7) == 5 and schedule_fit.condense_days([phase], 4) == 4)
        fix = schedule_fit.condense_fix([phase], 7)
        check('the option says the weeks', '3 weeks instead of 4' in fix['text']
              and fix['patch'] == {'schedule_fit': {'mode': 'condense'}}, fix)
        check('no option where it would not be shorter', schedule_fit.condense_fix([phase], 3) is None)
    check('a real framework declares nothing today',
          schedule_fit.condense_limit('linear_progression') is None and schedule_fit.condense_limit(None) is None)

    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    gym = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'rower', 'box', 'ghd',
           'medicine_ball', 'rope', 'jump_rope', 'open_space', 'sandbag', 'sled', 'tire', 'resistance_band',
           'slant_board', 'bench']

    def post(body):
        with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
            return client.post('/api/programs/generate', json={**body, 'persist': False}).get_json()

    def sessions(program):
        return [(s['archetype']['name'], [(e['exercise']['id'], e['load'].get('weight_kg'), e['load'].get('sets'),
                                           e['load'].get('reps')) for e in s['exercises'] if e.get('exercise')])
                for w in program['weeks']
                for day in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
                for s in w['schedule'].get(day, [])]

    condense = {'schedule_fit': {'mode': 'condense'}}
    ss = {'philosophy_id': 'starting_strength', 'track_id': 'linear_progression', 'num_weeks': 4}
    base = {'equipment': gym, 'session_time_minutes': 120, 'training_level': 'novice', 'injury_flags': []}
    written = post({**ss, 'constraints': {**base, 'days_per_week': 3}})

    plain = post({**ss, 'constraints': {**base, 'days_per_week': 5, **condense}})
    check('asked of a method that does not allow it: it runs as written, and says why',
          sessions(plain) == sessions(written) and len(plain['weeks']) == 4
          and (plain.get('schedule_fit') or {}).get('mode') == 'as_written'
          and any(i['code'] == 'CONDENSE_NOT_OFFERED' for i in plain['validation']['info']),
          (len(plain['weeks']), plain.get('schedule_fit')))

    with patch.object(schedule_fit, 'condense_limit', lambda fid: 5):
        sooner = post({**ss, 'constraints': {**base, 'days_per_week': 6, **condense}})
        fit = sooner.get('schedule_fit') or {}
        check('a contract that allows five days: twelve sessions in three weeks, the written ones in order',
              len(sooner['weeks']) == 3 and [sum(1 for v in w['schedule'].values() if v) for w in sooner['weeks']] == [5, 5, 2]
              and sessions(sooner) == sessions(written), [sum(1 for v in w['schedule'].values() if v) for w in sooner['weeks']])
        check('and says so, counting its own weeks from here on',
              fit.get('mode') == 'condense' and fit.get('days') == 5 and fit['costs'][0]['kind'] == 'weeks_saved'
              and 'as the method allows' in sooner['compromises'][0]
              and sooner['constraints']['schedule_fit'] == {'mode': 'condense', 'counted': 'calendar', 'days': 5}
              and any(i['code'] == 'DAYS_CONDENSED' for i in sooner['validation']['info'])
              and not any(i['code'] == 'EXTRA_DAYS_REST' for i in sooner['validation']['info']), fit)
        dated = post({**ss, 'event_date': '2027-06-01', 'constraints': {**base, 'days_per_week': 6, **condense}})
        check('never beside an event date: it runs as written to the date',
              bool(dated['weeks']) and (dated.get('schedule_fit') or {}).get('mode') != 'condense')

        atg = {'philosophy_id': 'atg', 'track_id': 'zero', 'num_weeks': 4}
        easy = {'equipment': gym, 'session_time_minutes': 120, 'injury_flags': []}
        three = post({**atg, 'constraints': {**easy, 'days_per_week': 3}})
        five = post({**atg, 'constraints': {**easy, 'days_per_week': 5, **condense}})
        check('a templated track that allows five: four weeks of three days in three weeks, the same workouts',
              len(three['weeks']) == 4 and len(five['weeks']) == 3
              and [n for n, _ in sessions(five)] == [n for n, _ in sessions(three)]
              and (five.get('schedule_fit') or {}).get('mode') == 'condense', (len(five['weeks']), five.get('schedule_fit')))
        effects = client.get('/api/philosophies/atg/profile-effects?track=zero&cache=condense').get_json()
        modes = [o['mode'] for o in effects['fit']['by_days']['5']]
        check('the fit options offer it on those days', 'condense' in modes, modes)


if __name__ == '__main__':
    test_mode()
    test_fold()
    test_ladder()
    test_stretch()
    test_routes()
    test_stretch_routes()
    test_relay()
    test_stretch_contract_routes()
    test_review_fixes()
    test_condense()
    print(f'\n{_failed} failed' if _failed else '\nall passed')
    sys.exit(1 if _failed else 0)
