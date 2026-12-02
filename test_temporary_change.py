"""Temporary changes: a constraint that holds for a period inside one program
(src/temporary_change.py and the /api/programs/temporary-changes routes).

The pure half on hand-built weeks, then the routes on two real programs — a
templated one (the period's days change, the rest is the stored program) and a
training contract the change refuses (every session of the period is `unfit`,
answered with a stand-in or a rest day). No database: the store is patched.

    SUPABASE_URL='' .venv/bin/python test_temporary_change.py
    SUPABASE_URL='' .venv/bin/python test_temporary_change.py --write   # re-record data/temporary_change_fixture.json
"""
from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from datetime import date, timedelta
from unittest import mock

os.environ.setdefault('SUPABASE_URL', '')
os.environ.setdefault('DATABASE_URL', '')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import api  # noqa: E402
from src import program_history as ph, temporary_change as tc  # noqa: E402

FIXTURE = os.path.join(ROOT, 'data', 'temporary_change_fixture.json')
TODAY = date.today()
MONDAY = TODAY - timedelta(days=TODAY.weekday())
START = (MONDAY - timedelta(days=7)).isoformat()      # the athlete is in week 2
ALL = ['barbell', 'rack', 'plates', 'kettlebell', 'dumbbell', 'pull_up_bar', 'box', 'medicine_ball',
       'rower', 'rings', 'open_space', 'bench', 'jump_rope', 'bike', 'dip_bars']


def session(arch: str, modality: str = 'strength', exercises=('a',), **extra) -> dict:
    return {'modality': modality, 'archetype': {'id': arch, 'name': arch.title(), 'duration_estimate_minutes': 40},
            'exercises': [{'exercise': {'id': e}, 'load': {'sets': 3}} for e in exercises], **extra}


def week(n: int, **days) -> dict:
    return {'week_number': n, 'phase': 'base', 'week_in_phase': n, 'schedule': days}


# ── Pure ────────────────────────────────────────────────────────────────────

