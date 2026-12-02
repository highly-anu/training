#!/usr/bin/env python3
"""How each profile choice bears on a track, read from the package (src/profile_effects.py).

    SUPABASE_URL='' .venv/bin/python test_profile_effects.py            # check
    SUPABASE_URL='' .venv/bin/python test_profile_effects.py --write    # re-record data/profile_effects_fixture.json

That the reading is what the generator then does is tools/check_refusals.py's
cross-check, over every track; this is the document's shape, a few known
answers, the vocabulary it follows, and the route.
"""
import json
import os
import sys
from unittest.mock import patch

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import equipment, levels, loader, profile_effects  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'profile_effects_fixture.json')
_failed = 0


def check(name, ok, detail=''):
    global _failed
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f' {detail}' if not ok and detail != '' else ''))
    _failed += 0 if ok else 1


def by_id(items):
    return {i['id']: i for i in items}


def test_document():
    print('the document')
    doc = profile_effects.effects('starting_strength', 'linear_progression')
    eq, inj, lv = by_id(doc['equipment']), by_id(doc['injuries']), by_id(doc['levels'])
    check('every implement the catalog knows is answered (open space is not one)',
          set(eq) == {i['id'] for i in equipment.items()} - {'open_space', 'none'}, sorted(set(eq))[:5])
    check('every injury flag is answered', set(inj) == set(loader.load_injury_flags()))
    check('every level is answered', list(lv) == list(levels.order()))
    check('a barbell is essential to the novice progression, a rower is not used',
          eq['barbell']['status'] == 'essential' and eq['rower']['status'] == 'unused'
          and 'cannot run without barbell' in eq['barbell']['text'], (eq['barbell'], eq['rower']))
    check('a shoulder flag blocks it (the press cannot be left out)',
          inj['shoulder_impingement']['status'] == 'blocks' and 'Shoulder Impingement' in inj['shoulder_impingement']['text'],
          inj['shoulder_impingement'])
    check('an intermediate is sent to the track written for them',
          lv['novice']['status'] == 'written' and lv['intermediate']['status'] == 'other_track'
          and lv['intermediate']['track_id'] == 'texas_method', lv['intermediate'])
    check('the days and minutes it is written for', doc['days']['written'] == 3 and doc['days']['max'] == 4
          and doc['minutes']['written'], (doc['days'], doc['minutes']))
    for item in doc['equipment'] + doc['injuries'] + doc['levels']:
        if '_' in item['text'] or "['" in item['text']:
            check(f"{item['id']}: its words carry no id", False, item['text'])
            break
    else:
        check('no sentence carries an id', True)

    print('the ways it fits the days')
    cf = profile_effects.effects('crossfit', 'constantly_varied')['fit']
    three = {o['mode']: o for o in cf['by_days']['3']}
    check('under its least days: refused as written, compress and stretch offered with their words',
          three['as_written']['refused'] and 'Compress' in three['compress']['text']
          and 'weeks instead of 12' in three['stretch']['text'], three)
    check('on the days the source trains there is nothing to choose',
          [o['mode'] for o in cf['by_days']['6']] == ['as_written'] and cf['written_days'] == 6)
    ss = profile_effects.effects('starting_strength', 'linear_progression')['fit']
    two = {o['mode']: o for o in ss['by_days']['2']}
    check('a contract offers both under its least (three sessions a week on two days: 18 weeks for 12); more days rest',
          list(two) == ['as_written', 'compress', 'stretch'] and '18 weeks instead of 12' in two['stretch']['text']
          and 'rest days' in ss['by_days']['6'][0]['text'], ss['by_days']['2'])

    print('a templated track')
    cf = profile_effects.effects('crossfit', 'constantly_varied')
    eq = by_id(cf['equipment'])
    check('counts named workouts, and losing some is not losing the track',
          cf['engine'] == 'template' and eq['rings']['status'] == 'used' and 0 < eq['rings']['out'] < eq['rings']['of']
          and 'named workouts' in eq['rings']['text'], eq['rings'])

    print('a contract by level')
    novice = by_id(profile_effects.effects('wildman_kettlebell', 'general_practice', 'novice')['injuries'])
    inter = by_id(profile_effects.effects('wildman_kettlebell', 'general_practice', 'intermediate')['injuries'])
    check('a module only an intermediate runs changes the answer',
          novice['tennis_elbow']['status'] != 'blocks' and inter['tennis_elbow']['status'] == 'blocks',
          (novice['tennis_elbow']['status'], inter['tennis_elbow']['status']))
    check('an unknown philosophy or track is None',
          profile_effects.effects('nope') is None and profile_effects.effects('crossfit', 'nope') is None)


