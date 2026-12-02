#!/usr/bin/env python3
"""No program is refused without the right reason.

Every shipped track is generated through `POST /programs/generate` as a matrix
of athletes — a brand-new profile, no equipment, each implement the track uses
taken away alone, each injury flag alone and all together, every level, one to
seven days, short sessions — and each answer is held to:

  * a status of 200, or 422 with `reasons` (never a 500);
  * a refused program says why: at least one reason, each with a known cause;
  * no refusal an athlete's choice reaches is the engine's own fault (`engine`);
  * the words name things as the athlete reads them — no id, key or list repr;
  * the fix is right: following the refusal's own fixes (constraint_impact.
    follow_fixes, what the preview's "what would let it build" runs) reaches a
    program. A refusal with nothing the athlete can change must say so by its
    cause (`method`, `track`), and one that offers a fix that leads nowhere fails;
  * what the track's profile effects say before anything is generated
    (src/profile_effects.py) is what happens: an implement said `essential` is
    refused for the equipment when it alone is taken away and no other is, and a
    flag said to `block` is refused for the injury;
  * a program compressed into fewer days than it is written for
    (`schedule_fit: {mode: compress}`, src/schedule_fit.py) never trains more days
    than asked, and says what the compression cost — or is refused, with the reason.
  * a program stretched over more weeks (`mode: stretch`) never trains more days
    than asked and says how much longer it runs; a stretched contract track is
    the program as written on its least days, session for session and load for
    load, in order.

    SUPABASE_URL='' .venv/bin/python tools/check_refusals.py              # every track
    SUPABASE_URL='' .venv/bin/python tools/check_refusals.py crossfit     # one package
    SUPABASE_URL='' .venv/bin/python tools/check_refusals.py -v           # every refusal, in words
    SUPABASE_URL='' .venv/bin/python tools/check_refusals.py --jobs 4
"""
from __future__ import annotations

import copy
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

WEEKS = 2
# An id or a key in a sentence: two lower-case words joined by an underscore.
_ID = re.compile(r'\b[a-z0-9]+_[a-z0-9_]+\b')
_REPR = re.compile(r"\['|\{'|\bNone\b")
# Causes that say "nothing you chose is in the way" — no fix is owed.
_NOT_THE_ATHLETE = {'method', 'track', 'request', 'composition'}


def _client():
    with patch('src.db._get_pg_conn', return_value=None):
        import api
    return api.app.test_client()


def _post(client, body: dict):
    with patch('src.db.get_user_program', return_value=None), patch('src.db.save_user_program'):
        r = client.post('/api/programs/generate', json={**copy.deepcopy(body), 'persist': False})
    return r.status_code, (r.get_json() or {})


def tracks(only: set | None = None) -> list[tuple[str, str]]:
    from src import loader
    out = []
    for pid in sorted(p['id'] for p in loader.load_philosophies()):
        if only and pid not in only:
            continue
        for track in loader.load_philosophy(pid).get('tracks') or []:
            out.append((pid, track['id']))
    return out


def base_athlete(pid: str, tid: str) -> dict:
    """An athlete the track is written for: every implement, its first level,
    its framework's ideal days and minutes, its movements learned."""
    from src import equipment, implements, loader
    from src.training_contract import load_contract
    phil = loader.load_philosophy(pid)
    track = next(t for t in phil['tracks'] if t['id'] == tid)
    contract = load_contract(pid, tid) or {}
    framework = loader.load_framework(track['phases'][0]['framework_id'])
    exp = framework.get('expectations') or {}
    levels = contract.get('training_levels') or \
        (framework.get('applicable_when') or {}).get('training_level') or ['intermediate']
    mastered = sorted({e for m in contract.get('modules') or [] for e in m.get('requires_mastery') or []}
                      | {e for seeds in (contract.get('level_seeds') or {}).values() for e in seeds})
    out = {'equipment': sorted(equipment.ids()), 'training_level': levels[0], 'injury_flags': [],
           'days_per_week': exp.get('ideal_days_per_week') or 4,
           'session_time_minutes': max(exp.get('ideal_session_minutes') or 60,
                                       exp.get('ideal_long_session_minutes') or 0),
           'mastered_exercises': mastered}
    for item in equipment.items():
        out[implements.count_key(item['id'])] = 2
    return out


def used_equipment(program: dict) -> list[str]:
    seen = set()
    for week in program.get('weeks') or []:
        for sessions in (week.get('schedule') or {}).values():
            for s in sessions:
                seen.update((s.get('archetype') or {}).get('required_equipment') or [])
                for ea in s.get('exercises') or []:
                    seen.update((ea.get('exercise') or {}).get('equipment') or [])
    return sorted(seen - {'open_space', 'none'})


