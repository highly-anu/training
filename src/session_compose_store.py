"""Each described session an athlete asked for: `session_compositions`
(migrations/016_session_compositions.sql).

One row a call that reached the model — the athlete's day, their words, how it
ended and what it spent. The daily cap is counted from it
(`session_composer.daily_limit`), and it is the record of what the feature
costs. Without a database (local dev, tests) the day's counts are kept in the
process, which is enough for a cap nobody is billed under.
"""
from __future__ import annotations

import json
import logging
import threading

_log = logging.getLogger(__name__)

_SCHEMA_READY = False
_LOCK = threading.Lock()
_LOCAL: dict[tuple[str, str], int] = {}

_TABLE = '''
CREATE TABLE IF NOT EXISTS session_compositions (
    id          BIGSERIAL   PRIMARY KEY,
    user_id     TEXT        NOT NULL,
    asked_on    DATE        NOT NULL,
    description TEXT        NOT NULL,
    outcome     TEXT        NOT NULL,
    model       TEXT,
    usage       JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
'''
_DDL = (
    _TABLE,
    'CREATE INDEX IF NOT EXISTS session_compositions_user_day_idx ON session_compositions (user_id, asked_on)',
    'ALTER TABLE session_compositions ENABLE ROW LEVEL SECURITY',
)


def _conn():
    from src import db
    return db.new_conn(autocommit=True)


def _ensure_schema(conn) -> None:
    """The table where 016 has not run: row security on and no policy
    (deny-by-default); the migration adds the per-user policy."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    with conn.cursor() as cur:
        for statement in _DDL:
            cur.execute(statement)
    _SCHEMA_READY = True


def count(user_id: str, day) -> int:
    """How many the athlete asked for on their day. A read that fails counts
    none: the cap is a spend guard, never a reason to fail the sheet."""
    key = (str(user_id), str(day))
    conn = _conn()
    if conn is None:
        with _LOCK:
            return _LOCAL.get(key, 0)
    try:
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM session_compositions WHERE user_id = %s AND asked_on = %s', key)
            return int(cur.fetchone()[0])
    except Exception as e:  # noqa: BLE001
        _log.warning('session_compositions not read: %s', e)
        return 0
    finally:
        conn.close()


def record(user_id: str, day, description: str, outcome: str, model: str | None = None,
           usage: dict | None = None) -> None:
    """One call, as it ended (`composed`, `declined`, `unbuildable`, or the
    model error's code). Never raises: the session is already written."""
    key = (str(user_id), str(day))
    conn = _conn()
    if conn is None:
        with _LOCK:
            _LOCAL[key] = _LOCAL.get(key, 0) + 1
        return
    try:
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute('INSERT INTO session_compositions (user_id, asked_on, description, outcome, model, usage) '
                        'VALUES (%s, %s, %s, %s, %s, %s::jsonb)',
                        (*key, description[:600], outcome, model, json.dumps(usage or {})))
    except Exception as e:  # noqa: BLE001
        _log.warning('session_compositions not written: %s', e)
    finally:
        conn.close()


def reset_local() -> None:
    """Tests: forget the in-process counts."""
    with _LOCK:
        _LOCAL.clear()
