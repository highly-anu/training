"""Weeks the source writes day by day (src/week_template.py), on hand-built
categories and workouts, and one test across three packages. What each
package's templates generate is tested in its folder
(data/packages/<id>/tests/test_week_template.py).

    .venv/bin/python test_week_template.py
"""
import os
import sys

os.environ.setdefault('SUPABASE_URL', '')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import week_template as wt  # noqa: E402

CATS = {
    'warm': {'name': 'Warm-up', 'modality': 'mixed_modal_conditioning', 'archetypes': ['w1', 'w2'], 'warm_up': False},
    'str': {'name': 'Strength', 'modality': 'max_strength', 'archetypes': ['s1', 's2', 's3']},
    'pe': {'name': 'Power endurance', 'modality': 'mixed_modal_conditioning', 'archetypes': ['p1'], 'fallback': ['rec']},
    'rec': {'name': 'Recovery', 'modality': 'aerobic_base', 'archetypes': ['r1'], 'warm_up': False},
}
FW = {'categories': CATS, 'warm_up_category': 'warm'}


def _arch(aid, minutes, equipment=()):
    return {'id': aid, 'name': aid.upper(), 'duration_estimate_minutes': minutes,
            'required_equipment': list(equipment),
            'slots': [{'role': 'main', 'slot_type': 'rounds_for_time', 'load': '24 kg (53 lb)'},
                      {'role': 'b', 'slot_type': 'amrap_movement', 'parent_slot_role': 'main'}]}


ARCH = {a['id']: a for a in [_arch('w1', 10), _arch('w2', 15), _arch('s1', 50), _arch('s2', 40, ['sled']),
                              _arch('s3', 70), _arch('p1', 30, ['tire']), _arch('r1', 40)]}
TEMPLATE = ['str', 'pe', ['str', 'pe'], {'categories': ['rec'], 'warm_up': True}, 'str', 'rec', 'rest']


def _fits(equipment):
    return lambda a, minutes: a['duration_estimate_minutes'] <= minutes and set(a['required_equipment']) <= set(equipment)


def test_days_drop_in_order_and_keep_their_positions():
    kept, dropped = wt.training_days(TEMPLATE, 4, ['rec', 'pe'], CATS)
    assert [d for d, _ in kept] == [1, 2, 3, 5], kept
    assert dropped == ['Recovery', 'Recovery'], dropped
    kept, _ = wt.training_days(TEMPLATE, 3, ['rec', 'pe'], CATS)
    assert [d for d, _ in kept] == [1, 3, 5], 'the last power-endurance day goes after recovery'
    # Preferred days take the kept days in order; a forced rest day moves to the nearest free day.
    assert [d for d, _ in wt.place_days(kept, [2, 4, 6], [])] == [2, 4, 6]
    assert [d for d, _ in wt.place_days(kept, [], [3])] == [1, 2, 5]


def test_rotation_equipment_time_and_fallback():
    rotation = {}
    entry = {'week_template': TEMPLATE, 'drop_order': ['rec']}
    week, notes = wt.plan_week(entry, FW, {'days_per_week': 6, 'session_time_minutes': 60}, ARCH,
                               rotation, _fits([]))
    # s2 needs a sled and s3 is too long: strength rotates s1, s1, s1.
    assert [week[d][0]['pieces'][0]['archetype_id'] for d in (1, 5)] == ['s1', 's1']
    # p1 needs a tire: power endurance falls back to recovery, and the week says so.
    assert week[2][0]['category'] == 'rec' and any('Power endurance' in n for n in notes), notes
    # Day 3 does two pieces when both fit: s1 (50) leaves 10 minutes, nothing fits.
    assert [p['archetype_id'] for p in week[3][0]['pieces']] == ['s1'], week[3]
    # The warm-up opens a strength day; a recovery day opens with one only when the template says so.
    assert week[1][0]['warm_up']['archetype_id'] == 'w1' and 'warm_up' not in week[6][0]
    assert 'warm_up' in week[4][0]
    with_sled, _ = wt.plan_week(entry, FW, {'days_per_week': 6, 'session_time_minutes': 60}, ARCH,
                                {}, _fits(['sled', 'tire']))
    assert [with_sled[d][0]['pieces'][0]['archetype_id'] for d in (1, 3, 5)] == ['s1', 's2', 's1']
    assert with_sled[2][0]['category'] == 'pe'