def athletes(base: dict, program: dict) -> list[tuple[str, dict | None]]:
    """(name, constraints) for the matrix; None is a request with no constraints."""
    from src import levels, loader
    out: list[tuple[str, dict | None]] = [('a brand-new profile', None),
                                          ('no equipment', {**base, 'equipment': []})]
    for item in used_equipment(program):
        out.append((f'without {item}', {**base, 'equipment': [e for e in base['equipment'] if e != item]}))
    flags = sorted(loader.load_injury_flags())
    for flag in flags:
        out.append((f'with {flag}', {**base, 'injury_flags': [flag]}))
    out.append(('with every injury flag', {**base, 'injury_flags': flags}))
    for level in levels.order():
        if level != base['training_level']:
            out.append((f'at {level}', {**base, 'training_level': level}))
    for days in range(1, 8):
        if days != base['days_per_week']:
            out.append((f'{days} days', {**base, 'days_per_week': days}))
    for minutes in (15, 20, 30):
        out.append((f'{minutes} minutes', {**base, 'session_time_minutes': minutes}))
    for days in range(1, base['days_per_week']):
        out.append((f'{days} days compressed', {**base, 'days_per_week': days, 'schedule_fit': {'mode': 'compress'}}))
        out.append((f'{days} days stretched', {**base, 'days_per_week': days, 'schedule_fit': {'mode': 'stretch'}}))
    # No shipped method says it may be condensed: asked for, it runs as written.
    out.append(('7 days condensed', {**base, 'days_per_week': 7, 'schedule_fit': {'mode': 'condense'}}))
    bare = {k: v for k, v in base.items() if k != 'mastered_exercises' and not k.endswith('_count')}
    out.append(('nothing confirmed', bare))
    return out


_DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')


def _sessions(program: dict) -> list:
    """Every session in order, as what it prescribes."""
    return [((s.get('archetype') or {}).get('name'),
             [((e.get('exercise') or {}).get('id'), e.get('load')) for e in s.get('exercises') or []])
            for w in program.get('weeks') or [] for day in _DAYS for s in (w.get('schedule') or {}).get(day, [])]


def problems_of(status: int, answer: dict, follow) -> tuple[list[str], list[dict]]:
    """What is wrong with one answer, and its reasons (for -v)."""
    if status not in (200, 422):
        return [f'answered {status}: {str(answer.get("detail"))[:160]}'], []
    if status == 200 and answer.get('weeks'):
        return [], []
    reasons = answer.get('reasons') if status == 422 else (answer.get('refusal') or {}).get('reasons')
    if not reasons:
        return ['refused with no reason'], []
    from src import refusals
    out = []
    for r in reasons:
        if r.get('cause') not in refusals.CAUSES:
            out.append(f"{r.get('code')}: unknown cause {r.get('cause')!r}")
        if r.get('cause') == 'engine':
            out.append(f"{r.get('code')}: the engine's own fault reached by an athlete's choice: {r.get('message')}")
        for text in (r.get('message'), (r.get('fix') or {}).get('text')):
            for found in (_ID.findall(text or ''), _REPR.findall(text or '')):
                if found:
                    out.append(f"{r.get('code')}: says {found[0]!r} — {text}")
    if any(r.get('cause') in refusals.ATHLETE_CAUSES or (r.get('fix') or {}).get('patch') for r in reasons):
        followed = follow(answer)
        if not followed['generates']:
            said = '; '.join(s['text'] or '' for s in followed['steps']) or 'no fix offered'
            out.append(f"its fixes do not reach a program ({said}): {reasons[0].get('message')}")
    elif not all(r.get('cause') in _NOT_THE_ATHLETE for r in reasons):
        out.append(f"nothing to do, and it does not say so: {reasons[0].get('message')}")
    return out, reasons


