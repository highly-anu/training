"""Sessions composed by hand (src/manual_builder.py) and their routes.

A session is blocks of existing exercises; it is written as an archetype the
engine already runs, read back as the session it was, and every session of an
athlete is one package of theirs that passes the gates.

    SUPABASE_URL='' .venv/bin/python test_manual_builder.py
    SUPABASE_URL='' .venv/bin/python test_manual_builder.py --write   # the web's fixture
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
os.environ.pop('PACKAGE_BUILDER', None)
os.environ['TRAINING_USER_PACKAGES_DIR'] = tempfile.mkdtemp(prefix='manual-sessions-')

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
FIXTURE = os.path.join(ROOT, 'frontend', 'src', 'mocks', 'fixtures', 'manual-sessions.json')
TRACK_FIXTURE = os.path.join(ROOT, 'frontend', 'src', 'mocks', 'fixtures', 'manual-tracks.json')

from src import loader, manual_builder as mb, package_store  # noqa: E402

FAILURES: list[str] = []


def check(label, ok, detail=None):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}" + ('' if ok or detail is None else f'\n       {str(detail)[:600]}'))
    if not ok:
        FAILURES.append(label)


CAT = mb.catalog()


def db_module():
    from src import db
    return db
EX = CAT['exercises']
ROW = next(i for i, e in sorted(EX.items()) if 'row' in i and 'aerobic_base' in (e.get('modality') or []))
HOLD = next(i for i, e in sorted(EX.items()) if 'plank' in i)
RUN = next(i for i, e in sorted(EX.items()) if 'run' in i and 'aerobic_base' in (e.get('modality') or []))

SESSION = {'name': 'Squat day', 'modality': 'max_strength', 'notes': 'Belt on for the top sets.', 'blocks': [
    {'kind': 'practice', 'stage': 'prep', 'minutes': 5, 'movements': [{'exercise_id': 'squat_air'}]},
    {'kind': 'sets', 'stage': 'main', 'intensity': 'heavy', 'movements': [
        {'exercise_id': 'back_squat', 'sets': 3, 'reps': 5, 'start_kg': 80, 'rest_sec': 180,
         'progress': {'add_kg': 2.5}, 'note': 'Below parallel.'}]},
    {'kind': 'superset', 'stage': 'main', 'rounds': 3, 'rest_sec': 90, 'movements': [
        {'exercise_id': 'pull_up', 'reps': 'max'},
        {'exercise_id': 'push_up', 'reps': 12, 'progress': {'add_reps': 1, 'top_reps': 15}}]},
    {'kind': 'amrap', 'stage': 'finisher', 'minutes': 20, 'movements': [
        {'exercise_id': 'pull_up', 'reps': 5}, {'exercise_id': 'push_up', 'reps': 10},
        {'exercise_id': 'squat_air', 'reps': 15}]},
    {'kind': 'timed', 'stage': 'cooldown', 'minutes': 30, 'intensity': 'zone2', 'movements': [{'exercise_id': ROW}]},
]}

EVERY_KIND = {'name': 'Everything', 'modality': 'mixed_modal_conditioning', 'blocks': [
    {'kind': 'sets', 'movements': [{'exercise_id': 'back_squat', 'sets': 5, 'reps': '5-3-1', 'load_text': 'work up'}]},
    {'kind': 'alternate', 'rounds': 4, 'movements': [{'exercise_id': 'pull_up', 'reps': 5},
                                                    {'exercise_id': 'push_up', 'reps': 10}]},
    {'kind': 'rounds', 'rounds': 3, 'rest_sec': 60, 'note': 'Smooth.', 'progress': {'add_rounds': 1}, 'movements': [
        {'exercise_id': 'push_up', 'reps': 10}, {'exercise_id': RUN, 'distance_m': 200}]},
    {'kind': 'for_time', 'rounds': 3, 'cap_min': 10, 'movements': [
        {'exercise_id': 'squat_air', 'rep_scheme': [21, 15, 9], 'start_kg': 43},
        {'exercise_id': 'pull_up', 'rep_scheme': '21-15-9'}]},
    {'kind': 'emom', 'minutes': 10, 'movements': [{'exercise_id': 'push_up', 'reps': 8}]},
    {'kind': 'interval', 'rounds': 8, 'work_sec': 20, 'rest_sec': 60, 'rest_until_hr_pct': 70, 'intensity': 'zone4',
     'movements': [{'exercise_id': ROW, 'seconds': 20}]},
    {'kind': 'distance', 'rest_sec': 90, 'intensity': 'zone3', 'movements': [
        {'exercise_id': RUN, 'distance_m': 400, 'sets': 4, 'progress': {'add_m': 100}}]},
    {'kind': 'hold', 'rest_sec': 30, 'stage': 'finisher', 'movements': [
        {'exercise_id': HOLD, 'sets': 3, 'hold_sec': 30, 'start_kg': 10, 'progress': {'add_sec': 5}}]},
    {'kind': 'max_reps', 'minutes': 1, 'rest_after_sec': 60, 'movements': [{'exercise_id': 'push_up'}]},
    {'kind': 'emom', 'minutes': 6, 'movements': [{'exercise_id': 'squat_air'}]},
    {'kind': 'interval', 'rounds': 5, 'work_sec': 120, 'rest_sec': 0, 'movements': [
        {'exercise_id': 'push_up', 'reps': 10}, {'exercise_id': RUN, 'distance_m': 200}]},
]}

# Rounds of blocks: Fight Gone Bad's three rounds of one-minute stations, a
# minute's rest between; Murph's run, rounds and run, for time.
FGB = {'name': 'Fight Gone Bad', 'modality': 'mixed_modal_conditioning', 'blocks': [
    {'kind': 'repeat', 'rounds': 3, 'rest_sec': 60, 'note': 'Count every rep.', 'blocks': [
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'wall_ball', 'start_kg': 9}]},
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'box_jump'}]},
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': 'push_press', 'start_kg': 35}]},
        {'kind': 'max_reps', 'minutes': 1, 'movements': [{'exercise_id': ROW}]},
    ]},
]}
MURPH = {'name': 'Murph', 'modality': 'mixed_modal_conditioning', 'blocks': [
    {'kind': 'practice', 'stage': 'prep', 'minutes': 5, 'movements': [{'exercise_id': 'squat_air'}]},
    {'kind': 'repeat', 'rounds': 1, 'for_time': True, 'cap_min': 60, 'rest_after_sec': 300, 'blocks': [
        {'kind': 'distance', 'movements': [{'exercise_id': RUN, 'distance_m': 1600}]},
        {'kind': 'rounds', 'rounds': 20, 'rest_sec': 0, 'movements': [
            {'exercise_id': 'pull_up', 'reps': 5}, {'exercise_id': 'push_up', 'reps': 10},
            {'exercise_id': 'squat_air', 'reps': 15}]},
        {'kind': 'distance', 'movements': [{'exercise_id': RUN, 'distance_m': 1600}]},
    ]},
]}


def test_round_trip():
    print('a session is written as an archetype and read back as itself')
    for session in (SESSION, EVERY_KIND, FGB, MURPH):
        arch, problems = mb.to_archetype(session, 'u1_ms_x', CAT)
        check(f"{session['name']}: reads", arch is not None, problems)
        if arch is None:
            continue
        back = mb.from_archetype(arch)
        again, problems = mb.to_archetype(back, 'u1_ms_x', CAT)
        check(f"{session['name']}: the session read back writes the same archetype", again == arch, problems)
        check(f"{session['name']}: every block keeps its kind and stage",
              [(b['kind'], b['stage']) for b in back['blocks']]
              == [(b['kind'], b.get('stage', 'main')) for b in session['blocks']],
              [(b['kind'], b['stage']) for b in back['blocks']])
    arch, _ = mb.to_archetype(SESSION, 'u1_ms_x', CAT)
    by_role = {s['role']: s for s in arch['slots']}
    check('a piece is its first movement, the others its children',
          by_role['b4']['slot_type'] == 'amrap' and by_role['b4']['duration_sec'] == 1200
          and [by_role[r].get('parent_slot_role') for r in ('b4_2', 'b4_3')] == ['b4', 'b4'], by_role.get('b4'))
    check('a superset is slots sharing a group',
          by_role['b3_1']['group'] == by_role['b3_2']['group'] == {'id': 'b3', 'kind': 'superset'}
          and by_role['b3_1']['sets'] == 3)
    check('every slot names its exercise, first as written, and its stage',
          all(s['exercise_filter'] == {'exercise_ids': s['exercise_filter']['exercise_ids'], 'ordered': True}
              and s['stage'] in mb.STAGES for s in arch['slots']))
    check('the weight and its steps are the slot\'s own',
          by_role['b2']['start_kg'] == 80 and by_role['b2']['progress'] == {'add_kg': 2.5})
    check('equipment, minutes and the as-written mark are derived',
          'barbell' in arch['required_equipment'] and arch['pool_only'] and arch['duration_estimate_minutes'] >= 60, arch)


def test_problems():
    print('what stops a session is said at its block')
    cases = [
        ({**SESSION, 'name': ' '}, 'name', None),
        ({**SESSION, 'modality': 'nope'}, 'modality', None),
        ({**SESSION, 'blocks': []}, None, None),
        ({**SESSION, 'blocks': [{'kind': 'sets', 'movements': [{'exercise_id': 'no_such', 'sets': 3, 'reps': 5}]}]},
         'exercise_id', 0),
        ({**SESSION, 'blocks': [{'kind': 'sets', 'movements': [{'exercise_id': 'back_squat', 'reps': 5}]}]}, 'sets', 0),
        ({**SESSION, 'blocks': [{'kind': 'amrap', 'movements': [{'exercise_id': 'pull_up', 'reps': 5}]}]}, 'minutes', 0),
        ({**SESSION, 'blocks': [SESSION['blocks'][1], {'kind': 'timed', 'movements': [{'exercise_id': ROW}]}]},
         'minutes', 1),
        ({**SESSION, 'blocks': [{'kind': 'superset', 'rounds': 3, 'movements': [{'exercise_id': 'pull_up', 'reps': 5}]}]},
         None, 0),
        ({**SESSION, 'blocks': [{'kind': 'interval', 'rounds': 5, 'work_sec': 20, 'rest_until_hr_pct': 70,
                                 'movements': [{'exercise_id': ROW, 'seconds': 20}]}]}, 'rest_sec', 0),
    ]
    for session, field, block in cases:
        arch, problems = mb.to_archetype(session, 'u1_ms_x', CAT)
        check(f'refused: {field or "structure"} (block {block})',
              arch is None and any(p['field'] == field and p['block'] == block and p['message'] for p in problems),
              problems)


def test_forms():
    print('each kind asks only what it needs: a count left out, a rest between sets, a rest after')
    import api
    from src import outcome_fields, progression, session_blocks, watch_spec
    arch, problems = mb.to_archetype(EVERY_KIND, 'u1_ms_x', CAT)
    check('the session reads', arch is not None, problems)
    by_role = {s['role']: s for s in arch['slots']}
    station = by_role['b9']
    check('a max-reps block is an AMRAP slot of one movement, no count, scored in reps', station.get('max_reps') is True
          and station['slot_type'] == 'amrap'
          and 'reps_per_round' not in station and station['duration_sec'] == 60, station)
    load = progression.calculate_load(EX['push_up'], station, 'as_written', 1, 'build', 'intermediate', False)
    check('its load counts down a minute and says it', load.get('max_reps') is True
          and load.get('duration_minutes') == 1 and load.get('rest_after_sec') == 60, load)
    check('the watches run it as a timed step and ask for its reps',
          watch_spec.step_type('amrap', load) == 'time_domain'
          and outcome_fields.fields_for('amrap', EX['push_up'], load) == ['reps']
          and outcome_fields.fields_for('amrap', EX['push_up'], {}) == ['rounds', 'reps'])
    ea = {'exercise': EX['push_up'], 'slot_type': 'amrap', 'slot_role': 'b9', 'load': load}
    step = api.encode_watch_session({'modality': 'mixed_modal_conditioning', 'archetype': arch, 'exercises': [ea]},
                                    '1-Monday-0', spec_level=1)['exercises'][0]
    check('…in the payload', step.get('maxReps') is True and step.get('logs') == ['reps']
          and step.get('durationMinutes') == 1, step)
    blocks = session_blocks.for_archetype(arch)
    b9 = next(b for b in blocks if b['id'] == 'b9')
    check('its block says max reps and the rest after it', b9['headline'] == 'Max reps in 1 min'
          and b9['again'] is None and b9['restAfter'] == {'seconds': 60, 'text': 'Then 1 min rest'}, b9)
    check('an EMOM movement may leave its count out', 'reps_per_round' not in by_role['b10'], by_role['b10'])
    check('an interval\'s movements may each say a count', by_role['b11'].get('reps_per_round') == 10
          and by_role['b11_2'].get('distance_m') == 200, by_role['b11'])
    alt, _ = mb.to_archetype({**EVERY_KIND, 'blocks': [{**EVERY_KIND['blocks'][1], 'rest_sec': 45}]}, 'u1_ms_x', CAT)
    sup, _ = mb.to_archetype({**SESSION, 'blocks': [SESSION['blocks'][2]]}, 'u1_ms_x', CAT)
    check('alternating sets rest between every set, a superset after the round', [s.get('rest_sec') for s in alt['slots']] == [45, 45]
          and [s.get('rest_sec') for s in sup['slots']] == [None, 90], (alt['slots'], sup['slots']))
    after, _ = mb.to_archetype({**SESSION, 'blocks': [{**SESSION['blocks'][2], 'rest_after_sec': 600}]}, 'u1_ms_x', CAT)
    plain, _ = mb.to_archetype({**SESSION, 'blocks': [SESSION['blocks'][2]]}, 'u1_ms_x', CAT)
    check('a rest after a superset is on its last slot and counted in the minutes',
          after['slots'][-1].get('rest_after_sec') == 600
          and mb.minutes_of(after['slots']) >= mb.minutes_of(plain['slots']) + 10,
          [s.get('rest_after_sec') for s in after['slots']])
    check('…and read back', mb.from_archetype(after)['blocks'][0].get('rest_after_sec') == 600)
    arch, problems = mb.to_archetype({**SESSION, 'blocks': [{'kind': 'amrap', 'minutes': 10, 'movements': [
        {'exercise_id': 'pull_up', 'reps': 5}, {'exercise_id': 'push_up'}]}]}, 'u1_ms_x', CAT)
    check('an AMRAP needs each movement\'s count: they make its round', arch is None and any(
        p['block'] == 0 and p['movement'] == 1 and p['field'] == 'reps' for p in problems), problems)
    arch, problems = mb.to_archetype({**SESSION, 'blocks': [{'kind': 'amrap', 'minutes': 10, 'movements': [
        {'exercise_id': 'push_up'}]}]}, 'u1_ms_x', CAT)
    check('…one movement too (max reps is a block of its own)', arch is None and any(
        p['block'] == 0 and p['movement'] == 0 and p['field'] == 'reps' for p in problems), problems)
    back = mb.from_archetype(mb.to_archetype(EVERY_KIND, 'u1_ms_x', CAT)[0])['blocks']
    check('a max-reps block reads back as one', any(b['kind'] == 'max_reps' and b['minutes'] == 1
                                                     and 'reps' not in b['movements'][0] for b in back), back)


def test_repeat():
    print('rounds of blocks: written on every slot inside, read back, refused where they cannot be')
    from src import repeats, session_blocks
    arch, problems = mb.to_archetype(FGB, 'u1_ms_fgb', CAT)
    check('Fight Gone Bad reads', arch is not None, problems)
    if arch is None:
        return
    roles = [s['role'] for s in arch['slots']]
    check('each block inside is named by the rounds and its place', roles == ['b1x1', 'b1x2', 'b1x3', 'b1x4'], roles)
    check('every slot carries the same rounds', all(s['repeat'] == {
        'id': 'b1', 'rounds': 3, 'rest_sec': 60, 'notes': 'Count every rep.'} for s in arch['slots']),
        arch['slots'][0].get('repeat'))
    check('…each a station of max reps', all(s.get('max_reps') for s in arch['slots']))
    check('the minutes are its rounds and the rests between', arch['duration_estimate_minutes'] == 15,
          arch['duration_estimate_minutes'])
    blocks = session_blocks.for_archetype(arch)
    check('its blocks say the rounds around them', [b['container']['headline'] for b in blocks]
          == ['3 rounds · 1 min rest between'] * 4 and blocks[0]['title'] == '', blocks[0].get('container'))
    back = mb.from_archetype(arch)['blocks']
    check('read back as one block of four', len(back) == 1 and back[0]['kind'] == 'repeat'
          and [b['kind'] for b in back[0]['blocks']] == ['max_reps'] * 4 and back[0]['note'] == 'Count every rep.', back)

    murph, problems = mb.to_archetype(MURPH, 'u1_ms_murph', CAT)
    check('Murph reads: one round for time, a cap and a rest after', murph is not None and murph['slots'][1]['repeat']
          == {'id': 'b2', 'rounds': 1, 'for_time': True, 'time_cap_sec': 3600, 'rest_after_sec': 300}, problems)
    check('…its warm-up outside the rounds', murph and 'repeat' not in murph['slots'][0])
    check('…a cap is its time', murph and murph['duration_estimate_minutes'] == 70, murph and murph['duration_estimate_minutes'])

    steps = repeats.unroll([{'slotRole': s['role'], 'name': s['role'], '_repeat': s['repeat']} for s in arch['slots']])
    check('the watches get a step a station a round', len(steps) == 12 and [s['round'] for s in steps]
          == [1] * 4 + [2] * 4 + [3] * 4 and steps[5]['focus'] == 'Round 2 of 3', [s.get('focus') for s in steps])
    check('…the rest between rounds after each round but the last',
          [s.get('restAfterSec') for s in steps] == [None, None, None, 60] * 2 + [None] * 4)
    check('…and nothing of the rounds left on a step', not any('_repeat' in s for s in steps))

    def refused(session, block, inner, field=None):
        got, problems = mb.to_archetype(session, 'u1_ms_x', CAT)
        return got is None and any(p['block'] == block and p['inner'] == inner and (field is None or p['field'] == field)
                                   for p in problems), problems
    nested = {**FGB, 'blocks': [{**FGB['blocks'][0], 'blocks': [FGB['blocks'][0]]}]}
    check('no rounds inside rounds', *refused(nested, 0, 0, 'kind'))
    check('rounds need a block inside', *refused({**FGB, 'blocks': [{'kind': 'repeat', 'rounds': 3, 'blocks': []}]}, 0, None))
    check('…and their rounds', *refused({**FGB, 'blocks': [{**FGB['blocks'][0], 'rounds': None}]}, 0, None, 'rounds'))
    check('a problem inside says the block inside', *refused({**FGB, 'blocks': [{**FGB['blocks'][0], 'blocks': [
        FGB['blocks'][0]['blocks'][0], {'kind': 'amrap', 'movements': [{'exercise_id': 'box_jump'}]}]}]}, 0, 1, 'minutes'))
    check('at most forty steps on a watch', *refused({**FGB, 'blocks': [{**FGB['blocks'][0], 'rounds': 11}]}, 0, None, 'rounds'))


def test_package():
    print('every session of an athlete is one package that passes the gates')
    user = 'user-ann'
    prefix = package_store.owner_prefix(user)
    archetypes = []
    for session in (SESSION, EVERY_KIND, {**SESSION, 'name': 'Squat day'}, {**EVERY_KIND, 'name': 'Fourth'}):
        aid = mb.new_session_id(prefix, session['name'], [a['id'] for a in archetypes])
        arch, problems = mb.to_archetype(session, aid, CAT)
        assert arch, problems
        archetypes.append(arch)
    check('ids carry the owner\'s prefix and never collide',
          [a['id'][len(prefix):] for a in archetypes] == ['ms_squat_day', 'ms_everything', 'ms_squat_day_2', 'ms_fourth'],
          [a['id'] for a in archetypes])
    files = mb.compose(archetypes, prefix, CAT)
    result = package_store.install(user, files)
    check('it installs through every gate', result.get('installed') and result['ran'][-1] == 'provenance',
          {'problems': result.get('problems', [])[:4], 'skipped': result.get('skipped')})
    check('with no warning about its own sessions', not result.get('warnings'), result.get('warnings'))
    stored = package_store.get_package(user, mb.package_id(prefix))
    check('and reads back in the order composed', mb.stored_archetypes(stored['files']) == archetypes)
    with loader.overlay(package_store.overlay_for(user)):
        d = mb.described(archetypes[0])
        check('the server words the first weeks of what moves',
              d['forecast'][0] == {'role': 'b2', 'exercise': EX['back_squat']['name'],
                                   'weeks': ['3 × 5 @ 80 kg', '3 × 5 @ 82.5 kg', '3 × 5 @ 85 kg', '3 × 5 @ 87.5 kg']},
              d['forecast'])
        check('and derives the blocks every client draws',
              [b['shape'] for b in d['preview']] == ['practice', 'sets', 'sets', 'sets', 'amrap', 'timed']
              and d['preview'][2]['group'] == {'id': 'b3', 'kind': 'superset'}
              and [b['stage'] for b in d['preview']] == ['prep', 'main', 'main', 'main', 'finisher', 'cooldown'],
              [(b['shape'], b['stage']) for b in d['preview']])
    package_store.remove(user, mb.package_id(prefix))
    short, _ = mb.to_archetype({'name': 'Ten minutes', 'modality': 'max_strength', 'blocks': [SESSION['blocks'][1]]},
                               mb.new_session_id(prefix, 'Ten minutes', []), CAT)
    alone = package_store.install(user, mb.compose([short], prefix, CAT))
    check('a short session alone is a package too (the validator wants twenty minutes of room)',
          short['duration_estimate_minutes'] < 20 and alone.get('installed'), alone.get('problems', [])[:2])
    on_a_track, _ = mb.read_track({'name': 'Short', 'phases': [{'name': 'P', 'kind': 'build', 'weeks': 2,
                                   'template': [[{'sessions': [short['id']]}] + [REST] * 6]}]}, 'short', [short], CAT)
    laid = package_store.install(user, mb.compose([short], prefix, CAT, [on_a_track]))
    check('and so is a program of it', laid.get('installed')
          and mb.described_track(on_a_track, [short], prefix, CAT)['startWith']['session_time_minutes'] == 20,
          laid.get('problems', [])[:2])
    package_store.remove(user, mb.package_id(prefix))


REST = {'sessions': []}


def week(**days):
    """A template week: week(mon=[...], wed={...}) → seven days."""
    names = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
    return [({'sessions': days[n]} if isinstance(days.get(n), list) else days.get(n) or REST) for n in names]


def track_of(a: str, b: str) -> dict:
    """Two phases, a lighter week every fourth, one day of two sessions."""
    return {'name': 'Strength block', 'deload_every': 4, 'phases': [
        {'name': 'Build', 'kind': 'build', 'weeks': 4, 'template': [
            week(mon=[a], wed=[b], fri=[a, b]),
            week(mon=[a], thu={'sessions': [b], 'light': True})]},
        {'name': 'Peak', 'kind': 'peak', 'weeks': 2, 'template': [week(tue=[a], sat=[b])]}]}


def test_tracks():
    print('a program laid out by hand is a track of the same package')
    user = 'user-cat'
    prefix = package_store.owner_prefix(user)
    archetypes = []
    for session in (SESSION, {**SESSION, 'name': 'Second', 'blocks': SESSION['blocks'][1:2]}):
        aid = mb.new_session_id(prefix, session['name'], [a['id'] for a in archetypes])
        archetypes.append(mb.to_archetype(session, aid, CAT)[0])
    a, b = (x['id'] for x in archetypes)
    track, problems = mb.read_track(track_of(a, b), mb.new_track_id('Strength block', []), archetypes, CAT)
    check('reads, with ids given', track is not None and track['id'] == 'strength_block'
          and [p['id'] for p in track['phases']] == ['build', 'peak'], problems)
    files = mb.compose(archetypes, prefix, CAT, [track])
    check('the Library track gives way to it', [t['id'] for t in __import__('yaml').safe_load(files['philosophy.yaml'])['tracks']]
          == ['strength_block'])
    check('read back from the files as it was sent', mb.stored_tracks(files, prefix) == [track],
          mb.stored_tracks(files, prefix))
    check('and composed again to the same files', mb.compose(archetypes, prefix, CAT, mb.stored_tracks(files, prefix)) == files)
    result = package_store.install(user, files)
    check('it installs through every gate', result.get('installed'), result.get('problems', [])[:4])

    with loader.overlay(package_store.overlay_for(user)):
        from src.generator import generate
        from src.goals import philosophy_to_goal
        d = mb.described_track(track, archetypes, prefix)
        goal = philosophy_to_goal(mb.package_id(prefix), list(loader.load_all_frameworks().values()), track_id=track['id'])
        constraints = {**d['startWith'], 'training_level': 'intermediate', 'injury_flags': [],
                       'equipment': sorted(CAT['equipment']), 'preferred_days': [2, 4, 6, 7]}
        raw = generate(goal_id=goal['id'], goal_dict=goal, constraints=constraints, num_weeks=6, output_format='dict')
    weeks = raw['weeks']
    days = [sorted(w['schedule']) for w in weeks]
    check('sessions fall on the days they were laid on, whatever the preferred days',
          days == [[1, 3, 5], [1, 4], [1, 3, 5], [1, 4], [2, 6], [2, 6]], days)
    friday = weeks[0]['schedule'][5][0]
    check('a day of two sessions is one session of both', friday['archetype']['name'] == 'Squat day + Second'
          and len(friday.get('pieces') or []) == 2, friday['archetype']['name'])

    def squat(w, day):
        return next(e['load'] for e in weeks[w]['schedule'][day][0]['exercises']
                    if (e.get('exercise') or {}).get('id') == 'back_squat')
    kgs = [squat(0, 1)['weight_kg'], squat(1, 1)['weight_kg'], squat(2, 1)['weight_kg'], squat(3, 1)['weight_kg'],
           squat(4, 2)['weight_kg'], squat(5, 2)['weight_kg']]
    check('the weight steps on through the phases, and the fourth week is lighter',
          kgs == [80, 82.5, 85, 68, 90, 92.5], kgs)
    check('the lighter week is a deload week of light days', weeks[3]['is_deload']
          and all(s.get('light') for day in weeks[3]['schedule'].values() for s in day)
          and not weeks[2]['is_deload'])
    check('the server says the same numbers before anything is generated',
          [(x['week'], x['text'], x['light']) for x in d['forecast'][0]['weeks']][:5]
          == [(1, '3 × 5 @ 80 kg', False), (2, '3 × 5 @ 82.5 kg', False), (3, '3 × 5 @ 85 kg', False),
              (4, '3 × 5 @ 68 kg', True), (5, '3 × 5 @ 90 kg', False)], d['forecast'][0]['weeks'][:5])
    check('and describes each phase', d['totalWeeks'] == 6 and d['phases'][0]['lighterWeeks'] == [4]
          and d['phases'][0]['sessionsPerWeek'] == 2.5 and d['phases'][1]['firstWeek'] == 5
          and d['phases'][0]['weeksDescribed'][0][4]['sessions'][1]['name'] == 'Second'
          and d['startWith']['session_time_minutes'] == d['phases'][0]['weeksDescribed'][0][4]['minutes'], d['phases'][0])

    print('what stops a program is said at its phase, week and day')
    base = track_of(a, b)
    def refused(change, **at):
        t = json.loads(json.dumps(base))
        change(t)
        got, problems = mb.read_track(t, 'x', archetypes, CAT)
        ok = got is None and any(all(p[k] == v for k, v in at.items()) and p['message'] for p in problems)
        check(f'refused at {at}', ok, problems)
    refused(lambda t: t.update(name=''), field='name')
    refused(lambda t: t.update(deload_every=1), field='deload_every')
    refused(lambda t: t.update(phases=[]), phase=None)
    refused(lambda t: t['phases'][0].update(kind='nope'), phase=0, field='kind')
    refused(lambda t: t['phases'][1].update(weeks=0), phase=1, field='weeks')
    refused(lambda t: t['phases'][0]['template'].__setitem__(0, week()), phase=0, week=0)
    refused(lambda t: t['phases'][0]['template'][0].__setitem__(0, {'sessions': ['gone']}), phase=0, week=0, day=0)
    refused(lambda t: t['phases'][0]['template'][0].__setitem__(4, {'sessions': [a, b, a]}), phase=0, week=0, day=4)
    check('a session on a day is named by the programs that place it', mb.tracks_placing([track], a) == ['Strength block']
          and mb.tracks_placing([track], 'other') == [])
    package_store.remove(user, mb.package_id(prefix))


def test_any_session():
    print('a program may lay any existing session on a day')
    user = 'user-dee'
    prefix = package_store.owner_prefix(user)
    own = mb.to_archetype(SESSION, mb.new_session_id(prefix, SESSION['name'], []), CAT)[0]
    library = CAT['archetypes']
    fran = next(i for i in sorted(library) if i.endswith('fran') and library[i].get('_package') == 'crossfit')
    other = next(i for i, a in sorted(library.items()) if a.get('_package') == 'wildman_kettlebell'
                 and a.get('modality') == 'power')
    for label, archetypes, days in (('beside the athlete\'s own', [own], dict(mon=[own['id']], wed=[fran], fri=[other])),
                                    ('with none of the athlete\'s own', [], dict(wed=[fran], fri=[other]))):
        track, problems = mb.read_track({'name': 'Mix', 'phases': [{'name': 'P', 'kind': 'build', 'weeks': 2,
                                         'template': [week(**days)]}]}, 'mix', archetypes, CAT)
        check(f'{label}: it reads', track is not None, problems)
        files = mb.compose(archetypes, prefix, CAT, [track])
        phil = __import__('yaml').safe_load(files['philosophy.yaml'])
        lent = {b['package']: b['kinds'] for b in phil.get('borrows_from') or []}
        check(f'{label}: their packages lend their sessions',
              lent.get('crossfit') == ['archetypes', 'exercises'] and lent.get('wildman_kettlebell') == ['archetypes', 'exercises'], lent)
        check(f'{label}: under their own names', next(b for b in phil['borrows_from'] if b['package'] == 'crossfit').get('label')
              == loader.load_philosophy('crossfit')['name'], phil['borrows_from'])
        check(f'{label}: read back from the files as sent', mb.stored_tracks(files, prefix) == [track])
        result = package_store.install(user, files)
        check(f'{label}: it installs through every gate', result.get('installed'), result.get('problems', [])[:4])
        d = mb.described_track(track, archetypes, prefix, CAT)
        wednesday = d['phases'][0]['weeksDescribed'][0][2]['sessions'][0]
        check(f'{label}: the described day names the session and where it is from',
              wednesday['name'] == library[fran]['name'] and wednesday['from'] == 'crossfit'
              and all('from' not in s for day in d['phases'][0]['weeksDescribed'][0] for s in day['sessions']
                      if s['id'] == own['id']), wednesday)
        with loader.overlay(package_store.overlay_for(user)):
            from src.generator import generate
            from src.goals import philosophy_to_goal
            goal = philosophy_to_goal(mb.package_id(prefix), list(loader.load_all_frameworks().values()), track_id='mix')
            raw = generate(goal_id=goal['id'], goal_dict=goal, num_weeks=2, output_format='dict',
                           constraints={**d['startWith'], 'training_level': 'intermediate', 'injury_flags': [],
                                        'equipment': sorted(CAT['equipment'])})
        got = {day: (s['archetype']['id'], (s.get('provenance') or {}).get('package'),
                     all(e.get('exercise') for e in s['exercises']))
               for day, ss in raw['weeks'][0]['schedule'].items() for s in ss}
        check(f'{label}: the program has them on their days, filled, marked as borrowed',
              got.get(3) == (fran, 'crossfit', True) and got.get(5) == (other, 'wildman_kettlebell', True)
              and (not archetypes or got.get(1, ('',))[0] == own['id']), got)
        package_store.remove(user, mb.package_id(prefix))
    gone, problems = mb.read_track({'name': 'Mix', 'phases': [{'name': 'P', 'kind': 'build', 'weeks': 1,
                                    'template': [week(mon=['no_such_session'])]}]}, 'mix', [], CAT)
    check('a session that is nowhere is said at its day', gone is None
          and problems[0]['message'] == 'This session is no longer available.' and problems[0]['day'] == 0, problems)
    stale, problems = mb.read_track({'name': 'Mix', 'phases': [{'name': 'P', 'kind': 'build', 'weeks': 1,
                                     'template': [week(mon=[own['id']])]}]}, 'mix', [],
                                    {**CAT, 'archetypes': {**library, own['id']: {**own, '_package': mb.package_id(prefix)}}})
    check('a deleted session of the athlete\'s is not found again in the library', stale is None, problems)


def test_routes(write: bool = False):
    print('the routes (local dev: every request is local-dev-user)')
    import api
    client = api.app.test_client()
    listed = client.get('/api/manual/sessions').get_json()
    check('nothing yet', listed['sessions'] == [] and listed['limits']['sessions'] == mb.MAX_SESSIONS, listed)
    draft = client.post('/api/manual/preview', json={'session': SESSION}).get_json()
    check('a draft is previewed without being stored', draft['ok'] and draft['session']['preview']
          and draft['session']['minutes'] and client.get('/api/manual/sessions').get_json()['sessions'] == [], draft)
    half = client.post('/api/manual/preview', json={'session': {**SESSION, 'blocks': [
        {'kind': 'sets', 'movements': [{'exercise_id': 'back_squat', 'reps': 5}]}]}}).get_json()
    check('a draft that cannot be saved says why, at its block', not half['ok'] and half['problems'][0]['block'] == 0, half)
    bad = client.post('/api/manual/sessions', json={'session': {**SESSION, 'name': ''}})
    check('saving one is refused the same way, 422', bad.status_code == 422 and bad.get_json()['problems'], bad.get_json())
    made = client.post('/api/manual/sessions', json={'session': SESSION})
    saved = (made.get_json() or {}).get('session') or {}
    check('saved', made.status_code == 200 and saved.get('id', '').endswith('ms_squat_day') and saved['preview'],
          made.get_json())
    sid = saved.get('id')
    second = client.post('/api/manual/sessions', json={'session': EVERY_KIND}).get_json()['session']
    listed = client.get('/api/manual/sessions').get_json()
    check('listed in the order made', [s['id'] for s in listed['sessions']] == [sid, second['id']], listed)
    fgb = client.post('/api/manual/sessions', json={'session': FGB}).get_json()['session']
    check('rounds of blocks are saved and read back, their blocks drawn in them', fgb['blocks'][0]['kind'] == 'repeat'
          and len(fgb['blocks'][0]['blocks']) == 4 and fgb['preview'][0]['container']['rounds'] == 3, fgb)
    check('and read back as the session sent',
          listed['sessions'][0]['blocks'][1]['movements'][0]['progress'] == {'add_kg': 2.5}
          and listed['sessions'][0]['notes'] == SESSION['notes'])
    edited = {**SESSION, 'name': 'Squat day, heavy', 'blocks': SESSION['blocks'][:2]}
    put = client.put(f'/api/manual/sessions/{sid}', json={'session': edited})
    check('edited in place: the id stays, the name and blocks change', put.status_code == 200
          and put.get_json()['session']['id'] == sid and put.get_json()['session']['name'] == 'Squat day, heavy'
          and len(put.get_json()['session']['blocks']) == 2, put.get_json())
    check('an unknown id is 404', client.put('/api/manual/sessions/zz', json={'session': SESSION}).status_code == 404
          and client.delete('/api/manual/sessions/zz').status_code == 404)
    check('the package is one of the athlete\'s, by its name',
          any(p['name'] == mb.PACKAGE_NAME for p in client.get('/api/packages').get_json()['packages']))

    constraints = {'days_per_week': 3, 'session_time_minutes': 120, 'training_level': 'intermediate',
                   'equipment': [e['id'] for e in api.loader.load_equipment()], 'injury_flags': []}
    weights = []
    for week in (1, 3):
        got = client.post('/api/sessions/generate', json={
            'modality': 'max_strength', 'phase': 'build', 'archetype_id': sid, 'add': True,
            'week_in_phase': week, 'constraints': constraints})
        body = got.get_json() or {}
        squat = next((e for e in body.get('exercises') or [] if (e.get('exercise') or {}).get('id') == 'back_squat'), {})
        weights.append((squat.get('load') or {}).get('weight_kg'))
        if week == 1:
            check('it can be added to a day: the session, as written, with its blocks', got.status_code == 200
                  and body.get('added') and (body.get('archetype') or {}).get('id') == sid and body.get('blocks'),
                  (got.status_code, str(body)[:300]))
    check('the weight is the one written, and week 3 the one it steps to', weights == [80, 85], weights)

    program = client.post('/api/programs/generate', json={
        'philosophy_id': listed['packageId'], 'constraints': constraints, 'num_weeks': 2, 'persist': False}).get_json()
    names = [s.get('archetype', {}).get('name') for w in program.get('weeks') or []
             for day in (w.get('schedule') or {}).values() for s in day]
    check('and a program generates from the package', 'Squat day, heavy' in names and 'Everything' in names, names)

    print('the track routes')
    empty = client.get('/api/manual/tracks').get_json()
    check('no program yet, and the kinds a phase may take', empty['tracks'] == [] and {'id': 'build', 'label': 'Build',
          'excludesMaxEffort': False} in empty['kinds'] and empty['limits']['phases'] == mb.MAX_PHASES, empty)
    plan = track_of(sid, second['id'])
    seen = client.post('/api/manual/tracks/preview', json={'track': plan}).get_json()
    check('a draft is described without being stored', seen['ok'] and seen['track']['totalWeeks'] == 6
          and client.get('/api/manual/tracks').get_json()['tracks'] == [], seen)
    wrong = client.post('/api/manual/tracks', json={'track': {**plan, 'name': ''}})
    check('a program that cannot be saved is refused, 422', wrong.status_code == 422 and wrong.get_json()['problems'])
    made_track = client.post('/api/manual/tracks', json={'track': plan})
    tid = ((made_track.get_json() or {}).get('track') or {}).get('id')
    check('saved', made_track.status_code == 200 and tid == 'strength_block', made_track.get_json())
    renamed = client.put(f'/api/manual/sessions/{sid}', json={'session': {**edited, 'name': 'Squat day, heavy'}})
    kept_tracks = client.get('/api/manual/tracks').get_json()['tracks']
    check('saving a session keeps the program', renamed.status_code == 200 and [t['id'] for t in kept_tracks] == [tid]
          and kept_tracks[0]['phases'][0]['template'] == made_track.get_json()['track']['phases'][0]['template'])
    held_session = client.delete(f'/api/manual/sessions/{sid}')
    check('a session a program places cannot be deleted', held_session.status_code == 409
          and held_session.get_json()['error'] == 'in_track' and held_session.get_json()['tracks'] == ['Strength block'],
          held_session.get_json())
    change = client.put(f'/api/manual/tracks/{tid}', json={'track': {**plan, 'name': 'Strength block II', 'deload_every': None}})
    check('edited in place', change.status_code == 200 and change.get_json()['track']['id'] == tid
          and change.get_json()['track']['name'] == 'Strength block II'
          and change.get_json()['track']['phases'][0]['lighterWeeks'] == [], change.get_json())
    check('an unknown program is 404', client.put('/api/manual/tracks/zz', json={'track': plan}).status_code == 404
          and client.delete('/api/manual/tracks/zz').status_code == 404)
    start = change.get_json()['track']
    built = client.post('/api/programs/generate', json={
        'philosophy_id': listed['packageId'], 'track_id': tid, 'num_weeks': 6, 'persist': False,
        'constraints': {**constraints, **start['startWith'], 'preferred_days': [2, 4, 6]}}).get_json()
    laid = [sorted(w['schedule']) for w in built.get('weeks') or []]
    check('the program generates on the laid days through the API',
          laid[:2] == [['Friday', 'Monday', 'Wednesday'], ['Monday', 'Thursday']]
          and built['weeks'][0].get('framework') == start['frameworkId'], laid)
    methods = client.get('/api/methods').get_json()['methods']
    check('the package is marked as composed by hand', [m['composed'] for m in methods if m['name'] == mb.PACKAGE_NAME] == [True])
    tracks_answer = client.get('/api/manual/tracks').get_json()
    db_real = db_module().get_user_program
    db_module().get_user_program = lambda user_id: {'weeks': [{'framework': start['frameworkId']}]}
    try:
        running = client.delete(f'/api/manual/tracks/{tid}')
        check('a program the athlete is running cannot be deleted', running.status_code == 409
              and running.get_json()['error'] == 'in_use', running.get_json())
    finally:
        db_module().get_user_program = db_real
    check('deleted, and the Library track is back', client.delete(f'/api/manual/tracks/{tid}').status_code == 200
          and client.get('/api/manual/tracks').get_json()['tracks'] == []
          and client.post('/api/programs/generate', json={'philosophy_id': listed['packageId'], 'constraints': constraints,
                                                          'num_weeks': 1, 'persist': False}).get_json().get('weeks'))

    if write:
        with open(TRACK_FIXTURE, 'w', encoding='utf-8') as fh:
            json.dump({'list': tracks_answer, 'preview': seen}, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        print(f'  wrote {os.path.relpath(TRACK_FIXTURE, ROOT)}')
        with open(FIXTURE, 'w', encoding='utf-8') as fh:
            json.dump({'list': client.get('/api/manual/sessions').get_json(),
                       'preview': client.post('/api/manual/preview', json={'session': SESSION}).get_json(),
                       'refused': half}, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        print(f'  wrote {os.path.relpath(FIXTURE, ROOT)}')

    from src import db
    real = db.get_user_program
    db.get_user_program = lambda user_id: {'weeks': [{'schedule': {'Monday': [{'archetype': {'id': sid}}]}}]}
    try:
        held = client.delete(f'/api/manual/sessions/{sid}')
        check('a session on a day of the program cannot be deleted', held.status_code == 409
              and held.get_json()['error'] == 'in_use', held.get_json())
    finally:
        db.get_user_program = real
    check('deleted', client.delete(f'/api/manual/sessions/{sid}').status_code == 200
          and client.delete(f"/api/manual/sessions/{fgb['id']}").status_code == 200
          and [s['id'] for s in client.get('/api/manual/sessions').get_json()['sessions']] == [second['id']])
    check('the last one takes the package with it', client.delete(f"/api/manual/sessions/{second['id']}").status_code == 200
          and client.get('/api/manual/sessions').get_json()['sessions'] == []
          and client.get('/api/packages').get_json()['packages'] == [])

    os.environ['PACKAGE_BUILDER'] = 'off'
    try:
        check('off where athletes\' own methods are off: they answer 403',
              client.get('/api/manual/sessions').status_code == 403
              and client.post('/api/manual/preview', json={'session': SESSION}).status_code == 403
              and client.post('/api/manual/sessions', json={'session': SESSION}).status_code == 403)
    finally:
        os.environ.pop('PACKAGE_BUILDER', None)


def test_apply_ahead():
    print('an edited session, used on the program\'s days ahead')
    from datetime import date, timedelta
    from src import session_apply
    import api
    client = api.app.test_client()
    made = client.post('/api/manual/sessions', json={'session': {**SESSION, 'name': 'Apply day'}}).get_json()['session']
    sid = made['id']
    today = date(2026, 12, 9)                         # a Wednesday
    start = (today - timedelta(days=2)).isoformat()   # the Monday before
    ours = lambda **more: {'modality': 'max_strength', 'archetype': {'id': sid, 'name': 'Apply day'}, 'exercises': [], **more}  # noqa: E731
    other = {'modality': 'aerobic_base', 'archetype': {'id': 'someone_else', 'name': 'Run'}, 'exercises': []}
    weeks = [
        {'week_number': 1, 'phase': 'base', 'week_in_phase': 1, 'schedule': {
            'Monday': [ours()],                                    # behind the athlete
            'Wednesday': [other, ours()],                          # today, its second session
            'Friday': [ours(added=True, phase_id='p1')]}},         # ahead, added on the fly
        {'week_number': 2, 'phase': 'base', 'week_in_phase': 2, 'is_deload': True, 'schedule': {
            'Monday': [ours(temporary='t1')],                      # a temporary change's day
            'Wednesday': [ours()],                                 # logged already
            'Friday': [ours(stands_in_for={'archetype_id': 'x'})]}},
    ]
    done = lambda wi, day, i: (wi, day, i) == (1, 'Wednesday', 0)  # noqa: E731
    uses = session_apply.future_uses(weeks, start, sid, today, done)
    check('days ahead are today and after, in the program\'s order',
          [(r['weekIndex'], r['day'], r['index']) for r in uses['apply']] == [(0, 'Wednesday', 1), (0, 'Friday', 0)]
          and uses['apply'][0]['date'] == today.isoformat(), uses)
    check('done, temporary and stand-in days are left alone, each with why',
          [(r['day'], r['reason']) for r in uses['skipped']] == [('Monday', 'temporary'), ('Wednesday', 'done'),
                                                                 ('Friday', 'stand_in')], uses['skipped'])
    check('summed for the save', session_apply.summary(uses) == {
        'uses': 2, 'firstDate': today.isoformat(), 'skipped': {'temporary': 1, 'done': 1, 'stand_in': 1}})
    check('no use is no summary', session_apply.summary(session_apply.future_uses(weeks, start, 'nothing', today, done)) is None)
    laid = [{'week_number': 1, 'framework': 'uabc_ms_fw_block', 'schedule': {'Friday': [ours()]}},
            {'week_number': 2, 'framework': 'shipped_fw', 'schedule': {'Monday': [ours(light=True)], 'Tuesday': [ours(pieces=[{}, {}])],
                                                                      'Wednesday': [ours()]}}]
    laid_uses = session_apply.future_uses(laid, start, sid, today, lambda *a: False, 'uabc_')
    check('a day of a program laid out by hand, a light day and a day of pieces are the track\'s',
          [(r['weekIndex'], r['day'], r['reason']) for r in laid_uses['skipped']]
          == [(0, 'Friday', 'laid_out'), (1, 'Monday', 'laid_out'), (1, 'Tuesday', 'laid_out')]
          and [(r['weekIndex'], r['day']) for r in laid_uses['apply']] == [(1, 'Wednesday')], laid_uses)
    check('a program with no start date has no days ahead',
          session_apply.future_uses(weeks, None, sid, today, done) == {'apply': [], 'skipped': []})

    import copy
    stored = {'programStartDate': start, 'currentProgram': {
        'weeks': copy.deepcopy(weeks), 'constraints': {'equipment': ['barbell', 'rack', 'plates', 'pull_up_bar'],
                                                       'training_level': 'intermediate', 'session_time_minutes': 90}}}
    saved: list = []
    db = db_module()
    patched = {
        (db, 'get_user_program'): lambda user_id: copy.deepcopy(stored),
        (db, 'save_user_program'): lambda user_id, envelope: saved.append(copy.deepcopy(envelope)),
        (db, 'get_program_revision'): lambda user_id: '7',
        (api, '_user_today'): lambda user_id: today,
        (api._health, 'get_session_logs'): lambda user_id: {'2-Wednesday-0': {'exercises': {'back_squat': {}}}},
        (api._health, 'get_matches'): lambda user_id: [],
    }
    real = {k: getattr(*k) for k in patched}
    for (mod, name), fn in patched.items():
        setattr(mod, name, fn)
    try:
        answer = client.put(f'/api/manual/sessions/{sid}', json={'session': {**SESSION, 'name': 'Apply day', 'blocks': SESSION['blocks'][:2]}})
        check('a save says on how many days ahead the program has the session',
              answer.status_code == 200 and answer.get_json().get('program') == {
                  'uses': 2, 'firstDate': today.isoformat(), 'skipped': {'temporary': 1, 'done': 1, 'stand_in': 1}},
              answer.get_json().get('program'))
        stale = client.post(f'/api/manual/sessions/{sid}/apply', json={'baseRevision': '6'})
        check('a stale revision is 409', stale.status_code == 409 and stale.get_json()['detail'] == 'stale_revision')
        check('a session the athlete has not is 404', client.post('/api/manual/sessions/zz/apply', json={}).status_code == 404)
        applied = client.post(f'/api/manual/sessions/{sid}/apply', json={'baseRevision': '7'})
        body = applied.get_json()
        check('applied on the days ahead only', applied.status_code == 200 and body['saved']
              and [(r['weekIndex'], r['day']) for r in body['applied']] == [(0, 'Wednesday'), (0, 'Friday')], body)
        after = saved[-1]['currentProgram']['weeks']
        ex_ids = lambda s: [e.get('exercise_id') or (e.get('exercise') or {}).get('id') for e in s.get('exercises') or []]  # noqa: E731
        # As saved just now: its first two blocks, the superset and the rest gone.
        check('each written from the session as it is now', all(
            ex_ids(after[0]['schedule'][d][i]) == ['squat_air', 'back_squat'] for d, i in (('Wednesday', 1), ('Friday', 0))),
              [ex_ids(after[0]['schedule'][d][i]) for d, i in (('Wednesday', 1), ('Friday', 0))])
        check('an added session\'s generate leaves no provenance on one that had none',
              'provenance' not in after[0]['schedule']['Wednesday'][1] and 'provenance' not in after[0]['schedule']['Friday'][0])
        check('keeping its place: added stays added, its phase stays', after[0]['schedule']['Friday'][0].get('added') is True
              and after[0]['schedule']['Friday'][0].get('phase_id') == 'p1'
              and not after[0]['schedule']['Wednesday'][1].get('added'), after[0]['schedule']['Friday'][0].keys())
        check('the days behind, the other session and the skipped days are as they were',
              after[0]['schedule']['Monday'] == weeks[0]['schedule']['Monday']
              and after[0]['schedule']['Wednesday'][0] == other and after[1]['schedule'] == weeks[1]['schedule'])
        check('the answer is the program to show', body['program']['currentProgram']['weeks'][0]['schedule']['Friday'][0]
              .get('blocks') is not None and 'phase_summary' in body['program']['currentProgram'])
        stored['currentProgram']['weeks'] = after
        stored['currentProgram']['weeks'][0]['schedule']['Wednesday'] = [other]
        stored['currentProgram']['weeks'][0]['schedule']['Friday'] = []
        nothing = client.post(f'/api/manual/sessions/{sid}/apply', json={})
        check('a program without the session ahead is 404', nothing.status_code == 404, nothing.get_json())
    finally:
        for (mod, name), fn in real.items():
            setattr(mod, name, fn)
        client.delete(f'/api/manual/sessions/{sid}')


def test_fixture_is_current():
    print("the web's recorded answers have the server's shape")
    if not os.path.exists(FIXTURE):
        check('recorded (run with --write)', False)
        return
    with open(FIXTURE, encoding='utf-8') as fh:
        recorded = json.load(fh)
    arch, _ = mb.to_archetype(SESSION, 'x_ms_draft', CAT)
    now = mb.described(arch, CAT)
    was = recorded['preview']['session']
    check('the described session has the same keys', set(was) == set(now), sorted(set(was) ^ set(now)))
    check('and its blocks the same', [set(b) for b in was['preview']] == [set(b) for b in now['preview']])
    if not os.path.exists(TRACK_FIXTURE):
        check('the tracks recorded (run with --write)', False)
        return
    with open(TRACK_FIXTURE, encoding='utf-8') as fh:
        tracks = json.load(fh)
    keys = {'id', 'name', 'description', 'deload_every', 'phases', 'totalWeeks', 'frameworkId', 'equipment',
            'forecast', 'startWith'}
    check('a described program has the keys the web reads', set(tracks['preview']['track']) == keys
          and all(set(t) == keys for t in tracks['list']['tracks']), sorted(set(tracks['preview']['track']) ^ keys))


if __name__ == '__main__':
    write = '--write' in sys.argv
    test_round_trip()
    test_problems()
    test_forms()
    test_repeat()
    test_package()
    test_tracks()
    test_any_session()
    test_routes(write)
    test_apply_ahead()
    test_fixture_is_current()
    print(f"\n{'FAILED: ' + ', '.join(FAILURES) if FAILURES else 'all passed'}")
    sys.exit(1 if FAILURES else 0)