def test_a_cool_down_closes_the_day_and_a_category_names_its_own_warm_up():
    arch = {**ARCH, 'c1': _arch('c1', 5), 'wc': _arch('wc', 5)}
    cats = {**CATS,
            'cool': {'name': 'Cool-down', 'modality': 'mobility', 'archetypes': ['c1'], 'warm_up': False,
                     'cool_down': False},
            'warm_pe': {'name': 'Conditioning warm-up', 'modality': 'mixed_modal_conditioning', 'archetypes': ['wc'],
                        'warm_up': False, 'cool_down': False},
            # A conditioning day opens with its own warm-up and has no cool-down.
            'pe': {**CATS['pe'], 'warm_up': 'warm_pe', 'cool_down': False},
            'warm': {**CATS['warm'], 'cool_down': False}}
    fw = {'categories': cats, 'warm_up_category': 'warm', 'cool_down_category': 'cool'}
    assert wt.bracket_categories(fw) == {'warm', 'cool', 'warm_pe'}
    assert wt.bracket_categories(fw, 'cool_down') == {'cool'}
    entry = {'week_template': ['str', 'pe', 'rest', 'rec', 'rest', 'rest', 'rest']}
    week, notes = wt.plan_week(entry, fw, {'days_per_week': 3, 'session_time_minutes': 70}, arch, {},
                               _fits(['tire']))
    strength, conditioning, recovery = week[1][0], week[2][0], week[4][0]
    assert strength['warm_up']['archetype_id'] == 'w1' and strength['cool_down']['archetype_id'] == 'c1'
    roles = [s['role'] for s in strength['_forced_archetype']['slots']]
    assert roles == ['warm_up__w1__main', 'warm_up__w1__b', 'main', 'b', 'cool_down__c1__main', 'cool_down__c1__b'], roles
    assert strength['_forced_archetype']['duration_estimate_minutes'] == 10 + 50 + 5
    assert strength['_forced_archetype']['slots'][4]['notes'].startswith('Cool-down (C1).')
    assert wt.source_slot('s1', 'cool_down__c1__b') == ('c1', 'b')
    assert wt.composed_part('cool_down__c1__b') == ('cool_down', 'c1', 'b')
    assert wt.composed_part('p1__b') == (None, 'p1', 'b') and wt.composed_part('main') == (None, None, 'main')
    # Its own warm-up, and none of the framework's cool-down.
    assert conditioning['warm_up']['archetype_id'] == 'wc' and 'cool_down' not in conditioning
    # A recovery day opens with nothing (its category says so) and still closes.
    assert 'warm_up' not in recovery and recovery['cool_down']['archetype_id'] == 'c1'
    # Without room for all three the written workout comes first, and the week says so.
    tight, notes = wt.plan_week({'week_template': ['str'] + ['rest'] * 6}, fw,
                                {'days_per_week': 1, 'session_time_minutes': 55}, arch, {}, _fits([]))
    assert 'warm_up' not in tight[1][0] and 'cool_down' not in tight[1][0]
    assert any('warm up and cool down on your own' in n for n in notes), notes
    # A regenerate picks from the day's own pools, never from an opening or closing one.
    day = wt.regenerate_day(fw, None, 'mixed_modal_conditioning', {'session_time_minutes': 70}, arch,
                            _fits(['tire']), lambda xs: xs[0])
    assert day['category'] == 'pe' and day['warm_up']['archetype_id'] == 'wc' and 'cool_down' not in day
    day = wt.regenerate_day(fw, 'str', 'max_strength', {'session_time_minutes': 70}, arch, _fits([]), lambda xs: xs[0])
    assert day['warm_up']['archetype_id'] == 'w1' and day['cool_down']['archetype_id'] == 'c1'