class Pure(unittest.TestCase):
    def change(self, start: int, days: int, **changes) -> dict:
        first = date.fromisoformat(START) + timedelta(days=start)
        return {'id': 't1', 'from': first.isoformat(), 'until': (first + timedelta(days=days - 1)).isoformat(),
                'changes': changes or {'equipment': ['kettlebell']}}

    def test_the_period_changes_only_what_it_names(self):
        base = {'equipment': ['barbell', 'rack'], 'injury_flags': [], 'days_per_week': 4, 'training_level': 'novice'}
        out = tc.effective(base, {'equipment': ['kettlebell'], 'training_level': 'elite'})
        self.assertEqual(out['equipment'], ['kettlebell'])
        self.assertEqual(out['training_level'], 'novice', 'a level is not a temporary change')
        self.assertEqual(base['equipment'], ['barbell', 'rack'], 'the program\'s own constraints are not touched')

    def test_a_request_is_checked(self):
        ok = tc.normalise({'weeks': 2, 'changes': {'equipment': ['kettlebell']}}, TODAY)
        self.assertEqual(ok['from'], TODAY.isoformat())
        self.assertEqual(ok['until'], (TODAY + timedelta(days=13)).isoformat())
        self.assertIsNone(tc.normalise({'changes': {'days_per_week': 3}}, TODAY)['until'], 'until the athlete ends it')
        for bad in ({'changes': {}}, {'changes': {'training_level': 'elite'}},
                    {'from': (TODAY - timedelta(days=1)).isoformat(), 'changes': {'days_per_week': 3}},
                    {'weeks': 20, 'changes': {'days_per_week': 3}},
                    {'changes': {'days_per_week': 0}}, {'changes': {'equipment': 'kettlebell'}},
                    {'from': 'tomorrow', 'changes': {'days_per_week': 3}}):
            with self.assertRaises(tc.Invalid, msg=bad):
                tc.normalise(bad, TODAY)

    def test_only_the_periods_changed_days_are_written(self):
        stored = [week(1, Monday=[session('a')], Wednesday=[session('b')], Friday=[session('c')]),
                  week(2, Monday=[session('a')], Wednesday=[session('b')], Friday=[session('c')])]
        base_tail = copy.deepcopy(stored)
        # The athlete swapped Friday's exercise by hand: no part of the change.
        stored[0]['schedule']['Friday'] = [session('c', exercises=('swapped',))]
        new_tail = [week(1, Monday=[session('k')], Wednesday=[session('b')], Friday=[session('c')]),
                    week(2, Monday=[session('k')], Wednesday=[session('k2')], Friday=[session('c')])]
        change = self.change(0, 9)                        # week 1 and Monday, Tuesday of week 2
        days = tc.changed_days(base_tail, new_tail, 0, START, change)
        self.assertEqual(days, {(0, 'Monday'), (1, 'Monday')})
        out = tc.splice(stored, new_tail, 0, days, 't1')
        self.assertEqual(out[0]['schedule']['Monday'][0]['archetype']['id'], 'k')
        self.assertEqual(out[0]['schedule']['Monday'][0]['temporary'], 't1')
        self.assertEqual(out[0]['schedule']['Friday'], stored[0]['schedule']['Friday'], 'the swap stays')
        self.assertEqual(out[1]['schedule']['Wednesday'], stored[1]['schedule']['Wednesday'], 'after the period')
        self.assertNotIn('temporary', stored[0]['schedule']['Monday'][0], 'the stored weeks are not edited')
        changed = tc.changed_sessions(stored, out, START, change)
        self.assertEqual([(c['weekIndex'], c['day'], c['change']) for c in changed],
                         [(0, 'Monday', 'session'), (1, 'Monday', 'session')])

    def test_a_refused_period_makes_every_session_unfit_and_each_gets_an_answer(self):
        stored = [week(1, Monday=[session('a')], Wednesday=[session('b'), session('x', added=True)])]
        change = self.change(0, 7)
        unfit = tc.unfit_sessions(stored, None, 0, START, change, 'Needs a barbell.')
        self.assertEqual([u['key'] for u in unfit], ['0-Monday-0', '0-Wednesday-0'], 'an added extra is the athlete\'s own')
        self.assertTrue(all(u['reason'] == 'Needs a barbell.' and not u['canKeep'] for u in unfit))
        self.assertEqual(tc.missing_choices(unfit, {'0-Monday-0': 'rest'}), ['0-Wednesday-0'])
        spliced = tc.splice(stored, [], 0, set(), 't1')
        stand_in = session('s', modality='mobility', added=True)
        out = tc.apply_choices(spliced, unfit, {'0-Monday-0': 'rest', '0-Wednesday-0': 's'},
                               {'0-Wednesday-0': stand_in}, 't1')
        self.assertNotIn('Monday', out[0]['schedule'], 'rested')
        wednesday = out[0]['schedule']['Wednesday']
        self.assertEqual([s['archetype']['id'] for s in wednesday], ['s', 'x'], 'the extra keeps its place')
        self.assertEqual(wednesday[0]['stands_in_for'], {'archetype_id': 'b', 'name': 'B'})
        self.assertEqual(wednesday[0]['temporary'], 't1')
        self.assertNotIn('added', wednesday[0], 'a stand-in counts as the planned session')

    def test_a_session_the_period_leaves_with_an_empty_slot_is_unfit_and_may_be_kept(self):
        stored = [week(1, Monday=[session('a', exercises=('a', 'b'))])]
        gap = session('a', exercises=('a',))
        gap['exercises'].append({'exercise': None, 'blocked_by': {'cause': 'equipment'}})
        unfit = tc.unfit_sessions(stored, [week(1, Monday=[gap])], 0, START, self.change(0, 7))
        self.assertEqual(len(unfit), 1)
        self.assertTrue(unfit[0]['canKeep'])
        self.assertIn('equipment', unfit[0]['reason'])

    def test_a_refused_periods_session_says_what_it_needs_itself(self):
        catalog = {'swing': {'id': 'swing', 'name': 'Swing', 'equipment': ['kettlebell']},
                   'halo': {'id': 'halo', 'name': 'Halo', 'equipment': ['kettlebell'],
                            'contraindicated_with': ['wrist_injury']},
                   'squat': {'id': 'squat', 'name': 'Air Squat', 'equipment': ['none']}}
        base = {'equipment': ['kettlebell', 'open_space'], 'injury_flags': []}
        labels = {'kettlebell': 'Kettlebell', 'wrist_injury': 'Wrist injury'}
        swings = session('m', exercises=('swing', 'squat'))
        squats = session('m', exercises=('squat',))
        halos = session('m', exercises=('halo', 'squat'))
        no_bell = {**base, 'equipment': ['open_space']}
        self.assertEqual(tc.session_reason(swings, no_bell, base, catalog, labels),
                         'Needs kettlebell, which you will not have.')
        self.assertIsNone(tc.session_reason(squats, no_bell, base, catalog, labels),
                          'nothing of its own is missing: the method\'s reason stands')
        wrist = {**base, 'injury_flags': ['wrist_injury']}
        self.assertEqual(tc.session_reason(halos, wrist, base, catalog, labels), 'Wrist injury rules out Halo.')
        stored = [week(1, Monday=[swings], Wednesday=[squats])]
        unfit = tc.unfit_sessions(stored, None, 0, START, self.change(0, 7), 'The track needs a kettlebell.',
                                  reason_for=lambda s: tc.session_reason(s, no_bell, base, catalog, labels))
        self.assertEqual([u['reason'] for u in unfit],
                         ['Needs kettlebell, which you will not have.', 'The track needs a kettlebell.'])

    def test_the_days_after_a_period_leave_other_periods_alone(self):
        stored = [week(1), week(2), week(3)]
        first = date.fromisoformat(START)
        other = {'from': (first + timedelta(days=14)).isoformat(), 'until': (first + timedelta(days=15)).isoformat()}
        days = tc.days_after(START, stored, (first + timedelta(days=11)).isoformat(), [other])
        self.assertIn((1, 'Saturday'), days)
        self.assertNotIn((1, 'Friday'), days, 'the period\'s last day')
        self.assertNotIn((2, 'Monday'), days, 'another live period\'s day')
        self.assertIn((2, 'Wednesday'), days)

    def test_a_rebuild_does_not_count_what_it_places_inside_the_period(self):
        first = date.fromisoformat(START)
        w = week(1, Monday=[{**session('m'), 'modules': [{'id': 'swing', 'forecast_step': 3}]}],
                 Tuesday=[{**session('m'), 'modules': [{'id': 'press', 'forecast_step': 1, 'deload': True}]}],
                 Friday=[{**session('m'), 'modules': [{'id': 'swing', 'forecast_step': 4}]}])
        self.assertEqual(tc.module_counts(w, START, 0, (first + timedelta(days=2)).isoformat()), {'swing': 1})
        cut = tc.through_period([w], START, (first + timedelta(days=1)).isoformat(), (first + timedelta(days=4)).isoformat())
        self.assertEqual([sorted(x['schedule']) for x in cut], [['Friday', 'Tuesday']])

    def test_fewer_days_is_not_unfit(self):
        stored = [week(1, Monday=[session('a')], Wednesday=[session('b')])]
        change = self.change(0, 7, days_per_week=1)
        self.assertEqual(tc.unfit_sessions(stored, [week(1, Monday=[session('a')])], 0, START, change), [])

    def test_one_change_at_a_time(self):
        a = self.change(7, 7)
        b = {**self.change(10, 7), 'id': 't2'}
        self.assertEqual(tc.overlapping([a], b, date.fromisoformat(START)), a)
        self.assertIsNone(tc.overlapping([a], {**self.change(14, 7), 'id': 't2'}, date.fromisoformat(START)))
        ended = date.fromisoformat(a['until']) + timedelta(days=1)
        self.assertEqual(tc.live([a], ended), [], 'an ended period needs no write')

    def test_a_change_is_said_in_one_line(self):
        base = {'equipment': ['barbell', 'rack', 'kettlebell', 'open_space'], 'injury_flags': []}
        labels = {'kettlebell': 'Kettlebell', 'barbell': 'Barbell', 'rack': 'Rack', 'wrist_injury': 'Wrist injury'}
        c = {'from': '2026-12-02', 'until': '2026-12-16', 'changes': {'equipment': ['kettlebell', 'open_space']}}
        self.assertEqual(tc.describe(c, base, labels), 'Kettlebell only · until 16 Dec')
        c = {'from': '2026-12-02', 'until': None,
             'changes': {'injury_flags': ['wrist_injury'], 'days_per_week': 3, 'equipment': ['open_space']}}
        self.assertEqual(tc.describe(c, base, labels), 'No equipment · Wrist injury · 3 days a week · until you end it')

    def test_a_contract_whose_period_runs_other_steps_wants_a_rebuild_after(self):
        def w(*steps):
            return [week(1, Monday=[{**session('m'), 'modules': [{'id': 'swing', 'forecast_step': s}]}
                                    for s in steps])]
        self.assertFalse(tc.contract_drift(w(3, 4), w(3, 4)))
        self.assertTrue(tc.contract_drift(w(3, 4), w(3)))

    def test_the_rest_resumes_each_week_in_its_own_phase(self):
        env = {'programStartDate': START, 'eventDate': None, 'currentProgram': {
            'constraints': {'equipment': ['kettlebell'], 'start_phase': 'p1', 'periodization_week': 1,
                            'module_progression_state': {'x': 1}, 'schedule_fit': {'mode': 'compress'}},
            'weeks': [{'week_number': 1, 'phase_id': 'p1', 'week_in_phase': 1, 'track_id': 't'},
                      {'week_number': 2, 'phase_id': 'p2', 'week_in_phase': 1, 'track_id': 't'},
                      {'week_number': 3, 'phase_id': 'p2', 'week_in_phase': 2, 'track_id': 't'}]}}
        body = tc.tail_body(env, 2, {'philosophy_id': 'm', 'track_id': 't'})
        self.assertEqual((body['num_weeks'], body['week_in_program'], body['philosophy_id']), (1, 3, 'm'))
        self.assertEqual(body['constraints']['start_phase'], 'p2')
        self.assertEqual(body['constraints']['periodization_week'], 2)
        self.assertEqual(body['constraints']['schedule_fit'], {'mode': 'compress'}, 'sent whole')
        self.assertNotIn('module_progression_state', body['constraints'], 'the server reads the confirmed state')
        self.assertIsNone(tc.tail_body(env, 2, None))