def test_vocabulary():
    print('what is added is answered, with no code')
    flags = loader.load_injury_flags()
    grown = {**flags, 'thumb_sprain': {'id': 'thumb_sprain', 'name': 'Thumb Sprain',
                                       'excluded_movement_patterns': [], 'excluded_exercises': ['back_squat']}}
    items = list(equipment.items()) + [{'id': 'hoverboard', 'label': 'Hoverboard'}]
    with patch.object(loader, 'load_injury_flags', return_value=grown), \
            patch.object(equipment, 'items', return_value=items):
        doc = profile_effects.effects('starting_strength', 'linear_progression')
    check('a new flag is judged by what it rules out',
          by_id(doc['injuries'])['thumb_sprain']['status'] == 'blocks', by_id(doc['injuries']).get('thumb_sprain'))
    check('a new implement nothing uses is said unused',
          by_id(doc['equipment'])['hoverboard']['status'] == 'unused')


def test_summary():
    print('against an athlete')
    doc = profile_effects.effects('starting_strength', 'linear_progression')
    reasons = profile_effects.summary(doc, {'equipment': ['kettlebell'], 'training_level': 'intermediate',
                                            'injury_flags': ['shoulder_impingement']})
    causes = [r['cause'] for r in reasons]
    check('what stops the track is said as reasons, each with its patch',
          causes == ['equipment', 'injury', 'level']
          and set(reasons[0]['fix']['patch']['equipment_add']) >= {'barbell', 'rack', 'plates'}
          and reasons[1]['fix']['patch'] == {'injury_flags_remove': ['shoulder_impingement']}
          and reasons[2]['fix']['patch'] == {'track_id': 'texas_method'}, reasons)
    ready = profile_effects.summary(doc, {'equipment': [e['id'] for e in doc['equipment']],
                                          'training_level': 'novice', 'injury_flags': []})
    check('nothing is said for an athlete nothing stops', ready == [], ready)


def test_route():
    print('the route')
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    client = api.app.test_client()
    r = client.get('/api/philosophies/starting_strength/profile-effects?track=linear_progression')
    doc = r.get_json()
    check('200 with the document', r.status_code == 200 and doc['track_id'] == 'linear_progression'
          and doc['level'] == 'novice')
    check('the primary track without ?track=',
          client.get('/api/philosophies/starting_strength/profile-effects').get_json()['track_id'] == doc['track_id'])
    check('404 for an unknown philosophy',
          client.get('/api/philosophies/nope/profile-effects').status_code == 404)
    if '--write' in sys.argv:
        with open(FIXTURE, 'w') as f:
            json.dump(doc, f, indent=1, sort_keys=True)
            f.write('\n')
        print(f'  wrote {os.path.relpath(FIXTURE)}')
    else:
        with open(FIXTURE) as f:
            check('the recorded fixture is current (re-record: --write)', json.load(f) == doc)


if __name__ == '__main__':
    test_document()
    test_vocabulary()
    test_summary()
    test_route()
    print(f'\n{_failed} failed' if _failed else '\nall passed')
    sys.exit(1 if _failed else 0)