def test_compose_prefixes_roles_and_marks_light_days():
    arch = wt.compose([('str', ARCH['s1']), ('pe', ARCH['p1'])], ARCH['w1'], True, CATS)
    roles = [s['role'] for s in arch['slots']]
    assert roles == ['warm_up__w1__main', 'warm_up__w1__b', 'main', 'b', 'p1__main', 'p1__b'], roles
    assert arch['slots'][5]['parent_slot_role'] == 'p1__main'
    # A swap finds a borrowed slot in its own archetype.
    assert wt.source_slot('s1', 'warm_up__w1__main') == ('w1', 'main')
    assert wt.source_slot('s1', 'p1__b') == ('p1', 'b') and wt.source_slot('s1', 'main') == ('s1', 'main')
    assert arch['id'] == 's1' and arch['name'] == 'S1 + P1' and arch['duration_estimate_minutes'] == 90
    assert arch['slots'][2]['load'].startswith('Light, work on form (written: 24 kg')
    assert arch['slots'][0]['load'] == '24 kg (53 lb)', 'the warm-up is never lightened'
    assert set(arch['required_equipment']) == {'tire'}


def test_a_light_week_runs_every_day_light():
    entry = {'week_template': TEMPLATE, 'drop_order': []}
    plain, _ = wt.plan_week(entry, FW, {'days_per_week': 7, 'session_time_minutes': 90}, ARCH, {}, _fits([]))
    light, _ = wt.plan_week({**entry, 'light_week': True}, FW, {'days_per_week': 7, 'session_time_minutes': 90},
                            ARCH, {}, _fits([]))
    sessions = [s for day in light.values() for s in day]
    assert sessions and all(s.get('light') for s in sessions), [s.get('light') for s in sessions]
    assert sorted(light) == sorted(plain)
    assert not all(s.get('light') for day in plain.values() for s in day)


def test_fixed_days_stay_where_they_are_written():
    entry = {'week_template': ['rec', 'rest', 'rec', 'rest', 'rest', 'rec', 'rest'], 'drop_order': []}
    c = {'days_per_week': 2, 'session_time_minutes': 60, 'preferred_days': [2, 4, 7], 'forced_rest_days': [1],
         'day_configs': {3: {'minutes': 5}}}
    moved, _ = wt.plan_week(entry, FW, c, ARCH, {}, _fits([]))
    assert sorted(moved) != [1, 3, 6]
    fixed, notes = wt.plan_week(entry, {**FW, 'fixed_days': True}, c, ARCH, {}, _fits([]))
    assert sorted(fixed) == [1, 3, 6], sorted(fixed)
    assert not any('training days' in n or 'rest days' in n for n in notes), notes


def test_category_advice_said_once_by_level():
    # A category's advice is the method's recommendation, left to the athlete
    # (ATG's ladders, Ido's versions, Built to Move's retests; owner, as
    # Wildman's layoff): said at each piece's first movement, never acted on.
    cats = {**CATS, 'str': {**CATS['str'], 'advice': {'novice': 'Move up when ready.'}},
            'pe': {**CATS['pe'], 'advice': 'Retest now and then.'}}
    arch = wt.compose([('str', ARCH['s1']), ('pe', ARCH['p1'])], ARCH['w1'], False, cats, 'novice')
    notes = [s.get('notes') or '' for s in arch['slots']]
    assert notes[2].endswith('Move up when ready.') and notes[4].endswith('Retest now and then.'), notes
    assert sum('Move up' in n for n in notes) == 1 and not any('Move up' in n for n in notes[:2]), notes
    advanced = wt.compose([('str', ARCH['s1'])], None, False, cats, 'advanced')
    assert not any('Move up' in (s.get('notes') or '') for s in advanced['slots']), 'no advice past the last level'

    from src import goals, loader
    from src.generator import generate
    from src.package_eval import ALL_EQUIPMENT
    frameworks = list(loader.load_all_frameworks().values())

    def said(pid, level, text, weeks=1, days=6, minutes=90):
        goal = goals.philosophy_to_goal(pid, frameworks, None, level)
        p = generate(None, dict(equipment=list(ALL_EQUIPMENT), days_per_week=days, session_time_minutes=minutes,
                                training_level=level), num_weeks=weeks, goal_dict=goal, output_format='dict')
        sessions = [s for w in p['weeks'] for d in range(1, 8) for s in w['schedule'].get(d, [])]
        assert sessions, (pid, level)
        return [sum(text in ((ea.get('slot') or {}).get('notes') or '') for ea in s['exercises']) for s in sessions]

    assert set(said('ido_portal', 'novice', 'set your level to Intermediate')) == {1}
    assert set(said('ido_portal', 'intermediate', 'set your level to Advanced')) == {1}
    assert set(said('ido_portal', 'advanced', 'set your level to')) == {0}, 'advanced is the last version'
    assert set(said('atg', 'intermediate', 'Patrick writes no pass mark', days=2, minutes=60)) == {1}
    # Built to Move: the retest is the everyday practices' (after day 21), not the challenge's.
    kelly = said('kelly_starrett', 'novice', 'Test, practise, retest', weeks=4, days=7, minutes=30)
    assert kelly == [0] * 21 + [1] * 7, kelly


