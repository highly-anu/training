"""What an athlete can add to a day, and on which settings (src/session_add.py,
`POST /api/sessions/add-options`): the profile with this session's changes over
it, every package's sessions with whether each fits and why not, the fix as a
patch, the order they are offered in — and that the add route's own pick and a
temporary change's stand-ins read the same survey.

    SUPABASE_URL='' .venv/bin/python test_session_add.py [--write]

`--write` re-records `data/add_session_fixture.json` and the web's
`frontend/src/mocks/fixtures/add-session.json`, which both clients' tests decode.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest import mock

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
os.environ.pop('ANTHROPIC_API_KEY', None)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import api  # noqa: E402
from src import loader, refusals, session_add  # noqa: E402

WRITE = '--write' in sys.argv
FIXTURES = (os.path.join(HERE, 'data', 'add_session_fixture.json'),
            os.path.join(HERE, 'frontend', 'src', 'mocks', 'fixtures', 'add-session.json'))
PROFILE = {'trainingLevel': 'intermediate', 'equipment': ['kettlebell', 'pull_up_bar'],
           'injuryFlags': ['knee_meniscus_post_op'],
           'customInjuryFlags': [{'id': 'custom_wrist', 'description': 'Sore left wrist'}]}


class Settings(unittest.TestCase):
    def test_the_profile_is_the_default(self):
        out = session_add.effective(PROFILE, None, {'session_time_minutes': 45})
        c = out['constraints']
        self.assertEqual(c['training_level'], 'intermediate')
        self.assertEqual(c['equipment'], ['kettlebell', 'pull_up_bar'])
        self.assertEqual(c['injury_flags'], ['knee_meniscus_post_op', 'custom_wrist'])
        self.assertEqual(c['session_time_minutes'], 45, "the program's session length")
        self.assertEqual(out['differs'], [])
        self.assertEqual([f['id'] for f in out['custom_injury_flags']], ['custom_wrist'])
        self.assertNotIn('weekly_schedule', c)

    def test_what_the_sheet_changes_lies_over_it_and_is_named(self):
        out = session_add.effective(PROFILE, {'equipment': ['kettlebell', 'pull_up_bar', 'barbell'],
                                              'injury_flags': [], 'session_time_minutes': 20,
                                              'training_level': 'novice'})
        self.assertEqual(sorted(out['differs']),
                         ['equipment', 'injury_flags', 'session_time_minutes', 'training_level'])
        self.assertEqual(out['constraints']['injury_flags'], [])
        self.assertEqual(out['custom_injury_flags'], [], 'a custom injury switched off goes with it')
        self.assertEqual(out['profile']['equipment'], ['kettlebell', 'pull_up_bar'], 'the profile is untouched')

    def test_the_same_equipment_in_another_order_is_no_change(self):
        out = session_add.effective(PROFILE, {'equipment': ['pull_up_bar', 'kettlebell']})
        self.assertEqual(out['differs'], [])

    def test_a_profile_without_equipment_is_assumed_and_says_so(self):
        out = session_add.effective({})
        self.assertEqual(out['constraints']['equipment'], list(session_add.DEFAULT_EQUIPMENT))
        self.assertEqual(out['constraints']['session_time_minutes'], session_add.DEFAULT_MINUTES)
        self.assertEqual({a['key'] for a in out['assumed']}, {'training_level', 'equipment'})

    def test_no_equipment_is_a_choice(self):
        self.assertEqual(session_add.effective({'equipment': []})['constraints']['equipment'], [])

    def test_an_override_no_client_sends_is_refused(self):
        for bad in ({'training_level': 'godlike'}, {'equipment': 'kettlebell'}, {'fatigue_state': 'sleepy'}):
            with self.assertRaises(session_add.Invalid):
                session_add.effective(PROFILE, bad)

    def test_minutes_are_kept_in_range(self):
        self.assertEqual(session_add.effective(PROFILE, {'session_time_minutes': 5})['constraints']
                         ['session_time_minutes'], session_add.MINUTES_RANGE[0])


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = loader.load_all_data()
        cls.flags = cls.data['injury_flags']
        cls.names = {p['id']: p.get('name') for p in loader.load_philosophies()}
        cls.flag_names = {k: v.get('name') or k for k, v in cls.flags.items()}

    def doc(self, constraints, near=None, program=()):
        found = session_add.survey(self.data, constraints, self.flags, 'base')
        return session_add.document(found, self.data, constraints, self.flag_names, self.names,
                                    list(program), set(), near)

    def test_every_package_is_in_view_and_tests_are_not(self):
        c = session_add.effective({'equipment': list(session_add.DEFAULT_EQUIPMENT)})['constraints']
        doc = self.doc(c)
        packages = {p['id'] for p in doc['packages']}
        self.assertEqual(packages, {p for p, _ in loader.package_dirs()} & packages)
        self.assertGreaterEqual(len(packages), 10)
        from src import standard_tests
        tests = {a['id'] for a in self.data['archetypes'] if standard_tests.is_test_only(a)}
        self.assertFalse(tests & {s['archetype_id'] for s in doc['sessions']})

    def test_what_fits_comes_first_and_the_rest_says_why(self):
        c = session_add.effective(PROFILE)['constraints']
        doc = self.doc(c)
        fits = [s['fits'] for s in doc['sessions']]
        self.assertEqual(fits, sorted(fits, reverse=True))
        self.assertTrue(any(fits) and not all(fits))
        for s in doc['sessions']:
            if s['fits']:
                self.assertNotIn('reason', s)
                continue
            self.assertIn(s['reason']['cause'], ('equipment', 'level', 'injury', 'method'), s)
            self.assertTrue(s['reason']['text'])
            self.assertNotIn('_', s['reason']['text'], 'ids are never the athlete\'s words')
        self.assertEqual({k['modality']: k['count'] for k in doc['kinds']},
                         {m: sum(1 for s in doc['sessions'] if s['fits'] and s['modality'] == m)
                          for m in {s['modality'] for s in doc['sessions']}})

    def test_missing_equipment_has_a_fix_that_opens_the_session(self):
        c = session_add.effective(PROFILE, {'injury_flags': []})['constraints']
        doc = self.doc(c)
        row = next(s for s in doc['sessions'] if (s.get('reason') or {}).get('cause') == 'equipment'
                   and s['reason'].get('fix'))
        patched = refusals.apply_patch(c, row['reason']['fix']['patch'])
        again = next(s for s in self.doc(patched)['sessions'] if s['archetype_id'] == row['archetype_id'])
        self.assertTrue(again['fits'] or again['reason']['cause'] != 'equipment'
                        or again['reason']['text'] != row['reason']['text'], again)
        self.assertTrue(row['reason']['fix']['text'].startswith('Add '))

    def test_an_injury_is_never_fixed_by_setting_it_aside(self):
        c = session_add.effective(PROFILE)['constraints']
        ruled = [s for s in self.doc(c)['sessions'] if (s.get('reason') or {}).get('cause') == 'injury']
        self.assertTrue(ruled)
        self.assertTrue(all('fix' not in s['reason'] for s in ruled))

    def test_the_programs_packages_lead_and_are_marked(self):
        c = session_add.effective({'equipment': ['kettlebell']})['constraints']
        doc = self.doc(c, program=['wildman_kettlebell'])
        self.assertEqual(doc['packages'][0]['id'], 'wildman_kettlebell')
        self.assertTrue(doc['packages'][0]['inProgram'])
        self.assertTrue(all(s['inProgram'] == (s['package'] == 'wildman_kettlebell') for s in doc['sessions']))

    def test_a_session_that_loads_what_the_days_around_load_is_offered_later(self):
        c = session_add.effective({'equipment': list(session_add.DEFAULT_EQUIPMENT)})['constraints']
        near = [frozenset({'lower'})]
        doc = self.doc(c, near=near)
        fitting = [s for s in doc['sessions'] if s['fits']]
        marked = [i for i, s in enumerate(fitting) if s.get('why')]
        self.assertTrue(marked, 'some session loads the legs heavily')
        self.assertGreater(min(marked), 0)
        self.assertTrue(all(not s.get('why') for s in fitting[:min(marked)]))
        self.assertEqual(session_add.day_loaded(near)['text'], 'Heavy on the days around it: lower body.')
        self.assertIsNone(session_add.day_loaded([])['text'])


def stored(goal=None, weeks=None, constraints=None):
    return {'currentProgram': {'goal': goal or {}, 'weeks': weeks or [], 'constraints': constraints or {}}}


class Routes(unittest.TestCase):
    def setUp(self):
        self.client = api.app.test_client()

    def options(self, body=None, profile=PROFILE, program=None):
        with mock.patch('src.db.get_user_profile', return_value=profile), \
                mock.patch('src.db.get_user_program', return_value=program or stored()):
            return self.client.post('/api/sessions/add-options', json=body or {})

    def test_the_options_answer(self):
        resp = self.options(program=stored({'primary_sources': ['wildman_kettlebell']},
                                           constraints={'session_time_minutes': 40}))
        self.assertEqual(resp.status_code, 200, resp.get_json())
        out = resp.get_json()
        self.assertEqual(out['constraints']['session_time_minutes'], 40)
        self.assertEqual(out['differs'], [])
        self.assertEqual([f['id'] for f in out['customInjuryFlags']], ['custom_wrist'])
        self.assertEqual(out['compose'], {'available': False, 'reason': 'no_model_key',
                                          'daily': out['compose']['daily'], 'remaining': 0})
        for key in ('profile', 'assumed', 'day', 'sessions', 'kinds', 'packages'):
            self.assertIn(key, out)
        row = out['sessions'][0]
        self.assertEqual(sorted(row), sorted(['archetype_id', 'name', 'modality', 'category', 'minutes', 'package',
                                              'packageName', 'icon', 'yours', 'inProgram', 'fits', 'long']))

    def test_an_override_opens_more(self):
        base = self.options().get_json()
        more = self.options({'overrides': {'equipment': PROFILE['equipment'] + ['barbell', 'plates', 'rack'],
                                           'injury_flags': []}}).get_json()
        fits = lambda d: sum(1 for s in d['sessions'] if s['fits'])  # noqa: E731
        self.assertGreater(fits(more), fits(base))
        self.assertEqual(sorted(more['differs']), ['equipment', 'injury_flags'])

    def test_a_bad_override_is_a_422(self):
        self.assertEqual(self.options({'overrides': {'training_level': 'godlike'}}).status_code, 422)

    def test_the_days_around_the_day_are_read_from_the_stored_program(self):
        heavy = {'modality': 'max_strength', 'archetype': {'id': 'x'}, 'exercises': [
            {'exercise': {'id': 'back_squat', 'movement_patterns': ['squat']},
             'slot': {'role': 'primary_squat', 'slot_type': 'sets_reps', 'intensity': 'heavy'}}]}
        weeks = [{'phase': 'base', 'schedule': {'Monday': [heavy], 'Tuesday': []}}]
        out = self.options({'week_index': 0, 'day': 'Tuesday'}, program=stored(weeks=weeks)).get_json()
        self.assertIn('regions', out['day'])
        none = self.options({'week_index': 0, 'day': 'Friday'}, program=stored(weeks=weeks)).get_json()
        self.assertEqual(none['day'], {'regions': [], 'text': None})

    def test_what_the_library_says_fits_the_add_route_fills(self):
        out = self.options(profile={**PROFILE, 'injuryFlags': [], 'customInjuryFlags': []}).get_json()
        picks = [s for s in out['sessions'] if s['fits']][:6]
        self.assertTrue(picks)
        for s in picks:
            with mock.patch('src.db.get_user_profile', return_value=PROFILE), \
                    mock.patch('src.db.get_user_program', return_value=stored()):
                resp = self.client.post('/api/sessions/generate', json={
                    'add': True, 'archetype_id': s['archetype_id'], 'modality': s['modality'], 'phase': 'base',
                    'constraints': out['constraints']})
            self.assertEqual(resp.status_code, 200, (s, resp.get_json()))
            got = resp.get_json()
            self.assertTrue(got['added'])
            unfilled = [e for e in got['exercises'] if e.get('exercise') is None and not e.get('meta')]
            self.assertEqual(unfilled, [], s['archetype_id'])

    def test_an_add_without_settings_takes_the_profiles(self):
        seen = {}
        real = session_add.survey

        def spy(data, constraints, *a, **k):
            seen.update(constraints)
            return real(data, constraints, *a, **k)
        with mock.patch('src.db.get_user_profile', return_value=PROFILE), \
                mock.patch('src.db.get_user_program', return_value=stored()), \
                mock.patch.object(session_add, 'survey', spy):
            resp = self.client.post('/api/sessions/generate', json={
                'add': True, 'modality': 'mobility', 'phase': 'base',
                'constraints': {'session_time_minutes': 30, 'fatigue_state': 'normal'}})
        self.assertIn(resp.status_code, (200, 422))
        self.assertEqual(seen['equipment'], ['kettlebell', 'pull_up_bar'], 'the phone before 1.60 sent none')
        self.assertEqual(seen['session_time_minutes'], 30, 'what the body says stands')
        self.assertIn('knee_meniscus_post_op', seen['injury_flags'])
        self.assertIn('custom_wrist', seen['injury_flags'])

    def test_a_stand_in_list_reads_the_same_survey(self):
        session = {'modality': 'mobility', 'archetype': {'id': 'none', 'duration_estimate_minutes': 20}}
        with api.app.test_request_context():
            api.g.user_id = 'local-dev-user'
            found = api._temporary_candidates(session, {'phase': 'base'},
                                              {'equipment': ['kettlebell'], 'training_level': 'intermediate',
                                               'injury_flags': [], 'session_time_minutes': 30})
        self.assertTrue(found)
        data = loader.load_all_data()
        fits = {a['id'] for a, _, misfit in session_add.survey(
            data, {'equipment': ['kettlebell'], 'training_level': 'intermediate', 'injury_flags': [],
                   'session_time_minutes': 30, 'fatigue_state': 'normal'}, data['injury_flags'], 'base')
            if misfit is None}
        self.assertTrue({c['archetype_id'] for c in found} <= fits)

    def test_the_fixture_is_current(self):
        body = {'week_index': 0, 'day': 'Tuesday'}
        out = self.options(body, program=stored({'primary_sources': ['wildman_kettlebell']})).get_json()
        keep = [s for s in out['sessions'] if s['fits']][:6] + [s for s in out['sessions'] if not s['fits']][:6]
        doc = {'options': {**out, 'sessions': keep}}
        if WRITE:
            for path in FIXTURES:
                with open(path, 'w', encoding='utf-8') as fh:
                    json.dump(doc, fh, indent=1, ensure_ascii=False)
                    fh.write('\n')
        for path in FIXTURES:
            with open(path, encoding='utf-8') as fh:
                recorded = json.load(fh)
            self.assertEqual(sorted(recorded['options']), sorted(doc['options']), path)
            self.assertEqual(sorted(recorded['options']['sessions'][0]), sorted(keep[0]), path)
            self.assertEqual(sorted(recorded['options']['sessions'][-1]['reason']), sorted(keep[-1]['reason']), path)


if __name__ == '__main__':
    sys.argv = [a for a in sys.argv if a != '--write']
    unittest.main(verbosity=1)