def check_track(job: tuple[str, str]) -> dict:
    pid, tid = job
    from src import constraint_impact, refusals
    client = _client()
    base = base_athlete(pid, tid)
    body = {'philosophy_id': pid, 'track_id': tid, 'num_weeks': WEEKS}
    status, program = _post(client, {**body, 'constraints': base})
    failures, said, runs = [], [], 0
    from src import profile_effects
    document = profile_effects.effects(pid, tid, base['training_level'])
    predicted = {'equipment': {e['id']: e['status'] for e in document['equipment']},
                 'injuries': {f['id']: f['status'] for f in document['injuries']}} if document else None
    if status != 200 or not program.get('weeks'):
        failures.append(('the athlete it is written for', [f'does not generate: {program.get("detail")}']))
    for name, constraints in athletes(base, program if status == 200 else {}):
        request = {**body, **({'constraints': constraints} if constraints is not None else {})}

        def follow(answer, request=request):
            def generate(fix: dict) -> dict:
                variant = copy.deepcopy(request)
                variant['constraints'] = refusals.apply_patch(variant.get('constraints') or {}, fix)
                for key in ('track_id', 'start_phase'):
                    if key in fix:
                        variant[key] = fix[key]
                st, out = _post(client, variant)
                return out if st == 200 else {'weeks': [], **out}
            return constraint_impact.follow_fixes(answer, generate)

        st, answer = _post(client, request)
        runs += 1
        found, reasons = problems_of(st, answer, follow)
        if found:
            failures.append((name, found))
        # The static answer against the generated one.
        kind, _, what = name.partition(' ')
        def refused_for(got: dict, why: list) -> set:
            return set() if got.get('weeks') else {r.get('cause') for r in why or []}

        for word, table, stops, cause in (('without', 'equipment', 'essential', 'equipment'),
                                          ('with', 'injuries', 'blocks', 'injury')):
            if not predicted or kind != word or what not in predicted[table]:
                continue
            says, causes = predicted[table][what], refused_for(answer, reasons)
            if (says == stops) != (cause in causes) and says != stops:
                # Two weeks may hold only workouts the choice rules out while
                # the track has others: judged on the whole track.
                st2, whole = _post(client, {k: v for k, v in request.items() if k != 'num_weeks'})
                causes = refused_for(whole, (whole.get('refusal') or {}).get('reasons'))
            if (says == stops) != (cause in causes):
                failures.append((name, [f"profile effects say {what}: {says}, and the program is "
                                        + (f"refused for {', '.join(sorted(causes))}" if causes else 'built')]))
        if name.endswith('compressed') and answer.get('weeks'):
            # A program built on fewer days than it is written for says what that cost.
            fit = answer.get('schedule_fit') or {}
            asked = constraints['days_per_week']
            trained = max(sum(1 for s in w['schedule'].values() if s) for w in answer['weeks'])
            if trained > asked:
                failures.append((name, [f'trains {trained} days a week, more than the {asked} asked for']))
            if any(i.get('code') == 'DAYS_COMPRESSED' for i in answer['validation']['info']) and \
                    (fit.get('mode') != 'compress' or not fit.get('costs')):
                failures.append((name, ['compressed below the written days without saying what it cost']))
        if name.endswith('stretched') and answer.get('weeks'):
            # Stretched: never more days a week than asked, and it says how much longer it runs.
            fit = answer.get('schedule_fit') or {}
            asked = constraints['days_per_week']
            trained = max(sum(1 for s in w['schedule'].values() if s) for w in answer['weeks'])
            if trained > asked:
                failures.append((name, [f'trains {trained} days a week, more than the {asked} asked for']))
            if any(i.get('code') == 'DAYS_STRETCHED' for i in answer['validation']['info']) and \
                    (fit.get('mode') != 'stretch' or not fit.get('weeks', 0) > fit.get('written_weeks', 0)):
                failures.append((name, ['stretched below the written days without saying how much longer it runs']))
            if fit.get('written_days') and answer.get('written_weeks'):
                # A contract stretched is the written program re-laid: the same
                # sessions with the same loads, in the same order.
                _, as_written = _post(client, {**request, 'constraints': {
                    **{k: v for k, v in constraints.items() if k != 'schedule_fit'},
                    'days_per_week': fit['written_days']}})
                if _sessions(answer) != _sessions(as_written):
                    failures.append((name, ['its sessions are not the written program\'s, in order']))
        if name.endswith('condensed') and answer.get('weeks') and \
                (answer.get('schedule_fit') or {}).get('mode') == 'condense':
            failures.append((name, ['condensed, though no shipped method says it may be']))
        if reasons:
            said.append((name, [(r.get('cause'), r.get('message'), (r.get('fix') or {}).get('text')) for r in reasons]))
    return {'track': f'{pid}/{tid}', 'failures': failures, 'said': said, 'runs': runs}


def main(argv: list[str]) -> int:
    verbose = '-v' in argv
    jobs = int(argv[argv.index('--jobs') + 1]) if '--jobs' in argv else max(1, (os.cpu_count() or 4) - 2)
    only = {a for i, a in enumerate(argv) if not a.startswith('-') and (i == 0 or argv[i - 1] != '--jobs')}
    todo = tracks(only or None)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(check_track, todo))
    failed = runs = refused = 0
    for res in results:
        runs += res['runs']
        refused += len(res['said'])
        if verbose:
            print(res['track'])
            for name, reasons in res['said']:
                for cause, message, fix in reasons:
                    print(f'  {name}: [{cause}] {message}' + (f'  → {fix}' if fix else ''))
        for name, found in res['failures']:
            failed += 1
            for line in found:
                print(f"FAIL {res['track']} · {name}: {line}")
    print(f'{runs} athletes over {len(results)} tracks; {refused} refused, {failed} without the right reason')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