_EQUIPMENT = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'rings', 'box',
              'sandbag', 'medicine_ball', 'rower', 'ghd', 'rope', 'sled', 'tire', 'jump_rope', 'open_space']


def _horsemen(**overrides):
    from src import goals, loader
    from src.generator import generate
    goal = goals.philosophy_to_goal('horsemen_gpp', list(loader.load_all_frameworks().values()), 'four_month_macro')
    c = dict(equipment=list(_EQUIPMENT),
             days_per_week=6, session_time_minutes=120, training_level='intermediate')
    c.update(overrides)
    return generate(None, c, num_weeks=16, goal_dict=goal, output_format='dict'), goal


def test_long_days_take_the_long_template_days():
    cats = {**CATS, 'long': {'name': 'Long', 'modality': 'durability', 'archetypes': ['s3'], 'long_day': True}}
    entry = {'week_template': ['str', 'long', 'str', 'rest', 'rest', 'rest', 'rest'], 'drop_order': []}
    c = {'days_per_week': 3, 'session_time_minutes': 90, 'preferred_days': [1, 2, 6],
         'day_configs': {1: {'minutes': 60}, 2: {'minutes': 60}, 6: {'minutes': 90}}}
    week, _ = wt.plan_week(entry, {'categories': cats, 'warm_up_category': 'warm'}, c, ARCH, {}, _fits([]))
    assert week[6][0]['category'] == 'long' and week[1][0]['category'] == week[2][0]['category'] == 'str', week


def test_routes_regenerate_and_swap_a_templated_day():
    import api
    client = api.app.test_client()
    p, _ = _horsemen()
    c = dict(equipment=list(_EQUIPMENT), days_per_week=6, session_time_minutes=120,
             training_level='intermediate')
    # One day regenerated: another named workout of its category, as written.
    r = client.post('/api/sessions/generate', json={
        'modality': 'max_strength', 'phase': 'base', 'phase_id': 'strength', 'framework_id': 'concurrent_training',
        'category': 'strength', 'current_archetype_id': 'hm_tongue_lashing', 'constraints': c,
        'philosophy_ids': ['horsemen_gpp'], 'primary_sources': ['horsemen_gpp']})
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert body['category'] == 'strength' and body['archetype']['pool_only'] and body['warm_up'], body.get('category')
    assert body['archetype']['id'] != 'hm_tongue_lashing'
    # A warm-up slot swaps in its own archetype, and keeps the session's role.
    s = next(s for w in p['weeks'] for ss in w['schedule'].values() for s in ss if s.get('warm_up'))
    ea = next(e for e in s['exercises'] if e['slot_role'].startswith('warm_up__') and e.get('exercise'))
    r = client.post('/api/exercises/substitute', json={
        'archetype_id': s['archetype']['id'], 'slot_role': ea['slot_role'], 'exercise_id': ea['exercise']['id'],
        'constraints': c, 'philosophy_ids': ['horsemen_gpp'], 'framework_id': 'concurrent_training'})
    # Found (it used to 404); an as-written slot offers only the source's own
    # substitutes, so a movement with none answers 422 "no alternative".
    assert r.status_code == 200 or (r.status_code == 422 and 'No alternative' in r.get_json()['detail']), r.get_json()
    for a in r.get_json().get('alternatives') or []:
        assert a['assignment']['slot_role'] == ea['slot_role']


if __name__ == '__main__':
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok', name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print('FAIL', name, repr(exc))
    print('all passed' if not failed else f'{failed} failed')
    sys.exit(1 if failed else 0)
