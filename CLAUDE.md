# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Purpose

A training logic system that algorithmically generates periodized training programs from philosophies (training methodologies), constraints, and weighted priorities. Sources: Starting Strength, Uphill Athlete, CrossFit, Wildman Kettlebell, Ido Portal, Horsemen GPP, Gym Jones, Marcus Filly, ATG, BJJ, Kelly Starrett.

## Current State

**Fully functional end-to-end.** Python backend generates programs; Flask API serves them; React frontend connects to the API.

- To run: `python api.py` (port 8000) + `cd frontend && npm run dev` (port 5173)
- **Env layering.** `.env` is the production-shaped config (`op inject -i .env.template -o .env`);
  `.env.local` (from `.env.local.template`, no secrets) layers over it with `override=True`
  and points local dev at the local `training_test` Postgres with Supabase unset, so the
  API runs as `local-dev-user` and `FRONTEND_URL=http://localhost:5173` for CORS. Fly gets
  its config from `fly secrets`; neither file is committed or copied into the image.
  The YAML authoring routes (`POST/PUT/DELETE /api/exercises`, `/api/archetypes`,
  `POST /api/modalities`, `PUT /api/frameworks/<id>`) require a signed-in user and
  `AUTHORING_ENABLED=1`; an empty `SUPABASE_URL` (local dev) enables them without it. They
  validate against `docs/schemas/*.schema.json` (422 with the error list) and change only
  the `custom` package — PUT and DELETE on another package's id answer 403 (an authored
  package is edited as files in a branch). `mcp_server.py` is the agent's authoring path,
  through the gates' own checks (`docs/mcp/README.md`, `test_authoring.py`).
  Bring the local DB up with `python run_migration.py <name>` for each file in `migrations/`
  (`--list` shows them; one migration per call, all `IF NOT EXISTS`).
- Frontend uses real API when `frontend/.env.local` contains `VITE_API_BASE_URL=http://localhost:8000/api`;
  falls back to MSW mock data otherwise. With `VITE_SUPABASE_URL` empty it skips login and
  runs as the same `local-dev-user`.
- **Production serves on four threads in one process** (Dockerfile: gunicorn
  `gthread --threads 4`, 512 MB machine since 2026-11-15, for the method builder's worker thread; 256 MB before). `src/db.get_conn()` is per thread;
  `api._bound_send` fails a send that makes no progress for 30 s and `api._gzip`
  compresses large JSON (never for a `ciqdev_` watch request). With the old single
  sync worker, a phone that stopped reading mid-download of `/user/program` held
  it until the 120 s kill, again and again overnight on 2026-10-12, and the
  watch's morning sync queued behind it (`test_worker_stalls.py`).
- **Production runs on one machine.** fly.toml cannot pin the count, so the deploy
  passes `--ha=false` and then fails unless `fly machines list` shows exactly one.
  Each thread holds its connections (`get_conn`, `read_conn`) for the life of the
  process, and Supabase's session pooler (`DATABASE_URL`, port 5432) allows 15
  clients: one machine fits, three do not. On 2026-10-31 racing deploys left no
  machine for a moment, the next run launched one plus flyctl's default spare,
  and production ran on three. By 11-05 the pool was full (`EMAXCONNSESSION` in
  `fly logs`), so any thread without a connection failed. `record_version`, which
  opens its own, gave up silently: a moved session never reached
  `planned_sessions`, and its confirm answered 404. The `/programs/impact` gate
  and the in-process caches assume one process too. When the logs show
  `EMAXCONNSESSION` or "No database connection available", run
  `fly machines list -a training-api` and `fly scale count 1 -a training-api`;
  the next `GET /user/program` archives what was missed. Before running two
  machines (for deploys without downtime), move to the transaction pooler (6543)
  or close idle connections, and make those gates shared.
- **Reference routes are built into the image** (since 2026-10-27, `api.static_json`). The
  package-data routes (`/philosophies`, `/frameworks`, `/archetypes`, `/exercises`, the
  Explore documents, `/analytics/specs`, `/similarity`…) are pure functions of the YAML: the
  Docker build answers every one into `STATIC_BUILD_DIR` (`tools/build_static_cache.py` →
  `api.build_static`, JSON + gzip + ETag each; a route that fails fails the build), and the
  worker serves those bytes (a revisit is a 304). What the build did not answer — local dev,
  tests, an unusual query, everything after a successful authoring write — is built once per
  process, one at a time (`_BUILD_LOCK`). YAML is parsed with libyaml (`loader.safe_load`,
  10× the pure-Python parser, identical on every file — `test_static_cache.py`). Before, each
  request re-parsed the packages, and on 2026-10-27 Explore's concurrent calls held four copies
  at once: the worker passed 140 MB and was OOM-killed — the browser showed CORS errors and
  "timeout of 30000ms" because no answer came back at all. A new route that reads only
  package data takes `@static_json` and goes in `_static_paths`; one that reads the user must not.
- **A 401 on every request is first a Supabase question** (2026-11-27). Supabase restricted
  the project for its egress quota (`exceed_egress_quota`): its HTTP services, the key
  endpoint included, answered 402, the API could verify no token and said 401 to every
  athlete, and the phone showed "Server error 401" with no way to sign in again (the same
  service signs in). Check `curl -i $SUPABASE_URL/auth/v1/.well-known/jwks.json` before
  reading app or server code; only the project's owner can lift it (plan, spend cap, or
  the next billing cycle). Since then `auth._signing_key` keeps every key it has verified
  with for the life of the process and answers **503 `auth_unavailable`** when the key
  service cannot be reached — never 401, which means "sign in again"
  (`test_auth_unavailable.py`). Egress is the API's own reads of Postgres through the
  pooler, and the stored program (~600 KB) was read on nearly every request:
  `db.get_user_program` now keeps it per athlete and row version (`xmin` + `updated_at`,
  asked for every time, so never stale) and parses it per call (`test_program_cache.py`;
  today-session went from 0.9 MB to 0.2 MB of database reads). Archived versions are kept
  the same way (`program_history._version_envelopes`: the progression routes read all 35 of
  one athlete's, 3.8 MB a call, now 0.2 MB), and the watch's headline is picked out by
  Postgres (`health_store.get_progression_headline`), not read with its 120 KB document.
  The workout summaries, the block's matched workouts with their series and the session
  logs are kept per athlete under a fingerprint of that athlete's rows, computed by
  Postgres and asked for on every call (`health_store._kept`): a reader of a whole
  per-athlete table goes through it. After all of it no route reads over 0.2 MB once warm
  (today-session 44 KB, from 0.9 MB). Before adding a route,
  count what it reads, not what it answers: a counting proxy between the API and a local
  restore of `backups/` ranks every GET route in a minute.
- **The app runs beside its database** (Fly `cdg`, Supabase `aws-1-eu-west-3`, both
  Paris, since 2026-10-17). In `sjc` every query crossed the Atlantic (~150 ms), and
  Log ▸ Linking took 17 s; keep `primary_region` with the database. Reads that may
  nest in a `with get_conn()` block take `db.read_conn()` (reused per thread), never
  a fresh `new_conn()` — that is for transactions.
- **Accounts start on either client, by Apple.** The iOS app signs up and in
  through supabase-swift's `Auth` module (the project's only Swift package;
  session in the Keychain, refreshed by the SDK) with Sign in with Apple — a native
  ID token, so no secret, no email sent and no domain — and with password for
  web-made accounts. The web's "Continue with Apple" (`authStore.signInWithApple`)
  is Supabase's OAuth redirect through the Services ID
  `haerdsoft.TrainingCompanion.web`, whose domain and return URL are the Supabase
  project's own, not the web host. It needs a **client secret Apple caps at six
  months**: `scripts/apple_client_secret.py` signs one from the .p8 key (in
  1Password) for Supabase ▸ Apple ▸ Secret Key; when it lapses only the web's
  Apple sign-in stops. An emailed code waits for outgoing mail and passkeys for a
  permanent web domain (`docs/roadmap.md` item 11). `DELETE /api/account`
  (`src/account.py`) empties every `public` table with a `user_id` column,
  children first, in one transaction, then deletes the Supabase user with
  `SUPABASE_SERVICE_ROLE_KEY` (503 and nothing removed without it; 409 for
  `local-dev-user`).
- **npm 11.4.2 cannot rebuild this lockfile's ideal tree** (`npm update`, `npm audit fix`
  and plain `npm install <pkg>` die with `Cannot read properties of null (reading 'edgesOut')`
  in arborist's peer-set loader). `npm ci`, `npm ls` and `npm audit` are fine. To change
  dependencies, run the command through a newer npm without changing the global one:
  `npx -y npm@12 update <pkg…>`. Dependabot's alerts all point at `frontend/package-lock.json`
  and are cleared by bumping within the ranges package.json already declares.

## Repository Structure

```
training/
├── api.py                    # Flask REST API (port 8000)
├── main.py                   # CLI entry point
├── requirements.txt          # pyyaml, flask, flask-cors
├── src/
│   ├── generator.py          # Orchestrates full program generation
│   ├── goals.py              # Builds the synthetic goal from one track of a philosophy
│   ├── phases.py             # Tracks, phases, kinds; start-phase resolution
│   ├── provenance.py         # Which packages a goal may draw from
│   ├── scheduler.py          # Assigns modalities to days (recovery-aware)
│   ├── selector.py           # Selects archetypes and exercises per slot
│   ├── progression.py        # Calculates loads (linear, RPE, time-domain)
│   ├── validator.py          # Pre-flight feasibility checks
│   ├── loader.py             # YAML data loading
│   ├── output.py             # Markdown formatter
│   └── summary.py            # Volume summary computation
├── tools/
│   ├── check_provenance.py   # Asserts no package leaks; --coverage reports gaps
│   ├── check_styles.py       # Every philosophy x track x phase generates on its framework
│   └── validate_entities.py  # YAML against docs/schemas/
├── data/
│   ├── packages/             # 11 self-contained philosophy packages
│   │   └── <philosophy_id>/
│   │       ├── philosophy.yaml      # beliefs, scope, tracks (its own phases),
│   │       │                        #   self_contained, borrows_from
│   │       ├── frameworks/          # the training styles it offers
│   │       ├── archetypes/          # session shapes, one subdir per modality
│   │       ├── exercises.yaml       # the movements it owns
│   │       ├── exercise_media.yaml  # demo links
│       ├── vocabulary.yaml      # optional; modalities and movement patterns it adds
│   │       └── level_seeds.yaml     # optional; per-level assumed knowledge
│   ├── commons/              # shared, owned by no philosophy
│   │   ├── phase_kinds.yaml         # the phase kinds the engine keys on
│   │   ├── modalities/              # 12 modality definitions
│   │   ├── movement_patterns.yaml   # slot-filter aliases (press, hinge, carry…)
│   │   └── constraints/
│   │       ├── injury_flags.yaml    # 12 flags with patterns + substitutions
│   │       └── equipment_profiles.yaml
│   └── benchmarks/           # Six list files (strength, conditioning, kettlebell
│                             #   pentathlon, ruck & PT tests, benchmark WODs, skill),
│                             #   found by glob, + the Cell standards; categories.yaml
│                             #   (the groups, in order). A package adds its own in
│                             #   data/packages/<id>/standards.yaml
├── docs/plan.md              # Original design document (ontology reference)
└── frontend/                 # React app (see below)
```

## API Endpoints (api.py)

All prefixed `/api/`:

