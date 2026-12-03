-- Described sessions (docs/roadmap.md item 30).
--
-- An athlete describes a one-off session and a model writes it
-- (POST /api/sessions/compose, src/session_composer.py). Each call that
-- reaches the model leaves one row: the day it was asked on (the athlete's
-- own), their words, how it ended and the tokens it spent. The daily cap is
-- counted from these rows (src/session_compose_store.py).
--
-- asked_on     the athlete's day (their profile's timezone), never created_at::date
-- outcome      composed | declined | unbuildable | a model error's code
-- usage        input / output / cache tokens, summed over the call's turns
--
-- Run (local): python run_migration.py 016_session_compositions
-- Run (production): scripts/backup_prod.sh first, then
--   psql "$(grep '^DATABASE_URL=' .env | cut -d= -f2-)" -v ON_ERROR_STOP=1 -f migrations/016_session_compositions.sql
-- Additive: one new table. The store also creates it lazily, with row
-- security on and no policy (deny-by-default); the policy below lets an
-- athlete read their own rows through PostgREST. Account deletion empties it
-- like every public table with a user_id (src/account.py).

CREATE TABLE IF NOT EXISTS session_compositions (
    id          BIGSERIAL   PRIMARY KEY,
    user_id     TEXT        NOT NULL,
    asked_on    DATE        NOT NULL,
    description TEXT        NOT NULL,
    outcome     TEXT        NOT NULL,
    model       TEXT,
    usage       JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS session_compositions_user_day_idx ON session_compositions (user_id, asked_on);

ALTER TABLE session_compositions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "users access own session compositions" ON session_compositions;

CREATE POLICY "users access own session compositions"
    ON session_compositions FOR ALL
    USING (user_id = auth.uid()::text);
