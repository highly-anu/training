"""A workout as blocks (src/session_blocks.py): what opens it, what repeats in
rounds or every minute, the rests, what closes it — for an archetype and for
a stored session, derived on read and never stored.

    SUPABASE_URL='' .venv/bin/python test_session_blocks.py
"""
from __future__ import annotations

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import loader, program_history, session_blocks as sb  # noqa: E402


def arch(*slots):
    return {'id': 'a', 'slots': list(slots)}


def slot(role, slot_type='sets_reps', **kw):
    return {'role': role, 'slot_type': slot_type, **kw}


def child(role, parent, **kw):
    return slot(role, 'amrap_movement', parent_slot_role=parent, **kw)


FRAN = arch(slot('fran', 'for_time', rep_scheme=[21, 15, 9], rounds=3, load='95 lb', standard='wod_fran'),
            child('fran_2', 'fran', rep_scheme=[21, 15, 9]))
CINDY = arch(slot('cindy', 'amrap', reps_per_round=5, duration_sec=1200),
             child('cindy_2', 'cindy', reps_per_round=10), child('cindy_3', 'cindy', reps_per_round=15))
# The complex an athlete's own method wrote: eight movements, six rounds,
# a rest between rounds — one block, not eight lines.
COMPLEX = arch(slot('warm_up', 'skill_practice', duration_minutes=5),
               slot('complex', 'rounds_for_time', rounds=6, reps_per_round=5, rest_sec=150, intensity='heavy',
                    load='moderate-heavy bell'),
               child('clean', 'complex', reps_per_round=5), child('swing', 'complex', reps_per_round=5),
               slot('push_up_finisher', sets=2, reps=15, rest_sec=60))


class Grouping(unittest.TestCase):

    def test_a_piece_holds_its_movements(self):
        blocks = sb.for_archetype(FRAN)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]['roles'], ['fran', 'fran_2'])
        self.assertEqual([m['count'] for m in blocks[0]['movements']], ['21-15-9', '21-15-9'])
        self.assertEqual(blocks[0]['standard'], 'wod_fran')

    def test_a_slot_after_a_piece_stands_alone(self):
        blocks = sb.for_archetype(COMPLEX)
        self.assertEqual([b['roles'] for b in blocks],
                         [['warm_up'], ['complex', 'clean', 'swing'], ['push_up_finisher']])

    def test_every_slot_is_in_one_block(self):
        for a in (FRAN, CINDY, COMPLEX):
            roles = [r for b in sb.for_archetype(a) for r in b['roles']]
            self.assertEqual(roles, [s['role'] for s in a['slots']])

    def test_a_movement_without_a_parent_follows_a_piece(self):
        a = arch(slot('p', 'amrap', duration_sec=600), slot('m', 'amrap_movement', reps_per_round=5),
                 slot('s', sets=3, reps=5), slot('lone', 'amrap_movement', reps_per_round=5))
        self.assertEqual([b['roles'] for b in sb.for_archetype(a)], [['p', 'm'], ['s'], ['lone']])


