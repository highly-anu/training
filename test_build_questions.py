"""What the method builder asks before it builds (roadmap 21.13).

    SUPABASE_URL='' .venv/bin/python test_build_questions.py [--write]

The list (`data/commons/builder_questions.yaml`), the pre-pass on a scripted
model (`src/build_questions.py`), the round coming back in a build request and
reaching the builder's first message, and the routes. No model is called.
`--write` re-records `frontend/src/mocks/fixtures/method-questions.json`, the
answers both clients' tests read.
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest import mock

os.environ['SUPABASE_URL'] = ''
os.environ['DATABASE_URL'] = ''
os.environ.pop('PACKAGE_BUILDER', None)
os.environ.pop('BUILD_QUESTIONS_DAILY_LIMIT', None)
os.environ['PACKAGE_BUILDER_DAILY_LIMIT'] = '1000'
os.environ['ANTHROPIC_API_KEY'] = 'test-key'      # nothing calls a model here
os.environ['TRAINING_USER_PACKAGES_DIR'] = tempfile.mkdtemp(prefix='build-questions-')

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import api  # noqa: E402
from src import build_questions as bq, build_store, build_worker, package_builder  # noqa: E402

FAILURES: list[str] = []
FIXTURE = os.path.join(ROOT, 'frontend', 'src', 'mocks', 'fixtures', 'method-questions.json')
client = api.app.test_client()

DESCRIPTION = ('Three days a week of squat, bench and deadlift, five sets of five. I add weight when I get every rep, '
               'and I want it in the style of a classic linear program.')
ANSWERS = {'days': 3, 'minutes': 60, 'level': 'intermediate', 'equipment': ['barbell', 'rack']}
REQUEST = {'description': DESCRIPTION, 'answers': ANSWERS, 'pastedText': '', 'webSearch': False}


def check(label: str, condition: bool, detail='') -> None:
    if condition:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {str(detail)[:600]}")
        FAILURES.append(label)


class Script:
    """A scripted pre-pass: each step is a message, an exception, or a function of the request."""

    def __init__(self, *steps):
        self.steps, self.requests = list(steps), []

    def __call__(self, params):
        self.requests.append(copy.deepcopy(params))
        step = self.steps[min(len(self.requests) - 1, len(self.steps) - 1)]
        if isinstance(step, Exception):
            raise step
        return step(params) if callable(step) else step


def reply(known=(), questions=(), stop='tool_use') -> dict:
    return {'content': [{'type': 'tool_use', 'id': 'toolu_1', 'name': bq.TOOL,
                         'input': {'known': list(known), 'questions': list(questions)}}],
            'stop_reason': stop, 'model': 'scripted', 'usage': {'input_tokens': 2400, 'output_tokens': 300}}


GOOD = reply(
    known=[{'id': 'progression', 'text': 'I add weight when I get every rep'},
           {'id': 'week_shape', 'text': 'Three days a week of squat, bench and deadlift'},
           {'id': 'made_up', 'text': 'not an item'}],
    questions=[
        {'id': 'start_loads', 'question': 'Where should your squat, bench and deadlift start?', 'options': [
            {'id': 'typed', 'label': 'I know my 5x5 weights', 'description': 'Type them and week one starts just under.'},
            {'id': 'conservative', 'label': 'Start light', 'description': 'Light for your level; the steps catch up.'},
            {'id': 'no_such_option', 'label': 'Something else', 'description': 'Not in the list.'}]},
        {'id': 'source', 'question': 'How closely should it follow the classic program?', 'options': []},
        {'id': 'not_built', 'question': 'A fourth set cannot be added week by week. Which is nearest?', 'options': [
            {'id': 'x', 'label': 'Grow the reps instead', 'description': 'Reps climb at one weight, then the weight goes up.'},
            {'id': 'y', 'label': 'A new block per step', 'description': 'Each block has one more set; the weights start again.'}]},
        {'id': 'start_loads', 'question': 'asked twice', 'options': []},
        {'id': 'nope', 'question': 'not an item', 'options': []}])


def test_list():
    print('the list')
    check('is one the code can ask from', not bq.list_problems(), bq.list_problems())
    ids = [it['id'] for it in bq.items()]
    check('has the nine items, the form\'s four not among them',
          ids == ['goal', 'progression', 'week_shape', 'start_loads', 'length', 'easier_weeks', 'limits', 'source',
                  'not_built'] and not {'days', 'minutes', 'level', 'equipment'} & set(ids), ids)
    always = [it['id'] for it in bq.items() if it['ask'] == 'always']
    check('asks no more unread than a round holds', len(always) <= bq.max_questions() == 4, always)
    schemas = ''
    for name in ('archetype', 'framework', 'philosophy'):
        with open(os.path.join(ROOT, 'docs', 'schemas', f'{name}.schema.json'), encoding='utf-8') as fh:
            schemas += fh.read()
    forms = sorted({f for it in bq.items() for o in it.get('options') or [] for f in o.get('forms') or []})
    missing = [f for f in forms if f'"{f}"' not in schemas]
    check('every form an option tells the builder to write is a schema property', forms and not missing, missing)
    named = [(it['id'], o['id'], f) for it in bq.items() for o in it.get('options') or []
             for f in o.get('forms') or [] if f'`{f}' not in o['means']]
    check('and is named in that option\'s words to the builder', not named, named)


def test_without_a_model():
    print('the round without a model')
    out = bq.ask(REQUEST, ANSWERS, [], use_model=False)
    check('asks what the list may ask unread, in its order, in its own words',
          out['source'] == 'list' and [q['id'] for q in out['questions']] == ['goal', 'progression', 'week_shape', 'start_loads']
          and out['questions'][1]['question'] == bq.item('progression')['question'], [q['id'] for q in out['questions']])
    q = out['questions'][0]
    check('a question is its header, words, options, whether several may be chosen and what is assumed',
          set(q) == {'id', 'header', 'question', 'options', 'multi', 'assumed'} and q['multi'] is True
          and all(set(o) - {'needsText'} == {'id', 'label', 'description'} for o in q['options'])
          and [o['id'] for o in q['options'] if o.get('needsText')] == ['skill'], q)
    check('never the words meant for the builder', 'means' not in json.dumps(out) and 'forms' not in json.dumps(out))
    check('and assumes the rest', sorted(a['id'] for a in out['assumed']) ==
          ['easier_weeks', 'length', 'limits', 'not_built', 'source'] and all(a['text'] for a in out['assumed']))
    hurt = bq.ask(REQUEST, ANSWERS, ['Knee pain'], use_model=False)
    check('injuries on the profile are known, not assumed',
          hurt['known'] == [{'id': 'limits', 'header': 'Limits', 'text': 'From your profile: Knee pain'}]
          and 'limits' not in [a['id'] for a in hurt['assumed']], hurt['known'])
    revise = bq.ask({'revise': {'packageId': 'u1_x', 'note': 'Make Friday shorter'}}, ANSWERS, [], use_model=False)
    check('a revision is asked nothing and assumes nothing',
          revise == {'questions': [], 'known': [], 'assumed': [], 'source': 'list'}, revise)


def test_pre_pass():
    print('the pre-pass')
    script = Script(GOOD)
    with mock.patch.object(bq, 'MODEL_TURN', script):
        out = bq.ask({**REQUEST, 'pastedText': 'x' * 7000, 'webSearch': True}, ANSWERS, ['Knee pain'])
    params = script.requests[0]
    check('one request: Sonnet 5.5, adaptive thinking, an effort, the fallback, one tool and no forced choice',
          params['model'] == 'claude-sonnet-5-5' and params['thinking'] == {'type': 'adaptive'}
          and params['output_config'] == {'effort': 'low'} and params['fallbacks'] == 'default'
          and [t['name'] for t in params['tools']] == ['ask'] and 'tool_choice' not in params, params['model'])
    system, said = params['system'][0], params['messages'][0]['content']
    check('the list is the cached system prompt, the same bytes each time',
          system['cache_control'] == {'type': 'ephemeral'} and system['text'] == bq.system_text()
          and all(f"id: {it['id']}" in system['text'] for it in bq.items()) and 'Strength leads.' not in system['text'])
    check('the request says the form, the profile\'s injuries, the web switch and the description as data',
          '3 days a week' in said and 'equipment: barbell, rack' in said and 'Knee pain' in said
          and 'Web search for the build: on' in said and f'<description>\n{DESCRIPTION}\n</description>' in said)
    check('and the start of what was pasted, saying there is more', 'x' * bq.PASTED_SHOWN in said
          and 'x' * (bq.PASTED_SHOWN + 1) not in said and '1000 more characters' in said)
    check('the reply is held to the list: its ids once, no more than a round holds',
          out['source'] == 'model' and [q['id'] for q in out['questions']] == ['start_loads', 'source', 'not_built'],
          [q['id'] for q in out['questions']])
    loads, source, nearest = out['questions']
    check('an option the list lacks is dropped; the model\'s words stand for the others',
          [o['id'] for o in loads['options']] == ['typed', 'conservative']
          and loads['options'][0] == {'id': 'typed', 'label': 'I know my 5x5 weights',
                                      'description': 'Type them and week one starts just under.', 'needsText': True}
          and loads['question'].startswith('Where should your squat'), loads)
    check('fewer than two options left: the list\'s own, whole',
          [o['id'] for o in source['options']] == ['as_published', 'my_version']
          and source['options'][0]['label'] == 'As published', source)
    check('the nearest form\'s options are the pre-pass\'s own, under the server\'s ids',
          [o['id'] for o in nearest['options']] == ['a', 'b'] and nearest['options'][0]['label'] == 'Grow the reps instead'
          and nearest.get('freeOptions') is True and 'freeOptions' not in loads,
          nearest)
    check('what the athlete said is known in their words; an unknown item is not',
          [(k['id'], k['text']) for k in out['known']] == [
              ('limits', 'From your profile: Knee pain'), ('progression', 'I add weight when I get every rep'),
              ('week_shape', 'Three days a week of squat, bench and deadlift')], out['known'])
    check('everything else is assumed, each once',
          sorted(a['id'] for a in out['assumed']) == ['easier_weeks', 'goal', 'length'], out['assumed'])
    every = {q['id'] for q in out['questions']} | {k['id'] for k in out['known']} | {a['id'] for a in out['assumed']}
    check('and every item is in exactly one of the three', every == {it['id'] for it in bq.items()}
          and len(out['questions']) + len(out['known']) + len(out['assumed']) == len(bq.items()))

    many = reply(questions=[{'id': i, 'question': '', 'options': []} for i in
                            ('goal', 'progression', 'week_shape', 'start_loads', 'length', 'easier_weeks')])
    with mock.patch.object(bq, 'MODEL_TURN', Script(many)):
        out = bq.ask(REQUEST, ANSWERS, [])
    check('six asked is four put to the athlete, the first four', [q['id'] for q in out['questions']] ==
          ['goal', 'progression', 'week_shape', 'start_loads'] and out['questions'][0]['question'] == bq.item('goal')['question'])
    with mock.patch.object(bq, 'MODEL_TURN', Script(many)):
        out = bq.ask({'revise': {'packageId': 'u1_x', 'note': 'Make Friday shorter'}, 'description': 'Make Friday shorter'},
                     ANSWERS, [])
    check('a revision is asked two at most and assumes nothing', len(out['questions']) == 2 and out['assumed'] == [])
    lone = reply(questions=[{'id': 'not_built', 'question': 'Which?', 'options': [
        {'id': 'a', 'label': 'Only one way', 'description': 'Nothing to choose between.'}]}])
    with mock.patch.object(bq, 'MODEL_TURN', Script(lone)):
        out = bq.ask(REQUEST, ANSWERS, [])
    check('a nearest form with nothing to choose between is not asked', out['questions'] == [] and out['source'] == 'model')


def test_pre_pass_fails():
    print('a pre-pass that fails')
    words_only = {'content': [{'type': 'text', 'text': 'What do you mean?'}], 'stop_reason': 'end_turn', 'usage': {}}
    bad_shape = {'content': [{'type': 'tool_use', 'id': 't', 'name': bq.TOOL, 'input': {'questions': 'goal'}}],
                 'stop_reason': 'tool_use', 'usage': {}}
    for label, step in (('an error from the model', RuntimeError('529 overloaded')), ('words and no round', words_only),
                        ('a refusal', reply(stop='refusal')), ('a reply cut short', reply(stop='max_tokens')),
                        ('input that is not the tool\'s', bad_shape)):
        with mock.patch.object(bq, 'MODEL_TURN', Script(step)):
            out = bq.ask(REQUEST, ANSWERS, [])
        check(f'{label}: the list asks instead', out['source'] == 'list' and len(out['questions']) == 4, out.get('source'))


def test_round_back():
    print('the round, back with the build request')
    body = {'clarifications': [
        {'id': 'goal', 'choices': ['strength', 'size']},
        {'id': 'progression', 'choice': 'earned'},
        {'id': 'start_loads', 'choices': ['typed'], 'text': '  squat 80, bench 60, deadlift 100  '},
        {'id': 'not_built', 'said': 'Grow the reps instead. Reps climb at one weight, then the weight goes up.'}],
        'assumed': ['length', 'easier_weeks', 'goal', 'made_up', 'length']}
    asked, problem = bq.read_round(body)
    check('answers are kept by id: choices, typed words trimmed, a free option\'s own words',
          problem is None and asked['clarifications'] == [
              {'id': 'goal', 'choices': ['strength', 'size']}, {'id': 'progression', 'choices': ['earned']},
              {'id': 'start_loads', 'choices': ['typed'], 'text': 'squat 80, bench 60, deadlift 100'},
              {'id': 'not_built', 'choices': [], 'said': body['clarifications'][3]['said']}], asked or problem)
    check('assumed is the list\'s ids, once, never one that was answered', asked['assumed'] == ['length', 'easier_weeks'])
    check('a request with no round carries none', bq.read_round({'description': 'x'}) == ({}, None))
    refused = {
        'an item the list lacks': [{'id': 'nope', 'choices': ['a']}],
        'an option the item lacks': [{'id': 'goal', 'choices': ['speed']}],
        'two choices where one is taken': [{'id': 'progression', 'choices': ['weekly', 'earned']}],
        'no choice and no words': [{'id': 'goal', 'choices': []}],
        'a choice that needs words, without them': [{'id': 'start_loads', 'choices': ['typed']}],
        'an item answered twice': [{'id': 'goal', 'choices': ['size']}, {'id': 'goal', 'choices': ['strength']}],
        'words past the limit': [{'id': 'goal', 'choices': ['size'], 'text': 'x' * (bq.TEXT + 1)}],
        'a nearest form with nothing said': [{'id': 'not_built', 'choices': ['a']}],
        'a round that is no list': 'goal',
    }
    for label, value in refused.items():
        check(f'{label}: refused with why', bool(bq.read_round({'clarifications': value})[1]), bq.read_round({'clarifications': value}))

    request = {**REQUEST, **asked, 'answers': {**ANSWERS, 'injuries': ['knee_meniscus_right', 'not_a_flag']}}
    flags = package_builder.answers_of(request).get('injuries') or []
    session = SimpleNamespace(request=request, prefix='u1a2b3c4d_', draft_files={})
    said = package_builder.first_message(session)
    check('the builder reads what was decided in the list\'s own words for it',
          '<decided_by_the_athlete>' in said and '`earned: true`' in said and 'Strength leads.' in said
          and 'Muscle size leads.' in said and '"squat 80, bench 60, deadlift 100"' in said
          and 'The athlete chose: "Grow the reps instead.' in said, said[-1500:])
    check('and what was assumed, to be named in the summary',
          '<assumed_not_asked>' in said and bq.item('length')['assumed'] in said and bq.item('easier_weeks')['assumed'] in said
          and bq.item('source')['assumed'] not in said)
    check('injuries the commons know are said and reach the program a check shows; an unknown flag is not',
          'not_a_flag' not in flags and all(f in api.loader.load_injury_flags() for f in flags)
          and (not flags or 'injuries on their profile: ' in said), flags)
    plain = package_builder.first_message(SimpleNamespace(request=REQUEST, prefix='u1a2b3c4d_', draft_files={}))
    check('a request with no round reads as it did', 'decided_by_the_athlete' not in plain and 'assumed_not_asked' not in plain
          and 'injuries' not in plain)
    text = package_builder.INSTRUCTIONS
    check('the instructions say whose the decided items are and that assumptions are named',
          '<decided_by_the_athlete>' in text and '<assumed_not_asked>' in text and 'not yours to change' in text)


def test_routes(write: bool):
    print('the routes')
    flag = next(iter(api.loader.load_injury_flags()))
    name = package_builder.injury_names([flag])[0]
    script = Script(GOOD)
    with mock.patch.object(bq, 'MODEL_TURN', script), mock.patch.object(api, '_profile_injury_flags', lambda uid: [flag]):
        api._ASKED.clear()
        asked = client.post('/api/methods/questions', json={'description': DESCRIPTION, 'answers': ANSWERS})
    model_answer = asked.get_json()
    check('POST /api/methods/questions answers the round, the profile\'s injuries read by the server',
          asked.status_code == 200 and model_answer['source'] == 'model' and 'usage' not in model_answer
          and [q['id'] for q in model_answer['questions']] == ['start_loads', 'source', 'not_built']
          and model_answer['known'][0]['text'] == f'From your profile: {name}'
          and name in script.requests[0]['messages'][0]['content'], model_answer)
    check('a body that is not a build request is 422',
          client.post('/api/methods/questions', json={'description': 'short'}).status_code == 422)
    with mock.patch.object(bq, 'MODEL_TURN', Script(RuntimeError('should not be called'))), \
            mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': ''}):
        no_key = client.post('/api/methods/questions', json={'description': DESCRIPTION, 'answers': ANSWERS})
    list_answer = no_key.get_json()
    check('with no model key the list asks: never a refusal', no_key.status_code == 200 and list_answer['source'] == 'list'
          and len(list_answer['questions']) == 4)
    counted = Script(GOOD)
    with mock.patch.object(bq, 'MODEL_TURN', counted), mock.patch.dict(os.environ, {'BUILD_QUESTIONS_DAILY_LIMIT': '2'}):
        api._ASKED.clear()
        sources = [client.post('/api/methods/questions', json={'description': DESCRIPTION, 'answers': ANSWERS})
                   .get_json()['source'] for _ in range(3)]
    check('past the day\'s pre-passes the list asks', sources == ['model', 'model', 'list'] and len(counted.requests) == 2, sources)
    with api._ASKING_LOCK:
        api._ASKING.add('local-dev-user')
    try:
        busy = client.post('/api/methods/questions', json={'description': DESCRIPTION, 'answers': ANSWERS})
    finally:
        api._ASKING.discard('local-dev-user')
    check('one round an athlete at a time: 429 busy', busy.status_code == 429 and busy.get_json()['error'] == 'busy')
    with mock.patch.dict(os.environ, {'PACKAGE_BUILDER': 'off'}):
        off = client.post('/api/methods/questions', json={'description': DESCRIPTION, 'answers': ANSWERS})
    check('behind the builder\'s gate', off.status_code == 403)

    body = {'description': DESCRIPTION, 'answers': {**ANSWERS, 'injuries': ['from_the_body']},
            'clarifications': [{'id': 'progression', 'choices': ['earned']}], 'assumed': ['length']}
    with mock.patch.object(build_worker, 'kick'), mock.patch.object(api, '_profile_injury_flags', lambda uid: [flag]):
        started = client.post('/api/methods/builds', json=body)
        bad = client.post('/api/methods/builds', json={**body, 'clarifications': [{'id': 'goal', 'choices': ['speed']}]})
    row = build_store.get('local-dev-user', started.get_json()['build']['id']) if started.status_code == 202 else {}
    kept = row.get('request') or {}
    check('a build keeps the round, and the profile\'s injuries — never the body\'s',
          started.status_code == 202 and kept.get('clarifications') == [{'id': 'progression', 'choices': ['earned']}]
          and kept.get('assumed') == ['length'] and kept['answers'].get('injuries') == [flag], kept or started.get_json())
    check('a round that does not stand is 422, as any other part of the request',
          bad.status_code == 422 and 'goal' in bad.get_json()['detail'], bad.get_json())
    public = started.get_json()['build'] if started.status_code == 202 else {}
    check('what a client polls does not carry it', 'clarifications' not in json.dumps(public))
    if row:
        build_store.request_cancel('local-dev-user', row['id'])

    fresh = {'model': model_answer, 'list': list_answer, 'request': body}
    if write:
        with open(FIXTURE, 'w', encoding='utf-8') as fh:
            json.dump(fresh, fh, indent=2, ensure_ascii=False)
            fh.write('\n')
    try:
        with open(FIXTURE, encoding='utf-8') as fh:
            kept_fixture = json.load(fh)
    except OSError:
        kept_fixture = None
    check('frontend/src/mocks/fixtures/method-questions.json is what the routes answer (--write re-records it)',
          kept_fixture == fresh, 'run: .venv/bin/python test_build_questions.py --write')


def test_eval_tool():
    print('the eval tool')
    import contextlib
    import io
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import eval_package_builder as ev
    rounds = [c for c in ev.CASES if c.get('clarifications')]
    check('its cases with a round carry one that stands', len(rounds) >= 2
          and all(bq.read_round(c)[1] is None and bq.read_round(c)[0]['clarifications'] for c in rounds),
          [(c['id'], bq.read_round(c)[1]) for c in rounds])
    named = [k for c in ev.CASES for k in (c.get('asks') or []) + (c.get('knows') or []) if bq.item(k) is None]
    check('what a case expects of a round names items of the list', not named, named)
    out_dir = tempfile.mkdtemp(prefix='build-questions-eval-')
    printed = io.StringIO()
    cases = [c for c in ev.CASES if c['id'] in ('plain', 'not_a_method')]
    with mock.patch.object(bq, 'MODEL_TURN', Script(GOOD)), contextlib.redirect_stdout(printed):
        code = ev.run_questions(cases, out_dir)
    with open(os.path.join(out_dir, 'questions.json'), encoding='utf-8') as fh:
        report = json.load(fh)
    said = printed.getvalue()
    check('--questions asks the pre-pass of each case and prints the round for reading',
          code == 0 and [r['case'] for r in report['cases']] == ['plain', 'not_a_method']
          and all(r['source'] == 'model' and r['usage']['input_tokens'] == 2400 for r in report['cases'])
          and 'asks    start_loads: Where should your squat' in said and '- I know my 5x5 weights' in said
          and 'known   progression: I add weight when I get every rep' in said, said[:400])
    check('with what it cost at the pre-pass model\'s price, and what a good round would have done',
          report['cost_usd'] == round(2 * (2400 * 2.0 + 300 * 10.0) / 1e6, 3)
          and report['cases'][0]['missed'] == ['did not see length as known', 'did not see easier_weeks as known']
          and report['cases'][1]['missed'] == ['asked something of a request that is no method'], report['cases'][0]['missed'])
    with mock.patch.object(bq, 'MODEL_TURN', Script(RuntimeError('down'))), contextlib.redirect_stdout(io.StringIO()):
        check('a pre-pass that fell back to the list fails the run', ev.run_questions(cases[:1], out_dir) == 1)


if __name__ == '__main__':
    test_list()
    test_without_a_model()
    test_pre_pass()
    test_pre_pass_fails()
    test_round_back()
    test_routes('--write' in sys.argv)
    test_eval_tool()
    print()
    if FAILURES:
        print(f'{len(FAILURES)} FAILED:')
        for f in FAILURES:
            print('  -', f)
        sys.exit(1)
    print('all build question checks passed')
