"""A session of one of the athlete's methods, edited whole (src/method_sessions.py).

The method here is `test_packages/method_sessions_fixture`, written as the
builder writes one: a library of named workouts on a templated week, loads as
written, each day opened by a warm-up, in the builder's own spellings. It is
installed as the local athlete's, and then:

- every session reads into the editor and back with nothing the program
  reads changed, and the whole method written back generates the very same
  program;
- an edit keeps what the method wrote that the editor does not show;
- the routes read, save (a stale revision, "My sessions", an unknown id) and
  use the new version on the days ahead, a composed day composed again from
  its parts — the edited workout or warm-up — and nothing else changed.

    SUPABASE_URL='' .venv/bin/python test_method_sessions.py
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from datetime import date, timedelta

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
os.environ.pop('PACKAGE_BUILDER', None)
os.environ['TRAINING_USER_PACKAGES_DIR'] = tempfile.mkdtemp(prefix='method-sessions-')

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
SOURCE = os.path.join(ROOT, 'test_packages', 'method_sessions_fixture')

import yaml  # noqa: E402

import api  # noqa: E402
import test_private_packages as tpp  # noqa: E402
from src import loader, manual_builder as mb, method_sessions as ms, package_store, session_apply  # noqa: E402

FAILURES: list[str] = []
ME = 'local-dev-user'
client = api.app.test_client()


def check(label, ok, detail=None):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}" + ('' if ok or detail is None else f'\n       {str(detail)[:900]}'))
    if not ok:
        FAILURES.append(label)


PKG, FILES = tpp.package_for(ME, 'msfix', SOURCE)
P = package_store.owner_prefix(ME)
ID = lambda bare: f'{P}{bare}'  # noqa: E731 — the fixture's id as the athlete's
PROFILE = {'training_level': 'intermediate', 'days_per_week': 4, 'session_time_minutes': 45,
           'equipment': ['kettlebell', 'open_space']}


def install(files):
    result = package_store.install(ME, files)
    assert result['installed'], result.get('problems')
    return result


def archetypes(files) -> dict:
    return {d['id']: d for p, t in files.items() if p.startswith('archetypes/') for d in [yaml.safe_load(t)]}


def generated() -> dict:
    answer = client.post('/api/programs/generate', json={'philosophy_id': PKG, 'num_weeks': 4,
                                                         'constraints': dict(PROFILE)})
    assert answer.status_code == 200, answer.get_json()
    return answer.get_json()


def flat(program: dict) -> list:
    """Every session as the athlete reads it: what it is, its blocks, each exercise and its prescription."""
    return [(w_i, day, s['archetype']['id'], s.get('warm_up'), json.dumps(s.get('blocks'), sort_keys=True),
             [((e.get('exercise') or {}).get('id'), json.dumps(e.get('load'), sort_keys=True)) for e in s['exercises']])
            for w_i, w in enumerate(program['weeks']) for day, sessions in w['schedule'].items() for s in sessions]


def test_round_trip():
    print('every session of the method reads into the editor and back unchanged')
    install(FILES)
    with loader.overlay(package_store.overlay_for(ME)):
        cat = mb.catalog()
        for arch in archetypes(FILES).values():
            session, lost = ms.read(arch, cat)
            check(f'{arch["name"]}: nothing the program reads would change', lost == [], lost)
        snatch = archetypes(FILES)[ID('msfix_snatch_minutes')]
        blocks = ms.read(snatch, cat)[0]['blocks']
        check("the builder's spellings are read: an interval's rounds, an AMRAP's and a timed block's minutes",
              blocks[0]['kind'] == 'interval' and blocks[0]['rounds'] == 10 and blocks[1]['minutes'] == 8
              and blocks[2]['minutes'] == 1, blocks)
        chipper = ms.read(archetypes(FILES)[ID('msfix_swing_rounds')], cat)[0]['blocks']
        check('a piece for time with no rounds is done once; a finisher by its role is one',
              chipper[0]['rounds'] == 1 and chipper[1]['stage'] == 'finisher', chipper)

        by_pattern = copy.deepcopy(snatch)
        by_pattern['slots'][2]['exercise_filter'] = {'movement_pattern': 'hip_hinge'}
        lost = ms.read(by_pattern, cat)[1]
        check('a slot picked by its movement is said, in words', lost == [
            'Flow is picked by its movement, which the editor does not write.'], lost)
        own = copy.deepcopy(snatch)
        own['slots'][0]['switch_at_sec'] = 30
        renamed = ms.merged(own, mb.to_archetype({**ms.read(own, cat)[0], 'blocks': ms.read(own, cat)[0]['blocks'][1:]},
                                                 own['id'], cat)[0], cat)
        check('what the editor does not show is lost only with its movement', ms.losses(own, renamed, cat)
              == ['Kettlebell snatch would be left out.', 'Burpee would be left out.']
              and 'switch_at_sec' not in json.dumps(renamed), ms.losses(own, renamed, cat))
        kept = ms.merged(own, mb.to_archetype(ms.read(own, cat)[0], own['id'], cat)[0], cat)
        check('and kept with it', kept['slots'][0].get('switch_at_sec') == 30 and ms.losses(own, kept, cat) == [])

    print('the whole method written back generates the very same program')
    before = flat(generated())
    with loader.overlay(package_store.overlay_for(ME)):
        cat = mb.catalog()
        files = dict(FILES)
        for arch in archetypes(FILES).values():
            files, _, problems = ms.written(files, arch['id'], ms.read(arch, cat)[0], cat)
            assert not problems, problems
    check('it passes every gate', package_store.install(ME, files)['installed'])
    after = flat(generated())
    check('session by session: what it is, its blocks, its exercises and their numbers', before == after,
          next(((x, y) for x, y in zip(before, after) if x != y), None))
    install(FILES)


def test_edit_keeps_the_method():
    print("an edit keeps what the method wrote that the editor does not show")
    with loader.overlay(package_store.overlay_for(ME)):
        cat = mb.catalog()
        ladders = archetypes(FILES)[ID('msfix_press_ladders')]
        session = ms.read(ladders, cat)[0]
        session['blocks'][1]['rounds'] = 4                       # the superset: 4 rounds
        session['blocks'][0]['movements'][0]['sets'] = 5
        files, arch, problems = ms.written(FILES, ladders['id'], session, cat)
        slots = {s['role']: s for s in arch['slots']}
        check('the edit is written', not problems and slots['ladders']['sets'] == 5 and slots['row']['sets'] == 4, problems)
        check('roles, the group and each movement\'s own intensity and rest are the method\'s',
              list(slots) == ['ladders', 'front_squat', 'row'] and slots['row']['group']['id'] == 'legs_back'
              and slots['row']['intensity'] == 'moderate' and slots['front_squat']['rest_sec'] == 45, slots)
        check('its phases, levels, category and sources are kept', all(arch[k] == ladders[k] for k in (
            'applicable_phases', 'training_levels', 'category', 'sources', 'pool_only')), arch)
        bare = {k: v for k, v in ms.read(ladders, cat)[0].items() if k != 'minutes'}
        check("the method's minutes stay when the dialog sends none",
              ms.written(FILES, ladders['id'], bare, cat)[1]['duration_estimate_minutes'] == ladders['duration_estimate_minutes'])
        more = copy.deepcopy(bare)
        more['blocks'].append({'kind': 'sets', 'stage': 'main', 'movements': [
            {'exercise_id': ID('msfix_push_up'), 'sets': 3, 'reps': 10, 'rest_sec': 60}]})
        check('and grow by what the edit adds',
              ms.written(FILES, ladders['id'], more, cat)[1]['duration_estimate_minutes'] > ladders['duration_estimate_minutes'])
        check('the file is the one it was read from',
              yaml.safe_load(files[ms.archetype_path(FILES, ladders['id'])])['slots'][0]['sets'] == 5)

        light = ms.read(ladders, cat)[0]
        light['blocks'][1]['intensity'] = 'light'
        slots = {x['role']: x for x in ms.written(FILES, ladders['id'], light, cat)[1]['slots']}
        check("a group's intensity is its first movement's, the others keep their own",
              slots['front_squat']['intensity'] == 'light' and slots['row']['intensity'] == 'moderate', slots)
        split = ms.read(ladders, cat)[0]
        pair = split['blocks'][1]
        split['blocks'][1:2] = [{**pair, 'kind': 'superset', 'movements': [pair['movements'][0], {**pair['movements'][0]}]},
                                {**pair, 'kind': 'superset', 'movements': [pair['movements'][1], {**pair['movements'][1]}]}]
        groups = [x.get('group', {}).get('id') for x in ms.written(FILES, ladders['id'], split, cat)[1]['slots']]
        check('a group split in two is two groups', len(set(g for g in groups if g)) == 2, groups)

        rounds = archetypes(FILES)[ID('msfix_swing_rounds')]
        moved = ms.read(rounds, cat)[0]
        moved['blocks'][1]['stage'] = 'main'                    # push_up_finisher, a finisher by its role
        finisher = next(x for x in ms.written(FILES, rounds['id'], moved, cat)[1]['slots'] if x['role'] == 'push_up_finisher')
        check('a block moved back to main work is main work, whatever its role says', finisher.get('stage') == 'main', finisher)
        explicit = copy.deepcopy(rounds)
        explicit['slots'][2]['role'], explicit['slots'][2]['stage'] = 'activation', 'main'
        check('and a stage the method wrote over its role reads back as written', ms.read(explicit, cat)[1] == [],
              ms.read(explicit, cat)[1])

        own_kit = {**cat, 'exercises': {**cat['exercises'], ID('msfix_press'): {
            **cat['exercises'][ID('msfix_press')], 'equipment': ['kettlebell', ID('msfix_bell_rack')]}}}
        kit = {**ladders, 'required_equipment': ['kettlebell', ID('msfix_bell_rack')]}
        written = ms.written({**FILES, ms.archetype_path(FILES, ladders['id']): yaml.safe_dump(kit)}, ladders['id'],
                             ms.read(kit, own_kit)[0], own_kit)[1]
        check("an implement of the method's own the exercises still need stays asked for",
              ID('msfix_bell_rack') in written['required_equipment'], written['required_equipment'])

        carry = archetypes(FILES)[ID('msfix_squat_carry')]
        session = ms.read(carry, cat)[0]
        session['blocks'] = [b for b in session['blocks'] if b['stage'] != 'finisher']
        session['blocks'][0]['movements'].append({'exercise_id': ID('msfix_goblet_squat'), 'reps': 10})
        _, arch, problems = ms.written(FILES, carry['id'], session, cat)
        roles = [s['role'] for s in arch['slots']]
        check('a movement added takes a role of its own beside the method\'s; one removed goes',
              not problems and roles[:2] == ['squat_and_carry', 'farmer_walk'] and len(roles) == 3
              and arch['slots'][2]['parent_slot_role'] == 'squat_and_carry', roles)
        check("equipment no exercise implies (open space) stays the method's",
              'open_space' in arch['required_equipment'], arch.get('required_equipment'))
        check('the rest a method left unwritten stays unwritten', 'rest_sec' not in arch['slots'][0], arch['slots'][0])

        warm = archetypes(FILES)[ID('msfix_warm_up')]
        _, arch, _ = ms.written(FILES, warm['id'], ms.read(warm, cat)[0], cat)
        check("a warm-up keeps its exercise choices and opens the day it is composed into",
              arch['slots'][1]['exercise_filter'] == warm['slots'][1]['exercise_filter']
              and 'stage' not in arch['slots'][1], arch['slots'][1])

    refused = dict(FILES)
    fw = next(p for p in FILES if p.startswith('frameworks/'))
    refused[fw] = FILES[fw].replace('progression_model: as_written', 'progression_model: linear_load')
    check('a method that works its numbers out is not edited here',
          'week by week' in (ms.not_editable(refused, ID('msfix_press_ladders')) or ''))
    check('and one that writes them is', ms.not_editable(FILES, ID('msfix_press_ladders')) is None)


def test_routes():
    print('the routes')
    sid = ID('msfix_press_ladders')
    got = client.get(f'/api/methods/{PKG}/sessions/{sid}')
    body = got.get_json()
    check('reads the session as blocks, with nothing lost and nothing refusing it', got.status_code == 200
          and body['losses'] == [] and body['refusal'] is None and body['session']['id'] == sid
          and body['session']['preview'] and body['revision'], body)
    check('an unknown session or method is 404', client.get(f'/api/methods/{PKG}/sessions/zz').status_code == 404
          and client.get(f'/api/methods/{P}nothing/sessions/{sid}').status_code == 404)
    check('"My sessions" is not edited here', client.get(f'/api/methods/{mb.package_id(P)}/sessions/{sid}').status_code == 404)
    session = body['session']
    session['blocks'][0]['movements'][0]['sets'] = 6
    stale = client.put(f'/api/methods/{PKG}/sessions/{sid}', json={'session': session, 'revision': body['revision'] - 1})
    check('a method changed since it was read is 409', stale.status_code == 409 and stale.get_json()['error'] == 'stale')
    bad = client.put(f'/api/methods/{PKG}/sessions/{sid}', json={'session': {**session, 'blocks': []}})
    check('a session the editor refuses is 422 with its problems', bad.status_code == 422
          and bad.get_json()['problems'][0]['message'] == 'Add a block to the session.', bad.get_json())
    saved = client.put(f'/api/methods/{PKG}/sessions/{sid}', json={'session': session, 'revision': body['revision']})
    check('saves it as the method\'s next revision', saved.status_code == 200
          and saved.get_json()['revision'] == body['revision'] + 1
          and saved.get_json()['session']['blocks'][0]['movements'][0]['sets'] == 6, saved.get_json())
    shown = client.post(f'/api/methods/{PKG}/sessions/{sid}/preview', json={'session': session}).get_json()
    check('its preview is the draft as a save would write it into the method', shown['ok']
          and shown['session']['blocks'][0]['movements'][0]['sets'] == 6
          and shown['session']['minutes'] >= body['session']['minutes'], shown)
    again = client.get(f'/api/methods/{PKG}/sessions/{sid}').get_json()
    check('and reads back as saved', again['session']['blocks'][0]['movements'][0]['sets'] == 6
          and again['losses'] == [], again['losses'])
    explore = client.get('/api/archetypes').get_json()
    check("every reader of the method sees it (the archetypes in the athlete's view)",
          next(a for a in explore if a['id'] == sid)['slots'][0]['sets'] == 6)
    install(FILES)


def test_days_ahead():
    print('the new version on the days ahead, a composed day composed again')
    install(FILES)
    program = generated()
    today = date(2026, 12, 9)                                   # a Wednesday
    start = (today - timedelta(days=2)).isoformat()             # the Monday before
    weeks = program['weeks']
    ladders, warm = ID('msfix_press_ladders'), ID('msfix_warm_up')
    days = [(wi, d) for wi, w in enumerate(weeks) for d, ss in w['schedule'].items() for s in ss
            if s['archetype']['id'] == ladders]
    check('the program has the workout on composed days, each opened by the warm-up', days and all(
        weeks[wi]['schedule'][d][0].get('warm_up', {}).get('archetype_id') == warm
        and weeks[wi]['schedule'][d][0]['pieces'][0]['archetype_id'] == ladders for wi, d in days), days)

    uses = session_apply.future_uses(weeks, start, warm, today, lambda *a: False, mb.package_id(P))
    check('a warm-up is used on every training day ahead', len(uses['apply']) == sum(
        1 for wi, w in enumerate(weeks) for d, ss in w['schedule'].items() for s in ss
        if (wi, session_apply.DAY_NAMES.index(d)) >= (0, 2)) and not uses['skipped'], uses)

    stored = {'programStartDate': start, 'currentProgram': {'weeks': copy.deepcopy(weeks), 'goal': program['goal'],
                                                            'constraints': dict(PROFILE)}}
    saved: list = []
    from src import db
    patched = {
        (db, 'get_user_program'): lambda user_id: copy.deepcopy(stored),
        (db, 'save_user_program'): lambda user_id, envelope: saved.append(copy.deepcopy(envelope)),
        (db, 'get_program_revision'): lambda user_id: '3',
        (api, '_user_today'): lambda user_id: today,
        (api._health, 'get_session_logs'): lambda user_id: {},
        (api._health, 'get_matches'): lambda user_id: [],
    }
    real = {k: getattr(*k) for k in patched}
    for (mod, name), fn in patched.items():
        setattr(mod, name, fn)
    try:
        same = client.post(f'/api/methods/{PKG}/sessions/{ladders}/apply', json={'baseRevision': '3'})
        refilled = saved[-1]['currentProgram']['weeks'] if same.status_code == 200 else []
        whole = lambda ws: [json.dumps(x, sort_keys=True) for w in ws for ss in w['schedule'].values() for x in ss]  # noqa: E731
        check('filled again unchanged, a composed day is exactly the day generated, deload weeks included',
              same.status_code == 200 and whole(refilled) == whole(weeks),
              next(((x[:700], y[:700]) for x, y in zip(whole(weeks), whole(refilled)) if x != y), same.get_json()))

        session = client.get(f'/api/methods/{PKG}/sessions/{ladders}').get_json()['session']
        session['blocks'][0]['movements'][0]['sets'] = 6
        answer = client.put(f'/api/methods/{PKG}/sessions/{ladders}', json={'session': session}).get_json()
        ahead = [r for r in uses['apply'] if weeks[r['weekIndex']]['schedule'][r['day']][r['index']]['archetype']['id'] == ladders]
        check('the save says on how many days ahead the program has it', answer.get('program', {}).get('uses') == len(ahead)
              and answer['program']['firstDate'] == ahead[0]['date'], answer.get('program'))
        applied = client.post(f'/api/methods/{PKG}/sessions/{ladders}/apply', json={'baseRevision': '3'})
        after = saved[-1]['currentProgram']['weeks']
        changed = {(wi, d) for wi, w in enumerate(after) for d, ss in w['schedule'].items()
                   if json.dumps(ss, sort_keys=True) != json.dumps(weeks[wi]['schedule'][d], sort_keys=True)}
        check('only the days ahead with the workout change', applied.status_code == 200
              and changed == {(r['weekIndex'], r['day']) for r in ahead}, (applied.get_json().get('detail'), changed))
        day = after[ahead[0]['weekIndex']]['schedule'][ahead[0]['day']][0]
        press = next(e for e in day['exercises'] if (e.get('exercise') or {}).get('id') == ID('msfix_press'))
        check('each is the new version, still opened by its warm-up', press['load'].get('sets') == 6
              and day['warm_up']['archetype_id'] == warm and (day['exercises'][0].get('exercise') or {}).get('id') == ID('msfix_halo'),
              (press.get('load'), day.get('warm_up')))

        stored['currentProgram']['weeks'] = copy.deepcopy(weeks)
        session = client.get(f'/api/methods/{PKG}/sessions/{warm}').get_json()['session']
        session['blocks'][0]['movements'][0]['sets'] = 3
        client.put(f'/api/methods/{PKG}/sessions/{warm}', json={'session': session})
        client.post(f'/api/methods/{PKG}/sessions/{warm}/apply', json={})
        after = saved[-1]['currentProgram']['weeks']
        halos = [next(e for e in s['exercises'] if (e.get('exercise') or {}).get('id') == ID('msfix_halo'))['load']['sets']
                 for wi, w in enumerate(after) for d, ss in w['schedule'].items() for s in ss
                 if (wi, session_apply.DAY_NAMES.index(d)) >= (0, 2)]
        check("an edited warm-up opens every day ahead, each day's workout as it was",
              halos and set(halos) == {3} and [s['archetype']['id'] for w in after for ss in w['schedule'].values() for s in ss]
              == [s['archetype']['id'] for w in weeks for ss in w['schedule'].values() for s in ss], halos)
        check('the days behind the athlete are as they were', after[0]['schedule'].get('Monday') == weeks[0]['schedule'].get('Monday'))
    finally:
        for (mod, name), fn in real.items():
            setattr(mod, name, fn)
        install(FILES)


def test_rounds_of_blocks():
    print('rounds of blocks in a method: read, kept by an edit, said when an edit drops them')
    import test_repeats
    cat = mb.catalog()
    arch, problems = mb.to_archetype(test_repeats.FGB, ID('msfix_fgb'), cat)
    check('the session is written', arch is not None, problems)
    check('it reads into the editor and back with nothing lost', ms.losses(arch, ms.merged(
        arch, mb.to_archetype(mb.from_archetype(arch), arch['id'], cat)[0], cat), cat) == [])
    flat_ = copy.deepcopy(arch)
    for slot in flat_['slots']:
        slot.pop('repeat', None)
    said = ms.losses(arch, flat_, cat)
    check('an edit that takes the blocks out of their rounds says so', any('other rounds' in w for w in said), said)
    check('…and one that puts them in rounds', any('in rounds with other blocks' in w
                                                   for w in ms.losses(flat_, arch, cat)))


def main() -> int:
    test_round_trip()
    test_rounds_of_blocks()
    test_edit_keeps_the_method()
    test_routes()
    test_days_ahead()
    if FAILURES:
        print(f'{len(FAILURES)} FAILED:')
        for f in FAILURES:
            print('  -', f)
        return 1
    print('all passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