class Words(unittest.TestCase):

    def headline(self, *slots):
        return sb.for_archetype(arch(*slots))[0]['headline']

    def test_headlines(self):
        self.assertEqual(sb.for_archetype(FRAN)[0]['headline'], '21-15-9 for time')
        self.assertEqual(sb.for_archetype(CINDY)[0]['headline'], '20 min AMRAP')
        self.assertEqual(sb.for_archetype(COMPLEX)[1]['headline'], '6 rounds')
        self.assertEqual(self.headline(slot('h', 'for_time', rounds=1, reps_per_round=100)), '100 for time')
        self.assertEqual(self.headline(slot('h', 'for_time', distance_m=500)), '500 m for time')
        self.assertEqual(self.headline(slot('h', 'for_time', rounds=1, reps_per_round=100),
                                       child('c', 'h', reps_per_round=100)), 'For time')
        self.assertEqual(self.headline(slot('h', 'rounds_for_time', rounds=3, duration_sec=720)),
                         '3 rounds for time')
        self.assertEqual(self.headline(slot('e', 'emom', rounds=20, reps_per_round=5)), 'Every minute × 20')
        self.assertEqual(self.headline(slot('e', 'emom', duration_sec=960)), 'Every minute × 16')
        self.assertEqual(self.headline(slot('t', 'amrap', sets=8, work_sec=20, rest_sec=10)),
                         '8 × 20 s on / 10 s off')
        self.assertEqual(self.headline(slot('s', sets=3, reps=5)), '3 × 5')
        self.assertEqual(self.headline(slot('s', sets=3, reps='max')), '3 × max')
        self.assertEqual(self.headline(slot('s', sets=3, reps='8 each side')), '3 × 8 each side')
        self.assertEqual(self.headline(slot('z', 'time_domain', duration_minutes=40)), '40 min')
        self.assertEqual(self.headline(slot('d', 'distance', distance_m=5000)), '5 km')
        self.assertEqual(self.headline(slot('d', 'distance', distance_m=400, sets=4)), '4 × 400 m')
        self.assertEqual(self.headline(slot('h', 'static_hold', sets=3, hold_seconds=30)), '3 × 30 s hold')
        self.assertEqual(self.headline(slot('p', 'skill_practice', sets=3, duration_sec=300)), '3 × 5 min')

    def test_a_movement_never_reads_as_many_as_possible(self):
        for a in (FRAN, CINDY, COMPLEX):
            for b in sb.for_archetype(a):
                for text in [b['headline']] + [m['count'] or '' for m in b['movements']]:
                    self.assertNotIn('as many', text)
                    self.assertNotIn('1 rounds', text)

    def test_the_lead_is_a_movement_with_its_own_count(self):
        counts = [m['count'] for m in sb.for_archetype(CINDY)[0]['movements']]
        self.assertEqual(counts, ['5', '10', '15'])

    def test_rest(self):
        self.assertEqual(sb.for_archetype(COMPLEX)[1]['rest'],
                         {'seconds': 150, 'between': 'rounds', 'text': '2 min 30 s rest between rounds'})
        self.assertEqual(sb.for_archetype(COMPLEX)[2]['rest']['between'], 'sets')
        after = sb.for_archetype(arch(slot('z', 'time_domain', duration_minutes=10, rest_sec=120)))[0]['rest']
        self.assertEqual((after['between'], after['text']), ('after', '2 min rest'))
        # An interval's rest is in its headline, said once.
        self.assertIsNone(sb.for_archetype(arch(slot('t', 'amrap', sets=8, work_sec=20, rest_sec=10)))[0]['rest'])

    def test_the_loop_in_words(self):
        self.assertEqual(sb.for_archetype(COMPLEX)[1]['again'], '6 rounds in all')
        self.assertEqual(sb.for_archetype(CINDY)[0]['again'], 'Again, until the time is up')
        self.assertEqual(sb.for_archetype(arch(slot('e', 'emom', rounds=20)))[0]['again'], 'Start again every minute')
        self.assertIsNone(sb.for_archetype(arch(slot('s', sets=3, reps=5)))[0]['again'])
        # A scheme says its rounds already.
        self.assertIsNone(sb.for_archetype(FRAN)[0]['again'])
        self.assertEqual(sb.for_archetype(COMPLEX)[0]['stageLabel'], 'Start')

    def test_a_cap(self):
        b = sb.for_archetype(arch(slot('h', 'rounds_for_time', rounds=3, duration_sec=720)))[0]
        self.assertEqual((b['repeat']['capMin'], b['cap']), (12, '12 min cap'))