# ── The routes ──────────────────────────────────────────────────────────────

def build(philosophy: str, equipment: list, days: int) -> dict:
    client = api.app.test_client()
    resp = client.post('/api/programs/generate', json={
        'philosophy_id': philosophy, 'num_weeks': 6, 'start_date': START,
        'constraints': {'training_level': 'intermediate', 'days_per_week': days, 'session_time_minutes': 60,
                        'equipment': equipment, 'injury_flags': []}})
    program = resp.get_json()
    assert program.get('weeks'), program.get('validation')
    return {'currentProgram': program, 'programStartDate': program.get('program_start_date') or START,
            'eventDate': None, 'sourceGoalIds': [philosophy], 'sourceGoalWeights': {}}


class Store:
    """The athlete's stored program, in memory."""
    def __init__(self, envelope: dict):
        self.envelope = envelope
        self.revision = 1

    def get(self, _user):
        return copy.deepcopy(self.envelope)

    def save(self, _user, envelope):
        self.envelope = copy.deepcopy(envelope)
        self.revision += 1

    def patched(self):
        return mock.patch.multiple('src.db', get_user_program=self.get, save_user_program=self.save,
                                   get_program_revision=lambda _u: str(self.revision))


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.templated = build('crossfit', ALL, 5)
        cls.contract = build('wildman_kettlebell', ['kettlebell', 'open_space'], 4)

    def setUp(self):
        self.client = api.app.test_client()

    def dated(self, envelope) -> dict:
        start = envelope['programStartDate']
        return {(wi, day): tc.session_calendar_date(start, wi, day)
                for wi in range(len(envelope['currentProgram']['weeks'])) for day in tc.DAY_NAMES}

    def test_a_templated_period_changes_its_days_and_the_block_carries_on(self):
        store = Store(self.templated)
        body = {'weeks': 2, 'changes': {'equipment': ['kettlebell', 'pull_up_bar', 'open_space']}}
        with store.patched():
            preview = self.client.post('/api/programs/temporary-changes/preview', json=body)
            self.assertEqual(preview.status_code, 200, preview.get_json())
            doc = preview.get_json()
            self.assertEqual(store.revision, 1, 'a preview stores nothing')
            self.assertTrue(doc['affected'])
            self.assertFalse(doc['refused'])
            self.assertGreater(doc['sessions']['changed'], 0)
            self.assertEqual(doc['window']['from'], TODAY.isoformat())
            until = doc['window']['until']
            self.assertTrue(all(TODAY.isoformat() <= c['date'] <= until for c in doc['changes']))
            self.assertIn('only', doc['text'])

            body['stand_ins'] = {u['key']: 'rest' for u in doc['unfit']}
            applied = self.client.post('/api/programs/temporary-changes', json={**body, 'baseRevision': '1'})
            self.assertEqual(applied.status_code, 200, applied.get_json())
            out = applied.get_json()
            self.assertTrue(out['saved'])
        before, after = self.templated['currentProgram'], store.envelope['currentProgram']
        self.assertEqual(after['constraints'], before['constraints'], 'the program\'s own constraints stay')
        entries = after['temporary_changes']
        self.assertEqual(len(entries), 1)
        dates = self.dated(self.templated)
        for (wi, day), on in dates.items():
            old = (before['weeks'][wi]['schedule'] or {}).get(day) or []
            new = (after['weeks'][wi]['schedule'] or {}).get(day) or []
            if not TODAY.isoformat() <= on <= until:
                self.assertEqual(new, old, f'{on} is outside the period')
            for s in new:
                if s.get('temporary'):
                    self.assertEqual(s['temporary'], entries[0]['id'])
                    needs = set((s.get('archetype') or {}).get('required_equipment') or [])
                    self.assertLessEqual(needs, {'kettlebell', 'pull_up_bar', 'open_space', 'none'}, (on, needs))
        # The block carries on: nothing behind the athlete diverges.
        old_rows = ph.flatten_program('old', self.templated)
        new_rows = ph.flatten_program('new', store.envelope)
        divergence = ph.divergence_date(old_rows, new_rows, date.fromisoformat(self.templated['programStartDate']))
        self.assertIsNotNone(divergence)
        self.assertGreaterEqual(divergence, TODAY)
        self.assertIsNotNone(ph.carry_over_until(TODAY, divergence), 'continued, not a new version')
        served = out['program']['currentProgram']['temporary_changes'][0]
        self.assertTrue(served['active'])
        self.assertEqual(served['text'], doc['text'])

        # Ending it now puts the method's own days back.
        with store.patched():
            ended = self.client.delete(f"/api/programs/temporary-changes/{entries[0]['id']}")
            self.assertEqual(ended.status_code, 200, ended.get_json())
        restored = store.envelope['currentProgram']
        self.assertEqual(restored['temporary_changes'], [])
        marks = [s for w in restored['weeks'] for d in (w['schedule'] or {}).values() for s in d if s.get('temporary')]
        self.assertEqual(marks, [])
        with store.patched():
            self.assertEqual(self.client.delete(f"/api/programs/temporary-changes/{entries[0]['id']}").status_code, 404)

    def test_a_refused_contract_period_is_answered_session_by_session(self):
        store = Store(self.contract)
        body = {'days': 7, 'changes': {'equipment': ['open_space']}}
        with store.patched():
            doc = self.client.post('/api/programs/temporary-changes/preview', json=body).get_json()
            self.assertTrue(doc['refused'])
            self.assertTrue(doc['reasons'], 'the refusal\'s own reasons')
            self.assertGreater(len(doc['unfit']), 0)
            self.assertEqual(doc['sessions']['unfit'], len(doc['unfit']))
            self.assertEqual(doc['needsChoices'], [u['key'] for u in doc['unfit']])
            for u in doc['unfit']:
                self.assertIn('kettlebell', u['reason'].lower())
                self.assertFalse(u['canKeep'])

            unanswered = self.client.post('/api/programs/temporary-changes', json=body)
            self.assertEqual(unanswered.status_code, 422)
            self.assertEqual(unanswered.get_json()['detail'], 'choices_needed')
            self.assertEqual(store.revision, 1)

            with_alternatives = [u for u in doc['unfit'] if u['alternatives']]
            self.assertTrue(with_alternatives, 'something fits open space')
            pick = with_alternatives[0]
            choices = {u['key']: 'rest' for u in doc['unfit']}
            choices[pick['key']] = pick['alternatives'][0]['archetype_id']
            wrong = self.client.post('/api/programs/temporary-changes',
                                     json={**body, 'stand_ins': {**choices, pick['key']: 'no_such_session'}})
            self.assertEqual(wrong.status_code, 422)
            applied = self.client.post('/api/programs/temporary-changes', json={**body, 'stand_ins': choices})
            self.assertEqual(applied.status_code, 200, applied.get_json())
            stale = self.client.post('/api/programs/temporary-changes',
                                     json={'from': (TODAY + timedelta(days=30)).isoformat(), 'days': 3,
                                           'changes': {'session_time_minutes': 30}, 'baseRevision': '1'})
            self.assertIn(stale.status_code, (409, 422), stale.get_json())
            overlap = self.client.post('/api/programs/temporary-changes/preview',
                                       json={'days': 3, 'changes': {'session_time_minutes': 30}})
            self.assertEqual(overlap.status_code, 409)
        weeks = store.envelope['currentProgram']['weeks']
        day = weeks[pick['weekIndex']]['schedule'][pick['day']]
        stand_in = day[pick['index']]
        self.assertEqual(stand_in['archetype']['id'], choices[pick['key']])
        self.assertEqual(stand_in['stands_in_for']['name'], pick['name'])
        self.assertNotIn('added', stand_in)
        self.assertNotIn('modules', stand_in, 'a stand-in earns nothing for the contract')
        rested = [u for u in doc['unfit'] if u['key'] != pick['key']]
        for u in rested:
            self.assertFalse((weeks[u['weekIndex']]['schedule'] or {}).get(u['day']), u)

    def steps(self, envelope) -> dict:
        """Each contract module's advancing forecast steps from today on, in order."""
        out: dict = {}
        weeks = envelope['currentProgram']['weeks']
        for wi, w in enumerate(weeks):
            for day in tc.DAY_NAMES:
                if tc.session_calendar_date(envelope['programStartDate'], wi, day) < TODAY.isoformat():
                    continue
                for s in (w['schedule'] or {}).get(day) or []:
                    for m in s.get('modules') or []:
                        if not m.get('deload', s.get('is_deload')):
                            out.setdefault(m['id'], []).append(m['forecast_step'])
        return out

    def test_a_contract_picks_up_after_the_period_where_the_period_leaves_it(self):
        store = Store(self.contract)
        body = {'days': 7, 'changes': {'equipment': ['open_space']}}
        with store.patched():
            doc = self.client.post('/api/programs/temporary-changes/preview', json=body).get_json()
            self.assertEqual(doc['after'], 'kept', 'unanswered: nothing is written yet')
            body['stand_ins'] = {u['key']: 'rest' for u in doc['unfit']}
            answered = self.client.post('/api/programs/temporary-changes/preview', json=body).get_json()
            self.assertEqual(answered['after'], 'rebuilt')
            applied = self.client.post('/api/programs/temporary-changes', json=body)
            self.assertEqual(applied.status_code, 200, applied.get_json())
            self.assertEqual(applied.get_json()['document']['after'], 'rebuilt')
        before, after = self.steps(self.contract), self.steps(store.envelope)
        self.assertTrue(after, 'the contract runs again after the period')
        for module, steps in after.items():
            first = steps[0]
            self.assertEqual(steps, list(range(first, first + len(steps))), f'{module}: no step skipped or repeated')
            # Nothing is logged here, so nothing is confirmed: the method resumes at
            # its first step, where `confirmed_state` will read the next clean session
            # (the stored plan had forecast week 1 as done and stood at a later step).
            self.assertEqual(first, 0, f'{module}: resumes at the confirmed step')
            self.assertGreater(before[module][0], 0)
            self.assertLess(len(steps), len(before[module]), f'{module}: the rested week\'s sessions are gone')
        until = (TODAY + timedelta(days=6)).isoformat()
        for wi, w in enumerate(store.envelope['currentProgram']['weeks']):
            for day, sessions in (w['schedule'] or {}).items():
                if tc.session_calendar_date(START, wi, day) > until:
                    self.assertFalse([s for s in sessions if s.get('temporary')], 'the days after carry no mark')

    def test_a_live_change_is_extended_and_shortened(self):
        store = Store(self.templated)
        body = {'days': 7, 'changes': {'equipment': ['kettlebell', 'pull_up_bar', 'open_space']}}
        with store.patched():
            doc = self.client.post('/api/programs/temporary-changes/preview', json=body).get_json()
            body['stand_ins'] = {u['key']: 'rest' for u in doc['unfit']}
            self.assertEqual(self.client.post('/api/programs/temporary-changes', json=body).status_code, 200)
            entry = store.envelope['currentProgram']['temporary_changes'][0]
            week_one = self.marked_dates(store.envelope)

            longer = (TODAY + timedelta(days=13)).isoformat()
            moved = self.client.patch(f"/api/programs/temporary-changes/{entry['id']}", json={'until': longer})
            if moved.status_code == 422:      # the second week reaches a session with no answer yet
                needs = moved.get_json()['needsChoices']
                moved = self.client.patch(f"/api/programs/temporary-changes/{entry['id']}",
                                          json={'until': longer, 'stand_ins': {k: 'rest' for k in needs}})
            self.assertEqual(moved.status_code, 200, moved.get_json())
            kept = store.envelope['currentProgram']['temporary_changes']
            self.assertEqual([(c['id'], c['from'], c['until']) for c in kept], [(entry['id'], entry['from'], longer)])
            two_weeks = self.marked_dates(store.envelope)
            self.assertGreaterEqual(two_weeks, week_one)
            self.assertTrue(any(d > entry['until'] for d in two_weeks), 'the second week is the period\'s now')

            sooner = (TODAY + timedelta(days=2)).isoformat()
            cut = self.client.patch(f"/api/programs/temporary-changes/{entry['id']}", json={'until': sooner})
            self.assertEqual(cut.status_code, 200, cut.get_json())
            self.assertTrue(all(d <= sooner for d in self.marked_dates(store.envelope)))
            self.assertEqual(self.client.patch(f"/api/programs/temporary-changes/{entry['id']}", json={}).status_code, 422)
            self.assertEqual(self.client.patch('/api/programs/temporary-changes/nope', json={'until': None}).status_code, 404)

    def marked_dates(self, envelope) -> set:
        return {tc.session_calendar_date(envelope['programStartDate'], wi, day)
                for wi, w in enumerate(envelope['currentProgram']['weeks'])
                for day, sessions in (w['schedule'] or {}).items() if any(s.get('temporary') for s in sessions)}

    def test_stand_ins_that_load_the_days_around_them_come_last(self):
        program = self.contract['currentProgram']
        weeks = program['weeks']
        day = next(d for d in tc.DAY_NAMES if (weeks[1]['schedule'] or {}).get(d))
        planned = weeks[1]['schedule'][day][0]
        with api.app.test_request_context():
            api.g.user_id = 'local-dev-user'
            near = api._temporary_neighbours(weeks, 1, day)
            everything = [frozenset({'lower', 'upper_push', 'upper_pull', 'trunk', 'cardio'})]
            ranked = api._temporary_candidates(planned, weeks[1], {**program['constraints'], 'equipment': ['open_space']},
                                               everything, limit=20)
        self.assertIsInstance(near, list)
        self.assertTrue(ranked)
        flagged = ['loads what' in c['why'] for c in ranked if c['why'].startswith('Same kind')]
        self.assertEqual(flagged, sorted(flagged), 'within a kind, the ones that clash with the neighbours come last')

    def test_a_save_never_rewrites_a_day_behind_the_athlete(self):
        store = Store(self.templated)
        stored = store.envelope
        weeks = stored['currentProgram']['weeks']
        behind = next(d for d in tc.DAY_NAMES if (weeks[0]['schedule'] or {}).get(d))
        ahead = next(d for d in reversed(tc.DAY_NAMES) if (weeks[-1]['schedule'] or {}).get(d))

        def moved(week_index, day):
            body = copy.deepcopy(stored)
            body['currentProgram']['weeks'][week_index]['schedule'].pop(day)
            return body
        with store.patched(), mock.patch.object(api, '_user_today', return_value=TODAY):
            past = self.client.put('/api/user/program', json=moved(0, behind))
            self.assertEqual(past.status_code, 409, past.get_json())
            self.assertEqual(past.get_json()['detail'], 'past_day_changed')
            self.assertEqual(past.get_json()['dates'], [tc.session_calendar_date(START, 0, behind)])
            self.assertEqual(store.revision, 1, 'nothing was saved')
            future = self.client.put('/api/user/program', json=moved(len(weeks) - 1, ahead))
            self.assertEqual(future.status_code, 200, future.get_json())
            self.assertEqual(store.revision, 2)
            # Another program on the same start date is not this case.
            other = moved(0, behind)
            other['sourceGoalIds'] = ['another_method']
            self.assertEqual(api._past_days_changed('u', other), [])
            # Loads and constraints are no session's identity: adjust and adopt never trip it.
            loads = copy.deepcopy(store.envelope)
            for s in loads['currentProgram']['weeks'][0]['schedule'][behind]:
                for ea in s.get('exercises') or []:
                    ea['load'] = {'sets': 99}
            loads['currentProgram']['constraints']['equipment'] = ['kettlebell']
            self.assertEqual(api._past_days_changed('u', loads), [])

    def test_the_watches_are_told_a_session_is_a_stand_in(self):
        stand_in = {**session('s', modality='mobility'), 'stands_in_for': {'archetype_id': 'b', 'name': 'Swing Practice'}}
        with api.app.test_request_context():
            api.g.user_id = 'local-dev-user'
            self.assertEqual(api.encode_watch_session(stand_in, '1-Monday-0')['standInFor'], 'Swing Practice')
            self.assertNotIn('standInFor', api.encode_watch_session(session('a'), '1-Monday-0'),
                             'only a stand-in carries the key: older builds parse what they parsed')

    def test_a_save_that_drops_the_entries_keeps_the_ones_it_still_holds(self):
        entry = {'id': 't9', 'from': TODAY.isoformat(), 'until': None, 'changes': {'days_per_week': 3}}
        stored = {'currentProgram': {'weeks': [week(1, Monday=[session('a', temporary='t9')])],
                                     'temporary_changes': [entry, {**entry, 'id': 'gone'}]}}
        body = {'currentProgram': {'weeks': [week(1, Monday=[session('a', temporary='t9')])]}}
        with mock.patch('src.db.get_user_program', return_value=stored):
            api._keep_temporary_changes('u', body)
        self.assertEqual([c['id'] for c in body['currentProgram']['temporary_changes']], ['t9'])
        fresh = {'currentProgram': {'weeks': [week(1, Monday=[session('b')])]}}
        with mock.patch('src.db.get_user_program', return_value=stored):
            api._keep_temporary_changes('u', fresh)
        self.assertNotIn('temporary_changes', fresh['currentProgram'], 'a new program keeps none')


def write_fixture() -> None:
    """The preview documents the clients' tests decode: a period that changes
    sessions, and one the method cannot run."""
    client = api.app.test_client()
    out = {}
    for name, envelope, body in (
            ('changed', build('crossfit', ALL, 5),
             {'weeks': 2, 'changes': {'equipment': ['kettlebell', 'pull_up_bar', 'open_space']}}),
            ('refused', build('wildman_kettlebell', ['kettlebell', 'open_space'], 4),
             {'days': 7, 'changes': {'equipment': ['open_space']}})):
        with Store(envelope).patched():
            out[name] = client.post('/api/programs/temporary-changes/preview', json=body).get_json()
    with open(FIXTURE, 'w') as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write('\n')
    print(f'wrote {FIXTURE}')


if __name__ == '__main__':
    if '--write' in sys.argv:
        write_fixture()
    else:
        unittest.main()
