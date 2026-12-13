"""Flask REST API — bridges the frontend to the Python training engine."""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import tempfile
import threading
from collections import OrderedDict
from datetime import date as _date, datetime as _datetime, timedelta as _timedelta, timezone as _timezone

import yaml
from dotenv import load_dotenv
# This checkout's own .env, never a parent's: load_dotenv() with no path walks
# up the tree, and from a .claude/worktrees/ worktree it found the main
# checkout's production .env — a test or a dev server started there read and
# wrote the production database without being asked to.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))
# .env holds the production-shaped config (op inject < .env.template);
# .env.local, when present, layers local-dev values over it — local
# Postgres, no Supabase (auth bypass), FRONTEND_URL=localhost:5173.
# Same convention as Vite's frontend/.env.local. Neither is committed.
load_dotenv('.env.local', override=True)
from flask import Flask, jsonify, redirect, request

# Ensure src/ is importable when running from repo root
sys.path.insert(0, os.path.dirname(__file__))

from src import fit_import as _fit_import
from src import workout_ids as _workout_ids
from src import watch_spec as _watch_spec
from src import outcome_fields as _outcome_fields
from src import repeats as _repeats
from src import package_fidelity as _package_fidelity
from src import equipment as _equipment
from src import implements as _implements
from src import standards as _standards_mod
from src.analytics import benchmarks_data as _bd
from src import goals, loader, provenance
from src import blockers as _blockers
from src import session_icon as _session_icon
from src import session_blocks as _session_blocks
from src import phases
from src.phases import PhaseResolutionError
from src.similarity import compute_all_similarities
from src.generator import generate
from src import generator as _generator
from src.phase_calendar import compute_phase_from_date
from src.progression import calculate_load, ramps_for, rep_scheme_text
from src.training_contract import ContractError
from src.selector import populate_session
from src.validator import check_level_coverage, validate
from src.auth import require_auth
from flask import g

app = Flask(__name__)
app.json.sort_keys = False   # preserve insertion order (days Mon→Sun)


def _authoring_enabled() -> bool:
    """Whether the six ontology authoring routes may write.

    They append to and patch the YAML under data/ in the running process. They
    are on when AUTHORING_ENABLED is set, and in local development — no
    SUPABASE_URL means src.auth bypasses JWTs and every request is
    'local-dev-user', which is the only place in-app authoring (Dev Lab) is
    meant to run. Production leaves both unset and answers 403.
    """
    if os.environ.get('AUTHORING_ENABLED', '').strip().lower() in ('1', 'true', 'yes', 'on'):
        return True
    return not os.environ.get('SUPABASE_URL')


_SCHEMA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'docs', 'schemas')


# ── The package builder: who may use it ──────────────────────────────────────
# An athlete describes a method and a model writes the package (docs/roadmap.md
# item 21). PACKAGE_BUILDER says who: `off`; `dev` (the default) — accounts
# whose verified token carries the `dev` role; `all` — every signed-in athlete.
# Local dev (no SUPABASE_URL, every request `local-dev-user`) is allowed unless
# it is off. The model's key is a second condition for building, not for
# listing or removing what was built.
_BUILDER_MODES = ('off', 'dev', 'all')
from src import package_builder as _package_builder  # noqa: E402,F401  the worker's builder; the SDK loads with the first build


def _builder_mode() -> str:
    mode = os.environ.get('PACKAGE_BUILDER', '').strip().lower() or 'dev'
    return mode if mode in _BUILDER_MODES else 'dev'


def _builder_allowed() -> bool:
    """Whether the signed-in athlete may use the builder and keep methods of
    their own (call inside a require_auth view)."""
    mode = _builder_mode()
    if mode == 'off':
        return False
    if mode == 'all' or not os.environ.get('SUPABASE_URL'):
        return True
    from src import auth as _auth
    return _auth.has_role('dev')


def _builder_daily_limit() -> int:
    try:
        return max(0, int(os.environ.get('PACKAGE_BUILDER_DAILY_LIMIT', '5')))
    except ValueError:
        return 5


def _builder_availability() -> tuple[bool, str | None]:
    """(can a build start now, why not): `not_enabled` for this athlete, or
    `no_model_key` when the server has no key for the model."""
    if not _builder_allowed():
        return False, 'not_enabled'
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return False, 'no_model_key'
    return True, None


def require_builder(f):
    """Gate for an athlete's own packages and the builder. Stack it under
    require_auth: 403 `not_enabled` for an athlete it is not on for."""
    from functools import wraps

    @wraps(f)
    def wrapper(*args, **kwargs):
        if not _builder_allowed():
            return jsonify({'error': 'not_enabled', 'detail': 'Building your own methods is not available '
                            'for this account.'}), 403
        return f(*args, **kwargs)
    return wrapper


# Described sessions (src/session_composer.py, roadmap 30): its own switch, so
# it can be opened to every athlete without opening the method builder.
# SESSION_COMPOSER = off | dev (the default: the `dev` role) | all; local dev is
# allowed unless it is off. The model's key is a second condition.
def _composer_mode() -> str:
    mode = os.environ.get('SESSION_COMPOSER', '').strip().lower() or 'dev'
    return mode if mode in _BUILDER_MODES else 'dev'


def _composer_allowed() -> bool:
    mode = _composer_mode()
    if mode == 'off':
        return False
    if mode == 'all' or not os.environ.get('SUPABASE_URL'):
        return True
    from src import auth as _auth
    return _auth.has_role('dev')


def _composer_state(user_id: str) -> dict:
    """Whether the signed-in athlete can describe a session now, for the Add
    Session sheet: `{available, reason, daily, remaining}` — `reason` one of
    `not_enabled`, `no_model_key`, `daily_limit`."""
    from src import session_compose_store, session_composer
    daily = session_composer.daily_limit()
    if not _composer_allowed():
        return {'available': False, 'reason': 'not_enabled', 'daily': daily, 'remaining': 0}
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return {'available': False, 'reason': 'no_model_key', 'daily': daily, 'remaining': 0}
    remaining = max(0, daily - session_compose_store.count(user_id, _user_today(user_id)))
    return {'available': remaining > 0, 'reason': None if remaining else 'daily_limit',
            'daily': daily, 'remaining': remaining}


_COMPOSING: set = set()          # athletes with a described session in flight (one process: see CLAUDE.md)
_COMPOSING_LOCK = threading.Lock()


def require_methods(f):
    """Gate for what an athlete does with a method they hold — rename it,
    remove it, save one shared with them: no model is called, so it needs no
    builder role. 403 `not_enabled` only where athletes' own methods are off."""
    from functools import wraps

    @wraps(f)
    def wrapper(*args, **kwargs):
        if _builder_mode() == 'off':
            return jsonify({'error': 'not_enabled', 'detail': 'Your own methods are not available here.'}), 403
        return f(*args, **kwargs)
    return wrapper


def _schema_errors(kind: str, obj: dict) -> list[str]:
    """Validate an authored entity against docs/schemas/<kind>.schema.json —
    the contract tools/validate_entities.py enforces on the YAML, applied to
    the API before it writes. Returns human-readable error lines."""
    import jsonschema
    with open(os.path.join(_SCHEMA_DIR, f'{kind}.schema.json'), encoding='utf-8') as fh:
        schema = json.load(fh)
    validator = jsonschema.validators.validator_for(schema)(schema)
    errors = sorted(validator.iter_errors(obj), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in errors]


def _invalid(kind: str, errors: list[str]):
    return jsonify({'detail': f'{kind} does not match docs/schemas/{kind}.schema.json',
                    'errors': errors}), 422


def _packages_dir() -> str:
    """The packages folder the loader reads (TRAINING_PACKAGES_DIR in a test)."""
    return loader._PACKAGES_DIR


def _is_custom_package_path(path: str) -> bool:
    """Only the `custom` package is the API's to change: it creates there, and
    edits and deletes only there. An authored package is edited as files in a
    branch, where the gates, the baselines and its dossier check it
    (tools/add_package.py, docs/package-fidelity/README.md)."""
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(_packages_dir()))
    return rel.split(os.sep)[0] == 'custom'


_NOT_CUSTOM = ('only the custom package is edited through the API; an authored package is '
               'edited as YAML in a branch, where the gates check it')


def require_authoring(f):
    """Gate for the authoring routes. Stack it under require_auth so an
    unauthenticated caller gets 401 before a disabled server gets 403."""
    from functools import wraps

    @wraps(f)
    def wrapper(*args, **kwargs):
        if not _authoring_enabled():
            return jsonify({'detail': 'authoring is disabled on this server'}), 403
        return f(*args, **kwargs)
    return wrapper

_raw_origins = os.environ.get('FRONTEND_URL') or ''
_allowed_origins = set(o.strip() for o in _raw_origins.split(',') if o.strip()) or {'*'}

# Cloudflare Pages preview deployments use *.pages.dev subdomains that change per-commit.
# Allow any pages.dev origin so preview URLs work without Fly.io config changes.
_ALLOWED_ORIGIN_SUFFIXES = ('.pages.dev', '.pages.dev/')

def _origin_allowed(origin: str) -> bool:
    if not origin:
        return True
    if '*' in _allowed_origins or origin in _allowed_origins:
        return True
    return any(origin.endswith(s) for s in _ALLOWED_ORIGIN_SUFFIXES)

@app.before_request
def _handle_options():
    if request.method == 'OPTIONS':
        return app.make_default_options_response()

@app.after_request
def _cors(response):
    origin = request.headers.get('Origin', '')
    if _origin_allowed(origin):
        response.headers['Access-Control-Allow-Origin'] = origin or '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, PATCH'
        response.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type'
        response.headers['Access-Control-Max-Age'] = '600'
    return response


# A client that stops reading (a phone suspended mid-download) used to hold the
# only worker in sendall until gunicorn killed it at --timeout, 120 s later,
# with every other request — the watch's sync included — queued behind it. A
# send that makes no progress for this long now fails and frees the thread.
_SEND_TIMEOUT_S = 30


@app.before_request
def _bound_send():
    sock = request.environ.get('gunicorn.socket')
    if sock is None:
        return None
    try:
        import socket as _socket
        import struct as _struct
        sock.setsockopt(_socket.SOL_SOCKET, _socket.SO_SNDTIMEO,
                        _struct.pack('ll', _SEND_TIMEOUT_S, 0))
    except (OSError, AttributeError):
        pass
    return None


# The program envelope and the health snapshot run to megabytes of JSON; gzip
# shrinks them about tenfold, so they leave the socket before a stalling client
# can hold the thread. Never for a watch: whether Garmin's phone bridge
# decodes gzip for a Connect IQ request is not documented, and its payloads
# are small.
_GZIP_MIN_BYTES = 2048


@app.after_request
def _gzip(response):
    if (response.direct_passthrough or response.is_streamed
            or response.status_code < 200 or response.status_code >= 300
            or response.mimetype != 'application/json'
            or 'Content-Encoding' in response.headers
            or 'gzip' not in request.headers.get('Accept-Encoding', '').lower()
            or request.headers.get('Authorization', '').startswith('Bearer ciqdev_')):
        return response
    body = response.get_data()
    if len(body) < _GZIP_MIN_BYTES:
        return response
    import gzip as _gzip_mod
    response.set_data(_gzip_mod.compress(body, compresslevel=5))
    response.headers['Content-Encoding'] = 'gzip'
    response.headers['Content-Length'] = str(len(response.get_data()))
    response.vary.add('Accept-Encoding')
    return response

# The reference routes (philosophies, frameworks, archetypes, exercises, the
# Explore documents, the analytics specs…) are pure functions of the package
# files, which change only with a deploy or an authoring write. Each used to
# re-read every YAML file on every request, and Explore fires eight at once:
# on 2026-10-27 four threads each holding the parsed packages took the worker
# past 140 MB and the 256 MB machine killed it (the browser saw CORS errors —
# no answer came back at all). Now:
#
# - the Docker build answers every one of them (`build_static`, run by
#   tools/build_static_cache.py) into STATIC_BUILD_DIR — JSON, gzip and an
#   ETag per route — so the worker serves bytes and never parses a package
#   for them;
# - anything not built there (local dev, tests, a query the build did not
#   ask, every answer after an authoring write) is built once per process,
#   one build at a time (`_BUILD_LOCK`), so a burst cannot multiply memory;
# - a client that has the answer gets a 304.
#
# That is the shipped packages' answer, the same for everyone. An athlete with
# packages of their own (src/package_store.py) gets a variant built in their
# view, kept beside it in a small bounded store keyed by their overlay
# directory — which is named from their packages' revisions, so an install or
# a removal is a new key and nothing needs clearing — and marked private. The
# shared answers and the build are never touched by it; a route their
# packages do not change keeps the shared bytes.
_STATIC_LOCK = threading.Lock()
_BUILD_LOCK = threading.Lock()
_STATIC: dict[str, tuple[bytes, bytes, str]] = {}   # full path → (json, gzip, etag)
_STATIC_BUILD_DIR = os.environ.get('STATIC_BUILD_DIR') or None
_BUILT: dict | None = None   # the build's manifest: full path → {json, gz, etag}; {} once data changed
_USER_STATIC: 'OrderedDict[tuple[str, str], tuple[bytes, bytes, str]]' = OrderedDict()   # (overlay, full path) → answer
_USER_STATIC_MAX = 96
_USER_STATIC_MAX_BYTES = 12 * 1024 * 1024


def _built(key: str) -> tuple[bytes, bytes, str] | None:
    global _BUILT
    if _BUILT is None:
        _BUILT = {}
        if _STATIC_BUILD_DIR:
            try:
                with open(os.path.join(_STATIC_BUILD_DIR, 'manifest.json'), encoding='utf-8') as f:
                    _BUILT = json.load(f)
            except (OSError, ValueError) as exc:
                app.logger.warning('static build: no manifest in %s (%s); building on demand', _STATIC_BUILD_DIR, exc)
    entry = _BUILT.get(key)
    if not entry:
        return None
    try:
        with open(os.path.join(_STATIC_BUILD_DIR, entry['json']), 'rb') as f:
            body = f.read()
        with open(os.path.join(_STATIC_BUILD_DIR, entry['gz']), 'rb') as f:
            gz = f.read()
    except OSError:
        return None
    return body, gz, entry['etag']


def _pack(body: bytes) -> tuple[bytes, bytes, str]:
    import gzip as _gzip_mod
    import hashlib as _hashlib
    return body, _gzip_mod.compress(body, compresslevel=9), _hashlib.sha1(body).hexdigest()[:20]


def static_json(view):
    """Serve `view` from the build, else from memory after its first
    successful answer."""
    from functools import wraps

    def shared(key, *args, **kwargs):
        hit = _STATIC.get(key)
        if hit is None:
            with _BUILD_LOCK:
                hit = _STATIC.get(key) or _built(key)
                if hit is None:
                    with loader.overlay(None):
                        response = app.make_response(view(*args, **kwargs))
                    if response.status_code != 200 or response.mimetype != 'application/json':
                        return None, response
                    hit = _pack(response.get_data())
                with _STATIC_LOCK:
                    _STATIC[key] = hit
        return hit, None

    def own(overlay, key, *args, **kwargs):
        with _STATIC_LOCK:
            hit = _USER_STATIC.get((overlay, key))
            if hit is not None:
                _USER_STATIC.move_to_end((overlay, key))
                return hit, None
        with _BUILD_LOCK:
            with loader.overlay(overlay):
                response = app.make_response(view(*args, **kwargs))
        if response.status_code != 200 or response.mimetype != 'application/json':
            return None, response
        hit = _pack(response.get_data())
        common = _STATIC.get(key) or _built(key)
        if common is not None and common[2] == hit[2]:
            hit = common   # their packages do not change this route: the shared bytes, kept once
        with _STATIC_LOCK:
            _USER_STATIC[(overlay, key)] = hit
            total = sum(len(b) + len(z) for b, z, _ in _USER_STATIC.values())
            while len(_USER_STATIC) > _USER_STATIC_MAX or (total > _USER_STATIC_MAX_BYTES and len(_USER_STATIC) > 1):
                _, (b, z, _e) = _USER_STATIC.popitem(last=False)
                total -= len(b) + len(z)
        return hit, None

    @wraps(view)
    def wrapper(*args, **kwargs):
        key = request.full_path
        overlay = _own_overlay()
        hit, refused = own(overlay, key, *args, **kwargs) if overlay else shared(key, *args, **kwargs)
        if refused is not None:
            return refused
        body, gz, etag = hit
        if etag in request.if_none_match:
            response = app.response_class(status=304)
        elif ('gzip' in request.headers.get('Accept-Encoding', '').lower() and len(body) >= _GZIP_MIN_BYTES
              and not request.headers.get('Authorization', '').startswith('Bearer ciqdev_')):
            response = app.response_class(gz, mimetype='application/json')
            response.headers['Content-Encoding'] = 'gzip'
            response.vary.add('Accept-Encoding')
        else:
            response = app.response_class(body, mimetype='application/json')
        response.set_etag(etag)
        # Revalidate every time (the ETag makes that a 304): data changes with a deploy.
        response.headers['Cache-Control'] = 'private, no-cache' if overlay else 'no-cache'
        if overlay:
            response.vary.add('Authorization')
        return response
    return wrapper


def _own_overlay() -> str | None:
    """The asker's overlay when they have packages of their own, else None
    (nobody signed in, no package, or the store cannot be read)."""
    from src import auth as _auth
    from src import package_store
    user_id = _auth.optional_user_id()
    return package_store.overlay_for(user_id) if user_id else None


_AUTHORING_PREFIXES = ('/api/exercises', '/api/archetypes', '/api/modalities', '/api/frameworks')


@app.after_request
def _package_data_changed(response):
    """An authoring write changed the package files: drop every answer built
    from them, so the next read sees the change."""
    if (request.method in ('POST', 'PUT', 'DELETE', 'PATCH') and 200 <= response.status_code < 300
            and request.path.startswith(_AUTHORING_PREFIXES)):
        clear_static_cache()
    return response


def clear_static_cache() -> None:
    """Forget every reference answer — the build's too, which no longer
    matches the files."""
    global _BUILT
    with _STATIC_LOCK:
        _STATIC.clear()
        _USER_STATIC.clear()
        _BUILT = {}
    invalidate_package_data()


def invalidate_package_data() -> None:
    """The packages changed (an authoring write, a package installed or
    removed): forget every answer any module computed from them, in every
    view — the one call. The modules keep such answers per view
    (loader.view_store, loader.scoped_cache), never in a global of their own."""
    loader.invalidate_package_data()
    _watch_spec.vocabulary.cache_clear()


def _static_paths() -> list[str]:
    """Every reference answer the clients load: what the build writes."""
    from src import explore_philosophy
    return (['/api/philosophies', '/api/frameworks', '/api/archetypes', '/api/exercises', '/api/modalities',
             '/api/explore/links', '/api/philosophies/glance', '/api/analytics/specs', '/api/analytics/vocabulary',
             '/api/similarity', '/api/standards', '/api/standards?sex=male', '/api/standards?sex=female',
             '/api/constraints/equipment-profiles', '/api/constraints/injury-flags', '/api/equipment', '/api/icons', '/api/ontology']
            + [f"/api/philosophies/{g['id']}/describe" for g in explore_philosophy.glance_all()])


def build_static(out_dir: str) -> dict:
    """Answer every reference route and write each answer to `out_dir` with a
    manifest (the Docker build; tools/build_static_cache.py). Raises on any
    route that does not answer 200, so a broken package fails the build
    instead of the first visitor."""
    import hashlib as _hashlib
    os.makedirs(out_dir, exist_ok=True)
    client = app.test_client()
    for path in _static_paths():
        resp = client.get(path)
        if resp.status_code != 200:
            raise RuntimeError(f'{path} answered {resp.status_code}')
    manifest = {}
    for key, (body, gz, etag) in sorted(_STATIC.items()):
        name = _hashlib.sha1(key.encode()).hexdigest()[:16]
        with open(os.path.join(out_dir, f'{name}.json'), 'wb') as f:
            f.write(body)
        with open(os.path.join(out_dir, f'{name}.json.gz'), 'wb') as f:
            f.write(gz)
        manifest[key] = {'json': f'{name}.json', 'gz': f'{name}.json.gz', 'etag': etag}
    with open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    return manifest


_DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_yaml(path: str) -> dict:
    with open(path, encoding='utf-8') as f:
        return loader.safe_load(f)


_EXERCISE_LIST_KEYS = ('modality', 'equipment', 'movement_patterns', 'requires', 'unlocks',
                       'contraindicated_with', 'sources')


def _all_exercises() -> list[dict]:
    global_index, _ = loader.load_all_exercises()
    media = loader.load_exercise_media()
    result = []
    for ex in global_index.values():
        ex = dict(ex)
        if isinstance(ex.get('sources'), str):
            ex['sources'] = [ex['sources']]
        # The clients read these as always present; 155 exercises (most of
        # Horsemen's named-workout movements) declare no progressions, and the
        # web's Explore crashed on Object.keys(null).
        for key in _EXERCISE_LIST_KEYS:
            if ex.get(key) is None:
                ex[key] = []
        if ex.get('progressions') is None:
            ex['progressions'] = {}
        if ex['id'] in media:
            ex.update(media[ex['id']])
        result.append(ex)
    return sorted(result, key=lambda e: e.get('id', ''))


def _all_modalities() -> list[dict]:
    return sorted(loader.load_all_modalities().values(), key=lambda m: m.get('id', ''))


def _equipment_profiles() -> list[dict]:
    return loader.load_equipment_profiles()


# Similarity cache — computed once at first request (lazy, not blocking startup),
# by one thread: the four serving threads would otherwise each build it.
_similarity_lock = threading.Lock()

def _get_similarity() -> dict:
    with _similarity_lock:
        store = loader.view_store('api.similarity')
        if 'matrix' not in store:
            philosophies = loader.load_philosophies()
            frameworks   = loader.load_all_frameworks()
            modalities   = loader.load_all_modalities()
            archetypes   = loader.load_all_archetypes()
            exercises, _ = loader.load_all_exercises()
            store['matrix'] = compute_all_similarities(
                philosophies, frameworks, modalities, archetypes, exercises
            )
        return store['matrix']


def _injury_flags() -> list[dict]:
    return list(loader.load_injury_flags().values())


# Bumped when a cached analytics document's *shape* changes, so a snapshot
# written by the previous code (missing the new keys) is recomputed once
# instead of being served until its inputs happen to change.
_ANALYTICS_SHAPE = 'progress-tab-1'


def _standards_digest_key(performance: dict) -> list:
    from src.standards import digest_key
    return digest_key(performance)


def _all_benchmarks(sex: str = 'male') -> list[dict]:
    """Every standard in the client shape — now with the fields it never got.

    Delegates to src/analytics/benchmarks_data.py, which keeps `sources`,
    `goal_relevance`, `domain`, `metric_type` and the female values that this
    used to drop. `sources` is the only authored link from a standard to a
    philosophy, and program analytics is built on it.
    """
    from src.analytics import benchmarks_data as _bd
    return [_bd.to_client(b, sex) for b in _bd.load_benchmarks()]


def _week_volume(week_data: dict) -> dict:
    """Compute volume metrics for one week (for volume_summary)."""
    strength_mods   = {'max_strength', 'power', 'relative_strength', 'strength_endurance'}
    cardio_mods     = {'aerobic_base', 'anaerobic_intervals', 'mixed_modal_conditioning'}
    durability_mods = {'durability'}
    mobility_mods   = {'mobility', 'movement_skill'}

    strength_sets = strength_minutes = cond_min = dur_min = mob_min = total_min = 0

    for day_sessions in week_data['schedule'].values():
        for session in day_sessions:
            modality = session.get('modality', '')
            arch = session.get('archetype') or {}

            # Prefer computed duration from exercise loads (reflects week-by-week progression);
            # fall back to the static YAML estimate only when no loads are present.
            # Once for each of the rounds of blocks a slot is in (src/repeats.py).
            computed_dur = sum(
                ea.get('load', {}).get('duration_minutes', 0) * _repeats.rounds_of(ea.get('load'))
                for ea in session.get('exercises', [])
                if not ea.get('meta') and ea.get('load')
            )
            arch_duration = computed_dur if computed_dur > 0 else (arch.get('duration_estimate_minutes', 0) or 0)
            total_min += arch_duration

            if modality in strength_mods:
                sets_counted = sum(
                    ea['load']['sets'] * _repeats.rounds_of(ea['load'])
                    for ea in session.get('exercises', [])
                    if not ea.get('meta') and ea.get('load') and 'sets' in ea['load']
                )
                strength_sets += sets_counted
                if sets_counted == 0 and computed_dur > 0:
                    # time-domain strength session (e.g. KB pentathlon, breathing ladder)
                    strength_minutes += computed_dur
            elif modality in cardio_mods:
                cond_min += arch_duration
            elif modality in durability_mods:
                dur_min += arch_duration
            elif modality in mobility_mods:
                mob_min += arch_duration

    return {
        'week_number':      week_data['week_number'],
        'strength_sets':    strength_sets,
        'strength_minutes': strength_minutes,
        'cond_minutes':     cond_min,
        'dur_minutes':      dur_min,
        'mob_minutes':      mob_min,
        'total_minutes':    total_min,
    }


def _clean_exercise_assignment(ea: dict) -> dict:
    """Strip internal fields; return what the frontend expects."""
    load = dict(ea.get('load') or {})
    # Surface load_note at the assignment level so the frontend can render it per-exercise
    load_note = load.pop('load_note', None)
    slot = ea.get('slot') or {}
    return {
        'exercise':    ea.get('exercise'),
        'load':        load,
        'slot_role':   ea.get('slot_role'),
        'slot_type':   slot.get('slot_type'),
        'rest_sec':    slot.get('rest_sec'),
        'meta':        bool(ea.get('meta')),
        'injury_skip': bool(ea.get('injury_skip')),
        # Unfilled because the philosophy's packages own nothing for this slot,
        # as opposed to equipment or level ruling everything out.
        'coverage_gap': bool(ea.get('coverage_gap')),
        'equipment_gap': bool(ea.get('equipment_gap')),
        'gap_reason':   ea.get('gap_reason'),
        # What emptied the slot, named: {cause, exercise, needs | flags |
        # requires} (selector._explain_unfilled); absent on a filled slot.
        **({'blocked_by': ea['blocked_by']} if ea.get('blocked_by') else {}),
        'substituted_for': ea.get('substituted_for'),
        # The injury flag whose `modified_exercises` gave the substitute.
        **({'substituted_by_flag': ea['substituted_by_flag']} if ea.get('substituted_by_flag') else {}),
        'error':       ea.get('error'),
        'load_note':   load_note,
        'notes':       slot.get('notes'),
        # Links an amrap_movement component to the amrap slot it belongs to.
        # Without it these render as separate sequential exercises instead of
        # as the movements of one AMRAP.
        'parent_slot_role': slot.get('parent_slot_role'),
        'skip_exercise':    bool(slot.get('skip_exercise')),
        # The standard this slot measures ({id, result}), when it is a test's
        # scored slot (src/standard_tests.py); absent otherwise.
        **({'standard': ea['standard']} if ea.get('standard') else {}),
        # Done scaled to the athlete's level (src/level_scaling.py): the
        # written movement it stands for and why ('level' or 'constraint'),
        # and the standard a scaled benchmark no longer measures.
        **({'scaled_from': ea['scaled_from'], 'scaled_from_name': ea.get('scaled_from_name') or ea['scaled_from'],
            'scale_cause': ea.get('scale_cause')} if ea.get('scaled_from') else {}),
        **({'scaled_standard': ea['scaled_standard']} if ea.get('scaled_standard') else {}),
    }


def _lane_phase_summary(weeks: list, goal: dict | None) -> dict:
    """A composed program's phase summary per track, as `{lane_phase_summary}`
    to spread into a program; {} for one track."""
    from src import phase_summary
    if not (goal or {}).get('tracks'):
        return {}
    try:
        return {'lane_phase_summary': phase_summary.build_lanes(weeks, goal)}
    except Exception as err:
        app.logger.warning('lane phase_summary failed: %s', err)
        return {}


def _phase_summary(weeks: list, goal: dict | None) -> list:
    """How sessions and exercises change phase to phase (src/phase_summary.py).

    Derived from the weeks, never stored (db.save_user_program strips it),
    and never allowed to fail a response.
    """
    from src import phase_summary
    try:
        return phase_summary.build(weeks, goal)
    except Exception as err:  # a malformed legacy program must still load
        app.logger.warning('phase_summary failed: %s', err)
        return []


def _transform_program(raw: dict, goal: dict, constraints: dict, validation) -> dict:
    """Convert the engine's dict output to the GeneratedProgram shape the frontend expects."""
    weeks = []
    for wk in raw.get('weeks', []):
        # Remap integer day keys to day names
        named_schedule: dict[str, list] = {}
        for day_int, sessions in sorted(wk['schedule'].items()):
            day_name = _DAY_NAMES[day_int - 1] if 1 <= day_int <= 7 else f'Day {day_int}'
            named_sessions = []
            for session in sessions:
                named_sessions.append({
                    'modality':  session.get('modality'),
                    'archetype': session.get('archetype'),
                    'is_deload': session.get('is_deload', wk.get('is_deload', False)),
                    **({'modules': session['modules']} if session.get('modules') else {}),
                    'provenance': session.get('provenance'),
                    # The modality this session was scheduled in place of,
                    # when the package had no archetype for it in this phase
                    # at this level (generator._resolve_session); absent
                    # otherwise.
                    **({'substituted_for': session['substituted_for']}
                       if session.get('substituted_for') else {}),
                    # Level or phase: why no archetype of `substituted_for` fit.
                    **({'substitution_cause': session['substitution_cause']}
                       if session.get('substitution_cause') else {}),
                    # The equipment its archetype asks for that the athlete
                    # lacks; it runs scaled (generator._resolve_session pass 2).
                    **({'equipment_scaled': session['equipment_scaled']}
                       if session.get('equipment_scaled') else {}),
                    # A session no archetype could fill says why.
                    **({'error': session['error']}
                       if session.get('error') and not session.get('archetype') else {}),
                    # A test of the phase's standards, put in place of a
                    # session of `in_place_of` (src/generator._plan_week_tests).
                    **({'test': session['test']} if session.get('test') else {}),
                    # A stretched contract program's session: the written week
                    # and day it was built for (src/schedule_fit.relay).
                    **({'written': session['written']} if session.get('written') else {}),
                    # A templated day (src/week_template.py): its category, the
                    # named workouts it does and the warm-up that opens it.
                    **{k: session[k] for k in ('category', 'category_name', 'pieces', 'warm_up', 'cool_down', 'light')
                       if session.get(k)},
                    # A composed program's track for this session, and its
                    # phase and framework (src/composition.py); absent alone.
                    **{k: session[k] for k in ('lane_key', 'track_id', 'phase', 'phase_id', 'framework',
                                               'week_in_phase')
                       if session.get('lane_key') and session.get(k) is not None},
                    'exercises': [
                        _clean_exercise_assignment(ea)
                        for ea in session.get('exercises', [])
                    ],
                    # Was computed by the generator and dropped here, so the
                    # SessionDetail view that renders it never received any.
                    'complementary_work': session.get('complementary_work', []),
                })
            named_schedule[day_name] = named_sessions

        week_out = {
            'week_number':   wk['week_number'],
            'week_in_phase': wk['week_in_phase'],
            'phase':         wk['phase'],          # the phase kind
            'is_deload':     wk.get('is_deload', False),
            'framework':     wk.get('framework'),
            'schedule':      named_schedule,
        }
        # The philosophy's own phase: id and display name, and the track.
        for key in ('phase_id', 'phase_name', 'track_id', 'tests_skipped', 'lanes'):
            if wk.get(key):
                week_out[key] = wk[key]
        weeks.append(week_out)

    volume_summary = []
    for raw_wk in raw.get('weeks', []):
        volume_summary.append(_week_volume(raw_wk))

    return {
        'goal':           goal,
        'constraints':    constraints,
        'validation':     {
            'feasible': validation.feasible,
            'errors':   validation.errors,
            'warnings': validation.warnings,
            'info':     validation.info,
        },
        # Each session's workout icon (src/session_icon.py); derived on read,
        # never stored.
        'weeks':          _session_blocks.with_blocks(_session_icon.with_icons(weeks)),
        'volume_summary': volume_summary,
        'phase_summary':  _phase_summary(weeks, goal),
        **_lane_phase_summary(weeks, goal),
        # What the constraints held back, counted once for both clients
        # (src/blockers.held_back); derived from the weeks, never stored.
        'held_back':      _blockers.held_back(weeks),
        'compromises':    raw.get('compromises', []),
        'coverage_report': raw.get('coverage_report'),
        **{k: raw[k] for k in ('training_contract', 'module_state', 'composition', 'schedule_fit', 'written_weeks') if k in raw},
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get('/api/exercises')
@static_json
def get_exercises():
    return jsonify(_all_exercises())


@app.get('/api/exercises/<ex_id>/media')
def get_exercise_media(ex_id: str):
    # In the asker's view: a method's own exercise_media.yaml answered {} here.
    with loader.overlay(_own_overlay()):
        entry = loader.load_exercise_media().get(ex_id)
    return jsonify(entry or {}), 200


@app.get('/api/modalities')
@static_json
def get_modalities():
    return jsonify(_all_modalities())


@app.post('/api/modalities')
@require_auth
@require_authoring
def create_modality():
    body = request.get_json(silent=True) or {}
    if not body.get('id') or not body.get('name'):
        return jsonify({'detail': 'id and name are required'}), 400
    if body.get('recovery_cost') not in ('high', 'medium', 'low'):
        return jsonify({'detail': 'recovery_cost must be high, medium, or low'}), 400
    errors = _schema_errors('modality', body)
    if errors:
        return _invalid('modality', errors)
    existing_ids = {m['id'] for m in _all_modalities()}
    if body['id'] in existing_ids:
        return jsonify({'detail': f"Modality id '{body['id']}' already exists"}), 409
    path = os.path.join(_DATA_DIR, 'commons', 'modalities', f"{body['id']}.yaml")
    with open(path, 'w', encoding='utf-8') as f:
        yaml.dump(body, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    return jsonify(body), 201


@app.get('/api/equipment')
@static_json
def get_equipment():
    return jsonify(loader.load_equipment())


@app.get('/api/icons')
@static_json
def get_icons():
    """The session workout icons as paths (src/session_icon.served): a client
    that draws them shows an icon added to the vocabulary without a release."""
    return jsonify(_session_icon.served())


@app.get('/api/constraints/equipment-profiles')
@static_json
def get_equipment_profiles():
    return jsonify(_equipment_profiles())


@app.get('/api/constraints/injury-flags')
@static_json
def get_injury_flags():
    return jsonify(_injury_flags())


@app.get('/api/standards')
@app.get('/api/benchmarks')
@static_json
def get_benchmarks():
    """The standards. `?sex=female|male` picks the tables; the default is the
    male set, which is what every client got before the profile could say.
    `/api/benchmarks` is the old name, kept for installed builds."""
    sex = (request.args.get('sex') or '').lower()
    return jsonify(_all_benchmarks(sex if sex in ('male', 'female') else 'male'))


@app.get('/api/frameworks')
@static_json
def get_frameworks():
    fw_dict = loader.load_all_frameworks()
    return jsonify(sorted(fw_dict.values(), key=lambda fw: fw.get('id', '')))


@app.get('/api/philosophies')
@static_json
def get_philosophies():
    philosophies = loader.load_philosophies()
    from src.training_contract import load_contract
    exercises, _ = loader.load_all_exercises()
    for philosophy in philosophies:
        for track in philosophy.get('tracks', []):
            contract = load_contract(philosophy['id'], track['id'])
            if contract:
                track['entry_requirements'] = {
                    'training_levels': contract['training_levels'],
                    # A module that waits for its movements (`when_mastered`:
                    # Wildman's snatch) is no entry requirement.
                    'mastered_exercises': sorted({eid for m in contract['modules'] if not m.get('when_mastered')
                                                  for eid in m.get('requires_mastery', [])}),
                    # Less what the contract seeds for the level: General Practice
                    # counts an intermediate's clean and press as known, and both
                    # builders asked for them anyway.
                    'mastered_exercises_by_level': {level: sorted({eid for m in contract['modules']
                        if level in m['training_levels'] and not m.get('when_mastered')
                        for eid in m.get('requires_mastery', [])}
                        - set((contract.get('level_seeds') or {}).get(level) or []))
                        for level in contract['training_levels']},
                    # Each required movement's name, for the builders' "I can
                    # perform …" (they once stripped one package's id prefix).
                    'exercise_names': {eid: (exercises.get(eid) or {}).get('name', eid)
                                       for m in contract['modules'] for eid in m.get('requires_mastery', [])},
                    # What the track's loaded blocks are done with and how
                    # many matching ones it needs (src/implements.py); the
                    # builders confirm `<equipment>_count`. `kettlebell_count`
                    # is the same for a kettlebell track, for installed builds.
                    'implements': [{'equipment': imp['equipment'], 'count': imp['count'],
                                    'countKey': _implements.count_key(imp['equipment']),
                                    'number': _implements.number(imp['count']),
                                    'plural': _implements.plural_label(imp['equipment'])}
                                   for imp in [contract.get('implement')] if imp and imp['count'] > 1],
                    'kettlebell_count': _implements.requirement(contract).get('kettlebell_count', 1),
                    # Lifts the athlete may start from a weight they last made
                    # (`starting_loads_kg`); left empty, the first session
                    # works up to one. Optional — never a requirement.
                    'starting_loads': [{'id': lift, 'name': (exercises.get(lift) or {}).get('name', lift)}
                                       for m in contract['modules']
                                       if m['progression']['model'] == 'load_per_exposure'
                                       for lift in m['progression'].get('lifts') or {}],
                    # Choices the athlete makes for the track (Wildman's swing
                    # minutes), each with its default; the builders ask and send
                    # the answer as `contract_options` ({option id: choice id}).
                    'options': [{'id': o['id'], 'label': o['label'], 'default': o['default'],
                                 'choices': [{'id': c['id'], 'label': c['label'],
                                              **({'description': c['description']} if c.get('description') else {})}
                                             for c in o['choices']]}
                                for o in contract.get('options') or []],
                }
        # A track the app made up rather than the source (an invention whose
        # implemented_by is the track itself: Wildman's Codex tracks): the
        # builders label it, so nobody takes it for the method's own program.
        record = _package_fidelity.load(philosophy['id'])
        inventions = {i['id']: i['text'] for i in (record or {}).get('inventions') or []}
        for track in philosophy.get('tracks', []):
            inv = _package_fidelity.invented_track(record, track['id'])
            if inv:
                track['invention'] = {'id': inv, 'text': inventions.get(inv, '')}
    # The asker's own methods say so (Explore lists them first, marked Yours);
    # a shipped philosophy carries no key, so the shared answer is unchanged.
    own = set(loader.overlay_packages())
    for philosophy in philosophies:
        if philosophy['id'] in own:
            philosophy['own'] = True
    return jsonify(philosophies)


@app.get('/api/philosophies/glance')
@static_json
def philosophies_glance():
    """Every philosophy's comparable facts — weeks, days, minutes, levels,
    equipment, modality mix, intensity, each track and phase in numbers
    (src/explore_philosophy.glance): Explore's landing and comparing. Static
    data — no user; built once per process."""
    from src import explore_philosophy
    return jsonify(explore_philosophy.glance_all())


@app.get('/api/philosophies/compare')
def compare_philosophies():
    """Two or three philosophies side by side (`?ids=a,b[,c]`): each one's
    glance, what they share and what only one has, and how alike each pair
    is (src/explore_compare.py). Static data — no user; built per request,
    since it is set work over cached glances."""
    from src import explore_compare
    # In the asker's view, so their own method compares like any other (it
    # answered 404 for one: no overlay was named here).
    with loader.overlay(_own_overlay()):
        try:
            doc = explore_compare.compare(explore_compare.parse_ids(request.args.get('ids')))
        except explore_compare.CompareError as err:
            return jsonify({'detail': str(err)}), err.status
        return jsonify(doc)


@app.post('/api/philosophies/<philosophy_id>/for-me')
@require_auth
def philosophy_for_me(philosophy_id):
    """The comparison's "for you": one philosophy's track (`track_id`, else
    its primary) generated for its full length against the athlete's stored
    profile (src/profile_constraints.py; `constraints` in the body overrides
    it), never saved, and summarised (explore_compare.for_athlete) — days,
    sessions and minutes a week, intensity, what the profile held back, the
    equipment it lacks, or why it cannot run at all. One philosophy a request,
    so a comparison fills column by column; a heavy run (429 while another is
    in flight), its answer kept ten minutes."""
    import copy as _copy
    from src import explore_compare, profile_constraints, training_contract
    from src.explore_philosophy import _loaded, glance_all
    body = request.get_json(silent=True) or {}
    glance = next((x for x in glance_all() if x['id'] == philosophy_id), None)
    if glance is None:
        return jsonify({'detail': f'Unknown philosophy: {philosophy_id}'}), 404
    track = explore_compare.track_for(glance, body.get('track_id'))
    if track is None:
        return jsonify({'detail': f"{glance['name']} has no track '{body.get('track_id')}'"}), 404
    try:
        from src.db import get_user_profile
        profile = get_user_profile(g.user_id) or {}
    except Exception:
        profile = {}
    constraints, custom, assumed = profile_constraints.from_profile(profile)
    override = body.get('constraints') if isinstance(body.get('constraints'), dict) else {}
    constraints.update(override)
    assumed = [a for a in assumed if a['key'] not in override
               and not (a['key'] == 'schedule' and {'weekly_schedule', 'days_per_week'} & override.keys())]
    try:
        contract = training_contract.load_contract(philosophy_id, track['id'])
    except training_contract.ContractError:
        contract = None
    names = {i: e.get('name') or i for i, e in _loaded()['exercises'].items()}
    assumed += profile_constraints.with_contract_entry(constraints, contract, names)
    generate_body = {'philosophy_id': philosophy_id, 'track_id': track['id'],
                     'num_weeks': explore_compare.weeks_for(track),
                     'constraints': constraints, 'custom_injury_flags': custom}

    def run(b):
        program, status = _generated_json(_generate_program_inner(_copy.deepcopy(b)))
        if status != 200:
            return program, status
        used = (program.get('constraints') or {}).get('equipment')
        return explore_compare.for_athlete(program, glance, track, assumed, used), 200

    out, status = _heavy_run('for_me', generate_body, run, cache=True)
    return jsonify(out), status


@app.get('/api/philosophies/<philosophy_id>/profile-effects')
@static_json
def philosophy_profile_effects(philosophy_id):
    """How each profile choice bears on one track, before anything is
    generated (src/profile_effects.py): every implement `essential | used |
    unused`, every injury flag `blocks | changes | none`, the levels, the days
    and minutes it is written for — each with the server's sentence. `?track=`
    (else the primary track) and `?level=` (a contract's modules differ by
    level). Static data, no user; tools/check_refusals.py holds it to what the
    generator then does."""
    from src import profile_effects
    doc = profile_effects.effects(philosophy_id, request.args.get('track') or None,
                                  request.args.get('level') or None)
    if doc is None:
        return jsonify({'error': f'Unknown philosophy or track: {philosophy_id}'}), 404
    return jsonify(doc)


@app.get('/api/philosophies/<philosophy_id>/describe')
@static_json
def describe_philosophy(philosophy_id):
    """Explore ▸ Philosophies' page as the package writes it: tracks and each
    phase's week from what builds it (contract, template, framework), the
    rules of its fidelity record, every session with the exercises the
    selector can give each slot (src/explore_philosophy.py). Static data —
    no user; built once per process."""
    from src import explore_philosophy
    doc = explore_philosophy.describe(philosophy_id)
    if doc is None:
        return jsonify({'error': f'Unknown philosophy: {philosophy_id}'}), 404
    return jsonify(doc)


@app.get('/api/archetypes')
@static_json
def get_archetypes():
    # Each with its `blocks` (src/session_blocks.py): the slots grouped into
    # what opens the session, what repeats and what closes it.
    return jsonify([{**a, 'blocks': _session_blocks.for_archetype(a)}
                    for a in sorted(loader.load_all_archetypes(), key=lambda a: a.get('id', ''))])


@app.get('/api/ontology')
@static_json
def get_ontology():
    """Lightweight static graph of the full ontology for heatmap visualization."""
    # Philosophies
    philosophies = []
    for p in loader.load_philosophies():
        philosophies.append({'id': p['id'], 'name': p.get('name', p['id'])})

    # Frameworks (with source_philosophy + modality links)
    frameworks = []
    for fw in sorted(loader.load_all_frameworks().values(), key=lambda f: f.get('id', '')):
        frameworks.append({
            'id': fw['id'],
            'name': fw.get('name', fw['id']),
            'source_philosophy': fw.get('source_philosophy'),
            'sessions_per_week_keys': list(fw.get('sessions_per_week', {}).keys()),
        })

    # Modalities
    modalities = []
    for m in sorted(loader.load_all_modalities().values(), key=lambda m: m.get('id', '')):
        modalities.append({'id': m['id'], 'name': m.get('name', m['id'])})

    # Archetypes — include slot exercise_filter so the heatmap can reflect actual selection logic
    archetypes = []
    for arch in loader.load_all_archetypes():
        slots = []
        for slot in arch.get('slots', []):
            ef = slot.get('exercise_filter') or {}
            slots.append({
                'role': slot.get('role', ''),
                'skip_exercise': bool(slot.get('skip_exercise', False)),
                'exercise_filter': {
                    'movement_pattern': ef.get('movement_pattern'),
                    'category': ef.get('category'),
                },
            })
        archetypes.append({
            'id': arch['id'],
            'name': arch.get('name', arch['id']),
            'modality': arch.get('modality'),
            'slots': slots,
        })
    archetypes.sort(key=lambda a: a['id'])

    # Exercises — include movement_patterns for slot-filter matching in heatmap
    exercises = []
    all_ex_index, _ = loader.load_all_exercises()
    for ex in sorted(all_ex_index.values(), key=lambda e: e['id']):
        mod = ex.get('modality', [])
        if isinstance(mod, str):
            mod = [mod]
        exercises.append({
            'id': ex['id'],
            'name': ex.get('name', ex['id']),
            'category': ex.get('category'),
            'modality': mod,
            'movement_patterns': ex.get('movement_patterns', []),
            '_package': ex.get('_package'),
            '_packages': ex.get('_packages', []),
        })

    return jsonify({
        'philosophies': philosophies,
        'frameworks': frameworks,
        'modalities': modalities,
        'archetypes': archetypes,
        'exercises': exercises,
    })


@app.get('/api/explore/links')
@static_json
def get_explore_links():
    """How Explore's levels connect, for each detail's "Leads into it" and
    "Follows from it": the movements, and every link between neighbouring
    levels with the selector's own slot rule (src/explore_links.py). Static
    data, built once like the similarity scores."""
    store = loader.view_store('api.explore_links')
    if 'links' not in store:
        from src import explore_links
        store['links'] = explore_links.build_from_loader()
    return jsonify(store['links'])


@app.get('/api/similarity')
@static_json
def get_similarity():
    """Pairwise likeness scores for all ontology categories.

    Returns {category: {ids, scores, top}}: every pair's score once (the upper
    triangle, ``similarity._category``) and each item's nearest peers with
    {score, primary, secondary}. Pre-computed on first call.
    """
    return jsonify(_get_similarity())


@app.post('/api/exercises')
@require_auth
@require_authoring
def create_exercise():
    body = request.get_json(silent=True) or {}
    if not body.get('id') or not body.get('name'):
        return jsonify({'detail': 'id and name are required'}), 400
    errors = _schema_errors('exercise', body)
    if errors:
        return _invalid('exercise', errors)
    existing_ids = {ex['id'] for ex in _all_exercises()}
    if body['id'] in existing_ids:
        return jsonify({'detail': f"Exercise id '{body['id']}' already exists"}), 409
    custom_pkg_dir = os.path.join(_packages_dir(), 'custom')
    os.makedirs(custom_pkg_dir, exist_ok=True)
    custom_path = os.path.join(custom_pkg_dir, 'exercises.yaml')
    if os.path.exists(custom_path):
        data = _load_yaml(custom_path) or {'exercises': []}
    else:
        data = {'exercises': []}
    data['exercises'].append(body)
    with open(custom_path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    return jsonify(body), 201


def _find_exercise_file_and_index(ex_id: str):
    """Return (path, index, data) for an exercise by id, or (None, None, None):
    the custom package's copy first — an id may be declared by several
    packages, and only that copy is the API's to change."""
    paths = sorted(glob.glob(os.path.join(_packages_dir(), '*', 'exercises.yaml')))
    paths.sort(key=lambda p: not _is_custom_package_path(p))
    for path in paths:
        data = _load_yaml(path) or {}
        for i, ex in enumerate(data.get('exercises', [])):
            if ex.get('id') == ex_id:
                return path, i, data
    return None, None, None


@app.put('/api/exercises/<ex_id>')
@require_auth
@require_authoring
def update_exercise(ex_id: str):
    body = request.get_json(silent=True) or {}
    path, idx, data = _find_exercise_file_and_index(ex_id)
    if path is None:
        return jsonify({'detail': f"Exercise '{ex_id}' not found"}), 404
    if not _is_custom_package_path(path):
        return jsonify({'detail': _NOT_CUSTOM}), 403
    merged = {**data['exercises'][idx], **{k: v for k, v in body.items() if k != 'id'}}
    errors = _schema_errors('exercise', merged)
    if errors:
        return _invalid('exercise', errors)
    data['exercises'][idx] = merged
    with open(path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    return jsonify(data['exercises'][idx]), 200


@app.delete('/api/exercises/<ex_id>')
@require_auth
@require_authoring
def delete_exercise(ex_id: str):
    """Removes an exercise the API created (the `custom` package only)."""
    path, idx, data = _find_exercise_file_and_index(ex_id)
    if path is None:
        return jsonify({'detail': f"Exercise '{ex_id}' not found"}), 404
    if not _is_custom_package_path(path):
        return jsonify({'detail': _NOT_CUSTOM}), 403
    del data['exercises'][idx]
    with open(path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    return jsonify({'deleted': ex_id}), 200


def _find_archetype_file(arch_id: str) -> str | None:
    """Return the YAML file path for an archetype by id, or None."""
    for path in glob.glob(
        os.path.join(_packages_dir(), '*', 'archetypes', '**', '*.yaml'),
        recursive=True,
    ):
        try:
            data = _load_yaml(path)
            if data.get('id') == arch_id:
                return path
        except Exception:
            continue
    return None


@app.put('/api/archetypes/<arch_id>')
@require_auth
@require_authoring
def update_archetype(arch_id: str):
    body = request.get_json(silent=True) or {}
    path = _find_archetype_file(arch_id)
    if not path:
        return jsonify({'detail': f"Archetype '{arch_id}' not found"}), 404
    if not _is_custom_package_path(path):
        return jsonify({'detail': _NOT_CUSTOM}), 403
    data = _load_yaml(path)
    merged = {**data, **{k: v for k, v in body.items() if v is not None}}
    errors = _schema_errors('archetype', merged)
    if errors:
        return _invalid('archetype', errors)
    with open(path, 'w', encoding='utf-8') as f:
        yaml.dump(merged, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    _watch_spec.clear_cache()
    return jsonify(merged), 200


@app.delete('/api/archetypes/<arch_id>')
@require_auth
@require_authoring
def delete_archetype(arch_id: str):
    """Removes an archetype the API created (the `custom` package only)."""
    path = _find_archetype_file(arch_id)
    if not path:
        return jsonify({'detail': f"Archetype '{arch_id}' not found"}), 404
    if not _is_custom_package_path(path):
        return jsonify({'detail': _NOT_CUSTOM}), 403
    os.remove(path)
    _watch_spec.clear_cache()
    return jsonify({'deleted': arch_id}), 200


@app.put('/api/frameworks/<fw_id>')
@require_auth
@require_authoring
def update_framework(fw_id: str):
    body = request.get_json(silent=True) or {}
    matches = glob.glob(os.path.join(_packages_dir(), '*', 'frameworks', f'{fw_id}.yaml'))
    if not matches:
        return jsonify({'detail': f"Framework '{fw_id}' not found"}), 404
    path = matches[0]
    if not _is_custom_package_path(path):
        return jsonify({'detail': _NOT_CUSTOM}), 403
    data = _load_yaml(path)
    allowed = {'name', 'source_philosophy', 'sessions_per_week', 'cadence_options',
               'deload_protocol', 'applicable_when', 'notes', 'recovery'}
    for k, v in body.items():
        if k in allowed and v is not None:
            data[k] = v
    errors = _schema_errors('framework', data)
    if errors:
        return _invalid('framework', errors)
    with open(path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    return jsonify(data), 200


@app.post('/api/archetypes')
@require_auth
@require_authoring
def create_archetype():
    body = request.get_json(silent=True) or {}
    if not body.get('id') or not body.get('name'):
        return jsonify({'detail': 'id and name are required'}), 400
    arch_id = body['id']
    if not re.fullmatch(r'[A-Za-z0-9_-]+', arch_id):
        return jsonify({'detail': 'id must contain only letters, digits, underscores, and hyphens'}), 400
    errors = _schema_errors('archetype', body)
    if errors:
        return _invalid('archetype', errors)
    existing_ids = {a.get('id') for a in loader.load_all_archetypes()}
    if arch_id in existing_ids:
        return jsonify({'detail': f"Archetype id '{arch_id}' already exists"}), 409
    custom_dir = os.path.join(_packages_dir(), 'custom', 'archetypes')
    os.makedirs(custom_dir, exist_ok=True)
    out_path = os.path.join(custom_dir, f"{arch_id}.yaml")
    with open(out_path, 'w', encoding='utf-8') as f:
        yaml.dump(body, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    # The watch's archetype -> package index is cached; the new archetype's
    # sessions must name their package without a server restart.
    _watch_spec.clear_cache()
    return jsonify(body), 201


def _goal_ids_from_body(body: dict, generated: dict) -> tuple[list, dict]:
    """Source philosophy ids + weights for an envelope, from the request if it
    carried them, else recovered from the generated goal's own id."""
    ids = body.get('philosophy_ids') or body.get('goal_ids') or []
    if not ids and body.get('lanes'):
        # A composition: each philosophy once, its tracks' weights summed.
        weights: dict = {}
        total = sum(float(l.get('weight', 1)) for l in body['lanes']) or 1.0
        for lane in body['lanes']:
            pid = lane.get('philosophy_id')
            weights[pid] = weights.get(pid, 0.0) + float(lane.get('weight', 1)) / total
        return list(weights), weights
    if not ids and (body.get('philosophy_id') or body.get('goal_id')):
        ids = [body.get('philosophy_id') or body['goal_id']]
    if not ids:
        # A synthetic goal's id is '_phil_<philosophy_id>' (see
        # _philosophy_to_goal), so it can be read back when the caller did not
        # say which philosophy it asked for.
        # A blend's id is '_phil_blend', so its sources come from the goal's
        # primary_sources, which every synthetic goal carries.
        goal = generated.get('goal') or {}
        goal_id = goal.get('id') or ''
        ids = [i for i in (goal.get('primary_sources') or []) if i]
        if not ids and goal_id.startswith('_phil_') and goal_id != '_phil_blend':
            ids = [goal_id[len('_phil_'):]]
    weights = body.get('philosophy_weights') or body.get('goal_weights') or {}
    return list(ids), dict(weights)


def _composition_goal(current: dict) -> dict | None:
    """A stored composition's goal, rebuilt from its tracks (src/composition.py)."""
    lanes = (current.get('composition') or {}).get('lanes') or []
    if len(lanes) < 2:
        return None
    from src import composition
    constraints = current.get('constraints') or {}
    specs = [{'philosophy_id': l['philosophy_id'], 'track_id': l['track_id'], 'weight': l.get('weight', 1)}
             for l in lanes]
    built = composition.build_lanes(specs, constraints, list(loader.load_all_frameworks().values()))
    return composition.composition_goal(built)


def _monday_of(day: _date) -> _date:
    """Programs are anchored to a Monday.

    Week position is computed as `(today - start).days // 7` (see
    /api/user/today-session), so a mid-week anchor puts the athlete on the
    wrong week for the rest of every week.
    """
    return day - _timedelta(days=day.weekday())


def _wrap_generated_program(generated: dict, body: dict, existing) -> dict:
    """Put a freshly generated program into the stored envelope.

    Start date precedence, most authoritative first:

    1. what the generator resolved — `program_start_date`, already
       Monday-aligned, present whenever the caller asked for a start date;
    2. what the caller asked for, if the generator did not echo it back;
    3. the existing program's start date, so a regenerate that specifies
       nothing does not silently restart the athlete's calendar;
    4. this Monday.

    Taking (3) before (1) — as this did — meant a regenerate from the phone's
    Program Settings sheet kept the old start date while telling the athlete
    the program had been replaced, and a first-ever generate anchored to
    *today* rather than the Monday the athlete chose.
    """
    existing = _normalize_program_keys(existing) if isinstance(existing, dict) else {}
    ids, weights = _goal_ids_from_body(body, generated)
    start = (generated.get('program_start_date')
             or body.get('start_date')
             or existing.get('programStartDate')
             or _monday_of(_date.today()).isoformat())
    return {
        'currentProgram':    generated,
        'programStartDate':  start,
        'eventDate':         body.get('event_date') or existing.get('eventDate'),
        'sourceGoalIds':     ids or existing.get('sourceGoalIds') or [],
        'sourceGoalWeights': weights or existing.get('sourceGoalWeights') or {},
    }


def _record_program_history(user_id: str, envelope: dict, source: str,
                            revision: str | None = None) -> dict:
    """Archive a stored program into the history, never failing the save.

    Idempotent on the plan's skeleton, so the three self-healing re-saves below
    and every iOS round-trip are no-ops rather than new history entries. A
    failure here must not fail the program save that triggered it — an
    unarchived program is recoverable (the next GET archives it), a 503 on a
    program save is not.
    """
    try:
        from src import program_history
        return program_history.record_version(user_id, envelope, source=source,
                                              source_revision=revision)
    except Exception as e:
        app.logger.warning('program history record failed: %s', e)
        return {'recorded': False, 'versionId': None, 'reason': str(e)}


@app.post('/api/programs/generate')
@require_auth
def generate_program():
    import traceback as _tb
    body = request.get_json(silent=True) or {}
    try:
        resp = app.make_response(_generate_program_inner(body))
        if resp.status_code >= 400:
            return resp
        # An infeasible answer (the validator's, or a training contract that
        # cannot run as written) is shown to the athlete, never saved: it used
        # to persist as an empty program when a client asked to save.
        if not (resp.get_json(silent=True) or {}).get('weeks'):
            return resp
        # Persist only when the caller says this generate is a commit.
        #
        # This used to save unconditionally, and it saved `resp_data` — the bare
        # GeneratedProgram — leaving program_data with the generator's own
        # top-level keys, no `currentProgram` and no `programStartDate`. Every
        # client reads `.currentProgram`, so a real account's program silently
        # read as "no program" while all its weeks sat intact in the database.
        #
        # Now: the web app saves the program itself through
        # PUT /api/user/program after a successful generate, so it passes
        # nothing here; iOS has no such step (it generates, then re-fetches) so
        # it sends persist=true. Defaulting to off means an exploratory or
        # failed generate can no longer replace a stored program.
        if not body.get('persist'):
            return resp
        # The PUT's optimistic concurrency, for a caller that sends the
        # revision it read: a commit may not replace newer work.
        if body.get('baseRevision') is not None:
            from src.db import get_program_revision as _current_rev
            current_rev = _current_rev(g.user_id)
            if current_rev is not None and str(body['baseRevision']) != str(current_rev):
                return jsonify({'saved': False, 'detail': 'stale_revision',
                                'currentRevision': current_rev}), 409
        try:
            from src.db import get_user_program, save_user_program
            import json as _json
            resp_data = _json.loads(resp.get_data(as_text=True))
            if isinstance(resp_data, dict) and resp_data.get('weeks') is not None:
                existing = get_user_program(g.user_id)
                envelope = _wrap_generated_program(resp_data, body, existing)
                envelope = _keep_days_behind(g.user_id, existing, envelope)
                save_user_program(g.user_id, envelope)
                # Archive what we just made the active plan. This is the richest
                # copy that will ever exist — iOS strips `goal` and every `slot`
                # when it saves — so capturing it here matters.
                from src.db import get_program_revision as _rev
                _record_program_history(g.user_id, envelope, 'generate', _rev(g.user_id))
        except Exception as _save_err:
            # The caller asked for this program to become theirs; answering
            # 200 here told the phone it had, and its builder sat there with
            # nothing saved and nothing said (the local DB had lost its
            # user_programs table). History never raises, so this is the save.
            app.logger.warning('generate: auto-save failed: %s', _save_err)
            return jsonify({'saved': False,
                            'detail': 'The program was generated but could not be saved.'}), 503
        return resp
    except Exception as e:
        msg = _tb.format_exc()
        with open(os.path.join(tempfile.gettempdir(), 'api_errors.txt'), 'a') as _f:
            import json as _json
            _f.write(f'body: {_json.dumps(body)}\n{msg}\n---\n')
        raise


def _track_of_weeks(current: dict) -> str | None:
    """The track a stored program's weeks were generated on, if they say."""
    for w in current.get('weeks') or []:
        if isinstance(w, dict) and w.get('track_id'):
            return w['track_id']
    return None


def _philosophy_to_goal(phil_id: str, all_frameworks: list, track_id: str | None = None,
                        level: str | None = None) -> dict:
    """Build a synthetic goal dict from a philosophy. See src/goals.py."""
    return goals.philosophy_to_goal(phil_id, all_frameworks, track_id, level)


def _blend_philosophy_goals(phil_ids: list, phil_weights: dict, all_frameworks: list,
                            track_id: str | None = None, level: str | None = None) -> dict:
    """Weighted-average a set of philosophy synthetic goals into one."""
    return goals.blend_philosophy_goals(phil_ids, phil_weights, all_frameworks, track_id, level)


def _normalize_schedule_constraints(constraints: dict) -> dict:
    """
    Convert weekly_schedule into scheduler-compatible constraints.

    Maps session types to time allocations:
    - short: 40 minutes
    - long: 75 minutes
    - mobility: 20 minutes
    - rest: 0 minutes

    Extracts:
    - days_per_week: count of days with non-rest sessions
    - preferred_days: list of day indices (1=Mon, 7=Sun) with training
    - forced_rest_days: days marked as all rest
    - day_configs: per-day {minutes, has_secondary, session_types}
    - weekday_session_minutes, weekend_session_minutes: computed averages
    - allow_split_sessions: true if any day has multiple sessions
    """
    schedule = constraints.get('weekly_schedule')
    if not schedule:
        return constraints  # No schedule provided, use existing constraints

    DAY_INDICES = {
        'Monday': 1, 'Tuesday': 2, 'Wednesday': 3, 'Thursday': 4,
        'Friday': 5, 'Saturday': 6, 'Sunday': 7
    }
    TIME_MAP = {'short': 40, 'long': 75, 'mobility': 20, 'rest': 0}

    preferred_days = []
    forced_rest_days = []
    day_configs = {}
    weekday_times = []
    weekend_times = []

    from src import refusals as _refusals
    if not isinstance(schedule, dict):
        raise _refusals.Refusal('weekly_schedule must map each day to its sessions.', cause='request')
    for day_name, day_schedule in schedule.items():
        if day_name not in DAY_INDICES:
            raise _refusals.Refusal(f'weekly_schedule names {day_name!r}, which is not a day of the week.',
                                    cause='request')
        day_idx = DAY_INDICES[day_name]
        # A day may leave out the sessions it does not use (they are rest).
        day_schedule = day_schedule if isinstance(day_schedule, dict) else {}
        sessions = [day_schedule.get(f'session{i}') or 'rest' for i in (1, 2, 3, 4)]
        unknown = [s for s in sessions if s not in TIME_MAP]
        if unknown:
            raise _refusals.Refusal(
                f"{day_name}'s schedule names a session of kind {unknown[0]!r}; a session is "
                f"{', '.join(TIME_MAP)}.", cause='request')

        non_rest = [s for s in sessions if s != 'rest']

        if non_rest:
            preferred_days.append(day_idx)
            total_time = sum(TIME_MAP[s] for s in non_rest)

            # Classify session types by duration for smart matching
            duration_buckets = {
                'long': [s for s in non_rest if s == 'long'],       # 75min
                'short': [s for s in non_rest if s == 'short'],     # 40min
                'mobility': [s for s in non_rest if s == 'mobility']  # 20min
            }

            day_configs[day_idx] = {
                'minutes': total_time,
                'has_secondary': len(non_rest) > 1,
                'session_types': non_rest,  # For smart pairing
                'duration_buckets': duration_buckets,  # For duration matching
            }

            # Track weekday/weekend averages
            if day_idx <= 5:
                weekday_times.append(total_time)
            else:
                weekend_times.append(total_time)
        else:
            forced_rest_days.append(day_idx)

    # Build normalized constraints
    normalized = dict(constraints)
    normalized['days_per_week'] = len(preferred_days)
    normalized['preferred_days'] = preferred_days
    normalized['forced_rest_days'] = forced_rest_days
    normalized['day_configs'] = day_configs

    if weekday_times:
        normalized['weekday_session_minutes'] = int(sum(weekday_times) / len(weekday_times))
    if weekend_times:
        normalized['weekend_session_minutes'] = int(sum(weekend_times) / len(weekend_times))

    # Enable split sessions if any day has multiple sessions
    normalized['allow_split_sessions'] = any(
        cfg.get('has_secondary') for cfg in day_configs.values()
    )

    return normalized


def _refused(exc_or_text, status: int = 422, *, code: str = 'REQUEST_REFUSED', cause: str = 'request'):
    """A refusal answered with a status: `detail` as ever, and `reasons`
    (src/refusals.py) so a client can say why and offer the fix."""
    from src import refusals
    if isinstance(exc_or_text, Exception):
        entry = refusals.from_exception(exc_or_text, code, default_cause=cause)
    else:
        entry = refusals.reason(code, str(exc_or_text), cause=cause)
    return jsonify({'detail': entry['message'], 'reasons': [entry]}), status


def _generate_program_inner(body):
    """Generate, with every refusal answered as one: a request no engine can
    read (a schedule with an unknown day, a length that is no number) and a
    package without a framework used to leave as a 500."""
    from src import refusals
    from src.goals import FrameworkResolutionError
    try:
        return _generate_program_checked(body)
    except refusals.Refusal as exc:
        return _refused(exc, code=exc.code)
    except FrameworkResolutionError as exc:
        return _refused(str(exc), code='FRAMEWORK_UNRESOLVED', cause='method')


def _whole_number(value, name: str, default=None):
    """A count the body carries (weeks), or a refusal naming it."""
    from src import refusals
    if value is None:
        return default
    if value == 0 and default is not None:
        return default          # as it always was: no length is the track's own
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or value < 1:
        raise refusals.Refusal(f'{name} must be a whole number of at least 1.', cause='request')
    return int(value)


def _generate_program_checked(body):
    lanes_body = body.get('lanes') or []
    if len(lanes_body) == 1 and isinstance(lanes_body[0], dict):
        # One track is a single-track request (src/composition.py never sees it).
        lane = lanes_body[0]
        body = {**{k: v for k, v in body.items() if k not in ('lanes', 'philosophy_ids', 'philosophy_weights')},
                'philosophy_id': lane.get('philosophy_id'),
                **({'track_id': lane['track_id']} if lane.get('track_id') else {}),
                'constraints': {**(body.get('constraints') or {}),
                                **{k: lane[k] for k in ('start_phase', 'periodization_week') if lane.get(k)}}}
    elif not lanes_body and not body.get('philosophy_id') and len(set(body.get('philosophy_ids') or [])) == 1:
        body = {**body, 'philosophy_id': body['philosophy_ids'][0]}
        body.pop('philosophy_ids')
    philosophy_id = body.get('philosophy_id')
    philosophy_ids = body.get('philosophy_ids', [])
    philosophy_weights = body.get('philosophy_weights', {})

    if not philosophy_id and not philosophy_ids and not lanes_body:
        return _refused('philosophy_id, philosophy_ids or lanes is required', 400)

    constraints = body.get('constraints', {})
    # A list of names is a list of names: an entry that is not one (an object,
    # a list) used to reach a set() deep in the engine and leave as a 500.
    from src import refusals as _r
    for key in ('equipment', 'injury_flags'):
        value = constraints.get(key)
        if value is not None and (not isinstance(value, list) or not all(isinstance(v, str) for v in value)):
            raise _r.Refusal(f'{key} must be a list of ids.', cause='request')

    # Normalize weekly_schedule into scheduler-compatible constraints (BEFORE defaults)
    constraints = _normalize_schedule_constraints(constraints)
    if 'equipment' in constraints:
        constraints['equipment'] = _equipment.canonical(constraints['equipment'])

    # Normalise constraints — fill in any missing fields with sensible defaults
    constraints.setdefault('days_per_week', 5)
    constraints.setdefault('session_time_minutes', 75)
    constraints.setdefault('training_level', 'intermediate')
    _fill_sex(constraints)
    constraints.setdefault('equipment', ['barbell', 'rack', 'plates', 'kettlebell',
                                          'pull_up_bar', 'ruck_pack', 'open_space'])
    constraints.setdefault('injury_flags', [])
    # No training_phase default: the start is the track's first phase unless
    # the request names one (start_phase, or the legacy training_phase kind).
    # A 'base' default here is what kept Uphill from ever running Transition.
    constraints.setdefault('periodization_week', 1)
    constraints.setdefault('fatigue_state', 'normal')

    if len(lanes_body) > 1 or (not philosophy_id and len(set(philosophy_ids)) > 1):
        # Several tracks: one program composed from all of them.
        return _generate_composition(body, constraints)

    blend_warnings: list[str] = []

    # ── Philosophy path: build synthetic goal from one track ─────────────────
    all_frameworks = list(loader.load_all_frameworks().values())
    member_ids = [philosophy_id] if philosophy_id else list(philosophy_ids)
    track_id = body.get('track_id') or constraints.get('track_id')
    start_phase = body.get('start_phase') or constraints.get('start_phase')

    # Legacy framework pick ("build with this framework", older clients): the
    # track and phase that run it. It used to sit in constraints as
    # forced_framework, where the phase's own framework overrode it — Uphill
    # ignored every explicit pick.
    framework_id = body.get('framework_id')
    if framework_id and not track_id:
        try:
            hit = goals.owner_track_for_framework(member_ids, philosophy_weights, framework_id)
        except FileNotFoundError as e:
            return _refused(str(e), 404)
        if hit is None:
            return _refused(f"Framework '{framework_id}' is not used by any track of {member_ids}.")
        _, track, phase = hit
        track_id = track['id']
        if not start_phase and not body.get('event_date') \
                and not constraints.get('training_phase'):
            start_phase = phase['id']
    constraints.pop('forced_framework', None)

    try:
        # With no track named, the one written for the athlete's level
        # (`track_for_level`: an intermediate on Starting Strength gets the
        # Texas Method, not the novice progression).
        level = constraints.get('training_level')
        if philosophy_id:
            goal = _philosophy_to_goal(philosophy_id, all_frameworks, track_id, level)
        else:
            goal = _blend_philosophy_goals(philosophy_ids, philosophy_weights, all_frameworks,
                                           track_id, level)
    except FileNotFoundError as e:
        return _refused(str(e), 404)
    except PhaseResolutionError as e:
        return _refused(str(e), code='TRACK_NOT_FOUND', cause='track')
    except ContractError as e:
        return _refused(e, code='TRAINING_CONTRACT_UNFULFILLED', cause='method')
    constraints['track_id'] = goal.get('track', {}).get('id')
    if start_phase:
        constraints['start_phase'] = start_phase
    goal_dict_for_generate = goal
    goal_ids = [goal['id']]

    # Priority overrides — normalised and applied on top of the loaded/blended goal
    priority_overrides = body.get('priority_overrides')
    if priority_overrides:
        from src import refusals as _refusals
        try:
            if not isinstance(priority_overrides, dict):
                raise ValueError
            [float(v) for v in priority_overrides.values()]
        except (TypeError, ValueError):
            raise _refusals.Refusal('priority_overrides must map modalities to numbers.', cause='request')
        total = sum(float(v) for v in priority_overrides.values()) or 1.0
        normalised = {k: float(v) / total for k, v in priority_overrides.items()}
        goal = dict(goal)
        goal['priorities'] = normalised
        goal_dict_for_generate = goal

    phase_schedule_override = None
    program_start_monday = None
    start_date_str = body.get('start_date')
    if start_date_str:
        try:
            sd = _date.fromisoformat(start_date_str)
            # Monday of the week containing start_date (weekday() is 0 for Mon)
            program_start_monday = sd - _timedelta(days=sd.weekday())
        except ValueError:
            pass

    event_date_str = body.get('event_date')
    if event_date_str:
        try:
            from src.phase_calendar import build_remaining_schedule
            event_date = _date.fromisoformat(event_date_str)
            cal = compute_phase_from_date(goal, event_date)
            constraints['start_phase'] = cal['phase_id']
            constraints['training_phase'] = cal['phase']
            constraints['periodization_week'] = cal['week_in_phase']
            # Build the exact week-by-week schedule from today to the event,
            # ignoring any num_weeks the frontend may have sent.
            phase_schedule_override = build_remaining_schedule(cal)
        except (ValueError, KeyError):
            pass  # malformed date — fall back to constraints as-is

    data = loader.load_all_data()

    # Merge custom injury flags from POST body into the engine's injury data
    extra_injury_flags: dict = {}
    for flag in body.get('custom_injury_flags', []):
        flag_id = flag.get('id')
        if flag_id:
            extra_injury_flags[flag_id] = flag
            if flag_id not in constraints['injury_flags']:
                constraints['injury_flags'].append(flag_id)
    merged_injury_flags = {**data['injury_flags'], **extra_injury_flags}

    # One policy, used for BOTH validation and generation. These used to be two
    # separate filters — a strict one here and a fuzzy one inside generate() — so
    # validation was checking a different library than the one actually used.
    policy = provenance.resolve_source_policy(goal)
    lib = provenance.scope(data, policy)
    archetypes_filtered = lib['archetypes']

    validation = validate(goal, constraints, archetypes_filtered, data['modalities'],
                          merged_injury_flags, policy=policy)

    for w in blend_warnings:
        validation.warnings.append({
            'code': 'GOAL_BLEND_CONFLICT',
            'message': w,
            'suggested_fix': 'Consider running these goals in separate training blocks.',
        })

    phase_total = sum(p.get('weeks', 0) for p in goal.get('phase_sequence', []))
    num_weeks = _whole_number(body.get('num_weeks'), 'num_weeks', phase_total or 4)
    # A partial regenerate numbers its tail from the kept head's length + 1;
    # without this every tail restarted at 1 and week numbers repeated.
    try:
        start_week_number = max(1, int(body.get('week_in_program') or 1))
    except (TypeError, ValueError):
        start_week_number = 1

    include_trace = bool(body.get('include_trace')) or request.args.get('trace') == '1'

    if not validation.feasible:
        raw = {'weeks': [], 'validation_errors': list(validation.errors)}
    else:
        if goal.get('training_contract'):
            from src import training_contract, health_store
            from src.db import get_user_program
            existing = get_user_program(g.user_id) or {}
            current = existing.get('currentProgram') or {}
            identity = f"{goal['training_contract']['package']}/{goal['training_contract']['track_id']}@{goal['training_contract']['version']}"
            supplied_state = constraints.get('module_progression_state')
            if ((current.get('training_contract') or {}).get('id') == identity
                    and (supplied_state is None or supplied_state == current.get('module_state'))):
                constraints['module_progression_state'] = training_contract.confirmed_state(
                    current, health_store.get_session_logs(g.user_id), goal['training_contract'])
            elif (supplied_state is None and current.get('weeks')
                  and goal['training_contract']['package'] in ((current.get('goal') or {}).get('primary_sources') or [])):
                # A program of this package the contract did not write
                # (Starting Strength before 2026-10-20, or the novice track
                # ahead of the Texas Method): each lift starts from what its
                # logged sets made. Never another method's program — its heavy
                # single is no 3×5 — and a weight the athlete typed wins.
                loaded = [m for m in goal['training_contract']['modules']
                          if m['progression']['model'] == 'load_per_exposure']
                if loaded:
                    logs = health_store.get_session_logs(g.user_id)
                    typed = set(constraints.get('starting_loads_kg') or {})
                    constraints['module_progression_state'] = {
                        m['id']: {'completed': 0, 'lifts': {
                            lift: rec for lift, rec in training_contract.seed_lifts(current, logs, m).items()
                            if lift not in typed}}
                        for m in loaded}
        raw = generate(
            goal_id=goal_ids[0],
            goal_dict=goal_dict_for_generate,
            constraints=constraints,
            num_weeks=num_weeks,
            # When event date is set, phase_schedule_override drives the exact
            # week-by-week plan to the event; num_weeks is ignored by the engine.
            phase_schedule=phase_schedule_override,
            output_format='dict',
            extra_injury_flags=extra_injury_flags or None,
            include_trace=include_trace,
            policy=policy,
            start_week_number=start_week_number,
        )

    if event_date_str:
        # A stretched program ends later than written: never offered beside an event date.
        for error in list(validation.errors) + list(raw.get('validation_errors') or []):
            if error.get('alternatives'):
                error['alternatives'] = [a for a in error['alternatives']
                                         if ((a.get('patch') or {}).get('schedule_fit') or {}).get('mode') != 'stretch']
    if (raw.get('schedule_fit') or {}).get('mode') in ('stretch', 'condense'):
        # The program speaks its own (calendar) weeks from here on: a rebuild
        # of its rest sends them back, and the phases shown are the stretched ones.
        constraints['schedule_fit'] = {'mode': raw['schedule_fit']['mode'], 'counted': 'calendar',
                                       'days': raw['schedule_fit'].get('days')}
        if raw.get('phase_sequence'):
            goal = {**goal, 'phase_sequence': raw.pop('phase_sequence')}
    elif raw.get('weeks') and isinstance(constraints.get('schedule_fit'), dict) \
            and constraints['schedule_fit'].get('counted'):
        # Asked to stretch and nothing was (the days are enough now): the
        # program's weeks are the method's again.
        constraints['schedule_fit'] = {'mode': constraints['schedule_fit'].get('mode')}
    if raw.get('validation_errors'):
        for error in raw['validation_errors']:
            validation.add(error)
        result = _transform_program(raw, goal, constraints, validation)
        result['detail'] = '; '.join(error['message'] for error in raw['validation_errors'])
        result['refusal'] = {'reasons': validation.errors}
        # 200 with `validation.feasible: false`, as every infeasible request
        # has always been answered: the web builder shows the ValidationAlert
        # from it and the phone its errors. The save path refuses it above.
        return jsonify(result)

    # A modality the generator had to schedule as another one because nothing
    # in the package is written for this athlete's level.
    substituted: dict = {}
    for s in (raw.get('coverage_report') or {}).get('substituted_sessions') or []:
        if s.get('substituted_for'):
            substituted.setdefault(s['substituted_for'], set()).add(s.get('modality'))
    check_level_coverage(substituted, constraints, archetypes_filtered, policy, validation)

    result = _transform_program(raw, goal, constraints, validation)
    if include_trace and 'generation_trace' in raw:
        result['generation_trace'] = raw['generation_trace']
    if program_start_monday:
        result['program_start_date'] = program_start_monday.isoformat()
    _forecast_earned(result, start_week_number, program_start_monday)
    return jsonify(result)


def _forecast_earned(result: dict, start_week_number: int, start_monday) -> None:
    """Slots that earn their steps from the log (src/earned_progress.py) are
    prescribed by exposure, not by week: forecast each as made from where the
    athlete stands — nowhere for a new program, and for a regenerated tail
    what the weeks before it earned (the stored program and its logs)."""
    from src import earned_progress
    weeks = result.get('weeks') or []
    if not earned_progress.has_earned(weeks):
        return
    state, start, first = None, (start_monday.isoformat() if start_monday else None), 0
    if start_week_number > 1:
        from src.db import get_user_program
        stored = get_user_program(g.user_id) or {}
        head = ((stored.get('currentProgram') or {}).get('weeks') or [])[:start_week_number - 1]
        start, first = stored.get('programStartDate') or start, len(head)
        if head:
            import copy
            _, state = earned_progress.replan(copy.deepcopy(head), _health.get_session_logs(g.user_id) or {},
                                              start, _user_today(g.user_id))
    logs = (_health.get_session_logs(g.user_id) or {}) if start_week_number > 1 else {}
    earned_progress.replan(weeks, logs, start, _user_today(g.user_id), state, first)


def _replan_earned(user_id: str) -> bool:
    """After a session log: the stored program's earned slots re-read from the
    logs (a made session steps the next one on, a miss repeats it). Saved in
    place when a load changed, as an adjustment is (no version: loads are
    outside the skeleton). → whether the program changed. Never raises: the
    log is kept whatever happens here."""
    try:
        from src import earned_progress
        from src.db import get_user_program, save_user_program, get_program_revision
        envelope = get_user_program(user_id) or {}
        current = envelope.get('currentProgram') or {}
        weeks = current.get('weeks') or []
        if not earned_progress.has_earned(weeks):
            return False
        changed, _ = earned_progress.replan(weeks, _health.get_session_logs(user_id) or {},
                                            envelope.get('programStartDate'), _user_today(user_id))
        if not changed:
            return False
        save_user_program(user_id, envelope)
        _record_program_history(user_id, envelope, 'earned', get_program_revision(user_id))
        return True
    except Exception as e:  # noqa: BLE001
        app.logger.warning('earned progress: %s', e)
        return False


def _generate_composition(body: dict, constraints: dict):
    """`POST /programs/generate` for several tracks (src/composition.py): the
    same request and answer as one track's, the weeks each track's sessions
    tagged with it, and `composition` saying how the week was shared."""
    from src import composition, training_contract, health_store
    from src.validator import ValidationResult
    all_frameworks = list(loader.load_all_frameworks().values())
    try:
        specs = composition.normalise_request(body, constraints)
        lanes = composition.build_lanes(specs, constraints, all_frameworks)
    except FileNotFoundError as e:
        return _refused(str(e), 404)
    except PhaseResolutionError as e:
        return _refused(str(e), code='TRACK_NOT_FOUND', cause='track')
    except composition.CompositionError as e:
        return _refused(str(e), code='COMPOSITION_REQUEST')
    except ContractError as e:
        return _refused(e, code='TRAINING_CONTRACT_UNFULFILLED', cause='method')
    goal = composition.composition_goal(lanes)
    constraints['track_id'] = lanes[0].track_id
    constraints.pop('start_phase', None)

    program_start_monday = None
    if body.get('start_date'):
        try:
            sd = _date.fromisoformat(body['start_date'])
            program_start_monday = sd - _timedelta(days=sd.weekday())
        except ValueError:
            pass
    event_date = None
    if body.get('event_date'):
        try:
            event_date = _date.fromisoformat(body['event_date'])
        except ValueError:
            event_date = None
    if event_date is not None:
        # The weeks from today to the event, as the lead track counts them.
        from src.phase_calendar import build_remaining_schedule
        num_weeks = len(build_remaining_schedule(compute_phase_from_date(lanes[0].goal, event_date)))
    else:
        num_weeks = _whole_number(body.get('num_weeks'), 'num_weeks') or max(
            sum(int(p.get('weeks') or 1) for p in l.goal.get('phase_sequence') or []) for l in lanes)
    try:
        start_week_number = max(1, int(body.get('week_in_program') or 1))
    except (TypeError, ValueError):
        start_week_number = 1

    extra_injury_flags: dict = {}
    for flag in body.get('custom_injury_flags', []):
        if flag.get('id'):
            extra_injury_flags[flag['id']] = flag
            if flag['id'] not in constraints['injury_flags']:
                constraints['injury_flags'].append(flag['id'])

    # Each contract track carries on from what the athlete earned in it: the
    # stored composition's track, else a stored program of that track alone.
    states: dict = {}
    if any(l.kind == 'contract' for l in lanes):
        from src.db import get_user_program
        try:
            current = (get_user_program(g.user_id) or {}).get('currentProgram') or {}
        except Exception:
            current = {}
        logs = None
        for lane in lanes:
            if lane.kind != 'contract':
                continue
            identity = f"{lane.contract['package']}/{lane.contract['track_id']}@{lane.contract['version']}"
            stored = next((l for l in (current.get('composition') or {}).get('lanes') or []
                           if l.get('key') == lane.key), None)
            view = None
            if stored and (stored.get('training_contract') or {}).get('id') == identity:
                view = composition.lane_view(current, lane.key)
            elif (current.get('training_contract') or {}).get('id') == identity:
                view = current
            if view is not None:
                logs = logs if logs is not None else health_store.get_session_logs(g.user_id)
                states[lane.key] = training_contract.confirmed_state(view, logs, lane.contract)
    if states:
        constraints['module_progression_states'] = states

    include_trace = bool(body.get('include_trace')) or request.args.get('trace') == '1'
    raw = composition.generate(lanes, constraints, num_weeks=num_weeks, first_week_number=start_week_number,
                               event_date=event_date, extra_injury_flags=extra_injury_flags or None,
                               include_trace=include_trace)
    constraints.pop('module_progression_states', None)
    validation = ValidationResult()
    # Ids nothing defines are said for a composition too (it runs no other
    # pre-flight check: each track's engine refuses for itself).
    from src.validator import _check_request
    _check_request(constraints, {**loader.load_injury_flags(), **extra_injury_flags}, validation)
    if raw.get('validation_errors'):
        for error in raw['validation_errors']:
            validation.add(error)
        result = _transform_program(raw, goal, constraints, validation)
        result['detail'] = '; '.join(error['message'] for error in raw['validation_errors'])
        result['refusal'] = {'reasons': validation.errors}
        return jsonify(result)
    result = _transform_program(raw, goal, constraints, validation)
    if include_trace and 'generation_trace' in raw:
        result['generation_trace'] = raw['generation_trace']
    if program_start_monday:
        result['program_start_date'] = program_start_monday.isoformat()
    return jsonify(result)


def _stored_contract(lane_key: str | None = None, package: str | None = None) -> str | None:
    """The training contract the athlete's active program was built by, if any.

    A single-session regenerate or an exercise swap would bypass its modules,
    so both refuse for such a program. Asked of the stored program, not of the
    request's packages: the phone sends no philosophy ids for a regenerate, and
    a blend that includes a contract package is built by the general generator.

    In a composition only a contract track's sessions are fixed: the session's
    track (`lane_key`), else the track its archetype's package runs; a request
    that names neither is refused while any track is a contract.
    """
    try:
        from src.db import get_user_program
        current = (get_user_program(g.user_id) or {}).get('currentProgram') or {}
    except Exception:
        return None
    lanes = (current.get('composition') or {}).get('lanes')
    if lanes:
        contracts = [l for l in lanes if l.get('kind') == 'contract']
        if lane_key:
            lane = next((l for l in lanes if l.get('key') == lane_key), None)
            return ((lane or {}).get('training_contract') or {}).get('id') if lane in contracts else None
        if package:
            lane = next((l for l in contracts if l.get('philosophy_id') == package), None)
            return ((lane or {}).get('training_contract') or {}).get('id') if lane else None
        return (contracts[0].get('training_contract') or {}).get('id') if contracts else None
    return (current.get('training_contract') or {}).get('id')


def _generated_json(resp) -> tuple[dict, int]:
    """_generate_program_inner answers a response or a (response, status)."""
    if isinstance(resp, tuple):
        return resp[0].get_json(), resp[1]
    return resp.get_json(), resp.status_code


@app.post('/api/dev/constraint-impact')
@require_auth
@require_authoring
def dev_constraint_impact():
    """What the athlete's equipment, injuries, level and proficiency change in a program,
    and which one changes it (for the Dev Lab; src/constraint_impact.py)."""
    out, status = _constraint_impact(request.get_json(silent=True) or {})
    return jsonify(out), status


# ── An athlete's own packages ────────────────────────────────────────────────
# Written at runtime, kept in Postgres, private to their owner
# (src/package_store.py; docs/roadmap.md items 20 and 21). Behind the builder's
# gate (require_builder). Every write goes through the gates
# (src/package_gate.py) and one runs at a time, as generation does.

def _package_store_error(e):
    app.logger.warning('user_packages: %s', e)
    return jsonify({'error': 'store_unavailable', 'detail': 'Your packages could not be saved. Try again.'}), 503


@app.get('/api/packages')
@require_auth
@require_builder
def list_user_packages():
    """The athlete's own packages, the prefix every id they declare must
    carry, and any that no longer loads (set aside, with why)."""
    from src import package_store
    try:
        rows = package_store.list_packages(g.user_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    set_aside = {q['package']: q['problem'] for q in loader.quarantined()}
    for row in rows:
        if row['id'] in set_aside:
            row['status'], row['problems'] = 'quarantined', [{'stage': 'load', 'code': 'not_loadable', 'file': None,
                                                             'message': set_aside[row['id']]}]
    return jsonify({'prefix': package_store.owner_prefix(g.user_id), 'packages': rows,
                    'limits': {'files': package_store.MAX_FILES, 'bytes': package_store.MAX_BYTES,
                               'packages': package_store.MAX_PACKAGES}})


@app.get('/api/packages/<package_id>')
@require_auth
@require_builder
def get_user_package(package_id):
    from src import package_store
    try:
        row = package_store.get_package(g.user_id, package_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    return (jsonify(row), 200) if row else (jsonify({'error': 'not_found'}), 404)


@app.post('/api/packages')
@require_auth
@require_builder
def install_user_package():
    """Install (or replace) one package: `{files: {path: yaml text}}`, its id
    the philosophy's. `dry_run: true` checks only. 200 with `installed`; 422
    with the gate's `problems` when it does not pass; 429 while another check
    runs; 503 when the write fails."""
    from src import package_store
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        try:
            if b.get('dry_run'):
                result = {**package_store.check(user_id, b.get('files')), 'installed': False}
            else:
                result = package_store.install(user_id, b.get('files'))
        except package_store.StoreError as e:
            app.logger.warning('user_packages: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your package could not be saved. Try again.'}, 503
        return result, (200 if result['ok'] else 422)

    out, status = _heavy_run('package', body, run)
    return jsonify(out), status


@app.delete('/api/packages/<package_id>')
@require_auth
@require_builder
def delete_user_package(package_id):
    """Remove one of the athlete's packages. 409 while their program is built
    from it (the program would lose its method); 404 when they have none by
    that id."""
    return _remove_user_package(package_id)


def _program_uses(program, package_id: str) -> bool:
    """Whether a stored program is built from a package: its id is named
    somewhere in it (the goal's sources, a session's archetype)."""
    return bool(program) and f'"{package_id}"' in json.dumps(program, default=str)


def _remove_user_package(package_id: str):
    from src import package_store
    try:
        if package_store.get_package(g.user_id, package_id) is None:
            return jsonify({'error': 'not_found'}), 404
        from src import db as _db
        if _program_uses(_db.get_user_program(g.user_id), package_id):
            return jsonify({'error': 'in_use', 'detail': 'Your program is built from this method. '
                            'Start another program first.'}), 409
        package_store.remove(g.user_id, package_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    return jsonify({'removed': True})


# ── Sessions composed by hand ────────────────────────────────────────────────
# The manual session builder (Dev Lab ▸ Session builder; docs/roadmap.md item
# 24). A session is blocks of existing exercises (src/manual_builder.py); the
# athlete's sessions are one package of theirs, "My sessions", stored through
# the same gates as any other. No model is called, so a session is any
# athlete's to compose and edit (require_methods: closed only where athletes'
# own methods are off); the tracks below stay behind the builder's gate.

def _manual_state(user_id):
    """(prefix, package id, the stored sessions as archetypes)."""
    prefix, pkg, archetypes, _ = _manual_library(user_id)
    return prefix, pkg, archetypes


def _manual_library(user_id):
    """(prefix, package id, the stored sessions as archetypes, the stored
    tracks as the builder sends them)."""
    from src import manual_builder, package_store
    prefix = package_store.owner_prefix(user_id)
    pkg = manual_builder.package_id(prefix)
    files = (package_store.get_package(user_id, pkg) or {}).get('files')
    return prefix, pkg, manual_builder.stored_archetypes(files), manual_builder.stored_tracks(files, prefix)


def _manual_gate_problems(result: dict) -> list:
    """The gate's problems in the builder's shape (no block to point at)."""
    return [{'block': None, 'movement': None, 'field': None,
             'message': p.get('message') or p.get('code') or 'This could not be saved.'}
            for p in result.get('problems') or []]


@app.get('/api/manual/sessions')
@require_auth
@require_methods
def list_manual_sessions():
    """The athlete's hand-built sessions, each with what the server derives
    from it (`preview` blocks, minutes, equipment, `forecast`)."""
    from src import manual_builder, package_store
    try:
        _, pkg, archetypes = _manual_state(g.user_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    cat = manual_builder.catalog()
    return jsonify({'packageId': pkg, 'sessions': [manual_builder.described(a, cat) for a in archetypes],
                    'limits': {'sessions': manual_builder.MAX_SESSIONS, 'blocks': manual_builder.MAX_BLOCKS,
                               'movements': manual_builder.MAX_MOVEMENTS}})


@app.post('/api/manual/preview')
@require_auth
@require_methods
def preview_manual_session():
    """A draft as it would be saved: `{session}` → `{ok, problems, session}`
    (the described session when it reads). Stores nothing, runs no gate."""
    from src import manual_builder, package_store
    body = request.get_json(silent=True) or {}
    cat = manual_builder.catalog()
    draft = body.get('session') if isinstance(body.get('session'), dict) else {}
    arch, problems = manual_builder.to_archetype(
        draft, draft.get('id') or f'{package_store.owner_prefix(g.user_id)}{manual_builder.SESSION_MARK}draft', cat)
    if arch is None:
        return jsonify({'ok': False, 'problems': problems, 'session': None})
    return jsonify({'ok': True, 'problems': [], 'session': manual_builder.described(arch, cat)})


def _save_manual_session(session_id):
    """Create (no id) or replace one session, and install the package with
    it. 200 `{session}`; 422 `{problems}`; 404 an id the athlete has not;
    429 busy; 503 when the write fails."""
    from src import manual_builder, package_store
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        try:
            prefix, _, archetypes, tracks = _manual_library(user_id)
            ids = [a['id'] for a in archetypes]
            if session_id is not None and session_id not in ids:
                return {'error': 'not_found'}, 404
            if session_id is None and len(ids) >= manual_builder.MAX_SESSIONS:
                return {'error': 'too_many', 'problems': [{'block': None, 'movement': None, 'field': None,
                        'message': f'You can keep {manual_builder.MAX_SESSIONS} sessions. Delete one first.'}]}, 422
            cat = manual_builder.catalog()
            draft = b.get('session') if isinstance(b.get('session'), dict) else {}
            new_id = session_id or manual_builder.new_session_id(prefix, draft.get('name'), ids)
            arch, problems = manual_builder.to_archetype(draft, new_id, cat)
            if arch is None:
                return {'error': 'invalid', 'problems': problems}, 422
            kept = [arch if a['id'] == new_id else a for a in archetypes] if session_id else archetypes + [arch]
            result = package_store.install(user_id, manual_builder.compose(kept, prefix, cat, tracks))
            if not result.get('installed'):
                return {'error': 'invalid', 'problems': _manual_gate_problems(result)}, 422
            out = {'session': manual_builder.described(arch, cat), 'revision': result.get('revision')}
            ahead = _session_program_ahead(user_id, new_id) if session_id else None
            if ahead:
                out['program'] = ahead
            return out, 200
        except package_store.StoreError as e:
            app.logger.warning('manual sessions: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your session could not be saved. Try again.'}, 503

    out, status = _heavy_run('package', body, run)
    return jsonify(out), status


@app.post('/api/manual/sessions')
@require_auth
@require_methods
def create_manual_session():
    return _save_manual_session(None)


@app.put('/api/manual/sessions/<session_id>')
@require_auth
@require_methods
def update_manual_session(session_id):
    return _save_manual_session(session_id)


@app.delete('/api/manual/sessions/<session_id>')
@require_auth
@require_methods
def delete_manual_session(session_id):
    """Remove one session. 409 `in_use` while the athlete's program has it on
    a day; the last one takes the package with it."""
    from src import db as _db, manual_builder, package_store
    user_id = g.user_id

    def run(_b):
        try:
            prefix, pkg, archetypes, tracks = _manual_library(user_id)
            if session_id not in [a['id'] for a in archetypes]:
                return {'error': 'not_found'}, 404
            placed = manual_builder.tracks_placing(tracks, session_id)
            if placed:
                return {'error': 'in_track', 'tracks': placed,
                        'detail': f"{' and '.join(placed)} has this session on a day. Take it off there first."}, 409
            if _program_uses(_db.get_user_program(user_id), session_id):
                return {'error': 'in_use', 'detail': 'Your program has this session on a day. '
                        'Remove it there first.'}, 409
            kept = [a for a in archetypes if a['id'] != session_id]
            if not kept and not tracks:
                package_store.remove(user_id, pkg)
                return {'removed': True}, 200
            result = package_store.install(user_id, manual_builder.compose(kept, prefix, tracks=tracks))
            if not result.get('installed'):
                return {'error': 'invalid', 'problems': _manual_gate_problems(result)}, 422
            return {'removed': True}, 200
        except package_store.StoreError as e:
            app.logger.warning('manual sessions: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your session could not be removed. Try again.'}, 503

    out, status = _heavy_run('package', {'delete': session_id}, run)
    return jsonify(out), status


def _session_done_reader(user_id: str, weeks: list):
    """Whether the stored program's session (week index, day, index) is done
    or begun: logged at all or matched."""
    session_logs = _health.get_session_logs(user_id)
    matched_uids, matched_keys = _today_match_sets(_health.get_matches(user_id))
    vid = _active_version_or_none(user_id)

    def is_done(w_index: int, d_name: str, i: int) -> bool:
        # Begun counts: a log row at all (sets saved, a workout running) keeps the session it was logged against.
        session_key = f"{_pick(weeks[w_index], 'week_number', 'weekNumber')}-{d_name}-{i}"
        uid = _program_history_uid(vid, w_index, d_name, i)
        return bool(session_logs.get(session_key)) or bool(uid and session_logs.get(uid)) \
            or bool(uid and uid in matched_uids) or session_key in matched_keys
    return is_done


def _session_future_uses(user_id: str, archetype_id: str, envelope: dict | None = None):
    """(envelope, uses): where the stored program has a session of the
    athlete's own — hand-built, or one of a method of theirs — from their
    today on (src/session_apply.py). A track laid out by hand writes its own
    days: its frameworks are "My sessions"'."""
    from src import db as _db, manual_builder, package_store, session_apply
    envelope = _normalize_program_keys(envelope if envelope is not None else _db.get_user_program(user_id) or {})
    weeks = (envelope.get('currentProgram') or {}).get('weeks') or []
    if not weeks or not _program_uses(weeks, archetype_id):
        return envelope, {'apply': [], 'skipped': []}
    uses = session_apply.future_uses(weeks, envelope.get('programStartDate'), archetype_id, _user_today(user_id),
                                     _session_done_reader(user_id, weeks),
                                     manual_builder.package_id(package_store.owner_prefix(user_id)))
    return envelope, uses


def _session_program_ahead(user_id: str, archetype_id: str) -> dict | None:
    """After a session is saved: on how many days ahead the program has it
    (`{uses, firstDate, skipped}`), for the offer to use the new version
    there. Never fails the save."""
    from src import session_apply
    try:
        return session_apply.summary(_session_future_uses(user_id, archetype_id)[1])
    except Exception as e:  # noqa: BLE001 — a read beside a save that has happened
        app.logger.warning('own sessions: program ahead: %s', e)
        return None


def _apply_session_ahead(user_id: str, archetype_id: str, body: dict):
    """Fill the program's days ahead that have the session again, from the
    session as it is now (the routes' `run`): each day keeps its place, a day
    a method composes is composed again from its parts as they are now
    (warm-up, workouts, cool-down), every other from the session alone."""
    from src import db as _db, session_apply
    base_rev = body.get('baseRevision')
    if base_rev is not None:
        current_rev = _db.get_program_revision(user_id)
        if current_rev is not None and str(base_rev) != str(current_rev):
            return {'saved': False, 'detail': 'stale_revision', 'currentRevision': current_rev}, 409
    envelope, uses = _session_future_uses(user_id, archetype_id)
    if not uses['apply']:
        return {'error': 'not_found', 'detail': 'Your program has this session on no day ahead.'}, 404
    current = envelope['currentProgram']
    weeks = current['weeks']
    constraints = dict(current.get('constraints') or {})

    def refill(week: dict, session: dict) -> dict | None:
        day = session_apply.composed_day(session)
        resp = _generate_session_inner({
            'add': True, 'archetype_id': None if day else archetype_id,
            **({'compose_day': day} if day else {}),
            'modality': session.get('modality') or 'mobility',
            'phase': week.get('phase') or 'base', 'week_in_phase': week.get('week_in_phase') or 1,
            # A composition's week deloads only when every track does: the session's own flag first.
            'is_deload': bool(session.get('is_deload', week.get('is_deload'))),
            'phase_id': session.get('phase_id') or week.get('phase_id'),
            'framework_id': session.get('framework') or week.get('framework'),
            'constraints': dict(constraints), 'custom_injury_flags': constraints.get('custom_injury_flags') or []})
        out, status = _generated_json(resp)
        return out if status == 200 else None

    failed = session_apply.replace_sessions(weeks, uses['apply'], refill)
    if len(failed) == len(uses['apply']):
        return {'error': 'unbuildable', 'detail': 'The session could not be filled for those days.'}, 422
    # Steps earned from the log are re-read at once, not left at the calendar's until the next log.
    from src import earned_progress
    if earned_progress.has_earned(weeks):
        earned_progress.replan(weeks, _health.get_session_logs(user_id) or {}, envelope.get('programStartDate'),
                               _user_today(user_id))
    try:
        current['volume_summary'] = [_week_volume(w) for w in weeks]
    except Exception:
        pass
    _db.save_user_program(user_id, envelope)
    revision = _db.get_program_revision(user_id)
    history = _record_program_history(user_id, envelope, 'manual_session', revision)
    program = {**envelope, 'revision': revision, 'programVersionId': history.get('versionId'),
               'currentProgram': {**current, 'weeks': _session_blocks.with_blocks(_session_icon.with_icons(weeks)),
                                  'phase_summary': _phase_summary(weeks, current.get('goal')),
                                  **_lane_phase_summary(weeks, current.get('goal'))}}
    applied = [r for r in uses['apply'] if r not in failed]
    return {'saved': True, 'revision': revision, 'programVersionId': history.get('versionId'),
            'applied': applied, 'skipped': uses['skipped'] + [{**r, 'reason': 'unbuildable'} for r in failed],
            'program': program}, 200


@app.post('/api/manual/sessions/<session_id>/apply')
@require_auth
@require_methods
def apply_manual_session(session_id):
    """Use a hand-built session as it is now on the program's days ahead:
    each of them from the athlete's today on, not done, not a temporary
    change's day or a stand-in, is filled again from the session (the week's
    phase, deload and the program's constraints) and keeps its place. Body
    `{baseRevision}`. 200 `{saved, revision, applied, skipped, program}`; 404
    a session the athlete has not, or a program without it ahead; 409
    stale_revision; 429 busy."""
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        _, _, archetypes = _manual_state(user_id)
        if session_id not in [a['id'] for a in archetypes]:
            return {'error': 'not_found'}, 404
        return _apply_session_ahead(user_id, session_id, b)

    out, status = _heavy_run('generate', {'apply': session_id, **body}, run)
    return jsonify(out), status


# A track laid out by hand: the saved sessions on a weeks × days grid, in
# phases (roadmap 24.4). Stored as a track of the same package, each on a
# framework of its own; the grid is the phase's `week_templates`.

def _manual_track_limits():
    from src import manual_builder
    return {'tracks': manual_builder.MAX_TRACKS, 'phases': manual_builder.MAX_PHASES,
            'templateWeeks': manual_builder.MAX_TEMPLATE_WEEKS, 'daySessions': manual_builder.MAX_DAY_SESSIONS,
            'phaseWeeks': manual_builder.MAX_PHASE_WEEKS}


def _manual_track_gate_problems(result: dict) -> list:
    return [{'phase': None, 'week': None, 'day': None, 'field': None,
             'message': p.get('message') or p.get('code') or 'This could not be saved.'}
            for p in result.get('problems') or []]


@app.get('/api/manual/tracks')
@require_auth
@require_builder
def list_manual_tracks():
    """The athlete's hand-laid programs, each with what the server derives
    (each phase's weeks named and timed, the lighter weeks, equipment, the
    numbers week by week, `startWith`: the constraints that keep the grid as
    laid), and the phase kinds a phase may take."""
    from src import manual_builder, package_store, phases as _phases
    try:
        prefix, pkg, archetypes, tracks = _manual_library(g.user_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    cat = manual_builder.catalog()
    return jsonify({'packageId': pkg,
                    'tracks': [manual_builder.described_track(t, archetypes, prefix, cat) for t in tracks],
                    'kinds': [{'id': k, 'label': (v.get('display') or {}).get('label') or k.replace('_', ' ').title(),
                               'excludesMaxEffort': bool(v.get('excludes_max_effort'))}
                              for k, v in _phases.kinds().items()],
                    'limits': _manual_track_limits()})


@app.post('/api/manual/tracks/preview')
@require_auth
@require_builder
def preview_manual_track():
    """A draft as it would be saved: `{track}` → `{ok, problems, track}`.
    Stores nothing, runs no gate."""
    from src import manual_builder, package_store
    body = request.get_json(silent=True) or {}
    try:
        prefix, _, archetypes, _ = _manual_library(g.user_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    cat = manual_builder.catalog()
    draft = body.get('track') if isinstance(body.get('track'), dict) else {}
    track, problems = manual_builder.read_track(draft, draft.get('id') or 'draft', archetypes, cat)
    if track is None:
        return jsonify({'ok': False, 'problems': problems, 'track': None})
    return jsonify({'ok': True, 'problems': [], 'track': manual_builder.described_track(track, archetypes, prefix, cat)})


def _save_manual_track(track_id):
    from src import manual_builder, package_store
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        try:
            prefix, _, archetypes, tracks = _manual_library(user_id)
            ids = [t['id'] for t in tracks]
            if track_id is not None and track_id not in ids:
                return {'error': 'not_found'}, 404
            if track_id is None and len(ids) >= manual_builder.MAX_TRACKS:
                return {'error': 'too_many', 'problems': [{'phase': None, 'week': None, 'day': None, 'field': None,
                        'message': f'You can keep {manual_builder.MAX_TRACKS} programs. Delete one first.'}]}, 422
            cat = manual_builder.catalog()
            draft = b.get('track') if isinstance(b.get('track'), dict) else {}
            new_id = track_id or manual_builder.new_track_id(draft.get('name'), ids)
            track, problems = manual_builder.read_track(draft, new_id, archetypes, cat)
            if track is None:
                return {'error': 'invalid', 'problems': problems}, 422
            kept = [track if t['id'] == new_id else t for t in tracks] if track_id else tracks + [track]
            result = package_store.install(user_id, manual_builder.compose(archetypes, prefix, cat, kept))
            if not result.get('installed'):
                return {'error': 'invalid', 'problems': _manual_track_gate_problems(result)}, 422
            return {'track': manual_builder.described_track(track, archetypes, prefix, cat),
                    'revision': result.get('revision')}, 200
        except package_store.StoreError as e:
            app.logger.warning('manual tracks: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your program could not be saved. Try again.'}, 503

    out, status = _heavy_run('package', body, run)
    return jsonify(out), status


@app.post('/api/manual/tracks')
@require_auth
@require_builder
def create_manual_track():
    return _save_manual_track(None)


@app.put('/api/manual/tracks/<track_id>')
@require_auth
@require_builder
def update_manual_track(track_id):
    return _save_manual_track(track_id)


@app.delete('/api/manual/tracks/<track_id>')
@require_auth
@require_builder
def delete_manual_track(track_id):
    """Remove one hand-laid program. 409 `in_use` while the athlete's active
    program runs on it."""
    from src import db as _db, manual_builder, package_store
    user_id = g.user_id

    def run(_b):
        try:
            prefix, pkg, archetypes, tracks = _manual_library(user_id)
            if track_id not in [t['id'] for t in tracks]:
                return {'error': 'not_found'}, 404
            if _program_uses(_db.get_user_program(user_id), manual_builder.framework_id_of(track_id, prefix)):
                return {'error': 'in_use', 'detail': 'Your program runs on this. Start another program first.'}, 409
            kept = [t for t in tracks if t['id'] != track_id]
            if not kept and not archetypes:
                # A program of other methods' sessions alone: nothing of the athlete's is left.
                package_store.remove(user_id, pkg)
                return {'removed': True}, 200
            result = package_store.install(user_id, manual_builder.compose(archetypes, prefix, tracks=kept))
            if not result.get('installed'):
                return {'error': 'invalid', 'problems': _manual_track_gate_problems(result)}, 422
            return {'removed': True}, 200
        except package_store.StoreError as e:
            app.logger.warning('manual tracks: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your program could not be removed. Try again.'}, 503

    out, status = _heavy_run('package', {'delete_track': track_id}, run)
    return jsonify(out), status


# ── Methods: the athlete's reading of their own packages ─────────────────────
# What both clients' program builders show under "Your methods" (item 21). The
# athlete says *method*; the stored thing is a package.

@app.get('/api/methods')
@require_auth
def list_methods():
    """Whether the athlete can build methods of their own, and the ones they
    have. Always 200: `available: false` with a `reason` (`not_enabled` for
    this account, `no_model_key` on this server) tells a client to show
    nothing, or the methods without the way to make another; `sessions` says
    whether the athlete may compose and edit sessions by hand. An account
    that may not build still lists the methods it holds — ones saved from a
    shared link (docs/roadmap.md item 25) — unless athletes' methods are off."""
    from src import package_store
    available, reason = _builder_availability()
    daily = _builder_daily_limit()
    body = {'available': available, 'reason': reason, 'methods': [], 'builds': [],
            'limits': {'daily': daily, 'remaining': daily, 'kept': package_store.MAX_PACKAGES},
            # Sessions composed by hand call no model: any athlete's unless athletes' methods are off.
            'sessions': _builder_mode() != 'off'}
    if _builder_mode() == 'off':
        return jsonify(body)
    from src import build_store
    try:
        rows = package_store.list_packages(g.user_id)
        if reason != 'not_enabled':
            body['builds'] = [build_store.public(b) for b in build_store.recent(g.user_id)]
            body['limits']['remaining'] = max(0, daily - build_store.started_since(g.user_id))
    except (package_store.StoreError, build_store.StoreError) as e:
        return _package_store_error(e)
    from src import db as _db
    program = _db.get_user_program(g.user_id) if rows else None
    set_aside = {q['package'] for q in loader.quarantined()}
    from src import manual_builder as _manual
    composed_id = _manual.package_id(package_store.owner_prefix(g.user_id))
    body['methods'] = [{'id': r['id'], 'name': r.get('name') or r['id'], 'revision': r['revision'],
                        'status': 'quarantined' if r['id'] in set_aside else r.get('status') or 'installed',
                        'updatedAt': r.get('updatedAt'), 'inUse': _program_uses(program, r['id']),
                        # Built by hand in the session and program builders: never revised by the model.
                        'composed': r['id'] == composed_id}
                       for r in rows]
    return jsonify(body)


# A build is a row a worker thread runs (src/build_store.py, src/build_worker.py):
# minutes of work a request cannot hold and a deploy must not lose. These
# routes queue one, say how it stands and cancel it.
_BUILD_DESCRIPTION = (20, 8000)     # characters: enough to say something, short of a book
_BUILD_PASTED_MAX = 60000
_BUILD_NOTE = (5, 2000)


def _build_request(body: dict) -> tuple[dict | None, str | None]:
    """The request a build keeps, or why the body is not one."""
    answers = body.get('answers') if isinstance(body.get('answers'), dict) else {}
    pasted = body.get('pastedText') or ''
    if not isinstance(pasted, str) or len(pasted) > _BUILD_PASTED_MAX:
        return None, f'pastedText is text of at most {_BUILD_PASTED_MAX} characters'
    revise = body.get('revise')
    out = {'answers': {k: answers[k] for k in ('days', 'minutes', 'level', 'equipment') if k in answers},
           'pastedText': pasted, 'webSearch': bool(body.get('webSearch'))}
    from src import build_questions
    asked, problem = build_questions.read_round(body)      # the question round's answers (roadmap 21.13)
    if problem:
        return None, problem
    out.update(asked)
    if revise is not None:
        note = (revise.get('note') or '').strip() if isinstance(revise, dict) else ''
        if not isinstance(revise, dict) or not isinstance(revise.get('packageId'), str):
            return None, 'revise names the method (packageId) and says what to change (note)'
        if not _BUILD_NOTE[0] <= len(note) <= _BUILD_NOTE[1]:
            return None, f'the note is {_BUILD_NOTE[0]} to {_BUILD_NOTE[1]} characters'
        return {**out, 'description': note, 'revise': {'packageId': revise['packageId'], 'note': note}}, None
    description = (body.get('description') or '').strip() if isinstance(body.get('description'), str) else ''
    if not _BUILD_DESCRIPTION[0] <= len(description) <= _BUILD_DESCRIPTION[1]:
        return None, f'the description is {_BUILD_DESCRIPTION[0]} to {_BUILD_DESCRIPTION[1]} characters'
    return {**out, 'description': description}, None


def _profile_injury_flags(user_id: str) -> list[str]:
    """The injury flags on the athlete's profile that the commons know."""
    try:
        from src.db import get_user_profile
        flags = (get_user_profile(user_id) or {}).get('injuryFlags') or []
    except Exception as e:
        app.logger.warning('method build: the profile could not be read for its injuries: %s', e)
        return []
    known = loader.load_injury_flags()
    return [f for f in flags if isinstance(f, str) and f in known][:20]


_ASKING: set = set()             # athletes with a question round in flight (one process: see CLAUDE.md)
_ASKED: dict = {}                # (athlete, their day) → pre-passes asked of the model that day
_ASKING_LOCK = threading.Lock()


@app.post('/api/methods/questions')
@require_auth
@require_builder
def method_questions():
    """What to ask the athlete before a build (roadmap 21.13,
    src/build_questions.py): the body is a build request that has not been
    sent — `{description, answers, pastedText?, webSearch?}` or `{revise}`.
    Answers `{questions: [{id, header, question, options: [{id, label,
    description, needsText?}], multi, assumed}], known, assumed, source}`;
    `source` is `model` when a pre-pass read the description, `list` when the
    list's own words are asked (no model key, the day's pre-passes used, the
    pre-pass failed). Stores nothing and never counts as a build. 422 a body
    that is not a build request; 429 `busy` while the athlete's last is in
    flight."""
    from src import build_questions, package_builder
    request_body, problem = _build_request(request.get_json(silent=True) or {})
    if problem:
        return jsonify({'error': 'invalid', 'detail': problem}), 422
    user_id = g.user_id
    answers = package_builder.answers_of(request_body)
    injuries = package_builder.injury_names(_profile_injury_flags(user_id))
    day = (user_id, _user_today(user_id))
    with _ASKING_LOCK:
        if user_id in _ASKING:
            return jsonify({'error': 'busy', 'detail': 'Your last description is still being read.'}), 429
        use_model = bool(os.environ.get('ANTHROPIC_API_KEY')) and _ASKED.get(day, 0) < build_questions.daily_limit()
        if use_model:
            for key in [k for k in _ASKED if k[1] != day[1]]:
                del _ASKED[key]
            _ASKED[day] = _ASKED.get(day, 0) + 1
        _ASKING.add(user_id)
    try:
        answer = build_questions.ask(request_body, answers, injuries, use_model=use_model)
    finally:
        with _ASKING_LOCK:
            _ASKING.discard(user_id)
    answer.pop('usage', None)
    return jsonify(answer), 200


@app.post('/api/methods/builds')
@require_auth
@require_builder
def start_method_build():
    """Queue a build: `{description, answers{days, minutes, level, equipment},
    pastedText?, webSearch?}`, or `{revise: {packageId, note}}` for a new
    revision of one of the athlete's methods. 202 with the build; 422 a body
    that is not a request; 404 a method to revise that is not theirs; 409
    `build_running` (with it) or `too_many_methods`; 429 `daily_limit`; 503
    `builder_unavailable` without a model key, `store_unavailable` when the
    write fails."""
    from src import build_store, build_worker, package_store
    available, reason = _builder_availability()
    if not available:
        return jsonify({'error': 'builder_unavailable', 'reason': reason,
                        'detail': 'Methods cannot be built right now.'}), 503
    request_body, problem = _build_request(request.get_json(silent=True) or {})
    if problem:
        return jsonify({'error': 'invalid', 'detail': problem}), 422
    injuries = _profile_injury_flags(g.user_id)      # the profile's, never the body's
    if injuries:
        request_body['answers']['injuries'] = injuries
    try:
        running = build_store.active(g.user_id)
        if running:
            return jsonify({'error': 'build_running', 'detail': 'A method is already being built.',
                            'build': build_store.public(running)}), 409
        if build_store.started_since(g.user_id) >= _builder_daily_limit():
            return jsonify({'error': 'daily_limit', 'detail': "You have used today's builds. Try again tomorrow."}), 429
        draft = {}
        if request_body.get('revise'):
            current = package_store.get_package(g.user_id, request_body['revise']['packageId'])
            if current is None:
                return jsonify({'error': 'not_found'}), 404
            draft = current['files']
        elif len(package_store.list_packages(g.user_id)) >= package_store.MAX_PACKAGES:
            return jsonify({'error': 'too_many_methods', 'detail':
                            f'You keep at most {package_store.MAX_PACKAGES} methods. Remove one first.'}), 409
        row = build_store.create(g.user_id, request_body, draft)
    except (package_store.StoreError, build_store.StoreError) as e:
        return _package_store_error(e)
    build_worker.kick()
    return jsonify({'build': build_store.public(row)}), 202


@app.get('/api/methods/builds/<build_id>')
@require_auth
@require_builder
def get_method_build(build_id):
    """How one of the athlete's builds stands — what a client polls. 404 when
    it is not theirs."""
    from src import build_store
    try:
        row = build_store.get(g.user_id, build_id)
    except build_store.StoreError as e:
        return _package_store_error(e)
    return (jsonify({'build': build_store.public(row)}), 200) if row else (jsonify({'error': 'not_found'}), 404)


@app.post('/api/methods/builds/<build_id>/cancel')
@require_auth
@require_builder
def cancel_method_build(build_id):
    """Stop a build: at once when it is waiting, at its next turn when it is
    running; one already ended is answered as it ended. 404 when not theirs."""
    from src import build_store
    try:
        row = build_store.request_cancel(g.user_id, build_id)
    except build_store.StoreError as e:
        return _package_store_error(e)
    return (jsonify({'build': build_store.public(row)}), 200) if row else (jsonify({'error': 'not_found'}), 404)


# Dev Lab ▸ Builds (src/build_report.py): what a build did — its turns, checks,
# problems and tokens. The athlete's own builds only: a transcript holds what
# they wrote and pasted.
@app.get('/api/dev/builds')
@require_auth
@require_builder
def dev_builds():
    """The signed-in athlete's last builds (`limit`, 30 by default, 100 at
    most) with what each spent, and their totals."""
    from src import build_report, build_store
    try:
        limit = min(max(int(request.args.get('limit', 30)), 1), 100)
    except ValueError:
        limit = 30
    try:
        rows = build_store.history(g.user_id, limit)
    except build_store.StoreError as e:
        return _package_store_error(e)
    builds = [build_report.summary(r) for r in rows]
    return jsonify({'builds': builds, 'totals': build_report.totals(builds)})


@app.get('/api/dev/builds/<build_id>')
@require_auth
@require_builder
def dev_build(build_id):
    """One of the athlete's builds in full: the request, each turn's tool
    calls, each check's problems and the program the model was shown, the
    draft's files. 404 when it is not theirs."""
    from src import build_report, build_store
    try:
        row = build_store.get(g.user_id, build_id)
    except build_store.StoreError as e:
        return _package_store_error(e)
    return (jsonify({'build': build_report.detail(row)}), 200) if row else (jsonify({'error': 'not_found'}), 404)


_BUILDS_RESUMED = False


@app.before_request
def _resume_builds():
    """Once a process: a build left open when the last one stopped (a deploy,
    a crash) is taken up again. Its row kept the draft and the transcript."""
    global _BUILDS_RESUMED
    if _BUILDS_RESUMED:
        return None
    _BUILDS_RESUMED = True
    from src import build_store, build_worker
    try:
        if build_store.has_open():
            build_worker.kick()
    except build_store.StoreError as e:
        app.logger.warning('builds not resumed: %s', e)
    return None


@app.delete('/api/methods/<package_id>')
@require_auth
@require_methods
def delete_method(package_id):
    """Remove one of the athlete's methods: 409 `in_use` while their program
    is built from it, 404 when they have none by that id."""
    return _remove_user_package(package_id)


@app.patch('/api/methods/<package_id>')
@require_auth
@require_methods
def edit_method(package_id):
    """Rename one of the athlete's methods, or edit its words: `{name?,
    summary?, tracks?, sessions?}` (src/method_edits.py). No model, no build:
    names and notes change no program. 404 when they have none by that id,
    422 with `problems` for an edit of anything but text (numbers and
    structure change with a revise) or one the schema refuses, 503 when the
    write fails. The program built from it takes the new names at once
    (`programRenamed`); earlier blocks keep the name they ran under."""
    from src import method_edits, package_store
    body = request.get_json(silent=True)
    try:
        result = package_store.edit_text(g.user_id, package_id, body)
    except package_store.StoreError as e:
        return _package_store_error(e)
    if result is None:
        return jsonify({'error': 'not_found'}), 404
    if not result['ok']:
        return jsonify({'error': 'invalid_edit', 'problems': result['problems']}), 422
    renamed = False
    if result['changed']:
        from src import db as _db
        try:
            updated = method_edits.rename_in_program(_db.get_user_program(g.user_id) or {}, package_id, result['files'])
            if updated is not None:
                _db.save_user_program(g.user_id, updated)
                renamed = True
        except Exception as e:  # the method is saved; the program's copy catches up at its next generate
            app.logger.warning('program names not updated after a method edit: %s', e)
    return jsonify({'id': package_id, 'name': result['name'], 'revision': result['revision'],
                    'changed': result['changed'], 'programRenamed': renamed})


# A session of one of the athlete's methods, edited whole in Explore's edit
# dialog (src/method_sessions.py): read as blocks with what a save would change
# beyond the edit, written back into the method as its next revision through
# every gate, and used on the program's days ahead. "My sessions" has its own
# routes (/api/manual/sessions).

def _own_method(user_id: str, package_id: str) -> dict | None:
    """One of the athlete's methods, with its files — never "My sessions" —
    or None."""
    from src import manual_builder, package_store
    if package_id == manual_builder.package_id(package_store.owner_prefix(user_id)):
        return None
    return package_store.get_package(user_id, package_id)


def _method_session_answer(arch: dict, cat: dict) -> dict:
    """The session as the dialog reads it, with what the server derives."""
    from src import manual_builder
    try:
        return manual_builder.described(arch, cat)
    except (KeyError, IndexError, TypeError):
        # A slot that names no exercise (picked by its movement): the blocks alone.
        return {**manual_builder.from_archetype(arch), 'archetypeId': arch['id'],
                'minutes': arch.get('duration_estimate_minutes'), 'equipment': arch.get('required_equipment') or [],
                'preview': [], 'forecast': []}


@app.get('/api/methods/<package_id>/sessions/<archetype_id>')
@require_auth
@require_methods
def get_method_session(package_id, archetype_id):
    """One session of the athlete's method, as the edit dialog reads it:
    `{packageId, revision, session, losses, refusal}`. `losses` says in words
    what saving it unchanged would change for the program (empty: nothing);
    `refusal`, when set, why it cannot be edited here at all. 404 when the
    athlete has no such method or the method no such session."""
    import yaml as _yaml
    from src import manual_builder, method_sessions, package_store
    try:
        pkg = _own_method(g.user_id, package_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    path = method_sessions.archetype_path((pkg or {}).get('files') or {}, archetype_id)
    if pkg is None or path is None:
        return jsonify({'error': 'not_found'}), 404
    arch = _yaml.safe_load(pkg['files'][path]) or {}
    cat = manual_builder.catalog()
    refusal = method_sessions.not_editable(pkg['files'], archetype_id)
    _, losses = method_sessions.read(arch, cat)
    return jsonify({'packageId': package_id, 'revision': pkg['revision'],
                    'session': _method_session_answer(arch, cat), 'losses': losses, 'refusal': refusal})


@app.post('/api/methods/<package_id>/sessions/<archetype_id>/preview')
@require_auth
@require_methods
def preview_method_session(package_id, archetype_id):
    """The dialog's draft as a save would write it into the method — merged
    with what the method wrote, its minutes moved by the edit — described:
    `{session}` → `{ok, problems, session}`, as `/manual/preview`. Stores
    nothing, runs no gate. 404 no such method or session."""
    from src import manual_builder, method_sessions, package_store
    try:
        pkg = _own_method(g.user_id, package_id)
    except package_store.StoreError as e:
        return _package_store_error(e)
    if pkg is None or method_sessions.archetype_path(pkg['files'], archetype_id) is None:
        return jsonify({'error': 'not_found'}), 404
    body = request.get_json(silent=True) or {}
    cat = manual_builder.catalog()
    draft = body.get('session') if isinstance(body.get('session'), dict) else {}
    files, arch, problems = method_sessions.written(pkg['files'], archetype_id, draft, cat)
    if files is None:
        return jsonify({'ok': False, 'problems': problems, 'session': None})
    return jsonify({'ok': True, 'problems': [], 'session': _method_session_answer(arch, cat)})


@app.put('/api/methods/<package_id>/sessions/<archetype_id>')
@require_auth
@require_methods
def save_method_session(package_id, archetype_id):
    """Write the dialog's session into the athlete's method, keeping what the
    method wrote that the dialog does not show, and install it as the next
    revision through every gate. Body `{session, revision?}`. 200 `{session,
    revision, program?}` (`program`: the days ahead that have it, as a
    hand-built save answers); 404 no such method or session; 409 `stale` when
    the method changed since `revision`; 409 `not_editable`; 422 `problems`;
    429 busy; 503 when the write fails."""
    from src import manual_builder, method_sessions, package_store
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        try:
            pkg = _own_method(user_id, package_id)
            if pkg is None or method_sessions.archetype_path(pkg['files'], archetype_id) is None:
                return {'error': 'not_found'}, 404
            if b.get('revision') is not None and str(b['revision']) != str(pkg['revision']):
                return {'error': 'stale', 'revision': pkg['revision'],
                        'detail': 'This method changed since you opened the session. Open it again.'}, 409
            refusal = method_sessions.not_editable(pkg['files'], archetype_id)
            if refusal:
                return {'error': 'not_editable', 'detail': refusal}, 409
            cat = manual_builder.catalog()
            draft = b.get('session') if isinstance(b.get('session'), dict) else {}
            files, arch, problems = method_sessions.written(pkg['files'], archetype_id, draft, cat)
            if files is None:
                return {'error': 'invalid', 'problems': problems}, 422
            result = package_store.install(user_id, files)
            if not result.get('installed'):
                return {'error': 'invalid', 'problems': _manual_gate_problems(result)}, 422
            out = {'session': _method_session_answer(arch, cat), 'revision': result.get('revision')}
            ahead = _session_program_ahead(user_id, archetype_id)
            if ahead:
                out['program'] = ahead
            return out, 200
        except package_store.StoreError as e:
            app.logger.warning('method sessions: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your session could not be saved. Try again.'}, 503

    out, status = _heavy_run('package', body, run)
    return jsonify(out), status


@app.post('/api/methods/<package_id>/sessions/<archetype_id>/apply')
@require_auth
@require_methods
def apply_method_session(package_id, archetype_id):
    """Use the method's session as it is now on the program's days ahead, as
    `/api/manual/sessions/<id>/apply` does for a hand-built one; a day the
    method composes (warm-up, workout, cool-down) is composed again from its
    parts. Same body and answers."""
    from src import method_sessions, package_store
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        try:
            pkg = _own_method(user_id, package_id)
        except package_store.StoreError as e:
            app.logger.warning('method sessions: %s', e)
            return {'error': 'store_unavailable', 'detail': 'Your program could not be changed. Try again.'}, 503
        if pkg is None or method_sessions.archetype_path(pkg['files'], archetype_id) is None:
            return {'error': 'not_found'}, 404
        return _apply_session_ahead(user_id, archetype_id, b)

    out, status = _heavy_run('generate', {'apply': archetype_id, **body}, run)
    return jsonify(out), status


# ── Shared links ─────────────────────────────────────────────────────────────
# A method, the athlete's program or one session as a link
# (docs/roadmap.md item 25): https://<web host>/s/<token>. The row holds what
# the page shows (src/sharing.py, src/share_store.py); the page needs no
# sign-in, saving a method does.

def _share_url(token: str) -> str:
    base = next((o.strip() for o in _raw_origins.split(',') if o.strip()), 'http://localhost:5173')
    return f"{base.rstrip('/')}/s/{token}"


def _share_store_error(e):
    app.logger.warning('shares: %s', e)
    return jsonify({'error': 'store_unavailable', 'detail': 'The link could not be saved. Try again.'}), 503


@app.post('/api/shares')
@require_auth
def create_share():
    """Share something as a link: `{kind: package, package_id}` (a method the
    athlete sees), `{kind: program}` (their stored program, as a recipe) or
    `{kind: session, key, date?}` (one session of it, as planned). →
    `{token, url, kind, title}`. 404 when there is nothing by that name to
    share, 409 `too_many_shares` at the cap, 503 when the write fails."""
    from src import package_store, share_store, sharing
    from src.db import get_user_program
    body = request.get_json(silent=True) or {}
    kind = body.get('kind')
    try:
        if kind == 'package':
            payload = sharing.package_payload(g.user_id, str(body.get('package_id') or ''))
        elif kind in ('program', 'session'):
            program = get_user_program(g.user_id)
            program = _normalize_program_keys(program) if isinstance(program, dict) else {}
            if kind == 'program':
                payload = sharing.program_payload(g.user_id, program) if program.get('currentProgram') else None
            else:
                payload = _session_share_payload(program, str(body.get('key') or '').strip(), body.get('date'))
        else:
            return jsonify({'error': 'bad_kind', 'detail': 'kind is package, program or session'}), 422
        if payload is None:
            return jsonify({'error': 'not_found', 'detail': 'Nothing to share by that name.'}), 404
        row = share_store.create(g.user_id, kind, payload.get('name'), payload)
    except share_store.TooMany:
        return jsonify({'error': 'too_many_shares', 'detail': f'You have {share_store.MAX_LIVE} shared links. '
                        'Remove one first.'}), 409
    except (share_store.StoreError, package_store.StoreError) as e:
        return _share_store_error(e)
    return jsonify({**row, 'url': _share_url(row['token'])})


def _session_share_payload(program: dict, key: str, on) -> dict | None:
    from src import sharing
    weeks = (program.get('currentProgram') or {}).get('weeks') or []
    try:
        start = _date.fromisoformat(str(program.get('programStartDate'))[:10])
    except (ValueError, TypeError):
        return None
    tz = None
    try:
        tz = (_db.get_user_profile(g.user_id) or {}).get('timezone')
    except Exception:  # noqa: BLE001
        pass
    hit = _briefing_target(weeks, start, key, on, _today_for(tz)) if key else None
    if not hit:
        return None
    wi, day, i, _on = hit
    session = weeks[wi]['schedule'][day][i]
    return sharing.session_payload(session, weeks[wi], day, package=_watch_spec.session_package(session),
                                   modality_display=_own_modality_display(session.get('modality') or ''))


@app.get('/api/shares')
@require_auth
def list_shares():
    """The athlete's own live links, newest first."""
    from src import share_store
    try:
        rows = share_store.list_for(g.user_id)
    except share_store.StoreError as e:
        return _share_store_error(e)
    return jsonify({'shares': [{**r, 'url': _share_url(r['token'])} for r in rows], 'limit': share_store.MAX_LIVE})


@app.delete('/api/shares/<token>')
@require_auth
def revoke_share(token):
    """Revoke one of the athlete's links: it answers 404 from then on. 404
    when it is not theirs."""
    from src import share_store
    try:
        if not share_store.revoke(g.user_id, token):
            return jsonify({'error': 'not_found'}), 404
    except share_store.StoreError as e:
        return _share_store_error(e)
    return jsonify({'revoked': True})


@app.get('/api/shares/<token>')
def get_share(token):
    """A link's page, for anyone who has it: the session, the method as
    Explore describes it, or the program's summary with the methods it needs —
    never a package's files. Signed in, also `availability` (which of those
    methods the viewer has: shipped, have, different, missing) and, for a
    program, `recipe`: generate's body with the viewer's own ids. 404 for an
    unknown or revoked link."""
    from src import auth as _auth, package_store, share_store, sharing
    try:
        share = share_store.get(token)
        if share is None:
            return jsonify({'error': 'not_found', 'detail': 'This link is no longer shared.'}), 404
        doc = sharing.document(share)
        viewer = _auth.optional_user_id()
        if viewer:
            doc['availability'] = {**sharing.availability(share, viewer), 'canSave': _builder_mode() != 'off'}
            if share['kind'] == 'program':
                doc['recipe'] = sharing.recipe_for(share, viewer)
    except (share_store.StoreError, package_store.StoreError) as e:
        return _share_store_error(e)
    resp = jsonify(doc)
    resp.headers['Cache-Control'] = 'private, no-cache'
    resp.headers['Vary'] = 'Authorization'
    return resp


@app.post('/api/shares/<token>/save')
@require_auth
@require_methods
def save_share(token):
    """Save a link's methods to the athlete's own: each package the link needs
    and they lack, renamed to their id prefix and installed through every gate
    (borrowed ones first). `{replace?: true}` overwrites a copy of theirs that
    differs. 200 `{installed: [{id, name}]}`; 404 unknown link; 409 `different`
    (with the methods) without `replace`; 422 with the gate's `problems`; 429
    while another check runs; 503 when the write fails."""
    from src import package_store, share_store, sharing
    body = request.get_json(silent=True) or {}
    user_id = g.user_id
    try:
        share = share_store.get(token)
    except share_store.StoreError as e:
        return _share_store_error(e)
    if share is None:
        return jsonify({'error': 'not_found', 'detail': 'This link is no longer shared.'}), 404

    def run(b):
        try:
            result = sharing.save(share, user_id, replace=bool(b.get('replace')))
        except sharing.Different as e:
            return {'error': 'different', 'methods': e.methods,
                    'detail': 'You already have another version of this method.'}, 409
        except package_store.StoreError as e:
            app.logger.warning('user_packages: %s', e)
            return {'error': 'store_unavailable', 'detail': 'The method could not be saved. Try again.'}, 503
        if not result['ok']:
            cap = any(p.get('code') == 'too_many_packages' for p in result['problems'])
            return {**result, 'error': 'too_many_packages' if cap else 'not_installable'}, (409 if cap else 422)
        return result, 200

    out, status = _heavy_run('share_save', {'token': token, **body}, run)
    return jsonify(out), status


@app.get('/api/dev/model-map')
@require_auth
@require_authoring
def dev_model_map():
    """How the model's parts act on each other — each interaction with what
    it reads, what the engine decides and the code that carries it — and
    which engine each track the asker sees runs on (for Dev Lab ▸ Model
    Interactions; tools/model_map.json, src/model_map.py)."""
    from src import model_map
    return jsonify(model_map.report())


@app.get('/api/dev/package-spec')
@require_auth
@require_authoring
def dev_package_spec():
    """How to write a package — docs/schemas/PACKAGE_SPEC.md, whole and by
    section — with what the asking athlete needs to write one of their own:
    their id prefix and the limits (for the package builder and the Dev Lab)."""
    from src import package_spec, package_store
    return jsonify({'spec': package_spec.text(), 'sections': package_spec.sections(),
                    'prefix': package_store.owner_prefix(g.user_id),
                    'limits': {'files': package_store.MAX_FILES, 'bytes': package_store.MAX_BYTES,
                               'packages': package_store.MAX_PACKAGES}})


@app.get('/api/dev/portability')
@require_auth
@require_authoring
def dev_portability():
    """What each package brings in its folder and what it still needs outside
    it, with the gaps no package can close yet (for the Dev Lab; src/portability.py)."""
    from src import portability
    return jsonify(portability.report())


# The impact and constraint-change routes run several generations each (up to
# seven, a few seconds apiece) on a 256 MB machine serving four threads. One
# runs at a time in the process and one per athlete; a request that finds the
# gate taken answers 429 at once, never waiting on it — four threads parked on
# a 20 s wait were the whole pool, and the watch's sync queued behind them
# (test_worker_stalls.py). The clients retry a 429.
#
# Only impact answers are cached, small ones, for ten minutes, keyed on the
# body and the athlete's day: a constraint-change answer carries a whole
# generated program (~1 MB, several as dicts), and the clients already keep
# theirs per program revision. The generator reads state the body does not
# carry (a contract's confirmed sessions), so nothing is kept long.
from src import heavy as _heavy
_HEAVY_GATE = _heavy.GATE   # shared with the package builder's worker (src/heavy.py)
_HEAVY_USERS: set = set()
_HEAVY_LOCK = threading.Lock()   # guards _HEAVY_USERS and _HEAVY_CACHE
_HEAVY_CACHE: 'dict[str, tuple[float, tuple[dict, int]]]' = {}
_HEAVY_CACHE_MAX = 8
_HEAVY_CACHE_TTL = 600
_HEAVY_CACHE_MAX_BYTES = 512 * 1024


def _heavy_run(kind: str, body: dict, run, cache: bool = False):
    """`run(body)` → (dict, status), one at a time; busy answers 429
    `{busy: true}`. `cache` keeps a small 200 answer for ten minutes."""
    import hashlib
    import time
    user = getattr(g, 'user_id', None)
    key = hashlib.sha256(json.dumps([kind, user, _date.today().isoformat(), body],
                                    sort_keys=True, default=str).encode()).hexdigest()
    now = time.monotonic()
    with _HEAVY_LOCK:
        hit = _HEAVY_CACHE.get(key) if cache else None
        if hit and now - hit[0] < _HEAVY_CACHE_TTL:
            return hit[1]
        if user in _HEAVY_USERS:
            return {'busy': True, 'detail': 'Still working on your last request.'}, 429
        _HEAVY_USERS.add(user)
    try:
        if not _HEAVY_GATE.acquire(blocking=False):
            return {'busy': True, 'detail': 'The server is busy; trying again.'}, 429
        try:
            out = run(body)
        finally:
            _HEAVY_GATE.release()
    finally:
        with _HEAVY_LOCK:
            _HEAVY_USERS.discard(user)
    if cache and out[1] == 200 and len(json.dumps(out[0], default=str)) <= _HEAVY_CACHE_MAX_BYTES:
        with _HEAVY_LOCK:
            for stale in [k for k, (at, _) in _HEAVY_CACHE.items() if now - at >= _HEAVY_CACHE_TTL]:
                _HEAVY_CACHE.pop(stale, None)
            while len(_HEAVY_CACHE) >= _HEAVY_CACHE_MAX:
                _HEAVY_CACHE.pop(next(iter(_HEAVY_CACHE)), None)
            _HEAVY_CACHE[key] = (now, out)
    return out


@app.post('/api/programs/impact')
@require_auth
def program_impact():
    """The program preview's "Held back": what the athlete's equipment, injuries,
    level and proficiency change against a reference with nothing in the way,
    and what would restore it (src/constraint_impact.py). Generate's body."""
    body = request.get_json(silent=True) or {}
    out, status = _heavy_run('impact', body, _constraint_impact, cache=True)
    return jsonify(out), status


def _constraint_impact(body: dict) -> tuple[dict, int]:
    """The constraint-impact runs for generate's `body`.

    Takes generate's body (plus an optional `reference: {equipment,
    training_level}`) and generates the athlete's program, a reference with
    nothing in the way, and one run per constraint with only that one lifted —
    up to seven generations, on at most 12 weeks. An event date would size the
    program to the event, so it is dropped: the start phase is the request's.
    A request the generator refuses (no weeks: a training contract that cannot
    run as written, or an infeasible schedule) is answered with what alone
    would let it generate.
    """
    import copy as _copy
    from src import constraint_impact
    from src.selector import _get_unlocked

    body = _copy.deepcopy(body)
    body.pop('event_date', None)
    body.pop('persist', None)
    try:
        body['num_weeks'] = max(1, min(int(body.get('num_weeks') or 4), 12))
    except (TypeError, ValueError):
        body['num_weeks'] = 4
    override = body.pop('reference', None) or {}

    actual, status = _generated_json(_generate_program_inner(_copy.deepcopy(body)))

    def _with_patch(patch: dict) -> dict:
        """The request with a refusal's fix applied (src/refusals.apply_patch);
        a track or start phase the body names is the body's to change."""
        from src import refusals
        variant = _copy.deepcopy(body)
        variant['constraints'] = refusals.apply_patch(variant.get('constraints') or {}, patch)
        for key in ('track_id', 'start_phase'):
            if key in patch:
                variant[key] = patch[key]
        if 'days_per_week' in patch or 'session_time_minutes' in patch:
            # What the athlete's own days were is no longer the question.
            for key in ('preferred_days', 'forced_rest_days'):
                variant['constraints'].pop(key, None)
        program, st = _generated_json(_generate_program_inner(variant))
        return program if st == 200 else {'weeks': [], **(program if isinstance(program, dict) else {})}

    if status != 200 or not actual.get('goal'):
        if status != 422 or not isinstance(actual, dict) or not actual.get('reasons'):
            return actual, status
        # A request refused before any program could be tried (an unknown
        # track, a body no engine reads): explained like any refusal, never
        # handed back as a bare status.
        followed = constraint_impact.follow_fixes(actual, _with_patch)
        return constraint_impact.explain_refusal(actual, {}, {}, {}, followed), 200
    refused = not actual.get('weeks')
    followed = constraint_impact.follow_fixes(actual, _with_patch) if refused else None

    athlete = actual['constraints']
    # The comparison runs count weeks as the request did: a stretched answer's
    # constraints say `counted: calendar`, and read with the request's own
    # `num_weeks` they would build a program half as long and call the rest "added".
    asked_fit = (body.get('constraints') or {}).get('schedule_fit')
    if asked_fit is None:
        athlete = {k: v for k, v in athlete.items() if k != 'schedule_fit'}
    else:
        athlete = {**athlete, 'schedule_fit': asked_fit}
    goal = actual['goal']
    data = loader.load_all_data()
    lib = provenance.scope(data, provenance.resolve_source_policy(goal))
    # The start phase's framework: the first week's, or for a refusal the
    # phase the request starts at.
    framework_id = (actual.get('weeks') or [{}])[0].get('framework') or next(
        (p.get('framework_id') for p in goal.get('phase_sequence') or []
         if p.get('phase_id') == athlete.get('start_phase')),
        ((goal.get('phase_sequence') or [{}])[0]).get('framework_id'))
    try:
        framework = loader.load_framework(framework_id)
    except (FileNotFoundError, TypeError):
        framework = None
    # The reference's level first, then what a contract asks of that level.
    level = constraint_impact.reference_constraints(athlete, lib, framework, override)['training_level']
    reference = constraint_impact.reference_constraints(
        athlete, lib, framework, override, constraint_impact.contract_requirements(goal, level))
    runs = {'reference': reference, **constraint_impact.relaxations(athlete, reference)}
    if refused and followed and followed['generates']:
        # The refusal's own fixes reach a program: nothing more to try.
        runs = {}
    elif refused:
        probe = constraint_impact.schedule_probe(athlete, framework)
        if probe:
            runs['schedule'] = probe

    programs: dict = {}
    for name, cons in runs.items():
        variant = _copy.deepcopy(body)
        variant['constraints'] = _copy.deepcopy(cons)
        if not cons.get('injury_flags'):
            variant['custom_injury_flags'] = []
        program, st = _generated_json(_generate_program_inner(variant))
        programs[name] = program if st == 200 else {'weeks': []}

    exercises = {**data['exercises'], **lib['exercises']}
    # The request's own flags, as the generator merges them.
    flags = {**data['injury_flags'], **{f['id']: f for f in body.get('custom_injury_flags') or [] if f.get('id')}}
    lifts = constraint_impact.describe_lifts(
        athlete, {k: v for k, v in runs.items() if k != 'reference'}, exercises, flags)
    if refused:
        return constraint_impact.explain_refusal(
            actual, {name: bool(p.get('weeks')) for name, p in programs.items()}, lifts, reference, followed), 200

    if not programs['reference'].get('weeks'):
        # Nothing to compare against: every session would read as "added".
        return {'feasible': True, 'reference_generates': False, 'lifts': lifts,
                'reference': {k: reference.get(k) for k in ('equipment', 'training_level', 'mastered_exercises',
                                                             *(key for _, key in _implements.count_keys(reference)))
                              if k in reference},
                'detail': 'The reference with nothing in the way does not generate, so there is '
                          'nothing to compare the program with.'}, 200
    level_now = athlete.get('training_level', 'intermediate')
    # Per package, as the selector unlocks for an archetype's own package.
    unlocked = {pkg: _get_unlocked(level_now, lib['exercises'], {pkg: (lib['level_seeds'] or {}).get(pkg, {})})
                for pkg in {ex.get('_package') for ex in lib['exercises'].values() if ex.get('_package')}}
    result = constraint_impact.analyse(
        actual, programs.pop('reference'), programs,
        constraints=athlete, reference_constraints=reference,
        exercises=exercises,
        archetypes={a['id']: a for a in data['archetypes'] if a.get('id')},
        injury_flags=flags,
        unlocked=unlocked,
    )
    return {'feasible': True, 'validation': actual.get('validation'), 'lifts': lifts, **result}, 200


@app.post('/api/programs/constraint-change')
@require_auth
def program_constraint_change():
    """Does a profile change change the program? Generate's body for the
    remaining weeks with the profile's constraints, plus `baseline_constraints`:
    the same request with the program's own. Both are generated and lined up
    session by session (constraint_impact.diff_programs), so the answer is the
    change's own effect — not the athlete's swaps on the stored plan, nor what
    the generator does differently since it was built. `program` (the tail with
    the new constraints) comes back only when something changed, for the
    preview and the apply.
    """
    body = request.get_json(silent=True) or {}
    if not isinstance(body.get('baseline_constraints'), dict) or not isinstance(body.get('constraints'), dict):
        return jsonify({'error': 'constraints and baseline_constraints are required'}), 422
    out, status = _heavy_run('constraint-change', body, _constraint_change)
    return jsonify(out), status


def _constraint_change(body: dict) -> tuple[dict, int]:
    import copy as _copy
    from src import constraint_impact

    after_body = _copy.deepcopy(body)
    after_body.pop('persist', None)
    before_body = _copy.deepcopy(after_body)
    before_body['constraints'] = before_body.pop('baseline_constraints')
    after_body.pop('baseline_constraints', None)
    if 'baseline_custom_injury_flags' in before_body:
        before_body['custom_injury_flags'] = before_body.pop('baseline_custom_injury_flags')
    after_body.pop('baseline_custom_injury_flags', None)

    before, st_before = _generated_json(_generate_program_inner(before_body))
    after, st_after = _generated_json(_generate_program_inner(after_body))
    if st_after != 200:
        return after, st_after
    if st_before != 200 or not before.get('weeks'):
        # Nothing to compare with: the program as it stands could not be
        # rebuilt. Never "unaffected" — that would record the new settings
        # on a program nobody checked — so the profile's version, built or
        # refused, is what the client offers.
        return {'affected': True, 'comparable': False,
                'sessions': {'total': 0, 'changed': 0}, 'first_week_number': None, 'changes': [],
                'program': after, 'validation': after.get('validation'),
                **({'refused': True, 'reasons': (after.get('refusal') or {}).get('reasons') or []}
                   if not after.get('weeks') else {})}, 200
    diff = constraint_impact.diff_programs(before, after)
    # The profile's settings refuse the program: said as that, with why — it
    # used to read as a change that removes every session.
    refusal = ({'refused': True, 'reasons': (after.get('refusal') or {}).get('reasons') or []}
               if not after.get('weeks') else {})
    return {**diff, 'comparable': True, 'validation': after.get('validation'), **refusal,
            **({'program': after} if diff['affected'] else {})}, 200


@app.post('/api/sessions/generate')
@require_auth
def generate_session():
    """Generate a single replacement session for a given modality/phase/constraints.

    Accepts optional primary_sources (philosophy IDs) to prefer archetypes from those philosophies.
    Accepts optional archetype_id to force a specific archetype (Browse tab);
    without it the selector chooses the best-fit archetype (Generate tab).
    """
    import traceback as _tb
    body = request.get_json(silent=True) or {}
    if body.get('add'):
        body = _add_profile_defaults(body)
    try:
        return _generate_session_inner(body)
    except Exception as e:
        msg = _tb.format_exc()
        with open(os.path.join(tempfile.gettempdir(), 'api_errors.txt'), 'a') as _f:
            import json as _json
            _f.write(f'session-generate body: {_json.dumps(body)}\n{msg}\n---\n')
        raise


def _add_settings(overrides: dict | None, custom_injury_flags: list | None = None) -> dict:
    """The settings a one-off session runs on for the signed-in athlete
    (`session_add.effective`): their profile, the stored program's session
    length, and what the sheet changed for this session over them."""
    from src import session_add
    from src.db import get_user_profile, get_user_program
    try:
        profile = get_user_profile(g.user_id) or {}
    except Exception:  # noqa: BLE001 — no profile to read: the defaults, named in `assumed`
        profile = {}
    try:
        program = ((get_user_program(g.user_id) or {}).get('currentProgram') or {}).get('constraints') or {}
    except Exception:  # noqa: BLE001
        program = {}
    return session_add.effective(profile, overrides, program, custom_injury_flags)


def _add_profile_defaults(body: dict) -> dict:
    """An add whose body leaves a setting out takes the athlete's profile for
    it. The phone sent only minutes and fatigue until 1.60, and the route
    assumed an intermediate with a barbell gym; what a body does say stands."""
    sent = dict(body.get('constraints') or {})
    try:
        settings = _add_settings(None)
    except Exception:  # noqa: BLE001 — never fail an add for its defaults
        return body
    out = dict(body)
    out['constraints'] = {**settings['constraints'], **sent}
    if 'custom_injury_flags' not in body:
        # The profile's own custom injuries, for the flags this session keeps:
        # a client that sends the ids (the phone) need not send what they mean.
        kept = set(out['constraints'].get('injury_flags') or [])
        out['custom_injury_flags'] = [f for f in settings['custom_injury_flags'] if f['id'] in kept]
    return out


def _prog_model_for(modality: str, body: dict, data: dict) -> str:
    """The progression model that writes a single session's loads: the week's
    framework's `progression_overrides` (Filly prescribes RPE), else the
    modality's — as the generator decides, so a swapped or regenerated
    session matches the rest of its week."""
    fw = loader.load_all_frameworks().get(body.get('framework_id')) if body.get('framework_id') else None
    from src.training_contract import resolve_model
    return resolve_model(fw or {}, modality, data['modalities'])


def _week_phase_rules(body: dict, philosophy_ids) -> tuple[frozenset, float | None, dict]:
    """(exclude_exercises, deload share, weekly ramps) for the week a single-session route edits.

    The client sends the week's `phase_id` and `framework_id`; without them
    (an older client) nothing is excluded and the model defaults apply, as
    before. The phone sends no philosophy ids for a session regenerate, so the
    phase is looked up across every package, narrowed by the framework.
    """
    phase_id, framework_id = body.get('phase_id'), body.get('framework_id')
    phils = loader.load_philosophies()
    wanted = [p for p in phils if p.get('id') in set(philosophy_ids or [])] or phils
    rules = phases.phase_rules(wanted, phase_id, framework_id)
    fw = loader.load_all_frameworks().get(framework_id) if framework_id else None
    keep = ((fw or {}).get('deload_protocol') or {}).get('volume_reduction_pct')
    return frozenset(rules['exclude_exercises']), keep, ramps_for(fw)


def _week_level_policy(body: dict, philosophy_ids) -> dict | None:
    """The level policy of the track whose week a single-session route edits
    (src/level_scaling.py), found by the week's phase as `_week_phase_rules`
    finds its rules; None for a track that has not opted in."""
    phils = loader.load_philosophies()
    wanted = [p for p in phils if p.get('id') in set(philosophy_ids or [])] or phils
    return phases.phase_rules(wanted, body.get('phase_id'), body.get('framework_id')).get('level_policy')


def _added_provenance(arch: dict) -> dict | None:
    """The package an added session came from, borrowed when it is not one of
    the stored program's (the web badges it "via <label>")."""
    pkg = (arch or {}).get('_package')
    if not pkg:
        return None
    try:
        from src.db import get_user_program
        goal = ((get_user_program(g.user_id) or {}).get('currentProgram') or {}).get('goal') or {}
    except Exception:
        goal = {}
    if pkg in (goal.get('primary_sources') or []):
        return {'package': pkg, 'borrowed': False}
    name = next((p.get('name') for p in loader.load_philosophies() if p.get('id') == pkg), None)
    return {'package': pkg, 'borrowed': True, **({'label': name} if name else {})}


def _generate_session_inner(body):
    # `add`: a session the athlete adds on the fly (a rest day's mobility).
    # It touches no contract module and no template day, so neither refuses
    # it, and it may come from any package (badged when not the program's).
    add = bool(body.get('add'))
    primary_sources = body.get('primary_sources', [])  # Philosophy IDs
    if add:
        primary_sources = []
    elif body.get('lane_key'):
        # A composed program's session: its own track's package.
        primary_sources = [body['lane_key'].split('/')[0]]
    modality = body.get('modality')
    phase    = body.get('phase')
    week_in_phase = body.get('week_in_phase', 1)
    is_deload = bool(body.get('is_deload', False))

    if not modality:
        return jsonify({'detail': 'modality is required'}), 400
    if not phase:
        return jsonify({'detail': 'phase is required'}), 400

    constraints = dict(body.get('constraints', {}))
    if 'equipment' in constraints:
        constraints['equipment'] = _equipment.canonical(constraints['equipment'])
    constraints.setdefault('session_time_minutes', 75)
    constraints.setdefault('training_level', 'intermediate')
    constraints.setdefault('equipment', ['barbell', 'rack', 'plates', 'kettlebell',
                                          'pull_up_bar', 'ruck_pack', 'open_space'])
    constraints.setdefault('injury_flags', [])
    constraints.setdefault('fatigue_state', 'normal')
    _fill_sex(constraints)

    # Build minimal goal-like dict for populate_session (only needs primary_sources)
    goal = {'primary_sources': primary_sources}

    data = loader.load_all_data()

    # Merge custom injury flags
    extra_injury_flags: dict = {}
    for flag in body.get('custom_injury_flags', []):
        flag_id = flag.get('id')
        if flag_id:
            extra_injury_flags[flag_id] = flag
            if flag_id not in constraints['injury_flags']:
                constraints['injury_flags'].append(flag_id)
    merged_injury_flags = {**data['injury_flags'], **extra_injury_flags}

    policy = provenance.resolve_source_policy(goal)
    lib = provenance.scope(data, policy)
    archetypes_filtered = lib['archetypes']

    # Resolve forced archetype if archetype_id provided (Browse tab)
    archetype_id = body.get('archetype_id')
    forced_arch: dict | None = None
    if archetype_id:
        forced_arch = next((a for a in data['archetypes'] if a.get('id') == archetype_id), None)
        if forced_arch is None:
            return jsonify({'detail': f'Archetype {archetype_id!r} not found'}), 404
        # A hand-picked archetype was never checked against the policy.
        if policy.strict and not provenance.allows_archetype(forced_arch, policy):
            return jsonify({
                'detail': (
                    f"Archetype {archetype_id!r} belongs to "
                    f"{forced_arch.get('_package')!r}, which "
                    f"{policy.describe()} does not draw from."
                )
            }), 422
        # Use the archetype's own modality — the request modality is the session being replaced
        modality = forced_arch.get('modality', modality)

    if not add and _stored_contract(body.get('lane_key'), (forced_arch or {}).get('_package')):
        return jsonify({'detail': 'Regenerate this contract program to replace a module while preserving its progression.'}), 422
    phase_excluded, deload_keep, ramps = _week_phase_rules(body, primary_sources)
    session_stub = {'modality': modality, 'is_deload': is_deload}
    framework = loader.load_all_frameworks().get(body.get('framework_id')) or {}
    pick_phase = phase
    day_spec = body.get('compose_day')
    if isinstance(day_spec, dict):
        # A day a method composes, composed again from its parts as they are
        # now (an edited session used on the days ahead: src/session_apply.py),
        # as week_template.plan_week composes it.
        from src import week_template
        categories = framework.get('categories') or {}
        by_id = {a['id']: a for a in data['archetypes'] if a.get('id')}
        pieces = [(p.get('category'), by_id.get(p.get('archetype_id'))) for p in day_spec.get('pieces') or []
                  if isinstance(p, dict)]
        if not pieces or any(a is None or c not in categories for c, a in pieces):
            return jsonify({'detail': "This day's workouts are no longer in its method."}), 422
        part = {k: by_id.get((day_spec.get(k) or {}).get('archetype_id')) for k in ('warm_up', 'cool_down')}
        light = bool(day_spec.get('light'))
        forced_arch = week_template.compose(
            pieces, part['warm_up'], light, categories, constraints.get('training_level'),
            float((framework.get('progression_defaults') or {}).get('light_share', 0.8)), cool=part['cool_down'])
        first = pieces[0][0]
        modality = categories[first]['modality']
        # Generation fills a day before it marks the week's deload (generator.py), so
        # a composed day keeps its minutes in a deload week; the answer still says it.
        session_stub['is_deload'] = False
        session_stub.update({
            'modality': modality, 'category': first,
            'category_name': ' + '.join(categories[c]['name'] for c, _ in pieces),
            'pieces': [{'category': c, 'archetype_id': a['id'], 'name': a['name']} for c, a in pieces],
            **{k: {'archetype_id': a['id'], 'name': a['name']} for k, a in part.items() if a}})
    if add and forced_arch is None:
        # Every session of the kind, named workouts included (the library's
        # mobility is all ATG's and Kelly Starrett's own days, which the
        # selector never picks by modality): those the athlete can do as
        # written, in any phase they name, within the session's time (else the
        # shortest), one at random so Try Again offers another.
        import random
        from src import session_add
        fits = [(a, kind) for a, kind, misfit in session_add.survey(
                    data, constraints, merged_injury_flags, phase, week_in_phase,
                    exclude=phase_excluded, modality=modality) if misfit is None]
        if body.get('list_candidates'):
            # Every session that fits, for a caller that lets the athlete pick
            # (a temporary change's stand-ins) instead of one at random.
            return jsonify({'candidates': [
                {'archetype_id': a.get('id'), 'name': a.get('name'), 'modality': a.get('modality'),
                 'minutes': a.get('duration_estimate_minutes'), 'package': a.get('_package')}
                for a, _ in fits]})
        if fits:
            minutes = constraints.get('session_time_minutes') or 75
            pool = [f for f in fits if (f[0].get('duration_estimate_minutes') or 0) <= minutes] \
                or [min(fits, key=lambda f: f[0].get('duration_estimate_minutes') or 0)]
            pool = [f for f in pool if f[0].get('id') != body.get('current_archetype_id')] or pool
            forced_arch, pick_phase = random.choice(pool)
    if not add and forced_arch is None and framework.get('categories'):
        # A templated day (Horsemen's): another named workout of its category,
        # as written, never a generic session of the modality.
        import random
        from src import week_template
        from src.generator import _fits_as_written
        def _probe(a):
            return populate_session({'modality': a.get('modality')}, goal, constraints, lib['exercises'],
                                    archetypes_filtered, merged_injury_flags, phase, week_in_phase,
                                    forced_archetype=a, exercises_by_package=lib.get('exercises_by_package'),
                                    policy=policy, level_seeds=lib.get('level_seeds'),
                                    exclude_exercise_ids=phase_excluded, pinned_lifts=None, unfilled_cache={})
        day = week_template.regenerate_day(
            framework, body.get('category'), modality, constraints,
            {a['id']: a for a in archetypes_filtered},
            lambda a, minutes: (a.get('duration_estimate_minutes') or 0) <= minutes
                and _fits_as_written(a, constraints, phase, _probe),
            random.choice, exclude={body.get('current_archetype_id')} - {None})
        if day is None:
            return jsonify({'detail': 'No workout of this day fits as written (equipment, injuries, time).'}), 422
        forced_arch = day.pop('_forced_archetype')
        session_stub.update(day)
        modality = day['modality']
    if add and forced_arch is not None and forced_arch.get('_package'):
        # An added session is filled as its own package fills it: with the
        # movements that package declares it borrows (a hand-built session's
        # exercises are all another package's).
        owner = provenance.resolve_source_policy({'primary_sources': [forced_arch['_package']]})
        policy = provenance.SourcePolicy(owner_packages=policy.owner_packages, borrows=owner.borrows,
                                         strict=policy.strict)
    populated = populate_session(
        session_stub, goal, constraints,
        lib['exercises'], archetypes_filtered,
        merged_injury_flags, pick_phase, week_in_phase,
        forced_archetype=forced_arch,
        exercises_by_package=lib.get('exercises_by_package'),
        policy=policy,
        level_seeds=lib.get('level_seeds'),
        exclude_exercise_ids=phase_excluded,
        deload_keep=deload_keep,
    )

    if populated.get('archetype') is None:
        if add:
            return jsonify({'detail': f"No {modality.replace('_', ' ')} session fits your level, "
                                      f"equipment, injuries and time."}), 422
        return jsonify({'detail': f'No archetype found for {modality!r} in phase {phase!r}'}), 422

    # Apply progression loads
    prog_model = _prog_model_for(modality, body, data)
    if add and (populated.get('archetype') or {}).get('pool_only'):
        prog_model = 'as_written'   # another package's named workout: its own load text
    if prog_model == 'as_written' and not (populated.get('archetype') or {}).get('pool_only'):
        # As written means the source's own workouts; any other archetype
        # keeps its modality's model (it has no load text to show).
        prog_model = (data['modalities'].get(modality) or {}).get('progression_model', 'linear_load')
    track_policy = _week_level_policy(body, goal['primary_sources'])
    for ea in populated.get('exercises', []):
        if ea.get('exercise') is None:
            continue
        ea['load'] = calculate_load(
            ea['exercise'],
            ea['slot'],
            prog_model,
            week_in_phase,
            phase,
            constraints.get('training_level', 'intermediate'),
            is_deload,
            session_time_minutes=constraints.get('session_time_minutes', 75),
            deload_keep=deload_keep,
            ramps=ramps,
            level_policy=_generator._slot_level_policy(populated, ea, track_policy),
            sex=constraints.get('sex'),
        )

    arch = populated.get('archetype', {})
    icon = _session_icon.session_icon(populated)
    cleaned = [_clean_exercise_assignment(ea) for ea in populated.get('exercises', [])]
    blocks = _session_blocks.for_session({'archetype': arch, 'exercises': cleaned})
    return jsonify({
        'modality':  modality,
        'archetype': arch,
        **({'icon': icon} if icon else {}),
        **({'blocks': blocks} if blocks else {}),
        # An extra: counted only once done (analytics.context.Context.sessions).
        **({'added': True, 'provenance': _added_provenance(arch)} if add else {}),
        'is_deload': is_deload,
        **{k: populated[k] for k in ('category', 'category_name', 'pieces', 'warm_up', 'cool_down') if populated.get(k)},
        'duration_min': arch.get('duration_estimate_minutes') if arch else None,
        'exercises': cleaned,
    })


def _add_target(body: dict) -> tuple[list, int, str | None, dict]:
    """(stored weeks, week index, day name, the week) an add is for, from the
    body's `week_index` + `day`. A draft's day (nothing stored) has no weeks
    to read around it."""
    from src.db import get_user_program
    try:
        weeks = ((get_user_program(g.user_id) or {}).get('currentProgram') or {}).get('weeks') or []
    except Exception:  # noqa: BLE001
        weeks = []
    try:
        index = int(body.get('week_index'))
    except (TypeError, ValueError):
        index = -1
    week = weeks[index] if 0 <= index < len(weeks) else {}
    return weeks, index, body.get('day'), week


def _add_library(body: dict, settings: dict) -> tuple[dict, dict]:
    """(the library document, what the days around the target day load)."""
    from src import session_add
    data = loader.load_all_data()
    constraints = dict(settings['constraints'])
    _fill_sex(constraints)
    flags = {**data['injury_flags'], **{f['id']: f for f in settings['custom_injury_flags']}}
    weeks, index, day, week = _add_target(body)
    phase = body.get('phase') or week.get('phase') or 'base'
    near = session_add.neighbours(weeks, index, day, data['modalities']) if index >= 0 and day else []
    found = session_add.survey(data, constraints, flags, phase, body.get('week_in_phase') or 1)
    try:
        from src.db import get_user_program
        goal = ((get_user_program(g.user_id) or {}).get('currentProgram') or {}).get('goal') or {}
    except Exception:  # noqa: BLE001
        goal = {}
    doc = session_add.document(
        found, data, constraints,
        {fid: (f.get('name') or f.get('description') or fid.replace('_', ' ')) for fid, f in flags.items()},
        {p.get('id'): p.get('name') for p in loader.load_philosophies()},
        goal.get('primary_sources') or [], session_add.own_package_ids(), near)
    return doc, session_add.day_loaded(near)


@app.post('/api/sessions/add-options')
@require_auth
def session_add_options():
    """What the athlete can add to a day, on which settings (src/session_add.py).

    Body `{week_index?, day?, phase?, week_in_phase?, overrides?: {equipment,
    injury_flags, training_level, session_time_minutes, fatigue_state},
    custom_injury_flags?}`. Answers the settings (`constraints`, the
    `profile`'s own, which keys `differs`, what was `assumed`), what the days
    around the day load (`day`), every session in view with whether it fits
    and why not (`sessions`, `kinds`, `packages`), and whether a session can
    be described (`compose`). The profile is never written."""
    from src import session_add
    body = request.get_json(silent=True) or {}
    try:
        settings = _add_settings(body.get('overrides'), body.get('custom_injury_flags'))
    except session_add.Invalid as exc:
        return jsonify({'detail': str(exc)}), 422
    library, day = _add_library(body, settings)
    return jsonify({**{k: settings[k] for k in ('constraints', 'profile', 'differs', 'assumed')},
                    'customInjuryFlags': settings['custom_injury_flags'],
                    'day': day, **library, 'compose': _composer_state(g.user_id)})


_COMPOSE_WORDS = {
    'not_enabled': 'Describing a session is not available for this account. Pick one from the library.',
    'no_model_key': 'Sessions cannot be written from a description right now. Pick one from the library.',
    'daily_limit': "You have used today's described sessions. Pick one from the library, or come back tomorrow.",
}


@app.post('/api/sessions/compose')
@require_auth
def compose_session():
    """A one-off session written from the athlete's words (src/session_composer.py).

    Body `{description, intensity?, overrides?, custom_injury_flags?,
    week_index?, day?, phase?, previous?: {draft, feedback?}}` → 200
    `{session, draft, why, compose}`: the session as an add answers it
    (`added`, `generated`, its archetype inline), the hand-built draft it was
    read from (what "Keep in My sessions" posts to /manual/sessions) and the
    model's sentence. Nothing is stored. 422 `{detail, reasons}` for words
    that are no session or a draft the engine refuses; 403 `not_enabled`;
    429 `busy` (one a athlete at a time) or `daily_limit`; 503
    `composer_unavailable`."""
    from src import refusals, session_add, session_compose_store, session_composer
    body = request.get_json(silent=True) or {}
    user_id = g.user_id
    state = _composer_state(user_id)
    if not state['available']:
        code = state['reason']
        status = {'not_enabled': 403, 'no_model_key': 503, 'daily_limit': 429}[code]
        return jsonify({'error': 'composer_unavailable' if code == 'no_model_key' else code,
                        'detail': _COMPOSE_WORDS[code], 'compose': state}), status
    asked, problem = session_composer.read_request(body)
    if asked is None:
        return jsonify({'detail': problem, 'reasons': [refusals.reason(
            'COMPOSE_REQUEST', problem, cause='request')]}), 422
    try:
        settings = _add_settings(body.get('overrides'), body.get('custom_injury_flags'))
    except session_add.Invalid as exc:
        return jsonify({'detail': str(exc)}), 422
    with _COMPOSING_LOCK:
        if user_id in _COMPOSING:
            return jsonify({'error': 'busy', 'busy': True,
                            'detail': 'A session is still being written. Give it a moment.'}), 429
        _COMPOSING.add(user_id)
    today = _user_today(user_id)
    try:
        data = loader.load_all_data()
        constraints = dict(settings['constraints'])
        _fill_sex(constraints)
        flags = {**data['injury_flags'], **{f['id']: f for f in settings['custom_injury_flags']}}
        weeks, index, day, week = _add_target(body)
        near = session_add.neighbours(weeks, index, day, data['modalities']) if index >= 0 and day else []
        phase = body.get('phase') or week.get('phase') or 'base'
        try:
            made = session_composer.compose(asked, data, constraints, flags,
                                            session_add.day_loaded(near)['text'], phase)
        except session_composer.Declined as exc:
            session_compose_store.record(user_id, today, asked['description'], 'declined')
            return jsonify({'detail': str(exc), 'compose': _composer_state(user_id),
                            'reasons': [refusals.reason('COMPOSE_DECLINED', str(exc), cause='request')]}), 422
        except session_composer.Unbuildable as exc:
            session_compose_store.record(user_id, today, asked['description'], 'unbuildable',
                                         usage=getattr(exc, 'usage', None))
            text = 'That session could not be written for your settings. Try other words, or pick one from the library.'
            return jsonify({'detail': text, 'compose': _composer_state(user_id),
                            'reasons': [refusals.reason('COMPOSE_UNBUILDABLE', text, cause='method',
                                                        needs={'problems': exc.problems})]}), 422
        except session_composer.ModelError as exc:
            app.logger.warning('session compose: %s (%s)', exc.code, exc)
            return jsonify({'error': 'composer_unavailable', 'detail': exc.message}), 503
        session_compose_store.record(user_id, today, asked['description'], 'composed', made['model'], made['usage'])
        populated = made['session']
        arch = populated.get('archetype') or {}
        icon = _session_icon.session_icon(populated)
        cleaned = [_clean_exercise_assignment(ea) for ea in populated.get('exercises', [])]
        blocks = _session_blocks.for_session({'archetype': arch, 'exercises': cleaned})
        session = {
            'modality': arch.get('modality'), 'archetype': arch,
            **({'icon': icon} if icon else {}), **({'blocks': blocks} if blocks else {}),
            'added': True,
            'generated': {'description': asked['description'], **({'why': made['why']} if made['why'] else {})},
            'provenance': {'package': None, 'borrowed': False, 'generated': True},
            'is_deload': False, 'duration_min': arch.get('duration_estimate_minutes'), 'exercises': cleaned,
        }
        return jsonify({'session': session, 'draft': made['draft'], 'why': made['why'],
                        'compose': _composer_state(user_id)})
    finally:
        with _COMPOSING_LOCK:
            _COMPOSING.discard(user_id)


@app.post('/api/exercises/substitute')
@require_auth
def substitute_exercise():
    """Ranked alternatives for one exercise in one archetype slot.

    The smallest regenerable unit used to be a session, so swapping one
    exercise meant regenerating all of them. This runs the selector's own
    candidate filter and score for the slot — the same unlock, equipment,
    injury and package rules a generate applies — and returns each
    alternative as a complete assignment with its load for the week, so a
    client replaces the entry in place and saves through the revision-checked
    PUT. Nothing is persisted here.
    """
    from src import selector as _selector
    body = request.get_json(silent=True) or {}
    archetype_id = body.get('archetype_id')
    slot_role = body.get('slot_role')
    if not archetype_id or not slot_role:
        return jsonify({'detail': 'archetype_id and slot_role are required'}), 400

    constraints = dict(body.get('constraints') or {})
    if 'equipment' in constraints:
        constraints['equipment'] = _equipment.canonical(constraints['equipment'])
    constraints.setdefault('session_time_minutes', 75)
    constraints.setdefault('training_level', 'intermediate')
    constraints.setdefault('equipment', ['barbell', 'rack', 'plates', 'kettlebell',
                                          'pull_up_bar', 'ruck_pack', 'open_space'])
    constraints.setdefault('injury_flags', [])
    goal = {'primary_sources': list(body.get('philosophy_ids') or [])}
    if body.get('lane_key'):
        # A composed program's session: its own track's package.
        goal = {'primary_sources': [body['lane_key'].split('/')[0]]}

    data = loader.load_all_data()
    policy = provenance.resolve_source_policy(goal)
    lib = provenance.scope(data, policy)

    # A templated day's warm-up or second workout: its slot lives in its own
    # archetype (src/week_template.compose names it in the role).
    from src.week_template import source_slot
    session_role = slot_role
    archetype_id, slot_role = source_slot(archetype_id, slot_role)
    arch = next((a for a in data['archetypes'] if a.get('id') == archetype_id), None)
    if arch is None and str(archetype_id).startswith('gen_'):
        # A session written from the athlete's words (src/session_composer.py)
        # names each movement itself; no slot of it is open to a swap.
        return jsonify({'detail': 'This session was written from your description, movement by movement. '
                                  'Add another and say what to change.'}), 422
    if arch is None:
        return jsonify({'detail': f'Archetype {archetype_id!r} not found'}), 404
    if _stored_contract(body.get('lane_key'), arch.get('_package')):
        return jsonify({'detail': 'This exercise belongs to a fixed training module; regenerate the contract program to change it.'}), 422
    slot_index, slot = next(((i, sl) for i, sl in enumerate(arch.get('slots') or [])
                             if sl.get('role') == slot_role), (None, None))
    if slot is None:
        return jsonify({'detail': f'Slot {slot_role!r} not in archetype {archetype_id!r}'}), 404

    modality = body.get('modality') or arch.get('modality')
    phase = body.get('phase') or 'base'
    week_in_phase = int(body.get('week_in_phase') or 1)
    is_deload = bool(body.get('is_deload'))
    level = constraints['training_level']
    exclude = set(body.get('exclude') or [])
    if body.get('exercise_id'):
        exclude.add(body['exercise_id'])
    limit = max(1, min(int(body.get('limit') or 8), 10))

    excl_patterns, excl_ids = _selector._injury_exclusions(constraints, data['injury_flags'])
    phase_excluded, deload_keep, ramps = _week_phase_rules(body, goal['primary_sources'])
    unlocked = (_selector._get_unlocked(level, lib['exercises'], lib.get('level_seeds'))
                - excl_ids - phase_excluded)
    _selected, trace = _selector.select_exercise(
        slot, constraints, lib['exercises'], unlocked, excl_patterns, excl_ids,
        recent_ex_ids=None, phase=phase, session_used_ids=list(exclude),
        return_trace=True, primary_sources=set(goal['primary_sources']),
        policy=policy, modality=modality,
    )
    prog_model = _prog_model_for(modality, body, data)
    pattern = (slot.get('exercise_filter') or {}).get('movement_pattern')
    alternatives = []
    for cand in (trace or {}).get('candidates') or []:
        if cand['id'] in exclude:
            continue
        ex = lib['exercises'].get(cand['id']) or data['exercises'].get(cand['id'])
        if ex is None:
            continue
        load = calculate_load(ex, slot, prog_model, week_in_phase, phase, level, is_deload,
                              session_time_minutes=constraints.get('session_time_minutes', 75),
                              deload_keep=deload_keep, ramps=ramps,
                              level_policy=_generator._slot_level_policy(
                                  {'archetype': arch}, {'slot': slot},
                                  _week_level_policy(body, goal['primary_sources'])),
                              sex=constraints.get('sex'))
        ea = {'slot_index': slot_index, 'slot_role': session_role,
              'slot_type': slot.get('slot_type', 'sets_reps'),
              'exercise': ex, 'slot': slot, 'load': load}
        breakdown = cand.get('breakdown') or {}
        reasons = []
        if pattern:
            reasons.append(f'fits the {str(pattern).replace("_", " ")} pattern')
        if cand.get('package'):
            reasons.append(f"from the {str(cand['package']).replace('_', ' ')} package")
        if breakdown.get('unlocks_bonus'):
            reasons.append('unlocks further movements')
        if breakdown.get('recency_penalty'):
            reasons.append('used recently')
        alternatives.append({
            'assignment': _clean_exercise_assignment(ea),
            'score': cand.get('score', 0),
            'reasons': reasons,
        })
        if len(alternatives) >= limit:
            break
    if not alternatives:
        return jsonify({'detail': "No alternative fits this slot under the program's packages, "
                                  'your equipment and injury flags', 'alternatives': []}), 422
    return jsonify({'alternatives': alternatives})


@app.get('/api/oauth/strava/status')
@require_auth
def strava_status():
    import oauth as _oauth
    _oauth.init_db()
    return jsonify(_oauth.get_strava_status(g.user_id))


@app.get('/api/oauth/strava/authorize')
@require_auth
def strava_authorize():
    import oauth as _oauth
    _oauth.init_db()
    if not _oauth.is_configured():
        return jsonify({'detail': 'STRAVA_CLIENT_ID / STRAVA_CLIENT_SECRET not set in environment'}), 503
    return jsonify({'auth_url': _oauth.generate_auth_url(g.user_id)})


@app.get('/api/oauth/strava/callback')
def strava_callback():
    import oauth as _oauth
    _oauth.init_db()
    # Lands on the Connections tab, where StravaConnect actually renders. This
    # used to redirect to /import, a page that reads none of these parameters —
    # so the round-trip silently went nowhere.
    error = request.args.get('error')
    if error:
        return redirect(_integrations_redirect('strava', 'error', error))
    code = request.args.get('code', '')
    state = request.args.get('state', '')
    try:
        _oauth.handle_callback(code, state)
        return redirect(_integrations_redirect('strava', 'connected'))
    except Exception as e:
        return redirect(_integrations_redirect('strava', 'error', str(e)))


@app.delete('/api/oauth/strava/disconnect')
@require_auth
def strava_disconnect():
    import oauth as _oauth
    _oauth.init_db()
    _oauth.disconnect(g.user_id)
    return jsonify({'disconnected': True})


@app.post('/api/oauth/strava/sync')
@require_auth
def strava_sync():
    import oauth as _oauth
    _oauth.init_db()
    status = _oauth.get_strava_status(g.user_id)
    if not status.get('connected'):
        return jsonify({'detail': 'Strava not connected'}), 401
    body = request.get_json(silent=True) or {}
    since = body.get('since_timestamp')
    activities = _oauth.sync_activities(g.user_id, since_timestamp=since)
    return jsonify({'activities': activities, 'count': len(activities)})


# ---------------------------------------------------------------------------
# Garmin Connect
# ---------------------------------------------------------------------------
# Mirrors the Strava block above. Everything is inert until GARMIN_CLIENT_ID /
# GARMIN_CLIENT_SECRET are set, so this ships safely before the Garmin
# Developer Program application is approved.

def _integrations_redirect(provider: str, outcome: str, reason: str = '') -> str:
    frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
    # The landing is Profile ▸ Connections, which every frontend deployment
    # knows: the current build forwards it to Settings ▸ Connections with the
    # query intact (pages/ProfileBenchmarks.tsx), and a deployment that
    # predates Settings — FRONTEND_URL may pin one — still shows the tab.
    # Naming /settings here sent a fresh OAuth connect to a 404 on such a
    # deployment.
    url = f'{frontend_url}/profile?tab=connections&{provider}={outcome}'
    if reason:
        url += f'&reason={reason}'
    return url


@app.get('/api/oauth/garmin/status')
@require_auth
def garmin_status():
    from src import garmin_connect
    return jsonify(garmin_connect.get_status(g.user_id))


@app.get('/api/oauth/garmin/authorize')
@require_auth
def garmin_authorize():
    from src import garmin_connect
    if not garmin_connect.is_configured():
        return jsonify({
            'detail': 'GARMIN_CLIENT_ID / GARMIN_CLIENT_SECRET not set in environment'
        }), 503
    return jsonify({'auth_url': garmin_connect.generate_auth_url(g.user_id)})


@app.get('/api/oauth/garmin/callback')
def garmin_callback():
    """Garmin redirects the athlete's browser here — no JWT available."""
    from src import garmin_connect
    error = request.args.get('error')
    if error:
        return redirect(_integrations_redirect('garmin', 'error', error))
    try:
        user_id = garmin_connect.handle_callback(
            request.args.get('code', ''), request.args.get('state', ''))
        # Pull recent history immediately; Garmin delivers it through the same
        # webhook, so there is nothing to poll.
        try:
            garmin_connect.request_backfill(user_id)
        except Exception as e:
            app.logger.warning('garmin backfill on connect failed: %s', e)
        return redirect(_integrations_redirect('garmin', 'connected'))
    except Exception as e:
        app.logger.warning('garmin callback failed: %s', e)
        return redirect(_integrations_redirect('garmin', 'error', str(e)))


@app.delete('/api/oauth/garmin/disconnect')
@require_auth
def garmin_disconnect():
    from src import garmin_connect
    garmin_connect.disconnect(g.user_id)
    return jsonify({'disconnected': True})


@app.post('/api/oauth/garmin/backfill')
@require_auth
def garmin_backfill():
    from src import garmin_connect
    if not garmin_connect.get_status(g.user_id).get('connected'):
        return jsonify({'detail': 'Garmin not connected'}), 401
    body = request.get_json(silent=True) or {}
    days = int(body.get('days') or 90)
    return jsonify(garmin_connect.request_backfill(g.user_id, days=days))


@app.post('/api/oauth/garmin/drain')
@require_auth
def garmin_drain():
    """Manual safety valve: retry queued webhook events.

    The worker thread normally handles these, but a machine restart mid-batch
    leaves rows pending until the next webhook arrives.
    """
    from src import garmin_worker
    return jsonify(garmin_worker.drain())


# ---------------------------------------------------------------------------
# Garmin webhooks
# ---------------------------------------------------------------------------
# Unauthenticated by necessity: Garmin holds no user JWT. The defences are
#   1. a shared secret in the URL, compared in constant time;
#   2. the body is never trusted for identity — only `userId` is used, and only
#      to look up an existing registration;
#   3. the activity itself is FETCHED from Garmin with our own token rather
#      than read out of the request body, and the callback host is checked
#      against GARMIN_API_BASE first (otherwise this endpoint is an SSRF
#      primitive for anyone who learns its URL).
#
# Always 200 except on a bad secret. Garmin retries non-2xx responses and
# eventually disables endpoints that keep failing, so a malformed or unknown
# payload is acknowledged and dropped, not errored.

def _webhook_authorized() -> bool:
    import hmac
    from src import garmin_connect
    expected = garmin_connect.webhook_secret()
    if not expected:
        return False
    supplied = request.args.get('t') or request.headers.get('X-Webhook-Token', '')
    return hmac.compare_digest(str(supplied), expected)


def _receive_garmin_webhook(event_type: str):
    from src import garmin_worker
    if not _webhook_authorized():
        return jsonify({'detail': 'Unauthorized'}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        # Acknowledge and drop: retrying will not make it parse.
        app.logger.warning('garmin webhook (%s) had no JSON body', event_type)
        return jsonify({'received': 0}), 200

    try:
        garmin_worker.enqueue(event_type, payload)
        garmin_worker.kick()
    except Exception as e:
        # A 500 here would make Garmin retry, which is right — but only if the
        # failure is ours to fix. Log loudly and let it retry.
        app.logger.exception('could not queue garmin webhook: %s', e)
        return jsonify({'detail': 'Queue unavailable'}), 503

    return jsonify({'received': 1}), 200


@app.post('/api/webhooks/garmin/activities')
def garmin_webhook_activities():
    return _receive_garmin_webhook('activities')


@app.post('/api/webhooks/garmin/deregistration')
def garmin_webhook_deregistration():
    return _receive_garmin_webhook('deregistration')


@app.post('/api/webhooks/garmin/permission-change')
def garmin_webhook_permission_change():
    return _receive_garmin_webhook('permission_change')


# Both helpers now live in src/fit_import.py (the FIT parser needs them too).
# Aliased under their old private names so the existing call sites are unchanged
# — note _calc_elevation is also passed as a *callback* into
# health_store.recalculate_workouts_elevation, so its signature is load-bearing.
_calc_elevation = _fit_import.calc_elevation
_clean_hr_samples = _fit_import.clean_hr_samples


@app.post('/api/workouts/parse')
@require_auth
def parse_workout_file():
    """Server-side workout file parser for large exports (> 50 MB).
    Accepts multipart/form-data with field 'workout_file'.
    Supports Apple Health XML (.xml) and Strava activities JSON (.json).
    Returns a list of ImportedWorkout-shaped objects.
    """
    import xml.etree.ElementTree as ET
    import json as _json
    import math

    f = request.files.get('workout_file')
    if not f:
        return jsonify({'detail': 'workout_file field required'}), 400

    filename = (f.filename or '').lower()

    APPLE_HEALTH_MAP = {
        'HKWorkoutActivityTypeRunning': 'aerobic_base',
        'HKWorkoutActivityTypeCycling': 'aerobic_base',
        'HKWorkoutActivityTypeSwimming': 'aerobic_base',
        'HKWorkoutActivityTypeWalking': 'durability',
        'HKWorkoutActivityTypeHiking': 'durability',
        'HKWorkoutActivityTypeHighIntensityIntervalTraining': 'anaerobic_intervals',
        'HKWorkoutActivityTypeCrossTraining': 'mixed_modal_conditioning',
        'HKWorkoutActivityTypeTraditionalStrengthTraining': 'max_strength',
        'HKWorkoutActivityTypeFunctionalStrengthTraining': 'strength_endurance',
        'HKWorkoutActivityTypeCoreTraining': 'strength_endurance',
        'HKWorkoutActivityTypeYoga': 'mobility',
        'HKWorkoutActivityTypeFlexibility': 'mobility',
        'HKWorkoutActivityTypeMartialArts': 'combat_sport',
        'HKWorkoutActivityTypeBoxing': 'combat_sport',
        'HKWorkoutActivityTypeRowingMachine': 'aerobic_base',
    }

    STRAVA_MAP = {
        'Run': 'aerobic_base', 'TrailRun': 'aerobic_base', 'VirtualRun': 'aerobic_base',
        'Ride': 'aerobic_base', 'VirtualRide': 'aerobic_base', 'Swim': 'aerobic_base',
        'Walk': 'durability', 'Hike': 'durability',
        'WeightTraining': 'max_strength',
        'HIIT': 'anaerobic_intervals', 'Crossfit': 'mixed_modal_conditioning',
        'Workout': 'mixed_modal_conditioning', 'Yoga': 'mobility', 'Rowing': 'aerobic_base',
        'MartialArts': 'combat_sport',
    }

    # One formula, shared with the FIT path and the iOS/web parsers —
    # see src/workout_ids.py before changing anything about it.
    _deterministic_id = _workout_ids.deterministic_id

    def _minutes_between(start_str, end_str):
        from datetime import datetime
        try:
            fmt = '%Y-%m-%d %H:%M:%S %z'
            s = datetime.strptime(start_str, fmt)
            e = datetime.strptime(end_str, fmt)
            return round((e - s).total_seconds() / 60)
        except Exception:
            return 0

    def _local_date(iso_str):
        from datetime import datetime
        try:
            d = datetime.fromisoformat(iso_str.replace(' +', '+').replace(' -', '-'))
            return d.strftime('%Y-%m-%d')
        except Exception:
            return iso_str[:10]

    if filename.endswith('.xml'):
        results = []
        try:
            context = ET.iterparse(f.stream, events=('start',))
            for _event, elem in context:
                if elem.tag != 'Workout':
                    continue
                activity_type = elem.get('workoutActivityType', '')
                start_date = elem.get('startDate', '')
                end_date = elem.get('endDate', '')
                if not start_date or not end_date:
                    continue

                hr_avg = hr_max = hr_min = None
                calories = None
                distance_val = distance_unit = None

                for child in elem:
                    t = child.get('type', '')
                    if t == 'HKQuantityTypeIdentifierHeartRate':
                        avg = child.get('average')
                        mx = child.get('maximum')
                        mn = child.get('minimum')
                        if avg: hr_avg = float(avg)
                        if mx: hr_max = float(mx)
                        if mn: hr_min = float(mn)
                    elif t == 'HKQuantityTypeIdentifierActiveEnergyBurned':
                        s = child.get('sum')
                        if s: calories = math.floor(float(s))
                    elif t in ('HKQuantityTypeIdentifierDistanceWalkingRunning',
                               'HKQuantityTypeIdentifierDistanceCycling'):
                        s = child.get('sum')
                        u = child.get('unit', '')
                        if s:
                            distance_val = float(s)
                            distance_unit = 'km' if 'km' in u.lower() else 'm'

                dur = _minutes_between(start_date, end_date)
                workout = {
                    'id': _deterministic_id('apple_health', start_date, activity_type, dur),
                    'source': 'apple_health',
                    'date': _local_date(start_date),
                    'startTime': start_date,
                    'endTime': end_date,
                    'durationMinutes': dur,
                    'activityType': activity_type,
                    'inferredModalityId': APPLE_HEALTH_MAP.get(activity_type),
                    'heartRate': {
                        'avg': hr_avg, 'max': hr_max, 'min': hr_min, 'samples': []
                    },
                    'calories': calories,
                    'distance': {'value': distance_val, 'unit': distance_unit} if distance_val else None,
                    'rawData': {},
                }
                results.append(workout)
                elem.clear()  # free memory
        except ET.ParseError as e:
            return jsonify({'detail': f'XML parse error: {e}'}), 422
        return jsonify(results)

    elif filename.endswith('.json'):
        try:
            data = _json.load(f.stream)
        except _json.JSONDecodeError as e:
            return jsonify({'detail': f'JSON parse error: {e}'}), 422
        if not isinstance(data, list):
            return jsonify({'detail': 'Expected a JSON array of Strava activities'}), 422
        results = []
        for a in data:
            if not isinstance(a, dict) or not a.get('start_date'):
                continue
            sport_type = a.get('sport_type') or a.get('type') or 'Workout'
            elapsed = a.get('elapsed_time', 0)
            from datetime import datetime, timezone
            try:
                start_dt = datetime.fromisoformat(a['start_date'].replace('Z', '+00:00'))
                end_dt = datetime.fromtimestamp(start_dt.timestamp() + elapsed, tz=timezone.utc)
            except Exception:
                continue
            dist = a.get('distance', 0)
            kj = a.get('kilojoules')
            dur_min = round(elapsed / 60)
            results.append({
                'id': _deterministic_id('strava', start_dt.isoformat(), sport_type, dur_min),
                'source': 'strava',
                # start_date_local is the athlete's wall clock (its 'Z' is a lie).
                'date': (a.get('start_date_local') or '')[:10] or start_dt.strftime('%Y-%m-%d'),
                'startTime': start_dt.isoformat(),
                'endTime': end_dt.isoformat(),
                'durationMinutes': dur_min,
                'activityType': sport_type,
                'inferredModalityId': STRAVA_MAP.get(sport_type),
                'heartRate': {
                    'avg': a.get('average_heartrate'),
                    'max': a.get('max_heartrate'),
                    'min': None,
                    'samples': [],
                },
                'calories': round(kj * 0.239) if kj else None,
                'distance': {'value': round(dist / 1000, 3), 'unit': 'km'} if dist else None,
                'elevation': {'gain': round(float(a['total_elevation_gain'])), 'loss': 0}
                             if a.get('total_elevation_gain') else None,
                'rawData': {},
            })
        return jsonify(results)

    elif filename.endswith('.fit'):
        try:
            # The profile's zone dates a file whose activity message carries no
            # local timestamp; the file's own offset wins when it has one. A
            # profile lookup that fails must not fail the import.
            try:
                athlete_tz = (_db.get_user_profile(g.user_id) or {}).get('timezone')
            except Exception:
                athlete_tz = None
            results = _fit_import.parse_fit(f.stream, tz=athlete_tz)
        except _fit_import.FitNotAvailable as e:
            return jsonify({'detail': str(e)}), 503
        except Exception as e:
            return jsonify({'detail': f'FIT parse error: {e}'}), 422

        if results:
            _health.upsert_workouts(g.user_id, results)
            # A run's fastest mile can be a result on a run standard: the FIT
            # track has the speed to read it from (src/standard_results.py).
            from src import standard_results
            standard_results.after_workouts_import(g.user_id, results)
        return jsonify(results)

    return jsonify({'detail': 'Unsupported file type — use .xml, .json, or .fit'}), 415


# ---------------------------------------------------------------------------
# Async parse endpoints (for large Apple Health XML exports > 50 MB)
# ---------------------------------------------------------------------------

import threading as _threading
import time as _time

_parse_jobs: dict[str, dict] = {}
_parse_jobs_lock = _threading.Lock()

_JOB_TTL_SECONDS = 3600  # prune jobs older than 1 hour


def _prune_parse_jobs():
    now = _time.time()
    with _parse_jobs_lock:
        expired = [jid for jid, j in _parse_jobs.items() if now - j['created_at'] > _JOB_TTL_SECONDS]
        for jid in expired:
            del _parse_jobs[jid]


def _set_job(job_id: str, **kwargs):
    with _parse_jobs_lock:
        _parse_jobs[job_id].update(kwargs)


@app.post('/api/workouts/parse/async')
@require_auth
def parse_workout_file_async():
    """Submit a large workout file for background parsing.
    Returns {jobId} immediately; poll /api/workouts/parse/status/<jobId> for progress.
    NOTE: _parse_jobs is per-process. On multi-worker deployments a poll may hit a
    different worker. Acceptable trade-off for large-file imports.
    """
    import uuid as _uuid

    _prune_parse_jobs()

    f = request.files.get('workout_file')
    if not f:
        return jsonify({'detail': 'workout_file field required'}), 400

    # Read file bytes and metadata in the request thread (not safe after request ends)
    file_bytes = f.read()
    filename = (f.filename or '').lower()
    user_id = g.user_id   # capture — g is not available in the background thread

    job_id = str(_uuid.uuid4())
    with _parse_jobs_lock:
        _parse_jobs[job_id] = {
            'status': 'queued',
            'progress': 0.0,
            'stage': 'Queued',
            'result': None,
            'error': None,
            'created_at': _time.time(),
        }

    def _run():
        import xml.etree.ElementTree as ET
        try:
            _set_job(job_id, status='parsing', stage='Reading file…', progress=0.02)

            if filename.endswith('.xml'):
                # ── Apple Health XML parse ────────────────────────────────────
                _set_job(job_id, stage='Parsing XML…', progress=0.05)
                root = ET.fromstring(file_bytes.decode('utf-8', errors='replace'))
                workouts_xml = root.findall('Workout')
                total = len(workouts_xml)

                results = []
                for idx, wo in enumerate(workouts_xml):
                    if idx % 500 == 0 and total > 0:
                        pct = 0.10 + (idx / total) * 0.65
                        _set_job(job_id, progress=round(pct, 3),
                                 stage=f'Parsing workouts… ({idx}/{total})')

                    # Minimal re-use of the sync parser logic (inline to avoid import complexity)
                    import re as _re
                    act_type = wo.get('workoutActivityType', '')
                    start_str = wo.get('startDate', '')
                    end_str = wo.get('endDate', '')
                    if not start_str or not end_str:
                        continue
                    from datetime import datetime, timezone as _tz
                    try:
                        start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                        end_dt = datetime.fromisoformat(end_str.replace('Z', '+00:00'))
                    except Exception:
                        continue
                    duration_min = round((end_dt - start_dt).total_seconds() / 60, 1)
                    import hashlib as _hashlib
                    wo_id = 'ah_' + _hashlib.md5(f'{start_str}{act_type}'.encode()).hexdigest()[:12]

                    # HR stats
                    hr_avg = hr_max = hr_min = None
                    hr_samples_raw = []
                    for stat in wo.findall('WorkoutStatistics'):
                        if stat.get('type') == 'HKQuantityTypeIdentifierHeartRate':
                            try:
                                hr_avg  = float(stat.get('average', 0)) or None
                                hr_max  = float(stat.get('maximum', 0)) or None
                                hr_min  = float(stat.get('minimum', 0)) or None
                            except Exception:
                                pass
                    for rec in wo.findall('WorkoutEvent'):
                        pass  # events don't carry HR samples; HR samples live in root records

                    calories = None
                    distance_m = None
                    for stat in wo.findall('WorkoutStatistics'):
                        t = stat.get('type', '')
                        try:
                            if 'ActiveEnergyBurned' in t:
                                calories = float(stat.get('sum', 0)) or None
                            elif 'DistanceWalkingRunning' in t or 'DistanceCycling' in t or 'DistanceSwimming' in t:
                                distance_m = (float(stat.get('sum', 0)) or 0) * 1000  # km → m
                        except Exception:
                            pass

                    results.append({
                        'id':                 wo_id,
                        'source':             'apple_health',
                        'date':               start_dt.strftime('%Y-%m-%d'),
                        'startTime':          start_dt.isoformat(),
                        'endTime':            end_dt.isoformat(),
                        'durationMinutes':    duration_min,
                        'activityType':       act_type,
                        'inferredModalityId': None,
                        'heartRate':          {'avg': hr_avg, 'max': hr_max, 'min': hr_min, 'samples': []},
                        'calories':           calories,
                        'distance':           {'value': round(distance_m / 1000, 3), 'unit': 'km'} if distance_m else None,
                        'gpsTrack':           None,
                        'elevation':          None,
                        'rawData':            {},
                    })

                _set_job(job_id, stage='Saving to database…', progress=0.90)
                if results:
                    _health.upsert_workouts(user_id, results)
                _set_job(job_id, status='done', progress=1.0, stage='Done', result=results)

            else:
                # Unsupported for async path — caller should use sync endpoint
                _set_job(job_id, status='error', error='Only .xml files support async parsing')

        except Exception as exc:
            _set_job(job_id, status='error', error=str(exc))

    t = _threading.Thread(target=_run, daemon=True)
    t.start()

    return jsonify({'jobId': job_id}), 202


@app.get('/api/workouts/parse/status/<job_id>')
@require_auth
def parse_status(job_id: str):
    with _parse_jobs_lock:
        job = _parse_jobs.get(job_id)
    if job is None:
        return jsonify({'detail': 'Job not found'}), 404
    return jsonify({
        'jobId':    job_id,
        'status':   job['status'],
        'progress': job['progress'],
        'stage':    job['stage'],
        'error':    job['error'],
        'result':   job['result'] if job['status'] == 'done' else None,
    })


@app.get('/api/health/workouts/<workout_id>')
@require_auth
def health_get_workout(workout_id: str):
    workout = _health.get_workout(g.user_id, workout_id)
    if workout is None:
        return jsonify({'detail': 'Not found'}), 404
    # Zones, TRIMP, training effect, recovery, decoupling and best efforts,
    # computed once here for both clients (src/analytics/workout_analysis.py).
    # A failure leaves the workout readable without them.
    try:
        from src.analytics.workout_analysis import analyse
        from src.db import get_user_profile
        workout['analysis'] = analyse(workout, get_user_profile(g.user_id) or {})
    except Exception as exc:
        app.logger.warning('workout analysis failed for %s: %s', workout_id, exc)
    # What the program planned for it, beside what it recorded.
    if isinstance(workout.get('analysis'), dict):
        try:
            workout['analysis']['planned'] = _planned_for_workout(g.user_id, workout)
        except Exception as exc:  # noqa: BLE001 — the recorded side still shows
            app.logger.warning('workout planned zones failed for %s: %s', workout_id, exc)
    return jsonify(workout)


def _planned_for_workout(user_id: str, workout: dict) -> dict | None:
    """What the matched session's programming makes of this recording
    (src/analytics/hr_plan.attribute): exercise by exercise, what each
    prescribes, the minutes it planned and — where the watch timed it — what
    it recorded, and the zone minutes that count, on the same max HR and
    edges as the workout's own zones. None when the workout is linked to no
    session."""
    from src import program_history
    from src.analytics import hr_plan
    match = next((m for m in _health.get_matches(user_id)
                  if m.get('importedWorkoutId') == workout.get('id')
                  and m.get('matchConfidence') != 'rejected'), None)
    if match is None:
        return None
    uid = match.get('sessionUid')
    if not uid and match.get('sessionKey'):
        planned_row = program_history.resolve_session(user_id, legacy_key=match['sessionKey'],
                                                      date_str=workout.get('date'))
        uid = (planned_row or {}).get('session_uid')
    found = program_history.session_lookup(user_id, [uid]) if uid else []
    if not found:
        return None
    session = found[0]['session']
    analysis = workout.get('analysis') or {}
    log = _health.get_session_log(user_id, uid, match.get('sessionKey'), workout.get('date'))
    out = hr_plan.attribute(session, log, workout, analysis.get('maxHr') or 190,
                            analysis.get('zoneBoundaries'))
    out.update({'sessionUid': uid, 'sessionName': found[0].get('archetype_name'),
                'modality': session.get('modality'), 'date': found[0].get('date')})
    return out


@app.post('/api/health/workouts/recalculate-elevation')
@require_auth
def health_recalculate_elevation():
    """Re-compute elevation_gain/loss from stored GPS tracks for all user workouts."""
    result = _health.recalculate_workouts_elevation(g.user_id, _calc_elevation)
    if result.get('error'):
        return jsonify(result), 500
    return jsonify(result)


# ---------------------------------------------------------------------------
# User profile & program (Supabase Postgres)
# ---------------------------------------------------------------------------

def _profile_to_frontend(row: dict) -> dict:
    return {
        'trainingLevel':     row.get('training_level', 'intermediate'),
        'equipment':         row.get('equipment') or [],
        'injuryFlags':       row.get('injury_flags') or [],
        'customInjuryFlags': row.get('custom_injury_flags') or [],
        'activeGoalId':      row.get('active_goal_id'),
        'dateOfBirth':       str(row['date_of_birth']) if row.get('date_of_birth') else None,
        'weeklySchedule':    row.get('weekly_schedule'),
    }


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
# The profile is one JSONB blob (profiles.profile_data). Clients do not all know
# the same keys — iOS's UserProfile struct has no activeGoalId, the web app has
# no performanceLogs — so a write must MERGE over what is stored rather than
# rebuild the blob from the request body. Rebuilding is how activeGoalId used to
# get silently nulled every time the phone saved a profile.

# Which sources may be auto-imported from, and the master switch over all of
# them. Read by every import path before it writes a workout.
INTEGRATION_SOURCES = ('garmin', 'strava', 'appleHealth')

# Keys a client is allowed to write. Anything else already in the stored blob is
# preserved untouched; anything else in the body is ignored.
_PROFILE_KEYS = (
    'trainingLevel', 'equipment', 'injuryFlags', 'customInjuryFlags',
    'activeGoalId', 'dateOfBirth', 'weeklySchedule', 'hrConfig', 'integrations',
    # 'male' | 'female' | None. The analytics engine has always read it for the
    # benchmark standards (and hashed it into the cache key); until it was
    # writable every athlete was scored against the male tables.
    'sex',
    # IANA zone, e.g. 'Europe/Zurich'. The fallback for dating a FIT file whose
    # activity message carries no local timestamp; the other sources carry
    # their own offsets. iOS fills it from the device when it is unset.
    'timezone',
)


def default_integrations() -> dict:
    """Auto-import defaults: on, for every source.

    Defaulting to on is safe because a source only imports when it is *also*
    connected — so this changes nothing until the athlete connects something.
    """
    return {
        'autoImport': True,
        'sources': {name: {'enabled': True} for name in INTEGRATION_SOURCES},
    }


def _merge_integrations(stored) -> dict:
    """Fill a stored (possibly partial, possibly absent) integrations object out
    to the full shape, so callers can index it without defensive gets."""
    merged = default_integrations()
    if not isinstance(stored, dict):
        return merged
    if isinstance(stored.get('autoImport'), bool):
        merged['autoImport'] = stored['autoImport']
    stored_sources = stored.get('sources')
    if isinstance(stored_sources, dict):
        for name in INTEGRATION_SOURCES:
            entry = stored_sources.get(name)
            if isinstance(entry, dict) and isinstance(entry.get('enabled'), bool):
                merged['sources'][name]['enabled'] = entry['enabled']
    return merged


def _default_profile() -> dict:
    return {
        'trainingLevel': 'intermediate',
        'equipment': [],
        'injuryFlags': [],
        'customInjuryFlags': [],
        'activeGoalId': None,
        'dateOfBirth': None,
        'sex': None,
        'timezone': None,
        'weeklySchedule': None,
        'hrConfig': {},
        'integrations': default_integrations(),
    }


def _sanitize_profile(profile: dict) -> dict:
    """Coerce the nullable fields to their empty values — a client may have
    stored null where a list or object is expected."""
    profile['trainingLevel'] = profile.get('trainingLevel') or 'intermediate'
    # An id a client once stored under another name reads as the one the
    # engine knows (src/equipment.py: the phone saved `assault_bike`).
    profile['equipment'] = _equipment.canonical(profile.get('equipment') or [])
    profile['injuryFlags'] = profile.get('injuryFlags') or []
    profile['customInjuryFlags'] = profile.get('customInjuryFlags') or []
    profile['hrConfig'] = profile.get('hrConfig') or {}
    profile['integrations'] = _merge_integrations(profile.get('integrations'))
    return profile


def get_integration_settings(user_id: str) -> dict:
    """The athlete's auto-import settings, fully defaulted. Import paths call
    this before writing; see `integration_allows`."""
    try:
        from src.db import get_user_profile
        return _merge_integrations((get_user_profile(user_id) or {}).get('integrations'))
    except Exception as e:
        app.logger.warning('get_integration_settings error: %s', e)
        return default_integrations()


def integration_allows(user_id: str, source: str) -> bool:
    """True when the athlete has auto-import on, both overall and for `source`."""
    settings = get_integration_settings(user_id)
    if not settings.get('autoImport'):
        return False
    return bool(settings['sources'].get(source, {}).get('enabled'))


@app.get('/api/profile')
@require_auth
def get_profile():
    try:
        from src.db import get_user_profile
        profile = _default_profile()
        stored = get_user_profile(g.user_id)
        if stored:
            profile.update(stored)
        return jsonify(_sanitize_profile(profile))
    except Exception as e:
        app.logger.warning('get_profile error: %s', e)
        return jsonify(_default_profile())


@app.put('/api/profile')
@require_auth
def update_profile():
    try:
        from src.db import get_user_profile, save_user_profile
        user_id = g.user_id
        body = request.get_json(silent=True) or {}

        # Start from what is stored (keeping keys this client doesn't know about)
        # and overwrite only the keys the body actually carries.
        profile_data = _default_profile()
        profile_data.update(get_user_profile(user_id) or {})
        for key in _PROFILE_KEYS:
            if key in body:
                profile_data[key] = body[key]

        save_user_profile(user_id, _sanitize_profile(profile_data))
        return jsonify({'saved': True})
    except Exception as e:
        app.logger.warning('update_profile error: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503


@app.delete('/api/account')
@require_auth
def delete_account():
    """Delete the signed-in account and every row it owns (`src/account.py`).

    The phone can create accounts, so it must be able to delete them (App
    Store 5.1.1(v)). Never for `local-dev-user`: that is the developer's own
    local data, not an account.
    """
    from src import account as _account
    if g.user_id == 'local-dev-user':
        return jsonify({'detail': 'Local dev has no account to delete.'}), 409
    try:
        counts = _account.delete_account(g.user_id)
    except _account.AccountDeletionError as e:
        app.logger.warning('delete_account %s: %s', g.user_id, e)
        return jsonify({'detail': str(e)}), e.status
    except Exception as e:
        app.logger.warning('delete_account %s failed: %s', g.user_id, e)
        return jsonify({'detail': 'Could not delete the account. Try again.'}), 503
    app.logger.info('deleted account %s: %s', g.user_id, counts)
    return jsonify({'deleted': True, 'rows': counts})


@app.get('/api/userdata/profile')
@require_auth
def get_userdata_profile():
    return get_profile()


@app.put('/api/userdata/profile')
@require_auth
def update_userdata_profile():
    return update_profile()


@app.get('/api/user/program')
@require_auth
def get_user_program_endpoint():
    try:
        from src.db import get_user_program, save_user_program
        user_id = g.user_id
        program = get_user_program(user_id)
        if isinstance(program, dict):
            program = _normalize_program_keys(program)

            # Heal a program stored WITHOUT its envelope — the generate
            # auto-save used to write the bare GeneratedProgram, leaving the
            # generator's own keys at the top level and no `currentProgram`.
            # Every client reads `.currentProgram`, so such a row reads as "no
            # program" even though all the weeks are there. Wrap it and persist
            # the repair.
            #
            # The generator echoes `program_start_date` into its result whenever
            # the caller asked for one, and _normalize_program_keys above has
            # already renamed it, so a bare row often still carries the start
            # date even though the envelope holding it was overwritten. Recover
            # it rather than writing null over a value that is sitting right
            # there; it is only genuinely unrecoverable when the generate did
            # not specify a start date at all.
            if 'currentProgram' not in program and program.get('weeks') is not None:
                app.logger.warning('healing envelope-less program for %s', user_id)
                ids, weights = _goal_ids_from_body({}, program)
                recovered_start = (program.get('programStartDate')
                                   or program.get('program_start_date'))
                program = {
                    'currentProgram':    program,
                    'programStartDate':  recovered_start,
                    'eventDate':         program.get('eventDate'),
                    'sourceGoalIds':     ids,
                    'sourceGoalWeights': weights,
                }
                try:
                    save_user_program(user_id, program)
                except Exception as wrap_err:
                    app.logger.warning('envelope heal save failed: %s', wrap_err)

            # Heal programs saved by iOS (missing goal/volume_summary) by
            # reconstructing goal from sourceGoalIds and recomputing volume.
            current = program.get('currentProgram') or {}
            if current and 'goal' not in current:
                source_ids = program.get('sourceGoalIds') or []
                try:
                    all_frameworks = list(loader.load_all_frameworks().values())
                    track_id = _track_of_weeks(current)
                    if current.get('composition'):
                        goal = _composition_goal(current)
                    elif len(source_ids) == 1:
                        goal = _philosophy_to_goal(source_ids[0], all_frameworks, track_id)
                    elif len(source_ids) > 1:
                        weights = program.get('sourceGoalWeights') or {}
                        goal = _blend_philosophy_goals(source_ids, weights, all_frameworks,
                                                       track_id)
                    else:
                        goal = None
                    if goal:
                        current['goal'] = goal
                    if 'volume_summary' not in current:
                        current['volume_summary'] = [
                            _week_volume(w) for w in current.get('weeks', [])
                        ]
                    program['currentProgram'] = current
                    # Persist the healed copy so next load is instant
                    try:
                        save_user_program(user_id, program)
                    except Exception:
                        pass
                except Exception as heal_err:
                    app.logger.warning('program heal error: %s', heal_err)
        if isinstance(program, dict):
            from src.db import get_program_revision
            revision = get_program_revision(user_id)
            program['revision'] = revision

            # Bootstrap the history for a program that predates it, and for one
            # generated before this endpoint last ran. Guarded by the revision
            # the response already carries, so the common case is one indexed
            # lookup rather than hashing a ~1 MB envelope on every app open.
            #
            # Archiving on READ, not only on write, is what preserves the full
            # copy: an iOS save strips `goal` and every exercise's `slot`, both
            # of which the progression endpoints read.
            from src import program_history
            try:
                if not program_history.is_archived(user_id, revision):
                    _record_program_history(user_id, program, 'heal', revision)
                program['programVersionId'] = program_history.active_version_id(user_id)
            except Exception as hist_err:
                app.logger.warning('program history bootstrap failed: %s', hist_err)
            current = program.get('currentProgram')
            if isinstance(current, dict) and current.get('weeks'):
                program['currentProgram'] = {
                    **current, 'weeks': _session_blocks.with_blocks(_session_icon.with_icons(current['weeks'])),
                    'phase_summary': _phase_summary(current['weeks'], current.get('goal')),
                    **_lane_phase_summary(current['weeks'], current.get('goal'))}
                if current.get('temporary_changes'):
                    # Live ones only, each in the server's words (an ended
                    # period needs no write: its days after are the plan's own).
                    program['currentProgram']['temporary_changes'] = _temporary_served(
                        current, _user_today(user_id))
        return jsonify(program)
    except Exception as e:
        app.logger.warning('get_user_program error: %s', e)
        return jsonify(None)


def _normalize_program_keys(program: dict) -> dict:
    """Remap legacy snake_case top-level program keys to camelCase.

    Old iOS clients saved with snake_case CodingKeys, corrupting the stored
    payload. Both web (reads .currentProgram) and iOS (no CodingKeys on
    ServerProgram → expects camelCase) fail silently without this fix.
    """
    key_map = {
        'current_program':    'currentProgram',
        'program_start_date': 'programStartDate',
        'event_date':         'eventDate',
        'source_goal_ids':    'sourceGoalIds',
        'source_goal_weights': 'sourceGoalWeights',
    }
    return {key_map.get(k, k): v for k, v in program.items()}


@app.put('/api/user/program')
@require_auth
def save_user_program_endpoint():
    try:
        from src.db import get_user_program, save_user_program
        user_id = g.user_id
        body = request.get_json(silent=True) or {}

        # Optimistic concurrency.
        #
        # Every client previously blind-overwrote the whole program. iOS sends a
        # weeks-only payload (Swift Codable drops unknown keys), so a phone
        # holding a stale copy could replace a program generated on the web
        # minutes earlier, and the goal back-fill welded the new program's goal
        # onto the old program's weeks — exactly the state this account reached.
        #
        # A client that read revision R may only write while the stored revision
        # is still R. Anything else is rejected with 409 so the client re-pulls
        # instead of destroying newer work. `revision` is omitted by older
        # clients, which keep the previous (unchecked) behaviour.
        from src.db import get_program_revision
        # A previewed program being started (both clients' Start): a rebuild of
        # the same block keeps the days already behind the athlete, as
        # generate's persist branch does. Only on request — an ordinary save
        # (a move into yesterday, a swap) must not be undone.
        keep_days_behind = bool(body.pop('keepDaysBehind', False))
        base_rev = body.pop('baseRevision', None) or body.pop('revision', None)
        if base_rev is not None:
            current_rev = get_program_revision(user_id)
            if current_rev is not None and str(base_rev) != str(current_rev):
                app.logger.info('program save rejected: stale base %s != %s',
                                base_rev, current_rev)
                return jsonify({
                    'saved': False,
                    'detail': 'stale_revision',
                    'currentRevision': current_rev,
                }), 409

        # An edit never moves the start date: every session's date hangs on
        # it. On 2026-10-27 the web's Program Settings sheet re-anchored a
        # program two weeks in to tomorrow in memory, the next save ("From
        # tomorrow onwards") stored it, and weeks 1-2 left the program in
        # force with their links and logs. Only a previewed program being
        # started (keepDaysBehind) sets a start date.
        if not keep_days_behind:
            from src import program_history as _ph
            stored_start = _ph.start_date_of(_normalize_program_keys(get_user_program(user_id) or {}))
            if stored_start and _ph.start_date_of(body) != stored_start:
                app.logger.info('program save rejected: start %s != stored %s',
                                _ph.start_date_of(body), stored_start)
                return jsonify({
                    'saved': False,
                    'detail': 'start_date_changed',
                    'programStartDate': stored_start,
                }), 409

        # When the iOS app saves after move/replace, GeneratedProgram only contains
        # `weeks` (Swift Codable strips unknown fields on re-encode). Preserve the
        # goal, constraints, validation, and volume_summary from the existing stored
        # program so the web overview stays functional.
        #
        # But only when the program is still the SAME one. Copying the stored goal
        # forward unconditionally fossilised it: once iOS wrote back a program, the
        # old goal was carried across every later save, so a record could end up
        # with sourceGoalIds ['uphill_athlete'] and goal '_phil_horsemen_gpp'. When
        # the source goals change, the goal is re-derived instead of inherited.
        current = body.get('currentProgram') or {}
        if current and 'goal' not in current:
            existing = get_user_program(user_id) or {}
            existing = _normalize_program_keys(existing) if existing else {}
            existing_cp = existing.get('currentProgram') or {}

            new_ids = body.get('sourceGoalIds') or []
            old_ids = existing.get('sourceGoalIds') or []
            same_goal = (sorted(new_ids) == sorted(old_ids))

            for field in ('constraints', 'validation', 'coverage_report'):
                if field in existing_cp and field not in current:
                    current[field] = existing_cp[field]
            # A composition's tracks, which a build that predates them drops.
            if same_goal and 'composition' in existing_cp and 'composition' not in current:
                current['composition'] = existing_cp['composition']

            if same_goal and 'goal' in existing_cp:
                current['goal'] = existing_cp['goal']
            elif new_ids:
                # Source goals changed — rebuild rather than inherit a stale goal.
                try:
                    all_frameworks = list(loader.load_all_frameworks().values())
                    if current.get('composition'):
                        current['goal'] = _composition_goal(current)
                    elif len(new_ids) == 1:
                        current['goal'] = _philosophy_to_goal(
                            new_ids[0], all_frameworks, _track_of_weeks(current))
                    else:
                        weights = body.get('sourceGoalWeights') or {}
                        current['goal'] = _blend_philosophy_goals(
                            new_ids, weights, all_frameworks, _track_of_weeks(current))
                except Exception as goal_err:
                    app.logger.warning('goal rebuild error: %s', goal_err)

            # volume_summary describes THESE weeks, so recompute it rather than
            # inheriting a summary of a different program.
            if 'volume_summary' not in current:
                try:
                    current['volume_summary'] = [
                        _week_volume(w) for w in current.get('weeks', [])
                    ]
                except Exception:
                    if 'volume_summary' in existing_cp:
                        current['volume_summary'] = existing_cp['volume_summary']

            body['currentProgram'] = current

        _keep_temporary_changes(user_id, body)

        kept_days = 0
        if keep_days_behind:
            stored = get_user_program(user_id)
            body, kept_days = _keep_days_behind_counted(
                user_id, _normalize_program_keys(stored) if stored else None, body)

        # A save never rewrites a day behind the athlete (roadmap 27): it would
        # switch the version and leave the block's links on the old one.
        changed_behind = _past_days_changed(user_id, body)
        if changed_behind:
            return jsonify({'saved': False, 'detail': 'past_day_changed', 'dates': changed_behind,
                            'message': 'That day is behind you. Add the session to today instead.'}), 409

        save_user_program(user_id, body)
        revision = get_program_revision(user_id)
        # After the save and after the 409 check: history must never claim a
        # plan the stale-revision guard rejected.
        history = _record_program_history(user_id, body, 'put', revision)
        saved = body.get('currentProgram') or {}
        return jsonify({
            'saved':            True,
            'revision':         revision,
            'historyRecorded':  bool(history.get('recorded')),
            'programVersionId': history.get('versionId'),
            # The saved weeks' summary: a client that moved, swapped or
            # spliced weeks shows phase changes for what it just saved.
            'phaseSummary':     _phase_summary(saved.get('weeks') or [], saved.get('goal')),
            'lanePhaseSummary': _lane_phase_summary(saved.get('weeks') or [], saved.get('goal'))
                                .get('lane_phase_summary'),
            # Elapsed days put back (keepDaysBehind): the saved weeks differ
            # from what the client sent, so it reads the program again.
            'keptDays':         kept_days,
        })
    except Exception as e:
        app.logger.warning('save_user_program error: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503


# The constraints a program records that a profile change can move.
_ADOPTABLE_CONSTRAINTS = ('equipment', 'training_level', 'injury_flags', 'days_per_week')


@app.patch('/api/user/program/constraints')
@require_auth
def adopt_program_constraints():
    """Record that the active program holds for the profile's new constraints.

    After POST /programs/constraint-change answered `affected: false`, the
    program is what the new constraints would build, so it now says it was
    built for them and the profile stops offering a regenerate. Merges only
    `equipment`, `training_level`, `injury_flags` and `days_per_week` (and
    `custom_injury_flags`); under the PUT's revision check. Constraints are
    outside the skeleton hash, so no program version is minted.
    """
    from src.db import get_program_revision, get_user_program, save_user_program
    body = request.get_json(silent=True) or {}
    patch = {k: v for k, v in (body.get('constraints') or {}).items() if k in _ADOPTABLE_CONSTRAINTS}
    if not patch and 'custom_injury_flags' not in body:
        return jsonify({'saved': False, 'detail': 'nothing to adopt'}), 422
    try:
        user_id = g.user_id
        base_rev = body.get('baseRevision')
        current_rev = get_program_revision(user_id)
        if base_rev is not None and current_rev is not None and str(base_rev) != str(current_rev):
            return jsonify({'saved': False, 'detail': 'stale_revision', 'currentRevision': current_rev}), 409
        stored = get_user_program(user_id) or {}
        stored = _normalize_program_keys(stored) if stored else {}
        program = stored.get('currentProgram')
        if not program:
            return jsonify({'saved': False, 'detail': 'no active program'}), 404
        program['constraints'] = {**(program.get('constraints') or {}), **patch}
        if 'custom_injury_flags' in body:
            program['constraints']['custom_injury_flags'] = body.get('custom_injury_flags') or []
        save_user_program(user_id, stored)
        return jsonify({'saved': True, 'revision': get_program_revision(user_id),
                        'constraints': program['constraints']})
    except Exception as e:
        app.logger.warning('adopt constraints error: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503


# ---------------------------------------------------------------------------
# Applying a progression adjustment
# ---------------------------------------------------------------------------
# progression_tracker.suggest_adjustments has always emitted hold_load,
# reduce_volume_10pct, early_deload, increase_increment and rebuild_habit as
# advice, and nothing applied them. These edit the stored weeks in place, from a
# week onward, under the same revision check as PUT. rebuild_habit is about the
# athlete's consistency, not the plan, so it stays advice.

def _adjust_round_kg(kg: float, step: float = 2.5) -> float:
    return round(kg / step) * step


def _adjust_target_matcher(target):
    """The tracker names targets as 'all', 'schedule', or a display list of
    exercise names ('Back Squat, Deadlift'); match ids and names, case-insensitively."""
    if not target or str(target).strip().lower() in ('all', 'schedule'):
        return lambda ex: True
    wanted = {t.strip().lower() for t in str(target).split(',') if t.strip()}
    return lambda ex: (str(ex.get('id', '')).lower() in wanted
                       or str(ex.get('name', '')).lower() in wanted)


def _adjust_each(weeks: list, start: int, matches):
    for wi in range(start, len(weeks)):
        for sessions in (weeks[wi].get('schedule') or {}).values():
            for session in sessions or []:
                for ea in session.get('exercises') or []:
                    ex = ea.get('exercise')
                    # A test's scored slot is a protocol; no adjustment rescales it.
                    if ex and matches(ex) and not ea.get('standard'):
                        yield wi, session, ea


def _adjust_hold_load(weeks, start, adj, exercises):
    matches = _adjust_target_matcher(adj.get('target'))
    held: dict = {}
    touched_weeks, n = set(), 0
    for wi, _session, ea in _adjust_each(weeks, start, matches):
        load = ea.get('load') or {}
        if load.get('weight_kg') is None:
            continue
        ex_id = ea['exercise']['id']
        held.setdefault(ex_id, load['weight_kg'])     # the first week's load is the one held
        if load['weight_kg'] != held[ex_id] or wi == start:
            load['weight_kg'] = held[ex_id]
            ea['load'] = load
            ea['load_note'] = f"Load held at {held[ex_id]:g} kg — adjustment applied"
            touched_weeks.add(wi); n += 1
    return {'weeks': sorted(touched_weeks), 'exercises': n}


_CONTINUOUS_VOLUME_KEYS = ('duration_minutes', 'time_minutes', 'distance_km', 'hold_seconds')


def _week_assignments_ordered(week: dict):
    """(session, assignment) pairs of a week in calendar order, so a cut that
    trims 'the last session first' is the same on every client — iOS re-encodes
    the schedule dictionary in arbitrary order."""
    schedule = week.get('schedule') or {}
    days = sorted(schedule, key=lambda d: _DAY_NAMES.index(d) if d in _DAY_NAMES else 99)
    for day in days:
        for session in schedule.get(day) or []:
            for ea in session.get('exercises') or []:
                if not ea.get('standard'):          # a test's protocol stays as written
                    yield session, ea


def _adjust_reduce_volume(weeks, start, adj, exercises):
    """Ten percent off each exercise's weekly volume.

    Discrete quantities (sets, AMRAP rounds) are cut per week, not per session:
    10% of three sets rounds back to three and nothing would ever change, while
    one set off nine weekly sets is the cut a coach makes. The last session of
    the week loses it first. Continuous ones (minutes, km, hold seconds) take
    ×0.9 directly.
    """
    matches = _adjust_target_matcher(adj.get('target'))
    touched_weeks, touched = set(), set()

    def mark(wi, ea, note):
        ea['load_note'] = note
        touched_weeks.add(wi); touched.add(id(ea))

    for wi in range(start, len(weeks)):
        by_ex: dict = {}
        for _session, ea in _week_assignments_ordered(weeks[wi]):
            ex = ea.get('exercise')
            if ex and matches(ex) and ea.get('load'):
                by_ex.setdefault(ex['id'], []).append(ea)
        for eas in by_ex.values():
            for ea in eas:
                load = ea['load']
                for key in _CONTINUOUS_VOLUME_KEYS:
                    v = load.get(key)
                    if isinstance(v, (int, float)) and v > 0:
                        new = round(v * 0.9, 1) if key == 'distance_km' else max(1, int(round(v * 0.9)))
                        if new != v:
                            load[key] = new
                            mark(wi, ea, 'Volume −10% — adjustment applied')
            for key in ('sets', 'target_rounds'):
                have = [ea for ea in eas if isinstance(ea['load'].get(key), (int, float))]
                total = sum(ea['load'][key] for ea in have)
                cut = max(1, int(round(total * 0.1))) if total >= 3 else 0
                for ea in reversed(have):            # last session of the week first
                    if cut <= 0:
                        break
                    if ea['load'][key] > 1:
                        ea['load'][key] = int(ea['load'][key]) - 1
                        mark(wi, ea, 'Volume −10% — adjustment applied')
                        cut -= 1
    return {'weeks': sorted(touched_weeks), 'exercises': len(touched)}


def _adjust_early_deload(weeks, start, adj, exercises):
    week = weeks[start]
    week['is_deload'] = True
    n = 0
    for sessions in (week.get('schedule') or {}).values():
        for session in sessions or []:
            session['is_deload'] = True
            for ea in session.get('exercises') or []:
                load = ea.get('load') or {}
                if not ea.get('exercise') or not load or ea.get('standard'):
                    continue
                if isinstance(load.get('weight_kg'), (int, float)):
                    load['weight_kg'] = _adjust_round_kg(load['weight_kg'] * 0.9)
                if isinstance(load.get('sets'), (int, float)) and load['sets'] > 1:
                    load['sets'] = max(1, int(round(load['sets'] * 0.6)))
                for key in ('duration_minutes', 'time_minutes'):
                    if isinstance(load.get(key), (int, float)) and load[key] > 0:
                        load[key] = max(1, int(round(load[key] * 0.6)))
                ea['load'] = load
                ea['load_note'] = 'Deload — reduced intensity (adjustment applied)'
                n += 1
    return {'weeks': [start], 'exercises': n}


def _adjust_increase_increment(weeks, start, adj, exercises):
    """One extra increment step per week after the current one, cumulatively —
    the exercise's own weekly_increment_kg, else the generator's default."""
    from src.progression import _DEFAULT_INCREMENT_KG
    matches = _adjust_target_matcher(adj.get('target'))
    touched_weeks, n = set(), 0
    for wi, _session, ea in _adjust_each(weeks, start + 1, matches):
        load = ea.get('load') or {}
        if not isinstance(load.get('weight_kg'), (int, float)):
            continue
        ex_def = exercises.get(ea['exercise']['id']) or {}
        inc = ex_def.get('weekly_increment_kg') or _DEFAULT_INCREMENT_KG
        extra = inc * (wi - start)
        load['weight_kg'] = _adjust_round_kg(load['weight_kg'] + extra)
        ea['load'] = load
        ea['load_note'] = f'+{extra:g} kg over the plan — increment raised'
        touched_weeks.add(wi); n += 1
    return {'weeks': sorted(touched_weeks), 'exercises': n}


_ADJUSTERS = {
    'hold_load': _adjust_hold_load,
    'reduce_volume_10pct': _adjust_reduce_volume,
    'early_deload': _adjust_early_deload,
    'increase_increment': _adjust_increase_increment,
}


def _current_week_index(start_date: str | None, n_weeks: int) -> int:
    """Array index of the calendar week the athlete is in, clamped to the plan."""
    from datetime import date as _date
    if not start_date or n_weeks <= 0:
        return 0
    try:
        days = (_date.today() - _date.fromisoformat(str(start_date)[:10])).days
    except Exception:
        return 0
    return max(0, min(days // 7, n_weeks - 1))


def apply_adjustment_to_weeks(weeks: list, start: int, adjustment: dict, exercises: dict) -> dict:
    """Pure: mutates `weeks` from index `start` and reports what changed."""
    kind = (adjustment or {}).get('type')
    if kind not in _ADJUSTERS:
        raise ValueError(f'unsupported adjustment type {kind!r}')
    stats = _ADJUSTERS[kind](weeks, start, adjustment, exercises)
    return {'type': kind, 'from_week_index': start, **stats}


@app.post('/api/programs/adjust')
@require_auth
def adjust_program():
    """Apply one suggested adjustment to the stored program from a week onward.

    Body: {adjustment: {type, target, magnitude}, from_week_index?, baseRevision?}.
    Answers 409 stale_revision like PUT /api/user/program, 422 for an adjustment
    that is advice rather than a plan edit, and returns the saved envelope so
    the client can replace its copy without a second round trip.
    """
    from src.db import get_user_program, save_user_program, get_program_revision
    body = request.get_json(silent=True) or {}
    adjustment = body.get('adjustment') or {}
    kind = adjustment.get('type')
    if kind not in _ADJUSTERS:
        return jsonify({'detail': f'adjustment type {kind!r} is advice, not a plan edit',
                        'supported': sorted(_ADJUSTERS)}), 422
    user_id = g.user_id
    envelope = get_user_program(user_id)
    if not isinstance(envelope, dict):
        return jsonify({'detail': 'no program'}), 404
    envelope = _normalize_program_keys(envelope)
    current = envelope.get('currentProgram') or {}
    weeks = current.get('weeks') or []
    if not weeks:
        return jsonify({'detail': 'no program'}), 404

    base_rev = body.get('baseRevision')
    if base_rev is not None:
        current_rev = get_program_revision(user_id)
        if current_rev is not None and str(base_rev) != str(current_rev):
            return jsonify({'saved': False, 'detail': 'stale_revision',
                            'currentRevision': current_rev}), 409

    start = body.get('from_week_index')
    start = _current_week_index(envelope.get('programStartDate'), len(weeks)) if start is None \
        else max(0, min(int(start), len(weeks) - 1))
    exercises, _ = loader.load_all_exercises()
    applied = apply_adjustment_to_weeks(weeks, start, adjustment, exercises)
    current['weeks'] = weeks
    try:
        current['volume_summary'] = [_week_volume(w) for w in weeks]
    except Exception:
        pass
    envelope['currentProgram'] = current

    save_user_program(user_id, envelope)
    revision = get_program_revision(user_id)
    history = _record_program_history(user_id, envelope, 'adjust', revision)
    program = {**envelope, 'revision': revision, 'programVersionId': history.get('versionId'),
               'currentProgram': {**current, 'weeks': _session_blocks.with_blocks(_session_icon.with_icons(weeks)),
                                  'phase_summary': _phase_summary(weeks, current.get('goal')),
                                  **_lane_phase_summary(weeks, current.get('goal'))}}
    return jsonify({'saved': True, 'revision': revision,
                    'programVersionId': history.get('versionId'),
                    'applied': applied, 'program': program})


# ---------------------------------------------------------------------------
# Temporary changes (src/temporary_change.py)
# ---------------------------------------------------------------------------
# A constraint that holds for a period inside one program: the period's days
# are written again under the program's constraints with the change over them,
# from the athlete's today on, so the block carries on. The entry lives beside
# the program's constraints (`currentProgram.temporary_changes`), never in them.

def _past_days_changed(user_id: str, incoming: dict) -> list[str]:
    """The dates before the athlete's today on which a save plans other
    sessions than the stored program does (modality, archetype, name —
    `program_history.session_signature`, what `divergence_date` reads). Only
    for the same program: the same start date and the same methods; a new
    program is not this case, and a rebuild of the same block has had its
    elapsed days put back already (`keepDaysBehind`). Never raises: a guard
    that cannot read the stored program lets the save through, as before."""
    from src import program_history as ph
    from src.db import get_user_program
    from src.workout_matcher import DAY_NAMES
    try:
        stored = get_user_program(user_id)
        stored = _normalize_program_keys(stored) if isinstance(stored, dict) else None
        start = ph.start_date_of(incoming)
        if not stored or not start or ph.start_date_of(stored) != start:
            return []
        ids = lambda e: sorted(i for i in e.get('sourceGoalIds') or [] if i != '_blended')  # noqa: E731
        if incoming.get('sourceGoalIds') is not None and ids(incoming) != ids(stored):
            return []
        old = ph.unwrap(stored).get('weeks') or []
        new = ph.unwrap(incoming).get('weeks') or []
        first = _date.fromisoformat(start)
        out = []
        for n in range(max(0, (_user_today(user_id) - first).days)):
            wi, offset = divmod(n, 7)
            if wi >= len(old) or wi >= len(new):
                break
            day = DAY_NAMES[offset]
            was = (old[wi].get('schedule') or {}).get(day) or []
            now = (new[wi].get('schedule') or {}).get(day) or []
            if ph.session_signature(was) != ph.session_signature(now):
                out.append((first + _timedelta(days=n)).isoformat())
        return out
    except Exception as err:  # noqa: BLE001
        app.logger.warning('past-day check skipped: %s', err)
        return []


def _keep_temporary_changes(user_id: str, body: dict) -> None:
    """A save from a client that does not carry `temporary_changes` (a build
    that predates them, the web's tail splice) keeps each stored entry whose
    sessions it still holds; a new program, with none of them, keeps none."""
    from src.db import get_user_program
    current = body.get('currentProgram')
    if not isinstance(current, dict) or 'temporary_changes' in current:
        return
    try:
        existing = get_user_program(user_id) or {}
        existing = _normalize_program_keys(existing) if existing else {}
        entries = (existing.get('currentProgram') or {}).get('temporary_changes') or []
        if not entries:
            return
        marks = {s.get('temporary') for w in current.get('weeks') or []
                 for sessions in (w.get('schedule') or {}).values() for s in sessions or []}
        kept = [c for c in entries if c.get('id') in marks]
        if kept:
            current['temporary_changes'] = kept
    except Exception as err:  # noqa: BLE001 — never fail the save over it
        app.logger.warning('temporary changes not kept: %s', err)


def _temporary_labels() -> dict:
    labels = {}
    try:
        for item in _equipment.items():
            labels[item['id']] = item.get('label') or item['id']
    except Exception:  # noqa: BLE001 — words fall back to ids
        pass
    try:
        for fid, flag in (loader.load_injury_flags() or {}).items():
            labels[fid] = flag.get('name') or fid.replace('_', ' ')
    except Exception:  # noqa: BLE001
        pass
    return labels


def _temporary_served(program: dict, today: _date) -> list:
    """The live entries as a client shows them, each with the server's words."""
    from src import temporary_change as tc
    labels = _temporary_labels()
    base = program.get('constraints') or {}
    at = today.isoformat()
    return [{**c, 'text': tc.describe(c, base, labels), 'active': c['from'] <= at}
            for c in tc.live(program.get('temporary_changes'), today)]


def _temporary_neighbours(weeks: list, week_index: int, day: str) -> list:
    """The heavily loaded regions (src/recovery_regions.py) of the sessions on
    the day before and the day after, across the week's edge."""
    from src import session_add
    return session_add.neighbours(weeks, week_index, day, loader.load_all_data()['modalities'])


def _temporary_candidates(session: dict, week: dict, constraints: dict, neighbours: list | None = None,
                          limit: int = 6) -> list:
    """Sessions that fit the period as written and could stand in for one the
    method cannot run: the same modality first, then its family's others;
    within a kind, the ones that load least what the days around it load
    heavily (`neighbours`), then the closest to its length."""
    from src import session_add
    from src.analytics import families as _families
    modality = session.get('modality')
    if not modality:
        return []
    try:
        family = _families.family_of(modality)
        related = [m for m in _families.families().get(family, []) if m != modality]
    except Exception:  # noqa: BLE001 — a modality with no family stands alone
        related = []
    target = (session.get('archetype') or {}).get('duration_estimate_minutes') \
        or constraints.get('session_time_minutes') or 60
    current = (session.get('archetype') or {}).get('id')
    data = loader.load_all_data()
    by_id = {a.get('id'): a for a in data['archetypes']}

    def clash(candidate) -> int:
        return session_add.clash(by_id.get(candidate.get('archetype_id')), data, neighbours)
    out, seen = [], set()
    for rank, kind in enumerate([modality] + related):
        resp = _generate_session_inner({
            'add': True, 'list_candidates': True, 'modality': kind,
            'phase': week.get('phase') or 'base', 'week_in_phase': week.get('week_in_phase') or 1,
            'constraints': dict(constraints),
            'custom_injury_flags': constraints.get('custom_injury_flags') or []})
        found, status = _generated_json(resp)
        if status != 200:
            continue
        scored = [(clash(c), c) for c in found.get('candidates') or []]
        for hits, c in sorted(scored, key=lambda p: (p[0], abs((p[1].get('minutes') or target) - target),
                                                     p[1].get('name') or '')):
            if c['archetype_id'] in seen or c['archetype_id'] == current:
                continue
            seen.add(c['archetype_id'])
            kind = 'Same kind of session' if rank == 0 else 'Closest kind that fits'
            out.append({**c, 'why': kind + (' · loads what the days around it load' if hits else '')})
        if len(out) >= limit:
            break
    return out[:limit]


def _temporary_stand_in(archetype_id: str, session: dict, week: dict, constraints: dict) -> dict | None:
    """One stand-in, filled for the period's constraints."""
    resp = _generate_session_inner({
        'add': True, 'archetype_id': archetype_id, 'modality': session.get('modality') or 'mobility',
        'phase': week.get('phase') or 'base', 'week_in_phase': week.get('week_in_phase') or 1,
        'is_deload': bool(week.get('is_deload')), 'constraints': dict(constraints),
        'custom_injury_flags': constraints.get('custom_injury_flags') or []})
    out, status = _generated_json(resp)
    return out if status == 200 else None


def _temporary_plan(user_id: str, envelope: dict, body: dict, existing_id: str | None = None,
                    rebuild: bool = False) -> tuple[dict, int]:
    """What a temporary change does to the stored program: `{change, weeks,
    document}` under `plan` for the apply, `document` alone for the preview.
    `rebuild` (the apply): a contract's days after the period are written
    again from where the period leaves each module."""
    import copy as _copy
    from src import sharing, temporary_change as tc

    current = envelope.get('currentProgram') or {}
    weeks = current.get('weeks') or []
    start_date = envelope.get('programStartDate')
    if not weeks or not start_date:
        return {'detail': 'There is no program with a start date to change.'}, 404
    today = _user_today(user_id)
    try:
        change = tc.normalise(body, today, tc.program_end(start_date, weeks))
    except tc.Invalid as exc:
        return {'detail': str(exc)}, 422
    created = _datetime.now(_timezone.utc).isoformat(timespec='seconds')
    change = {**change, 'id': existing_id or tc.change_id(user_id, change, created), 'created_at': created}
    clash = tc.overlapping(current.get('temporary_changes'), change, today)
    if clash:
        return {'detail': 'Another temporary change covers part of this period. End it first.',
                'overlaps': clash.get('id')}, 409

    first = tc.week_index_of(start_date, change['from'], len(weeks))
    base_body = tc.tail_body(envelope, first, sharing.program_recipe(envelope))
    if base_body is None:
        return {'detail': 'This program names no method to build the period from.'}, 422
    base_constraints = current.get('constraints') or {}
    if base_constraints.get('custom_injury_flags'):
        base_body['custom_injury_flags'] = base_constraints['custom_injury_flags']
    after_body = _copy.deepcopy(base_body)
    after_body['constraints'] = tc.effective(base_body['constraints'], change['changes'])
    period_constraints = tc.effective(base_constraints, change['changes'])

    before, st_before = _generated_json(_generate_program_inner(base_body))
    after, st_after = _generated_json(_generate_program_inner(after_body))
    if st_after != 200:
        return after, st_after
    before_weeks = before.get('weeks') if st_before == 200 else None
    after_weeks = after.get('weeks') or None
    reasons = (after.get('refusal') or {}).get('reasons') or []
    refusal = (reasons[0].get('message') if reasons else 'The method cannot run with these settings.') \
        if not after_weeks else None

    days = tc.changed_days(before_weeks or None, after_weeks, first, start_date, change) if after_weeks else set()
    labels = _temporary_labels()
    catalog, _ = loader.load_all_exercises()
    unfit = tc.unfit_sessions(
        weeks, after_weeks, first, start_date, change, refusal,
        reason_for=lambda s: tc.session_reason(s, period_constraints, base_constraints, catalog, labels))
    spliced = tc.splice(weeks, after_weeks or [], first, days, change['id'])

    choices = {k: v for k, v in (body.get('stand_ins') or {}).items() if isinstance(v, str)}
    stand_ins, problems = {}, []
    for item in unfit:
        session = ((weeks[item['weekIndex']].get('schedule') or {}).get(item['day']) or [])[item['index']]
        item['alternatives'] = _temporary_candidates(
            session, weeks[item['weekIndex']], period_constraints,
            _temporary_neighbours(spliced, item['weekIndex'], item['day']))
        choice = choices.get(item['key'])
        item['choice'] = choice
        if choice in (None, tc.REST):
            continue
        if choice == tc.KEEP:
            if not item['canKeep']:
                problems.append(f"{item['name']} on {item['date']} cannot run in this period; pick a stand-in or rest.")
            continue
        if choice not in {a['archetype_id'] for a in item['alternatives']}:
            problems.append(f"{item['name']} on {item['date']}: that stand-in does not fit the period.")
            continue
        filled = _temporary_stand_in(choice, session, weeks[item['weekIndex']], period_constraints)
        if filled is None:
            problems.append(f"{item['name']} on {item['date']}: that stand-in could not be built.")
            continue
        for key in ('phase', 'phase_id', 'framework', 'lane_key'):
            if key in session and key not in filled:
                filled[key] = session[key]
        stand_ins[item['key']] = filled
    if problems:
        return {'detail': problems[0], 'problems': problems}, 422
    final = tc.apply_choices(spliced, unfit, choices, stand_ins, change['id'])
    change['stand_ins'] = {k: v for k, v in choices.items() if k in {u['key'] for u in unfit}}

    changed = tc.changed_sessions(weeks, final, start_date, change)
    drift = bool(current.get('training_contract') or current.get('composition')) and tc.contract_drift(weeks, final)
    # A contract whose period ran other steps: the days after it are written
    # again from where the period leaves each module. One track, a period with
    # an end, and every unfit session answered; else a rebuild is advised.
    can_rebuild = (drift and bool(current.get('training_contract')) and not current.get('composition')
                   and change['until'] is not None and not tc.missing_choices(unfit, choices))
    after_mode = 'rebuilt' if can_rebuild else 'rebuild_advised' if drift else 'kept'
    if can_rebuild and rebuild:
        others = [c for c in tc.live(current.get('temporary_changes'), today) if c.get('id') != change['id']]
        start_state = (after if after_weeks else before or {}).get('module_state')
        rebuilt = _temporary_rebuild_after(envelope, final, change, start_state, today, others) \
            if start_state is not None else None
        if rebuilt is None:
            after_mode = 'rebuild_advised'
        else:
            final = rebuilt
    text = tc.describe(change, base_constraints, labels)
    document = {
        'change': {**change, 'text': text},
        'window': {'from': change['from'], 'until': change['until'], 'words': tc.period_words(change)},
        'affected': bool(changed) or bool(unfit),
        'sessions': {'total': tc.planned_count(weeks, start_date, change), 'changed': len(changed),
                     'unfit': len(unfit)},
        'changes': changed,
        'unfit': unfit,
        'needsChoices': tc.missing_choices(unfit, choices),
        'refused': refusal is not None,
        **({'reasons': reasons} if refusal is not None else {}),
        'after': after_mode,
        'afterText': {'rebuilt': 'The days after the period are written again, so your method picks up where '
                                 'the period leaves it.',
                      'rebuild_advised': 'When the period ends, preview the rest from that week: the method '
                                         'picks up from what you confirmed.',
                      'kept': 'The days after the period stay as planned.'}[after_mode],
        'text': text,
    }
    return {'document': document, 'plan': {'change': change, 'weeks': final}}, 200


def _temporary_rebuild_after(envelope: dict, weeks: list, change: dict, start_state: dict,
                             today: _date, others: list) -> list | None:
    """`weeks` with every day after the period generated again under the
    program's own constraints, each contract module starting at the step the
    period leaves it on: the period's sessions read as done clean
    (`confirmed_state` over `confirmation_outcomes`, the athlete's one-tap
    answer), so a stand-in or a rest day moves nothing on. None when it cannot
    be built — the caller then advises a rebuild instead."""
    import copy as _copy
    from src import schedule_fit, sharing, temporary_change as tc, training_contract
    current = envelope['currentProgram']
    start_date = envelope['programStartDate']
    until = change['until']
    after_day = _date.fromisoformat(until) + _timedelta(days=1)
    end = tc.program_end(start_date, weeks)
    if end is None or after_day > end:
        return weeks
    try:
        package, track = current['training_contract']['id'].split('@')[0].split('/', 1)
        contract = schedule_fit.contract_as_run(current, training_contract.load_contract(package, track))
        if not contract:
            return None
        walked = tc.through_period(weeks, start_date, today.isoformat(), until)
        logs = {}
        for week in walked:
            for day, sessions in week['schedule'].items():
                for si, session in enumerate(sessions):
                    records = session.get('modules') or []
                    if not records or session.get('test'):
                        continue
                    rpe = min((r.get('max_rpe') or 7) for r in records)
                    logs[f"{week['week_number']}-{day}-{si}"] = {
                        'completedAt': 'forecast',
                        'exercises': training_contract.confirmation_outcomes(session, True, rpe)}
        state = training_contract.confirmed_state(
            {'training_contract': current['training_contract'], 'module_state': start_state, 'weeks': walked},
            logs, contract)
    except Exception as err:  # noqa: BLE001 — a contract renamed or broken since
        app.logger.warning('temporary change: no forecast after the period: %s', err)
        return None

    first = tc.week_index_of(start_date, after_day, len(weeks))
    program = {**envelope, 'currentProgram': {**current, 'weeks': weeks}}
    body = tc.tail_body(program, first, sharing.program_recipe(program))
    if body is None:
        return None
    if (current.get('constraints') or {}).get('custom_injury_flags'):
        body['custom_injury_flags'] = current['constraints']['custom_injury_flags']

    def build(from_state):
        b = _copy.deepcopy(body)
        b['constraints']['module_progression_state'] = from_state
        out, status = _generated_json(_generate_program_inner(b))
        return out.get('weeks') if status == 200 else None
    tail = build(state)
    if not tail:
        return None
    # The first week may begin inside the period: the sessions the rebuild
    # places on those days are not taken, so they must not count either.
    early = tc.module_counts(tail[0], start_date, first, until)
    if any(early.values()):
        back = _copy.deepcopy(state)
        short: dict = {}
        for mid, n in early.items():
            at = (state.get(mid) or {}).get('completed', 0)
            back.setdefault(mid, {'completed': 0})['completed'] = max(0, at - n)
            if n > at:
                short[mid] = n - at
        tail = build(back) or tail
        # A module with fewer confirmed steps than the rebuild places inside
        # the period cannot start that far back: its sessions after the period
        # are numbered from the step it is on, so the next clean one counts
        # (their loads read that many steps ahead until the rest is rebuilt).
        for week in tail if short else []:
            for sessions in (week.get('schedule') or {}).values():
                for session in sessions or []:
                    for record in session.get('modules') or []:
                        if record.get('id') in short and isinstance(record.get('forecast_step'), int):
                            record['forecast_step'] = max(0, record['forecast_step'] - short[record['id']])
    return tc.splice(weeks, tail, first, tc.days_after(start_date, weeks, until, others), None)


def _temporary_restore(envelope: dict, entry: dict, today: _date) -> list | None:
    """The stored weeks with the entry's days from today on generated again
    under the program's own constraints (its stand-ins and rest days give way
    to the method's sessions). None when they cannot be built."""
    from src import sharing, temporary_change as tc
    current = envelope['currentProgram']
    weeks = current.get('weeks') or []
    start_date = envelope.get('programStartDate')
    rest = {**entry, 'from': max(entry['from'], today.isoformat())}
    first = tc.week_index_of(start_date, rest['from'], len(weeks))
    base_body = tc.tail_body(envelope, first, sharing.program_recipe(envelope))
    if base_body is None:
        return weeks
    if (current.get('constraints') or {}).get('custom_injury_flags'):
        base_body['custom_injury_flags'] = current['constraints']['custom_injury_flags']
    back, status = _generated_json(_generate_program_inner(base_body))
    if status != 200 or not back.get('weeks'):
        return None
    marked = {(wi, name) for wi, name, _ in tc.period_days(start_date, weeks, rest, first)
              if any(s.get('temporary') == entry['id'] for s in (weeks[wi].get('schedule') or {}).get(name) or [])
              or not (weeks[wi].get('schedule') or {}).get(name)}
    return tc.splice(weeks, back['weeks'], first, marked, None)


def _temporary_envelope(user_id: str):
    from src.db import get_user_program
    envelope = get_user_program(user_id)
    if not isinstance(envelope, dict):
        return None
    envelope = _normalize_program_keys(envelope)
    return envelope if (envelope.get('currentProgram') or {}).get('weeks') else None


def _temporary_save(user_id: str, envelope: dict, weeks: list, changes: list, base_rev) -> tuple[dict, int]:
    from src.db import get_program_revision, save_user_program
    if base_rev is not None:
        current_rev = get_program_revision(user_id)
        if current_rev is not None and str(base_rev) != str(current_rev):
            return {'saved': False, 'detail': 'stale_revision', 'currentRevision': current_rev}, 409
    current = envelope['currentProgram']
    current['weeks'] = weeks
    current['temporary_changes'] = changes
    try:
        current['volume_summary'] = [_week_volume(w) for w in weeks]
    except Exception:  # noqa: BLE001 — the summary is rebuilt on read
        pass
    save_user_program(user_id, envelope)
    revision = get_program_revision(user_id)
    history = _record_program_history(user_id, envelope, 'temporary', revision)
    program = {**envelope, 'revision': revision, 'programVersionId': history.get('versionId'),
               'currentProgram': {**current, 'weeks': _session_blocks.with_blocks(_session_icon.with_icons(weeks)),
                                  'temporary_changes': _temporary_served(current, _user_today(user_id)),
                                  'phase_summary': _phase_summary(weeks, current.get('goal')),
                                  **_lane_phase_summary(weeks, current.get('goal'))}}
    return {'saved': True, 'revision': revision, 'programVersionId': history.get('versionId'),
            'history': history.get('reason'), 'program': program}, 200


@app.post('/api/programs/temporary-changes/preview')
@require_auth
def temporary_change_preview():
    """What a temporary change would do, stored nowhere: `{from?, until? |
    days? | weeks?, changes: {equipment?, injury_flags?, days_per_week?,
    session_time_minutes?}, stand_ins?: {key: archetype id | rest | keep}}` →
    the period, each session it changes, and each the method cannot run in it
    (`unfit`) with the sessions that could stand in (`alternatives`)."""
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        envelope = _temporary_envelope(user_id)
        if envelope is None:
            return {'detail': 'no program'}, 404
        out, status = _temporary_plan(user_id, envelope, b)
        return (out['document'] if status == 200 else out), status
    out, status = _heavy_run('temporary-change', body, run)
    return jsonify(out), status


@app.post('/api/programs/temporary-changes')
@require_auth
def temporary_change_apply():
    """Apply a temporary change (the preview's body + `baseRevision`): the
    period's days are written, the entry recorded, the block carries on. 422
    `choices_needed` while a session the method cannot run has no answer."""
    body = request.get_json(silent=True) or {}
    user_id = g.user_id

    def run(b):
        envelope = _temporary_envelope(user_id)
        if envelope is None:
            return {'detail': 'no program'}, 404
        out, status = _temporary_plan(user_id, envelope, b, rebuild=True)
        if status != 200:
            return out, status
        document, plan = out['document'], out['plan']
        if document['needsChoices']:
            return {'saved': False, 'detail': 'choices_needed', 'needsChoices': document['needsChoices'],
                    'document': document}, 422
        if not document['affected']:
            return {'saved': False, 'detail': 'Nothing in this period changes with these settings.',
                    'document': document}, 422
        from src import temporary_change as tc
        kept = tc.live((envelope['currentProgram'].get('temporary_changes')), _user_today(user_id))
        saved, st = _temporary_save(user_id, envelope, plan['weeks'], kept + [plan['change']], b.get('baseRevision'))
        return ({**saved, 'document': document} if st == 200 else saved), st
    try:
        out, status = _heavy_run('temporary-change-apply', body, run)
    except Exception as e:  # noqa: BLE001 — a failed write is said, never a 500 with a half answer
        app.logger.warning('temporary change apply failed: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503
    return jsonify(out), status


@app.delete('/api/programs/temporary-changes/<change_id>')
@require_auth
def temporary_change_end(change_id):
    """End a temporary change now: its days from today on are written again
    under the program's own constraints (a stand-in or a rest day gives way to
    the method's session), and the entry goes. The days behind stay."""
    user_id = g.user_id
    base_rev = request.args.get('baseRevision')

    def run(_):
        from src import temporary_change as tc
        envelope = _temporary_envelope(user_id)
        if envelope is None:
            return {'detail': 'no program'}, 404
        current = envelope['currentProgram']
        today = _user_today(user_id)
        entries = tc.live(current.get('temporary_changes'), today)
        entry = next((c for c in entries if c.get('id') == change_id), None)
        if entry is None:
            return {'detail': 'No such temporary change.'}, 404
        restored = _temporary_restore(envelope, entry, today)
        if restored is None:
            return {'saved': False, 'detail': 'The program could not be rebuilt for these days. Try again.'}, 503
        return _temporary_save(user_id, envelope, restored, [c for c in entries if c.get('id') != change_id], base_rev)
    try:
        out, status = _heavy_run('temporary-change-end', {'id': change_id}, run)
    except Exception as e:  # noqa: BLE001
        app.logger.warning('temporary change end failed: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503
    return jsonify(out), status


@app.patch('/api/programs/temporary-changes/<change_id>')
@require_auth
def temporary_change_move_end(change_id):
    """Extend or shorten a live change: `{until: date | null, stand_ins?,
    baseRevision?}`. Its days from today on are written again for the new
    period in one save — the method's own days where it now ends sooner, the
    period's where it runs longer, with the answers it already has. 422
    `choices_needed` (with the document) when the longer period reaches a
    session the method cannot run that has no answer yet."""
    body = request.get_json(silent=True) or {}
    user_id = g.user_id
    if 'until' not in body:
        return jsonify({'detail': 'until is required (null: until you end it).'}), 422

    def run(b):
        from src import temporary_change as tc
        envelope = _temporary_envelope(user_id)
        if envelope is None:
            return {'detail': 'no program'}, 404
        current = envelope['currentProgram']
        today = _user_today(user_id)
        entries = tc.live(current.get('temporary_changes'), today)
        entry = next((c for c in entries if c.get('id') == change_id), None)
        if entry is None:
            return {'detail': 'No such temporary change.'}, 404
        restored = _temporary_restore(envelope, entry, today)
        if restored is None:
            return {'saved': False, 'detail': 'The program could not be rebuilt for these days. Try again.'}, 503
        others = [c for c in entries if c.get('id') != change_id]
        # The entry's own days behind the athlete stay as it wrote them: the
        # period is planned again from today on a program without it.
        without = {**envelope, 'currentProgram': {**current, 'weeks': restored, 'temporary_changes': others}}
        request_body = {'from': max(entry['from'], today.isoformat()), 'until': b.get('until'),
                        'changes': entry['changes'],
                        'stand_ins': {**(entry.get('stand_ins') or {}), **(b.get('stand_ins') or {})}}
        out, status = _temporary_plan(user_id, without, request_body, existing_id=change_id, rebuild=True)
        if status != 200:
            return out, status
        document, plan = out['document'], out['plan']
        if document['needsChoices']:
            return {'saved': False, 'detail': 'choices_needed', 'needsChoices': document['needsChoices'],
                    'document': document}, 422
        moved = {**plan['change'], 'from': entry['from'], 'created_at': entry.get('created_at')}
        saved, st = _temporary_save(user_id, envelope, plan['weeks'], others + [moved], b.get('baseRevision'))
        return ({**saved, 'document': document} if st == 200 else saved), st
    try:
        out, status = _heavy_run('temporary-change-move', {'id': change_id, **body}, run)
    except Exception as e:  # noqa: BLE001
        app.logger.warning('temporary change move failed: %s', e)
        return jsonify({'saved': False, 'detail': str(e)}), 503
    return jsonify(out), status


# ---------------------------------------------------------------------------
# Watch device pairing (Garmin / future companions)
# ---------------------------------------------------------------------------
# A watch mints a pending pairing with no auth, shows the code (QR/text), then
# polls status until a signed-in user claims the code and binds the token.

# ---------------------------------------------------------------------------
# Program history
# ---------------------------------------------------------------------------
# Answers the two questions a single mutable user_programs row could not: which
# plan was in force when, and what did it plan for a given day. Both matter after
# a program has been replaced — see src/program_history.py.

@app.get('/api/programs/history')
@require_auth
def programs_history():
    """The athlete's program timeline, newest first."""
    from src import program_history
    return jsonify(program_history.list_activations(g.user_id))


@app.get('/api/programs/history/<version_id>')
@require_auth
def programs_history_version(version_id: str):
    """One archived program: its frozen envelope and its flattened sessions.

    The sessions are NOT filtered by the activation interval — browsing a
    finished block should show the whole plan, including the weeks it never got
    to run, with `wasEffective` saying which is which.
    """
    from src import program_history
    version = program_history.get_version(g.user_id, version_id)
    if not version:
        return jsonify({'error': 'not_found'}), 404

    activations = [a for a in program_history.list_activations(g.user_id)
                   if a['versionId'] == version_id]
    windows = [(a['effectiveFrom'], a['effectiveTo']) for a in activations]

    def was_effective(day: str) -> bool:
        return any(day >= start and (end is None or day < end) for start, end in windows)

    # Same join the planned-sessions endpoint does: the page shows what was
    # planned AND what came of it, and without these the detail view could never
    # render the logged/matched markers it draws.
    matches = {m['sessionUid']: m for m in _health.get_matches(g.user_id)
               if m.get('sessionUid') and m['matchConfidence'] != 'rejected'}
    logs = _health.get_session_logs_by_uid(g.user_id)

    sessions = []
    for row in program_history.sessions_for_version(g.user_id, version_id):
        day = str(row['date'])
        match = matches.get(row['session_uid'])
        sessions.append({
            'sessionUid':     row['session_uid'],
            'date':           day,
            'weekIndex':      row['week_index'],
            'weekNumber':     row['week_number'],
            'dayName':        row['day_name'],
            'sessionIndex':   row['session_index'],
            'sessionKey':     row['legacy_key'],
            'modality':       row['modality'],
            'archetypeId':    row['archetype_id'],
            'archetypeName':  row['archetype_name'],
            'icon':           _session_icon.for_archetype(row['archetype_id']),
            'durationMinutes': row['duration_min'],
            'phase':          row['phase'],
            'isDeload':       row['is_deload'],
            'wasEffective':   was_effective(day),
            'matchedWorkoutId': match['importedWorkoutId'] if match else None,
            'completedAt':    (logs.get(row['session_uid']) or {}).get('completedAt') or None,
        })

    version['activations'] = activations
    version['sessions'] = sessions
    return jsonify(version)


def _planned_sessions_json(user_id: str, from_date: str, to_date: str,
                           all_matches: list[dict] | None = None) -> list[dict]:
    """What was planned on each day in a range, across every program, each row
    with the match and the log attached (`GET /programs/planned-sessions`,
    `GET /health/linking`, which passes the matches it already read)."""
    from src import program_history
    rows = program_history.planned_sessions_between(user_id, from_date, to_date)

    if all_matches is None:
        all_matches = _health.get_matches(user_id)
    matches = {m['sessionUid']: m for m in all_matches
               if m.get('sessionUid') and m['matchConfidence'] != 'rejected'}
    logs = _health.get_session_logs_by_uid(user_id)

    out = []
    for row in rows:
        uid = row['session_uid']
        match = matches.get(uid)
        out.append({
            'sessionUid':      uid,
            'programVersionId': row['program_version_id'],
            'date':            str(row['date']),
            'weekIndex':       row['week_index'],
            'weekNumber':      row['week_number'],
            'dayName':         row['day_name'],
            'sessionIndex':    row['session_index'],
            'sessionKey':      row['legacy_key'],
            'modality':        row['modality'],
            'archetypeId':     row['archetype_id'],
            'archetypeName':   row['archetype_name'],
            # The archive keeps the archetype, not the exercises: its icon.
            'icon':            _session_icon.for_archetype(row['archetype_id']),
            'durationMinutes': row['duration_min'],
            'phase':           row['phase'],
            'isDeload':        row['is_deload'],
            'matchedWorkoutId': match['importedWorkoutId'] if match else None,
            'completedAt':     (logs.get(uid) or {}).get('completedAt') or None,
        })
    return out


@app.get('/api/programs/planned-sessions')
@require_auth
def programs_planned_sessions():
    """What was actually planned on each day in a range, across every program.

    `from` and `to` are inclusive ISO dates; the range defaults to the last 90
    days. Each session carries the match and the log attached to it, so a
    calendar or a confirm dialog can show planned against actual for a date that
    belongs to a block the athlete has long since replaced.
    """
    from src import program_history
    try:
        to_date = _date.fromisoformat(request.args.get('to') or str(_date.today()))
        from_date = _date.fromisoformat(
            request.args.get('from') or str(to_date - _timedelta(days=90)))
    except ValueError:
        return jsonify({'error': 'bad_date'}), 400
    if from_date > to_date:
        from_date, to_date = to_date, from_date

    out = _planned_sessions_json(g.user_id, str(from_date), str(to_date))
    return jsonify({'from': str(from_date), 'to': str(to_date), 'sessions': out})


@app.post('/api/devices/pair')
def devices_pair():
    """Unauthenticated: a watch requests a pairing code + device token."""
    from src import device_store
    body = request.get_json(silent=True) or {}
    part = body.get('partNumber') if isinstance(body.get('partNumber'), str) else None
    name = body.get('deviceName') if isinstance(body.get('deviceName'), str) else None
    result = device_store.create_pairing(device_name=device_store.device_label(part and part[:32], name and name[:64]))
    url = _pair_url(result.get('code'))
    if url:
        result = {**result, 'pairUrl': url}
    return jsonify(result)


def _pair_url(code) -> str | None:
    """The web page that claims a pairing code, for the watch's QR: the web
    host is the server's to know (FRONTEND_URL, its first origin), so a watch
    needs no setting for it. None without a host a phone could open."""
    host = next((o.strip().rstrip('/') for o in (os.environ.get('FRONTEND_URL') or '').split(',') if o.strip()), '')
    if not code or not host.startswith('https://'):
        return None
    return f'{host}/pair?code={code}'


@app.post('/api/devices/claim')
@require_auth
def devices_claim():
    """Authenticated: the signed-in user binds a pairing code to their account."""
    from src import device_store
    body = request.get_json(silent=True) or {}
    code = body.get('code', '')
    ok = device_store.claim_pairing(code, g.user_id)
    if not ok:
        return jsonify({'claimed': False, 'detail': 'Invalid or expired code'}), 404
    return jsonify({'claimed': True})


@app.get('/api/devices/status')
def devices_status():
    """Unauthenticated poll target: the watch checks whether its token is claimed.

    The device token is supplied via `Authorization: Bearer <token>` or ?deviceToken=.
    """
    from src import device_store
    header = request.headers.get('Authorization', '')
    token = header.split(' ', 1)[1] if header.startswith('Bearer ') else request.args.get('deviceToken', '')
    if not token:
        return jsonify({'detail': 'Missing device token'}), 400
    status = device_store.pairing_status(token)
    if status is None:
        return jsonify({'detail': 'Unknown device token'}), 404
    return jsonify(status)


@app.get('/api/devices')
@require_auth
def devices_list():
    """List the signed-in user's claimed devices (token secrets are truncated)."""
    from src import device_store
    return jsonify(device_store.list_devices(g.user_id))


@app.delete('/api/devices/<path:device_token>')
@require_auth
def devices_revoke(device_token: str):
    from src import device_store
    ok = device_store.revoke_token(device_token, g.user_id)
    return jsonify({'revoked': ok}), (200 if ok else 404)


# ---------------------------------------------------------------------------
# Today's session (compact, watch-sized projection of the stored program)
# ---------------------------------------------------------------------------

# Fallback rest seconds by modality when a slot's rest_sec is null.
# Mirrors ios/.../WatchSessionManager.swift modalityRestDefaults.
_MODALITY_REST_DEFAULTS = {
    'max_strength': 240, 'relative_strength': 180, 'strength_endurance': 90,
    'power': 240, 'aerobic_base': 0, 'anaerobic_intervals': 120,
    'mixed_modal_conditioning': 60, 'mobility': 30, 'movement_skill': 30,
    'durability': 0, 'combat_sport': 0, 'rehab': 30,
}

_ZONE_RE = re.compile(r'[Zz]one\s*(\d)(?:\s*[-–]\s*(\d))?')


def _pick(d: dict, *keys):
    """First present value among snake_case / camelCase spellings."""
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


def _infer_slot_type(load: dict, explicit) -> str:
    """Port of WatchSessionManager.inferSlotType for legacy programs missing slot_type."""
    if explicit:
        return explicit
    if _pick(load, 'distance_km', 'distanceKm') is not None:
        return 'distance'
    # Sub-500m carries (40m farmer carry, 20m bear crawl) keep distance_m rather
    # than distance_km. Without this they fell through to sets_reps and rendered
    # as "?x?" on the watch.
    if _pick(load, 'distance_m', 'distanceM') is not None:
        return 'distance'
    if _pick(load, 'hold_seconds', 'holdSeconds') is not None:
        return 'static_hold'
    if _pick(load, 'format') is not None:
        return 'emom'
    if _pick(load, 'duration_minutes', 'durationMinutes') is not None:
        return 'time_domain'
    if _pick(load, 'time_minutes', 'timeMinutes') is not None and \
       _pick(load, 'target_rounds', 'targetRounds') is not None:
        return 'amrap'
    if _pick(load, 'target_rounds', 'targetRounds') is not None:
        return 'for_time'
    return 'sets_reps'


def _parse_zone_range(zone_target):
    if not isinstance(zone_target, str):
        return None, None
    m = _ZONE_RE.search(zone_target)
    if not m:
        return None, None
    lower = int(m.group(1))
    upper = int(m.group(2)) if m.group(2) else lower
    return lower, upper


def _watch_mmss(sec) -> str:
    return f'{int(sec) // 60}:{int(sec) % 60:02d}'


def _fmt_watch_load(slot_type: str, load: dict, rest_until_hr: int | None = None) -> str:
    sets = _pick(load, 'sets')
    sw = _pick(load, 'switch_at_sec', 'switchAtSec')
    switch = f', switch at {_watch_mmss(sw)}' if sw else ''
    reps = _pick(load, 'reps')
    reps_s = str(reps) if reps is not None else '?'
    if slot_type == 'sets_reps':
        s = str(sets) if sets is not None else '?'
        kg = _pick(load, 'weight_kg', 'weightKg', 'suggested_weight_kg', 'suggestedWeightKg')
        rpe = _pick(load, 'target_rpe', 'targetRpe')
        if kg is not None:
            return f'{s}×{reps_s} @ {kg} kg'
        if rpe is not None:
            return f'{s}×{reps_s} @ RPE {rpe}'
        return f'{s}×{reps_s}'
    if slot_type in ('time_domain', 'skill_practice'):
        mins = _pick(load, 'duration_minutes', 'durationMinutes')
        zt = _pick(load, 'zone_target', 'zoneTarget')
        if mins is not None:
            return f'{mins} min{switch}' + (f' — {zt}' if zt else '')
        return 'Duration TBD'
    if slot_type == 'emom':
        mins = _pick(load, 'time_minutes', 'timeMinutes')
        rounds = _pick(load, 'target_rounds', 'targetRounds')
        work = _pick(load, 'work_sec', 'workSec')
        rest = _pick(load, 'rest_sec', 'restSec')
        if rounds is not None and work:
            # e.g. "8 x 20s/10s" (Tabata), "10 x 60s" (EMOM strength) or
            # "20 x 15s, rest to HR 129" (a rest that ends on heart rate)
            if rest and rest_until_hr:
                return f'{rounds} x {work}s, rest to HR {rest_until_hr}{switch}'
            span = f'{work}s/{rest}s' if rest else f'{work}s'
            reps = _pick(load, 'reps_per_round', 'repsPerRound')
            bell = _pick(load, 'weight_kg', 'weightKg')
            per = 'each side/round' if _pick(load, 'each_side', 'eachSide') else 'reps/round'
            return (f'{rounds} x {span}' + (f' · {reps} {per}' if reps is not None else '')
                    + (f' @ {bell:g} kg' if bell is not None else '') + switch)
        if mins is not None and rounds is not None:
            return f'{mins} min / {rounds} rounds'
        return _pick(load, 'format') or 'EMOM'
    if slot_type == 'amrap':
        mins = _pick(load, 'time_minutes', 'timeMinutes')
        return f'AMRAP {mins} min' if mins is not None else 'AMRAP'
    if slot_type == 'for_time':
        rounds = _pick(load, 'target_rounds', 'targetRounds')
        scheme = _pick(load, 'rep_scheme', 'repScheme')
        if scheme:
            return f'{rep_scheme_text(scheme)} for time'
        return f'{rounds} rounds for time' if rounds is not None else 'For time'
    if slot_type == 'distance':
        km = _pick(load, 'distance_km', 'distanceKm')
        if km is not None:
            pack = _pick(load, 'pack_load_kg', 'packLoadKg')
            return f'{km} km' + (f' @ {pack} kg' if pack is not None else '')
        m = _pick(load, 'distance_m', 'distanceM')
        if m is not None:
            sets = _pick(load, 'sets')
            return (f'{sets}x{m} m' if sets is not None else f'{m} m')
        return 'Distance'
    if slot_type == 'amrap_movement':
        scheme = _pick(load, 'rep_scheme', 'repScheme')
        if scheme:
            return f'{rep_scheme_text(scheme)} reps'
        rpr = _pick(load, 'reps_per_round', 'repsPerRound')
        return f'{rpr} reps / round' if rpr is not None else 'Per round'
    if slot_type == 'static_hold':
        secs = _pick(load, 'hold_seconds', 'holdSeconds')
        prefix = f'{sets}×' if sets is not None else ''
        return f'{prefix}{secs}s hold' if secs is not None else f'{prefix}hold'
    return ''


@loader.scoped_cache
def _exercise_bells() -> dict:
    """{exercise id: bells} for the double-bell exercises (exercises.yaml
    `bells`), read once per view of the packages. A program stored before the
    field keeps its own copy of each exercise, so the watch reads the library's."""
    index, _ = loader.load_all_exercises()
    return {i: e['bells'] for i, e in index.items() if e.get('bells')}


def _rest_until_hr(load: dict, max_hr: int | None) -> int | None:
    """An HR-gated rest's heart rate in bpm: the slot's share of the athlete's
    max HR (`rest_until_hr_pct`, progression.watch_cues), the shared default
    max HR when the athlete's is not known."""
    pct = _pick(load, 'rest_until_hr_pct', 'restUntilHrPct')
    if not pct:
        return None
    if not max_hr:
        from src.analytics import zones as _zones
        max_hr = _zones.default_max_hr()
    return int(round(max_hr * float(pct) / 100))


def _encode_watch_exercise(ea: dict, modality: str, max_hr: int | None = None) -> dict | None:
    """Project one exercise assignment into the compact watch shape.

    Slots flagged `skip_exercise` (BJJ drilling/rolling rounds, circuit round
    wrappers) resolve to no exercise at all. Returning None for those meant a
    whole bjj_class session arrived at the watch as an empty exercise list, so
    they are projected as named meta blocks instead.

    `bells`, `switchAtSec` and `restUntilHr` are sent only when they apply —
    the Garmin parses the whole day in a small heap.
    """
    ex = ea.get('exercise')
    if ea.get('injury_skip') or ea.get('injurySkip'):
        return None
    is_meta = bool(ea.get('meta')) or bool(_pick(ea, 'skip_exercise', 'skipExercise'))
    if not ex and not is_meta:
        return None
    ex = ex or {}

    load = ea.get('load') or {}
    slot_type = _infer_slot_type(load, _pick(ea, 'slot_type', 'slotType'))
    zone_target = _pick(load, 'zone_target', 'zoneTarget')
    # Prefer the structured bounds the engine now emits; fall back to parsing the
    # label for programs generated before that change.
    zlo = _pick(load, 'zone_lower', 'zoneLower')
    zhi = _pick(load, 'zone_upper', 'zoneUpper')
    if zlo is None:
        zlo, zhi = _parse_zone_range(zone_target)
    rest = _pick(ea, 'rest_sec', 'restSec')
    if rest is None:
        rest = _MODALITY_REST_DEFAULTS.get(modality)
    reps = _pick(load, 'reps')
    slot_role = _pick(ea, 'slot_role', 'slotRole') or ''
    patterns = ex.get('movement_patterns') or []
    gate = _rest_until_hr(load, max_hr)

    out = {
        'exerciseId': ex.get('id'),
        'name': ex.get('name') or _session_blocks.step_name(slot_role),
        'slotType': slot_type,
        'slotRole': slot_role,
        'isMeta': is_meta,
        'loadDescription': _fmt_watch_load(slot_type, load, rest_until_hr=gate),
        'loadNote': _pick(ea, 'load_note', 'loadNote'),
        'coachingCue': _pick(ea, 'notes') or ex.get('notes'),
        # Identity — drives the movement-pattern icon and side alternation.
        'category': ex.get('category'),
        'movementPattern': patterns[0] if patterns else None,
        'bilateral': ex.get('bilateral'),
        'sets': _pick(load, 'sets'),
        'reps': str(reps) if reps is not None else None,
        'weightKg': _pick(load, 'weight_kg', 'weightKg', 'suggested_weight_kg', 'suggestedWeightKg'),
        'targetRpe': _pick(load, 'target_rpe', 'targetRpe'),
        # A paced slot's pace, from the exercise's competition cap
        # (progression.paced_rpm); absent otherwise, never a default.
        'targetRpm': _pick(load, 'target_rpm', 'targetRpm'),
        'rir': _pick(load, 'rir'),
        'durationMinutes': _pick(load, 'duration_minutes', 'durationMinutes'),
        'zoneTarget': zone_target,
        'timeMinutes': _pick(load, 'time_minutes', 'timeMinutes'),
        'targetRounds': _pick(load, 'target_rounds', 'targetRounds'),
        'emomFormat': _pick(load, 'format'),
        # Real interval structure — Tabata's 20s/10s, EMOM's 60s window.
        'workSec': _pick(load, 'work_sec', 'workSec'),
        'intervalRestSec': _pick(load, 'rest_sec', 'restSec'),
        'holdSeconds': _pick(load, 'hold_seconds', 'holdSeconds'),
        'distanceKm': _pick(load, 'distance_km', 'distanceKm'),
        'distanceM': _pick(load, 'distance_m', 'distanceM'),
        'repsPerRound': _pick(load, 'reps_per_round', 'repsPerRound'),
        'packLoadKg': _pick(load, 'pack_load_kg', 'packLoadKg'),
        'focus': _pick(load, 'focus'),
        'parentSlotRole': _pick(ea, 'parent_slot_role', 'parentSlotRole'),
        'restSeconds': rest,
        'prescribedZoneLower': zlo,
        'prescribedZoneUpper': zhi,
        # A test's scored slot ({id, result}); encode_watch_session turns it
        # into the compact `standard` with `?spec=1` and drops it otherwise.
        '_standard': ea.get('standard'),
        # What the slot logs (src/outcome_fields.py); encode_watch_session
        # turns it into the step's `logs` with `?spec=1`.
        '_fields': [] if is_meta else _outcome_fields.fields_for(slot_type, ex, load),
        # The slot type whose screen the step takes (src/watch_spec.step_type):
        # an AMRAP scored in reps runs as a timed step.
        '_screenType': _watch_spec.step_type(slot_type, load),
        # The rounds of blocks it is in (src/repeats.py): encode_watch_session
        # writes them out as steps.
        '_repeat': load.get('repeat'),
    }
    # A rest after the block, before the next step (the watches run it).
    if load.get('rest_after_sec'):
        out['restAfterSec'] = load['rest_after_sec']
    if load.get('max_reps'):
        out['maxReps'] = True
    # Bells held at once (2 for a double; the weight is one bell's), a hand
    # switch so many seconds into the work, and an interval rest that ends
    # once heart rate is under this bpm (rest_sec is then its cap).
    bells = ex.get('bells') or (_exercise_bells().get(ex.get('id')) if ex.get('id') else None)
    if bells and bells != 1:
        out['bells'] = bells
    sw = _pick(load, 'switch_at_sec', 'switchAtSec')
    if sw:
        out['switchAtSec'] = sw
    # The count a round is one side's (a contract block's `each_side`): the
    # watches say "5 each side", not "5 reps".
    if _pick(load, 'each_side', 'eachSide') and out.get('repsPerRound') is not None:
        out['eachSide'] = True
    if gate:
        out['restUntilHr'] = gate
    # Reps round by round (Fran's [21, 15, 9]), in place of repsPerRound.
    scheme = _pick(load, 'rep_scheme', 'repScheme')
    if scheme:
        out['repScheme'] = list(scheme)
    # An interval whose even rounds are another movement (Wildman's Option C:
    # two-hand, then hand-to-hand): the watches name each round's.
    alternate = (load.get('alternate') or {}).get('name')
    if alternate:
        out['alternateName'] = alternate
    return out


def _short_names(names: list[str]) -> list[str]:
    """Movement names for one line of a watch: without a closing bracket's
    aside, and without the word they all open with ("Kettlebell clean",
    "Kettlebell strict press" → "Clean", "Strict press")."""
    bare = [re.sub(r'\s*\([^)]*\)\s*$', '', n or '').strip() or (n or '') for n in names]
    words = [n.split() for n in bare]
    if len(bare) > 1 and all(len(w) > 1 for w in words) and len({w[0].lower() for w in words}) == 1:
        bare = [' '.join(w[1:]) for w in words]
    return [n[:1].upper() + n[1:] for n in bare]


def _movement_count(e: dict, name: str) -> str:
    """One movement of a round in a few characters: "2 Clean", "Row"."""
    n = e.get('repsPerRound')
    side = ' each side' if e.get('eachSide') else ''
    return f"{n} {name}{side}" if n else name


def _fold_interval_movements(exercises: list[dict]) -> list[dict]:
    """An interval whose every round is several movements (an EMOM of a
    complex: 2 cleans, 1 press, 3 front squats on the minute) as one step.

    The movements under an `emom` slot (`parent_slot_role`) leave the list and
    the interval's line says them — "2 Clean · 1 Press · 3 Front squat" — so
    the clock runs the piece on every client. Each client folds the movements
    of a rounds or for-time piece itself; under an interval the Garmin did and
    the Apple Watch and the phone drew each as a step of its own after the
    clock had finished."""
    parents = {e['slotRole']: e for e in exercises
               if e['slotRole'] and _watch_spec.template_for_slot_type(e['slotType']) == 'interval'}
    if not parents:
        return exercises
    out, parts = [], {}
    for e in exercises:
        parent = parents.get(e.get('parentSlotRole') or '')
        if parent is not None and parent is not e and e['slotType'] == 'amrap_movement':
            parts.setdefault(parent['slotRole'], []).append(e)
            continue
        out.append(e)
    for role, movements in parts.items():
        lead = parents[role]
        every = [lead] + movements
        lead['focus'] = ' · '.join(_movement_count(m, n) for m, n in
                                   zip(every, _short_names([m['name'] for m in every])))
        lead['_folded'] = True
    return out


def _own_modality_display(modality: str) -> dict | None:
    """The display of a modality one of the athlete's own packages brings
    (vocabulary.yaml), with its `family` — what a watch that has never heard of
    the id records it as (a run, not strength). None for a commons modality."""
    own = loader.load_vocabulary()['modalities'].get(modality)
    if not own or not isinstance(own.get('display'), dict):
        return None
    out = {k: own['display'][k] for k in ('label', 'short', 'color', 'icon') if k in own['display']}
    if own.get('family'):
        out['family'] = own['family']
    return out


def encode_watch_session(s: dict, session_key: str, *, completed: bool = False,
                         spec_level: int = 0, last: dict | None = None,
                         results: dict | None = None, sex: str = 'male',
                         max_hr: int | None = None) -> dict:
    """One stored session in the watch's shape.

    With spec_level >= 1 the session also says which package owns it and
    carries that package's resolved screens (src/watch_spec.py): `watch` holds
    the package-level settings, `screens` the deduplicated specs, and each
    exercise names its spec by `screen`. garmin/tools/gen_watch_demo.py encodes
    the demo programmes through this too, so demo and real sessions agree.

    A step whose screen does not record what its slot logs, and that the
    watches ask for at the end (the vocabulary's `capture.asked`: a timed
    kettlebell set's reps), carries it as `logs` (src/outcome_fields.py).

    A test's scored slot also carries `standard` — its short name, result
    kind, best and the number for the next level (`standards.watch_standard`,
    from `results`, summarise()'s standards; the entry level without one) —
    and its screen shows it (`standard_target`), whatever the package's spec
    says. Only with `?spec=1`, and only on test slots: the Garmin payload is
    small.
    """
    modality = s.get('modality') or ''
    archetype = s.get('archetype') or {}
    exercises = [e for e in (_encode_watch_exercise(ea, modality, max_hr)
                             for ea in (s.get('exercises') or [])) if e is not None]
    if spec_level >= 1:
        exercises = _fold_interval_movements(exercises)
    # Rounds of blocks, written out a step a round, at every spec level: an
    # older build still runs the clock (src/repeats.py).
    exercises = _repeats.unroll(exercises)
    refs = [e.pop('_standard', None) for e in exercises]
    fields = [e.pop('_fields', None) or [] for e in exercises]
    screen_types = [e.pop('_screenType', None) or e['slotType'] for e in exercises]
    out = {
        'sessionId': session_key,
        'completed': completed,
        'modalityId': modality,
        # Archetype identity drives the category icon, and on builds before 1.4
        # the watch's per-archetype behaviour table.
        'archetypeId': archetype.get('id'),
        'archetypeName': archetype.get('name') or modality,
        'archetypeCategory': archetype.get('category'),
        'estimatedMinutes': _pick(archetype, 'duration_estimate_minutes', 'durationEstimateMinutes') or 45,
        'isDeload': bool(_pick(s, 'is_deload', 'isDeload')),
        'exercises': exercises,
    }
    # The session's workout icon (src/session_icon.py); an older build ignores
    # it, a session without one draws its modality icon.
    icon = _session_icon.session_icon(s)
    if icon:
        out['icon'] = icon
    # A modality one of the athlete's own packages brings (vocabulary.yaml) is
    # in no client's compiled table: its display rides with the session, so the
    # watch draws its colour and label. Never for a commons modality.
    display = _own_modality_display(modality)
    if display:
        out['modalityDisplay'] = display
    # A temporary change's stand-in names the planned session it stands in
    # for (src/temporary_change.py); only such a session carries the key.
    stand_in = (s.get('stands_in_for') or {}).get('name')
    if stand_in:
        out['standInFor'] = stand_in
    if spec_level >= 1:
        package_id = _watch_spec.session_package(s)
        table, keys = _watch_spec.session_screens(
            package_id, archetype.get('id'),
            [(e['slotRole'] or None, t) for e, t in zip(exercises, screen_types)],
        )
        by_id = _bd.by_id() if any(refs) else {}
        vocab = _watch_spec.vocabulary()
        asked = (vocab.get('capture') or {}).get('asked') or []
        # Where each step sits in the session (src/session_blocks.py): sent
        # only off the main work, with each stage's word once a session.
        stages = _session_blocks.step_stages(s)
        labels: dict = {}
        for e, key, ref, logged in zip(exercises, keys, refs, fields):
            e['screen'] = key
            stage = stages.get(e['slotRole']) or 'main'
            if stage != 'main':
                e['stage'] = stage
                labels[stage] = _session_blocks.stage_label(stage)
            # An interval whose rounds are several movements says them in its
            # line (`_fold_interval_movements`).
            if e.pop('_folded', False):
                e['screen'] = key = _watch_spec.with_lines(table, key, 'focus')
            # What the watch asks at the end because the screen does not
            # record it (a timed kettlebell set's reps); a test asks for its
            # result instead.
            template = (table.get(key) or {}).get('template')
            ask = [] if ref else _outcome_fields.logs(
                logged, asked, (vocab['templates'].get(template) or {}).get('records'))
            if ask:
                e['logs'] = ask
            # What was done last time ("24kg × 10"), src/last_time.py.
            if last and e.get('exerciseId') in last:
                e['last'] = last[e['exerciseId']]
            sid = (ref.get('id') if isinstance(ref, dict) else ref) if ref else None
            if sid in by_id:
                e['standard'] = _standards_mod.watch_standard(
                    by_id[sid], (results or {}).get(sid), sex,
                    ref.get('result') if isinstance(ref, dict) else None)
                e['screen'] = _watch_spec.with_lines(table, key, 'standard_target')
        out['packageId'] = package_id
        out['watch'] = _watch_spec.session_identity(package_id)
        out['screens'] = table
        if labels:
            out['stageLabels'] = labels
    return out


def _today_match_sets(matches: list[dict]) -> tuple[set, set]:
    """(session uids, legacy keys) of the athlete's live matches. A match that
    carries a uid is known only by it, so another version's '3-Friday-0' never
    marks this version's session done, and an unscoped match whose workout
    does not fall on this program's date for its key is not live either."""
    uids, keys = set(), set()
    for m in matches:
        if m.get('matchConfidence') == 'rejected' or m.get('inCurrentProgram') is False:
            continue
        if m.get('sessionUid'):
            uids.add(m['sessionUid'])
        elif m.get('sessionKey'):
            keys.add(m['sessionKey'])
    return uids, keys


def _active_version_or_none(user_id: str) -> str | None:
    try:
        from src import program_history
        return program_history.active_version_id(user_id)
    except Exception:
        return None


def _program_history_uid(vid: str | None, week_index: int, day_name: str, i: int) -> str | None:
    if not vid:
        return None
    from src import program_history
    return program_history.session_uid(vid, week_index, day_name, i)


def _watch_progress(user_id: str, program: dict, weeks: list, start: _date, today: _date,
                    week_index: int, is_done) -> dict:
    """Progress for a watch: this program week's sessions done of those due
    and of all it holds, the program's so far, and the methodology's headline
    sentence (Today's Progress card).

    The counts are the same done test as each session's `completed` — a log
    with a completion time or a matched workout — over dates, never the
    analytics engine, so the morning sync stays a few dict lookups. The
    headline is the program analytics document's cached copy, which the
    phone and the web write when they open it; a watch never computes one.
    """
    def tally(w_index: int, until: _date | None):
        done = due = total = 0
        w = weeks[w_index]
        for offset in range(7):
            d = start + _timedelta(days=w_index * 7 + offset)
            d_name = _DAY_NAMES[d.weekday()]
            for i, _s in enumerate((w.get('schedule') or {}).get(d_name) or []):
                finished = is_done(w_index, d_name, i)
                if (_s or {}).get('added') and not finished:
                    continue   # an extra counts once done (analytics.context.Context.sessions)
                total += 1
                done += int(finished)
                if until is None or d <= until or finished:
                    due += 1
        return done, due, total

    w_done, w_due, w_total = tally(week_index, today)
    p_done = p_due = 0
    for wi in range(week_index + 1):
        d, due, _ = tally(wi, today)
        p_done += d
        p_due += due
    out = {
        'week': {'number': week_index + 1, 'of': len(weeks), 'done': w_done, 'due': w_due, 'sessions': w_total},
        'program': {'done': p_done, 'due': p_due,
                    'pct': round(100 * p_done / p_due) if p_due else None},
    }
    try:
        key = f"{start.isoformat()}:{(program.get('sourceGoalIds') or ['-'])[0]}"
        h = _health.get_progression_headline(user_id, key)
        if h:
            out['headline'] = {k: h.get(k) for k in ('label', 'text', 'trendText', 'status')}
    except Exception:
        pass
    return out


@app.put('/api/user/live-workout')
@require_auth
def put_live_workout():
    """Where a watch's workout stands now (src/live_workout.py), for the phone
    to follow. The Garmin sends it at each move — start, a step, a set, a
    rest, pause, resume, the end; 422 with the error list for a state that is
    not one (resending cannot fix it). Kept in the process, never stored."""
    from src import live_workout
    state, errors = live_workout.validate(request.get_json(silent=True))
    if errors:
        return jsonify({'detail': 'invalid live workout', 'errors': errors}), 422
    live_workout.put(g.user_id, state)
    return jsonify({'stored': True})


@app.get('/api/user/live-workout')
@require_auth
def get_live_workout():
    """The workout a watch is running, or one that ended in the last minutes
    (`status: ended`); `live` is null when there is none. `now` is the
    server's clock, for a reader that wants to see how old `at` is."""
    from src import live_workout
    return jsonify({'live': live_workout.get(g.user_id),
                    'now': _datetime.now(_timezone.utc).isoformat().replace('+00:00', 'Z')})


@app.get('/api/user/today-session')
@require_auth
def get_today_session():
    """Compact projection of today's scheduled session(s) for the watch companion.

    Server-side port of ios/.../WatchSessionManager.syncProgram(): derives the
    current week + weekday from programStartDate and returns only the fields the
    slot-type views need. ?date=YYYY-MM-DD names the day; the watch sends its own
    local date, because the server's is UTC. ?week=1 adds `days`, today and the
    six after it (within the program), for the watch's Week menu.
    """
    from src.db import get_user_program
    program = get_user_program(g.user_id)
    if not isinstance(program, dict):
        return jsonify({'status': 'no_program'})
    program = _normalize_program_keys(program)
    current = program.get('currentProgram') or {}
    start_str = program.get('programStartDate')
    weeks = current.get('weeks') or []
    if not start_str or not weeks:
        return jsonify({'status': 'no_program'})

    date_str = request.args.get('date')
    try:
        today = _date.fromisoformat(date_str) if date_str else _date.today()
        start = _date.fromisoformat(str(start_str)[:10])
    except ValueError:
        return jsonify({'status': 'no_program'})

    days_since = (today - start).days
    if days_since < 0:
        return jsonify({'status': 'not_started', 'startsOn': str(start)})
    week_index = days_since // 7
    day_name = _DAY_NAMES[today.weekday()]
    if week_index >= len(weeks):
        return jsonify({'status': 'program_expired'})

    week = weeks[week_index]
    schedule = week.get('schedule') or {}
    sessions = schedule.get(day_name) or []

    # Which of today's sessions are already done, for the watch glance's ring:
    # a session log with a completion time, or a workout matched to the session
    # (so a workout recorded on the phone or another watch counts too).
    # The key ('3-Friday-0') repeats across program versions, so a match that
    # names a session uid counts only for this version's session; a legacy
    # match without one still counts by key.
    session_logs = _health.get_session_logs(g.user_id)
    matched_uids, matched_keys = _today_match_sets(_health.get_matches(g.user_id))
    vid = _active_version_or_none(g.user_id)

    # ?spec=1: the watch build reads package screen specs. Without it the
    # payload is what builds before 1.4 parse, key for key.
    try:
        spec_level = int(request.args.get('spec') or 0)
    except ValueError:
        spec_level = 0

    def is_done(w_index: int, d_name: str, i: int) -> bool:
        w = weeks[w_index]
        session_key = f"{_pick(w, 'week_number', 'weekNumber')}-{d_name}-{i}"
        log = session_logs.get(session_key) or {}
        uid = _program_history_uid(vid, w_index, d_name, i)
        matched = (uid in matched_uids) if uid else False
        return bool(log.get('completedAt')) or matched or session_key in matched_keys

    # What was done last time, per exercise: this program's logs and earlier
    # programs' (a regenerate mints a new version and would otherwise empty
    # it). Never fails the sync: without it the watch shows no "last".
    last = None
    if spec_level >= 1:
        try:
            from src import last_time as _last_time
            tz = (_db.get_user_profile(g.user_id) or {}).get('timezone')
            last = _last_time.last_by_exercise(
                list(session_logs.values()) + list(_health.get_session_logs_by_uid(g.user_id).values()),
                str(today), tz=tz)
        except Exception as e:
            app.logger.warning('today-session: last time failed: %s', e)

    # A test today: each scored slot says its standard's best and the number
    # for the next level. Read only when today has a test.
    std_results, std_sex = None, 'male'
    if spec_level >= 1 and any(ea.get('standard') for s in sessions for ea in (s.get('exercises') or [])):
        try:
            std_sex, std_tz = _standards_context(g.user_id)
            std_results = _standards_mod.summarise(
                _bd.load_benchmarks(), _health.get_performance_logs(g.user_id), std_sex, std_tz)['standards']
        except Exception as e:
            app.logger.warning('today-session: standards failed: %s', e)

    # The athlete's max HR (hrConfig, else 220 − age): an HR-gated rest's bpm
    # on both watches, and with ?spec=1 the Apple Watch's zone alerts.
    try:
        max_hr = _get_user_max_hr(g.user_id)
    except Exception as e:
        app.logger.warning('today-session: max HR failed: %s', e)
        max_hr = None

    def encode_day(w_index: int, d_name: str, level: int) -> list[dict]:
        w = weeks[w_index]
        out = []
        for i, s in enumerate((w.get('schedule') or {}).get(d_name) or []):
            session_key = f"{_pick(w, 'week_number', 'weekNumber')}-{d_name}-{i}"
            out.append(encode_watch_session(
                s, session_key, completed=is_done(w_index, d_name, i), spec_level=level,
                last=last if level >= 1 else None, results=std_results, sex=std_sex,
                max_hr=max_hr,
            ))
            # The session's stable identity in the plan (program_history):
            # the phone's player uploads by it, so a day with two sessions,
            # or one from a plan since replaced, lands on its own row.
            uid = _program_history_uid(vid, w_index, d_name, i)
            if uid:
                out[-1]['sessionUid'] = uid
        return out

    out_sessions = encode_day(week_index, day_name, spec_level)

    try:
        bio, sources = _bio_for_scoring(g.user_id, days=14)
        readiness = _compute_readiness(
            bio, session_logs, user_id=g.user_id, sources=sources,
        )
    except Exception:
        readiness = None

    # Tomorrow's first session, for the glance's rest-day and evening preview.
    tomorrow = None
    t_index = (days_since + 1) // 7
    if t_index < len(weeks):
        t_day = _DAY_NAMES[(today.weekday() + 1) % 7]
        t_sessions = (weeks[t_index].get('schedule') or {}).get(t_day) or []
        if t_sessions:
            first = t_sessions[0]
            t_arch = first.get('archetype') or {}
            tomorrow = {
                'dayName': t_day,
                'sessionCount': len(t_sessions),
                'modalityId': first.get('modality') or '',
                'archetypeName': t_arch.get('name') or first.get('modality') or '',
                'estimatedMinutes': _pick(t_arch, 'duration_estimate_minutes', 'durationEstimateMinutes') or 45,
                # The glance's card ("[icon] 90 min  [steps] 5 ex"): the category
                # picks the icon, and the count is the exercises the watch would
                # be sent for it.
                'archetypeCategory': t_arch.get('category'),
                'exerciseCount': sum(
                    1 for ea in (first.get('exercises') or [])
                    if _encode_watch_exercise(ea, first.get('modality') or '') is not None),
            }
            t_icon = _session_icon.session_icon(first)
            if t_icon:
                tomorrow['icon'] = t_icon
            t_display = _own_modality_display(first.get('modality') or '')
            if t_display:
                tomorrow['modalityDisplay'] = t_display
        else:
            tomorrow = {'dayName': t_day, 'sessionCount': 0}

    body = {
        'status': 'ok',
        'date': str(today),
        # Position in the program, not the stored absolute week_number.
        # programStartDate anchors weeks[0] as week 1, so a program whose weeks
        # are numbered 16..31 (the tail of an earlier plan) was reporting
        # "week 16" on its first day. absoluteWeekNumber keeps the stored value
        # for anything that genuinely wants it.
        'weekNumber': week_index + 1,
        'totalWeeks': len(weeks),
        'absoluteWeekNumber': _pick(week, 'week_number', 'weekNumber'),
        'phase': week.get('phase'),
        'dayName': day_name,
        'isRestDay': len(out_sessions) == 0,
        'readiness': readiness,
        'sessions': out_sessions,
        'tomorrow': tomorrow,
        'progress': _watch_progress(g.user_id, program, weeks, start, today, week_index, is_done),
    }
    if spec_level >= 1:
        body['specVersion'] = _watch_spec.spec_version()
        # For the zone alerts of a watch that cannot read zones off the
        # device: the Apple Watch, whose phone used to work it out from a date
        # of birth of its own. The Garmin reads its zones from the watch
        # (UserProfile).
        if max_hr is not None:
            body['maxHR'] = max_hr
    if request.args.get('week') == '1':
        # The demo's day shape ({offset, title, sessions}). No screen specs: the
        # Week menu lists sessions and their steps, it never runs them.
        days = []
        for offset in range(7):
            d_since = days_since + offset
            if d_since // 7 >= len(weeks):
                break
            d_name = _DAY_NAMES[(today.weekday() + offset) % 7]
            d_sessions = encode_day(d_since // 7, d_name, 0)
            title = d_sessions[0]['archetypeName'] if d_sessions else 'Rest'
            if len(d_sessions) > 1:
                title += f' +{len(d_sessions) - 1}'
            days.append({'offset': offset, 'date': str(today + _timedelta(days=offset)),
                         'title': title, 'sessions': d_sessions})
        body['days'] = days
    return jsonify(body)


# ---------------------------------------------------------------------------
# Health data storage
# ---------------------------------------------------------------------------

from src import health_store as _health


@app.get('/api/health/snapshot')
@require_auth
def health_snapshot():
    return jsonify({
        'workouts':        _health.get_workouts(g.user_id, summary_only=True),
        'sessionLogs':     _health.get_session_logs(g.user_id),
        'dailyBio':        _health.get_daily_bio(g.user_id),
        'matches':         _health.get_matches(g.user_id),
        'performanceLogs': _health.get_performance_logs(g.user_id),
    })


@app.get('/api/health/linking')
@require_auth
def health_linking():
    """Log ▸ Linking for a client with no matcher of its own (the phone): one
    card per day, workouts beside the sessions planned that day, existing
    links, and same-day suggestions (`src/linking.py`, the server's copy of
    the web's `lib/linking.ts`).

    `today` is the athlete's date (the server's is UTC); `dismissed` repeats,
    each `<workoutId>|<session key>` the athlete waved away on that device.
    """
    from src import linking, program_history
    from src.db import get_user_program
    try:
        today = str(_date.fromisoformat(request.args.get('today') or str(_date.today())))
    except ValueError:
        return jsonify({'error': 'bad_date'}), 400
    dismissed = frozenset(d for d in request.args.getlist('dismissed') if '|' in d)

    workouts = _health.get_workouts(g.user_id, summary_only=True)
    all_matches = _health.get_matches(g.user_id)
    envelope = get_user_program(g.user_id)
    envelope = _normalize_program_keys(envelope) if isinstance(envelope, dict) else {}
    try:
        version_id = program_history.active_version_id(g.user_id)
        oldest = min((w['date'] for w in workouts if w.get('date')), default=today)
        history = _planned_sessions_json(g.user_id, min(oldest, today), today, all_matches)
        labels = {a['versionId']: a.get('goalName') or a['label']
                  for a in program_history.list_activations(g.user_id)}
    except Exception as hist_err:            # no history tables: current program only
        app.logger.warning('linking history unavailable: %s', hist_err)
        version_id, history, labels = None, [], {}

    days = linking.build_linking_days(
        workouts=workouts,
        matches=all_matches,
        pending=_health.get_match_suggestions(g.user_id),
        program=envelope.get('currentProgram'),
        program_start_date=envelope.get('programStartDate'),
        program_version_id=version_id,
        history=history,
        today=today,
        dismissed=dismissed,
    )
    return jsonify({'today': today, 'programVersionId': version_id,
                    'days': linking.to_wire(days, labels)})


@app.post('/api/health/workouts')
@require_auth
def health_upsert_workouts():
    body = request.get_json(silent=True) or {}
    workouts = body.get('workouts', [])
    if not isinstance(workouts, list):
        return jsonify({'detail': 'workouts must be an array'}), 400

    # `autoMatch` marks an automatic import (the iOS Apple Health relay) rather
    # than an interactive one. Those need the server-side matcher, because the
    # client doing the importing has no matcher of its own and there may be no
    # browser open at all.
    auto_match = bool(body.get('autoMatch'))

    # An automatic import also respects the athlete's settings — enforcing this
    # only in the UI would leave the toggle decorative.
    if auto_match:
        sources = {w.get('source') for w in workouts if isinstance(w, dict)}
        # Apple Health is the relay's own channel; a Garmin-written workout
        # arriving through it is gated on the Garmin toggle, as the athlete
        # would expect from the label.
        allowed = {
            s for s in sources
            if integration_allows(g.user_id, 'garmin' if s == 'garmin' else 'appleHealth')
        }
        workouts = [w for w in workouts if w.get('source') in allowed]
        if not workouts:
            return jsonify({'saved': 0, 'skipped': 'auto-import disabled'})

    # Enrich elevation from GPS track altitude when the client only sent gain (loss=0).
    # Apple Watch live workouts always arrive with loss=0; recalculate from track altitude.
    for workout in workouts:
        gps = workout.get('gpsTrack') or []
        elev = workout.get('elevation') or {}
        if any(p.get('altitude') is not None for p in gps) and elev.get('loss', 0) == 0:
            gain, loss = _calc_elevation(gps)
            if gain or loss:
                workout['elevation'] = {'gain': round(gain), 'loss': round(loss)}

    # raise_on_error: this is an automatic import path. Reporting success for a
    # write that failed loses the workout with nothing to retry from — the
    # client commits its HealthKit anchor on a 2xx and never offers it again.
    written = _health.upsert_workouts(g.user_id, workouts, raise_on_error=True)

    result = {'saved': written}
    if auto_match:
        from src import workout_matcher
        result['matched'] = workout_matcher.match_and_store(g.user_id, workouts)
    # After matching, so a run matched to a test session reads as that test.
    from src import standard_results
    standards = standard_results.after_workouts_import(g.user_id, workouts)
    if standards is not None:
        result['standards'] = standards
    return jsonify(result)


@app.delete('/api/health/workouts/<workout_id>')
@require_auth
def health_delete_workout(workout_id: str):
    _health.delete_workout(g.user_id, workout_id)
    return jsonify({'deleted': workout_id})


@app.get('/api/health/sessions/recent')
@require_auth
def health_recent_sessions():
    """Recent session logs, each naming the planned session it belongs to.

    A log's `session_key` is program-relative and stops resolving once the
    plan is replaced; its `session_uid` does not. The planned-sessions row
    for that uid gives the archetype name, modality, date and position, so a
    client can title a log from an earlier plan instead of showing its key.
    """
    from src import program_history
    logs = _health.get_recent_session_logs(g.user_id)
    try:
        planned = program_history.planned_rows_for_uids(
            g.user_id, [l.get('session_uid') for l in logs if l.get('session_uid')])
    except Exception as exc:
        app.logger.warning('recent sessions: planned lookup failed: %s', exc)
        planned = {}
    program_history.annotate_logs(logs, planned)
    return jsonify(logs)


@app.get('/api/health/bio/recent')
@require_auth
def health_recent_bio():
    return jsonify(_health.get_recent_bio_logs(g.user_id))


def _normalise_fatigue(log: dict) -> dict:
    """Fatigue is 1–5 on the web and in the type; the iOS slider sends 1–10.

    _score_fatigue assumes 1–5, so an iOS 7/10 read as "high accumulated
    fatigue". Anything above 5 is folded onto the 1–5 scale here, once, at the
    boundary, rather than in every reader.
    """
    import math
    for key in ('fatigueRating', 'fatigue_rating'):
        v = log.get(key)
        if isinstance(v, (int, float)) and v > 5:
            log[key] = int(math.ceil(v / 2))
    if 'fatigue_rating' in log and 'fatigueRating' not in log:
        log['fatigueRating'] = log.pop('fatigue_rating')
    return log


@app.put('/api/health/sessions/<path:session_key>/notes')
@require_auth
def health_upsert_session_notes(session_key: str):
    """Notes and fatigue only — the route the iOS app has been calling.

    It never existed: `<path:session_key>` on the route below swallowed the
    `/notes` suffix, so every note and fatigue rating the phone saved landed in
    a phantom row keyed "1-Monday-0/notes" and was invisible to analytics.
    Registered with a static suffix, which werkzeug ranks above the path
    catch-all; test_program_analytics.py asserts the routing.
    """
    body = _normalise_fatigue(request.get_json(silent=True) or {})
    log = {'sessionKey': session_key, 'notes': body.get('notes', ''),
           'exercises': {}, 'source': body.get('source') or 'ios'}
    if body.get('fatigueRating') is not None:
        log['fatigueRating'] = body['fatigueRating']
    if _health.upsert_session_log(g.user_id, log) is None:
        return jsonify({'detail': 'could not save the session log'}), 503
    return jsonify({'saved': session_key})


@app.delete('/api/health/sessions/<path:session_key>/completion')
@require_auth
def health_clear_session_completion(session_key: str):
    """Undo "mark complete" for one session.

    The upsert keeps the later of the stored and incoming `completed_at`
    (GREATEST), so a PUT can never clear it — which is why the iOS undo was
    client-only and the session came back completed on the next sync. Clears
    the timestamp and leaves sets, notes, fatigue and HR in place. Static
    suffix for the same reason as `/notes` above.
    """
    _health.clear_session_completion(g.user_id, session_key)
    return jsonify({'cleared': session_key})


@app.put('/api/health/sessions/by-uid/<path:session_uid>')
@require_auth
def health_upsert_session_by_uid(session_uid: str):
    """Write a session log against a planned session's durable identity.

    The route below takes the program-relative key ('3-Monday-0'), which names a
    different session in every plan the athlete has ever had; the server has to
    guess which program is meant. A client that knows the session_uid — which
    GET /api/programs/planned-sessions hands out — says it outright, and the log
    is unambiguous even for a session in a block that has since been replaced.

    The session key is still stored alongside, because plenty of readers speak
    only that; it is recovered from the uid when the body omits it.
    """
    log = _normalise_fatigue(request.get_json(silent=True) or {})
    log['sessionUid'] = session_uid
    if not log.get('sessionKey'):
        from src import program_history
        planned = program_history.resolve_session(g.user_id, session_uid=session_uid)
        log['sessionKey'] = planned['legacy_key'] if planned else session_uid
    return _save_session_log(log, {'saved': session_uid, 'sessionKey': log['sessionKey']})


@app.post('/api/health/sessions/<path:session_key>/confirm')
@require_auth
def health_confirm_session(session_key: str):
    """"Done as written": {clean: bool, rpe: 1-10} for a training-contract
    session (Wildman, BJJ). Writes each progressing exercise's prescribed
    rounds or seconds with the answer (src/training_contract
    .confirmation_outcomes), merged into its log, and completes the session if
    it was not. Only a clean session at or below the module's RPE advances it
    when the program is next regenerated (`confirmed_state`); a watch-recorded
    or linked workout logs no per-exercise outcome, so none ever did.

    A loaded lift (Starting Strength) is made or missed: `lifts` —
    {exercise id: {made: bool, weightKg?: number}} — says which and at what
    weight; `clean: true` alone means every lift was made as prescribed.
    `clean: false` without `lifts` is 422 there, so an older client's
    "not clean" cannot count every lift as missed and reset it.

    404 when the key names no session of the current program; 422 when the
    session has no modules or the answer is malformed."""
    from src import program_history, training_contract
    from src.db import get_user_program
    body = request.get_json(silent=True) or {}
    clean, rpe, lifts = body.get('clean'), body.get('rpe'), body.get('lifts')
    if not isinstance(clean, bool) or (rpe is not None and (isinstance(rpe, bool) or not isinstance(rpe, int)
                                                           or not 1 <= rpe <= 10)):
        return jsonify({'detail': 'clean (true/false) and rpe (1-10) are required'}), 422
    if lifts is not None and (not isinstance(lifts, dict) or any(
            not isinstance(v, dict) or not isinstance(v.get('made'), bool)
            or (v.get('weightKg') is not None and (isinstance(v['weightKg'], bool)
                                                  or not isinstance(v['weightKg'], (int, float))
                                                  or not v['weightKg'] > 0))
            for v in lifts.values())):
        return jsonify({'detail': 'lifts maps exercise ids to {made: true/false, weightKg?: kg}'}), 422
    uid = program_history.active_session_uid(g.user_id, session_key)
    planned = program_history.resolve_session(g.user_id, session_uid=uid) if uid else None
    program = program_history.unwrap(get_user_program(g.user_id) or {})
    try:
        session = program['weeks'][planned['week_index']]['schedule'][planned['day_name']][planned['session_index']]
    except (KeyError, IndexError, TypeError):
        return jsonify({'detail': f'{session_key!r} is no session of the current program'}), 404
    if not session.get('modules'):
        return jsonify({'detail': 'this session has no training-contract modules to confirm'}), 422
    if not clean and not lifts and any(m.get('lifts') for m in session['modules']):
        return jsonify({'detail': 'say which lifts were missed: lifts {exercise id: {made, weightKg}}'}), 422
    existing = _health.get_session_log(g.user_id, uid, session_key) or {}
    outcomes = training_contract.confirmation_outcomes(session, clean, rpe, existing.get('exercises'), lifts)
    # A work-up made with no weight would count the session and leave the
    # lift where it was: the next one would ask for another work-up.
    unweighed = sorted(eid for m in session['modules'] for eid in (m.get('lifts') or {})
                       if (outcomes.get(eid) or {}).get('made') and (outcomes.get(eid) or {}).get('weightKg') is None)
    if unweighed:
        return jsonify({'detail': f"enter the weight you worked up to: {', '.join(unweighed)}"}), 422
    log = {'sessionKey': session_key, 'sessionUid': uid, 'source': existing.get('source') or 'web',
           'notes': existing.get('notes') or '',
           'exercises': outcomes}
    if not existing.get('completedAt'):
        log['completedAt'] = _datetime.now(_timezone.utc).isoformat()
    # The answer carries what was written, so a client shows it without a reload.
    return _save_session_log(log, {'confirmed': session_key, 'clean': clean, 'rpe': rpe, 'lifts': lifts,
                                   'exercises': log['exercises'],
                                   'completedAt': log.get('completedAt') or existing.get('completedAt')})


_BRIEFING_DAYS = 180     # how far back an earlier program's logs are read
_BRIEFING_SESSIONS = 80  # and how many of them, newest first


def _briefing_target(weeks: list, start: _date, key: str, on: str | None, today: _date):
    """(week index, day name, session index, date) of the session a
    program-relative key names. A spliced program can carry one week number
    at two indices: `on` (a date) decides, else the first not behind today."""
    from src.workout_matcher import session_calendar_date
    hits = []
    for wi, w in enumerate(weeks):
        for day, sessions in (w.get('schedule') or {}).items():
            for i in range(len(sessions or [])):
                if key in (f"{_pick(w, 'week_number', 'weekNumber')}-{day}-{i}",
                           f"{_pick(w, 'week_number', 'weekNumber')}-{day}" if len(sessions) == 1 else None):
                    hits.append((wi, day, i, session_calendar_date(str(start), wi, day)))
    if on:
        hits = [h for h in hits if h[3] == on[:10]]
    ahead = [h for h in hits if h[3] >= str(today)]
    return (ahead or hits[-1:] or [None])[0]


def _briefing_history(user_id: str, weeks: list, start: _date, before: str) -> list[dict]:
    """Every planned session before a day with its log: this program's, then
    the logged sessions of earlier programs through the version each was
    written against (`program_history.session_lookup`), bounded."""
    from src.workout_matcher import session_calendar_date
    logs = _health.get_session_logs(user_id) or {}
    try:
        matched_uids, matched_keys = _today_match_sets(_health.get_matches(user_id))
    except Exception as e:  # noqa: BLE001
        app.logger.warning('briefing: matches failed: %s', e)
        matched_uids, matched_keys = set(), set()
    vid = _active_version_or_none(user_id)
    out, mine = [], set()
    for wi, w in enumerate(weeks):
        for day, sessions in (w.get('schedule') or {}).items():
            on = session_calendar_date(str(start), wi, day)
            if not on or on >= before:
                continue
            for i, s in enumerate(sessions or []):
                key = f"{_pick(w, 'week_number', 'weekNumber')}-{day}-{i}"
                uid = _program_history_uid(vid, wi, day, i)
                mine.add(uid)
                log = logs.get(key) or (logs.get(key.rsplit('-', 1)[0]) if len(sessions) == 1 else None)
                out.append({'date': on, 'key': key, 'uid': uid, 'session': s, 'log': log, 'current': True,
                            'matched': (uid in matched_uids) if uid else (key in matched_keys)})
    try:
        from src import program_history
        floor = (_date.fromisoformat(before) - _timedelta(days=_BRIEFING_DAYS)).isoformat()
        by_uid = {u: l for u, l in (_health.get_session_logs_by_uid(user_id) or {}).items()
                  if u not in mine and str(l.get('completedAt') or '')[:10] >= floor}
        newest = sorted(by_uid, key=lambda u: str(by_uid[u].get('completedAt')), reverse=True)[:_BRIEFING_SESSIONS]
        for row in program_history.session_lookup(user_id, newest):
            if str(row['date']) < before:
                out.append({'date': str(row['date']), 'key': None, 'uid': row['session_uid'],
                            'session': row['session'], 'log': by_uid.get(row['session_uid']),
                            'current': False, 'matched': False})
    except Exception as e:  # noqa: BLE001 — no history (local dev without a database) is this program alone
        app.logger.warning('briefing: earlier programs not read: %s', e)
    return out


@app.get('/api/sessions/briefing')
@require_auth
def session_briefing():
    """Before a session: today's numbers beside the earlier times the same
    session was done, where it stands in its cycle and one suggestion — as the
    session's package says (its briefing.yaml, else the default entries;
    src/briefing_spec.py), built by src/briefing.py. `?key=` is the
    program-relative key ('3-Monday-0'), `date=` the day when a week number
    repeats. 404 when the key names no session of the athlete's program."""
    from src import briefing as _briefing, briefing_spec as _briefing_spec, training_contract as _tc
    from src.db import get_user_program
    key = (request.args.get('key') or '').strip()
    program = get_user_program(g.user_id)
    program = _normalize_program_keys(program) if isinstance(program, dict) else {}
    weeks = (program.get('currentProgram') or {}).get('weeks') or []
    try:
        start = _date.fromisoformat(str(program.get('programStartDate'))[:10])
    except (ValueError, TypeError):
        start = None
    tz = None
    try:
        tz = (_db.get_user_profile(g.user_id) or {}).get('timezone')
    except Exception:  # noqa: BLE001
        pass
    hit = _briefing_target(weeks, start, key, request.args.get('date'), _today_for(tz)) if key and start else None
    if not hit:
        return jsonify({'detail': f'{key!r} is no session of the current program'}), 404
    wi, day, i, on = hit
    week = weeks[wi]
    session = week['schedule'][day][i]
    package = _watch_spec.session_package(session)

    history = _briefing_history(g.user_id, weeks, start, on)
    lane_track = str(session.get('lane_key') or '').partition('/')[2] or None
    by_id = _tc.modules_for(package, [m.get('id') for m in session.get('modules') or []],
                            lane_track or week.get('track_id'))
    modules = {mid: {'name': m.get('name'), 'progression': m.get('progression')} for mid, m in by_id.items()}

    standards = {}
    wanted = {(ea['standard'].get('id') if isinstance(ea['standard'], dict) else ea['standard'])
              for ea in session.get('exercises') or [] if ea.get('standard')}
    if wanted:
        try:
            sex, std_tz = _standards_context(g.user_id)
            results = _standards_mod.summarise(
                _bd.load_benchmarks(), _health.get_performance_logs(g.user_id), sex, std_tz)['standards']
            known = _bd.by_id()
            standards = {sid: _standards_mod.watch_standard(known[sid], results.get(sid), sex)
                         for sid in wanted if sid in known}
        except Exception as e:  # noqa: BLE001
            app.logger.warning('briefing: standards failed: %s', e)

    vid = _active_version_or_none(g.user_id)
    return jsonify(_briefing.build(
        session, date=on, key=f"{_pick(week, 'week_number', 'weekNumber')}-{day}-{i}",
        uid=_program_history_uid(vid, wi, day, i), spec=_briefing_spec.spec_for(package),
        history=history, modules=modules, standards=standards,
        # A composition's session says its own track's phase; the week's is the lead track's.
        week={'index': wi, 'of': len(weeks), 'number': _pick(week, 'week_number', 'weekNumber'),
              'phaseName': session.get('phase_name') or _pick(week, 'phase_name', 'phaseName')}))


@app.put('/api/health/sessions/<path:session_key>')
@require_auth
def health_upsert_session(session_key: str):
    """Write a session log under its program-relative key.

    `standardResults` — {standardId: {decision: save|dismiss, value?|text?}}
    — carries a watch's answer to "save this result?" for a test it ran; it
    is honoured only for standards that session tests, so a device token
    (auth.DEVICE_ROUTES) reaches no further than the session it logged.
    """
    log = _normalise_fatigue(request.get_json(silent=True) or {})
    log['sessionKey'] = session_key
    return _save_session_log(log, {'saved': session_key})


def _save_session_log(log: dict, answer: dict):
    """Store a log, then read it for the standards it bears on.

    503 when the write fails (it answered "saved" over a lost write for as
    long as the store swallowed errors). A test slot's logged outcome comes
    back as `standards.pending` — a suggestion, never yet a result — and
    whatever went wrong reading it as `standards.error`; the log is kept
    either way (src/standard_results.py).
    """
    from src import standard_results
    row = _health.upsert_session_log(g.user_id, log)
    if row is None:
        return jsonify({'detail': 'could not save the session log'}), 503
    standards = standard_results.after_session_log(g.user_id, log, row, session_uid=row.get('session_uid'))
    if standards is not None:
        answer['standards'] = standards
    if _replan_earned(g.user_id):
        # The weeks ahead were re-planned from this log: the client reads the program again.
        answer['programChanged'] = True
    return jsonify(answer)


@app.get('/api/health/bio/synced-dates')
@require_auth
def health_synced_dates():
    return jsonify(_health.get_synced_dates(g.user_id))


@app.put('/api/health/bio/<date>')
@require_auth
def health_upsert_bio(date: str):
    entry = request.get_json(silent=True) or {}
    entry['date'] = date
    _health.upsert_daily_bio(g.user_id, entry)
    return jsonify({'saved': date})


@app.post('/api/health/wellness')
@require_auth
def health_post_wellness():
    """One day's wellness reading from the Connect IQ watch (src/wellness.py).

    422 with the error list for a reading that fails validation — the watch
    drops it, since resending cannot fix it. 503 when the write fails, so the
    watch keeps the reading and retries. Repeats of a day merge
    (src/wellness_store.py), so a retry after a lost response is harmless. A
    Garmin toggle that is off answers 200 with `stored: false`: the athlete
    chose that, and a retry would not change it.
    """
    from src import wellness, wellness_store
    row, errors = wellness.validate(request.get_json(silent=True))
    if errors:
        return jsonify({'detail': 'invalid wellness reading', 'errors': errors}), 422
    if not integration_allows(g.user_id, 'garmin'):
        return jsonify({'stored': False, 'skipped': 'garmin integration disabled', 'date': row['date']})
    try:
        wellness_store.upsert(g.user_id, row)
    except Exception as e:
        app.logger.warning('wellness write failed: %s', e)
        return jsonify({'detail': 'wellness write failed'}), 503
    return jsonify({'stored': True, 'date': row['date']})


@app.get('/api/health/wellness/latest')
@require_auth
def health_wellness_latest():
    """The newest watch reading and the watch's model name, for the Devices
    card and the readiness footnote. `latest` is null before the first one."""
    from src import device_store, wellness_store
    latest = wellness_store.latest(g.user_id)
    if latest:
        latest['model'] = device_store.model_name(latest.get('part_number'))
    return jsonify({'latest': latest})


@app.post('/api/health/matches')
@require_auth
def health_upsert_match():
    match = request.get_json(silent=True) or {}
    workout_id = match.get('importedWorkoutId')
    _health.upsert_match(g.user_id, match)
    # Deciding a workout — either way — answers any outstanding suggestion.
    if workout_id:
        _health.delete_match_suggestion(g.user_id, workout_id)
    return jsonify({'saved': workout_id})


@app.get('/api/health/matches/suggestions')
@require_auth
def health_match_suggestions():
    """Workouts the server matched too weakly to confirm on its own.

    Populated by the automatic import paths (Garmin webhook, iOS Apple Health),
    which run server-side where there is no browser to ask. The web app merges
    these into its existing pending-match flow so the athlete confirms or
    rejects them the same way as an upload made in the browser.
    """
    return jsonify(_health.get_match_suggestions(g.user_id))


@app.delete('/api/health/matches/suggestions/<path:workout_id>')
@require_auth
def health_dismiss_suggestion(workout_id: str):
    _health.delete_match_suggestion(g.user_id, workout_id)
    return jsonify({'dismissed': workout_id})


def _keep_days_behind(user_id: str, existing: dict | None, envelope: dict) -> dict:
    """A regenerate of the same block (same start date) keeps the days behind
    the athlete: every date before today as it was planned, and today too once
    it is trained (a matched workout or a completed log). The clients splice
    "from tomorrow" themselves; the whole-program regenerate saved here did
    not, and rewrote a session trained that morning (2026-10-19). With the past
    kept, record_version sees the block continue and carries its matches."""
    return _keep_days_behind_counted(user_id, existing, envelope)[0]


def _keep_days_behind_counted(user_id: str, existing: dict | None, envelope: dict) -> tuple[dict, int]:
    """`_keep_days_behind`, and how many elapsed days it put back."""
    from src import program_history as ph
    try:
        start = ph.start_date_of(envelope)
        if not existing or not start or ph.start_date_of(existing) != start:
            return envelope, 0
        today = _today_for(_standards_context(user_id)[1])
        cutoff = today + _timedelta(days=1) if ph.trained_on(user_id, today) else today
        if _date.fromisoformat(start) >= cutoff:
            return envelope, 0
        restored, changed = ph.restore_elapsed(user_id, envelope, cutoff)
        if changed:
            app.logger.info('program save: kept %d elapsed day(s) of %s', len(changed), user_id)
        return restored, len(changed)
    except Exception as err:  # noqa: BLE001 — keeping the past must never fail the save
        app.logger.warning('program save: could not keep the elapsed days: %s', err)
        return envelope, 0


def _fill_sex(constraints: dict) -> None:
    """The athlete's sex from the profile, when the request does not say:
    it picks a written fixed load's women's weight (src/level_scaling.rx_kg).
    Nothing is added when the profile does not say either."""
    if constraints.get('sex') in ('male', 'female'):
        return
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return
    try:
        from src.db import get_user_profile
        sex = ((get_user_profile(user_id) or {}).get('sex') or '').lower()
    except Exception:  # noqa: BLE001 — no profile: the written (men's) loads
        return
    if sex in ('male', 'female'):
        constraints['sex'] = sex


def _standards_context(user_id: str) -> tuple[str, str | None]:
    """(sex, timezone) from the profile: which tables, and the athlete's day."""
    from src.db import get_user_profile
    try:
        profile = get_user_profile(user_id) or {}
    except Exception:  # noqa: BLE001 — the male tables and UTC, as before the profile could say
        profile = {}
    sex = (profile.get('sex') or 'male').lower()
    return (sex if sex in ('male', 'female') else 'male'), profile.get('timezone') or None


def _user_today(user_id: str) -> _date:
    """The athlete's own day (the profile's timezone; UTC without one)."""
    return _today_for(_standards_context(user_id)[1])


def _today_for(tz: str | None) -> _date:
    from zoneinfo import ZoneInfo
    try:
        return _datetime.now(ZoneInfo(tz)).date() if tz else _datetime.now(_timezone.utc).date()
    except Exception:  # noqa: BLE001 — an unknown zone reads as UTC
        return _datetime.now(_timezone.utc).date()


@app.get('/api/standards/results')
@require_auth
def standards_results():
    """The athlete's results on the standards: per standard the current and the
    best result with their level and text, and every entry with its day,
    source, note and the block it fell in (`src/standards.py`). Levels are
    worked out here so no client computes one."""
    from src import program_history
    from src import standards as _standards
    from src.analytics import benchmarks_data as _bd
    sex, tz = _standards_context(g.user_id)
    try:
        activations = program_history.list_activations(g.user_id)
    except Exception:  # noqa: BLE001 — results without blocks rather than none
        activations = []
    names = {p['id']: p.get('name', p['id']) for p in loader.load_philosophies()}
    doc = _standards.summarise(
        _bd.load_benchmarks(), _health.get_performance_logs(g.user_id), sex, tz,
        _standards.blocks_from_activations(activations, names))
    # The current program's own standards, for Profile's "This program".
    own = _current_program_standards(g.user_id)
    doc['programStandards'] = [{'id': sid, 'why': why} for sid, why in own.items()]
    return jsonify(doc)


def _current_program_standards(user_id: str) -> dict:
    """{standard id: [why…]} for the athlete's current program
    (standard_results.current_program_standards), {} without one."""
    from src import standard_results
    try:
        return standard_results.current_program_standards(user_id)
    except Exception as exc:  # noqa: BLE001 — sections without a program rather than none
        app.logger.warning('standards: program standards failed: %s', exc)
        return {}


def _result_day(body: dict, tz: str | None) -> str:
    """The athlete's day for a result: `loggedOn` as sent, else today where
    they are. A day after tomorrow is a typo, not a result. Raises InputError."""
    from src.standards import InputError
    today = _today_for(tz)
    raw = body.get('loggedOn')
    if raw in (None, ''):
        return today.isoformat()
    try:
        day = _date.fromisoformat(str(raw))
    except ValueError:
        raise InputError('loggedOn must be a date (YYYY-MM-DD)') from None
    if day > today + _timedelta(days=1):
        raise InputError('a result cannot be dated in the future')
    return day.isoformat()


@app.post('/api/standards/results')
@app.post('/api/health/performance')
@require_auth
def health_add_performance():
    """One result on a standard (or a bodyweight): `text` as typed ("4:58"), a
    `value` in the standard's unit, or for a ×BW standard the `kg` and `reps`
    lifted; `loggedOn` the athlete's day (today by default) and an optional
    `note`. 422 when it cannot be a result, 503 when the write fails — a client
    never believes a result was kept that was not. `/api/health/performance`
    is the old name, kept for installed builds."""
    from src import standards as _standards
    from src.analytics import benchmarks_data as _bd
    body = request.get_json(silent=True) or {}
    benchmark_id = body.get('benchmarkId') or ''
    if not benchmark_id or all(body.get(k) is None for k in ('value', 'text', 'kg')):
        return jsonify({'detail': 'benchmarkId and value required'}), 400
    if benchmark_id not in _bd.known_ids():
        return jsonify({'detail': f'unknown standard {benchmark_id!r}'}), 422
    _sex, tz = _standards_context(g.user_id)
    logged_at = body.get('loggedAt') or _datetime.now(_timezone.utc).isoformat()
    try:
        _datetime.fromisoformat(str(logged_at).replace('Z', '+00:00'))
    except ValueError:
        return jsonify({'detail': 'loggedAt must be an ISO date or time'}), 422
    note = (str(body.get('note') or '').strip() or None)
    try:
        day = _result_day(body, tz)
        logs = _health.get_performance_logs(g.user_id) if body.get('kg') is not None else {}
        value, inp = _standards.resolve_input(_bd.by_id().get(benchmark_id), body, logs, day, tz)
    except _standards.InputError as exc:
        return jsonify({'detail': str(exc)}), 422
    try:
        entry_id = _health.add_performance_entry(g.user_id, benchmark_id, value, logged_at, day,
                                                 note=note, input_=inp or None)
    except Exception as exc:  # noqa: BLE001 — the client is told, and retries
        app.logger.warning('standards: result write failed for %s: %s', benchmark_id, exc)
        return jsonify({'detail': 'could not save the result'}), 503
    return jsonify({'saved': benchmark_id, 'id': entry_id, 'value': value,
                    'valueText': _bd.format_value(_bd.by_id().get(benchmark_id), value), 'loggedOn': day})


@app.patch('/api/standards/results/<int:entry_id>')
@require_auth
def standards_update_result(entry_id: int):
    """Correct one result: its value (as typed, or kg × reps), its day or its
    note. A ×BW result logged as a load is re-read against the bodyweight of
    its new day. 404 when it is not the athlete's."""
    from src import standards as _standards
    from src import standards_store as _store
    from src.analytics import benchmarks_data as _bd
    body = request.get_json(silent=True) or {}
    try:
        current = _store.get_result(g.user_id, entry_id)
    except Exception as exc:  # noqa: BLE001
        app.logger.warning('standards: read %s failed: %s', entry_id, exc)
        return jsonify({'detail': 'could not read the result'}), 503
    if current is None:
        return jsonify({'detail': 'no such result'}), 404
    _sex, tz = _standards_context(g.user_id)
    fields: dict = {}
    try:
        day = _result_day(body, tz) if 'loggedOn' in body else _standards.day_of(current, tz)
        if 'loggedOn' in body:
            fields['logged_on'] = day
        b = _bd.by_id().get(current['benchmarkId'])
        sent = {k: body[k] for k in ('value', 'text', 'kg', 'reps', 'bodyweightKg') if body.get(k) is not None}
        prior = current.get('input') or {}
        if not sent and 'loggedOn' in body and prior.get('kg') is not None:
            # A load re-read against the new day's bodyweight — unless the
            # athlete gave the bodyweight with it, which stays theirs.
            sent = {'kg': prior['kg'], 'reps': prior.get('reps', 1)}
            if prior.get('bodyweightGiven'):
                sent['bodyweightKg'] = prior.get('bodyweightKg')
        if sent:
            logs = _health.get_performance_logs(g.user_id) if sent.get('kg') is not None else {}
            fields['value'], inp = _standards.resolve_input(b, sent, logs, day, tz)
            fields['input'] = inp or None
    except _standards.InputError as exc:
        return jsonify({'detail': str(exc)}), 422
    if 'note' in body:
        fields['note'] = str(body.get('note') or '').strip() or None
    try:
        if not _store.update_result(g.user_id, entry_id, fields):
            return jsonify({'detail': 'no such result'}), 404
    except Exception as exc:  # noqa: BLE001
        app.logger.warning('standards: update %s failed: %s', entry_id, exc)
        return jsonify({'detail': 'could not save the change'}), 503
    return jsonify({'updated': entry_id})


@app.delete('/api/standards/results/<int:entry_id>')
@require_auth
def standards_delete_result(entry_id: int):
    """Delete one result. 404 when it is not the athlete's."""
    from src import standards_store as _store
    try:
        deleted = _store.delete_result(g.user_id, entry_id)
    except Exception as exc:  # noqa: BLE001
        app.logger.warning('standards: delete %s failed: %s', entry_id, exc)
        return jsonify({'detail': 'could not delete the result'}), 503
    if not deleted:
        return jsonify({'detail': 'no such result'}), 404
    return jsonify({'deleted': entry_id})


def _suggestions_doc(user_id: str, rows: list[dict]) -> list[dict]:
    """Suggestion rows in the server's words (standard_results.describe),
    each naming the session it came from."""
    from src import program_history, standard_results
    from src.analytics import benchmarks_data as _bd
    sex, tz = _standards_context(user_id)
    try:
        planned = program_history.planned_rows_for_uids(user_id, [r['sessionUid'] for r in rows if r['sessionUid']])
    except Exception:  # noqa: BLE001 — unnamed sessions rather than no suggestions
        planned = {}
    names = {uid: p.get('archetype_name') for uid, p in planned.items()}
    return standard_results.describe(rows, _bd.by_id(), _health.get_performance_logs(user_id), sex, tz, names)


@app.get('/api/standards/suggestions')
@require_auth
def standards_suggestions():
    """Results logged sessions suggest, waiting for the athlete: Profile ▸
    Standards' "To confirm" and Today. A pending suggestion is not a result
    and no reader of results sees it (src/standard_results.py)."""
    from src import standards_store as _store
    return jsonify({'suggestions': _suggestions_doc(g.user_id, _store.list_suggestions(g.user_id))})


@app.post('/api/standards/suggestions/<int:suggestion_id>/confirm')
@require_auth
def standards_confirm_suggestion(suggestion_id: int):
    """Make a suggestion a result. The body may correct it — `text`, `value`
    or for a ×BW standard `kg` (and `reps`) — read against the session's day.
    Idempotent; 404 when it is not the athlete's, 503 when the write fails."""
    from src import standards as _standards
    from src import standards_store as _store
    from src.analytics import benchmarks_data as _bd
    body = request.get_json(silent=True) or {}
    via = str(body.get('via') or 'web')[:20]
    value = inp = None
    try:
        current = _store.get_suggestion(g.user_id, suggestion_id)
    except Exception as exc:  # noqa: BLE001
        app.logger.warning('standards: read suggestion %s failed: %s', suggestion_id, exc)
        return jsonify({'detail': 'could not read the suggestion'}), 503
    if current is None:
        return jsonify({'detail': 'no such suggestion'}), 404
    sent = {k: body[k] for k in ('value', 'text', 'kg', 'reps') if body.get(k) is not None}
    if sent:
        _sex, tz = _standards_context(g.user_id)
        try:
            logs = _health.get_performance_logs(g.user_id) if sent.get('kg') is not None else {}
            value, inp = _standards.resolve_input(_bd.by_id().get(current['benchmarkId']), sent, logs,
                                                  current['loggedOn'] or _today_for(tz).isoformat(), tz)
        except _standards.InputError as exc:
            return jsonify({'detail': str(exc)}), 422
    try:
        done = _store.confirm_suggestion(g.user_id, suggestion_id, via=via, value=value, input_=inp or None)
    except Exception as exc:  # noqa: BLE001 — the client is told, and retries
        app.logger.warning('standards: confirm %s failed: %s', suggestion_id, exc)
        return jsonify({'detail': 'could not save the result'}), 503
    if done is None:
        return jsonify({'detail': 'no such suggestion'}), 404
    return jsonify({'suggestion': (_suggestions_doc(g.user_id, [done]) or [None])[0],
                    'resultId': done['performanceLogId']})


def _set_suggestion(suggestion_id: int, status: str, from_statuses: tuple):
    from src import standards_store as _store
    body = request.get_json(silent=True) or {}
    try:
        done = _store.set_suggestion_status(g.user_id, suggestion_id, status,
                                            via=str(body.get('via') or 'web')[:20], from_statuses=from_statuses)
    except Exception as exc:  # noqa: BLE001
        app.logger.warning('standards: %s %s failed: %s', status, suggestion_id, exc)
        return jsonify({'detail': 'could not save the change'}), 503
    if done is None:
        return jsonify({'detail': f'no {"/".join(from_statuses)} suggestion {suggestion_id}'}), 404
    return jsonify({'suggestion': (_suggestions_doc(g.user_id, [done]) or [None])[0]})


@app.post('/api/standards/suggestions/<int:suggestion_id>/dismiss')
@require_auth
def standards_dismiss_suggestion(suggestion_id: int):
    """"Not a test": the suggestion stays dismissed, even when the session is
    logged again. 404 unless it is pending."""
    return _set_suggestion(suggestion_id, 'dismissed', ('pending',))


@app.post('/api/standards/suggestions/<int:suggestion_id>/reopen')
@require_auth
def standards_reopen_suggestion(suggestion_id: int):
    """Undo a dismissal. 404 unless it is dismissed."""
    return _set_suggestion(suggestion_id, 'pending', ('dismissed',))


@app.delete('/api/health/performance/<benchmark_id>')
@require_auth
def health_delete_performance(benchmark_id: str):
    try:
        _health.delete_performance_log(g.user_id, benchmark_id)
    except Exception as exc:  # noqa: BLE001 — said, as every standards write is
        app.logger.warning('standards: delete series %s failed: %s', benchmark_id, exc)
        return jsonify({'detail': 'could not delete the results'}), 503
    return jsonify({'deleted': benchmark_id})


# ---------------------------------------------------------------------------
# Readiness computation
# ---------------------------------------------------------------------------

def _recent_bio(bio_list: list[dict], days: int) -> list[dict]:
    cutoff = _date.today() - _timedelta(days=days)
    return [b for b in bio_list if _date.fromisoformat(b['date']) > cutoff]


def _rolling_mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _score_rhr(bio_list: list[dict], flags: list[str]) -> int:
    logs = [b for b in _recent_bio(bio_list, 14) if b.get('resting_hr') is not None]
    if len(logs) < 3:
        flags.append('insufficient_data')
        return 17
    logs = sorted(logs, key=lambda b: b['date'])
    baseline = _rolling_mean([b['resting_hr'] for b in logs[:-1]])
    today_val = logs[-1]['resting_hr']
    delta = today_val - baseline
    last5 = logs[-5:]
    if sum(1 for b in last5 if b['resting_hr'] - baseline > 5) >= 3:
        flags.append('elevated_rhr_3d')
    if delta <= 0: return 35
    if delta <= 3: return round(35 - (delta / 3) * 9)
    if delta <= 7: return round(26 - ((delta - 3) / 4) * 13)
    return max(0, round(13 - (delta - 7) * 2))


def _score_hrv(bio_list: list[dict], flags: list[str]) -> int:
    logs = [b for b in _recent_bio(bio_list, 14) if b.get('hrv') is not None]
    if len(logs) < 3:
        if 'insufficient_data' not in flags:
            flags.append('insufficient_data')
        return 17
    logs = sorted(logs, key=lambda b: b['date'])
    baseline = _rolling_mean([b['hrv'] for b in logs[:-1]])
    today_val = logs[-1]['hrv']
    pct = ((today_val - baseline) / baseline * 100) if baseline > 0 else 0
    last5 = logs[-5:]
    if sum(1 for b in last5 if b['hrv'] < baseline * 0.85) >= 3:
        flags.append('suppressed_hrv_3d')
    if pct >= 5:  return 35
    if pct >= -5: return 30
    if pct >= -10: return 21
    if pct >= -20: return 13
    return 4


def _score_sleep(bio_list: list[dict], flags: list[str]) -> int:
    logs = [b for b in _recent_bio(bio_list, 7) if b.get('sleep_duration_min') is not None]
    if not logs:
        return 8
    logs = sorted(logs, key=lambda b: b['date'])
    hours = logs[-1]['sleep_duration_min'] / 60
    if sum(1 for b in logs[-3:] if b['sleep_duration_min'] / 60 < 6) >= 3:
        flags.append('poor_sleep_3d')
    if hours < 5:
        flags.append('insufficient_sleep')
        return 0
    if hours < 6: return 5
    if hours < 7: return 10
    if hours <= 9: return 15
    return 12


def _score_fatigue(session_dict: dict, flags: list[str]) -> int:
    logs = sorted(
        [v for v in session_dict.values()
         if v.get('completedAt') and v.get('fatigueRating') is not None],
        key=lambda l: l['completedAt'],
    )[-3:]
    if not logs:
        return 8
    avg = _rolling_mean([l['fatigueRating'] for l in logs])
    if avg > 4.5:
        flags.append('high_accumulated_fatigue')
        return 1
    if avg > 3.5: return 4
    if avg > 2.5: return 8
    if avg > 1.5: return 12
    return 15


def _bio_for_scoring(user_id: str, days: int) -> tuple[list[dict], dict]:
    """The bio list every readiness score reads, and where its components
    came from: daily_bio merged with the watch's daily_wellness, resting HR
    from one series only (src/wellness.merge_for_scoring). The four scoring
    sites used to read daily_bio each on their own."""
    from src import wellness, wellness_store
    return wellness.merge_for_scoring(_health.get_recent_bio_logs(user_id, days=days),
                                      wellness_store.recent(user_id, days=days))


_WATCH_READING_MAX_AGE_H = 36


def _as_utc(value) -> _datetime | None:
    """A reading time as an aware datetime: the store returns ISO strings,
    the watch posts epoch seconds, tests pass datetimes."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return _datetime.fromtimestamp(value, _timezone.utc)
    if isinstance(value, str):
        value = _datetime.fromisoformat(value.replace('Z', '+00:00'))
    return value if value.tzinfo else value.replace(tzinfo=_timezone.utc)


def _watch_recovery(bio_list: list[dict], now: _datetime | None = None) -> dict | None:
    """The watch's newest Body Battery peak and the recovery hours still left,
    from a reading taken in the last 36 hours — older says nothing about this
    morning. Freshness is the reading's age, not its date: the server's UTC
    date runs a day ahead of the athlete's every evening west of Greenwich.
    Rows without a reading time fall back to their date (today or yesterday,
    UTC). Recovery time counts down from the post it came from."""
    now = now or _datetime.now(_timezone.utc)
    cutoff = (now.date() - _timedelta(days=1)).isoformat()

    def fresh(b: dict) -> bool:
        read = _as_utc(b.get('wellness_read_at'))
        if read is not None:
            return (now - read).total_seconds() <= _WATCH_READING_MAX_AGE_H * 3600
        return str(b['date']) >= cutoff

    rows = [b for b in bio_list
            if (b.get('body_battery_max') is not None or b.get('recovery_time_h') is not None) and fresh(b)]
    if not rows:
        return None
    row = max(rows, key=lambda b: str(b['date']))
    left = row.get('recovery_time_h')
    read_at = _as_utc(row.get('recovery_read_at'))
    if left is not None and read_at is not None:
        left = max(0.0, left - (now - read_at).total_seconds() / 3600)
    return {'body_battery': row.get('body_battery_max'), 'recovery_left_h': left}


def _score_watch_recovery(watch: dict) -> int:
    """HRV's 35 points from the watch, when there is no HRV: the morning's Body
    Battery peak (20 points, full at 80, none at 20) and the recovery time
    left (15 points, full at none, none at 72 h or more). With one of the two,
    it carries all 35."""
    bb, left = watch.get('body_battery'), watch.get('recovery_left_h')
    bb_part = None if bb is None else min(1.0, max(0.0, (bb - 20) / 60))
    rec_part = None if left is None else 1 - min(left, 72) / 72
    if bb_part is not None and rec_part is not None:
        return round(20 * bb_part + 15 * rec_part)
    return round(35 * (bb_part if bb_part is not None else rec_part))


def _compute_readiness(bio_list: list[dict], session_dict: dict, user_id: str | None = None,
                       sources: dict | None = None) -> dict:
    flags: list[str] = []
    rhr     = _score_rhr(bio_list, flags)
    watch   = _watch_recovery(bio_list)
    has_hrv = sum(1 for b in _recent_bio(bio_list, 14) if b.get('hrv') is not None) >= 3
    if not has_hrv and watch:
        # No HRV (Garmin does not pass it to Apple Health): the watch's
        # recovery signals carry its weight instead of a neutral 17.
        hrv = _score_watch_recovery(watch)
    else:
        hrv = _score_hrv(bio_list, flags)
    sleep   = _score_sleep(bio_list, flags)      # capped at 10 (was 15)
    fatigue = _score_fatigue(session_dict, flags)  # capped at 10 (was 15)
    tsb     = _score_tsb(user_id, flags) if user_id else 5
    # Rebalance sleep and fatigue to cap at 10 each (original scoring goes to 15/15;
    # clamp here so total remains 100: rhr(35) + hrv(35) + sleep(10) + fatigue(10) + tsb(10)
    sleep   = min(sleep, 10)
    fatigue = min(fatigue, 10)
    score = min(100, max(0, rhr + hrv + sleep + fatigue + tsb))
    # Recovery the watch still counts is a ceiling, as it is for Garmin's own
    # readiness: a steady resting HR used to score 67 with 68 h of recovery left.
    if watch and watch.get('recovery_left_h') is not None:
        ceiling = max(10, round(100 - watch['recovery_left_h']))
        if score > ceiling:
            score = ceiling
            flags.append('recovery_pending')
    status = 'green' if score >= 70 else 'yellow' if score >= 45 else 'red'
    out = {
        'score':      score,
        'status':     status,
        'flags':      flags,
        'components': {'rhr': rhr, 'hrv': hrv, 'sleep': sleep, 'fatigue': fatigue, 'tsb': tsb},
        # The score's parts in words with their maxima, for the readiness
        # detail on either client; the maxima live in the scoring above only.
        'parts': [
            {'id': 'rhr', 'label': 'Resting heart rate', 'points': rhr, 'max': 35},
            {'id': 'hrv', 'label': ('Body Battery and recovery' if not has_hrv and watch
                                    else 'Heart-rate variability'), 'points': hrv, 'max': 35},
            {'id': 'sleep', 'label': 'Sleep', 'points': sleep, 'max': 10},
            {'id': 'fatigue', 'label': 'Session fatigue', 'points': fatigue, 'max': 10},
            {'id': 'tsb', 'label': 'Training load', 'points': tsb, 'max': 10},
        ],
    }
    if 'recovery_pending' in flags:
        out['cappedAt'] = score
    if watch:
        out['watch'] = {'bodyBattery': watch['body_battery'],
                        'recoveryLeftH': None if watch['recovery_left_h'] is None
                        else round(watch['recovery_left_h'], 1)}
    if sources is not None:
        out['sources'] = dict(sources)  # where rhr / hrv / sleep came from
        if watch:
            out['sources']['recovery'] = 'garmin_watch'
    return out


@app.get('/api/health/readiness')
@require_auth
def health_readiness():
    bio_list, sources = _bio_for_scoring(g.user_id, days=14)
    session_dict = _health.get_session_logs(g.user_id)
    return jsonify(_compute_readiness(bio_list, session_dict, user_id=g.user_id, sources=sources))


# ---------------------------------------------------------------------------
# Training Load helpers (shared by /load/weekly and /load/pmc)
# ---------------------------------------------------------------------------

_BANISTER_WEIGHTS = [1.0, 1.5, 2.0, 3.0, 4.5]
_DEFAULT_ZONE_BOUNDARIES = [0.60, 0.70, 0.80, 0.90]


def _get_user_max_hr(user_id: str) -> int:
    """hrConfig override → 220 − age → the shared default.

    Used to ignore date of birth and fall back to 190, so the server's zones
    and TRIMP disagreed with the browser's for anyone who had set a DOB but no
    override. The resolution now lives with the analytics engine so every
    zone number on every platform starts from the same max HR.
    """
    from datetime import date as _d
    from src.analytics.context import AnalyticsInputs, Context
    from src.analytics.primitives import max_hr_for
    try:
        from src.db import get_user_profile
        profile = get_user_profile(user_id) or {}
    except Exception:
        profile = {}
    ctx = Context(AnalyticsInputs({}, _d.today(), _d.today(), profile=profile),
                  frameworks={}, modalities={})
    return int(round(max_hr_for(ctx)))


def _calc_workout_trimp(workout: dict, max_hr: int = 190) -> float:
    """Banister zone-minute TRIMP for one workout.

    Delegates to src/analytics/zones.py so this, the intensity split and the
    browser all bucket a sample from the same edges in data/commons/hr_zones.json
    — this function used to carry its own Friel 60/70/80/90 copy.
    """
    from src.analytics import zones as _zones
    return _zones.trimp(workout, float(max_hr))


def _workouts_for_load(user_id: str, max_hr: int, since=None, backfill: int = 40) -> list[dict]:
    """The library as summaries, each carrying its cached zone metrics.

    TRIMP, the PMC and the weekly load used to read every workout with its
    GPS track and HR series — ~40 MB of JSON for a year of watch activities,
    several hundred MB once parsed — and the readiness score did it on every
    Home open, which is what OOM-killed the 256 MB worker. Now the series are
    read only for rows whose cache is missing or stale (a new zone-edge
    version, a changed max HR), `backfill` of them per call, newest first,
    and written back so the next call reads none. A row still waiting for its
    turn is scored from its HR summary meanwhile, as summaries always were.
    `since` drops rows the caller's window cannot use before any of that.
    """
    from datetime import date as _date
    from src.analytics import zones as _zones

    summaries = _health.get_workouts(user_id, summary_only=True)
    if since is not None:
        kept = []
        for w in summaries:
            try:
                if _date.fromisoformat(str(w.get('date'))[:10]) >= since:
                    kept.append(w)
            except ValueError:
                continue
        summaries = kept
    stale = [w for w in summaries if _zones.cached_metrics(w, max_hr) is None]
    # A row with no HR summary has no series either: its metrics come from
    # the summary alone, with nothing to read.
    with_hr = [w for w in stale if (w.get('heartRate') or {}).get('avg')]
    todo = {w['id'] for w in with_hr[:backfill]}          # summaries are newest first
    by_id = {w['id']: w for w in summaries}
    for row in _health.get_workouts_with_hr(user_id, sorted(todo)):
        metrics = _zones.compute_metrics(row, max_hr)
        by_id[row['id']]['metrics'] = metrics
        _health.save_workout_metrics(user_id, row['id'], metrics)
    for w in stale:
        if w['id'] in todo or (w.get('heartRate') or {}).get('avg'):
            continue
        metrics = _zones.compute_metrics(w, max_hr)
        w['metrics'] = metrics
        _health.save_workout_metrics(user_id, w['id'], metrics)
    return summaries


def _matched_ids_in_window(matches: list, summaries: list, start, end) -> list[str]:
    """Ids of the non-rejected matched workouts dated start <= date < end —
    the window analytics/context.py applies — so only those rows are read
    with their series."""
    from datetime import date as _date
    dates = {}
    for w in summaries:
        try:
            dates[w['id']] = _date.fromisoformat(str(w.get('date'))[:10])
        except (KeyError, TypeError, ValueError):
            continue
    out = []
    for m in matches:
        if m.get('matchConfidence') == 'rejected':
            continue
        d = dates.get(m.get('importedWorkoutId'))
        if d is not None and start <= d < end:
            out.append(m['importedWorkoutId'])
    return out


def _compute_pmc(workouts: list, max_hr: int, days: int = 90) -> list[dict]:
    """Compute CTL/ATL/TSB Performance Management Chart data."""
    import math as _math
    from datetime import date as _date, timedelta as _td

    k_atl = 1 - _math.exp(-1 / 7)
    k_ctl = 1 - _math.exp(-1 / 42)

    # Build daily TRIMP totals
    daily_trimp: dict[str, float] = {}
    for w in workouts:
        d = str(w.get('date', ''))[:10]
        if d:
            daily_trimp[d] = daily_trimp.get(d, 0.0) + _calc_workout_trimp(w, max_hr)

    today = _date.today()
    start = today - _td(days=days - 1)

    ctl = 0.0
    atl = 0.0
    result = []
    for i in range(days):
        d = start + _td(days=i)
        d_str = d.isoformat()
        tsb = round(ctl - atl, 1)  # form entering today = yesterday's CTL - ATL
        trimp = daily_trimp.get(d_str, 0.0)
        atl = atl + (trimp - atl) * k_atl
        ctl = ctl + (trimp - ctl) * k_ctl
        result.append({
            'date':  d_str,
            'ctl':   round(ctl, 1),
            'atl':   round(atl, 1),
            'tsb':   tsb,
            'trimp': round(trimp, 1),
        })
    return result


# ---------------------------------------------------------------------------
# Training Load endpoints
# ---------------------------------------------------------------------------

@app.get('/api/health/load/weekly')
@require_auth
def health_load_weekly():
    from collections import defaultdict
    from datetime import date as _date, timedelta as _td

    max_hr = _get_user_max_hr(g.user_id)
    cutoff = _date.today() - _td(weeks=12)
    workouts = _workouts_for_load(g.user_id, max_hr, since=cutoff)

    weeks: dict = defaultdict(lambda: {'trimp': 0.0, 'sessions': 0})
    for w in workouts:
        try:
            wo_date = _date.fromisoformat(str(w['date'])[:10])
        except Exception:
            continue
        if wo_date < cutoff:
            continue
        iso_cal = wo_date.isocalendar()
        week_key = f'{iso_cal[0]}-W{iso_cal[1]:02d}'
        weeks[week_key]['trimp'] += _calc_workout_trimp(w, max_hr)
        weeks[week_key]['sessions'] += 1

    result = [
        {'week': k, 'trimp': round(v['trimp']), 'sessions': v['sessions']}
        for k, v in sorted(weeks.items())
    ]
    return jsonify(result)


@app.get('/api/health/load/summary')
@require_auth
def health_load_summary():
    """Analytics ▸ Load's totals, modality and activity mix, consistency and
    zone minutes for one period (src/analytics/load_summary.py) — what both
    clients used to sum on the device. `period` is 7d|30d|3m|1y|all;
    `today` is the client's local date (the server's is UTC)."""
    from datetime import date as _date, timedelta as _td
    from src.analytics.load_summary import PERIOD_DAYS, summarize

    period = request.args.get('period', '30d')
    if period not in PERIOD_DAYS:
        return jsonify({'detail': f'period must be one of {sorted(PERIOD_DAYS)}'}), 422
    try:
        today = _date.fromisoformat(request.args['today']) if request.args.get('today') else _date.today()
    except ValueError:
        return jsonify({'detail': 'today must be YYYY-MM-DD'}), 422
    days = PERIOD_DAYS[period]
    # Twice the period for the prior comparison; twelve weeks for consistency.
    lookback = max((days or 0) * 2, 7 * 12 + 7)
    since = None if days is None else today - _td(days=lookback)
    max_hr = _get_user_max_hr(g.user_id)
    workouts = _workouts_for_load(g.user_id, max_hr, since=since)
    return jsonify(summarize(workouts, max_hr, period, today))


@app.get('/api/health/load/pmc')
@require_auth
def health_load_pmc():
    from datetime import date as _date, timedelta as _td
    max_hr = _get_user_max_hr(g.user_id)
    workouts = _workouts_for_load(g.user_id, max_hr, since=_date.today() - _td(days=89))
    return jsonify(_compute_pmc(workouts, max_hr, days=90))


# ---------------------------------------------------------------------------
# TSB component for readiness score
# ---------------------------------------------------------------------------

def _score_tsb(user_id: str, flags: list[str]) -> int:
    """Score Training Stress Balance (form) as a readiness component (0–10 pts)."""
    try:
        from datetime import date as _date, timedelta as _td
        max_hr = _get_user_max_hr(user_id)
        # The 14-day PMC seeds from zero at its first day: nothing older counts.
        workouts = _workouts_for_load(user_id, max_hr, since=_date.today() - _td(days=13))
        pmc = _compute_pmc(workouts, max_hr, days=14)
        if not pmc:
            return 5
        latest = pmc[-1]
        tsb = latest['tsb']
        if tsb < -20:
            flags.append('overreached')
            return 0
        if tsb < -10: return 4
        if tsb < 0:   return 7
        if tsb <= 10: return 10
        return 8  # very positive TSB → fresh but possibly detrained
    except Exception:
        return 5


@app.errorhandler(Exception)
def handle_error(e):
    import traceback as _tb
    msg = _tb.format_exc()
    err_path = os.path.join(os.path.dirname(__file__), 'data', 'api_errors.txt')
    with open(err_path, 'a') as _f:
        _f.write(msg + '\n---\n')
    app.logger.exception(e)
    return jsonify({'detail': str(e)}), 500


# ---------------------------------------------------------------------------
# Progression endpoints
# ---------------------------------------------------------------------------

from src import progression_tracker as _pt
from src import db as _db


# ---------------------------------------------------------------------------
# Program-specific analytics
# ---------------------------------------------------------------------------
# One document: what the active program is for, and how the athlete is doing
# against it — per methodology, in that methodology's own currency. The engine
# is src/analytics; this only gathers inputs and caches the result.

def _program_analytics_inputs(user_id: str):
    """Everything the engine needs, or None when there is no usable program."""
    from datetime import date as _d
    from src.analytics.context import AnalyticsInputs, parse_iso_date
    from src.program_keys import normalize_program_keys

    stored = _db.get_user_program(user_id)
    if not isinstance(stored, dict):
        return None
    stored = normalize_program_keys(stored)
    program = stored.get('currentProgram') or ({'weeks': stored.get('weeks')} if stored.get('weeks') else None)
    if not program or not program.get('weeks'):
        return None
    start = parse_iso_date(stored.get('programStartDate') or program.get('program_start_date'))
    if start is None:
        return None

    from datetime import timedelta as _tdelta
    matches = _health.get_matches(user_id)
    # Only matched workouts inside the program's own span need their HR and
    # GPS series (context.py windows everything to it anyway); the rest of
    # the library is summary-only. Every match used to qualify, which read a
    # spring's worth of long-run GPS tracks for an autumn program.
    end = start + _tdelta(days=7 * len(program['weeks']))
    matched_ids = _matched_ids_in_window(matches, _health.get_workouts(user_id, summary_only=True), start, end)
    workouts = _health.get_workouts_by_ids(user_id, matched_ids)
    profile = _db.get_user_profile(user_id) or {}
    return AnalyticsInputs(
        program=program, start_date=start, today=_d.today(),
        session_logs=_health.get_session_logs(user_id), matches=matches, workouts=workouts,
        performance_logs=_health.get_performance_logs(user_id),
        bio_logs=_bio_for_scoring(user_id, days=42)[0], profile=profile,
        philosophy_weights=stored.get('sourceGoalWeights') or {},
    ), stored


def _watch_digest(bio_logs: list[dict]) -> dict | None:
    watch = _watch_recovery(bio_logs)
    if not watch:
        return None
    left = watch['recovery_left_h']
    return {'bb': watch['body_battery'], 'left_h': None if left is None else round(left)}


def _program_analytics_hash(inputs, stored: dict, revision) -> str:
    """Everything that can change the document. The old progression cache
    hashed session keys and exercise counts only, so adding sets to a logged
    exercise, importing a workout, a new PR, a changed max HR or simply a new
    day never invalidated it."""
    import hashlib as _h
    import json as _j
    parts = [
        _ANALYTICS_SHAPE, str(revision), inputs.today.isoformat(),
        # Each set's values, not only how many: the set logger edits a set's
        # kg, reps or seconds in place.
        _j.dumps({k: (v.get('completedAt'), sorted(
                      (ex, [((s or {}).get('completed'), (s or {}).get('repsActual'), (s or {}).get('weightKg'),
                             (s or {}).get('rpe'), (s or {}).get('durationSeconds'))
                            for s in ((d or {}).get('sets') or []) if isinstance(s, dict)],
                       (d or {}).get('rounds'), (d or {}).get('durationSec'), (d or {}).get('distanceKm'),
                       (d or {}).get('clean'), (d or {}).get('rpe'))
                      for ex, d in (v.get('exercises') or {}).items() if isinstance(d, dict)),
                      # The watch's exercise times: they decide which minutes count in zones.
                      v.get('exerciseTimeline'))
                  for k, v in inputs.session_logs.items()}, sort_keys=True, default=str),
        _j.dumps(sorted((m.get('importedWorkoutId'), m.get('sessionKey'), m.get('matchConfidence'))
                        for m in inputs.matches), default=str),
        # The matched workouts themselves: a richer copy that merges into a
        # matched row (a Garmin file after the watch's live upload) changes its
        # heart rate and length without changing any match.
        _j.dumps(sorted((w.get('id'), w.get('durationMinutes'), w.get('distance'), (w.get('heartRate') or {}).get('avg'),
                         len((w.get('heartRate') or {}).get('samples') or []))
                        for w in inputs.workouts), default=str),
        _j.dumps(_standards_digest_key(inputs.performance_logs), default=str),
        # Values, not only dates: a same-date resting HR from the watch, or a
        # corrected Apple Health night, has to bust the cache too.
        _j.dumps(sorted((b.get('date', ''), b.get('resting_hr'), b.get('hrv'), b.get('sleep_duration_min'))
                        for b in inputs.bio_logs), default=str),
        # The watch's recovery readings readiness scores, with the hours left
        # to the hour: a later Body Battery or recovery post, and the
        # countdown itself, change the readiness this document carries.
        _j.dumps(_watch_digest(inputs.bio_logs), sort_keys=True),
        _j.dumps(inputs.profile.get('hrConfig') or {}, sort_keys=True), str(inputs.profile.get('dateOfBirth')),
        str(inputs.profile.get('sex')),
        # What the packages declare progress to be: a changed analytics.yaml
        # rebuilds the stored documents by itself.
        _analytics_specs_digest(),
        # The document's shape: bump when a section gains keys, so stored
        # copies are rebuilt (2: scorecard.weeks, for the Today card;
        # 5: intensity.zones, per-zone planned against recorded minutes;
        # 6: a session's programming decides whether its heart rate counts;
        # 7: only its zoned exercises' timed minutes count).
        'doc-7',
    ]
    return _h.sha256('|'.join(parts).encode()).hexdigest()


@loader.scoped_cache
def _analytics_specs_digest() -> str:
    """A digest of every package's analytics.yaml the caller sees, once per
    view: the shipped files change only with a deploy, an athlete's own with
    an install (a new overlay directory, so a new view)."""
    import hashlib as _h
    import json as _j
    return _h.sha256(_j.dumps(loader.load_analytics_specs(), sort_keys=True,
                              default=str).encode()).hexdigest()[:16]


@app.get('/api/analytics/specs')
@static_json
def analytics_specs():
    """Every package's analytics spec, described: what each philosophy tracks
    and measures, resolved to names. Static data — no user, no program."""
    from src.analytics.describe import describe_all
    return jsonify(describe_all())


@app.get('/api/analytics/vocabulary')
@static_json
def analytics_vocabulary():
    """The analytics words: the twelve primitives, what each needs logged,
    and the load and recovery terms (src/analytics/vocabulary.py) — the About
    sections of the phone's detail screens. Static data — no user."""
    from src.analytics import vocabulary
    return jsonify(vocabulary.to_client())


@app.get('/api/analytics/development')
@require_auth
def analytics_development():
    """How the athlete has developed across programs — the history tables
    read as one document (src/analytics/development.py). `from` / `to` bound
    the window (default: the last twelve months); `fresh=1` recomputes."""
    from datetime import date as _date, timedelta as _td
    from src import program_history
    from src.analytics import benchmarks_data as _bd
    from src.analytics.development import DevelopmentInputs, compute_development

    today = _date.today()
    try:
        to_date = _date.fromisoformat(request.args.get('to') or today.isoformat())
        from_date = _date.fromisoformat(request.args.get('from') or (to_date - _td(days=365)).isoformat())
    except ValueError:
        return jsonify({'detail': 'bad_date'}), 400
    if from_date > to_date:
        from_date, to_date = to_date, from_date

    user_id = g.user_id
    activations = program_history.list_activations(user_id)
    if not activations:
        return jsonify({'status': 'no_history', 'window': {'from': from_date.isoformat(), 'to': to_date.isoformat()},
                        'blocks': [], 'lifts': [], 'currencies': [],
                        'load': {'weekly': [], 'pmc': []}, 'benchmarks': []})

    logs = _health.get_session_logs_by_uid(user_id)
    matches = _health.get_matches(user_id)
    max_hr = _get_user_max_hr(user_id)
    workouts = _workouts_for_load(user_id, max_hr, since=from_date)
    performance = _health.get_performance_logs(user_id)

    import hashlib as _h
    import json as _j
    digest = _h.sha256(_j.dumps([
        [(a.get('activationId'), a.get('effectiveFrom'), a.get('effectiveTo')) for a in activations],
        sorted((uid, v.get('completedAt'), len(v.get('exercises') or {})) for uid, v in logs.items()),
        sorted((m.get('importedWorkoutId'), m.get('sessionUid'), m.get('matchConfidence')) for m in matches),
        sorted((w.get('id'), w.get('date'), bool(w.get('metrics'))) for w in workouts),
        _standards_digest_key(performance), _ANALYTICS_SHAPE,
        today.isoformat(), from_date.isoformat(), to_date.isoformat(),
    ], sort_keys=True, default=str).encode()).hexdigest()
    period_key = f'development:{from_date.isoformat()}:{to_date.isoformat()}'
    if not request.args.get('fresh'):
        cached = _health.get_progression_snapshot(user_id, period_key, 'development')
        if cached and cached.get('session_hash') == digest:
            return jsonify(cached['data'])

    sex, tz = _standards_context(user_id)
    exercises, _ = loader.load_all_exercises()
    philosophies = {p['id']: p.get('name', p['id']) for p in loader.load_philosophies()}
    planned = {vid: program_history.sessions_for_version(user_id, vid)
               for vid in {a['versionId'] for a in activations}}
    pmc_days = max(1, (to_date - from_date).days + 1)
    try:
        pmc = _compute_pmc(workouts, max_hr, days=pmc_days)
    except Exception as exc:
        app.logger.warning('development: pmc failed: %s', exc)
        pmc = []

    doc = compute_development(DevelopmentInputs(
        today=today, window_from=from_date, window_to=to_date,
        activations=activations, planned=planned, logs_by_uid=logs, matches=matches,
        workouts=workouts, pmc=pmc, trimp_of=lambda w: _calc_workout_trimp(w, max_hr),
        performance_logs=performance, benchmarks=_bd.load_benchmarks(), sex=sex, timezone=tz,
        program_standards=_current_program_standards(user_id),
        exercise_names={eid: ex.get('name', eid) for eid, ex in exercises.items()},
        philosophy_names=philosophies,
    ))
    doc['generatedAt'] = today.isoformat()
    _health.save_progression_snapshot(user_id, period_key, 'development', digest, doc)
    return jsonify(doc)


@app.get('/api/analytics/program')
@require_auth
def analytics_program():
    from src.analytics.document import compute_program_analytics
    from src.db import get_program_revision

    got = _program_analytics_inputs(g.user_id)
    if got is None:
        return jsonify({'status': 'no_program'})
    inputs, stored = got
    revision = get_program_revision(g.user_id)
    period_key = f"{inputs.start_date.isoformat()}:{(stored.get('sourceGoalIds') or ['-'])[0]}"
    digest = _program_analytics_hash(inputs, stored, revision)

    if not request.args.get('fresh'):
        cached = _health.get_progression_snapshot(g.user_id, period_key, 'program')
        if cached and cached.get('session_hash') == digest:
            return jsonify(cached['data'])

    # The existing load numbers, computed once here and reframed by the engine.
    load = {}
    try:
        max_hr = _get_user_max_hr(g.user_id)
        all_workouts = _health.get_workouts(g.user_id, summary_only=True)
        load['pmc'] = _compute_pmc(all_workouts, max_hr, days=90)[-14:]
        load['readiness'] = _compute_readiness(inputs.bio_logs, inputs.session_logs, user_id=g.user_id)
    except Exception as load_err:
        app.logger.warning('analytics load inputs failed: %s', load_err)

    doc = compute_program_analytics(inputs, load=load)
    doc['status'] = 'ok'
    doc['revision'] = revision
    try:
        _health.save_progression_snapshot(g.user_id, period_key, 'program', digest, doc)
    except Exception as cache_err:
        app.logger.warning('analytics snapshot save failed: %s', cache_err)
    return jsonify(doc)


def _progression_history(user_id: str, matches: list[dict]) -> dict:
    """The cross-program context the progression readers need.

    Bounded on purpose: it looks up only the sessions something is attached to —
    every match and every log — rather than every snapshot the athlete has ever
    had. Degrades to empty, and the readers then behave exactly as they did when
    they could only see the stored program.
    """
    try:
        from src import program_history
        logs_by_uid = _health.get_session_logs_by_uid(user_id)
        uids = {m['sessionUid'] for m in matches if m.get('sessionUid')}
        uids |= set(logs_by_uid)
        return {
            'history_sessions':  program_history.session_lookup(user_id, sorted(uids)),
            'logs_by_uid':       logs_by_uid,
            'active_version_id': program_history.active_version_id(user_id),
        }
    except Exception as e:
        app.logger.warning('progression history context failed: %s', e)
        return {'history_sessions': [], 'logs_by_uid': {}, 'active_version_id': None}


@app.get('/api/progression/review')
@require_auth
def progression_review():
    period = request.args.get('period', 'weekly')
    if period not in ('weekly', 'biweekly'):
        period = 'weekly'

    session_logs = _health.get_session_logs(g.user_id)
    bio_logs     = _bio_for_scoring(g.user_id, days=42)[0]
    program_data = _db.get_user_program(g.user_id)

    if not program_data:
        return jsonify({
            'period_key':        _pt._current_period_key(period),
            'period_type':       period,
            'generated_at':      None,
            'overall_score':     None,
            'readiness_trend':   'stable',
            'avg_readiness':     None,
            'compliance_pct':    0,
            'exercise_findings': [],
            'flags':             ['no_program'],
            'recommendations':   ['Generate a training program first.'],
            'adjustments':       [],
        })

    # Check snapshot cache. Keyed on everything the review reads — the
    # program analytics digest (revision, day, logs, matches, PRs, bio,
    # profile) — not on the session logs alone: a regenerate or a deploy that
    # changed the findings' wording left a stale review standing (production
    # said "completion rate is low" beside 100 % and "+0exercises").
    from src.db import get_program_revision
    period_key   = _pt._current_period_key(period)
    analytics_in = _program_analytics_inputs(g.user_id)
    if analytics_in is not None:
        base = _program_analytics_hash(analytics_in[0], analytics_in[1], get_program_revision(g.user_id))
    else:
        base = _pt.compute_session_hash(session_logs)
    session_hash = f'{base}:{period}:review-8'
    cached = _health.get_progression_snapshot(g.user_id, period_key, period)
    if cached and cached.get('session_hash') == session_hash:
        return jsonify(cached['data'])

    # Compute fresh
    # program_data may be the full GeneratedProgram or wrapped {currentProgram: ...}
    program = program_data.get('currentProgram') or program_data
    ctx = _progression_history(g.user_id, _health.get_matches(g.user_id))

    # The program analytics document, computed first: its scorecard is the
    # completion Today and the Program tab show, and the review takes it.
    doc = None
    completion = None
    try:
        from src.analytics.document import compute_program_analytics
        if analytics_in is not None:
            doc = compute_program_analytics(analytics_in[0])
            sc = doc.get('scorecard') or {}
            if sc.get('plannedSessions'):
                completion = (int(sc.get('completedSessions') or 0), int(sc['plannedSessions']))
    except Exception as engine_err:
        app.logger.warning('progression review: program analytics unavailable: %s', engine_err)

    review = _pt.compute_progression_review(
        user_id=g.user_id,
        program=program,
        bio_logs=bio_logs,
        session_logs=session_logs,
        period=period,
        history_sessions=ctx['history_sessions'],
        logs_by_uid=ctx['logs_by_uid'],
        active_version_id=ctx['active_version_id'],
        completion=completion,
    )

    # The per-exercise findings come from the program analytics engine, which
    # reads the stored prescription instead of replaying the generator against
    # a slot it no longer has, and knows each modality's real progression
    # model. The rest of the review (compliance, readiness, flags) is unchanged
    # so iOS ProgressionView and the Dashboard keep their shape.
    try:
        from src.analytics.document import progression_findings
        if doc is not None:
            findings = progression_findings(doc)
            if findings:
                review['exercise_findings'] = findings
                review['flags'] = [f for f in review.get('flags', []) if not f.startswith(('stalled', 'behind_target', 'insufficient_data'))]
                stalled = [f['name'] for f in findings if f['status'] == 'stalled']
                behind = [f['name'] for f in findings if f['status'] == 'behind']
                if stalled:
                    review['flags'].append('stalled: ' + ', '.join(stalled))
                if behind:
                    review['flags'].append('behind_target: ' + ', '.join(behind))
    except Exception as engine_err:
        app.logger.warning('progression review: engine findings unavailable: %s', engine_err)

    # The score, recomputed from what is measured, and the words that explain
    # it — the sum, the band, what the compliance covers, what is still
    # waiting for data (src/analytics/review.py).
    try:
        from src.analytics.review import explain
        review = explain(review, doc)
    except Exception as explain_err:
        app.logger.warning('progression review: explanation unavailable: %s', explain_err)

    _health.save_progression_snapshot(g.user_id, period_key, period, session_hash, review)
    return jsonify(review)


@app.get('/api/progression/exercises')
@require_auth
def progression_exercises():
    program_data = _db.get_user_program(g.user_id)
    if not program_data:
        return jsonify({'exercises': []})

    program      = program_data.get('currentProgram') or program_data
    session_logs = _health.get_session_logs(g.user_id)
    ex_filter    = request.args.get('exercise_id')

    weeks       = program.get('weeks', [])

    # Build matched-workout list for endurance exercise auto-population
    matches    = _health.get_matches(g.user_id)
    # Duration and the HR summary are all the tracker reads: no series.
    workouts   = _health.get_workouts(g.user_id, summary_only=True)
    wo_map     = {wo['id']: wo for wo in workouts}
    matched_wos = [
        {'sessionKey': m['sessionKey'], 'sessionUid': m.get('sessionUid'),
         'workout': wo_map[m['importedWorkoutId']]}
        for m in matches
        if m['matchConfidence'] != 'rejected' and m['importedWorkoutId'] in wo_map
    ]

    ctx = _progression_history(g.user_id, matches)
    history = _pt.compute_exercise_history(
        session_logs, program, matched_workouts=matched_wos,
        history_sessions=ctx['history_sessions'],
        logs_by_uid=ctx['logs_by_uid'],
        active_version_id=ctx['active_version_id'],
    )

    # Build index: exerciseId → (exercise dict, slot dict)
    ex_index: dict = {}
    for w in weeks:
        for day_sessions in w.get('schedule', {}).values():
            for session in day_sessions:
                for ea in session.get('exercises', []):
                    if ea.get('meta') or ea.get('injury_skip'):
                        continue
                    ex = ea.get('exercise') or {}
                    ex_id = ex.get('id', '')
                    if ex_id and ex_id not in ex_index:
                        ex_index[ex_id] = (ex, ea.get('slot') or {})

    today = request.args.get('today') or str(_date.today())
    start = program_data.get('programStartDate') or program.get('start_date')
    so_far = _pt.exercises_scheduled_by(weeks, start, today)

    result = []
    for ex_id, (ex, slot) in ex_index.items():
        if ex_filter and ex_id != ex_filter:
            continue
        presc = _pt.prescribed_trajectory(weeks, ex_id, start, today)
        result.append({
            'exerciseId': ex_id,
            'name':       ex.get('name', ex_id),
            'history':    history.get(ex_id, []),
            'expected':   presc['expected'],
            'metricType': presc['metricType'],
            'unit':       presc['unit'],
            'target':     presc['target'],
            'scheduledSoFar': ex_id in so_far,
        })

    # Three counts, one window each: the program's movements, those whose
    # day has come, and those with a logged or matched point (earlier
    # programs' history included — the lift's record, not this block's).
    counts = {'inProgram': len(result),
              'soFar': sum(1 for r in result if r['scheduledSoFar']),
              'withData': sum(1 for r in result if r['history'])}
    return jsonify({'exercises': result, 'counts': counts})


@app.get('/api/progression/history')
@require_auth
def progression_history():
    snapshots = _health.list_progression_snapshots(g.user_id)
    return jsonify(snapshots)


@app.get('/api/progression/sessions')
@require_auth
def progression_sessions():
    # No `if not program_data: return []` guard: an athlete between programs
    # still has every matched session of every block they have trained.
    program_data = _db.get_user_program(g.user_id) or {}
    program  = program_data.get('currentProgram') or program_data
    matches  = [m for m in _health.get_matches(g.user_id) if m['matchConfidence'] != 'rejected']
    workouts = _health.get_workouts(g.user_id, summary_only=True)
    wo_map   = {wo['id']: wo for wo in workouts}
    ctx      = _progression_history(g.user_id, matches)
    return jsonify(_pt.compute_matched_sessions(
        matches, wo_map, program,
        history_sessions=ctx['history_sessions'],
        active_version_id=ctx['active_version_id'],
    ))


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    print(f'Training API running on http://localhost:{port}/api')
    app.run(host='0.0.0.0', port=port, debug=True)