class Shapes(unittest.TestCase):

    def shape(self, *slots):
        return sb.for_archetype(arch(*slots))[0]['shape']

    def test_ladder_and_pyramid(self):
        self.assertEqual(self.shape(slot('l', sets=4, reps='1-2-3-4-5 each side')), 'ladder')
        ladder = sb.for_archetype(arch(slot('l', sets=4, reps='1-2-3-4-5 each side')))[0]
        self.assertEqual(ladder['headline'], '4 × 1-2-3-4-5 each side')
        self.assertEqual(ladder['repeat'], {'sets': 4, 'scheme': [1, 2, 3, 4, 5]})
        self.assertEqual(self.shape(slot('p', 'rounds_for_time', rounds=5, rest_sec=90, rep_scheme=[3, 4, 5, 4, 3])),
                         'pyramid')
        # A falling scheme is neither, and a raced piece keeps its own shape.
        self.assertEqual(sb.for_archetype(FRAN)[0]['shape'], 'for_time')
        self.assertEqual(self.shape(slot('s', sets=3, rep_scheme=[10, 8, 6])), 'sets')

    def test_rounds_with_a_rest_are_not_raced(self):
        self.assertEqual(sb.for_archetype(COMPLEX)[1]['shape'], 'rounds')
        self.assertEqual(self.shape(slot('h', 'rounds_for_time', rounds=3)), 'for_time')

    def test_rounds_with_no_rest_written_as_none_are_still_rounds(self):
        # "Rounds" in the session builder always writes its rest, zero included.
        b = sb.for_archetype(arch(slot('b1', 'rounds_for_time', rounds=20, reps_per_round=5, rest_sec=0)))[0]
        self.assertEqual((b['shape'], b['headline'], b['rest']), ('rounds', '20 rounds', None))
        raced = sb.for_archetype(arch(slot('b1', 'rounds_for_time', rounds=20, reps_per_round=5)))[0]
        self.assertEqual(raced['headline'], '20 rounds for time')

    def test_a_role_that_only_counts_names_nothing(self):
        self.assertEqual(sb.for_archetype(arch(slot('b1', 'amrap', duration_sec=600)))[0]['title'], '')
        self.assertEqual(sb.for_archetype(arch(slot('u1_ms_x__b12_2', sets=3, reps=5)))[0]['title'], '')
        self.assertEqual(sb.for_archetype(arch(slot('bench', sets=3, reps=5)))[0]['title'], 'Bench')

    def test_the_rest(self):
        self.assertEqual(self.shape(slot('e', 'emom', duration_sec=600)), 'emom')
        self.assertEqual(self.shape(slot('t', 'time_domain', sets=6, duration_sec=30, rest_sec=30)), 'interval')
        self.assertEqual(self.shape(slot('n', 'skill_practice', skip_exercise=True)), 'note')
        self.assertEqual(self.shape(slot('h', 'static_hold', sets=3, hold_seconds=30)), 'hold')


