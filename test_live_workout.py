#!/usr/bin/env python
"""A watch's workout in progress, kept for the phone to follow.

The state's shape and its limits (src/live_workout.py), how long one is
answered, and the two routes: the watch's PUT (a device token reaches it) and
the phone's GET (it does not). No DB:

    SUPABASE_URL='' .venv/bin/python test_live_workout.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
sys.path.insert(0, str(Path(__file__).parent))

import api  # noqa: E402
from src import auth, device_store, live_workout  # noqa: E402

FIXTURE = Path(__file__).parent / 'data' / 'live_workout_fixture.json'

_failures: list[str] = []


def check(label: str, condition: bool, detail: str = '') -> None:
    if condition:
        print(f'  ok   {label}')
    else:
        print(f'  FAIL {label}' + (f' — {detail}' if detail else ''))
        _failures.append(label)


def cases() -> list[dict]:
    return json.loads(FIXTURE.read_text(encoding='utf-8'))['cases']


def test_validate() -> None:
    print('the state')
    for case in cases():
        state, errors = live_workout.validate(case['live'])
        check(f"the fixture's '{case['name']}' is a state", state == case['live'] and not errors, str(errors))

    good = cases()[0]['live']
    state, errors = live_workout.validate({**good, 'heartRate': 150, 'note': 'x'})
    check('keys it does not know are dropped', state == good, str(state))

    bad = {
        'no session': {**good, 'sessionId': ''},
        'a date that is none': {**good, 'date': '04/12/2026'},
        'another source': {**good, 'source': 'phone'},
        'another status': {**good, 'status': 'stopped'},
        'a time that is none': {**good, 'at': 'now'},
        'no step': {k: v for k, v in good.items() if k != 'step'},
        'a negative clock': {**good, 'elapsedSec': -1},
        'a fraction of a set': {**good, 'setsDone': 1.5},
        'a flag that is a number': {**good, 'resting': 1},
        'a count that is a flag': {**good, 'step': True},
        'an interval without its round': {**good, 'interval': {'work': True, 'leftSec': 30}},
        'a list': [good],
    }
    for label, body in bad.items():
        state, errors = live_workout.validate(body)
        check(f'{label} is refused', state is None and bool(errors), str(state))
    _, errors = live_workout.validate({})
    check('every missing key is named at once', len(errors) >= 7, str(errors))


def test_store() -> None:
    print('how long it is answered')
    live_workout.clear()
    t0 = datetime(2026, 12, 4, 7, 0, tzinfo=timezone.utc)
    running = cases()[0]['live']
    check('nothing before the first', live_workout.get('a', t0) is None)
    live_workout.put('a', running, t0)
    check('the state comes back', live_workout.get('a', t0 + timedelta(minutes=5)) == running)
    check('…to its athlete only', live_workout.get('b', t0) is None)
    got = live_workout.get('a', t0)
    got['step'] = 99
    check('a reader cannot change what is kept', live_workout.get('a', t0)['step'] == running['step'])
    check('a workout silent for minutes is over',
          live_workout.get('a', t0 + live_workout.STALE_AFTER + timedelta(seconds=1)) is None)
    check('…and stays gone', live_workout.get('a', t0) is None)

    ended = {**running, 'status': 'ended'}
    live_workout.put('a', running, t0)
    live_workout.put('a', ended, t0 + timedelta(minutes=4))
    check('the newest replaces', live_workout.get('a', t0 + timedelta(minutes=5))['status'] == 'ended')
    check('an end is answered for a few minutes only',
          live_workout.get('a', t0 + timedelta(minutes=4) + live_workout.ENDED_FOR + timedelta(seconds=1)) is None)
    live_workout.clear()


def test_routes() -> None:
    print('the routes')
    live_workout.clear()
    client = api.app.test_client()
    running = cases()[0]['live']

    resp = client.get('/api/user/live-workout')
    check('no workout answers live: null', resp.status_code == 200 and resp.get_json()['live'] is None,
          resp.get_data(as_text=True))
    check('…with the server clock', live_workout._moment(resp.get_json().get('now')) is not None)

    resp = client.put('/api/user/live-workout', json={**running, 'step': 'two'})
    check('a state that is none is 422 with why', resp.status_code == 422 and resp.get_json().get('errors'),
          resp.get_data(as_text=True))
    check('…and nothing is kept', client.get('/api/user/live-workout').get_json()['live'] is None)

    resp = client.put('/api/user/live-workout', json=running)
    check('a state is stored', resp.status_code == 200 and resp.get_json() == {'stored': True},
          resp.get_data(as_text=True))
    check('…and read back as sent', client.get('/api/user/live-workout').get_json()['live'] == running)

    paused = {**running, 'status': 'paused'}
    client.put('/api/user/live-workout', json=paused)
    check('the next state replaces it', client.get('/api/user/live-workout').get_json()['live'] == paused)

    # The watch's token: it may say where its workout stands, never read one.
    saved = device_store.user_for_token
    device_store.user_for_token = lambda tok: 'watch-owner'
    headers = {'Authorization': 'Bearer ciqdev_a-paired-watch'}
    try:
        check('the PUT is a device route', ('PUT', '/api/user/live-workout') in auth.DEVICE_ROUTES)
        resp = client.put('/api/user/live-workout', json=running, headers=headers)
        check('a paired watch stores its state', resp.status_code == 200, str(resp.status_code))
        check('…under its athlete', live_workout.get('watch-owner') == running
              and live_workout.get('local-dev-user') == paused)
        resp = client.get('/api/user/live-workout', headers=headers)
        check('a device token cannot read one', resp.status_code == 403, str(resp.status_code))
    finally:
        device_store.user_for_token = saved
        live_workout.clear()


if __name__ == '__main__':
    test_validate()
    test_store()
    test_routes()
    if _failures:
        print(f'\n{len(_failures)} failed: ' + '; '.join(_failures))
        sys.exit(1)
    print('\nall passed')
