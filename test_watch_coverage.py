"""Every session on the phone and the watches: what it writes only in words.

- `src/prose_structure.py` on hand-built sessions: a warm-up or cool-down in
  words with no step of that stage, a clock in words on a step with no
  interval clock, a rest no screen counts, a superset, a round of more than
  three movements, one exercise on two steps, a slot that became no step —
  and silence where the source says nothing (a session with no warm-up
  written gets no finding, so none is invented for it).
- `src/watch_coverage.py` over every shipped package's programs: no watch.yaml
  entry that no session reaches (a screen drawn for nobody — both of Wildman's
  were, for a year), no spec outside the vocabulary, and each package's counts
  of the other findings as recorded in data/watch_coverage_baseline.json. A
  count that grows fails; one that shrinks fails until it is recorded
  (`--update-baseline`), so the file says what is true.

No database. Run: SUPABASE_URL='' .venv/bin/python test_watch_coverage.py [--update-baseline]
Read the sessions themselves with tools/print_watch_steps.py.
"""
import json
import os
import sys

os.environ.setdefault('SUPABASE_URL', '')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src import prose_structure as ps, watch_coverage, watch_spec  # noqa: E402

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'watch_coverage_baseline.json')
failures: list = []


def check(name, cond, detail=''):
    if not cond:
        failures.append(f'{name} {detail}'.strip())
    print(('  ok   ' if cond else '  FAIL ') + name + (f'  [{detail}]' if detail and not cond else ''))


def _session(slots, notes=None, exercises=None):
    """A stored session and what the watch gets for it."""
    import api
    session = {'modality': 'strength_endurance', 'archetype': {'id': 'x', 'notes': notes, 'slots': slots},
               'exercises': exercises if exercises is not None else [
                   {'slot_role': s['role'], 'slot_type': s['slot_type'], 'notes': s.get('notes'),
                    **({'parent_slot_role': s['parent_slot_role']} if s.get('parent_slot_role') else {}),
                    'exercise': {'id': s.get('ex', s['role']), 'name': s['role'].title()},
                    'load': s.get('_load') or {}} for s in slots]}
    return session, api.encode_watch_session(session, 'k', spec_level=1)


def codes(slots, notes=None, extra='', exercises=None):
    session, encoded = _session(slots, notes, exercises)
    return sorted(f['code'] for f in ps.session_findings(session, encoded, extra))


def test_words_without_steps():
    print('\na warm-up or cool-down in words needs a step')
    main = {'role': 'main', 'slot_type': 'sets_reps'}
    check('a session that writes no warm-up has no finding', codes([main]) == [])
    check('"warm up 5 minutes first" in a category\'s advice',
          codes([main], extra='Warm up 5 minutes first (halos, light swings).') == ['warmup_in_prose'])
    check('"after the warm-up" in a slot\'s note',
          codes([{**main, 'notes': 'Three sets of five across after the warm-up.'}]) == ['warmup_in_prose'])
    check('"Squat warm-up, then…" in the archetype\'s notes', codes([main], notes='Squat warm-up, then 5x3.') == ['warmup_in_prose'])
    check('...and none once a step opens the session',
          codes([{'role': 'warm_up', 'slot_type': 'time_domain'}, main], notes='Squat warm-up, then 5x3.') == [])
    check('...whether by its role or because the slot says so',
          codes([{'role': 'squats', 'slot_type': 'sets_reps', 'stage': 'prep'}, main], notes='Squat warm-up.') == [])
    check('a cool-down in words', codes([main], notes='Cool down with five easy minutes.') == ['cooldown_in_prose'])
    check('...and none with a closing step',
          codes([main, {'role': 'cool_down', 'slot_type': 'time_domain'}], notes='Cool-down: easy row.') == [])


def test_clocks_rests_and_supersets():
    print('\na clock, a rest and a superset in words')
    emom_words = 'Every minute on the minute for 20 min — 2 cleans, 1 press, 3 squats.'
    check('"every minute on the minute" on a rounds-for-time piece',
          'interval_in_prose' in codes([{'role': 'complex', 'slot_type': 'rounds_for_time', 'load': emom_words}]))
    check('...and none on an interval',
          codes([{'role': 'complex', 'slot_type': 'emom', 'load': emom_words,
                  '_load': {'target_rounds': 20, 'work_sec': 60}}]) == [])
    for words in ('8 rounds of 20 s work and 10 s rest', '40 × 15 s on / 15 s off', '4 x (30 s work / 30 s rest)',
                  'Tabata: as many as you can', '15 x 10 seconds, 20 seconds rest'):
        check(f'"{words}" on a timed block',
              codes([{'role': 'station', 'slot_type': 'time_domain', 'notes': words}]) == ['interval_in_prose'], words)
    for words in ('300 seconds on rings, broken as needed.', 'Rest 45 s, then repeat.', '3 minutes easy',
                  'After the EMOM: squats straight into rows.', 'Romanian deadlift or barbell row post-EMOM.'):
        check(f'"{words}" is no clock', codes([{'role': 'station', 'slot_type': 'time_domain', 'notes': words}]) == [])
    check('a rest between rounds the for-time screen never counts',
          codes([{'role': 'complex', 'slot_type': 'rounds_for_time', 'rest_sec': 150}]) == ['rest_unshown'])
    check('...also when only the words say it',
          codes([{'role': 'complex', 'slot_type': 'rounds_for_time',
                  'load': '5 rounds, not for time; rest 60–90 s between rounds'}]) == ['rest_unshown'])
    check('a rest after sets is counted by the sets screen',
          codes([{'role': 'row', 'slot_type': 'sets_reps', 'rest_sec': 45}]) == [])
    pair = [{'role': 'squat', 'slot_type': 'sets_reps', 'group': {'id': 'a', 'kind': 'superset'}},
            {'role': 'row', 'slot_type': 'sets_reps', 'group': {'id': 'a', 'kind': 'superset'}}]
    check('a superset the screens run one movement after the other', codes(pair) == ['superset_unshown'])
    stations = [{'role': 'lead', 'slot_type': 'rounds_for_time', '_load': {'reps_per_round': 5}}] + [
        {'role': f'm{i}', 'slot_type': 'amrap_movement', 'parent_slot_role': 'lead', '_load': {'reps_per_round': 5}}
        for i in range(4)]
    check('a round of five movements on a line that draws three', codes(stations) == ['components_over_three'])
    check('...three are drawn', codes(stations[:3]) == [])