class Stages(unittest.TestCase):

    def test_by_role(self):
        for role, stage in [('warm_up', 'prep'), ('warmup', 'prep'), ('prep', 'prep'), ('joint_mobility', 'prep'),
                            ('cool_down', 'cooldown'), ('cooldown', 'cooldown'), ('cool_down_squat', 'cooldown'),
                            ('recovery', 'cooldown'), ('push_up_finisher', 'finisher'), ('primary_squat', 'main'),
                            ('prepare_to_die', 'main')]:
            self.assertEqual(sb.stage_of(role), stage, role)

    def test_a_written_stage_wins(self):
        self.assertEqual(sb.stage_of('swings', 'finisher'), 'finisher')
        self.assertEqual(sb.stage_of('warm_up', 'main'), 'main')
        self.assertEqual(sb.stage_of('swings', 'nonsense'), 'main')
        b = sb.for_archetype(arch(slot('swings', sets=3, reps=20, stage='finisher')))[0]
        self.assertEqual(b['stage'], 'finisher')

    def test_a_composed_day(self):
        self.assertEqual(sb.stage_of('warm_up__w1__jog'), 'prep')
        self.assertEqual(sb.stage_of('cool_down__c1__couch'), 'cooldown')
        self.assertEqual(sb.stage_of('p1__main'), 'main')

    def test_a_session_stages_its_steps_once_for_every_reader(self):
        # A slot that says its stage, a composed day's prefixes, and a
        # contract's step by its block's own role.
        session = {'archetype': {'slots': [{'role': 'squats', 'stage': 'prep'}]},
                   'modules': [{'id': 'swing'}, {'id': 'pentathlon_events'}],
                   'exercises': [{'slot_role': r} for r in (
                       'squats', 'main', 'cool_down__c1__couch', 'swing_prep', 'swing_recovery',
                       'pentathlon_events_clean_recovery', 'pentathlon_events_recovery')]}
        self.assertEqual(sb.step_stages(session), {
            'squats': 'prep', 'main': 'main', 'cool_down__c1__couch': 'cooldown', 'swing_prep': 'prep',
            'swing_recovery': 'cooldown', 'pentathlon_events_clean_recovery': 'main',
            'pentathlon_events_recovery': 'cooldown'})
        blocks = sb.for_session({**session, 'exercises': [
            {'slot_role': 'swing_recovery', 'slot_type': 'skill_practice', 'load': {'duration_minutes': 2},
             'exercise': {'id': 'halo', 'name': 'Halo'}}]})
        self.assertEqual(blocks[0]['stage'], 'cooldown')
        self.assertEqual(sb.step_name('warm_up__w1__easy_flow'), 'Easy Flow')
        self.assertEqual(sb.step_name('positional_sparring'), 'Positional Sparring')
        self.assertEqual(sb.stage_of('p2__cool_down'), 'cooldown')
        self.assertEqual(sb.stage_of('p2__fran'), 'main')

    def test_the_example(self):
        self.assertEqual([b['stage'] for b in sb.for_archetype(COMPLEX)], ['prep', 'main', 'finisher'])

    def test_every_stage_has_a_label(self):
        for stage in sb.stages():
            self.assertTrue(sb.stage_label(stage))


class Movements(unittest.TestCase):

    def test_a_listed_slot_names_its_movement(self):
        pools = {'fran': {'exercises': [{'id': 'thruster', 'name': 'Thruster'}], 'listed': True},
                 'fran_2': {'exercises': [{'id': f'e{i}', 'name': f'E{i}'} for i in range(9)], 'listed': False}}
        first, second = sb.for_archetype(FRAN, pools)[0]['movements']
        self.assertEqual(first['name'], 'Thruster')
        # A filter has no movement of its own: its role, and what may fill it.
        self.assertEqual((second['name'], len(second['exercises']), second['more']), ('Fran 2', 6, 3))

    def test_a_group_is_carried(self):
        g = {'id': 'a', 'kind': 'superset'}
        blocks = sb.for_archetype(arch(slot('squat', sets=4, reps=6, group=g), slot('row', sets=4, reps=8, group=g)))
        self.assertEqual([b['group'] for b in blocks], [g, g])


def assignment(role, slot_type, load, name=None, **kw):
    return {'slot_role': role, 'slot_type': slot_type, 'load': load,
            'exercise': {'id': role, 'name': name or role.title()}, **kw}