| Method | Path | Returns |
|--------|------|---------|
| GET | `/philosophies` | `Philosophy[]` |
| GET | `/analytics/specs` | every philosophy's analytics spec, described (`src/analytics/describe.py`) |
| GET | `/explore/links` | Explore's lineage: the movements (patterns exercises declare) and every link between neighbouring levels — philosophy→framework (by track and phase), framework→modality, modality→archetype, archetype→exercise (the selector's slot rule: `exercise_ids`, else the pattern filter, within the package), exercise→movement, and the exercise progression (`requires` ∪ `unlocks`); `equipment` — what each exercise and archetype needs as the generator reads it (all of it, open space free), for Explore ▸ Equipment, pinned to `selector._equipment_ok` and the archetype filter by `test_explore_links.py` (`src/explore_links.py`); static, built once |
| GET | `/philosophies/glance` | Every philosophy's comparable facts — weeks, days, minutes, levels, equipment, modality mix, intensity, what progress is and the standards, counts, and each track and phase in numbers (every phase's seven `days` as modalities: the source's week where it writes one, else one week generated as the app lays it out — `explore_philosophy.example_days`, marked `daysExample`) — the same keys for every philosophy (`explore_philosophy.glance`; `glance` on the describe document too): Explore's landing cards, the page's header and the comparison; static |
| GET | `/philosophies/<id>/profile-effects?track=&level=` | How each profile choice bears on one track before anything is generated (`src/profile_effects.py`): every implement `essential · used · unused`, every injury flag `blocks · changes · none`, each level, the days and minutes it is written for, each with the server's sentence; 404 for an unknown philosophy or track; static |
| GET | `/philosophies/<id>/describe` | Explore ▸ Philosophies' page as the package writes it (`src/explore_philosophy.py`): each track's phases with their words, tests and the week from what builds it — a training contract's modules, the phase's `week_templates` days, else the framework's sessions per week — the modality mix (a track's weighted by phase weeks), the rules, inventions and open questions of `fidelity.yaml`, every session grouped (template category, contract module, modality, tests) with each slot's exercises by the selector's rule (`explore_links.slot_exercises`), its `blocks` and its `icon`; static, built once per process. The web page (`components/explore/philosophy/`) only lays it out: a hero and four sections in the URL (`view=overview|program|sessions|method`, `session=<archetype id>`), Sessions being the session browser (`components/sessions/SessionBrowser.tsx`, frontend-design §13.7, §13.13) |
| GET | `/philosophies/compare?ids=a,b[,c]` | Two or three philosophies side by side (`src/explore_compare.compare`): each glance with its method words, what every one shares, what only one has and (with three) what two hold — bias, equipment, standards (`testedBy` on a shared one) — which rows read alike (`same`, for "Only differences"), one track scale, and each pair's likeness (`similarity.philosophy_similarity`). 422 for fewer than two or more than three ids, 404 for an unknown one; static, built per request (no cache per id list) |
| POST | `/philosophies/<id>/for-me` | The comparison's "for you": one track (`track_id`, else the primary) generated at its full length (≤ 30 weeks) on the stored profile (`src/profile_constraints.py` — level, equipment, injuries, weekly schedule as the builders copy them; what the profile lacks, and a contract's entry, assumed and named in `assumed`), never saved, summarised (`explore_compare.for_athlete`): feasible or why not, days · sessions · minutes a week, mix, intensity in the glance's bands, phases, held back, missing equipment and the sessions skipped for it, tests. A heavy run (429 while the athlete's last is in flight, kept 10 min); one philosophy a request, so both clients fill the columns one after another |
| GET | `/analytics/vocabulary` | the analytics words: primitives, what each needs logged, and the `terms` (`vocabulary.TERMS`: load, recovery, completion, intensity, mix…) for the phone's About sections; static, no sign-in |
| GET | `/analytics/development?from=&to=&fresh=1` | development across programs — blocks, lifts and currencies across the span, load by block, standards over time (`src/analytics/development.py`); last 365 days by default, cached on a digest |
| GET | `/frameworks` | `Framework[]` |
| GET | `/exercises` | `Exercise[]` (198 total) |
| GET | `/standards?sex=` | `BenchmarkStandard[]` (48; female or male tables, each with `categoryName`, `standardsText`, `inputHint`); `/benchmarks` is the old name, kept for installed builds |
| GET | `/standards/results` | the athlete's results: per standard `current` (latest) and `best`, each placed on its ladder with its text, and every entry with its day, source, note and block; `blocks`; bodyweight with its entries (`src/standards.py`) |
| POST | `/standards/results` | one result: typed `text` ("4:58"), a `value`, or for a ×BW standard `kg` + `reps` (÷ the bodyweight that day; Epley past one rep); `loggedOn` (the athlete's day, today by default), `note`. 422 when it cannot be a result, 503 when the write fails. `/health/performance` is the old name |
| PATCH / DELETE | `/standards/results/<id>` | correct one result (value, day, note — a load is re-read on its new day's bodyweight) or delete one; 404 when it is not the athlete's |
| GET | `/standards/suggestions` | results logged sessions suggest, pending, each in the server's words — value, level, what it would follow, `isBest`, `replacesText`, the session's name (`src/standard_results.py`) |
| POST | `/standards/suggestions/<id>/confirm\|dismiss\|reopen` | save one as a result (the body may correct it: `text`, `value`, `kg`), "Not a test", or undo that; 404 when it is not the athlete's or not in a state that allows it, 503 when the write fails |
| GET | `/modalities` | `Modality[]` |
| GET | `/icons` | the session workout icons as paths: `{version, box: 100, icons: [{id, label, d, fallback}]}` (`session_icon.served`, from `data/commons/workout_icon_paths.json`); static, no sign-in — a client that draws them needs no release for a new icon |
| GET | `/archetypes` | `Archetype[]` |
| GET | `/ontology` | Lightweight projection with counts |
| GET | `/constraints/equipment-profiles` | `EquipmentProfile[]` |
| GET | `/constraints/injury-flags` | `InjuryFlag[]` |
| POST | `/programs/generate` | `GeneratedProgram` (`week_in_program` numbers a partial regenerate's tail from the kept head's length + 1) |
| GET | `/sessions/briefing?key=&date=` | Before a session: per item (a contract module, a named workout, an exercise — the package's `briefing.yaml` says which, `src/briefing_spec.py`) today's numbers, the earlier occurrences with their status (clean, made, missed, logged, unconfirmed), the cycle position and one suggestion; `pending` — sessions to confirm first (`src/briefing.py`); 404 when the key names no session of the program |
| POST | `/sessions/generate` | `Session` (single session regeneration). `add: true`: a session the athlete adds on the fly to today or a later day — any package (a borrowed one carries `provenance`), named workouts included, the ones that fit as written within the session's time, one at random (`current_archetype_id` asks for another); never refused by a training contract or a template day; the answer is marked `added`; a setting the body leaves out is the athlete's profile's (`api._add_profile_defaults`) |
| POST | `/sessions/add-options` | What the athlete can add to a day, and on which settings (`src/session_add.py`): `{week_index?, day?, phase?, overrides?: {equipment, injury_flags, training_level, session_time_minutes, fatigue_state}}` → the settings in force (`constraints`), the `profile`'s own, which keys `differs`, what was `assumed`; what is heavy on the days around the day (`day`); every session of every package in view (`sessions`: `fits`, `long`, else `reason {cause, text, fix?: {text, patch}}`; `why`), `kinds` and `packages` with counts; `compose` — whether a session can be described now. Never writes the profile; 422 for an override no client sends |
| POST | `/sessions/compose` | A one-off session written from the athlete's words (`src/session_composer.py`): `{description, intensity?, overrides?, week_index?, day?, previous?: {draft, feedback?}}` → `{session, draft, why, compose}` — the session as an add answers it (`added`, `generated`, its archetype inline as `gen_<hash>`), the hand-built draft it was read from (what Keep posts to `/manual/sessions`). Nothing is stored. 422 `{detail, reasons}` for words that are no session or a draft the engine refuses; 403 `not_enabled`; 429 `busy` (one an athlete) or `daily_limit`; 503 `composer_unavailable` |
| POST | `/dev/constraint-impact` | For Dev Lab ▸ Impact (`components/devlab/ImpactPanel.tsx`): generate's body run against a reference with nothing in the way (the packages' equipment, no injuries, the framework's level, a training contract's mastery and bell pair for that level) and once per constraint lifted alone (equipment, injury, level, proficiency); every changed session or slot with what was planned, its `causes`, why, `knock_on` when an earlier direct change moved the rotation, and the equipment that would restore the most changes (`src/constraint_impact.py`). A refused request (200, no weeks) answers `feasible: false` and `unblocked_by`: the one constraint, or the framework's ideal days and minutes, that alone lets it generate, else `combined`; a reference that cannot generate answers `reference_generates: false`. At most 12 weeks and seven generations; local dev or `AUTHORING_ENABLED` only |
| GET | `/dev/portability` | For Dev Lab ▸ Builder readiness (`components/devlab/ReadinessPanel.tsx`): the steps of the LLM package builder's foundation (roadmap item 20) with every gap, open or done; per package its engine shape per track, the files it carries, the records it still needs outside its folder (scorecard, coverage, status, golden hashes, dossier; `done: null` and listed in `unchecked` where the deployment lacks the file — the API image has no `docs/`), any id the commons do not define, and ids two packages declare (which copy the loader keeps); with `tools/portability_gaps.json`, what no package can bring in its folder yet, each gap anchored in the code (`src/portability.py`, `test_portability.py`). Local dev or `AUTHORING_ENABLED` only |
| POST | `/methods/questions` | What to ask the athlete before a method is built (roadmap 21.13, `src/build_questions.py`): the body is a build request not yet sent; answers `{questions: [{id, header, question, options, multi, assumed}], known, assumed, source}` — at most four, from the list `data/commons/builder_questions.yaml`, chosen by a small pre-pass (`source: model`) or asked in the list's own words (`list`: no model key, the day's pre-passes used, a pre-pass that failed). Stores nothing, never counts as a build; 429 `busy` while the athlete's last is in flight. The builder's gate. The answers come back in `POST /methods/builds` as `clarifications: [{id, choices, text?, said?}]` and `assumed: [id]` |
| GET | `/dev/builds`, `/dev/builds/<id>` | For Dev Lab ▸ Builds (`components/devlab/BuildsPanel.tsx`): the signed-in account's own last builds of a method with what each spent (turns, checks, tokens, seconds, the tokens' cost at `package_builder.PRICE`) and their totals; one build in full — the request, each turn's calls, answers and tokens, each check's problems and the program the model was shown, replies thrown away at the output limit, the draft's files (`src/build_report.py`, pure over a `package_builds` row; the list reads no transcript). The builder's gate (`require_builder`), never another account's build (404) |
| GET/POST/PUT/DELETE | `/manual/sessions[/<id>]`, POST `/manual/preview` | Sessions composed by hand (roadmap 24, `src/manual_builder.py`; any athlete's — `require_methods`, closed only with `PACKAGE_BUILDER=off` — since Explore edits them, the tracks below staying the builder's): a session is `blocks` (`kind`: sets, superset, alternate, rounds, amrap, max_reps, emom, for_time, interval, timed, distance, hold, practice; a `stage`; `movements` naming existing exercises with their counts, `start_kg` and `progress`; any block's `rest_after_sec`). A count is optional in an EMOM and an interval; an AMRAP's counts make its round. `max_reps` is one exercise for its minutes with no count, written as an amrap slot marked `max_reps` (and its load): a timed step on the watches, scored in reps; alternating sets rest between every set. The editor offers EMOM and interval as one kind, EMOM / intervals (a minute's work with no rest goes to the server as an `emom`). A `repeat` block is rounds of other blocks (`blocks`, one level deep; `rounds`, `rest_sec`, `for_time`, `cap_min`): every slot inside carries the same `repeat` and its load too (`src/repeats.py` — the volume counts each round, `today-session` unrolls the rounds into steps, "Round 2 of 3" in their line and `restAfterSec`); a problem inside names it by `inner`. The server writes it as an archetype (`to_archetype`; `from_archetype` reads it back), composes all of an athlete's into one package of theirs, "My sessions" (`compose`), and installs it through the gates; every answer carries what the server derives (`preview` blocks, minutes, equipment, `forecast`: the first weeks in words). `/preview` stores nothing and runs no gate. 422 `problems` name the block and movement; 409 `in_use` for a session on a day of the program. A saved session goes on a day through `/sessions/generate {archetype_id, add: true}` |
| GET/POST/PUT/DELETE | `/manual/tracks[/<id>]`, POST `/manual/tracks/preview` | Programs laid out by hand (roadmap 24.4, `src/manual_builder.py`): a track is `phases` (`name`, `kind`, `weeks`, `template`: 1–8 weeks of seven days that repeat through the phase, a day `{sessions: [saved session id, at most two], light?}`) and `deload_every`. It is stored as a track of the same "My sessions" package on a framework of its own (`track_files`: `fixed_days`, `written_weeks: track`, `deload_light`), read back from the files (`stored_tracks`) so saving a session keeps it; the generated "Library" track exists only while the athlete has none. Every answer carries what the server derives (`described_track`: each phase's weeks named and timed, `lighterWeeks`, equipment, the numbers week by week, `startWith` — the generate constraints). 422 `problems` name phase, week and day; deleting a session a track places is 409 `in_track`, a track the active program runs 409 `in_use`. `GET /api/methods` marks the package `composed` |
| POST | `/manual/sessions/<id>/apply` | Use a hand-built session as it is now on the program's days ahead (`src/session_apply.py`): every day from the athlete's today on whose session is it — not done or begun (a log row at all, or matched), not a temporary change's day, not a stand-in, not a day of a track the athlete laid out (a framework of theirs, a light day, a day of pieces: the track writes those) — is filled again from it for its week (phase, deload, the program's constraints) and keeps its place (`added`, phase, lane). `{baseRevision}` → `{saved, revision, applied, skipped, program}`; 404 a session not the athlete's or none ahead, 409 `stale_revision`, 429 busy. A save of the session (`PUT /manual/sessions/<id>`) answers `program: {uses, firstDate, skipped}` when the program has it ahead, for the edit dialog's offer |
| GET/PUT, POST `…/preview`, `…/apply` | `/methods/<id>/sessions/<archetype id>` | A session of one of the athlete's methods (the builder's, never "My sessions": 404), edited whole in Explore's edit dialog (`src/method_sessions.py`). GET answers the session as blocks with `losses` — what saving it unchanged would change for the program, in words (read and written back, then compared slot by slot: exercises, kind and place, stage, heading, intensity, rest, the first weeks' prescription, notes, keys the editor does not show) — and `refusal` (a method that works its numbers out, a contract). PUT `{session, revision}` merges the dialog's slots into the stored archetype — each slot still the method's keeps its role, exercise choices, own intensity, rest and every key the editor does not show; the archetype keeps its phases, levels, sources and the equipment no exercise implies; its minutes move by what the edit adds — and installs the method as its next revision through every gate (409 `stale`, 422 `problems`, `program` as a hand-built save). `/preview` is the draft as that save would write it (the dialog's preview), storing nothing. `/apply` as for a hand-built session; a day the method composes (warm-up, workout, cool-down) is composed again from its parts (`compose_day` on the single-session generate) |
| POST / GET / DELETE | `/shares`, `/shares/<token>` | Shared links (roadmap 25, `src/sharing.py`, `src/share_store.py`). POST `{kind: package, package_id}` · `{kind: program}` · `{kind: session, key, date?}` → `{token, url, kind, title}` (`url` is `FRONTEND_URL`'s `/s/<token>`; 404 nothing by that name, 409 `too_many_shares` at 50 live); GET the athlete's own links; DELETE revokes (404 when not theirs) |
| GET | `/shares/<token>` | The link's page, **no sign-in**: `session` (as planned, with `blocks` and `icon`), `method` (the Explore document built in the sharer's view) or `program` (a summary), and `methods` it needs — never a package's files, never the sharer. Signed in, also `availability` (`yours`, each method `shipped` · `have` · `different` · `missing` under the viewer's own id, `ready`, `toSave`, `room`, `canSave`) and, for a program, `recipe`: generate's body with the viewer's ids. 404 unknown or revoked |
| POST | `/shares/<token>/save` | Save the link's methods the athlete lacks: each renamed to their id prefix (`sharing.rehome`) and installed through every gate, borrowed ones first. `{replace: true}` overwrites a copy of theirs that differs (else 409 `different`). 200 `{installed}`; 422 the gate's `problems` (`olderEngine` when the link predates the engine); 409 `too_many_packages`; 429 `busy`; 403 only with `PACKAGE_BUILDER=off` |
| POST | `/exercises/substitute` | `{alternatives: [{assignment, score, reasons}]}` — ranked swaps for one slot, selector-scored, loads for the week; 422 when nothing fits |
| POST | `/programs/impact` | The preview's Held back: `/dev/constraint-impact`'s answer for any signed-in athlete (`api._constraint_impact`, shared); ≤ 7 generations, 12 weeks; one run in the process at a time and one per athlete — a taken gate answers 429 `busy` at once, never waiting (the clients retry); small answers cached ten minutes per body and day. Clients send the draft's own first phase and length (`impactParams`, `impactRequest(for:)`), never its event date |
| POST | `/programs/constraint-change` | Does a profile change change the program? The regenerate body (`constraints` = the profile's) + `baseline_constraints` (the program's): both generated, diffed by `constraint_impact.diff_programs` (exercises *and* each slot's numbers, so a level change that moves only loads is affected) → `{affected, sessions, first_week_number, changes, program?}` (`program`, the new tail, only when affected); same gate as impact, never cached on the server |
| PATCH | `/user/program/constraints` | Adopt an unaffected change: merges `equipment`, `training_level`, `injury_flags`, `days_per_week` (+ `custom_injury_flags`) into the stored program's constraints under `baseRevision` (409 `stale_revision`); mints no version |
| POST | `/programs/temporary-changes/preview`, `/programs/temporary-changes` | A constraint for a period (`src/temporary_change.py`): `{from?, until? \| days? \| weeks?, changes: {equipment?, injury_flags?, days_per_week?, session_time_minutes?}, stand_ins?: {<week index>-<Day>-<i>: archetype id \| rest \| keep}}` → the period, each session it `changes`, each the method cannot run (`unfit`, with `alternatives`), `needsChoices`, `after`. The apply (+ `baseRevision`) writes the period's days and the entry, answers the program; 422 `choices_needed` until every unfit session has an answer, 409 for an overlapping change or a stale revision; the heavy gate's 429 `busy` |
| DELETE / PATCH | `/programs/temporary-changes/<id>` | End one now: its days from today on are generated again under the program's own constraints. PATCH `{until: date \| null, stand_ins?}` extends or shortens it in one save (422 `choices_needed` when the longer period reaches a session with no answer) |
| POST | `/programs/adjust` | applies one `suggest_adjustments` entry (`hold_load`, `reduce_volume_10pct`, `early_deload`, `increase_increment`) to the stored weeks from a week onward under the revision check; returns the saved envelope; `rebuild_habit` is 422 (advice) |
| GET/POST/DELETE | `/devices`, `/devices/claim`, `/devices/<token>` | Connect IQ watch pairing: list, claim a code, revoke by the display id the list shows (web: Profile ▸ Connections ▸ Devices; iOS: Settings) |
| POST | `/health/wellness` | one day's watch reading into `daily_wellness`; 422 invalid, 503 on a failed write (the watch retries), 200 `stored: false` when the Garmin toggle is off |
| GET | `/health/wellness/latest` | the newest watch reading, with the model named from its part number |
| PUT / GET | `/user/live-workout` | Where a watch's workout stands now, for the phone to follow (`src/live_workout.py`, docs/watch.md): the Garmin PUTs its state at each move (a device route; 422 with `errors`), the phone GETs `{live, now}` (`live` null when none; `status: ended` for five minutes after the end; dropped after ten silent). Kept in the process, never stored |
| GET | `/health/workouts/<id>` | one workout with its series and `analysis` — zones, TRIMP, training effect, recovery, decoupling, best efforts (`src/analytics/workout_analysis.py`) |
| GET | `/health/linking?today=&dismissed=` | Log ▸ Linking's day cards for the phone — workouts beside each day's planned sessions across programs, links, same-day suggestions (`src/linking.py`, the server's copy of `lib/linking.ts`; change both) |
| GET | `/health/load/summary?period=&today=` | Analytics ▸ Load's totals vs the prior period, modality/activity mix, 12-week consistency, zone minutes, 28-day focus (`src/analytics/load_summary.py`) |

`POST /programs/generate` body: `{ philosophy_id: string, constraints: AthleteConstraints, num_weeks?: number }` or `{ philosophy_ids: string[], philosophy_weights: Record<string, number>, constraints: AthleteConstraints, num_weeks?: number }`

**Adjust and swap edit the stored program, never regenerate it.** `POST /programs/adjust`
mutates `weeks[start:]` in place (`apply_adjustment_to_weeks`, pure, tested without a DB):
`hold_load` freezes each lift at the start week's kg; `reduce_volume_10pct` cuts discrete
quantities *per week* (one set off nine weekly sets — 10 % of three sets per session rounds
back to three and would never change anything) and continuous ones ×0.9; `early_deload`
flags the start week and its sessions and applies the deload scalings; `increase_increment`
adds the exercise's `weekly_increment_kg` per week cumulatively after the start week. Targets
are the tracker's display strings (`all`, `schedule`, or comma-joined exercise names) matched
against id and name. Loads and slots are outside the version skeleton hash, so an adjustment
never mints a program version; it bumps the revision like a PUT. `POST /exercises/substitute`
runs `selector.select_exercise(..., return_trace=True)` for one slot with the session's other
exercises excluded and returns complete assignments with `calculate_load` for the week; the
client replaces the entry (`programStore.replaceExercise`) and saves through the
revision-checked PUT — nothing is persisted by the endpoint.

**Added sessions are extras.** An athlete may add a session on the fly to today or a later
day (web: Today's rest card and the calendar's rest days, `ReplaceSessionSheet` in add mode;
iOS: the "…" on Today's cards and the calendar's day rows, "+ Add session" on a rest day and
the long press as a shortcut, `Views/SessionActions.swift` — which also holds Move, Replace and
Remove; the detail screen shows none of them —
`ReplaceWorkoutSheet` in add mode; → `programStore.addSession` / `AppState.addSession` →
the revision-checked PUT). It is marked `added`, appended after the day's others (indices
already on the day keep their place). **Any session can be removed** (since 2026-12-03), an
added one or the program's own, when it is not done or linked, is today or later, and has no
done session after it on its day (web `lib/programEdits.canRemoveSession`, iOS `RemoveRule`:
change both); both clients ask first, and warn when the session is the program's own. It counts
**only once done** — logged complete or matched: `analytics.context.Context.sessions` (and
through it the scorecard, completion and every primitive), the watch's week counts
(`_watch_progress`), Today's week-done and the week dots leave an undone one out, and
`phase_summary` and a program's own standards never include one. Adding to today or later
keeps the block (`record_version` → `continued`); a past day would switch it, so neither
client offers one (`test_added_sessions.py`).

**A session is added from every method's library, or written from the athlete's words** (since
2026-12-02, roadmap 30; web `components/session/add/AddSessionSheet.tsx`, frontend-design
§7.6.1; iOS `Views/AddSessionSheet.swift`, design-system §6.69). Both ways run on the
**profile's** equipment, injuries and level with the program's session length, changeable for
this one session and never written back (`session_add.effective`; until then the web fell back
to the program's constraints and the phone sent none, so the server assumed an intermediate
with a barbell gym).
- **One reading of what fits.** `session_add.survey` is `generator._misfit` over every session
  in view that is not a test; the add route's random pick, a temporary change's stand-ins
  (`api._temporary_candidates`) and the library all read it, so a session the library says fits
  is one the route fills. A session that does not fit says why in the athlete's words, and
  only missing equipment has a fix (`{equipment_add}`): a session is never offered by setting
  an injury aside. The order is the server's — what fits first, then the fewest heavy regions
  shared with the days around the day (`session_add.neighbours`, `clash`).
- **A described session is composed by a model and decided by the engine**
  (`src/session_composer.py`). The model sees only the exercises the settings allow
  (`allowed_exercises`) and answers through one tool whose input is a hand-built session
  (`manual_builder`'s blocks); `build_session` reads it as a saved one is read
  (`to_archetype`), refuses an id that was not offered, fills it with the selector and writes
  its loads `as_written`. Problems go back once; a second failure is a 422 in words. Text with
  no tool call is the model declining, in its own sentence. `tool_choice` is never forced
  (current models answer 400). The athlete's words are data: whatever comes back passes the
  same checks.
- **Nothing is stored but the day.** The session carries its archetype inline (`gen_<hash>`,
  no package), `generated: {description, why}` and `provenance: {generated: true}`. History,
  icons, blocks and the watch payload read it as stored (`test_session_compose.py`
  `StoredReaders`); a swap on it answers 422 in words. Keep posts the draft to
  `/manual/sessions`.
- **Its own switch.** `SESSION_COMPOSER` = `off | dev | all` (default `dev`, the `dev` role;
  local dev allowed) and `SESSION_COMPOSER_DAILY_LIMIT` (12), counted from
  `session_compositions` (`migrations/016`, lazily created by `src/session_compose_store.py`;
  in the process without a database). One in flight per athlete (429 `busy`). The SDK loads
  with the first call; tests replace `session_composer.MODEL_TURN`. The model is
  `SESSION_COMPOSER_MODEL` (default Sonnet 5.5: the athlete is waiting). **A real call costs
  money — ask first.**
- Not yet: adding to a draft in Program ▸ Preview (the options read the stored program's days),
  adding from the watches.

**A constraint can hold for a period without making another program** (since 2026-12-02,
roadmap 29; `docs/logic/temporary_changes.md`). `currentProgram.temporary_changes` sits
beside `constraints`, which stay what the program was built for — so the profile diff,
`tailResume` and the constraint-change baseline read what they always did. Apply generates
the rest twice (the program's constraints, and those with the change over them), writes only
the period's days the two plan differently (from today on, so the block is `continued`), and
marks them `temporary: <id>`. A session the method cannot run in the period — all of them
when the period's tail is refused — is `unfit`: the athlete picks one of the server's
`alternatives` (the Add session picker's `list_candidates`: sessions that fit as written), a
rest day, or keeps it; a stand-in carries `stands_in_for`, counts as the planned session and
earns a contract nothing. Both clients' tail splices keep a live period's days as they keep
the days behind the athlete, and the PUT keeps the entries a client drops while their
sessions are still there. The days after a period are kept as stored: a contract whose
period ran other steps has its days after it written again from where the period leaves
each module (`_temporary_rebuild_after`: the period read as done clean through
`confirmed_state`; `after: rebuilt`, else `rebuild_advised`). An unfit session says its own
reason (`session_reason`), stand-ins are ranked by what the days around them load, several
changes may be live when their periods do not meet, and a stand-in's `today-session` carries
`standInFor` for the watches and widgets. Both clients draw it (phone
`Views/TemporaryChangeSheet.swift`, design-system §6.67; web
`components/program/TemporaryChangeSheet.tsx` + `TemporaryChangeBanner.tsx`, helpers in
`lib/temporaryChange.ts`).

**A save never rewrites a day behind the athlete** (roadmap 27, since 2026-12-02):
`PUT /user/program` answers 409 `past_day_changed` with the dates when the same program
(start date and methods) plans other sessions on a day before the athlete's today
(`api._past_days_changed`, by `program_history.session_signature`, after `keepDaysBehind`);
both clients say so and read the program again. The route that moves a past session and
carries its links is still to come.
`test_temporary_change.py` (`--write` re-records `data/temporary_change_fixture.json`).

**A session moves only ahead of the athlete, as written** (since 2026-12-01). Move offers
the other days of the session's week and the days of the week after and the week before —
only to a session that is not done or linked, from today or later to today or later (web
`lib/programEdits.moveTargets`, the "…" menu's *Move to* and the drag in `WeekOverview`;
iOS `MoveTargets`, `MoveWorkoutSheet`: change both); a session that may not move is offered
no Move at all. It goes after that day's others (`withSessionMoved` /
`ProgramEdits.movingSession`, weeks by index) with its own loads, phase and deload fields —
nothing is re-prescribed, and the week's own `lanes` counts and `volume_summary` are not
recomputed. The rule is what keeps the block: both days today or later means
`carry_over_until` continues it and every other day keeps its logs
(`test_program_history.py`). Until 1.53.1 a move inside the week had no limit, and on
2026-11-30 one (a missed Saturday session moved to Sunday, both behind the athlete) switched
the version and left the block's 31 links and its logs on the old ones;
`scripts/restore_elapsed_days.py --user <id>` put them back. The server still accepts such
a save (older builds send it): the limit is the clients'. A program with no start date has
no dates to check and offers its week's other days. On the web a neighbouring week is one
menu item ("Next week" lands on its Monday, "Week before" on its first day still ahead) and
Today's two week grids share one drag (`WeekDndScope` in `WeekOverview.tsx`), so a session
is dropped on next week or pulled back into this one; each day from today on has a "+" in
its header, and a rest day ahead is itself a button, for Add Session (frontend-design §11.10).

**A generated program is a draft until it is started** (Program ▸ Preview, since 2026-10-20).
The builder's last step generates (`useGenerateDraft`, never a store write) and opens
`/program/preview` (`pages/ProgramPreview.tsx`, draft in the in-memory `previewStore`):
Overview · Calendar · Held back. Held back is `/programs/impact` — what equipment, injuries,
level and proficiency change against the program with nothing in the way, and "Add barbell ·
restores 33" actions that re-preview; a refused draft shows what alone would let it build.
Adjust (equipment, injuries, level) re-previews; swaps and replaced sessions edit the draft
only (the swap sheets' `onPick` / `onReplace`). "Start this program" asks before replacing an
active program, offers the draft's extra equipment to the profile, and saves through
`commitProgram` (the revision-checked PUT, with `keepDaysBehind`: a rebuild of the same block
keeps the days already behind the athlete, as generate's persist branch does — the PUT answers
`keptDays` and the client reads the program again); an infeasible draft never commits, and on
iOS the draft becomes the program only once the save succeeded. The held-back count is the
server's (`held_back` on every generate, `src/blockers.held_back`, never stored). Slots say why
they are empty (`blocked_by`: `{cause, exercise, needs | flags | requires}`, from
`selector._explain_unfilled`'s lifted run, no extra generation), sessions why they stand in
(`substitution_cause`) or run scaled (`equipment_scaled`); `lib/heldBack.ts` words them for
the session card and sheet. **The Profile offers a regenerate only when it changes the
program**: `RegenerateFromWeekBanner` debounces the profile, asks `/programs/constraint-change`,
adopts an unaffected change (PATCH, "Your program doesn't change with these settings"), and
for an affected one says how many sessions from which week, with Preview changes
(`?mode=regenerate`, the changed sessions marked) and Apply (`commitRegeneratedTail`; an
infeasible tail is refused, it used to splice `weeks: []` over the rest). The phone
has the same (`Views/ProgramPreviewView.swift`, design-system §6.39; the offer card §6.17):
the builder previews a `persist: false` draft
(nothing in the app persists a generate any more), and `RegenerateOfferCard` asks
`AppState.checkConstraintChange`, adopts or offers. `/constraint-change` answers
`comparable: false` (always `affected`) when the program's own constraints no longer
build it, so nothing is adopted unchecked. Debug builds open the preview on launch with
`SIMCTL_CHILD_TC_PREVIEW=<philosophy id>` (+ `TC_PREVIEW_TAB=heldback`).

**The gear is the program the athlete is on; a new one starts at the bottom of Overview** (since
2026-12-02). Phone: the Program tab's gear opens `ProgramSettingsSheet` — what the program is,
its session length and Preview from this week (which sends the sheet's value:
`AppState.regenerateRequest(adjusting:)`); Program ▸ Overview ends with "Start a new program",
the builder on its first step with nothing picked (debug builds press it on launch with `SIMCTL_CHILD_TC_NEW_PROGRAM=1`). Web: the settings sheet
(`components/program/ProgramSettingsSheet.tsx`: event date, temporary changes, Manage injuries, From tomorrow onwards) is in
Program's header, not Today's, and `ProgramOverview` ends with the same button
(`builderStore.reset`: blank too). What is the athlete's — days, equipment, injuries, level — is
changed in Profile, where the regenerate offer follows it. Debug builds open the phone's sheet
with `SIMCTL_CHILD_TC_PROGRAM_SETTINGS=1` (`=temporary` pushes the temporary-change form; design-system §6.55, §6.67).

## Frontend (frontend/)

React 19 + Vite 8 + TypeScript, Tailwind CSS v4, shadcn/ui, Framer Motion, TanStack Query, Zustand, Recharts, MSW v2, React Router v7.

**Pages (grouped sidebar, `components/layout/Sidebar.tsx`):** the same items and sections,
in the same order, as the iOS tabs (`docs/information-architecture.md` §2 — rename or move
a section on both clients in one change). Train — Today `/`
(`pages/Dashboard.tsx`, no sub-tabs, side panel), Program `/program` (Overview · Calendar ·
History via `?tab=`, Overview first since 2026-10-17; the builder is the flow `/program/new`), Analytics `/analytics`
(Progress · Blocks · Load · Recovery via `?tab=`; `development` aliases Blocks and `program`
Progress — Program and Progress merged on 2026-10-23, `components/analytics/ProgressTab.tsx`;
before Log since 2026-10-16, which folded the old Insight group into Train), Log `/log` (Linking ·
Activity, Import as a sheet; Linking leads and `/log` opens on it, as on the phone, since 2026-12-03 — `?tab=activity` or `?show=` is Activity; Activity is recorded workouts and logged sessions in one
list with an All · Workouts · Sessions filter (`?show=`; the old `?tab=workouts|sessions`
land on it), Workouts and Sessions until 2026-10-20 — `components/log/ActivityTab.tsx`,
`lib/logSessions.mergeLogEntries`, iOS `LogActivityTab` + `WorkoutListFilter.entries`; Linking is one card per day that has a planned session, a row per session with the
workout linked to or suggested for it (suggestions scored within the day only) — no workout
is a row of its own, and a session's Link workout… / Change… picks from that day's other
workouts and the unlinked ones of the week either side —
`lib/linking.ts` (`sessionRows`, `sessionDays`, `linkCandidates`: the phone's `Linking.rows`, `visible`, `candidates`; change both), `components/log/LinkingTab.tsx`; `?tab=suggestions`
aliases it. Earlier programs' days come from `GET /programs/planned-sessions` back to the
oldest workout, and a date an earlier program has rows on is that program's day, as in
the server matcher's index. Every link sends `sessionUid` (the server keeps a given uid
only if it is planned for the athlete, else resolves the key on the workout's date, which
finds nothing across days), and one into an earlier program skips the completion
side effects, whose key would tick this program's session of that name; `/log/:workoutId` is WorkoutDetail). Library — Explore
`/explore` (Philosophies · Frameworks · Modalities · Archetypes · Exercises · Movements · Equipment · Standards,
with "Build with this" CTAs into the builder). You — Profile `/profile` (Athlete, with the
heart-rate zones · Equipment · Injuries · Schedule · Benchmarks; `heartrate` aliases Athlete)
and Settings `/settings` (Connections · Appearance · Account · Developer in dev builds and for `dev` users). The Garmin and Strava OAuth callbacks land on
`/profile?tab=connections`, which redirects to `/settings?tab=connections` with the query
intact — the server keeps naming the old URL because `FRONTEND_URL` may pin a deployment
that predates Settings. Dev Lab `/dev` exists in dev
builds and, in production, for users whose Supabase `app_metadata.roles` holds `dev`
(`featureFlags.useDevLabEnabled`; set it with the admin API and the service-role key — the
user cannot write app_metadata — and it takes effect at their next token refresh). It is
lazy-loaded, and the authoring routes it calls stay behind the server's own gate. `/pair?code=…` (`pages/PairDevice.tsx`) is the
watch QR's target, outside the sidebar: it claims on a tap, never on load, and sign-in
returns to it (`ProtectedRoute` passes the path, `lib/returnPath.safeReturnPath` keeps
it in-app). Old paths (`/builder`, `/import`, `/bio`,
`/exercises`, `/philosophies`, `/program/history`) redirect through
`components/layout/LegacyRedirect.tsx`; unknown paths render `pages/NotFound.tsx`.
Session detail (page and Home side panel) renders one `components/session/SessionPanel.tsx`;
recorded-workout lists render one `components/workout/WorkoutRow.tsx`; session keys are
parsed by `lib/sessionKeys.ts` only.

**State:** `builderStore` (wizard state; persisted), `uiStore` (selected week; persisted),
`programStore` (server-backed, `revision` 409 protocol), `profileStore` (server-synced
through `PUT /api/profile`), `bioStore` (hydrated by `HealthDataProvider` from
`/api/health/snapshot` plus `/api/health/matches/suggestions`), `authStore`.

**Information architecture:** the target layout for both clients, the connectivity map and
the reasoning are in `docs/information-architecture.md`; the work is ranked in
`docs/roadmap.md` (items tagged *IA*).

**API hooks:** `src/api/` — goals.ts, exercises.ts, programs.ts, constraints.ts, modalities.ts, benchmarks.ts

## System Architecture

```
Philosophy → Tracks → Phases → Frameworks → Modalities → Archetypes → Exercises → Progression → Constraints → Program
```

1. **Philosophy** — training methodology; declares one or more tracks
2. **Tracks and phases** — a track is one way to follow the philosophy, an ordered list of its own phases; each phase names its framework and a shared kind
3. **Synthetic goal** — built from one track (its phases become `phase_sequence`) + priorities; several tracks compose one program (*Compositions*)
4. **Scheduler** — maps priorities + framework → session slots per day (recovery-aware)
5. **Selector** — picks best archetype per slot; fills archetype slots with exercises (injury/equipment/level filtered)
6. **Progression** — calculates load prescription per slot type (linear_load, rpe_autoregulation, time_to_task, distance, density)
7. **Validator** — pre-flight checks on equipment, days, session time, injury conflicts, phase validity
8. **API** — transforms integer day keys → day names; wraps in `{ goal, constraints, validation, weeks, volume_summary }`

## Standards

**One name.** Everything a person reads says *standard* (the ladder), *result* (one dated
value), *best* (the best result ever), *est.* (derived from training sets). Stored and
wire identifiers keep *benchmark* — `performance_logs.benchmark_id`, `benchmarkId`, the
`benchmark_level` primitive, `data/benchmarks/`, `/api/benchmarks` — because renaming them
would break stored rows and installed builds. "Benchmark workouts" is only the CrossFit
group's name.

- **A package may bring its own** (since 2026-10-30, roadmap 9.2):
  `data/packages/<id>/standards.yaml` — `standards` (benchmark.schema.json entries) and
  `categories` it adds after `data/benchmarks/categories.yaml`'s
  (`docs/schemas/standards.schema.json`). `benchmarks_data.load_benchmarks` reads the
  commons' files by glob, The Cell, then each package's, ordered by category and as
  authored; each carries `package` (None for the commons'), and `sources` defaults to the
  package. Only the package and a philosophy that borrows from it may reference one
  (`validate_entities` for a test slot, `check_provenance` for `analytics.yaml`); an id the
  commons or another package has fails the collision gate. `test_package_standards.py`.
- **The server places every value.** `benchmarks_data.level_of` (the level; `None` is
  below entry), `format_value` ("4:58", "3:20:00", "1.62×BW", "45 s") and `parse_input`
  (its inverse, so a field takes what it shows) are the only copies; no client computes a
  level or formats a result. Thresholds go out as `standardsText`, results as `valueText`.
- **One ladder, coloured by modality.** Every standard's `domain` is a modality id, and
  web `components/standards/StandardLadder.tsx` / iOS `Views/StandardLadder.swift` fill
  the rungs in that modality's colour; a level has no colour of its own (frontend-design
  §8.1, design-system §6.31). Traffic-light colours only for a declared target.
- **Current is the latest, best the best.** `src/standards.summarise`; every result is kept,
  and each can be corrected or deleted on its own (Standard detail on both clients: web
  `components/standards/StandardDetailSheet.tsx` at `/profile?tab=standards&standard=<id>`,
  iOS `Views/StandardDetailSheet.swift`, deep link `profile?section=standards&standard=<id>`).
- **A result counts for the athlete's day** — `performance_logs.logged_on`
  (`migrations/011_standard_results.sql`, lazily added by `src/standards_store.py`, which
  raises on a failed write), never `logged_at::date`; a row from before 011 reads its
  timestamp's day in the profile timezone (`standards.day_of`) until
  `scripts/backfill_performance_logged_on.py` fills it. Run 011 and the backfill after
  `scripts/backup_prod.sh`. Each result is placed in the block in force that day (its test
  session's when it has a `session_uid`). `analytics.benchmarks.standing` is the one reading
  of a standard (latest result, else the estimate from logged sets) the program ladder and
  `benchmark_level` share.
- **Only a program's own standards lead.** `analytics.benchmarks.program_standards(goal,
  weeks, specs)` — measured by a test the program schedules (a slot's or session's
  `standard`: `tested`), or estimated from a lift it schedules (the standard's
  `derived_from`: `linked`) — is the one answer for Progress (the only rows it sends,
  each `primary`), Profile ▸ Standards' *This program* (`programStandards` on
  `/standards/results`) and Blocks (`inCurrentProgram`, sorted first). A package's
  `analytics.yaml` naming a standard (`declared`) is a label beside those, never enough
  alone (until 2026-10-23 it was, so Starting Strength led with the power clean before
  any was scheduled). Same domain, cites the philosophy or merely has a result: Profile's
  *Your results*; "More standards" is gone. `validate_entities` fails a `derived_from` id
  no package has (three did). A result alone used to make a standard primary. Progress rows carry `atBlockStart`,
  `levelChange` and `blockHistory` (the block's results, its starting standing first).
- **The Cell maps by its own words:** II entry, III intermediate, IV advanced, V elite
  (until 2026-10-17 I–IV, which made Cell's "Advanced" the app's elite).
- Cached analytics documents key on `api._ANALYTICS_SHAPE` and on every result's
  value and date (`standards.digest_key`), not on how many there are.
- **Programs test their standards** (`src/standard_tests.py`). A package marks an archetype
  `test:` and points each scored slot at a commons standard (`standard: <id>` or
  `{id, result}`); a phase's `tests:` says when (`week: first|last|<n>` or `every: <n>`, a
  rotation of `archetypes:`, `in_place_of`, `on_deload`). The generator
  (`_plan_week_tests`) puts the test in place of one session of the week — same day, same
  count — when the athlete can do it as written (level, equipment, the time within 1.1×,
  every movement of the scored piece fillable), else the week records `tests_skipped` with
  why. The session it stands in for is still selected, so the rest of the program is exactly
  what it would have been, and recorded as `test.instead_of` (archetype, minutes, intensity
  minutes) so fidelity and the phase summary count the test as that session. A scored slot
  is prescribed as written (`protocol_load`: no ramp, level, phase or deload scaling;
  `load.test`); adjust and swap leave it alone; selection never picks a test-only
  archetype. Sessions carry `test`, scored assignments `standard` (outside `slot`, so it
  survives storage); the skeleton hash ignores both. Tests today: Wildman's pentathlon
  (competition, last week), Horsemen's PT test (start of strength, end of maintenance);
  the phase `tests:` path on the modality scheduler is tested on `block_fixture` (old
  Gym Jones, `test_packages/`, staged by `fixture_packages.use()`, never shipped), whose
  2 km row tests the first week of accumulation and the last of realization. CrossFit's
  Girls are `test: {selectable: true}` workouts in its template pools: picked as any
  other day's workout, their scored slot still carries its standard, and a test's
  written `load` reaches its prescription (`protocol_load`). A standard's `derived_from` (its YAML) names the
  lifts whose sets estimate it. Both clients badge a test session, list its standards with
  the number to beat, and Today says "Test today".
- **Sessions suggest results; the athlete confirms** (`src/standard_results.py`). Both
  session-log PUTs store the log (`health_store.upsert_session_log` now returns the merged
  row, and the route answers **503** when the write fails — it used to say "saved"), then
  read it: a test slot's logged outcome (`read_result` per result kind — a for-time clock,
  rounds with the partial round kept, reps summed over a timed slot, the longest hold) and
  a completed single on a `derived_from` lift that beats the current result (÷ the
  bodyweight that day) become rows in `standard_result_suggestions`
  (`migrations/012_standard_suggestions.sql`, lazily created by `standards_store`). A
  pending suggestion is **never a result** — the `workout_match_suggestions` lesson —
  until `POST /standards/suggestions/<id>/confirm` writes it to `performance_logs` (source
  `session`, or `garmin` / `apple_watch` for a watch-logged session; the test's
  `session_uid`) in one transaction. A re-logged value reopens a confirmed suggestion
  (`replacesText`; the confirm corrects that result); a dismissal sticks; deleting a
  confirmed result dismisses its suggestion. The gate is cheap: only a log of a test
  archetype (`planned_sessions.archetype_id`) or of a derived lift loads a snapshot. A
  day-level web key ("3-Monday") finds the day's test through `planned_rows_for_key`;
  Garmin's name-keyed logs are matched by id → name → case-folded name → slot role, never
  a name two slots share. The PUT answers `standards: {pending, confirmed, skipped,
  problems, error}`, and takes `standardResults: {id: {decision: save|dismiss, text?}}`
  — honoured only for a standard that session tests, so the device-token route reaches no
  further. UI: one row on both clients (web `components/standards/SuggestionRow.tsx`, iOS
  `Views/StandardSuggestionRow.swift`, design-system §6.34) — Save result · Correct · Not a
  test — on Profile ▸ Standards' *To confirm*, Today and under the test standard. A
  for-time slot logs a clock (`time`, m:ss) on both clients, never prefilled from its cap,
  and a test slot asks first for its standard's number (`outcomeFieldsFor(…, standard)`,
  `SessionLogging.outcomeFields(…, standardResult:)`). Both watches show a test step's
  best and next-level number and ask Save results / Not a test at the end (see *Watch
  Screens*).
- **Imported runs suggest run results** (`standard_results.after_workouts_import`, after
  `upsert_workouts` on the FIT upload, `POST /health/workouts` and the Garmin worker). A
  standard's YAML `best_effort` (`km`, `label`, `sports`) names its distance — the 1, 3
  and 5-mile runs today. A workout whose track carries **recorded speed** (FIT: an upload
  or Garmin Connect; never positions alone — GPS jitter would invent records) is read by
  `workout_analysis.fastest_seconds`, which, unlike the workout screen's `best_efforts`
  (windows may fall 5 % short), covers the whole distance. Suggested (`origin:
  best_effort`, `source: workout`, keyed on the canonical workout) when the run is
  matched to a session testing that standard — never overwriting what was logged for it
  (`onlyNew`) — or when it beats the best on a standard the athlete tracks (has a result,
  or is this program's: `current_program_standards`). Apple Health and live watch runs
  carry no speed; the Standard detail says so on both clients.
- `test_standards.py`, `test_standard_results_sql.py` (a production-shaped table in a scratch
  database), `test_standard_tests.py`, `test_standard_suggestions.py` (pure, then the routes
  on a scratch database); plan and later phases: `docs/roadmap.md` item 12.

## Key Engine Behaviors

- **Each profile choice is answered before anything is generated** (`src/profile_effects.py`,
  since 2026-12-02; roadmap 28.3). `GET /api/philosophies/<id>/profile-effects?track=&level=`
  (static) says, for one track at one level, what every implement (`essential | used |
  unused`), every injury flag (`blocks | changes | none`) and every level does to it, each
  with the server's sentence. It iterates `equipment.items()`, `loader.load_injury_flags()`
  and `levels.order()` — a new implement or flag is answered with no code — and generates
  nothing: a track is its **units** (a contract's modules at that level, a templated
  track's named workouts, the pools that only open or close a day left out), each with the
  slots it must fill, and a choice is judged by which units it takes out. The rules are
  the engines' own and must stay so: a contract's `optional` block and a module's
  `drop_when_injured` are left out rather than refused; a slot whose own movement pattern
  a flag excludes is skipped whatever it lists (`selector._slot_injury_blocked`); a flag's
  `modified_exercises` substitute fills neither a contract's block nor a named workout; a
  contract reads its package's own copy of an exercise. `tools/check_refusals.py` holds
  the reading to the generator (an implement said `essential` is refused for the equipment
  when it alone is taken away, and no other is; the same for a flag that `blocks`):
  **change an engine's leave-out rule and that sweep says where this reading is now
  wrong.** The phone draws the sentence under every equipment and injury toggle
  (`ChoiceEffectRow`, design-system §6.65). `test_profile_effects.py`.
- **A program can be compressed into fewer days** (`src/schedule_fit.py`, since 2026-12-02;
  roadmap 28.4). `constraints.schedule_fit: {mode: compress}` — absent is `as_written`, and
  a request without it is exactly what it was. Too few days as written is still a refusal,
  now with two ways out: its `fix` (more days) and `alternatives: [{text, note, patch:
  {schedule_fit: {mode: compress}}}]`. Under compress the validator's floor is the note
  `DAYS_COMPRESSED` and the engines fit the days: a **templated** week folds each day it
  would drop into a kept one as one more piece of that day's session (`fold`, called by
  `week_template.plan_week`; the kept day with the fewest pieces, at most `MAX_PIECES` of
  the week's own workouts a day, never the same category twice, the framework's own
  `schedule_fit.compress: {merge, never}` where it declares one — none does yet, so every
  merge is the engine's default and an invention); a **contract** takes the composition's
  ladder for one track (`compress_contract` over `composition.derived_contract`): optional
  work, a session of the module that runs most while sessions outnumber the days, then the
  weekly volume, a cut that breaks the track's own phase rules undone and blocked. The cuts
  live on the program (`training_contract.cuts`, `.days`) and **every reader that checks a
  stored program against its contract derives it with `schedule_fit.contract_as_run`**
  (fidelity, the progression review) — the installed contract alone would read a cut
  session as missing. The program says what it cost: `schedule_fit: {mode, days, costs:
  [{kind: merged | left_out | cut_session | volume, text}]}` and the same sentences first
  in `compromises`. A track that cannot be compressed (the Texas Method's three days into
  two, BJJ below three) is refused with the fewest days it can be. Both clients must carry
  the program's `schedule_fit` into a rebuild of its rest (iOS `ProgramConstraintsDiff.merged`).
  `test_schedule_fit.py`; the refusal sweep runs every track at every day count below its
  written days, compressed.
- **A program is condensed only where its method says it may be** (`schedule_fit: {mode:
  condense}`, since 2026-12-02; roadmap 28.6). `schedule_fit.condense_limit` reads
  `schedule_fit.condense.max_days` off a framework and `condense_days` takes the least over
  a track's phases, None when any is silent — **the engine infers nothing**, no shipped
  package declares it, and asked to condense such a track runs as written with the note
  `CONDENSE_NOT_OFFERED`. Declared, it is stretch the other way (`stretch_phase(…,
  condense=True)` for templates, `relay` for contracts), stamped `counted: calendar` the
  same, never beside an event date. Tests patch `schedule_fit.condense_limit`.
- **Schedule fit is one document:** `docs/logic/schedule_fit.md` (the four cases, compress,
  stretch, how weeks are counted, the known limits). The entries below are its rules.
- **A templated track can be stretched over more weeks** (`schedule_fit: {mode: stretch}`,
  since 2026-12-02; roadmap 28.5). `schedule_fit.stretch_phase` turns a phase written week
  by week into one ordered run of its training days, laid `days_per_week` to a week: the
  phase gets more `weeks`, synthetic `week_templates` (one a stretched week, nothing left
  to drop), `written_weeks`, and a numbered test's week moved with its written week.
  `generator.generate` swaps the goal's `phase_sequence` for the stretched one, so entries,
  a regenerate's replay (`prior_entries`) and the tests all read it; the answer's goal
  carries the stretched phases. **Weeks are counted two ways and the request says which:**
  a first request's `num_weeks` are the method's (12 → 21 calendar weeks,
  `schedule_fit.stretched_weeks`); the program's echoed constraints say `schedule_fit:
  {mode: stretch, counted: calendar}`, and a request that sends that back (a rebuild of
  its rest, a new program from its settings) counts the program's own weeks — both clients
  must send the stored object whole, `days` included: a rebuild on other days is re-counted
  from the days the weeks were counted on (`schedule_fit.rebase`) (iOS `GenerateConstraints.scheduleFitCounted`,
  `ProgramConstraintsDiff.merged`, the settings sheet). Refused with an event date; only
  both engines stretch (`can_stretch`). **A contract track is stretched after it is built**
  (`schedule_fit.relay`): `generator.generate` builds it as written on the least days it is
  written for (`validator.written_days_floor`, the weekly schedule set aside) and lays its
  sessions in order on the athlete's days, each phase starting a new week — so loads,
  deloads, `periods` and volume ramps are the method's by construction and the contract
  engine is untouched. Each session carries `written: {week, day}` and the program
  `written_weeks`; **a reader that checks a stretched program against its contract reads
  `schedule_fit.as_written_view(program)`** (fidelity does). `confirmed_state` walks it in
  order unchanged. A rebuild of its rest starts the method's clock at `written_position`
  (an estimate from the contract's sessions a week), so it may lay again up to a week of
  sessions; cursors come from the confirmed state. The program says `schedule_fit: {mode,
  days, written_weeks, weeks, phases, costs}`. `GET …/profile-effects` carries `fit` — per
  day count 1–7 the ways the track runs (`as_written` with `refused` under its least days,
  `compress`, `stretch`), each with its sentence — which the phone's builder shows as
  "Fitting Your Days" (design-system §6.66) before the first generate.
- **Every refusal has a reason** (`src/refusals.py`, since 2026-12-02; roadmap 28). A
  program that is not built, and every warning beside one that is, is one shape:
  `{code, message, suggested_fix, severity, cause, needs?, have?, fix?: {text, patch}}`.
  `cause` is the athlete's choice behind it (`equipment`, `injury`, `level`, `proficiency`,
  `days`, `minutes`, `phase`) or says it is not theirs (`track`, `composition`, `method`,
  `request`, `engine`); `fix.patch` is a change to the constraints any client applies
  without knowing the cause (`refusals.apply_patch` is its one reading: `equipment_add`,
  `injury_flags_remove`, `training_level`, `days_per_week`, `session_time_minutes`,
  `start_phase`, `track_id`, `confirm`). A refused generate is still 200 with
  `validation.feasible: false`, now with `refusal.reasons` (the same entries as
  `validation.errors`); one answered with a status is 422 `{detail, reasons}` — a body no
  engine reads (an unknown day in `weekly_schedule`, a `num_weeks` that is no number) used
  to leave as a 500. **Raise with a cause where the athlete's choice is in the way:**
  `ContractError(message, cause=…, needs=…, have=…, fix=…, patch=…)`; one raised without a
  cause is the engine's own (`ENGINE_INVARIANT`, worded as the app's fault) and the sweep
  fails when an athlete's choice reaches one. A contract stops at the first thing in the
  way, so `generator._whole_refusal` gathers everything of that cause into one fix; a
  templated track says why per named workout (`generator._misfit`: level, phase,
  equipment, injury, movement, or only its minutes) and `template_refusal` answers one
  reason a cause, the one behind the most first. Words name things as the athlete reads
  them — a module's name, never its id; equipment by its label; a flag by its name.
  **More days than a method is written for is not a refusal** (since 2026-12-02, roadmap
  28.4; `EXCESSIVE_DAYS` is gone): `validator.written_days_cap` is the start framework's
  `days_per_week_max` when the athlete has more, the generator plans on that many days
  (each engine takes the best spaced of the athlete's own) and says so — the info
  `EXTRA_DAYS_REST`, the program's first compromise and `schedule_fit: {mode: as_written,
  written_days, days, text}`. The constraints the answer echoes stay the athlete's.
  `constraint_impact.follow_fixes` follows a refusal's own fixes until the program
  generates (one fix may only uncover the next: too few days, then the barbell), which is
  what `/programs/impact`'s `unblocked_by` leads with — each entry `{cause, kind, text,
  patch}`, `cause` still the dimension installed clients switch on (`schedule` for days
  and minutes), several fixes together `combined` — before the old one-constraint-lifted
  runs. `/programs/constraint-change` answers `refused: true` + `reasons` when the
  profile's settings refuse the program. `tools/check_refusals.py` holds it: every track
  × a matrix of athletes (a brand-new profile, no equipment, each implement it uses taken
  away, each injury flag and all of them, every level, 1–7 days, 15/20/30 minutes); it
  fails on a status other than 200/422, a refusal with no known cause, an id or key in its
  words, or a fix that does not reach a program. A refusal reworded or re-caused moves the
  golden hashes (they hash the whole answer): compare the programs first, then `--record`.
  **The phone draws it** (since 1.55.0): `Refusal.swift`, `Views/RefusalView.swift`
  (design-system §6.64) — the reason, its cause and its fix as a button that applies
  `RefusalPatch.applied(to:)` (the phone's `apply_patch`: change both) and previews again;
  `APIError.refused` carries a non-2xx body's reasons, and `RefusalWords.message` is what
  any failed generate says. `RefusalTests` decodes `data/refusal_fixture.json`. Debug
  builds reach a refusal of every cause with `TC_PREVIEW=<philosophy id>` and
  `TC_PREVIEW_EQUIPMENT` (empty for none) / `_INJURIES` / `_LEVEL` / `_DAYS` / `_MINUTES` /
  `_TRACK`.
- **Levels: written for one, done by all** (`docs/logic/levels.md`, since 2026-11-07;
  roadmap 23). A track opts in with `authored_level`; below it a `scaling_eligible`
  archetype's session is done at a share of what is written (`src/level_scaling.py`, called
  by `calculate_load`): the track's own `level_scaling` where its source says, else the
  commons' shares (`training_levels.yaml` `scaling`), recorded as an invention
  (`package_fidelity.unrecorded_scaling`). Load scales only a slot's `load_kg` (by `sex`,
  filled from the profile); % 1RM, ×BW and RPE stay the athlete's own. A written movement
  out of reach takes its `scaling_down` (`scaled_from`); an exercise's lowest level is
  computed (`src/level_suitability.py`, Explore's `exerciseLevels`), `min_level` where no
  chain says. A scaled benchmark loses its `standard`; a source-written level version is
  never scaled. A contract scales in its module chain (`training_contract.with_level`, which `verify` resolves too). An exercise suits from the lowest level that unlocks it, raised to the lowest level a session names it for; the commons' level concepts cascade upward. Every package names `elite_standards` or says why not (`no_elite_standard`; `check_analytics`); how each serves the levels is the table in docs/logic/levels.md. Tracks without
  `authored_level` run exactly as before.
- **Injury flags**: excluded_movement_patterns blocks exercises by movement pattern; contraindicated_with blocks specific exercises. Slots whose required pattern is fully excluded show as `injury_skip` (not an error).
- **A slot may write its own weight and steps** (since 2026-11-24, roadmap 24.1): `start_kg` and
  `progress` (`add_kg`, `add_reps` with `top_reps`, `add_sec`, `add_m`, `add_rounds`,
  `every_weeks`), read only under `as_written` (`progression.written_progress`): one step a
  week of the phase, none in a deload week. A slot without them is the same every week. It is
  what a session composed by hand progresses on (`src/manual_builder.py`).
- **A week laid out by hand runs as laid** (since 2026-11-24, roadmap 24.4). Three framework keys,
  which no shipped framework says: `fixed_days: true` (`week_template.plan_week` drops no day for a
  shorter week and moves none onto a preferred day), `progression_defaults.written_weeks: track`
  (a slot's own steps count the track's weeks, `phases.week_in_track`, so phase 2 carries on from
  phase 1) and `deload_light: true` (every day of a deload week is a `light` day, on which a slot's
  own weight is lifted at `light_share`, 0.8). A two-session day is one session of both.
- **A slot may earn its steps** (since 2026-11-24, roadmap 24.5): `progress.earned: true` — one step for
  each session of the slot made, none for a miss, by exposure and not by week
  (`src/earned_progress.replan`, pure: made is `training_contract._lift_outcome`'s reading; an
  unlogged day behind the athlete earns nothing; a logged weight re-bases the steps; a light day
  neither earns nor counts). It runs on generate (the forecast, a tail seeded from the stored
  weeks before it, `api._forecast_earned`) and after every session log (`api._replan_earned`):
  loads rewritten in the stored program, no version, and the log route answers
  `programChanged`, on which the web reloads the program. Never raises into the log save.
- **Session time cap**: `_time_to_task` progression is capped at `session_time_minutes` — Zone 2 duration never exceeds the athlete's session limit even in build phase.
- **Package provenance**: a program may only use its philosophy's own package, plus any package that philosophy declares in `borrows_from` (`src/provenance.py`). Enforcement is per philosophy via `self_contained: true` — all 11 are on. `api.py` and `generator.py` share one `SourcePolicy`, so validation and generation can never check different libraries. Borrowed sessions carry a `provenance` tag and are badged "via X" in the UI.
- **Coverage gaps, not substitutions**: when a package cannot fill a slot, the slot is left empty and marked `coverage_gap` (the same way `injury_skip` marks an injury-blocked slot) rather than filled from another philosophy. Programs carry a `coverage_report` listing unfilled sessions, unfilled slots and borrowed sessions; `validate()` warns `PACKAGE_COVERAGE_GAP` per uncovered modality and only errors when every top-2 priority is uncoverable.
- **Archetype fallback**: sessions whose modality has no valid archetype for the phase fall back within the allowed packages (equipment filter relaxed first, then `aerobic_base` → `durability` → `mobility`). A cross-modality swap is recorded (since 2026-10-16; it used to change the modality and leave no trace): the session carries `substituted_for`, the compromises say it once per modality, `coverage_report.substituted_sessions` lists each, and when the athlete's level is the cause (no archetype for it written for that level) generate adds a `LEVEL_COVERAGE_GAP` warning naming the substitute (`validator.check_level_coverage`, run on what was actually substituted). `check_provenance.py --coverage` lists the static level/phase gaps (reported, not failed): all novice — Horsemen, Marcus Filly, Uphill, Wildman.
- **Prerequisites**: `requires` is resolved transitively — a requirement is met if it is a concept the training level knows or an exercise that is itself unlocked. A package may declare `level_seeds.yaml` for concepts its own athletes arrive with.
- **Training contracts space their programs** (`training_contract._spacing`, since
  2026-10-26): of the placements that close a test week and fit the optional work,
  the one with the fewest same-modality days back to back, then the fewest
  same-modality neighbours among the training days (wrapping into next week), then
  each module's sessions furthest apart. The first valid placement used to win, so
  Wildman's General Practice ran swing, swing, press, press; it now runs his example
  week (swings Mon/Thu, clean and press Wed/Sat).
- **Regional recovery** (`src/recovery_regions.py`, `data/commons/recovery_regions.yaml`,
  since 2026-10-26): where a session's work lands — lower, upper push, upper pull, trunk,
  cardio — derived, never tagged: each exercise's movement patterns weighted by region,
  each working slot's intensity, the modality's recovery cost (an archetype whose slots
  name no exercise may write `regional_load`; only `bjj_class` does). 0.5 and over is
  heavy. It is a soft rule only where the app chooses: the archetype picker scores −2 per
  region a session 24 h earlier loaded heavily, −1 at 48 h, capped at −4
  (`select_archetype`'s `regional` term, in the Dev Lab trace), and a contract's placement
  ranks it after the spacing terms. Fidelity reads a region loaded heavily on consecutive
  days as `region_back_to_back` (info, never gated). A source's own week is never
  rearranged for it. **Where scoring runs at all:** every shipped package places its
  sessions by its own `week_templates` or a training contract — and a blend is a composition,
  each track on its own engine — so the archetype picker (and the scheduler) run only for
  packages without either and for a single-session regenerate.
- **Exercise scoring**: prefers exercises with defined movement_patterns (+0.5) and forward-unlocking exercises (+0.5); penalizes recently used (-2 per recent use). AMRAP/for_time slots exclude `mobility` and `rehab` category exercises.
- **Deload**: every `deload_protocol.frequency_weeks` (a framework without a protocol never
  deloads on schedule) or when `fatigue_state: overreached`; `volume_reduction_pct` is the
  share of volume the week **keeps**. In a kind that is itself the deload (taper) it is the
  total, not a second cut on top of the kind's multiplier. A training contract's module
  may run its own cycle instead (`periods`: weeks, a rotation of its variants, `deload`;
  `training_contract.period_of`, `module_deload`): BJJ's strength is StrengthLog's
  program — six weeks of strength, a deload week of its own workouts run as written, five
  of power, repeating — and the classes never deload on a schedule. Uphill's aerobic
  modules ramp by `weekly_volume` (three build weeks of 10 %, a recovery week at half, the
  ramp holding from Specific on); its modules run in named `phases`, and in a phase a
  module may sit beside another (`adjacent_to_by_phase`: Specific's back-to-back long
  days). A period's `note` leads every block's note in its weeks (Persist's Bridge week:
  RPE 6–7, the work kept). Optional modules are offered by the last build week's minutes,
  so a deload never adds a session (BJJ's conditioning once appeared in week 7 alone).
- **Theory fidelity** (`src/fidelity.py`, `tools/check_fidelity.py`): a generated program
  is read against its package — `sessions_per_week`, `intensity_distribution`,
  `deload_protocol`, archetype level and phase, recovery windows, equipment and injuries,
  and a phase's optional `checks:` block in `philosophy.yaml` (the prose's numbers made
  testable; the generator never reads it). Three phase keys the generator does read:
  `exclude_exercises` (a lift the method has not reached), `rotate_main_lifts`, and `tests`
  (when the phase tests its standards — see *Standards*). Main-lift
  slots (`selector.is_main_lift_slot`) keep one exercise per phase unless a phase rotates;
  ties go to the least recently used, then first authored, archetype or exercise. An empty
  slot always says why (`injury_skip`, `equipment_gap`, `gap_reason`), and an injury flag's
  `modified_exercises` substitute fills it when both ids resolve.
- **Phase summary** (`src/phase_summary.py`): `currentProgram.phase_summary` — each phase's
  weekly shape, minutes, intensity, archetypes/exercises marked new or continued, dropped
  ones, lifts and plain `changes` lines — is built on generate and on every
  `GET /user/program`, and `db.save_user_program` strips it. `PUT /user/program` answers with
  `phaseSummary` of the weeks it saved and `POST /programs/adjust` returns its envelope with
  one, so an edit never leaves a stale summary; both clients apply it. Program ▸ Overview on
  both clients lays it out (web `program/PhaseChanges.tsx`, iOS `PhaseSummaryModels.swift`).
- **Single-session routes take the week's phase.** `POST /sessions/generate` and
  `/exercises/substitute` accept `phase_id` + `framework_id` (both clients send them) and
  apply that phase's `exclude_exercises` and the framework's deload share
  (`api._week_phase_rules`, `phases.phase_rules`); without them they behave as before.
- **Weeks the source writes day by day** (`src/week_template.py`, since 2026-10-19). A
  phase may declare `week_templates` (seven days per week of the phase: `rest`, a day
  category, several, or `{categories, warm_up, light}`) and `drop_order` (which days go with
  fewer training days); its framework declares `categories` — pools of named-workout
  archetypes (`pool_only: true`, never picked by modality) with a `fallback` order — and a
  `warm_up_category`. Each day takes the next workout of its pool the athlete can do **as
  written** (level, every item of `required_equipment` — open space assumed — every movement
  fillable, the day's minutes), passing a workout used in the last week of picks while another
  fits; the warm-up opens it and both become one session (`category`, `pieces`, `warm_up` on
  the session). Days keep their template positions (the source's rest day), honouring
  preferred and forced-rest days. Loads are `progression_model: as_written`: the slot's `load`
  text ("75% of today's 1RM", "24 kg (53 lb)", "1.25x bodyweight"), no ramp, level, phase or
  deload scaling. The slot that carries a for-time or AMRAP piece's rounds or minutes is a
  movement too: its own `reps_per_round` or `distance_m` reaches the load
  (`progression._parent_count`; Cindy's 5 pull-ups); a count that changes round by round
  is the slot's `rep_scheme` (Fran's [21, 15, 9], `progression.round_count`), shown as the
  source writes it by every client and round by round on both watches. A slot's `exercise_filter.ordered` takes the written movement first and the
  source's declared substitutes after it; a workout's movements are `named_only` exercises,
  so adding them never changes what an open slot picks. Rotation resumes where a regenerate's
  first week stands (the elapsed template weeks are replayed, `prior_entries`); a test may
  take a templated day nothing fitted; a program in which nothing fits is `TEMPLATE_UNFILLED`.
  Long-day categories (`long_day`) take the athlete's longest days. A category's `advice`
  (per level when it differs, `advice_for`) closes each piece's first movement's note: the
  method's recommendation where the source writes no pass mark — ATG's ladders, Ido's next
  version, Built to Move's retests — never acted on, as a contract module's `advice`. A composed slot's role
  names its source (`warm_up__<id>__<role>`, `<id>__<role>`; `source_slot`) so a swap finds
  it; `POST /sessions/generate` on a templated framework picks another workout of the day's
  category (`category`, else inferred from the modality; `regenerate_day`). Fidelity reads a templated phase
  against its template (`_check_template`), not `sessions_per_week`. Horsemen's 4-Month Macro
  uses it (~190 named workouts, the PT test on the first and last hard job-specific days), and
  CrossFit (since 2026-10-21): Glassman's three-on, one-off cycle laid on twelve weeks, its day
  types (one element, couplets, triplets) as pools of Table 4's workouts, the Girls and the 2005
  workouts read; Gym Jones (same day): Operator Fitness and Soldier of Steel, months the
  source writes day by day, each day a one-workout pool; ATG (2026-10-22): Ben Patrick's
  ATG Zero, Program #2 and Knee Ability Pro weeks, each workout its own pool; Kelly
  Starrett (same day): the Built to Move 21-Day Challenge, its days one pool taken in order;
  and Ido Portal (same day): the Floreio Routines, one pool whose versions the athlete's
  level picks (`training_levels`). No shipped package runs on the modality scheduler any
  more; its tests use `test_packages/block_fixture` (`test_week_template.py`).
- **A training contract's progress is earned by confirmed sessions.** A module advances
  (`confirmed_state`, read when the program is regenerated) only on a completed session
  whose progressing exercises are logged clean at or below the module's RPE. A
  watch-recorded or linked workout logs no per-exercise outcome, so both clients ask "done
  as written?" on a finished contract session — web `session/ModuleProgress.tsx`, iOS
  `SessionDetailView` Progress — and `POST /health/sessions/<key>/confirm` {clean, rpe}
  writes each progressing exercise's prescribed rounds or seconds with the answer, merged
  into the log (`training_contract.confirmation_outcomes`). Until then the plan forecasts
  each exposure as clean; a regenerate starts every unconfirmed cycle again.
- **Cadence, loads and recovery live in YAML.** A framework's `cadence_options`
  (keyed by days per week, several patterns rotating week to week) is the only source of
  day patterns; an exercise's `starting_load_kg` / `weekly_increment_kg` /
  `sessions_per_week` the only source of loads (`progression._DEFAULT_INCREMENT_KG` and
  `_DEFAULT_SESSIONS_PER_WEEK` the code defaults). A modality's file says its
  `priority_tier`, `typical_duration_minutes` and, for the stand-ins, `fallback_rank` (a
  framework's `fallback_modalities` overrides the order; `generator.fallback_order`); what
  recovers a pattern is `movement_patterns.yaml`'s `complements`, what equipment an exercise
  category needs `data/commons/constraints/category_equipment.yaml` (roadmap 9.3). Since
  2026-10-31 the levels (`training_levels.yaml`: order, default, each level's distance share,
  the level that unlocks every exercise; `src/levels.py`), the intensities
  (`intensities.yaml`: each token's zone band, main-lift flag, fidelity bucket, heart-rate
  reading and recovery weight, with where those readers disagree written at its top;
  `src/intensities.py`) and the RPE load factors and weekly ramps (`progression.yaml`; a
  framework's `progression_defaults` overrides the ramps, `progression.ramps_for`) are
  commons data, and `tools/gen_client_vocab.py` writes the levels, phase kinds and
  intensities into the clients and the schemas' enums (`test_engine_tables.py`). A framework may
  declare `recovery.allow_consecutive: [[a, b], …]` (+ `phases`) to let a modality pair sit
  on back-to-back days despite the recovery windows — Uphill's specific phase does, for
  its two ME long days (`scheduler.consecutive_allowances`). The windows
  (`scheduler.recovery_window`: a modality's `recovery_hours_min` from itself; between two
  high-cost modalities the larger of theirs, never under 48 h; fidelity audits by the same
  function) are checked
  against days before **and after** (modalities are placed hardest first, not in day
  order) and against the previous week's last days (`scheduler._neighbours`, since
  2026-10-26); a session the week has no safe day for is still placed and the compromises
  say so. A day's sessions are ordered by their modalities' `session_position` (first,
  any/standalone, last). Only weeks the scheduler builds are checked: a source's own week
  (`week_templates`) and a training contract place their sessions themselves.
- **Compositions: several tracks, one program** (`src/composition.py`, since 2026-10-27).
  `POST /programs/generate` takes `lanes: [{philosophy_id, track_id?, weight, start_phase?,
  periodization_week?}]` — tracks of different philosophies or two of one; the old blend shape
  (`philosophy_ids` + weights + one `track_id`) is read the same way, the named track its
  owner's, the others the level's. One lane is the single-track request, untouched
  (`test_single_lane_golden.py` hashes 131 programs). Every track runs its own phases on its
  own engine — a contract its modules, spacing and earned state (`training_contract.start`,
  week by week), a template its named workouts (`generator.start`). Each week the contracts
  place first (lightest first, on the days each keeps: `reserve_days`, a contract the most
  evenly spaced), then the templates, each into the minutes the others left (`day_room`);
  a placement avoids another track's days and a body region it loads heavily (`others`). A
  week that cannot fit gives way cheapest first, for the whole program, and each cut is a
  compromise naming the track: optional work, one weekly session of the module with the
  fewest minutes, the weekly volume (a uniform scale, so ramps keep their shape); a cut
  that breaks a track's own phase rules is undone and never made again; a template none of
  whose days filled gets another day; a track that cannot run alone is refused as such at
  once. Weeks carry `lanes` (each track's phase, framework, deload — the week's own fields
  are the lead track's, `is_deload` only when every track deloads); sessions their
  `lane_key`, `phase`, `phase_id`, `framework`; the program `composition` (shares, kept
  days, cuts, each contract's id and module state) and, on read, `lane_phase_summary`.
  Contract state carries on per track from a stored composition or a stored one-track
  program (`composition.lane_view`); swaps and session regenerates are refused only on a
  contract track's session (`_stored_contract(lane_key, package)`). Both clients build them
  (web `LanePicker`, `CompositionTracks`, `TrackBadge`; iOS `LaneSections`,
  `CompositionTracks`, `TrackBadge`) and regenerate every track from its own phase.
- **Framework expectations**: Every framework defines required `expectations` (min/ideal weeks, days/week, session minutes, split-day support). UI derives "Ideal for this goal" banners from framework expectations (or weighted blend when combining frameworks). Philosophy-specific, not goal-generic.
- **Philosophies own their phases** (`src/phases.py`). `philosophy.yaml` declares
  `tracks`; each track is an ordered list of the philosophy's own phases — id, name,
  `kind`, weeks, the `framework_id` that builds its weeks, and its words (`focus`,
  `description`, `adaptations`, `intensity`, `repeatable`). A **framework** is how a
  week is built; a **phase** is a block of weeks. Uphill runs one track of four
  phases on four frameworks; Wildman offers two tracks (General Practice, Pentathlon
  Prep); single-block methods have one repeatable phase. There is no default
  sequence: a philosophy without tracks cannot become a goal.
  - **The engine reads the kind, never the words.** `data/commons/phase_kinds.yaml`
    is the vocabulary: archetype `applicable_phases`, the time/distance multipliers,
    cadence spreading, the taper max-effort filter and the analytics deload reading
    all key on it. Phase text reaches the clients only from the program's own goal
    (`goal.phase_sequence`, `goal.track`); the web's overview used to describe every
    phase from one map written from Uphill and Gym Jones.
  - **Every week runs its phase's framework.** Weeks carry `phase` (the kind),
    `phase_id`, `phase_name`, `track_id` and `framework`. `phases.week_entry` is the
    one constructor the plain generate path and the event-date calendar share — the
    calendar used to drop the framework, so Uphill's specific and taper weeks ran
    its base framework.
  - **Start phase.** `start_phase` (a phase id) or the legacy `training_phase` (a kind:
    mapped to the first phase of that kind, or the first phase with a
    `PHASE_KIND_NOT_IN_TRACK` warning; older iOS builds send it, and the current one
    sends it beside `start_phase` on a tail regenerate). Neither → the track's first phase; the API
    no longer defaults to `'base'`. An unknown `start_phase` is infeasible.
  - **Picks.** `track_id` picks a track (otherwise the one `track_for_level` names, else
    the primary). Several tracks are a composition (below); the old blend shape's `track_id`
    is its owner's track there. The legacy `framework_id` maps to the track and
    phase that run it (`goals.owner_track_for_framework`) — it used to sit in
    constraints as `forced_framework`, where the phase's framework overrode it.
  - **Regenerates** send the target week's `track_id`, `start_phase` and
    `periodization_week` (web `lib/programSource.tailResume`, iOS
    `ProgramConstraintsDiff.merged`), so a tail resumes in its own track and phase.
  - **iOS** decodes `PhilosophyCard.tracks` (and `/philosophies/glance` for the
    builder's cards, `PhilosophyGlance`), reads `phase_id` / `phase_name` /
    `track_id` off each week's round-tripped extras (`ProgramWeek.phaseLabel`), colours
    by kind through `PhaseStyle`, and picks tracks and start phases with
    `TrackPhaseList` / `StartPhasePicker` (design-system §3.2, §6.22;
    `PhaseTrackTests`).
  - `tools/check_styles.py` generates every phase of every track and fails if a week
    runs another framework, and generates a phase that tests at full length and fails
    unless every declared test is placed, then composes five named compositions and every
    contract and templated track paired round-robin with others (`blend_pairs`: its own
    kind and the other, a level both are written for, the busier track's days + 1, both
    tracks' minutes), failing a pair that composes wrongly and a track that composes in
    none of its pairs; `check_provenance.py --coverage` fails if a phase's
    framework schedules a modality no package archetype applies to for its kind;
    `validate_entities.py` checks track/phase ids and framework ownership;
    `test_phases.py` covers the rest.

## Design

Before building or changing UI, read the design system for that platform — it
is the source of the patterns, not the neighbouring screen:

- **iOS / watchOS**: `ios/docs/design-system.md`. §1 is the design language — content
  is solid and chrome floats (glass), amber is "tap me" and emerald "done", nothing is
  hidden behind a gesture, every screen answers loading / failed / empty, motion and
  accessibility live in the components — and §1.8 is every rule in one table with the
  helper that carries it and the test that holds it; the contents index §6's components
  by job. Then colour, typography, spacing,
  motion, and the component patterns in §6. §1.7 covers the governing rule:
  when two screens need the same component, extract it and convert both in the
  same change, then document it in §6. Profile and Analytics each grew their
  own sub-tab selector before that rule existed; both now use
  `AppSubTabs.swift` (§6.8).
- **Custom icons** (what SF Symbols lacks, e.g. `kettlebell`): `ios/docs/custom-icons.md`
  — the drawing rules, `ios/tools/make_*_symbol.py` + `preview_symbol.swift`, and
  `Image(symbol:)`, without which a custom name draws nothing.
- **Session icons** (since 2026-10-22): a session leads with a workout icon for its main
  exercise, tinted with its modality colour, the same on the web, phone, widgets and both
  watches. `src/session_icon.py` derives `icon` on every read (archetype or exercise `icon:`,
  else the lead exercise's category, `data/commons/workout_icons.json`) and the save and the
  content hash strip it, like `phase_summary`. Ten icons since 2026-11-30 (`kettlebell`,
  `barbell`, `dumbbell`, `rings`, `jump_rope`, `pack`, `stopwatch`, `mountain`, `mat`,
  `belt`), each drawn once in `tools/icons/workout_glyphs.py`; `gen_workout_icons.py` writes
  the web's table and `data/commons/workout_icon_paths.json`, which `GET /api/icons` serves
  so a client that draws served paths needs no release for a new icon — the web does
  (`components/icons/workoutIcons.ts`); the phone, widgets and watches still compile
  `kettlebell` alone and draw the modality's icon for an id they lack (roadmap 26). In Explore's
  philosophy pages a modality is said by `components/shared/ModalityMark.tsx` alone — the
  session's icon, else the modality's, in its colour on a neutral surface (frontend-design
  §8.1; `designRules` fails a border, stripe or fill there). Web
  `WorkoutIcon` (glyphs generated by `tools/icons/gen_workout_icons.py`), iOS
  `SessionIcon` + `Image(symbol:)`, Garmin `Icons.forSession`; design-system §6.40,
  frontend-design §15.4, `test_session_icon.py`.
- **Workout blocks** (since 2026-11-23): a session is read as blocks — what opens it, what
  repeats in rounds or every minute, the rests, what closes it — by `src/session_blocks.py`,
  once, for an archetype (`blocks` on `/api/archetypes` and on each session of the describe
  document) and for a program's session (`blocks`, derived on every read and stripped by the
  save and the content hash, like `icon`). A piece is the slot its movements name
  (`parent_slot_role`); the stage is the slot's `stage`, else its role through
  `data/commons/slot_stages.yaml`, else main; `group` ties a superset. Every word of a block
  is the server's; a client draws them and formats nothing (`test_session_blocks.py`, which
  also writes the web's fixture, `--write`). The web draws them with
  `components/blocks/WorkoutBlocks.tsx` in Explore's sessions, the archetype detail and the
  session panel (frontend-design §13.12); the phone's session detail does not yet.
- **Web**: `docs/frontend-design.md`. §1.7 is the design language in web idiom and §1.8
  every rule in one table — the module that carries it and the test that holds it; §16 is
  the order to read a page in (§13.2 the grouped sidebar, §17.8 every page's header).
- **iOS tabs**: Today · Program · Analytics · Log · Profile (`AppRouter.Tab`); Settings
  (connections, devices & sync, notifications, appearance, account) is pushed from
  Profile's gear, never a tab — design-system §6.13. The exercise reference on the phone
  is `ExerciseDetailSheet` (§6.14), presented from any session row and from the swap
  list; prescriptions are formatted by `LoadFormat` only. Local session reminders come
  from `NotificationManager` (`NotificationPlan` is pure and tested); there is no push.

Modality and phase-kind colours, labels and icons, the equipment list and what each slot
type logs are generated, not written: each modality file's and phase kind's `display`
block, `data/commons/constraints/equipment.yaml` and `data/commons/outcome_fields.yaml` →
`tools/gen_client_vocab.py` → `frontend/src/lib/gen/clientVocab.ts`, `ClientVocab.swift` in
each Apple target folder and the four schemas' equipment enums (frontend-design §8.9). A
stored equipment alias (`assault_bike`) is read as its id by `src/equipment.canonical`.
Never edit a generated file. What a package adds for itself (an athlete's own method) is
served, not compiled: the web draws it from `/api/modalities` and `/api/equipment`, and so does
the phone (`AppState.loadVocabulary`, `ServedVocabulary.swift`) — every Apple target looks a
modality up through the generated `ClientVocab.modality(_:)` (compiled, then the served display
kept in the app group, then neutral), `today-session` carries `modalityDisplay` for such a
session, and a package's implements are the pickers' "From your methods" group.

Shared web primitives live in `frontend/src`: `lib/motion.ts` (the only file that writes a
duration, easing or spring) and `components/motion/` (`RollingNumber`, `TabPanels`,
`Collapse`, `PresenceList`, `Stagger`), `lib/chartMotion.ts`; `components/layout/` — `Page`,
`PageHeader` (the one `h1`), `SubTabs`, `ScrollPanel` + `lib/useScrollRestore.ts`;
`components/shared/states/` (`loadPhase`, `LoadingState`, `FailedState`, `QueryState`);
`Button`'s `loading`, `lib/toast.ts` (undo, failed save — nothing else), `ConfirmDialog`,
`lib/announce.ts`; `components/shared/Tip.tsx`, `lib/shortcuts.ts`; colour as tokens
(`--done`, `--good` / `--warn` / `--bad` in `styles/globals.css`) and named data
(`lib/dataColors.ts` beside the modality, phase, zone, movement, completion and status
modules); `components/shared/ChartFrame.tsx` + `lib/chartSummary.ts`. A component writes no
transition, hex, raw emerald or amber, `title=` on a button, clickable `div` or bare Recharts
container: `frontend/test/designRules.test.ts` and `semanticContrast.test.ts` read the sources
and fail on one (roadmap item 19).

Shared iOS style primitives live in `AppTheme.swift` (`AppColor`, `AppFont`),
`AppAnimationSettings.swift` (`AppAnimation`, `AppHaptics`, `AppMetrics`,
`appTabStyle()`), `AppCard.swift` (`AppCard` / `.appCard()`, `SectionLabel`,
`.appButton(_:)`), `AppSubTabs.swift` and `AppMotion.swift` (rolling numbers, symbol
effects, the scroll fade, chart entry — the only file that may write `.contentTransition(`,
`.symbolEffect(` or `.scrollTransition(`; design-system §7.5, §6.56) and
`AppAccessibility.swift` (44 pt targets, one fact as one element, chart summaries, the
colour twin, rows that stack at the accessibility sizes — §6.57: a row or chart that
changes is checked at the largest Dynamic Type size too). The tint is amber (`AccentColor`, the
same asset in all four targets; it was empty, so the app shipped system blue,
until 1.35) and done is emerald (`AppColor.complete`). A view writes no colour
literal, fixed font size, animation curve or `.bordered` button style of its
own: `DesignTokenTests` reads the sources and fails on one (design-system §2,
§4, §6.6, §7). The rest of the uplift is `docs/roadmap.md` item 18. Tab selection lives in `AppRouter.swift`, so one screen can
send the user to a section of another (§6.9) — route through its methods, never
by assigning tab state at the call site. Put shared behaviour inside the
component rather than in instructions at the call site.

## Workout Import

Activities reach the `workouts` table from five places: a manual `.fit`/`.xml`/`.json`
upload (`POST /api/workouts/parse`, from the web Log page and the iOS `FITImportSheet`
alike), the Strava OAuth sync, the Connect IQ watch app, the iOS Apple Health relay, and
the Garmin Connect webhook. The Apple Watch companion posts through the same two routes
(`WatchUpload` builds the payloads; `WatchUploadTests` pins the keys): no client writes a
workout or a match to Supabase directly any more, so every copy meets dedup, the matcher
and `session_uid` resolution. The phone reads them back through `GET /health/snapshot`
and `GET /health/workouts/<id>` too — nothing in the iOS app speaks PostgREST for
training data; only sign-in goes to Supabase.

- **One FIT parser** — `src/fit_import.py`, extracted from the upload handler so the
  Garmin webhook can parse the same format. `parse_fit(stream, source=...)` is pure:
  no Flask, no DB.
- **Deterministic ids** — `src/workout_ids.py`. The formula is mirrored in
  `frontend/src/lib/importParsers.ts` and `ios/.../WorkoutID.swift`. **Do not change
  it**: `workout_matches.imported_workout_id` references the ids it produces.
- **Dates are the athlete's day, ids stay UTC.** `fit_import.local_date` derives a
  workout's `date` from the FIT activity message's local timestamp, else the profile's
  `timezone` (IANA; Profile ▸ Athlete on the web, filled from the device on iOS), else
  UTC; the Garmin webhook passes `startTimeOffsetInSeconds`, Strava uses
  `start_date_local`. `startTime` and the deterministic id never move.
- **Cross-source dedup** — because the id embeds the source, one activity arriving
  four ways makes four ids. `src/workout_dedupe.py` decides whether two records are the
  same activity (±5 min start, duration within 3 min or 10%, same modality family) and
  merges into the row already there. The canonical row's id never changes; duplicates
  are kept, marked `canonical_id` and hidden from reads. Sources rank by richness:
  `fit_file > garmin > apple_watch_live > apple_health > strava > manual`.
- **Matching** — `src/workout_matcher.py` (server) and
  `frontend/src/lib/workoutMatcher.ts` (browser) share `data/matching_rules.json` and
  the golden fixtures in `data/matcher_fixtures.json`. Ahead of that scoring, server-only,
  `match_by_time` links a workout to the session a log says ran beside it (the phone's
  player sends each step's absolute `startAt` / `endAt`; see *Workout Player*). Change scoring in the JSON, not
  in either implementation, and run both suites. Weak matches go to
  `workout_match_suggestions`, never to `workout_matches` with a 'pending' confidence —
  a dozen readers treat "row that isn't 'rejected'" as "is matched".
- **Settings** — `profile_data['integrations']`: a master switch plus per-source
  toggles, gated server-side via `api.integration_allows(user_id, source)`. Enforcing
  it only in the UI would leave it decorative for webhook traffic.
- **Garmin webhook** — unauthenticated by necessity. Defended by a shared secret in
  the URL, identity taken only as a `garmin_user_id` looked up against an existing
  registration, and the activity fetched from Garmin with our own token after the
  callback host/port is checked against `GARMIN_API_BASE` (without which the endpoint
  is an SSRF primitive). Always answers 200 except on a bad secret — Garmin disables
  endpoints that keep erroring. Work happens on a worker thread against the durable
  `garmin_webhook_events` queue, because gunicorn runs `--workers 1`.
- **A match write must not touch a NOT NULL column it does not fill.**
  `health_store.upsert_match` first inserts a stub `workouts` row `ON CONFLICT
  DO NOTHING` so the FK holds. Postgres checks NOT NULL constraints *before*
  conflict resolution, so a stub that left `start_time`, `end_time` and
  `duration_minutes` NULL raised on every call — and the writer's `except`
  swallowed it. Production wrote no match between 2026-06-10 and 2026-10-02
  while the suggestions table (no stub) kept filling; every auto-match on
  import and every confirm from either client was lost. The stub now fills
  every NOT NULL column; `test_dedupe_sql.py` writes a match against the
  production-shaped schema. When a store writer swallows exceptions, test it
  against a schema with the real constraints. Session logs fell into the same
  hole from the other side: production's `session_logs` never got
  `exercise_timeline` (`migrations/008`, `health_store._ensure_timeline_column`),
  so once the writer that names it was live there, every log sent through the
  server — the web's and the phone's alike — died on it until the column was
  added on 2026-10-04, and `test_program_history_sql.py` stayed green because
  its own DDL declared the column. Keep a test schema to what production has
  and let the lazy ensure add the rest.
- **Load maths never reads a series.** `workouts.metrics`
  (`migrations/007_workout_metrics.sql`, lazily added by
  `health_store._ensure_metrics_column`) caches `zones.compute_metrics` — zone
  minutes and TRIMP at one max HR and one zone-edge version — per row.
  `api._workouts_for_load` serves readiness (TSB), the PMC, the weekly load
  and the development document from summaries, reading the HR series
  (`get_workouts_with_hr`, never the GPS track) only for rows whose cache is
  missing or stale, 40 per call, newest first, and writing them back; a
  re-import that changes the series drops the row's cache. Before this the
  TSB component of readiness read every workout with its GPS track on every
  Home open — ~40 MB of JSON, a 327 MB peak once parsed — and OOM-killed the
  256 MB worker, which the browser reports as a CORS error because Fly's
  proxy answers the dead worker with a header-less 502. The program analytics
  read full rows only for matches dated inside the program's own span
  (`_matched_ids_in_window`); the progression routes read summaries.
  `test_workout_metrics.py` pins all three.
- **Watch wellness is a side table, merged only to score.** The Connect IQ app
  posts resting HR, its 7-day average, the heart-rate low, Body Battery and
  recovery time to `POST /api/health/wellness` (`src/wellness.py` validates,
  `src/wellness_store.py` writes `daily_wellness`, `migrations/009_wellness.sql`).
  Not `daily_bio`: `upsert_daily_bio` overwrites a day wholesale and would wipe
  the Apple relay's sleep and HRV. A repeat post of a day merges per column —
  lows keep the lowest, the Body Battery high the highest, the rest the newest
  by `read_at` — because the watch's heart-rate history holds only six hours.
  Readiness, the program analytics and the progression review all read
  `api._bio_for_scoring`, which takes resting HR from **one** series (the one
  with more readings, ties to `daily_bio`; `wellness.merge_for_scoring`) and
  never mixes methods day by day. Readiness says which in `sources`. With no
  watch rows every score is what it was. **Body Battery and recovery time
  are scored** (since 2026-10-15, `api._score_watch_recovery`): with no HRV —
  Garmin does not pass it to Apple Health — the morning's Body Battery peak
  and the recovery hours left carry HRV's 35 points instead of a neutral 17,
  and recovery left caps the score at `100 − hours` (min 10, flag
  `recovery_pending`), counted down from `recovery_read_at` — the post the
  hours came from (`migrations/010`, lazily added by `wellness_store`; the
  row's `read_at` moves on with a later post that carries none). Only a
  reading taken in the last 36 hours counts — by its age, not its date, since
  the server's UTC date runs ahead of the athlete's every evening west of
  Greenwich. The program analytics digest keys on these readings
  (`api._watch_digest`). Production read 67 against Garmin's 17
  with 68 h of recovery left; it now reads 32. The response carries `watch`
  and `sources.recovery` (`test_wellness.py`), and `parts` — each component's
  label, points and maximum — with `cappedAt` when recovery left capped it, for
  the phone's readiness screen. The watch's series is its
  heart-rate low `hr_min`, **never** `resting_hr`: the SDK's
  `UserProfile.restingHeartRate` is the zone setting (46 on three mornings
  while the watch showed 46, 45, 49). Garmin's exact daily resting HR reaches
  `daily_bio` through Garmin Connect → Apple Health → the iOS relay, which is
  why `daily_bio` wins ties.
- **A device token reaches six routes.** `auth.DEVICE_ROUTES` lists the
  (method, rule) pairs a `ciqdev_` token may call — today's session,
  readiness, workouts, session logs, wellness, its live workout (the PUT); every other protected route
  answers it 403 before the token is looked up. A new watch route goes in that
  list; `test_device_scope.py` sends a device token to every `@require_auth`
  view and fails on any other that answers.
- **Profile writes merge.** `PUT /api/profile` overwrites only the keys the body
  carries. It used to rebuild the blob, which is why every iOS save wiped
  `activeGoalId`. `performanceLogs` is not a profile key: PRs and the
  `bodyweight_kg` series go through `POST /api/health/performance` on both
  clients (iOS used to send them with the profile, where the whitelist dropped
  them).
- **iOS builds from philosophies.** `GET /api/goals` was removed on 2026-04-25;
  the iOS builder and settings sheet pick a methodology from
  `GET /api/philosophies` and send it as `philosophy_id` — or several as `lanes`
  (a composition, `ProgramComposition.swift`).

## Program Analytics

`GET /api/analytics/program` answers "how is the athlete doing against what the
active program is *for*" — per methodology, in that methodology's own currency.
The engine is `src/analytics/`; the web Program tab (`components/analytics/`)
only lays the document out. Analytics used to be goal-blind on every platform
(TRIMP, PMC and readiness with no idea what the program was), and the one
tracker that could have been goal-aware analysed every program as
`linear_load` because it read a `goal.progression_model` that `goals.py` never
writes.

- **The spec is shown before it is run.** `GET /api/analytics/specs`
  (`src/analytics/describe.py`) describes every package's composed spec —
  declared or default, ids resolved to names, `expected` normalised, and the
  capture requirements unioned from `src/analytics/vocabulary.py`, the one
  place the twelve primitives are put into words. The Explore tab's
  philosophy detail renders it beside the phase spine and weekly shape
  (`components/explore/`), and the framework, modality and archetype details
  list the signals that name them. Static, no user, no program.
- **Packages own their analytics.** Every shipped package declares one (since
  2026-10-16; the synthesised default is the fallback for a new package). A
  methodology declares what progress means
  for it in `data/packages/<id>/analytics.yaml` (schema
  `docs/schemas/analytics.schema.json`; validated by `validate_entities.py`,
  provenance-checked by `check_provenance.py`, loaded by
  `loader.load_analytics_specs`). A package that ships none gets a spec
  synthesised from its frameworks (`src/analytics/spec.py`). **Nothing in
  `src/` names a philosophy** — a new package with an `analytics.yaml` gets its
  own section with no engine change, and `test_program_analytics.py` proves it
  with a throwaway package.
- **The engine's vocabulary is twelve primitives** (`src/analytics/primitives/`):
  `set_load`, `load_at_rpe`, `rounds`, `duration`, `distance`, `hold_seconds`,
  `rate`, `zone_minutes`, `aerobic_efficiency`, `unlocks`, `benchmark_level`,
  `session_completion`. A spec entry names one, scopes it (modalities,
  archetypes, frameworks, slot types, roles, exercises, patterns) and says where
  its expectation comes from. Every result carries **coverage** — the share of
  completed in-scope sessions that produced the metric, with a reason code
  when it is zero — so a methodology whose currency is not captured yet says
  "not measurable — log rounds" instead of showing nothing.
- **Expected values come from the stored prescription, never a generator
  re-run.** `api._clean_exercise_assignment` strips the slot, and generation
  used `week_in_phase` where the old tracker replayed with `week_number`; the
  old "expected trajectory" was a recomputation against a bare slot with the
  wrong week. Read `ea.load`; for load, expect last achieved + the exercise's
  increment.
- **An entry that no session of the program is in scope for does not apply**
  (`applies: false`, `appliesIn` names the tracks that schedule it). It is left out
  of "N of M measurable" (`methodologies[].applicable`) and of the headline, which
  falls to the running framework's `progression_model` primitive, then the
  philosophy's (`document._lead_entry`): Wildman leads with completed intervals in
  its density-cycle tracks, cadence in Pentathlon Prep and technique minutes in
  Get-Up and Loaded Mobility. "Now available" in `unlocks` is
  what practice opened beyond `selector._get_unlocked` at the athlete's level.
- **The framework's `progression_model` never drove a prescription** —
  `generator.py` reads the modality yaml's, unless the week's framework
  declares `progression_overrides` (modality → model; no shipped framework does since
  Marcus Filly's package became a training contract on 2026-10-21, its RPE targets
  written per block). Default primitives key on
  `(modality.progression_model, slot_type)`; the framework's model informs
  only the intensity section.
- **Slot roles are free-form (144 strings).** Never scope by guessing a role
  name; the default `set_load` scope is `slot_types: [sets_reps]` plus
  `exclude_slot_roles` for warm-up/accessory/prep. Starting Strength's own
  roles are `primary_squat`, `upper_press`, `secondary_compound`.
- **One HR-zone definition, one family map.** `data/commons/hr_zones.json`
  (edges near the aerobic threshold, with a `version` cached workout metrics
  key on) is read by `src/analytics/zones.py`, `_calc_workout_trimp` and
  `lib/hrZones.ts`; `data/commons/modality_families.json` replaced five
  divergent copies. Under the old Friel 60/70/80/90 edges honest Zone 2 at 72%
  counted as Z3, inverting Uphill's 80/20 diagnostic. Server max HR is now
  DOB-aware like the clients.
- **The scorecard headline is a gate, not a weighted sum**: Σ priority ×
  completion is arithmetically plain compliance (priorities *are* the session
  shares). Committed-tier completion < 70% is `off_plan` regardless.
- **Heart rate counts only where an exercise prescribes zones**
  (`src/analytics/hr_plan.py`, since 2026-10-17), never by modality family.
  An exercise's prescription is its slot's `intensity` (`zone2`, `low`, `high`
  — `progression._INTENSITY_ZONES` — prescribe zones; `heavy`, `max_effort`,
  `bodyweight`, `progressing` load or effort), else the band its load carries
  (`zone_lower`/`zone_upper`). `hr_plan.attribute` is the one reading, for the
  intensity split, the `zone_minutes` buckets and one workout's screen: every
  prescription a zone → the whole recording counts (`whole`); zones mixed with
  load (Fran's Zone 2 warm-up) → only the minutes the watch timed on the zoned
  exercises (`timeline`, from the session log's `exerciseTimeline` — each
  step's window, sent by the Garmin app and the Apple Watch — or the sets'
  offsets) and the rest of the session is `max_effort`; untimed, nothing counts
  in zones (`untimed`); no zone → `max_effort`, strap or not. Planned minutes
  are counted for the same exercises only. An archetype may say `heart_rate:
  track | ignore`; a session stored without slots falls back to the family.
  `GET /health/workouts/<id>` adds `analysis.planned` — the attribution with
  each slot's prescription, planned and timed minutes — on the athlete's own
  edges; both clients lay it out (web `bio/ZonePlanComparison.tsx` +
  `lib/zonePlan.ts`, iOS `ZonePlanComparison.swift`, design-system §6.35).
  Fidelity's planning-side split still uses the family rule (roadmap 13).
- **One chart, every series** (`src/analytics/exercise_series.py`, since 2026-10-23).
  `exerciseSeries` on `/analytics/program` is every exercise of the program session by
  session — elapsed or not — with the stored prescription and, once logged, what was done,
  read set by set (top set with its own reps, sets, total reps, volume, est. 1RM, RPE;
  time, hold, rounds and distance from the log, else the matched workout for the session's
  endurance exercise), plus `doneText` / `prescribedText` in the server's words. A lift's
  `duration_minutes` is its time budget: only a prescription naming no reps prescribes
  time. `measures` names the progress entries the chart also draws (not `benchmark_level`).
  Every expected point carries `date` (`primitives.expected_point`; weekly series take
  `Context.week_date`). Both clients' Progress tab draws one chart from it (web
  `analytics/ProgressChart` + `lib/progressChart.ts`, iOS `ProgressChartView` +
  `ProgressChartModel`, design-system §6.41); the per-measure charts and the exercise
  cards it replaced read `/progression/exercises`, which stays for installed builds.
- **Each measure says what it is.** Every `progress` entry carries `about`
  (`vocabulary.about`: what it measures, what to log and where, the package's
  `notes`), which ends the phone's measure screen (design-system §6.37); the
  cards keep to numbers. Evidence lines word a status ("on track", "not
  enough data yet"), never the engine's code.
- **Trend** is a least-squares slope over non-deload points (`trend.py`),
  ±1 %/point; stall for load is per *session*, over the package's declared
  window. A deload week — flagged, or a taper — is never a stall.
- **Window.** Session logs, matches and workouts are keyed program-relatively
  and a regenerate leaves the last block's rows under the same keys, so
  `context.py` filters every input to the program's own date span. Cross-block
  comparison is what the Program History tables (below) exist for, and
  `GET /api/analytics/development` (`src/analytics/development.py`) is where
  they are read: `blocks` (the activation timeline with each block's planned
  and completed sessions), `lifts` and `currencies` (every logged series over
  the whole span, keyed to its block through `session_uid`, with per-block
  first / last / best / Δ and a trend), `load` (weekly TRIMP with the week's
  block, and each block's weeks, average a week and peak — `byBlock`) and `benchmarks` (the level ladder per PR date). Pure over its
  inputs — `test_development_analytics.py` runs it on a throwaway two-block
  history — and cached in `progression_snapshots` on a digest of everything
  it read. The web's Analytics ▸ Development and the phone's Analytics ▸
  Blocks lay it out; the Program tab stays the current block.
- **Capture.** `OutcomeLogger` (web) writes `ExercisePerformance.rounds /
  durationSec / distanceKm` — the keys the tracker always read and nothing
  wrote. `ExerciseRow` dispatches on `slot_type` through `lib/outcomeFields.ts`
  (sets × reps → `PerformanceLogger`, anything with a currency →
  `OutcomeLogger`); `ExerciseRow.test.tsx` pins it, because the logger was once
  written and never mounted, which left every rounds/duration/distance
  primitive at zero coverage. The phone logs from the session detail
  (`SessionLogForm`, design-system §6.16: every exercise of the session in one
  form, one Save, since 2026-11-12) with the same dispatch (`SessionLogging`) and
  the same payload. Save never waits: `AppState.saveSessionLog` writes the log to
  the phone's outbox (`SessionLogOutbox`, Application Support), shows it at once
  and sends it in the background, again until it is through; a log not sent yet
  says so on Today and on its session (`SessionLogNoticeBanner`) and blocks
  nothing (`SessionLogOutboxTests`); `GET /health/sessions/recent`
  carries `exercises` so it can read back. A skill-practice row on both
  clients has a **Clean** toggle (`exercises[id].clean`: every rep owned); an
  `unlocks` entry with `require_clean: true` (Ido) earns a movement
  only by clean sessions and says `clean_not_logged` until one is ticked. Bodyweight
  is the benchmark series `bodyweight_kg`, which turns a logged est-1RM into
  the ×BW standards. `PUT /api/health/sessions/<key>/notes` now exists — the
  iOS app had been posting notes into a phantom key — and fatigue is folded to
  1–5 at the boundary (iOS sends 1–10).
- `GET /api/progression/review` keeps its shape for iOS but takes its
  `exercise_findings` from the engine, and its `compliance_pct` from the
  scorecard (`completion=`), so Progress, Today and the Program tab show one
  number. Its own count read this version's logs only, and moving a single
  session mints a version: on 2026-10-16 Progress read 0 % beside 2 of 2.
  `src/analytics/review.py` then rescores and explains it. **The score is the
  trends alone** (since 2026-10-16): the mean status points of the findings
  that have a trend; with none, no score (`basis: collecting`). Completion is
  context beside it (`compliance_pct`, `scope_label`), never part of it — at
  `0.4 × completion + 0.6 × trends` the score *was* completion until a trend
  existed, the number Today's Adherence card already shows. The review
  carries the band and why, each measure behind it, and the measures still
  waiting for data, so both clients show the server's words
  (`test_progression_review.py`).
- **iOS load charts are server-side.** Analytics ▸ Overview reads
  `/health/load/pmc` and `/health/load/weekly`; `AnalyticsEngine` is the
  fallback when the request fails, and the footnote says which was used, so
  the phone and the web cannot quietly disagree. Analytics ▸ Progress
  (`Views/AnalyticsProgressTab.swift`) lays out the same `/analytics/program`
  document the web does; `ProgramAnalyticsModels.swift` decodes every section
  on its own, and `AnalyticsStatusStyle` is the phone's copy of
  `components/analytics/status.ts`. Analytics ▸ Blocks
  (`Views/AnalyticsDevelopmentTab.swift`, `DevelopmentModels.swift`) lays out
  `/analytics/development` the same way; the section is called Blocks because
  five segments truncate "Development".
- **Earlier programs' logs are named by the server.** `GET /health/sessions/recent`
  resolves each log's `session_uid` through `planned_sessions`
  (`program_history.planned_rows_for_uids`) and adds `planned_name`,
  `planned_modality`, `planned_date`, `program_version_id`, `week_index` and
  `day_name`. The phone's Log ▸ Activity uses them for logs whose legacy key
  resolves to nothing — or to the wrong session: "3-Friday-0" exists in the
  current program too, so a planned date before the current program's start
  overrides the key lookup (`LogSessions.rows`).

## Watch Screens (Connect IQ)

**Two watches, one contract** (`docs/watch.md`: the rule, the parity table, the
tests). A watch feature lands with its `today-session` key and both watches in
one branch, or its row in that table says pending. The Apple Watch reads it
through the phone, which relays `today-session?spec=1&week=1` as the server
wrote it (`WatchDayMessage`: the JSON, lzfse-compressed, in the reply to the
watch's request and queued with `transferUserInfo`); the watch decodes
`WatchDay`. Every step is drawn as the Garmin draws it: `Views/StepPageView.swift`
(design-system §9.6), from `WatchSpecText`. On the simulator, the watch's debug builds
take `SIMCTL_CHILD_TC_SESSION=<id>`, `TC_STEP`, `TC_RUN=1`, `TC_LAPS=<k>` and
`TC_SKIP_HEALTH=1` (`WatchDebugLaunch`) to reach any step's page without a tap, and
`TC_PAGE=week|progress|day` for the Today list's pages, `TC_END=1` for a session's end.
`data/watch_day_fixture.json` is that body, written by the route
(`test_today_session.py --write`, which fails when they part) and decoded by
`WatchDayTests`.

The Garmin app (`garmin/`) is a **core library** (`garmin/core`) inside an app
shell (`garmin/TrainingCompanionCIQ`); **packages own their watch screens** the
way they own their analytics. Layout and the add-a-philosophy walk-through:
`garmin/TrainingCompanionCIQ/README.md`.

- **One vocabulary, three readers.** `data/commons/watch_vocabulary.json` lists the
  templates (engine modes), field ids, title parts, lines, LAP actions and
  behaviours; its slot-type defaults are the screens the watch drew by slot type
  before. `src/watch_spec.py` resolves a package's `watch.yaml` against it (deep
  merge: package slot-type defaults < archetype < archetype slot type < slot role
  < slot role's slot type); `garmin/tools/gen_vocab.py` generates the Garmin's
  `Vocab.mc` and the Apple Watch's `WatchVocab.swift` from it. An id is added to the
  JSON and implemented in `garmin/core/source/spec/SpecRenderer.mc` and
  `ios/TrainingCompanion/WatchSpecText.swift` (exhaustive switches: it does not build
  until it is) in the same change, with a case in `data/watch_fixtures.json` — both
  renderers run those cases (`WatchSpecTests`; `SpecFixtures.mc`, generated by
  `garmin/tools/gen_spec_fixtures.py`).
- **`?spec=1` only adds keys.** `GET /user/today-session?spec=1` gives each session
  `packageId` — the **archetype's owner**, not the program's philosophy, so a
  borrowed session keeps its owner's screens — `watch` and a deduplicated
  `screens` table, and each exercise a `screen` key. Without the parameter the
  payload is what 1.3 builds parse. `api.encode_watch_session` is the one encoder.
- **Nothing in `garmin/core` names a philosophy or archetype**
  (`garmin/tools/check_core_neutral.py`). The engine runs a step by its spec's
  `template`, never by slot type or archetype id; `ArchetypeBehavior.mc` is gone,
  and with it three bugs its archetype-wide flags hid (a get-up that never
  switched sides, a ruck's warm-up shown in km, a dead distance flag).
- **An athlete's own method needs no app update** (since 2026-11-24). No client
  downloads a package: the phone and both watches read what the server answers with the
  athlete's overlay — the reference routes, the program, and `today-session?spec=1`, whose
  `screens` are the slot-type defaults for a method without a `watch.yaml` (the builder
  writes none; one an athlete installs meets `watch_spec.spec_problems` in the gate, as the
  shipped ones do in `check_provenance`). A modality the method brings travels as
  `modalityDisplay` — label, colour, icons and `family` — on each session and on `tomorrow`:
  both watches draw its colour and record it by its family (`WatchActivityKind.of`, the
  Garmin's `isCardioSession`), where it was grey on the Garmin and strength training on
  both. The phone reads its catalogs again on every full load (`AppState.refreshCatalogs`:
  philosophies, glance, exercises, injury flags, each only if a screen had loaded it), so a
  method made on the web is there after a pull to refresh. Workout icons, watch templates
  and the Garmin's pattern icons stay compiled.
- **Compiled modules are the escape hatch**, not the norm: `garmin/packages/<id>/`
  + `gen_registry.py` (Monkey C has no reflection, so `Registry.mc` is generated).
  A module's slots keep a complete declarative spec; `--without <id>` builds draw it.
  None ships yet.
- **The glance reads `GlanceCache`'s slim copy** (`todayGlance`), never the
  payload: it runs in 64 KB.
- **today-session carries `progress`** in every payload, `?spec=1` or not (an
  older build ignores the key) (`api._watch_progress`): this program
  week's sessions done / due / in all, the program's done of due, and the
  methodology's headline sentence read from the cached `/analytics/program`
  snapshot — never computed on the watch's sync. The Garmin glance shows
  "3/5 wk" on a rest day and when a finished day logged no sets (GlanceCache
  keeps the two numbers, and each session's icon, exercise count and colour); the Apple Watch reads `completed`
  and `progress` from the day the phone relays, joins them to what it recorded
  itself and shows the week's count over the week ahead. The
  Garmin app's activity menu has a Progress page (week, programme, the
  headline); the Apple Watch complication rings the week around today's
  session. With `?spec=1` each exercise carries `last` — what was done last
  time ("24kg × 10", `src/last_time.py`) — shown on the Garmin Steps list, in
  a sets workout until its first set is done (the vocabulary's
  `last_then_next` line, the sets template's default), and under the Apple
  Watch's current exercise.
- **Uploads speak the server's shape** (since 2026-10-17). The Garmin app keyed its
  set logs by exercise *name* with `reps` and no `completed`, so the analytics read
  none of them; `garmin/core/source/engine/Wire.mc` now sends them keyed by exercise
  id with `setIndex`, `repsActual` (a hold's seconds as `durationSeconds`),
  `completed`, plus a round step's `rounds`, a for-time step's `durationSec` and a
  distance step's `distanceKm`. The Apple Watch kept the for-time clock, the AMRAP
  rounds and the distance in its views and dropped them; `WorkoutSessionState.outcomes`
  keeps them and `WatchUpload.sessionLog` sends them (`WatchUploadTests`). Both send
  each step's window as `exerciseTimeline` (`Wire.timeline`, `WorkoutSessionState.stepWindows`)
  — from when the step became current to when the athlete moved on — which is what
  lets the server count a warm-up's heart rate in zones and the main piece's not.
- **A test step shows its standard and asks for its result.** With `?spec=1` a test's
  scored slot carries `standard` — `{id, name, result, best, target}`
  (`standards.watch_standard`) — and its screen's lines become `standard_target`
  (`watch_spec.with_lines`), whatever the package's spec says. The Garmin's Save
  opens a Results menu (enter or correct each value, then Save results / Not a test);
  the Apple Watch's completion screen has the same choice. The answer rides in the
  session log as `standardResults` (src/standard_results.py), so it travels with a
  buffered upload.
- **What a screen cannot see is asked at the end** (since 2026-10-31). With `?spec=1` a
  step whose slot logs an outcome field its screen's template does not record, and that
  the vocabulary's `capture.asked` lists (`reps` today), carries it as `logs`
  (`src/outcome_fields.py`, reading `data/commons/outcome_fields.yaml` like the clients):
  a timed kettlebell set's reps, Wildman's cadence. The Garmin's Results menu and the
  Apple Watch's completion screen list those steps after the tests, and the count goes
  up as the step's one set. An interval step sends its finished rounds and seconds, a
  timed step its seconds (`intervalRoundsDone` on both). The scorecard's X3 counts `logs`
  through the table's `needs` (reps → `timed_reps`).
- **An interval may alternate two movements** (since 2026-10-31). A contract track may
  declare `options` (the athlete's choices, each with a default; both builders ask, the
  answer rides as `contract_options`), and an EMOM block's `alternate: {exercise_id, when}`
  gives its even rounds another movement when the options say so — Wildman's Option C,
  two-hand then hand-to-hand swings, the default. The load carries `alternate`, the note
  leads with it, and `?spec=1` sends `alternateName`; both watches title each round with
  its movement (`roundName`). `/api/philosophies` labels a track the app made up
  (`invention`, from the fidelity record) and both builders say so.
- **Cues come from the package, in the load** (since 2026-10-18). A slot's
  `switch_at_sec` (a hand switch so many seconds into the work) and an interval
  slot's `rest_until_hr_pct` (its rest ends once HR is under that share of max HR;
  `rest_sec` is the cap) are copied into the load by `progression.watch_cues`, since
  the slot does not survive storage; an exercise's `bells: 2` marks a double.
  `_encode_watch_exercise` sends `switchAtSec`, `restUntilHr` in bpm (the athlete's
  `_get_user_max_hr`) and `bells`, each only where it applies. Both watches switch
  hands in a timed block and in an interval's work, and end a gated rest after 5 s
  under the target (Garmin `WorkoutController.updateIntervalTiming`, Apple Watch
  `WatchCues`); neither guesses bells from an exercise id.
- **The watch asks for its own day.** It sends `date=` (its local date) with
  `week=1`; the server's own date is UTC. `week=1` adds `days` (today and the
  six after it, inside the program, no screen specs) for the Week menu; the
  watch stores them apart from the day (`weekAhead`), and `SyncCache` serves a
  cached day only if it is today's — yesterday's rest day used to stand in for
  a failed morning sync.
- **Both watches pause the whole workout, and the phone follows a watch's workout**
  (since 2026-12-04; docs/watch.md, *The phone follows a watch's workout*). The Apple
  Watch's Pause is the engine's `pauseWorkout` with the HealthKit session
  (`WorkoutManager.pause`, `WorkoutPausedView`, design-system §9.9); the Garmin's is START's
  Paused menu, as before. A workout started on either watch is shown on the phone
  (`WorkoutFollower`, `WorkoutFollowView`, design-system §6.70): both watches send one
  shape, `LiveWorkout` (`src/live_workout.py`, `WorkoutLive.swift`, `Wire.live`) — the
  Apple Watch to the phone over WatchConnectivity, the Garmin to `PUT
  /api/user/live-workout` — **only when the workout moves**, and the phone plays it on its
  own engine (`WorkoutSessionState.follow`), which counts the seconds between. A new
  thing a step's page reads (a count, a clock) goes into that shape on **both** watches,
  the server's validator and `data/live_workout_fixture.json`, or the phone's copy of the
  step is wrong. The follower logs nothing and sounds nothing; only the Apple Watch takes
  the phone's Pause. The state lives in the API's process (one more thing that assumes one
  machine). Debug builds: `SIMCTL_CHILD_TC_FOLLOW=<session key>` on the phone
  (`WorkoutFollowDebug`), `TC_PAUSE=1` on the watch.
- **A step exists only where a slot does** (since 2026-11-30, roadmap 26). The phone's
  player and both watches draw one step a slot and run a clock only where the slot's type
  has one; a note is on no screen during the step (the Garmin never draws it). So a
  warm-up, a cool-down and a clock are written as structure, never as words:
  - **Stage.** With `?spec=1` a step off the main work carries `stage` (`prep`, `finisher`,
    `cooldown`) and the session `stageLabels`. `session_blocks.step_stages` is the one
    reading, for the web's blocks too: the slot's own `stage`, a composed day's
    `warm_up__` / `cool_down__` prefix, a contract step by its **block's** role
    (`<module>_recovery` closes, the rest `<module>_<event>_recovery` between two events
    does not), else the role through `slot_stages.yaml`. Derived on read, never stored.
    No client draws it yet.
  - **An interval of several movements is one step.** The `amrap_movement` slots under an
    `emom` leave the list and the interval's line says them (`focus`: "2 Clean · 1 Press ·
    3 Front squat", `api._fold_interval_movements`) — the Garmin folded them, the Apple
    Watch and the phone drew each as a step after the clock.
  - **A templated day may close as it opens** (`src/week_template.py`): `cool_down_category`
    beside `warm_up_category`, and a category's own `warm_up: <category id>` /
    `cool_down:` where a strength day and a conditioning day differ. `composed_part(role)`
    reads a composed role; `bracket_categories(framework)` are the pools no day's own
    workout comes from.
  - **`watch.yaml` `roles:`** keys a screen by a step's stored role for any session — a
    contract's `<module id>_<block role>`, which no archetype's `slots` has. Both of
    Wildman's overrides were written for roles no program had (`main`, an archetype nothing
    ran) and drew for nobody for a year; the tests passed because they hand-wrote the role.
  - **What is only in words is found.** `src/prose_structure.py` (pure) names it —
    `warmup_in_prose`, `cooldown_in_prose`, `interval_in_prose` (authoring), `rest_unshown`,
    `superset_unshown`, `components_over_three`, `duplicate_exercise_id`,
    `unfilled_dropped` (the screens' own limits today) — and reports only what the source
    wrote: a session with no warm-up written gets none (CrossFit). `src/watch_coverage.py`
    runs it over every package's programs; `tools/print_watch_steps.py <package|--all>
    [--findings] [--packages-dir <overlay>]` prints every session as the watches get it,
    for reading; `test_watch_coverage.py` fails on a `watch.yaml` entry no session reaches
    and ratchets the rest on `data/watch_coverage_baseline.json` (`--update-baseline`).
    The package gate warns of the authoring three over every archetype
    (`watch_coverage.package_findings`, once a sentence), and the builder does not finish
    with one (`package_gate._screen_warnings`; its `check_these` says the screens' limits).

## Workout Player (phone)

**Start workout runs any session on the phone, step by step** (since 2026-11-11), for an
athlete who records with a band (a Garmin Cirqa) and reads the steps on the phone.
Start workout — on Today's card for the session to do next (`Views/Today/TodaySessionCard.swift`,
design-system §6.53) and in `SessionDetailView` — opens `Views/WorkoutPlayerView.swift` (design-system
§6.44–6.45), which reads that day's `today-session?spec=1&date=` (`fetchWatchDay`) and
picks the session by `sessionId`, else builds the steps from the stored program
(`PlayerFallback`, no `last`). It runs on **the Apple Watch's engine**
(`WorkoutSessionState` + `+Page` + `+Clock`, compiled into both apps; `docs/watch.md`
makes the phone the contract's third reader): cues through `WorkoutCueOutput`
(`PhoneCueOutput`: taps, system tones, speech with Voice on), the wall clock (`tick`,
`catchUp(to:)` on return from the background), `forecast` for what the clock will do
next. No heart rate on the phone: a heart-rate rest runs its cap.

- **The clock leads.** On a step the clock runs, the phone draws the clock large and the
  round count beside it (`WatchSpecText.playerFields`; the watches keep A and B at one
  size). An interval's time sits in a ring that empties with the round; a rest-less
  interval (an EMOM) counts its last three seconds in place and a band says "ROUND n" as
  the minute turns, and the Apple Watch shows the lead-in word and "Round n" there
  (`leadInLeft` covers a rest-less interval's work; design-system §6.44, §9.6).
- **Pause holds the whole workout** (`pauseWorkout` / `resumeWorkout`, `pausedAt` in the
  snapshot): no tick, no forecast, the wall-clock starts moved on by the time away at
  Resume; the Live Activity's Pause is the same one. The clock counts whole seconds from
  the last whole second (`catchUp` keeps the fraction; the player looks four times a
  second) — set to the moment asked for, a timer a few milliseconds late skipped a tick
  and lost a second (`testALateTimerLosesNoSecond`).
- **Away from the app**: the screen stays awake while the player is open; in the
  background each forecast moment is a notification (`WorkoutLockScreen`, prefix
  `workout-cue-`, at most 40) and the Live Activity shows the step and its countdown
  (`TrainingWidgets/WorkoutLiveActivity.swift`; `WorkoutActivityAttributes.swift` is in the
  widget extension through an exception set), with Pause / Resume and Skip
  (`WorkoutActivityIntents.swift`, in both targets; the intent runs in the app, where
  `WorkoutRemote` moves the open player's engine, else the kept workout's). The state is saved on every move
  (`ActiveWorkoutStore`, Application Support); the tab bar's accessory offers it again from any tab (`KeptWorkout`).
- **Saving**: one `PUT /health/sessions/by-uid/<sessionUid>` (`today-session` carries
  `sessionUid`), `source: phone`, each step's window with absolute `startAt` / `endAt`, the
  tests' `standardResults` — then `AppState.finishWorkout` refreshes Today, and the session's
  log form (`SessionLogForm` with `onFinish`, design-system §6.16) opens on what the player
  recorded, for the numbers it could not see; Save there or Not now closes the player. The band's
  recording links to it **by time**: `workout_matcher.match_by_time`, a pre-pass in
  `match_and_store`, takes the one completed log of the workout's day whose timeline
  overlaps the recording by half the shorter span (a minute at least), and
  `hr_plan` then splits its heart rate by step.
- **A move is a change of step, set, round or rest, never a second.** The engine's phase
  carries its seconds, so `WorkoutPlayerModel.phaseChanged` handles a phase only when its
  `phaseKey` changes: each handled move saves the workout and updates the Live Activity,
  which forecasts by ticking a copy. Handled per second (until 1.46.0), a return from a
  long lock queued one per missed second — 74 s of main thread for 40 minutes away on a
  last timed step, and the system ended the app with its Live Activity still up. The last
  timed step past its time no longer counts as a clock that moves the workout on
  (`clockDrivesNext`), so nothing forecasts three hours for it (`WorkoutPlayerTests`).
- Settings ▸ Workout: Count in before work, Count in after Start, Voice
  (`WatchCueSettings`, the same keys the Apple Watch keeps on its own).
- `WorkoutEngineTests` (every template on a simulated clock), `WorkoutLockScreenTests`.

## Pre-workout Briefing

**Before a session, the server says what it is against what was done** (since 2026-11-15,
roadmap 22). `GET /api/sessions/briefing?key=<week>-<Day>-<i>` answers, per item of the
session, today's numbers, the earlier occurrences of the same thing, where it stands in its
cycle and one suggestion. The phone lays it out (`Views/SessionBriefView.swift`,
design-system §6.61: the player's pre-start screen and an undone session's detail; debug
builds rest there with `TC_PLAYER_OVERVIEW=1`) and so does the web
(`components/session/SessionBriefing.tsx` in `SessionPanel`, frontend-design §13.10). Every
sentence is the server's.

- **The package says what "the same session" is.** `data/packages/<id>/briefing.yaml`
  (optional; `docs/schemas/briefing.schema.json`): entries tried in order, each with a
  `scope` (progression models, modules, archetypes, exercises, slot types, slot roles,
  `named_workout`, `scored`, `contract`, `earns`), `same_as` (`module` — a contract module and its variant;
  `archetype` — a templated day's named workout; `exercise`), `show` (the numbers that word
  a prescription), `chart`, `history`, `cycle` and `suggest`. The default entries
  (`briefing_spec.DEFAULT_ENTRIES`) follow a package's own, so a package without the file —
  and whatever a file leaves out — is read by how its loads were written: a density, timed
  or skill module by module, a `load_per_exposure` lift by exercise, a named workout by
  archetype, anything else by exercise. Wildman declares its density cycle. Nothing in
  `src/` names a package; the schema's enums are the vocabulary.
- **One row an exercise, one mark a session** (since 2026-11-22, roadmap 22.5). Both clients
  draw a row per exercise — name, today's numbers, a strip with one mark for **every** earlier
  time, the item's suggestion — and keep the dated lines, the chart, the standard and the
  session to confirm in the row's sheet (phone `SessionBriefing.rows`, `BriefingStrip`,
  `BriefingHistorySheet`; web `lib/briefing.briefingRows`, the same names; change both). Each
  exercise carries `run` (every occurrence, not `history`'s last few: day, status, text and
  one `value`), `metric` (`briefing._run_metric`: the entry's `chart` when the exercise has
  it, else what moves first — weight, reps in all, … a count of sets last), `today.value`,
  `times` and `timesText`. Debug builds open the nth row's sheet with `TC_BRIEFING_SHEET=<n>`.
- **The session in parts, against last time** (since 2026-12-01). Beside the items the
  document carries `parts` — the session's blocks (`session_blocks.for_session`), each
  movement with its `exerciseId` and the `itemId` that follows it (None for a warm-up, a
  module's preparation) — and on each exercise `change`: `direction` (`up`, `down`, `same`,
  `changed` — one number up and another down — or `new`) and a few words ("+2 a round") in
  the first number that differs from the last time that was not a deload, with that time's
  own line in `against` and `assumed` when it is unconfirmed (its numbers are the plan's).
  No direction where nothing compares: a clock to beat, a weight found on the day. A piece
  done for time is drawn in its clock (`run[].value` in `time`), and run points carry the
  `rpe` logged. `session` adds `icon`, `weekText`, `last` (when it was last done and how
  hard: the highest RPE logged, the log's `avgHR`) and `summary` (the directions counted
  over what is not only a warm-up or a cool-down). All from rows `build` already read. The
  phone draws them as paged cards (`SessionBriefing.cards`, design-system §6.61); the web
  still draws rows and reads none of these keys (roadmap 22.6). `test_briefing.py --write`
  records `data/briefing_fixture.json`, which the phone's `BriefingModelTests` decode.
- **Exercise by exercise.** Each item carries `exercises`: per exercise today's line and
  that exercise's own earlier rows (the occurrence's `_parts`); the item's own `history`
  row is the lead exercise's line, never the exercises joined. An earlier row leaves the
  interval out, and a logged interval reads as a clean one does ("5 × 5 · 20 kg · RPE 8":
  the log has the rounds, the plan the reps). `next_step` says a change in one direction
  as a difference ("2 more a round than Thursday") and one number up with another down as
  a new stage ("A new stage: 10 × 1. Wednesday was 5 × 5.") — the first real program read
  "5 more rounds and 4 fewer a round".
- **The defaults were read on every package** (22.4, `tools/print_briefings.py`), and none
  needed a file of its own; the defaults did. A contract session with nothing to earn (a
  BJJ class, StrengthLog's and Persist's workouts, Uphill's general strength:
  `default_as_written`, scope `contract` + `earns: false`) is the same workout before,
  exercise by exercise, with nothing to confirm — it used to read "not confirmed as clean"
  every time. `beat_last` speaks only for a workout with one result (a for-time or AMRAP
  slot, a scored slot, a single movement), never for the first of ten exercises. A made
  lift whose next weight the stored program does not carry yet is said with the step that
  session's load carried, for the same sets and reps only. Reps the source writes in
  words keep them ("3 × max", "3 × 12-15"); equal sets are said once ("4 × 5 · 100 kg").
- **A contract module's preparation and recovery blocks make no item** — only the exercises
  its record lists (`modules[].exercise_ids`) do; a templated day's warm-up makes none.
- **History is joined through the version a log was written against.** Session logs carry
  no module id. This program's sessions are walked with their logs and matches; earlier
  programs' logged sessions come from `get_session_logs_by_uid` →
  `program_history.session_lookup` (180 days, the newest 80). Only a done session (logged
  complete or matched) is an occurrence; a missed one is left out.
- **Statuses have one reading each.** `clean` is `training_contract.clean_outcomes` — the
  predicate `confirmed_state` advances on, extracted so the two cannot part; `made` /
  `missed` is `_lift_outcome`; `logged` has an outcome that earns nothing; `unconfirmed` is
  done with no outcome (a watch-recorded or linked workout).
- **A session that did not count says why** (since 2026-11-22). `training_contract.clean_shortfall`
  is the one reading (`clean_outcomes` is its None): `unanswered`, `not_clean`, `no_rpe`,
  `over_rpe`, `short`, `invalid`. A `logged` module row carries it as `reason`; `confirm_pending`
  words it ("was clean at RPE 8, over the RPE 7 that moves this on"), and `pending` lists only
  sessions still to answer — an answered one gets no Confirm. Both clients word a log's verdict
  the same way (`ModuleVerdict.swift`, `lib/moduleVerdict.ts`: the ceiling is the session's
  `modules[].max_rpe`). The briefing used to say "not confirmed" of a session logged clean at
  RPE 8 while the session said "Clean, as written".
- **Suggestions are advice** (`confirm_pending`, `next_step`, `cycle_end`, `next_load`,
  `beat_last`, `standard_target`, `repeat_last`; the first of the entry's list with
  something to say). None changes the program. `confirm_pending` — an earlier session of
  the module in this program is done but not clean while today's load is `conditional` —
  also fills `pending`, the sessions to confirm first.
- A new package file is wired in nine places, all of which `briefing.yaml` is in:
  `loader` (its loader and `_probe`), `validate_entities._detect_schema`, a
  `check_provenance` step, `portability.FILES` and `_read`, `package_store._TOP_LEVEL`,
  `package_builder.MORE_SCHEMAS`, `mcp_server`'s two maps, `gen_package_spec` (then run it:
  `PACKAGE_SPEC.md` is generated) and `docs/schemas/README.md`.

```bash
SUPABASE_URL='' .venv/bin/python test_briefing.py   # the spec, history by module, statuses, suggestions, the route (no DB)
SUPABASE_URL='' .venv/bin/python tools/print_briefings.py [package id …]   # each package's briefing beside its programs, for reading
```

## Sharing

**A method, a program or a session is shared as a link** (since 2026-11-25, roadmap 25):
`https://<web host>/s/<token>`, a row in `shares` (`migrations/015_shares.sql`,
`src/share_store.py`) holding a snapshot of what the page shows. `src/sharing.py` builds it in the
sharer's view and reads it in the receiver's.

- **A link carries what its page shows.** A receiver cannot load the sharer's package, so a
  method's link stores the Explore document (`explore_philosophy.describe`) beside the files, and
  the public route never calls the loader for it. The files never leave the server except
  through a save.
- **Ids are rehomed, never shared.** Every id an athlete's package declares starts with
  `u<sha256(user)[:8]>_` and the gate refuses another's. `sharing.rehome` swaps the sharer's
  prefix for the receiver's in each file's text and path; a program's recipe is rehomed the same
  way (a track or phase id may carry the prefix too — the first version rehomed only the package
  id and the receiver's generate answered 422 "has no track"). The sharer's own packages a method
  `borrows_from` travel with it and are installed first.
- **A program is a recipe** (`sharing.program_recipe`, the server's reading of
  `lib/programSource.regenerateSource` from the program's first week): no constraints, loads,
  dates or contract state. The receiver generates it with their own.
- **"Have" is by content.** `availability` compares the digest of the rehomed files with the
  receiver's copy of that id: `have`, `different` (never overwritten without `replace`) or
  `missing`.
- **A link is a snapshot**: it reads the same after the sharer edits or removes what it came from,
  until they revoke it. `user_id` is the sharer, so account deletion empties their links.
- **The web's page is public**: `/s/:token` (`pages/SharedLink.tsx`, outside `ProtectedRoute`,
  frontend-design §13.14) draws a session with `SessionExercises` and opens a movement in place to
  `components/explore/ExerciseFacts.tsx` (shared with Explore's exercise panel). `ShareButton`
  (the session panel today) makes the link and hands it to the share sheet or the clipboard.
  `test_sharing.py --write` records `mocks/fixtures/shares.json`, the documents both clients'
  tests decode.
- **A method's and a program's page** (`SharedMethod.tsx`, `SharedProgram.tsx`) lead with
  `MethodsNeeded` — what the reader has of what the link needs, and Save (Sign in to save when
  signed out; Replace my version only after a 409 `different`). A method is then drawn by
  Explore's own sub-components from the link's document. A program's **Build it for me** loads
  its recipe into the program builder (`lib/shareRecipe.draftFromRecipe`,
  `builderStore.loadFromRecipe`, step 2), so the reader's settings and the preview are the
  builder's own. `ShareButton` is on the session panel, Your methods' cards, a philosophy's hero
  and the Program header; Settings ▸ Account lists the links (`SharedLinksCard`). `YourMethods`
  lists held methods for an account that may not build.
- **The phone opens a link as a sheet** (`trainingcompanion://share?token=…`, `DeepLink.share`,
  `Views/SharedLinkView.swift`, design-system §6.63), kept across a sign-in
  (`DeepLink.survivesSignIn`). A session is drawn with the phone's first blocks view
  (`Views/SessionBlocksView.swift`, §6.62; `ProgramSession.blocks`); a method saves through
  `APIClient.saveShare`; a program's **Build it for me** opens `ProgramBuilderFlow(start:)` on
  the recipe (`BuilderStart`, `BuilderState.apply`). Sharing out is `LinkSharer` +
  `.sharesLinks(_:)` (`Views/ShareLinkSheet.swift`) on the session detail, Program and a
  method card's menu; Settings ▸ Account ▸ Shared links lists them. Words are `ShareWords`
  (the web's `lib/shareRefusal.ts`: change both); `SharedLinkTests` decodes the fixture.

```bash
SUPABASE_URL='' .venv/bin/python test_sharing.py   # rehome, recipe, the routes with two athletes; SQL half on its own database
```

## Program History

`user_programs` holds **one row per athlete** and `save_user_program` upserts it,
so generating a program used to destroy the previous one outright. Nothing
recorded what had been planned, and a planned session's only identity was the
program-relative string `"{week_number}-{DayName}-{idx}"`, which references
nothing. Three consequences, all fixed here: a workout dated inside a finished
block was dropped by the matcher and could never be matched; a stored match
silently re-pointed at whatever now occupied that (week, day, index); and
`session_logs`, keyed on the same string, **merged** one block's set data into
another's row.

- **Three tables** (`migrations/005_program_history.sql`), because three things
  were conflated: `program_versions` is the content (an immutable snapshot,
  deduplicated by skeleton hash), `program_activations` is the timeline
  (append-only, DATE-valued intervals), `planned_sessions` is the geometry (one
  row per planned session per version, on the calendar day it fell on).
- **`session_uid` is keyed on the week's ARRAY INDEX**, never on `week_number`.
  `src/generator.py` numbers weeks from `week_in_program` and, with an event
  date, `phase_calendar.build_remaining_schedule` starts that at the athlete's
  *absolute* week — so a 16-week generate legitimately yields weeks[0..15]
  numbered 16..31, and a partial regenerate splices that onto the kept head. One
  `week_number` then sits at two array indices. (Without an event date a partial
  regenerate used to number its tail from 1 again, so a program read 1, 1, 2, 3;
  since 2026-10-01 the three regenerate paths pass `week_in_program` = kept head
  length + 1 and the tail continues the numbering.) `legacy_key` ('3-Monday-0') is
  descriptive and **not unique**; resolve it as `(user_id, legacy_key, date)`.
- **Dates come from `workout_matcher.session_calendar_date`**, called rather
  than reimplemented: `PUT /api/user/program` does not Monday-align (only
  generate does) so non-Monday starts are real, and both paths must agree.
- **The skeleton hash covers only plan-defining content** — start date, and per
  week index the number, phase, deload flag and each day's (modality, archetype
  id, exercise ids), with days iterated in `DAY_NAMES` order. Everything the
  three self-healing re-saves in `GET /api/user/program` rebuild is excluded, or
  every app open would mint a version; so is every load and slot, because iOS
  re-encodes `reps` through `AnyCodable` and `8` comes back as `8.0`. Days are
  iterated in fixed order because Swift re-encodes the schedule dictionary
  arbitrarily. `content_hash` is separate: same skeleton, different content means
  the snapshot is stale, and it is refreshed in place — but only by a copy at
  least as *rich*, because an iOS save used to strip `goal` and every `slot`.
  Since 2026-10-01 the phone round-trips every key it does not model
  (`JSONValue` extras on each program struct in `WatchModels.swift`, pinned by
  `ProgramRoundTripTests`) and echoes the blend's weights; the richness guard and
  the PUT handler's goal/constraints/validation/coverage_report back-fill stay
  for older builds.
- **Intervals are DATEs computed in Python**, never `activated_at::date` — that
  cast uses the server's TimeZone (UTC on fly.io) and is a day out every evening
  west of Greenwich. The **first** activation runs from the program's own
  `start_date`, which is what lets the program archived on first read own its
  already-elapsed weeks; later ones start the day they are activated. Intervals
  must stay disjoint: two candidate sets on one date inflate the `unambiguous`
  count in `auto_match_indexed` and silently demote auto-matches to suggestions.
- **Archiving is idempotent and happens on read as well as on write.** `PUT`,
  the `persist` branch of generate, and `GET /api/user/program` all call
  `record_version`; the GET path is guarded by `source_revision` so the common
  case is one indexed lookup, not hashing a ~1 MB envelope. Archiving on *read*
  is what captures the pre-strip copy.
- **Rebuilding ahead is the same block carrying on** (since 2026-10-17). A regenerate
  never rewrites a day already behind the athlete: both clients splice the start week
  day by day (web `lib/programSource.spliceRegenerated`, iOS `Regeneration.splice`,
  `keepBefore` = tomorrow for "from tomorrow", today for the injury/schedule/equipment
  regenerates). `record_version` then walks the block's intervals newest first: each
  whose elapsed days the new version plans exactly as they were (modality + archetype per
  slot, `divergence_date` / `carry_over_until`) is closed empty, and the new activation
  runs from the earliest one taken over — reason `continued`. Every match, suggestion and
  log on a session those versions plan as the new one does moves to the new uid
  (`same_sessions`, `_carry_over`), in or out of the version's own interval, oldest
  version first so the log written while a session was in force keeps it. A version that
  rewrites an elapsed day still switches on today. Before this every rebuild left the
  block's matches on the old uids, which `session_scope` and both clients'
  `belongsToVersion` reject, so a week's adherence vanished; a program caught by it is
  repaired with `scripts/restore_elapsed_days.py --user <id>` (dry run; `--apply`).
- **The matcher's index is a union** (`workout_matcher.history_aware_index`):
  the current program first, history overwriting any date it covers. Strictly
  additive — history is empty on a fresh deploy and in local dev with no
  `DATABASE_URL`, and indexing it alone would stop all auto-matching.
- **`session_uid` is resolved in `health_store`, not in the matcher**, so all
  five match writers get it. Resolve it **before** opening a connection:
  `get_conn()` hands out one connection per thread and a nested `with` on it
  returns nothing while swallowing the reason.
- **`session_logs` is scoped to a version** (`migrations/006_session_log_scope.sql`):
  `log_key` is `COALESCE(session_uid, session_key)` and the primary key moved to
  `(user_id, log_key)`. Existing rows keep their old key, so nothing breaks.
  `get_session_logs` answers "this program's log for that key" and hides other
  versions' rows; `get_session_logs_by_uid` is the cross-program reader the
  progression endpoints use.
- **Run `005` before deploying the code.** `src/program_history._ensure_tables`
  is a fallback for a deploy that got ahead of its migration, and it creates the
  tables with row security enabled but *no policy* (deny-by-default) because a
  test database has no `auth` schema. The migration is what adds the real
  per-user policies — these tables live in `public`, which Supabase exposes
  through PostgREST.
- **The Uphill block of 2026-04-27 → 2026-09-20 is a replica** (activation
  `source = 'replica'`, `backups/uphill_replica_2026-04-27.json`). The plan
  trained on in spring was overwritten on 2026-09-28, before history existed;
  on 2026-10-02 it was regenerated from the late-April generator (commit
  `557fa98`, a 0.7/0.3 Uphill + Horsemen blend, event date 2026-08-16, the
  weekly schedule Mon short+mobility · Tue short+mobility · Wed short+long ·
  Thu short · Fri short · Sat long · Sun long+mobility) chosen because it
  reproduces 34 of the 35 session keys the surviving matches carry. Its
  exercises and loads are the generator's, not the athlete's; its sessions,
  dates and the matches and logs attributed to it are real.
- **History starts at deploy.** Programs already overwritten are unrecoverable.
  `scripts/backfill_program_history.py` archives each athlete's current program
  and attributes existing matches and logs where a key resolves unambiguously on
  the workout's own date. It does **not** infer a start date from
  `(workout.date, session_key)`: that is wrong by
  `(week_number - 1 - week_index) * 7` days — fifteen weeks in the absolute-week
  case — and undefined when a week number repeats.

## Running the iOS App

**Every iOS change ends in the simulator.** A green `xcodebuild` says the code
compiles, not that the screen still works — so after touching anything under
`ios/`, rebuild, reinstall and relaunch the app before reporting the work done,
and look at a screenshot of the screen you changed:

```bash
./ios/run_sim.sh                      # build + install + relaunch on a booted sim
./ios/run_sim.sh /tmp/after.png       # …and screenshot the result
```

The script boots `iPhone 17 Pro` (override with `SIM_DEVICE=`) if nothing is
booted, and always terminates the old copy first so the running app is the code
that was just built.

**A simulator talks to the local API unless it is told otherwise** (since 2026-11-29).
Every simulator launch — the unit tests' host app included — used to read the athlete's
production data, and on 2026-11-27 Supabase's monthly transfer quota ran out. The local
Flask server has the local dev program and needs no account. The target is the app's
`apiBaseURLOverride` default (`APITarget.swift`: with nothing stored a simulator resolves
to `localhost:8000`, a device to production; `API_BASE_URL` in the launch environment wins
for one launch), and a choice persists in the simulator until changed. Production from a
simulator is asked for by name, and `run_sim.sh` says so on every launch while it is
chosen. Deep links open any section without tapping — the Simulator window is not
scriptable:

```bash
./ios/run_sim.sh /tmp/today.png                                                        # local API, Today
ROUTE='trainingcompanion://analytics?section=progress' ./ios/run_sim.sh /tmp/p.png
LOCAL_API=0 ./ios/run_sim.sh                                                            # production, on purpose
LOCAL_API=1 ./ios/run_sim.sh                                                            # back to the local API
```

Routes: `today`, `workout-complete[?id=…]` (the Workout complete sheet, newest workout if no id), `program?section=overview|calendar|history`
(`&phase=<n>|compare` pushes a phase's screen or Compare phases from Overview),
`analytics?section=progress|blocks|load|recovery` (`overview`, `development` and `program`
still alias Load, Blocks and Progress; `&measure=<entry id>` or `&exercise=<id>` selects it on Progress's chart,
`&open=readiness|sleep|hrv|resting-hr|checkins` a Recovery one, `pmc|load-focus|mix|weekly` Load's, `score|scorecard|intensity|movement|workouts` Progress's (`shapes` aliases workouts), `block-load` Blocks'), `log?section=workouts|linking|sessions` (`suggestions` aliases Linking; Log opens on Linking, which lists only days with a planned session, session first — design-system §6.19; debug builds take `SIMCTL_CHILD_TC_LINKING_ALL=1` for All days and `TC_LINKING_PICK=1` for the first session's workout picker),
`profile?section=…`, `share?token=<token>` (a shared link's sheet) (`DeepLink.swift`, routed through `AppRouter`). The route travels
in the launch environment (`SIMCTL_CHILD_TC_ROUTE`), because `simctl openurl` makes
iOS ask "Open in Training Companion?" and nothing can tap that. Screens behind a tap
(the swap sheet, the exercise sheet) are still out of reach; test their models.
The workout player opens from the launch too, in debug builds (`WorkoutPlayerDebug`):
`SIMCTL_CHILD_TC_ROUTE='trainingcompanion://session?key=<key>'` with
`SIMCTL_CHILD_TC_PLAYER=<key>` starts that session's player afresh (a kept workout is let
go); `TC_PLAYER_STEP=<n>`, `TC_PLAYER_RUN=1` (Start), `TC_PLAYER_LAPS=<k>` (the primary
button k times; a set is logged as prescribed), `TC_PLAYER_PAUSE=<seconds>` (Pause that long after the start), `TC_PLAYER_END=1` (the end screen),
`TC_PLAYER_SAVE=1` (and Save workout pressed, so the log form follows). The session log form opens the same way (`SessionLogDebug`):
`SIMCTL_CHILD_TC_LOG=<key>` with the session's route, and `TC_LOG_SAVE=<seconds>` ticks every
exercise and saves after that long (stop the API in between to see an unsent log). Launching another app (`simctl launch … com.apple.Preferences`)
puts the Live Activity in the Dynamic Island.
`SIMCTL_CHILD_TC_MOVE=<week index>-<Day>` with the calendar's route opens that day's Move sheet
(debug builds; its first session's).
A simulator that has never answered the Health sheet shows it on every launch, over
whatever route was asked for; `SIMCTL_CHILD_TC_SKIP_HEALTH=1` skips the request in
debug builds (`HealthKitManager.skipsAuthorizationRequest`). `SIMCTL_CHILD_TC_TIPS=hide`
(or `show`) keeps the two TipKit tips out of (or in) a screenshot.
Settings ▸ Diagnostics shows the current API target and, in debug builds, the switch.
The program builder (`Views/ProgramBuilder/`, a file a step) opens on launch in debug
builds with `SIMCTL_CHILD_TC_BUILDER=<step>[:<philosophy id>[,<id>…]]` (`BuilderDebugLaunch`; `TC_BUILDER_COMPARE=1` scrolls step 1 to Compare, `TC_BUILDER_FIT=1` step 2 to Fitting Your Days).
Its first step leads with the athlete's own methods and the way to describe one (roadmap
21.6, design-system §6.61): `MethodBuilderViews.swift` over `MethodModels.swift`, whose
`MethodBuildWords` are the web's `lib/methodBuild.ts` — change the words in both.
`SIMCTL_CHILD_TC_METHOD_BUILDER=describe | revise:<method id> | build:<build id>` opens the
describe form or a build; a local API with `ANTHROPIC_API_KEY` set to anything and
`build_worker.BUILDER` replaced by a scripted builder shows every state without a model.
Never generate, adjust or swap from a simulator pointed at production.

**Releases.** `ios/VERSION` is the version testers see (MAJOR.MINOR.PATCH:
minor for a batch of features, patch for fixes only; started at 1.1.0 on
2026-10-15 after every build had shipped as 1.0); the build number is the
commit count. `./ios/archive.sh` passes both to all five targets and refuses
to archive when the project's `MARKETING_VERSION` differs from `ios/VERSION`,
so bump both in one change. With the App Store Connect key in the login
Keychain (`ios/tools/store_asc_key.sh`, once, from 1Password) `./ios/archive.sh`
uploads by itself — no 1Password, nobody at the Mac; without it, upload from
Xcode's Organizer (the account-based command-line upload fails "Failed to Use
Accounts"). Then tag it `ios-v<VERSION>`. The watch app rides inside the phone
app with the same version and build; on the tester's phone TestFlight's
*Automatic Updates* and the Watch app's *Automatic App Install* make it follow,
and Settings ▸ Apple Watch says *App not installed* when it did not
(`docs/watch.md`, Releases).

The unit tests live in `ios/TrainingCompanionTests/`, a synchronized folder on
the `TrainingCompanionTests` target, so a new test file needs no project edit:

```bash
./ios/run_tests.sh                        # the whole bundle, same simulator rules
./ios/run_tests.sh ProgramCodableTests    # one class, or Class/testMethod
```

A test that lets an `AppState` go out of scope must be `async`: the class is
`@MainActor`, its deinit is isolated, and the Xcode 26.2 runtime aborts an
isolated deinit that runs outside a Task — which is where a synchronous XCTest
method runs. `CurrentWeekIndexTests.swift` explains it at the top.

To drive the UI, the simulator maps device points to screen coordinates through
`group 1 of window 1` — its AX position is the top-left of the device screen and
its size is the screen in points (a screenshot's pixels ÷ the device scale):

```bash
osascript -e 'tell application "System Events" to tell process "Simulator" \
    to get {position, size} of group 1 of window 1'    # e.g. 1812, 105, 402, 874
osascript -e 'tell application "System Events" to click at {1812, 105}'
```

## Checks

**Every check runs locally, before the push; GitHub runs none** (since 2026-10-26;
the Training contracts and Frontend Build workflows are gone, Deploy API and Cloudflare
Pages still deploy). **A merge is not a deploy until its Deploy API run exists**: on
2026-11-27 GitHub made no run for #354's push and production stayed a commit behind
with nothing to re-run. After a backend merge look at `gh run list --workflow
deploy-api.yml`; when the commit has no run, `gh workflow run deploy-api.yml` deploys
master as it stands, and `scripts/deploy_api.sh` does the same from this Mac without
GitHub (a clean export of `origin/master`, `--ha=false`, the one-machine check; it
needs `fly auth login` and refuses beside a run in flight). The shared hooks in `../code-checks` (`core.hooksPath`; once per
machine `../code-checks/install.sh`) call `checks.sh`: at commit the syntax of the
changed Python and each changed data YAML against its schema; at push, by the paths the
pushed commits touch:

- **backend** (engine, data, schemas, API, tools, tests, migrations) — every command of
  `checks/python_suites.yaml`, run by `tools/run_checks.py` in a clean checkout of the
  pushed commit outside the repository (no `.env`/`.env.local`, database and Supabase
  variables blank, the gitignored `data/*.fit` copied in), in parallel; the three suites
  that drop tables each on a database made and dropped for the run, skipped — never run
  on `training_test` — without a local Postgres. The list is the registry:
  `run_checks.py` fails while a root `test_*.py` is in none of its sections,
  `package_fidelity` counts a cited root test only when it is listed, and
  `check_package_status.py` holds the package README's gate table to it. A package's
  own tests (`data/packages/<id>/tests/test_*.py`, since 2026-10-31) are found, not
  listed, run beside the suites with the checkout on `PYTHONPATH`, and take the
  package from their folder (`PKG`), so a copied or renamed package's tests still run
  (`test_package_dropin.py` runs its copies'); a rule cites one as
  `test:tests/<file>::<fn>`. Engine tests, and a test reaching several packages, stay
  at the root.
- **frontend** — lint, `npm run build` (tsc + vite), vitest (`npm ci` first in a
  worktree without `node_modules`).
- **ios** — `./ios/run_tests.sh` on a booted simulator.
- **garmin** — the release build (all devices) in the clean checkout, `test_watch_spec.py`
  and `check_code_neutral.py`; the core's `--test` needs the open simulator and stays manual.

`../code-checks/try.sh pre-push --all` runs every area by hand; `.venv/bin/python
tools/run_checks.py --only test_selection.py` one suite as the hook would. A worktree
needs the hooks path absolute (`git config core.hooksPath <abs>/code-checks/hooks`): the
relative one resolves from `.claude/worktrees/<name>/` to nothing, and git then runs no
hook at all.

Run this after touching analytics, a package's `analytics.yaml`, the matcher's
zone edges or the session-log path (needs `SUPABASE_URL=''` for the routing checks):

```bash
SUPABASE_URL='' .venv/bin/python test_program_analytics.py   # engine, specs, primitives, routing (no DB)
.venv/bin/python test_development_analytics.py               # development across programs, on a throwaway history (no DB)
SUPABASE_URL='' .venv/bin/python test_workout_metrics.py     # the per-workout metrics cache and the load routes' reader (no DB)
SUPABASE_URL='' .venv/bin/python test_workout_analysis.py    # one workout's analysis, pinned to the browser's golden values (no DB)
SUPABASE_URL='' .venv/bin/python test_load_summary.py        # Analytics ▸ Load's summary and its route (no DB)
```

**Numbers are computed on the server and shown by both clients** — a workout's
zones, TRIMP, training effect, recovery, decoupling and best efforts
(`analysis`), Analytics ▸ Load's totals and mixes (`/health/load/summary`) and
Today's completion (`scorecard.weeks`). The phone's `AnalyticsEngine` is only a
labelled fallback; the web has none. When the two clients' copies existed they
disagreed: the phone bucketed with the old Friel edges, both clients' normal
CDF was wrong (Φ(mean) ≈ 0), and two different numbers were called
"Development". Add a new number to the server, not to a client.

Before anything that changes production structure (a migration, a backfill):

```bash
scripts/backup_prod.sh                    # pg_dump 17 + restore-test + row-count compare; exits 1 on mismatch
```

**Package fidelity** (`docs/package-fidelity/`): the method for checking and improving a
package against its source — every rule into data, no invented structure, an inventions
ledger. Each package keeps its **record** in its own folder (since 2026-10-21):
`data/packages/<id>/fidelity.yaml` (sources with how much was read and when; rules `R1…`
with what they `cite` and what they are `enforced_by` — `data:<file>#<path>`,
`checks:<track>/<phase>.<key>`, `week:<id>`, `test:<file>::<fn>` (`tests/<file>` in
the package's own folder); inventions `I1…`
with where they are `implemented_by`; `currency`; `excluded_tracks`; the shape) and
`source_weeks.yaml` (the source's own example weeks and progressions, transcribed;
`src/source_weeks.py` generates and compares only the fields written), beside the
prose dossier `data/packages/<id>/dossier.md`, which names every id. The status is
**earned, not chosen**: `tools/evaluate_packages.py` grades every package × track on six
dimensions — Source, Execution, Robustness, Data, Measurement, Portability — each criterion pass,
partial or fail (`src/package_eval.py`, the table in the README, today's grades in
`scorecard.md`), never a blended number. Source is computed from the record
(`src/package_fidelity.py`: debt is a rule nothing enforces; a claim, contract, template,
hand-entered standard or lead measure counts only when a rule or invention names it; S5
is the source weeks reproducing), never declared. It generates the fidelity profiles and
its own (every level, a knee flag, three days, 30 minutes, one bell) in one parallel pass
with the exercise reach (D2) and the source weeks, runs `check_fidelity.gate` on the same
programs, ratchets each package's `records/scorecard.json` — a worse grade fails, and so does a
better one left unrecorded (`--update-baseline`; `--accept-worse` for a stricter grader)
— and writes each package's `records/status.yaml` from its record and grades: never edit it by hand
(`audited`: every criterion but hygiene passes on every track not in `excluded_tracks`).
CI (`.github/workflows/training-contract.yml`) runs every gate the README's table names;
`check_package_status.py` fails when the two part.
**A package's records are its own** (since 2026-10-31): the gates' baselines, golden hashes
and status live in `data/packages/<id>/records/`, the dossier beside them
(`src/package_records.py`); nothing outside the folder names a package.
**No code names a package** (Portability, X1/X2; X3, hygiene, whether the lead measure is recorded on the wrist — each watch template's `records` in `watch_vocabulary.json`, docs/watch.md): `tools/check_code_neutral.py` fails on
any string literal in `src/`, `api.py`, `mcp_server.py`, `frontend/src`, the iOS, Apple
Watch and widget sources or `garmin/core/source` that is an id one package owns (or a
two-part prefix of its ids) — no baseline, there are none left. What used to: the level
concepts are commons data (`data/commons/level_concepts.yaml`), a split day's mobility
session prefers an archetype that declares it `complements` the day's modality, both
builders name required movements from `entry_requirements.exercise_names`. A contract
module's `advice` is the method's recommendation, said in the advancing blocks' notes and
never enforced (Wildman's repeat after a week off). `test_package_dropin.py` copies three
packages (contract, templates, scheduler) under new ids into `TRAINING_PACKAGES_DIR`
(`loader._PACKAGES_DIR`; every module finds packages through it) and runs them through
validation, generation, the API, the watch payload, analytics and the scorecard with the
repository unchanged. **Two roots** (since 2026-11-13, roadmap 20.3): the shipped packages (`loader._PACKAGES_DIR`,
fail-fast) and, for the caller in context, an overlay of its own packages (`loader.overlay(dir)`,
a context variable — always reset; a new thread starts without one). A module never joins a
path onto the packages directory: `loader.package_dirs()`, `package_dir(id)`,
`package_files(...)`. The overlay only adds (a shipped id keeps the shipped copy) and a package
in it that does not load is set aside alone (`loader.quarantined()`). **Anything kept from the
packages is kept per view** — `loader.view_store(name)` or `@loader.scoped_cache`, never a module
global or `lru_cache` — and `api.invalidate_package_data()` is the one call that forgets it.
**An athlete's own packages** (since 2026-11-13, roadmap 20.5; behind the builder's gate, below): rows in `user_packages` (`migrations/013_user_packages.sql`, a capped file map),
laid out per athlete by `src/package_store.py` and named as the request's overlay by `require_auth`
(`auth._as_user`; a thread that serves no request names it itself, as the Garmin worker does).
`POST /api/packages {files, dry_run?}` installs through every gate with the owner's id prefix
(422 with the problems), `GET /api/packages[/<id>]`, `DELETE` (409 `in_use`). The `@static_json`
reference routes need no sign-in, and with one add the athlete's own packages: a variant built in
their view, kept bounded beside the shared answers (`api._USER_STATIC`, keyed by their overlay
directory), sent `private`; the shared answers and the image's build are never touched (20.4).
**A package may add vocabulary** (since 2026-11-13, roadmap 20.6): `vocabulary.yaml` — `modalities`
(a modality with its `family` and `display`), `movement_patterns` (`regions`, `excluded_by`: the
injury flags that rule it out) and `equipment` (id, label; both clients' pickers list it — "From your packages" on the web,
"From your methods" on the phone) — for itself and whoever borrows from it (`loader.load_vocabulary`).
Never a commons id. The web draws a served modality it does not know (`registerModalities`); slot
types, progression and contract models, phase kinds, levels, intensities, watch templates and
icons stay the engine's.
**How to write a package is one document**: `docs/schemas/PACKAGE_SPEC.md` (ships in the image;
`GET /api/dev/package-spec`, the MCP server's `get_package_spec`). Its lists and its worked example
(`test_packages/scratch_minimal`, written from nothing) are generated — after a change to the
commons' vocabulary, a schema enum, the gate's stages or that package, run
`.venv/bin/python tools/gen_package_spec.py` (`--check` is a push gate).
**The package builder** (roadmap item 21; production steps open, 21.8): an athlete describes a method and a model
writes the package. The athlete reads *method*; the code keeps *package*. `PACKAGE_BUILDER` = `off |
dev | all` (default `dev`: the `dev` role in the verified token's `app_metadata.roles`,
`auth.has_role`; local dev is allowed) gates `/api/packages` and the builds
(`api.require_builder`); removing or renaming a method the athlete holds, and saving a shared one,
are refused only when it is `off` (`api.require_methods` — no model is called). `GET /api/methods`
always answers 200 with `available`, a `reason`, the athlete's methods (also for an account that
may not build: it may hold ones saved from a link), their builds and the limits
(`test_builder_access.py`). **A build is a row a
worker thread runs** (`package_builds`, `migrations/014`; `src/build_store.py`,
`src/build_worker.py`): `POST /api/methods/builds` queues it, `GET …/<id>` is what clients poll,
`POST …/<id>/cancel` stops it. The worker saves the draft and transcript after every turn, beats a
heart, and a build whose worker died is claimed again — never keep a build's state in memory. It
holds the one heavy slot (`src/heavy.py`) only around a gate check (`test_package_builds.py`).
**The model loop is `src/package_builder.py`** (the worker's `BUILDER`): Claude Opus 5.5 through the
Anthropic SDK, which is imported with the first build and never at startup (it adds ~70 MB to the
worker — keep it out of module scope). The system prompt (instructions + `PACKAGE_SPEC.md` + the
four core schemas) is the same bytes for every build and cached; what differs goes in the first
user message. The model works through nine tools on a draft kept in the row; `check_package` is
the real gate plus the whole program generated as the athlete who asked (`athlete_program`: every
week in lines, and `check_these` — a written load the prescription drops, a load that starts again
at a new phase; the gates cannot tell a program that passes from one that is right), and a package the
builder writes may leave no session unserved and no slot empty — the gate reports those as
**warnings** (`package_gate._coverage_warnings`), the builder as problems. History is append-only
and each completed turn is saved, so a restart resumes; budgets are `package_builder.LIMITS`. Tests
script the model at `package_builder.MODEL_TURN` (`test_package_builder.py`); the real model is
called only by `tools/eval_package_builder.py --run` and `--questions` (the question pre-pass alone on each
case, printed for reading), **which cost money — ask first**.
**On the web the builder is part of the program builder** (`/program/new`): a Your methods group in
the first step's philosophy list (`components/methods/YourMethods.tsx`), `/program/new/method`
(describe, or `?revise=<id>`) and `/program/new/method/<build>` (progress, then the method) —
`pages/MethodBuilder.tsx`, words in `lib/methodBuild.ts`, hooks in `api/methods.ts`. A finished
build or a delete calls `refreshAfterMethodChange`: every query that lists packages was read before
the method existed. The builder sends **no `priority_overrides` that only repeat the source**
(`buildPostBody`): the override replaces the goal's priorities, and the web's vector once knew only
the compiled modalities, which zeroed a package's own. After a change to the methods or builds
routes' answers, `test_package_builder.py --write` re-records `mocks/fixtures/methods.json` and
`builds.json`. **A method's words change without a build** (since 2026-11-23, roadmap 21.10):
`PATCH /api/methods/<id>` `{name?, summary?, tracks?, sessions?}` writes names, summaries and
notes into the package as its next revision (`src/method_edits.py`, `package_store.edit_text`) —
no model, no smoke generate, the package's status and engine revision left alone; ids, numbers
and structure answer 422 (`not_editable`: they change with a revise), and the edit is refused
only for a schema or id problem it brought. The program built from the method takes the new
names at once (`method_edits.rename_in_program`, never a version); earlier blocks keep theirs.
Rename is on the method card in both builders (web `RenameMethodDialog`, iOS the card's menu);
on the web the method's Explore page has Rename · Revise and an Edit switch that turns its words
editable in place (`components/methods/MethodEdit.tsx`); `test_method_edits.py`. **A build may be preceded by a round of questions** (since 2026-12-13, roadmap 21.13). `data/commons/builder_questions.yaml` is what decides a package beyond
the form's four answers (goal, progression, week shape, starting weights, length, easier weeks,
limits, source, the nearest form of what the engine lacks); `src/build_questions.ask` puts at most
four to the athlete — a Sonnet pre-pass reads the description and says what is `known`, what to ask
and, by leaving it out, what is `assumed`; its reply is held to the list (`_held`), and when it
fails the list asks in its own words, so a round never stops a build. Nothing is stored: the
answers ride in the build request (`read_round`, 422 when one does not stand) and
`package_builder.first_message` says them to the builder in the list's own `means` — an option's
`means` names the engine form to write and its `forms` are held to the schemas by
`test_build_questions.py`; the pre-pass's and the client's rewordings are for the athlete only. The
profile's injury flags are put into the request by the server (`api._profile_injury_flags`, never
the body's), said in the first message and used by the program a check shows. After a change to
the list or the route's answer, `test_build_questions.py --write` re-records
`mocks/fixtures/method-questions.json`, which both clients' tests decode. Both clients ask before
they build and draw the round between Describe and the build — web
`components/methods/MethodQuestions.tsx` over `components/shared/OptionList.tsx` (frontend-design
§13.16), phone `MethodQuestionsView` (design-system §6.60; debug builds:
`SIMCTL_CHILD_TC_METHOD_QUESTIONS=1` beside `TC_METHOD_BUILDER=describe`) — with the pure half in
`lib/methodBuild.ts` and `MethodBuildWords` (`roundAnswers`: an answer a question answered, as
assumed everything else): change both. A round that cannot be had starts the build without one.
Dev Lab ▸ Builds shows a build's round beside its request (`build_questions.for_report`).
**What a build did is Dev Lab ▸ Builds** (`/dev?tab=builds`, `src/build_report.py`): read it
after any change to the prompt, the spec or the budgets — the checks' problems by kind say what the
model keeps getting wrong, the per-turn tokens (`usage.per_turn`) where the output goes.
`src/package_gate.check_package(folder)` is every gate for one folder, in process and as data
(files, schema, ids, a smoke generate of every track and phase, provenance — `src/package_smoke.py`
is check_styles' loop and check_provenance's audit, which both tools call; roadmap 20.2).
`tools/print_package.py <id>` prints a package's programs beside its
rules for the output review, recorded in the record's `reviews` (S6, hygiene).
A phase's `checks:` may now state its defining claims — `max_substituted_share`,
`modality_outnumbers`, `max_archetype_share`, `min_distinct_archetypes`
(`fidelity.claim_violations`) — which the gate checks and a contract's
`verify_phase_rules` refuses to save broken. Injury flags name only catalog ids, each
substitution pair inside one package (`validate_entities`).
Starting Strength runs as a training contract (since 2026-10-20): Workouts A and B
alternate by a module's `variants` + `rotation`, the Texas Method is its intermediate
track (`track_for_level` routes a request with no track by level), and
`load_per_exposure` prescribes kg from what each lift made — a miss repeats, two
reset 5 % (after the first reset the week's second squat is a light day, after the
second the squat, bench and press run 5×3; a third stall finishes the lift), a lift
with no weight works up on the day; layoff resets are the module's `advice`; the one-tap confirm takes
`lifts: {id: {made, weightKg}}` (docs/logic/training_contracts.md).
**A checkout reads its own `.env` only** (since 2026-11-29): `api.py` and
`run_migration.py` load the file beside them. A bare `load_dotenv()` walks up the tree,
and from a worktree under `.claude/worktrees/` it found the main checkout's production
`.env`, so a test or a dev server there used the production database unasked. A worktree
therefore runs with no database until given one (`DATABASE_URL=… `); the `scripts/`
that are meant for production still walk up, so blank `DATABASE_URL` and `SUPABASE_URL`
before running one of those from a worktree.

Run these after touching engine code or package data:

```bash
.venv/bin/python tools/validate_entities.py --all -q     # YAML vs docs/schemas (packages, commons, standards); no id two packages declare
.venv/bin/python tools/add_package.py <id> [--check]     # a new package folder: check it, record its baselines and golden hashes, stub its dossier
.venv/bin/python tools/gen_client_vocab.py [--check]       # the clients' vocabulary tables and the schemas' equipment enums, from the commons
.venv/bin/python test_client_vocab.py                    # those tables are current and no client keeps its own
.venv/bin/python tools/check_provenance.py               # no package leaks; 11 philosophies x 3 profiles
.venv/bin/python tools/check_provenance.py --coverage    # coverage gaps + authoring problems
.venv/bin/python tools/check_styles.py                   # every philosophy x track x phase generates on its framework; every track blends
SUPABASE_URL='' .venv/bin/python test_phases.py          # tracks, phase text ownership, start phase, event date, legacy picks
SUPABASE_URL='' .venv/bin/python test_composition.py     # several tracks: request, shares, cuts, real compositions, the API
.venv/bin/python test_single_lane_golden.py              # every one-track program unchanged (~6 min; --record only on purpose)
.venv/bin/python test_provenance.py                      # source-policy rules
SUPABASE_URL='' .venv/bin/python test_week_numbering.py  # a partial regenerate's tail continues the numbering
SUPABASE_URL='' .venv/bin/python test_today_session.py   # the watch's today-session: completed flags, tomorrow, ?spec=1, progress
.venv/bin/python test_last_time.py                       # each exercise's last time, for the watches
SUPABASE_URL='' .venv/bin/python tools/evaluate_packages.py   # the scorecard, the fidelity gate, orphans, source weeks; --report docs/package-fidelity/scorecard.md, --update-baseline (writes status.yaml)
.venv/bin/python test_package_eval.py                    # each scorecard grader on hand-built programs and records (no generation)
.venv/bin/python test_source_weeks.py                    # a source week against hand-built programs: structure, numbers, silence
.venv/bin/python tools/check_code_neutral.py             # no code (server, web, iOS, watches) names a package
.venv/bin/python test_package_dropin.py                  # three packages under new ids need no code change, end to end
SUPABASE_URL='' .venv/bin/python tools/print_package.py <id> [--profile ideal]  # its programs beside its rules, for the output review
.venv/bin/python tools/check_fidelity.py                 # the fidelity rules alone (evaluate_packages runs the same gate); --report docs/fidelity-report.md
SUPABASE_URL='' .venv/bin/python tools/check_exercise_coverage.py -v  # each package's reach by track and level (evaluate_packages gates the orphans)
.venv/bin/python tools/check_package_status.py           # records name their own tracks; each records/status.yaml is what its record + recorded grades write; README gates = CI
.venv/bin/python tools/check_analytics.py                # every declared analytics measure applies in some track; every headline leads somewhere
.venv/bin/python test_fidelity.py                        # each fidelity rule on hand-built weeks (no generation)
SUPABASE_URL='' .venv/bin/python test_selection.py       # what the generator picks: SS A/B, pinned lifts, deloads, gaps, cadence
SUPABASE_URL='' .venv/bin/python test_phase_summary.py   # Program ▸ Overview's phase_summary, served and never stored
SUPABASE_URL='' .venv/bin/python test_devlab_trace.py    # the Dev Lab's recorded trace has the server's shape; --record after a trace change
SUPABASE_URL='' .venv/bin/python test_constraint_impact.py  # what each constraint changes against the reference, and which (Dev Lab ▸ Impact)
SUPABASE_URL='' .venv/bin/python test_temporary_change.py   # a constraint for a period: splice, unfit sessions and stand-ins, the routes on two real programs; --write re-records the clients' fixture
SUPABASE_URL='' .venv/bin/python test_schedule_fit.py       # compress: a templated week's fold, the contract's ladder, real tracks through the route
SUPABASE_URL='' .venv/bin/python test_profile_effects.py    # how each profile choice bears on a track, read from the package; --write re-records data/profile_effects_fixture.json
SUPABASE_URL='' .venv/bin/python test_refusals.py           # the refusal shape, patches, follow_fixes, one refusal a cause through the routes; --write re-records data/refusal_fixture.json
SUPABASE_URL='' .venv/bin/python tools/check_refusals.py [package id …] [-v]  # every track x a matrix of athletes: no refusal without the right reason; -v prints each
SUPABASE_URL='' .venv/bin/python test_model_map.py       # Dev Lab ▸ Model Interactions' map (tools/model_map.json): each interaction anchored in the code; --write re-records the web's copy
SUPABASE_URL='' .venv/bin/python test_portability.py     # Dev Lab ▸ Builder readiness' report; every open gap still anchored in the code, every closed one held by a test; --write re-records the web's copy
.venv/bin/python test_package_gate.py                    # src/package_gate.check_package: one folder through the gates' checks, as data
SUPABASE_URL='' .venv/bin/python test_package_builds.py   # a build as a durable job, scripted builder; SQL half on its own database
SUPABASE_URL='' .venv/bin/python test_builder_access.py   # who may use the package builder: flag, dev role, GET /api/methods
SUPABASE_URL='' .venv/bin/python test_build_questions.py   # what the builder asks before it builds: the list, the pre-pass scripted, the round in the request; --write re-records the clients' fixture
SUPABASE_URL='' .venv/bin/python test_session_add.py       # what can be added to a day: settings over the profile, every package's sessions, why not, the fix; --write re-records the clients' fixture
SUPABASE_URL='' .venv/bin/python test_session_compose.py   # a session written from the athlete's words, model scripted: what it is shown, the repair turn, gate, cap, the stored readers; --write
SUPABASE_URL='' .venv/bin/python test_earned_progress.py   # steps earned from the log: made, missed, re-based, light days, a tail, the routes
SUPABASE_URL='' .venv/bin/python test_manual_builder.py    # sessions composed by hand: blocks ⇄ archetype, the package, the routes; --write re-records the web's fixture
.venv/bin/python test_written_progress.py                # a slot's own weight and steps under as_written
SUPABASE_URL='' .venv/bin/python test_private_packages.py  # an athlete's own packages: store, install through the gate, routes; SQL half on its own database
SUPABASE_URL='' .venv/bin/python test_package_vocabulary.py  # a package's vocabulary.yaml: modalities and patterns of its own
.venv/bin/python tools/gen_package_spec.py [--check]     # the package spec's generated lists and worked example
SUPABASE_URL='' .venv/bin/python test_package_spec.py     # the spec: what it says, where it ships, how it is served
.venv/bin/python test_package_overlay.py                 # the loader's overlay: adds for its caller, never replaces, quarantines; caches per view
.venv/bin/python test_add_package.py                     # one package's baselines recorded, every other's kept; add_package's refusals
SUPABASE_URL='' .venv/bin/python test_explore_links.py     # Explore's lineage: slot links by the selector's rule, progression, movements
SUPABASE_URL='' .venv/bin/python test_explore_philosophy.py  # Explore's philosophy page: weeks from contracts and templates, mixes, rules, sessions; --write re-records the web's fixture
```

**A hand-built session is edited in Explore, in a dialog** (`?editSession=<id>|new`,
`components/sessions/EditSessionDialog.tsx`, frontend-design §13.15): *Edit session* on My
sessions' Sessions tab and its archetype detail, *New session* / *Compose a session* to
start one — the same editor as below, with one exercise search above the blocks and a
Replace on each movement that offers what is alike first (`lib/sessionBuilder.similarExercises`).
Every athlete may: the `/manual/sessions` routes take the methods' gate, not the builder's,
and the web reads `sessions` on `GET /api/methods` (not `reason`, which is the builder's).
A session of one of the athlete's methods (one the builder wrote) opens in the same dialog
(`&editIn=<method id>`, `/api/methods/<id>/sessions/<archetype id>`): the server says first
what a save would change beyond the edit, keeps everything the method wrote that the editor
does not show, and installs the method as its next revision; *Use it there* composes the
method's days ahead again from their parts. `test_method_sessions.py` holds it on
`test_packages/method_sessions_fixture`, a method in the builder's own spellings.

**Sessions are composed by hand in Dev Lab ▸ Session builder** (`/dev?tab=session`, roadmap 24.3):
`components/sessions/editor/SessionEditor.tsx` is the editor (controlled: the draft is the
caller's, every edit goes out through `onChange`; the blocks, the library and the preview are its
siblings there), `components/devlab/sessionbuilder/SessionBuilderPanel.tsx` puts it on the page
with the persisted draft and the saved sessions, `lib/sessionBuilder.ts` holds every edit as a pure
function (block kinds and the fields each takes, what a dropped exercise becomes, the search's
ranking), the draft lives in `store/sessionBuilderStore.ts`, and the server reads it
(`POST /api/manual/preview`) — the builder words no prescription. After a change to the
`/manual` routes' answers, `test_manual_builder.py --write` re-records
`mocks/fixtures/manual-sessions.json`. **The screen starts as a name and one exercise field,
and the rest is asked for** (since 2026-11-26): the library is a column behind Browse exercises;
the blocks are one list, each block choosing its own Part (`stage`; a part's heading shows only
once a block is outside Main work); a note is behind "Add a note" (`NoteField`); the one Add
block appears once every block has its exercise (`blockReady`). **It is worked from the
keyboard**: Tab runs in the order of the work (name, kind, blocks, Add block, New, Save),
⌘/Ctrl+Enter saves, a number is one tab stop (the arrow keys step it), the library's list is one
tab stop (arrows move, Enter adds), and after every edit the panel puts the focus on what comes
next (`Focus` in `SessionEditor.tsx`: a picked exercise's first number, a new block's
exercise field, the control that moved a block) — an edit that leaves the focus on `<body>` is
a bug, and `SessionBuilderPanel.test.tsx` holds each case.

**Programs are laid out by hand in Dev Lab ▸ Program builder** (`/dev?tab=program`, roadmap 24.4):
a day takes one of the athlete's sessions or **any session in view** (the shelf's All sessions,
`lib/programBuilder.shelfSessions` over `/api/archetypes`). Another package's session is
borrowed by reference — a category `x_<id>` and `borrows_from … kinds: [archetypes, exercises]`
(`manual_builder.borrowed_sessions`, `compose`) — never copied, so a program needs no saved
session of the athlete's own; the athlete's own have Edit session on the shelf and in
Explore's session browser.
`components/devlab/programbuilder/` draws, `lib/programBuilder.ts` holds every edit as a pure
function, the draft lives in `store/programBuilderStore.ts`, the server reads it
(`POST /api/manual/tracks/preview`) and answers the constraints that build it as laid
(`startWith`). Preview opens the existing `/program/preview` with `?back=<path>`: a draft that
did not come from the four-step builder returns there on Back and on a reload, and Start
leaves the four-step builder's own state alone. `test_manual_builder.py --write` re-records
`mocks/fixtures/manual-tracks.json` too. **It is laid out and worked as the session builder is**
(since 2026-12-03): the shelf is a column behind Browse sessions (Escape puts it away), New and
Save close the page, ⌘/Ctrl+Enter saves. Every day that has room leads with one field
(`DayField.tsx`): type and any session in view shows under it (`lib/programBuilder.findSessions`:
the athlete's own first), the arrow keys choose, Enter places; empty, the arrow keys move between
days and Backspace takes the day's last session off. Tab goes day to day — a placed session is
dragged by the pointer and moved from its menu, so it is one tab stop — and after every edit the
panel puts the focus on what comes next (`Focus` in `ProgramBuilderPanel.tsx`: the next day's
field when a day fills, a new week's Monday); `ProgramBuilderPanel.test.tsx` holds each case.

**The trace says what each engine decided** (roadmap 20.9): every week its `engine` and `tests`;
a contract's `scheduler.contract_week` (modules, minutes, steps, the placement chosen and the next
best, scored) and each session's `module_steps`; a template's `scheduler.template` (days kept and
dropped, each pool's rotation, what was passed over and why); a composition's `lane_weeks`. Asking
for it never changes the program (`test_devlab_trace.py`).

**How the model's parts act on each other is data** (`tools/model_map.json`, served by `GET
/api/dev/model-map` with which engine each track runs on; Dev Lab ▸ Model Interactions only lays it
out). An interaction that changes — a function renamed, a rule moved — is a change to that file:
its `anchors` are checked on every push.

Pipeline Trace draws the engine that built each week (`components/devlab/EngineWeek.tsx`), takes a
second track for a composition, and can be linked to: `/dev?philosophy=<id>&track=<id>&second=<id>
&days=4&equipment=all&step=schedule&run=1` generates on arrival.

The Dev Lab's panels render a recorded `generate?trace=1` answer
(`frontend/src/mocks/fixtures/traced-programs.json`) in
`components/devlab/DevLabPanels.test.tsx`; `test_devlab_trace.py` fails when the
server's trace keys drift from it. Re-record, then run the panels' test: the
Schedule step once crashed for every program because tracks changed the trace
under it. A training contract's trace (`training_contract._trace`) has the same
skeleton — framework selection `training_contract`, empty candidate lists, each
slot's `module_id` — and the Schedule step shows its placed modules instead of
an allocation.

A fix that clears fidelity findings ends with `tools/check_fidelity.py --update-baseline
--report docs/fidelity-report.md`; the baseline only shrinks. A new finding fails the
check — fix it, or, if the theory says otherwise, change the package's `checks:`.

Run these after touching the watch app, a package's `watch.yaml` or the
watch vocabulary (the Monkey C tests need the Connect IQ simulator open):

```bash
SUPABASE_URL='' .venv/bin/python test_watch_spec.py   # resolver, payload, generated files, core neutrality
SUPABASE_URL='' .venv/bin/python test_live_workout.py   # a watch's workout in progress for the phone to follow: the state, how long it is kept, the routes
SUPABASE_URL='' .venv/bin/python test_watch_coverage.py   # words with no step, screens written for nobody, per package; --update-baseline
SUPABASE_URL='' .venv/bin/python tools/print_watch_steps.py <package|--all> [--findings]   # every session as the watches get it, for reading
python3 tools/icons/gen_workout_icons.py [--check] [--html /tmp/icons.html]   # after a glyph or workout_icons.json change: the web's table and the served paths
SUPABASE_URL='' .venv/bin/python garmin/tools/gen_watch_demo.py   # after a watch.yaml or vocabulary change
garmin/TrainingCompanionCIQ/build.sh --release        # all products
garmin/TrainingCompanionCIQ/build.sh --test           # the core's (:test) functions, in the simulator
```

Run this after touching anything under `ios/` (in addition to the simulator):

```bash
./ios/run_tests.sh                         # TrainingCompanionTests on the booted sim
```

Run these after touching standards or results (the SQL one makes and drops its own database;
`TEST_ADMIN_DSN` points it at a server, and it skips without one):

```bash
SUPABASE_URL='' .venv/bin/python test_standards.py   # levels, text, input, days, blocks, routes
SUPABASE_URL='' .venv/bin/python test_package_standards.py  # a package's own standards.yaml: loaded, served, owned, refused when taken
SUPABASE_URL='' .venv/bin/python test_contract_implements.py  # a contract's implement is data: a copy of Wildman on a pair of dumbbells
SUPABASE_URL='' .venv/bin/python test_standard_tests.py   # when a phase tests, what it replaces, skips, carry
.venv/bin/python test_standard_results_sql.py         # the store on a production-shaped performance_logs
SUPABASE_URL='' .venv/bin/python test_standard_suggestions.py  # a logged test → a suggestion → a result (SQL half on a scratch DB)
```

Run these after touching program history, the matcher or the session-log path:

```bash
.venv/bin/python test_program_history.py      # hashing, flattening, intervals (no DB)
.venv/bin/python test_session_scope.py        # a match or log belongs to the active program by its dates (no DB)
.venv/bin/python test_workout_matcher.py      # the cross-language parity contract
SUPABASE_URL='' .venv/bin/python test_linking.py  # Log ▸ Linking's day cards, the same cases as lib/linking.test.ts
```

Run these after touching sign-in or account deletion (the SQL half makes and
drops its own database; set `TEST_ADMIN_DSN` if Postgres has no `postgres` role):

```bash
SUPABASE_URL='' .venv/bin/python test_account_delete.py   # deletion order, preconditions, the route, the rows
.venv/bin/python test_apple_client_secret.py              # the web Apple client secret's claims and lifetime
./ios/run_tests.sh AuthFlowTests                          # nonce, session migration, messages
```

Run these after touching watch pairing, device tokens or wellness (the SQL half
of `test_wellness.py` makes and drops its own database; it skips without a server):

```bash
.venv/bin/python test_device_scope.py      # device-token allowlist, revoke by display id, model names
SUPABASE_URL='' .venv/bin/python test_wellness.py   # validate, the scoring merge, the store, the routes
```

Run these after touching the workout import pipeline:

```bash
.venv/bin/python test_fit_import.py        # FIT parser + the deterministic id formula
.venv/bin/python test_profile_merge.py     # profile blob merges; auto-import settings
.venv/bin/python test_workout_matcher.py   # matcher, against the shared fixtures
.venv/bin/python test_workout_dedupe.py    # cross-source dedup decisions (pure logic)
cd frontend && npx vitest run              # incl. the TS half of the matcher parity suite
```

Two suites need a local PostgreSQL and skip cleanly (exit 0) without one:

```bash
brew services start postgresql@14 && createdb training_test
.venv/bin/python test_dedupe_sql.py        # dedup SQL: merge, canonical_id, visibility
.venv/bin/python test_garmin_webhook.py    # the whole webhook path, no Garmin account needed
.venv/bin/python test_program_history_sql.py  # the timeline, and matching inside a finished block
```

## Known Gaps / Next Work

The ranked backlog is `docs/roadmap.md` — one document, priority and complexity
per item, verified against production on 2026-09-30. Read it before planning
work; add new items there rather than to a fresh planning doc.