def test_step_identity():
    print('\nsteps that share an exercise, slots that became no step')
    same = [{'role': 'warm_up', 'slot_type': 'time_domain', 'ex': 'run_easy'},
            {'role': 'main', 'slot_type': 'sets_reps'},
            {'role': 'cool_down', 'slot_type': 'time_domain', 'ex': 'run_easy'}]
    check('an easy run that opens and closes the session', codes(same) == ['duplicate_exercise_id'])
    slots = [{'role': 'main', 'slot_type': 'sets_reps'}, {'role': 'ring_row', 'slot_type': 'sets_reps'}]
    exercises = [{'slot_role': 'main', 'slot_type': 'sets_reps', 'exercise': {'id': 'sq', 'name': 'Squat'}, 'load': {}},
                 {'slot_role': 'ring_row', 'slot_type': 'sets_reps', 'exercise': None, 'equipment_gap': True},
                 {'slot_role': 'knee', 'slot_type': 'sets_reps', 'exercise': None, 'injury_skip': True}]
    check('a slot nothing filled is gone from the watch; an injury skip is the athlete\'s own',
          codes(slots, exercises=exercises) == ['unfilled_dropped'])
    f = {'code': 'warmup_in_prose', 'role': None, 'text': 'Warm up 5 minutes first.'}
    check('a finding is said in a sentence with the source\'s words',
          ps.say(f).startswith('A warm-up is written in words only') and 'Warm up 5 minutes first.' in ps.say(f))


def test_every_package(update: bool):
    print('\nevery shipped package, as generated')
    result = watch_coverage.review()
    check('every shipped package generates', sorted(result) == watch_coverage.packages(),
          str(sorted(set(watch_coverage.packages()) - set(result))))
    for pkg, entry in sorted(result.items()):
        check(f'{pkg}: no watch.yaml entry is written for nobody', not entry['dead'], '; '.join(entry['dead']))
        bad = [e for s in entry['sessions'] for st in s['steps']
               for e in watch_spec.resolved_errors(
                   {k: st[k] for k in ('template', 'a', 'b', 'lines') if st.get(k)}, f"{s['archetype_id']}.{st['role']}")
               if 'needs' not in e]
        check(f'{pkg}: every step resolves to a screen the vocabulary knows', not bad, '; '.join(bad[:3]))
        big = [f"{s['archetype_id']} {s['screens_bytes']} B" for s in entry['sessions'] if s['screens_bytes'] > 1500]
        check(f'{pkg}: a session\'s screens fit in 1.5 KB', not big, '; '.join(big[:3]))
    now = {pkg: {k: v for k, v in c.items() if k != 'dead_override'}
           for pkg, c in watch_coverage.baseline_counts(result).items()}
    now = {pkg: c for pkg, c in now.items() if c}
    if update:
        with open(BASELINE, 'w', encoding='utf-8') as f:
            json.dump(now, f, indent=2, sort_keys=True)
            f.write('\n')
        print(f'  wrote {os.path.relpath(BASELINE)}')
        return
    with open(BASELINE, encoding='utf-8') as f:
        recorded = json.load(f)
    for pkg in sorted(set(now) | set(recorded)):
        for code in sorted(set(now.get(pkg, {})) | set(recorded.get(pkg, {}))):
            have, was = now.get(pkg, {}).get(code, 0), recorded.get(pkg, {}).get(code, 0)
            check(f'{pkg}: {code} {was}', have == was,
                  f'now {have}: ' + ('written in words again — make it a step (tools/print_watch_steps.py '
                                     f'{pkg} --findings)' if have > was else 'better; record it with --update-baseline'))


def main() -> int:
    test_words_without_steps()
    test_clocks_rests_and_supersets()
    test_step_identity()
    test_every_package('--update-baseline' in sys.argv)
    print()
    print('ok' if not failures else f'{len(failures)} failure(s)')
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())