class Sessions(unittest.TestCase):

    SESSION = {'archetype': {'id': 'cf_fran', 'slots': [{'role': 'swings', 'stage': 'finisher'}]}, 'exercises': [
        assignment('warm_up__w1__jog', 'time_domain', {'duration_minutes': 10}, 'Easy jog'),
        assignment('fran', 'for_time', {'target_rounds': 3, 'format': 'FOR TIME', 'rep_scheme': [21, 15, 9]},
                   'Thruster', load_note='43 kg'),
        assignment('fran_2', 'amrap_movement', {'rep_scheme': [21, 15, 9]}, 'Pull-up', parent_slot_role='fran'),
        assignment('squat', 'sets_reps', {'sets': 3, 'reps': 5, 'weight_kg': 100}, 'Back squat', rest_sec=180),
        assignment('swings', 'sets_reps', {'sets': 3, 'reps': 20}, 'Swing'),
    ]}

    def test_a_session_reads_as_its_archetype_does(self):
        blocks = sb.for_session(self.SESSION)
        self.assertEqual([b['stage'] for b in blocks], ['prep', 'main', 'main', 'finisher'])
        self.assertEqual([b['headline'] for b in blocks], ['10 min', '21-15-9 for time', '3 × 5', '3 × 20'])
        self.assertEqual([m['name'] for m in blocks[1]['movements']], ['Thruster', 'Pull-up'])
        self.assertEqual(blocks[1]['load'], '43 kg')
        self.assertEqual(blocks[2]['rest']['text'], '3 min rest between sets')
        self.assertEqual(blocks[0]['title'], 'Jog')

    def test_rested_rounds_stay_rounds_in_a_program(self):
        # The slot does not survive storage: the load carries the round's rest
        # (progression._as_written), and a zero is still a rest written.
        from src.progression import calculate_load
        for rest, text in ((60, '1 min rest between rounds'), (0, None)):
            written = slot('b1', 'rounds_for_time', rounds=20, reps_per_round=5, rest_sec=rest)
            load = calculate_load({'id': 'swing'}, written, 'as_written', 1, 'build', 'intermediate', False)
            self.assertNotIn('format', load)
            b = sb.for_session({'exercises': [assignment('b1', 'rounds_for_time', load, 'Swing')]})[0]
            self.assertEqual((b['shape'], b['headline'], (b['rest'] or {}).get('text')), ('rounds', '20 rounds', text))
        raced = calculate_load({'id': 'swing'}, slot('b1', 'rounds_for_time', rounds=5, reps_per_round=5),
                               'as_written', 1, 'build', 'intermediate', False)
        self.assertEqual(raced['format'], 'FOR TIME')

    def test_a_generated_amrap_shows_no_forecast_of_rounds(self):
        s = {'exercises': [assignment('a', 'amrap', {'time_minutes': 12, 'target_rounds': 5, 'format': 'AMRAP'})]}
        self.assertEqual(sb.for_session(s)[0]['headline'], '12 min AMRAP')

    def test_an_interval(self):
        s = {'exercises': [assignment('i', 'emom', {'target_rounds': 10, 'work_sec': 30, 'rest_sec': 30,
                                                    'time_minutes': 10, 'format': 'EMOM'})]}
        b = sb.for_session(s)[0]
        self.assertEqual((b['headline'], b['rest']), ('Every minute × 10', None))

    def test_max_reps_and_a_rest_after_in_a_program(self):
        from src.progression import calculate_load
        written = slot('b1', 'amrap', duration_sec=60, max_reps=True, rest_after_sec=90)
        load = calculate_load({'id': 'wall_ball'}, written, 'as_written', 1, 'build', 'intermediate', False)
        b = sb.for_session({'exercises': [assignment('b1', 'amrap', load, 'Wall ball')]})[0]
        self.assertEqual((b['headline'], b['again'], b['restAfter']),
                         ('Max reps in 1 min', None, {'seconds': 90, 'text': 'Then 1 min 30 s rest'}))
        self.assertEqual(sb.for_archetype(arch(written))[0]['headline'], 'Max reps in 1 min')

    def test_rounds_of_blocks(self):
        rounds = {'id': 'r', 'rounds': 3, 'rest_sec': 60, 'rest_after_sec': 120}
        blocks = sb.for_archetype(arch(slot('a', 'amrap', duration_sec=60, max_reps=True, repeat=rounds),
                                       slot('b', 'amrap', duration_sec=60, max_reps=True, repeat=rounds),
                                       slot('c', sets=3, reps=5)))
        self.assertEqual([(b['container'] or {}).get('headline') for b in blocks],
                         ['3 rounds · 1 min rest between'] * 2 + [None])
        self.assertEqual(blocks[0]['container']['restAfter'], {'seconds': 120, 'text': 'Then 2 min rest'})
        raced = sb.for_archetype(arch(slot('d', 'distance', distance_m=1600,
                                           repeat={'id': 'm', 'rounds': 1, 'for_time': True, 'time_cap_sec': 3600})))
        self.assertEqual(raced[0]['container']['headline'], 'For time · 1 h cap')
        # In a program the load carries it.
        from src.progression import calculate_load
        load = calculate_load({'id': 'wall_ball'}, slot('a', 'amrap', duration_sec=60, max_reps=True, repeat=rounds),
                              'as_written', 1, 'build', 'intermediate', False)
        b = sb.for_session({'exercises': [assignment('a', 'amrap', load, 'Wall ball')]})[0]
        self.assertEqual(b['container']['rounds'], 3)

    def test_derived_on_read_never_stored(self):
        weeks = [{'week_number': 1, 'schedule': {'Monday': [dict(self.SESSION)], 'Tuesday': []}}]
        served = sb.with_blocks(weeks)
        self.assertTrue(served[0]['schedule']['Monday'][0]['blocks'])
        self.assertNotIn('blocks', weeks[0]['schedule']['Monday'][0])
        stripped = sb.strip({'weeks': served})
        self.assertNotIn('blocks', stripped['weeks'][0]['schedule']['Monday'][0])
        plain = {'weeks': weeks}
        self.assertIs(sb.strip(plain), plain)
        a = {'currentProgram': {'weeks': served}}
        b = {'currentProgram': {'weeks': weeks}}
        self.assertEqual(program_history.content_hash(a), program_history.content_hash(b))


class RealData(unittest.TestCase):

    def test_every_shipped_archetype(self):
        seen = set()
        for a in loader.load_all_archetypes():
            slots = [s for s in a.get('slots') or [] if s.get('role')]
            blocks = sb.for_archetype(a)
            self.assertEqual([r for b in blocks for r in b['roles']], [s['role'] for s in slots], a['id'])
            for b in blocks:
                seen.add(b['shape'])
                self.assertIn(b['stage'], sb.stages(), a['id'])
                for m in b['movements']:
                    self.assertNotIn('as many', m['count'] or '', a['id'])
        self.assertTrue({'sets', 'for_time', 'amrap', 'emom', 'timed', 'distance', 'hold'} <= seen, seen)

    def test_a_child_always_sits_in_its_parents_block(self):
        for a in loader.load_all_archetypes():
            by_role = {r: b for b in sb.for_archetype(a) for r in b['roles']}
            for s in a.get('slots') or []:
                if s.get('parent_slot_role'):
                    self.assertEqual(by_role[s['role']]['id'], s['parent_slot_role'], a['id'])


# ─── The web's fixture ───────────────────────────────────────────────────────
# frontend/src/mocks/fixtures/blocks.json: the blocks the web's components are
# tested on, written here so they are the server's (`--write` re-records).

FIXTURE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'frontend', 'src', 'mocks', 'fixtures', 'blocks.json')


def _pool(*names, listed=True):
    return {'exercises': [{'id': n.lower().replace(' ', '_'), 'name': n} for n in names], 'listed': listed}


def fixture() -> dict:
    complex_ = arch(
        slot('warm_up', 'skill_practice', duration_minutes=5, notes='Halos, prying goblet squats, light swings.'),
        slot('complex', 'rounds_for_time', rounds=6, reps_per_round=5, rest_sec=150, intensity='heavy',
             load='Moderate-heavy bell, about your 8-rep press bell',
             notes='One hand, without putting the bell down. Change hands every round.'),
        child('clean', 'complex', reps_per_round=5), child('swing', 'complex', reps_per_round=5),
        child('push_up', 'complex', reps_per_round=5, notes='Hands on the bell handle or the floor.'),
        slot('swing_finisher', sets=3, reps=20, rest_sec=45, intensity='high'))
    pools = {'warm_up': _pool('Halo', 'Prying goblet squat', listed=False),
             'complex': _pool('Kettlebell bent-over row'), 'clean': _pool('Kettlebell clean'),
             'swing': _pool('Kettlebell one-arm swing'), 'push_up': _pool('Push-up', 'Knee push-up'),
             'swing_finisher': _pool('Kettlebell swing')}
    alternate = {'id': 'a', 'kind': 'alternate'}
    ladders = arch(slot('ladders', sets=4, reps='1-2-3-4-5 each side', rest_sec=120, intensity='heavy', load='Heavy bell'),
                   slot('front_squat', sets=3, reps='6 each side', rest_sec=60, group=alternate),
                   slot('row', sets=3, reps='8 each side', rest_sec=60, group=alternate))
    pyramid = arch(slot('pyramid', 'rounds_for_time', rounds=5, rep_scheme=[3, 4, 5, 4, 3], rest_sec=90),
                   child('swing', 'pyramid', rep_scheme=[10, 15, 20, 15, 10]))
    emom = arch(slot('emom', 'emom', rounds=20, reps_per_round=5), slot('row', sets=3, reps='10 each side', rest_sec=45))
    fran = arch(slot('fran', 'for_time', rep_scheme=[21, 15, 9], rounds=3, load='43 kg'),
                child('fran_2', 'fran', rep_scheme=[21, 15, 9]))
    rounds = {'id': 'fgb', 'rounds': 3, 'rest_sec': 60, 'rest_after_sec': 120}
    fgb = arch(slot('wall_ball', 'amrap', duration_sec=60, max_reps=True, repeat=rounds),
               slot('box_jump', 'amrap', duration_sec=60, max_reps=True, repeat=rounds),
               slot('front_squat', sets=1, reps=10, group={'id': 'p', 'kind': 'superset'}, repeat=rounds),
               slot('row', sets=1, reps=10, rest_sec=30, group={'id': 'p', 'kind': 'superset'}, repeat=rounds),
               slot('walk', 'time_domain', duration_minutes=5, stage='cooldown'))
    stations = arch(slot('wall_ball', 'amrap', duration_sec=60, max_reps=True, rest_after_sec=60),
                    slot('row_station', 'amrap', duration_sec=60, max_reps=True))
    return {'complex': sb.for_archetype(complex_, pools), 'ladders': sb.for_archetype(ladders),
            'pyramid': sb.for_archetype(pyramid), 'emom': sb.for_archetype(emom),
            'fran': sb.for_archetype(fran, {'fran': _pool('Thruster'), 'fran_2': _pool('Pull-up')}),
            'stations': sb.for_archetype(stations, {'wall_ball': _pool('Wall ball'), 'row_station': _pool('Row')}),
            'rounds': sb.for_archetype(fgb, {'wall_ball': _pool('Wall ball'), 'box_jump': _pool('Box jump'),
                                             'front_squat': _pool('Front squat'), 'row': _pool('Ring row'),
                                             'walk': _pool('Walk')})}


class WebFixture(unittest.TestCase):

    def test_the_webs_fixture_is_the_servers(self):
        with open(FIXTURE_PATH, encoding='utf-8') as f:
            self.assertEqual(json.load(f), fixture(), 'run test_session_blocks.py --write')


if __name__ == '__main__':
    if '--write' in sys.argv:
        with open(FIXTURE_PATH, 'w', encoding='utf-8') as f:
            json.dump(fixture(), f, indent=1, ensure_ascii=False)
            f.write('\n')
        print(f'wrote {FIXTURE_PATH}')
        sys.exit(0)
    unittest.main(verbosity=1)
