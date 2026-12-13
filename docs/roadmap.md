# Roadmap

The single backlog for this project. Last verified against the code and the
production database on 2026-09-30; the information-architecture items were added
from the functionality review of 2026-10-01 (`information-architecture.md`).
The Garmin items (1, 2 and 5) were added on 2026-10-05 from the Connect IQ
connection plan, after a read-only look at production; item 4 on 2026-10-09
from the watch-app demo tests. Item 9 was rewritten on 2026-10-19 as the combined
generation-fidelity plan (the Codex audit, its Wildman contract and a re-measurement).

This replaces the phased build roadmap (phases 0–8, all complete), and absorbs
`next_features.md` (March), `model-generalization-gaps.md` (April),
`programming-improvements.md` (April) and `ios/docs/phone-app-plan.md` (the
unbuilt four-tab iOS plan), all of which are deleted — their shipped items are
listed under *Done* below and their open items are ranked here. Three planning
documents remain because they carry rationale, not backlog:
`frontend-fix-plan.md` (design decisions, plus the *Explicitly not doing* table),
`program-history-release.md` (the release runbook) and
`information-architecture.md` (the target layout of both clients and why).

## How items are ranked

**Priority** is what it costs to leave the item alone:

- **P1** — wrong data, or a gap that lets wrong data in. Do next.
- **P2** — a feature or platform gap a user can see.
- **P3** — engine generality and authoring backlog. Nothing schedules it, nothing breaks.

**Complexity** is the size of the change, not the value: **S** under a day,
**M** a few days, **L** a week or more of mostly content work.

Within a priority band, cheaper items come first. The information-architecture
restructure of 2026-10-01 is complete on both clients (see *Done*); what it
deferred is under *Later*.

## Ranked backlog

| # | Item | Priority | Complexity | Area |
|---|------|----------|------------|------|
| 1 | Connect IQ pairing-flow defects | P2 | S | watch, web |
| 2 | Garmin wellness via Connect IQ | P2 | L | watch, API, web, iOS |
| 3 | Exercise animation content (Lottie and SVG CSS files) | P2 | L | content |
| 4 | Watch app: Garmin-native look, menus and icons | P2 | M | watch |
| 5 | On-demand HRV capture on the watch | P3 | M | watch, API |
| 6 | Watch: package-owned screens — verify and finish | P2 | M | watch, API |
| 7 | Phases and tracks: review the drafted phase text; verify the iOS track picker and phase names (*IA*) | P2 | S | content, iOS |
| 8 | Web ↔ iOS parity: what the 2026-10-13 consolidation left open (*IA*) | P2 | M | iOS, web, API |
| 9 | Generation fidelity: every package built as its method prescribes — all eleven audited and merged 2026-10-22; Horsemen's media and unpublished material left | P1 | L | engine, content |
| 10 | Progress tracking: what phases A–E left open, and the watches | P2 | M | API, web, iOS, watch |
| 11 | Apple accounts: switch on, verify on a phone and the web; email code and passkeys later | P2 | S | iOS, web, API |
| 12 | Standards: the Garmin unit tests, a test day on both watches | P2 | S | API, watch |
| 13 | Heart rate from the programming: ship the watches' exercise times, fidelity, pauses | P2 | M | watch, engine |
| 14 | Watch parity: the Apple Watch on the server's contract and vocabulary | P2 | M | watch, iOS, API |
| 15 | Program preview on the phone; the regenerate offer that asks the server first (*IA*) | P2 | M | iOS, web |
| 16 | Garmin's official Connect API, open again since 2026-10-21: verify the integration, then health data and workouts pushed to the watch | P2 | M | API, watch, web, iOS |
| 17 | Explore: each philosophy's page read from its package — a server document, its week and rules, one colour system | P2 | M | API, web, iOS, content |
| 18 | Phone design and interaction uplift: the foundation (1.35), states (1.36), iOS 26 chrome (1.37), discoverable actions (1.38), the screen passes (1.39), motion (1.40) and accessibility with the system surfaces (1.41) are in (*IA*) | P2 | L | iOS |
| 19 | Web design and interaction uplift: the phone's design language on the web, each rule in one module and held by a test — the foundation, states, feedback, motion, actions and keyboard, colour and accessibility, the page passes and the review fixes are in (*IA*) | P2 | L | web |
| 20 | LLM package builder — the foundation: all twelve steps are in (the gate, the overlay, storage, per-athlete reference routes, package vocabulary, the spec, the trace and the Dev Lab). Left: the phone reading a package's vocabulary, migration 013 on production, the builder itself | P1 | L | engine, API, web, content |
| 21 | LLM package builder: an athlete describes a method and gets one to build a program from, on the web and the phone — dev role first. The gate (21.1), the durable job (21.2), the model loop (21.3), the web's screens (21.4), the phone's vocabulary (21.5) and its screens (21.6) are in; and the Dev Lab's builds view (21.7) are in; the eval against the real model and the production steps are open; a question round before the build is in on the server and both clients (21.13) | P1 | L | API, web, iOS, watch |
| 22 | Pre-workout briefing: before a session, today's numbers beside the earlier times the same session was done, its place in the cycle and one suggestion — declared by the package (`briefing.yaml`), built on the server. The server and Wildman's file (22.1) the phone's screen (22.2), the web's block (22.3) and the reading of every package's default (22.4) are in | P2 | M | engine, API, iOS, web, content |
| 23 | Levels: every package from novice to elite — all eleven done 2026-11-08; what is left is listed under Open | P2 | S | engine, content |
| 24 | Manual builder: an athlete composes sessions, then a track, from existing exercises — in the Dev Lab first. A slot's own weight and steps (24.1), the server's session library (24.2) and the web's session builder (24.3), the program builder (24.4), earned progression (24.5) and workout forms with rounds of blocks (24.6, the clients' half to come) are in; what is left is listed under Still to do | P1 | L | engine, API, web |
| 25 | Sharing: a method, a program or a session as a link that opens on the web and in the app — all five steps are in (2026-11-25); what is left is listed under Open | P1 | L | API, web, iOS |
| 26 | Session screens: every warm-up, cool-down and clock a step on the phone and both watches — the server and the packages are in (2026-11-30); one iOS and one Connect IQ release are left | P1 | M | API, content, iOS, watch |
| 29 | Temporary changes: equipment, injuries, days or session length for a period, the program staying the same program — server and phone are in (2026-12-02); server, phone and web are in (2026-12-02); what is left is listed under Open | P1 | M | API, iOS, web, watch |
| 27 | The server refuses a program save that rewrites a day behind the athlete, or carries the block's links across it — both clients refuse since iOS 1.53.1 / #360, the server still accepts one | P1 | S | API |
| 31 | Method playbook: the techniques the shipped packages rest on, named, backed by their fidelity rules and given to the package builder as rules, not left to "what a careful coach would do" — planned 2026-12-13, nothing built | P1 | L | content, engine, API |

---

### 1. Connect IQ pairing-flow defects — P2 · S

Found while planning the Garmin wellness connection (2026-10-05). None of them
needs the watch to run anything new.

1. **The pairing QR is a dead link.** `Config.pairQrValue`
   (`garmin/TrainingCompanionCIQ/source/Config.mc:50-56`) encodes
   `<webBaseUrl>/pair?code=…`, but the web app has no `/pair` route (`App.tsx`
   falls through to `NotFound`), and `ProtectedRoute` → `/login` →
   `navigate('/')` (`LoginPage.tsx:23`) discards any return path, so a scanned
   link could not finish even with the route. `webBaseUrl` defaults to empty, so
   today the QR carries the bare code and only the typed-code path works
   (Settings ▸ Connections ▸ Devices). Either add `/pair` (read `?code=`,
   survive sign-in, claim) or drop the link and encode the bare code on
   purpose. The production web origin lives only in the `FRONTEND_URL` Fly
   secret, so a default would have to be written down.
2. **Every watch pairs as "Garmin Fenix 9"** (`SyncManager.mc:64`). Send
   `System.getDeviceSettings().partNumber` with `POST /devices/pair` and let the
   server name the model (item 2's `data/garmin_devices.json` is the lookup).
3. **The manifest lists two products** (`fenix943mm`, `fenix947mm`,
   `manifest.xml:21-24`); the SDK defines seven fēnix 9 products (`fenix943mm`,
   `fenix947mm`, `fenix9pro43mm`, `fenix9pro47mm`, `fenix9pro51mm`,
   `fenix9prosolar47mm`, `fenix9prosolar51mm`) and which watch the athlete wears
   is recorded nowhere. Add the real model's id and compile it
   (`DEVICE=<id> ./build.sh --device`).

*Status (2026-10-06, `feat/garmin-wellness`):* 2 and 3 are done but not yet
compiled — the watch sends its part number and the server names it from
`data/garmin_devices.json` (`device_store.device_label`; an unknown part shows
as itself so it can be added); the manifest lists all five fēnix 9 Pro ids, as
the spike's SDK-generated manifest spells them. 1 is done on the web: `/pair`
(`pages/PairDevice.tsx`) shows the code and claims it on a tap, and sign-in
keeps the link (`ProtectedRoute` → `LoginPage` → `lib/returnPath.ts`). For the
watch to encode the link, set its `webBaseUrl` setting to the web origin in the
Garmin Connect app (Connect IQ app settings) — no rebuild. Still to do: compile
`fenix9pro47mm` on the Mac. Revoke is fixed (below).

The Devices card's Revoke button sent back the truncated token the list shows
and always 404'd. Fixed in item 2, slice 2: revoke resolves the display id to
exactly one of the athlete's own tokens.

Acceptance: scanning the watch's QR with a phone signs in if needed and claims
the code (or the QR is the bare code and says so); the Devices card shows the
model's name; every manifest product compiles.

---

### 2. Garmin wellness via Connect IQ — P2 · L

Garmin's official Developer Program is enterprise-only (personal applications
are rejected, onboarding is paused), so the built but dormant code for it
(`src/garmin_connect.py`, `src/garmin_worker.py`, `migrations/004_garmin.sql`)
stays off. The open route is the Connect IQ SDK the watch app already uses: it
can read **resting HR, Body Battery history and recovery time** on the wrist
and post them with the paired `ciqdev_` token. It cannot read nightly HRV,
sleep or training readiness, so this does **not** close the HRV gap — HRV is 35
of readiness's 100 points and September has it on 6 of 25 days — and the Apple
Health relay keeps carrying those.

Decisions:

- A new `daily_wellness` side table (`migrations/009_wellness.sql`), not
  `daily_bio`: `upsert_daily_bio` overwrites a day wholesale and swallows every
  exception, so a watch post would wipe Apple's sleep and HRV for that date. No
  HRV columns in v1.
- Readiness scores resting HR from **one series**, never mixed across sources
  or methods (`src/wellness.merge_for_scoring`: the series with the most
  readings wins, ties go to `daily_bio`), and the response gains `sources`
  saying where each component's data came from. Body Battery and recovery
  time were display-only in v1; since 2026-10-15 they are scored — they stand
  in for missing HRV and recovery left caps the score (`recovery_pending`),
  because a steady resting HR read 67 against Garmin's 17 (CLAUDE.md, Watch
  wellness). Garmin's Training Readiness and overnight HRV stay out of reach:
  Connect IQ SDK 9.2 exposes neither (its complications add a sleep score and
  training status, which a device app may not be able to read — untested).
- The device token is scoped before the endpoint ships: today a claimed token
  is accepted on every authenticated route.
- A hardware spike gates every watch-side slice. The simulator fabricates
  `SensorHistory` and profile values, and the app has never run on a watch.

Slices. Each reverts alone. Merging to `master` deploys the API, so the
migration runs on production first, after `scripts/backup_prod.sh`.

0. `garmin/WellnessSpike/` — a throwaway app (own app id) that logs every
   candidate signal from the foreground and from a 15-minute background event
   into on-watch Storage. Its README is the checklist for five mornings: is
   `restingHeartRate` a daily value or a static setting; do `SensorHistory` and
   `ActivityMonitor` reads work from the background, within memory; is
   `timeToRecovery` non-null; does the event fire with the app closed and
   `makeWebRequest` finish inside 30 s; what is `wakeTime`; which `<iq:product>`
   the watch needs. **Gate 1**, the athlete's, about five minutes a day.

   *Results so far* (installed 2026-10-05 16:04; morning 1 = 2026-10-06, read
   at 10:35–10:50 after a workout; the app was closed 07:02–10:42):

   | # | Finding | State |
   |---|---|---|
   | 1 | `r` read **46, 46, 46** on mornings 1–3 while the watch showed **46, 45, 49**: `UserProfile.restingHeartRate` is the zone *setting*, not the day's value. `a` (7-day average) 47, 46, 47 matches Connect's. `h` (HR low, 6 h) 42, 43, 47 — 4, 2 and 2 under the watch, moving with it (+1/−1, +4/+4) | **fails** for `r`; the `h` fallback passes. Scoring now uses `hr_min` (below) |
   | 2 | From the background: `h42/42#360`, `b95/48/68#240`; `getMin/getMax` return numbers equal to the walk's (hr 42/163, bb 51/95, kinds `NN`), so the real feature can skip the walk. Run 563 ms (hr 173, bb 118). Memory: start 17 816, read 24 448, peak 29 544 **of 61 344** | pass on this watch — the 24 KB line was for 32 KB devices; this budget is 60 KB |
   | 2a | Heart-rate history holds **6 hours, not 8**: 360 samples at one a minute, span 359 min, below the 600 cap; `ActivityMonitor` also n360. A morning read covers only the last 6 h, so read early in the morning window | design constraint |
   | 3 | `tr` 58, 35, 82 = the watch's 58 h, 35 h, 82 h on mornings 1–3 | pass (3 of 3) |
   | 4 | 10-06: 44 runs, 00:04 → 10:35, longest gap 15 min (43 temporal + wake); 10-05: 33 (32 + sleep); overnight 23:49 → 00:04. API ok 20, fail 0, killed 0; last 1 283 ms, worst 6 434 ms | pass |
   | 5 | `w07:00 s22:15` | awaiting Connect's configured times |
   | 6 | Part number `006-B4953-00`, fw 6.49, Monkey C 6.0.3 — a fēnix 9 Pro, 47 mm by the owner's account (`fenix9pro47mm`); `tools/gen_products.py --part 006-B4953-00` would confirm it | owner's answer; the manifest carries all five Pro ids meanwhile |

   SpO2 read null with no samples (Pulse Ox off at night); nothing uses it.

   **Garmin's exact daily resting HR already reaches the server another way.**
   Garmin Connect writes it to Apple Health, one value a day (46, 45, 49 for
   6–8 Oct, identical to the watch), and the iOS relay reads HealthKit's
   resting heart rate from any source into `daily_bio`. So `merge_for_scoring`
   keeps `daily_bio` first and scores the watch's `hr_min` only where that
   path has fewer readings; the watch's `resting_hr` is stored for display and
   never scored. Two relay defects keep the exact value from arriving on time
   (`ios/TrainingCompanion/SyncManager.swift`, `syncAll`): it stops at
   `cursor < today`, so today's value lands tomorrow, and it skips any date
   already on the server, so a day pushed before Garmin Connect synced keeps no
   resting HR for good. **Written, not yet built** (2026-10-08):
   `BioSyncPlan` (`ios/TrainingCompanion/BioSyncPlan.swift`, pinned by
   `BioSyncPlanTests`) sends today and the two days before it on every sync,
   and older days only when the server lacks them. On the Mac:
   `./ios/run_tests.sh BioSyncPlanTests`, then a sync in the simulator. One
   side effect to know: `upsert_daily_bio` replaces a day wholesale, so a
   manual check-in (web `DailyCheckin`) for one of those three days is now
   overwritten by the next sync, where before only older days could be.
1. **Done** (`feat/garmin-wellness`, not deployed). The migration, `src/wellness.py` (`validate`, `merge_for_scoring`) and
   `test_wellness.py`. The SQL suite makes its own throwaway database, not
   `training_test`.
2. **Done**, `test_device_scope.py`. A device-token allowlist (the four routes the watch calls today plus the new
   one, everything else 403) and the Revoke fix (the list shows a 14-character
   prefix and revoke deletes by the full token); a test enumerates every
   protected route.
3. **Done**. `POST /api/health/wellness` (gated by the Garmin integration toggle,
   validated, idempotent, 503 on a failed write so the watch retries),
   `wellness_store.py`, one `_bio_for_scoring` loader at the four scoring sites,
   and the program-analytics digest hashing merged values (it hashes only bio
   *dates* today, so a changed same-date value never busts the cache).
4. `GET /api/health/wellness/latest`, `data/garmin_devices.json` (part number to
   model), a Devices-card line and a readiness footnote on web and iOS. **Done
   except iOS**: the route, the lookup, and on the web the Devices card's
   "Last wellness reading" line (`lib/wellness.ts`) and the readiness footnote
   (`lib/readiness.readinessSourceNote`, `ReadinessWidget.test.tsx`). **iOS
   written, not yet built** (2026-10-08): `ReadinessSourceNote` on Today and
   Analytics ▸ Recovery, the last reading in Settings ▸ Devices
   (design-system §6.21, `ReadinessSourceTests`). On the Mac:
   `./ios/run_tests.sh ReadinessSourceTests BioSyncPlanTests`, then
   `LOCAL_API=1 ./ios/run_sim.sh` on Today and Settings.
5. Watch: foreground-on-open sync; delete the dead `PUT /health/bio/{date}`
   chain (`SyncManager.mc:185-192`) and the TODO at `WorkoutController.mc:807`.
   **Written, not compiled** (2026-10-06): `Wellness.mc` reads only calls the
   spike ran on the watch, keeps each value inside the server's bounds
   (`test_wellness.py` checks the two agree), and `SyncManager.sendWellness`
   posts on open (at most every 15 min) before readiness is fetched, keeping
   one unsent reading for the next open. The bio chain and the TODO are gone.
   **Gate 2** — a week of rows matching Connect's numbers.
6. Watch: the background service, a morning window (wake time + 30 min to + 6 h)
   and a once-a-day marker. Send on the **first** fire in the window, not the
   last: the heart-rate history holds six hours (spike finding 2a), so a late
   send has already lost the overnight low. **Gate 3** — at least 6 of 7 mornings sent without
   opening the app.

Kill criteria from the spike: the event never fires with the app closed → slice
5 only; `restingHeartRate` static and the `hr_min_8h` fallback implausible →
display-only, no readiness merge; both histories empty on the athlete's model →
stop and record it here.

Not in this item: switching on the Garmin Developer Program code (needs
approval); Strava, the other open API, which carries activities only — an
optional step that needs no code (`STRAVA_*` Fly secrets, then connect under
Settings ▸ Connections; whether its GPS survives the dedup merge into the
HR-only canonical row is unchecked); unofficial scrapers (terms of service, and
Garmin blocks datacentre IPs).

Acceptance: a morning snapshot reaches `daily_wellness` from the watch and the
Devices card shows when and what; readiness names the source of its resting HR
and is identical to today's when no wellness rows exist; a leaked device token
can call only the five routes.

#### Next steps — handoff of 2026-10-08

State: everything above is on branch `feat/garmin-wellness`, open as **PR #101**
(CI green on the web and server). Nothing is deployed. Two parts have never
been compiled, because the cloud sessions that wrote them had no Xcode and no
Connect IQ SDK: the Swift in `ios/` (`BioSyncPlan`, `ReadinessSourceNote`,
`WellnessReading`) and the Monkey C in `garmin/TrainingCompanionCIQ/`
(`Wellness.mc`, `SyncManager.sendWellness`, the manifest). The athlete has a
Mac again from about 2026-10-14.

**A. Until the Mac (phone only, daily).**

1. Spike mornings 4 and 5 (2026-10-09, -10): before any workout, a photo of the
   spike's LOG page plus the watch's resting HR, recovery time and 7-day
   average. Add a column to the results table above. What is still being
   watched: `h` keeps moving with the watch's resting HR (within 5 bpm), and
   `tr` keeps matching. `r` is settled (the zone setting) and needs no more
   data.
2. Leave the spike installed until step B10 is done; it costs nothing and its
   DAYS page keeps proving the background events fire.

**B. The Mac session, in this order.** Stop at the first step that fails, fix
it (or paste the error into a session), and only then go on — B6 deploys.

1. *Branch.* `git fetch origin && git checkout feat/garmin-wellness && git pull`.
2. *Server checks* (`.venv`, a local Postgres for the SQL halves):
   `.venv/bin/python test_device_scope.py`,
   `SUPABASE_URL='' .venv/bin/python test_wellness.py`,
   `SUPABASE_URL='' .venv/bin/python test_program_analytics.py`,
   `cd frontend && npx vitest run`. All must pass; they passed in the cloud.
3. *iOS compile and tests.* `./ios/run_tests.sh BioSyncPlanTests ReadinessSourceTests`,
   then the whole bundle `./ios/run_tests.sh`. A compile error here is the
   expected kind of failure (the Swift was never built); fix it on this branch.
   Then the simulator, per CLAUDE.md: `python api.py` on this branch, and
   `LOCAL_API=1 ./ios/run_sim.sh /tmp/today.png`. Check the readiness card on
   Today shows the source line under the score ("Resting HR … from Apple
   Health and check-ins.") and, via Profile ▸ gear ▸ Settings, that Devices
   still lists devices and Sync Now still works. Screenshot both.
4. *Watch compile.* `cd garmin/TrainingCompanionCIQ && DEVICE=fenix9pro47mm ./build.sh --device`.
   The part number `006-B4953-00` is mapped to `fenix9pro47mm` only from the
   athlete's word; `python3 ../WellnessSpike/tools/gen_products.py --part 006-B4953-00`
   confirms it from the SDK's device files. If the id differs, change
   `data/garmin_devices.json` (`product`) and the build command, nothing else.
   Fix any compile error in `Wellness.mc` / `SyncManager.mc` on this branch;
   `test_wellness.py` (watch parity) must still pass afterwards.
5. *Production database.* `scripts/backup_prod.sh` (needs `.env` from
   `op inject -i .env.template -o .env` and Homebrew `libpq`'s pg_dump 17; it
   must exit 0 with every row count `ok`). Then
   `python run_migration.py 009_wellness`. Check the policy exists:
   `select policyname from pg_policies where tablename = 'daily_wellness';`
   → `users access own wellness`.
6. *Merge PR #101.* Merging deploys the API (`deploy-api.yml`); wait for it to
   go green. Smoke test: `curl -s https://training-api.fly.dev/api/devices/status`
   answers 400 `Missing device token`; signed in on the web, Settings ▸
   Connections still lists devices and Home still shows readiness (now with a
   source line).
7. *Watch app on the watch.* USB, copy the `.prg` from `bin/` into
   `GARMIN/APPS/`, eject, open Training Companion. Pair: the watch shows a
   code — enter it under Settings ▸ Connections ▸ Watch devices, or scan the
   QR once B9 is done. The Devices card must name it "fēnix 9 Pro 47 mm" (an
   unknown part shows as "Garmin 006-…": add it to `data/garmin_devices.json`).
8. *First wellness post.* Opening the app posts one reading. Within a minute
   the Devices card shows "Last wellness reading from the fēnix 9 Pro 47 mm:
   … HR low …, 7-day resting HR …, Body Battery …, recovery … h". Compare HR
   low and recovery with the spike's LOG and the watch. Nothing there after
   two opens 15 min apart → the post failed; the watch keeps it in Storage
   (`wellnessPending`) and resends on the next open — check the Fly logs for
   `POST /api/health/wellness` and its status (422 lists the refused field).
9. *Pairing QR link.* In the Garmin Connect app ▸ Training Companion ▸
   Settings, set **Web app URL** to the web origin (the `FRONTEND_URL` Fly
   secret). Unpair and pair again: scanning the QR with the phone opens
   `/pair?code=…`, which pairs on a tap.
10. *iOS on the phone.* Install the build from Xcode, open it, Sync Now. Then
    check that today's resting HR on the server equals the watch's
    (`GET /api/health/bio/recent` or Analytics ▸ Recovery): that is the
    `BioSyncPlan` fix. Garmin Connect must have synced first (open it).
    Readiness's source line should now read "Resting HR, HRV and sleep from
    Apple Health and check-ins." Uninstall the spike app afterwards.
11. *One real workout.* Start today's session in the app: the live HR must
    match the watch's own HR field, and the zone it announces must match
    Garmin's zone colour (`UserProfile.getHeartRateZones`). After finishing,
    the workout appears in the web Log and is matched to the session. If the
    server's zones disagree with the watch's, set Garmin's max HR under
    Profile ▸ Heart Rate (the server uses that, else 220 − age).

**C. Gate 2 — the seven days after B.** Each morning, open the watch app once
before training, then check on the web: a `daily_wellness` row for the day
(Devices card), its HR low within 5 bpm of the watch's resting HR, and today's
`daily_bio` resting HR equal to the watch's once Garmin Connect has synced.
Record the seven days in a table here. Pass: 7 of 7 rows, 7 of 7 equal resting
HR values. A fail of the second half points at the relay (B10), not the watch.

**D. After Gate 2.**

1. Slice 6, the background send (item 6 above). Reuse `Wellness.read()` and
   `SyncManager.sendWellness`'s pending/fold logic in a `(:background)` service;
   send on the first temporal event after wake time + 30 min, once a day
   (marker in Storage); the spike measured a 61 KB budget with 29.5 KB peak
   for the reads alone, so keep the service free of view code. Also refresh
   the glance cache (today's session and readiness) from the same run, so the
   glance stops saying "Open to sync". Gate 3: 6 of 7 mornings sent without
   opening the app.
2. Delete `garmin/WellnessSpike/` (its findings live in the table above) in
   the slice-6 change.
3. Optional hardening: `upsert_daily_bio` replaces a day wholesale, so a manual
   web check-in for one of the last three days is overwritten by the next
   phone sync (`BioSyncPlan` re-sends them). If manual check-ins are used,
   make that upsert merge non-null fields instead.

---

### 3. Exercise animation content — P2 · L

Every exercise has a description, cue points and a muscle diagram; 79 have a
GIF sourced from free-exercise-db; the rest are `animation.type: none`.
The code half shipped on 2026-10-01: `@lottiefiles/dotlottie-react` is
installed and `ExerciseAnimationPanel` renders `<DotLottieReact>` for
`type: lottie`. What remains is content:

1. Lottie files at `frontend/public/animations/lottie/{exercise_id}.lottie`, in
   priority order: Kelly Starrett's top twenty mobility movements, Wildman
   kettlebell ballistics, Ido Portal locomotion (custom, After Effects or Rive).
2. SVG CSS loops at `frontend/public/animations/svg/` for the bridge and
   handstand progressions and the rehab movements with no Lottie match.
3. Point each package's `exercise_media.yaml` entry at the file.

Acceptance: Lottie renders in the drawer; ten Starrett movements, the two core
KB ballistics and five Portal locomotion patterns animate; `type: none` still
shows the category placeholder.

---

### 4. Watch app: Garmin-native look, menus and icons — P2 · M

The demo builds (`./build.sh --demo`, tested on the athlete's fenix 9 Pro
47mm, 2026-10-08/09) work, but every screen is our own invention: the stop menu
is a plain `Menu2`, the finish screen is one page, there is no confirmation on
Discard, and the button map (BACK cycles reps → weight → RPE → pages → END)
exists nowhere else on the watch. The athlete photographed Garmin's own
activity flow (pre-start list, data page, stop menu, "Discard?", the summary
page loop, "Delete activity?") and asked for ours to match it.

**Garmin's guides ship inside the SDK** — no web lookup needed, and they match
the installed SDK 9.2.0 exactly:

- `<SDK>/doc/docs/User_Experience_Guidelines/` — workflows, menus, views,
  confirmations, visual design. Its rules that bind us: *"Use the native menus,
  confirmations and progress bars. They will automatically have the product
  personality"*; up/down page loops, never left/right; at most seven items in a
  menu; don't change the back behaviour; keep input minimal during activity.
- `<SDK>/doc/docs/Personality_Library/` — the **Personality UI** style system:
  Monkey Style selectors (`personality="…"` in resource XML, `Rez.Styles.*` in
  code) that resolve per device to Garmin's own colours, fonts, icon assets,
  positions and input mappings.
- `~/Library/Application Support/Garmin/ConnectIQ/Devices/<id>/personality.mss`
  plus the SVGs beside it — present for all seven products in the manifest. On
  `fenix9pro47mm` the delete-confirmation hint sits at (353, 77), the START
  button, mapped to `KEY_ENTER` — exactly the red trash arc in the photo.

**What the library gives us, and what it does not:**

| Need | Source |
|---|---|
| Save, Discard (red variant), Check (green), Cancel, Revert (undo), Warning, Question, About | `system_icon_{dark,positive,destructive}__*` |
| Button hints for all five buttons (the white arc at the START button on every summary page) | `system_icon_dark__hint_button_*` + `system_loc__hint_button_*` |
| "Discard?" / "Delete activity?" page | `confirmation_icon__hint_delete`, `__hint_reject`, `confirmation_font__body`, `confirmation_input__delete` (the Personality *Delete Confirmation* recipe; `WatchUi.Confirmation` only does yes/no) |
| Black/white activity colours, prompt colours and fonts | `activity_color_dark__*`, `prompt_*` |
| Menu icon size, toast icon size | `system_size__menu_icon`, `system_size__toast_icon` |
| Resume ▶, Lap, Skip, Week, Workout, Rest, Heart icons | **Not in the library.** Draw our own SVGs at the same size and stroke weight. Copying Garmin's artwork is out: the store review guidelines require owning or licensing all IP. |

APIs, all within the fenix 9's on-device API 6.0.3: `Menu2` + `IconMenuItem`
(3.0), `CustomMenu` with a `:foreground` drawable (for the red paused ring),
`ActionMenu` (3.4), `ViewLoop` (the system page loop with its own page
indicator), `showToast`, `View.setActionMenuIndicator` (5.1.1), and
`Activity.Info.trainingEffect` (live aerobic TE, for the summary).

**Fonts.** Garmin uses two families: Roboto for text and Bionic for numbers
(`simulator.json`: `FONT_MEDIUM` is Roboto-Regular, `FONT_NUMBER_HOT` is
Bionic_Medium on the 47mm). `ui/Text.mc` already asks for Bionic and Roboto
Condensed by vector face, but the two **solar (MIP) models have neither
BionicBold nor BionicMedium** — only `BionicSemiBold` — so every hero number
there silently falls back to a bitmap font. Add `BionicSemiBold` to each face
list, and use Roboto Regular in capitals for the field labels ("DISTANCE",
"PACE"), as the native data page does.

**The flow, screen by screen** (Garmin's, from the photos → ours):

1. *Pre-start* — activity icon in its colour, the name, a subtitle, a coloured
   rule, then a list of icon + title + subtitle rows (Training, Navigate…). →
   `SessionListView` becomes that page: modality icon, session name, "45 min ·
   6 exercises", the accent rule, and rows for Workout (the exercise list),
   Week (`UpcomingView`) and Readiness, with the START hint arc. BACK exits
   (done in v8).
2. *Data pages* — a heart-rate zone gauge across the top (five zone colours,
   a marker), capital Roboto labels over Bionic numbers, hairline dividers,
   vertical page dots on the left, the timer at the bottom. → Restyle
   `ExerciseScreen`'s three pages in that grammar, the HR gauge from
   `UserProfile.getHeartRateZones`, and the page dots on the left.
3. *Stop menu* — START pauses; a red ring circles the screen; Resume, Save,
   Discard, Lap… with icons. → `CustomMenu` with the red ring as its
   foreground and icon rows: Resume, Save, Discard, Skip exercise, Lap.
4. *Discard?* — the Personality delete confirmation: red trash at START, back
   arrow on BACK. → Built from the selectors; Discard asks first again (v7
   dropped that because of a view-stack bug, not because the dialog was wrong:
   the confirmation must pop itself before anything switches views).
5. *Summary* — a page loop with vertical dots and the next page named at the
   bottom ("HEART RATE", "TRAINING EFFECT"); START opens Done / All Stats /
   … / Delete. → A `ViewLoop` of Overview (duration, sets, volume), Heart rate
   (avg/max and a chart from the samples the controller already keeps),
   Exercises (sets × reps @ kg each) and Sync. START opens an `ActionMenu`:
   Done (exits), Exercises, Heart rate. No Delete: Connect IQ cannot delete an
   activity once `ActivityRecording.save()` has run — Discard before saving is
   the only delete there is.
6. *Toasts* — "Set logged", "Synced", "Sync failed — will retry" through
   `showToast` with the library's check and warning icons, instead of hint-line
   text.
7. Week view, glance and pairing: system fonts and personality colours, no
   layout change.

**The button map: Garmin's** (the athlete's decision, 2026-10-09, with photos of
Garmin's own Strength workout). START pauses into the stop menu; BACK is LAP — it
ends a set and starts the rest, ends a rest early, counts a round or lap, or moves
to the next step; DOWN/UP turn the pages, the last page being the scrollable step
list ("Now: 2/5 Sets" in yellow, the focused row marked blue), which DOWN walks to
its end and then wraps to page 1; hold UP opens Stop Workout / Skip / Edit Set.
Garmin's own page 1 is ♥ HR, REPS | SET, a rule, "Next: Rest" / "1:00"; page 2 the
five-zone gauge, ♥ HR, the timer, REPS | ACTIVE CALORIES, the time of day.

*Status (2026-10-09, `feat/garmin-wellness`, uncommitted; store test upload v1.1.0):* all seven slices are
built and compile for all seven products; the Delete Confirmation, menu icons and
button hints come from the Personality Library (`resources/drawables/garmin.xml`,
`resources/layouts/confirm.xml`, `source/ui/Native.mc`). Not yet run on the watch:
the simulator could not be observed from the build machine's session (no screen
capture), so the first check is the athlete's. Two findings on the way: Rez.Styles
entries can only be read field by field (passing one as a value crashes the
assembler with "undefined symbol"), and with the Background permission and no
annotated code the whole app is the background image, which outgrew 64 KB —
`Config` is now `(:glance, :background)`.

*1.1.0 on the watch (2026-10-09):* START during a workout crashed the app — the
stop menu's IconMenuItems were given bitmaps loaded into the app heap; 1.1.1 hands
them a Drawable that draws a graphics-pool BitmapReference (Garmin's Menu2 sample
does the same) and gives the stop menu its title back. Not reproducible here, so
unconfirmed until the watch says so. Also from the test: a workout began recording
the moment it was chosen. 1.1.1 adds Garmin's workout menu on START (Do Workout /
Steps, where each exercise's reps, hold, weight and RPE are set for the run), a
ready state that records nothing until START, and Set Next in the hold-UP menu.

*1.1.2 (2026-10-09):* the glance follows the day — readiness ring and the next
session before any training; one segment per session, filled as each is done;
a green ring with a tick and the day's totals once all are done; tomorrow on a
rest day and after `Config.GLANCE_EVENING_HOUR`. A saved workout is recorded on
the watch (`DayLog`, Storage, local date; a discard is not); `GET
/api/user/today-session` now marks each session `completed` (a session log with a
completion time, or a non-rejected match — so another device's workout counts)
and carries `tomorrow` (`test_today_session.py`). Garmin's SDK has no glance
layout guide beyond "an executive summary"; the label-over-value shape copies
the watch's own glances.

*1.2.0 (2026-10-10):* three demo programmes chosen from hold UP ▸ Programme
(`demo_sof.json`, `demo_kb.json`, `demo_uphill.json`; `DemoProgram` loads only the
selected one and seeds the glance from it). New engine behaviour, all Garmin's:
timed steps end themselves (LAP ends them early), a full-screen step alert as each
step or interval phase begins (`views/StepAlertView.mc`), interval blocks as
Run / Recover or Work / Rest repeats in the step list, a toast when HR leaves the
target zone, a metronome for paced sets (hold UP ▸ Metronome), a hand switch
mid-set, rest that ends when HR drops under a target, and distance / pace on a
run's heart page. A session counts as cardio (GPS, run page, RUNNING sport) only
when it is aerobic *and* moves — an aerobic-base kettlebell session no longer
records as a run. **Follow-up:** `targetRpm`, `switchAtSec` and `restUntilHr` are
demo-only; `api._encode_watch_exercise` should send them once the generator carries
them (today they live in the archetypes' `notes`).

*1.2.1 (2026-10-10), from the 1.2.0 watch test:* the metronome beats on its own
timer (`60000 / targetRpm` ms), so paces above 60 RPM work — the hand-to-hand swing
is 70; Plan and Set Next edit the number of sets (Set Next never below the next set);
a double-kettlebell exercise (`bells`, or a `double_` exercise id) edits and shows one
bell ("5 Reps @ 2x24 kg", "KG PER BELL") while the step page and the "Next:" line show
the total (`Steps.preview`); kettlebell weights step by 4 kg (half a pood). `bells`
joins the encoder follow-up above.

*1.2.2:* the step alert announces only timed steps (a duration, an interval block)
and AMRAP / for-time blocks; set-based exercises start silently, and LAP no longer
shows a "Set 2/5" toast — the rest screen is the confirmation.

*1.3.0 (2026-10-10): the real app.* The athlete trains from the server's sessions from
here on: `./build.sh --release` builds the store `.iq`, which saves each workout to
Garmin Connect and uploads it. The demo property is now `demoProgrammes` (a stored
`demoMode = true` from the demo builds would have outlived the update). Double
kettlebell weights are per bell everywhere, as the packages prescribe them
(`kb_press_double` starts at 16 kg); the id suffix `_double` marks a double, and the
summary's volume counts both bells.

*1.10.0 (2026-10-23): cue settings and the lead-in, on both watches.* "Work in 3, 2, 1,
go" before work on a clock: the last three seconds of a set rest or an interval rest, a
rest-less EMOM's minute, and a heart-rate rest once HR is under its target; after START too,
with Countdown Start (`watch_vocabulary.json` `cues`; Garmin `Cues.mc`, Apple Watch
`WatchCues.leadIn` + `WatchCuePlayer`). Settings on the Garmin (pre-start and workout
hold-UP menus, and Garmin Connect Mobile): Tones, Vibration, Lead-in, Countdown Start, and
Lead-in Tones, picked by ear. On the Apple Watch (the Today list): Lead-in, Countdown Start,
Voice. What the platform will not do, found on the way:
- **No voice on the Garmin.** Connect IQ has no text-to-speech, no sound-file resource and no
  way to reach the watch's voice prompts. A custom `ToneProfile` pitch is silent on speaker
  watches (fenix 8 and 9; forum reports from the Connect IQ team), so only the 19 built-in
  `TONE_*` sounds are usable. *Later:* the phone could speak for the Garmin (the Connect IQ
  Mobile SDK in the iOS app, a phone-app message per count; Bluetooth adds 0.5–2 s).
- **The simulator cannot show the native screens.** It runs only Connect IQ code, and its
  `Menu2` is generic; on the watch `Menu2`, `Confirmation` and the Personality layouts draw
  natively. The reference stays the athlete's photos and the fenix 8 manual (Activity
  Settings, Strength, HIIT, Stopping an Activity).
- **Post-workout data:** aerobic TE only (`Activity.Info.trainingEffect`); recovery time,
  training status and VO2 max through `Complications` (API 4.2); no anaerobic TE and no
  Acute Load. The TE page will show aerobic only.
- **One glance per app:** variants are a style setting. Whether a Connect IQ glance can go
  in a fenix glance folder, and whether a glance-launched app may record, needs the watch.

*The pre-start page as Garmin's (2026-10-23, same release):* the header focused, START
starts at once, DOWN into a list (Workouts, Steps, Training Calendar, Progress, Readiness,
Settings, Sync) drawn by `NativeList` — in place of the Do Workout / Steps menu and UP/DOWN
cycling the day's sessions; hold UP lists the same rows as a Menu2.

*1.11.0 (2026-10-23): the end as Garmin's, from the athlete's photos of Strength.* Save →
"Saving" (an arc sweeps the bezel) → "Activity Saved" (green ring) → the post-save list
(Done · All Stats · Training Effect · Heart Rate · Sets, each page's number left of the
rule; `SummaryList.mc`) → All Stats: Summary, Heart Rate, HR Zones and Training Status (new
`summary_pages`), Training Effect, Exercises. Discard → "Discarding" (red) → "Activity
Discarded" → closed (`OutcomeView.mc`). Training Status shows recovery time and VO2 max:
the status word is a complication, and `ComplicationSubscriber` is a watch-face
permission (the SDK's `projectInfo.xml`), so a watch app cannot read it.

*1.12.0 (2026-10-24): glance styles.* `glanceStyle` (Settings ▸ Glance, and Garmin Connect
Mobile): Next up (the default, left-aligned in `FONT_GLANCE` — the day's state, the next
session, its minutes and the week), Day bar (a segment per session, or the week's on a rest
day) and Ring (the glance until now). The words are `GlanceDay.mc`'s, tested on hand-built
days. Still for the watch: the glance in a folder, the app among START's activities, and
whether a glance-launched copy records.

*1.14.0 (2026-10-25): the glance as Garmin's cards, from the athlete's photo of the glance
loop.* Each style is a white title in the glance font over one row, left-aligned where
Garmin's "Training" and "Health" cards start (the 18 % inset assumed a full-face Dc; the
card is ~350 × 125 beside the app's icon). Next up: "Today · 1/2" over the session's icon
in its colour and its minutes, then "4 ex"; Day bar: the segments with the time left
beside them. The glance copy keeps each session's `icon`, `archetypeCategory`,
`exerciseCount` and package `accent`, and today-session's `tomorrow` adds
`archetypeCategory` and `exerciseCount`. Ring is dropped. A press on the glance opens
Today (`TodayDetailView`) instead of the pre-start page. Still for the watch: the cards
beside Garmin's, and the Today page.

*1.14.1 (2026-10-25): no step lost to a brushed LAP.* LAP on a step that would have gone
on by itself (time left on a block, an interval block, a distance short of its target)
asks "Skip <step>?" first; START skips, DOWN or LAP again keeps it, and a step with no end
of its own still ends at once. The Discard page draws Garmin's white keep arrow at DOWN
instead of the red X of a yes/no question. Still for the watch: the red ring of Garmin's
pause menu, which Menu2 cannot draw (a photo of Garmin's own first).

*1.14.2 (2026-10-25): the go is heard again.* A lap marked in the FIT file sets off the
watch's own lap announcement ("Set 3, 2:00"), which no app setting reaches; marked in the
same instant as the lead-in's go, it swallowed the go's tone and vibration. The lap now
goes in a tick later. Still for the watch: that the go plays, then the voice.

*Next:* HIIT and Run need the same photos as Strength (pre-start, pause, summary) before
their pages are matched.

**Order of work** (each slice ends in a demo `.iq` and photos from the watch;
the simulator can't be scripted, so also passive `monkeydo` screenshots on a
round AMOLED and a solar MIP device):

0. *Spike (S).* Add one Personality layout (the delete confirmation) and one
   icon menu item; build all seven devices; confirm `Rez.Styles` compiles at
   `minApiLevel` 4.0.0 and the solar 260/280 px screens place the hints.
1. *Menus, confirmation, toasts (S).* Slices 3, 4 and 6 above; the icon SVGs we
   draw ourselves.
2. *Summary loop (M).* Slice 5.
3. *Data pages (M).* Slice 2, and the button map once decided.
4. *Pre-start page (S).* Slice 1.
5. *Fonts and the rest (S).* The `BionicSemiBold` fix and slice 7.

Acceptance: on the fenix 9 Pro and in the solar simulator, the stop menu,
Discard confirmation and summary sit beside Garmin's own photos without
standing out — same fonts, the library's icons where it has them, hints at the
real buttons — and no screen needs a hint line to explain its buttons.

---

### 5. On-demand HRV capture on the watch — P3 · M

The open SDK has no nightly HRV, but `Toybox.Sensor.HeartRateData` (API 3.0.0,
through `Sensor.registerSensorDataListener`, needs the `Sensor` permission)
delivers beat-to-beat intervals. The app could take a short seated capture on
demand — a couple of minutes each morning — and compute RMSSD. That is a
*different measurement* from Apple Health's SDNN and from Garmin's overnight
value, so it gets its own `hrv_ms` / `hrv_method` columns (added to
`daily_wellness` additively) and its own baseline series; item 2's series rule
already treats `(source, method)` as a series identity, so methods are never
mixed in one baseline.

1. The `Sensor` permission and a capture view: start, progress, a motion and
   quality check, and a discarded window when too few intervals are clean.
2. `hrv_ms` / `hrv_method` through `validate`, the store and
   `merge_for_scoring`; `sources.hrv` names the series.
3. The readiness HRV component scores the watch series once it has the three
   readings in 14 days that `_score_hrv` already needs.

Needs item 2's slices 1–3 first. Acceptance: a capture reaches `daily_wellness`
with its method, readiness scores it from its own baseline and says so, and
Apple's SDNN series is untouched.

---

### 6. Watch: package-owned screens — verify and finish — P2 · M

Added 2026-10-11. The watch app is now a core library (`garmin/core`) inside an
app shell, and each package's `watch.yaml` says how its sessions look
(`data/commons/watch_vocabulary.json`, `src/watch_spec.py`,
`GET /user/today-session?spec=1`, one `SpecRenderer` in place of the eight
slot-type renderers and `ArchetypeBehavior.mc`). Everything builds for the seven
products and `test_watch_spec.py` passes. Still to do:

1. **Hardware (S).** Sideload a `--demo` build and walk each demo programme:
   pre-start → data pages → LAP → stop menu → Discard? → summary, beside the
   1.3.0 photos. Visible changes to confirm: a side-tracked get-up alternates
   Left/Right on each set (it never switched before), Gym Jones' get-ups count
   toward 100, the TGU phases strip, the pentathlon RPM beside the clock, and a
   weighted ruck in km on its main block only. Then a real day against
   production with `?spec=1`.
2. **Monkey C unit tests (S).** `build.sh --test` compiles `garmin/core/test`; it
   was never run, because the simulator was not reachable from the session that
   wrote it. It did not even compile from #152 until 2026-10-18 (`WireTests.mc` indexed an
   untyped `{}`). First run 2026-10-18 on `watch/spec-render`: 13 tests, all passed, among
   them `specFixturesDrawEveryCase` (the 28 cases the Apple Watch's `WatchSpecTests` run).
   `monkeydo -t` exits 1 even when all pass; read its RESULTS table.
3. **Server fields — done 2026-10-18 (item 14.5).** `targetRpm` came from the
   exercise's IKMF cap (#102); `switchAtSec`, `restUntilHr` and `bells` now do
   too — from archetype slots and exercises.yaml, through `_encode_watch_exercise`.
4. **Split `WorkoutController` (M).** Still 1,300 lines; the plan was
   Recorder / HrStore / GpsTrack / StepClock / SetLog / Upload behind the same
   facade. Not needed for packages to own their screens, so it was left for
   after the hardware check.
5. **iOS Apple Watch (M).** It still picks views by `slotType`/`archetypeId`; it
   could read the same `?spec=1` table. Moved to item 14.

---

### 7. Phases and tracks: review the text, verify iOS — P2 · S

Philosophies own their phases since 2026-10-13 (`src/phases.py`, CLAUDE.md
*Philosophies own their phases*). Open:

1. **Review the drafted phase text (S, content).** Every phase name, focus,
   description, adaptation list and intensity line in the eleven
   `philosophy.yaml` files was drafted from that package's own notes. Gym Jones'
   Accumulation → Transmutation → Realization, Horsemen's four months and Ido
   Portal's isolation → integration → expression come from their notes;
   Wildman's phase names, and the single repeatable phase given to Starting
   Strength, CrossFit, Marcus Filly and BJJ, are inferences.
2. **Review the widened `applicable_phases` (S, content).** The per-phase
   coverage check needed eleven archetypes to apply to more kinds. Wildman's
   General Practice now runs `kb_pentathlon_training` as its strength-endurance
   session in every phase, because that is the package's only one; a general
   strength-endurance archetype may be the better fix.
3. **iOS — verify in the simulator (S).** Written on 2026-10-13 without a Mac:
   the builder's track picker and start phase, the settings sheet's, Program ▸
   Current's phase names and kind colours, Today's label, the methodology
   sheet's tracks and Analytics ▸ Program's phase name and focus;
   `PhaseTrackTests` added. Not yet compiled or run: build, run
   `./ios/run_tests.sh`, and screenshot the builder's step 2 (Wildman, two
   tracks), Program ▸ Current on an Uphill program, and the methodology sheet.
4. **Analytics frame (S).** `/analytics/program` now returns the phase's
   `label`, `description` and the `track`; both clients show the label and
   the phone the focus, neither the description yet.

---

### 8. Web ↔ iOS parity — P2 · M

From the feature-parity audit of 2026-10-13 (branch `web-ios-consolidation`),
which unified the menus and sections of both clients
(`information-architecture.md` §2), made Recovery and the Apple Watch show the
server's readiness, gave Today's suggestions Accept, added Log ▸ Sessions on the
web, and moved the workout analysis, the Load KPIs and Today's compliance to the
server. Left open:

1. **Strava and Garmin connect on the phone (M).** The web connects, syncs and
   backfills both (Settings ▸ Connections); the phone only has the per-source
   toggles. The OAuth callbacks land on the web (`_integrations_redirect`), so
   the phone needs a server-side return URL for the app
   (`ASWebAuthenticationSession` with a custom scheme) before any UI.
2. **Equipment profiles (S).** `GET /constraints/equipment-profiles` exists and
   neither client offers the presets: the web's equipment list is hard-coded and
   `useEquipment` is never called; the phone's `fetchEquipmentProfiles` has no
   caller. Offer them on both Equipment sections or delete the route.
3. **Dead code (S).** `FITFileParser.swift` and `Swiss3DMapView.swift` (iOS);
   `usePlannedSessions`, `fetchProgressionHistory` and `useEquipment` (web);
   `computeWeekInsights` and `computeDevelopmentTrends` in `lib/sessionAnalysis.ts`
   since Today's card reads the scorecard; the phone's `AnalyticsEngine`
   weekly-consistency and modality helpers once the fallback is retired.
5. **Session insights are still client-side (M).** `lib/sessionAnalysis.ts`
   `computeSessionInsight` (prescribed vs actual on a matched workout) runs only
   on the web; the phone has no equivalent. Serve it with the workout analysis
   so both clients show it.
6. **Weekly zone summary (S).** Analytics ▸ Recovery's `WeeklyZoneSummary` on the
   web still splits zones in the browser; read `/health/load/summary`'s zone
   minutes instead.
4. **Profile's fifth segment truncates on the phone (S).** "Benchmarks" shows as
   "Benchm…" in the segmented control (it did in fourth place too). Either a
   shorter label on both clients or a scrolling selector in `AppSubTabPicker`.

### 9. Generation fidelity: every package built as its method prescribes — P1 · L

The combined plan of the Codex audit (`docs/package-quality-and-generation-audit.md`,
the ten root causes and matrix A–I), its Wildman contract
(`docs/wildman-generation-branch-handoff.md`, `src/training_contract.py`) and the
2026-10-19 re-measurement and research appended to the audit. It absorbs this
item's earlier contents (the fidelity baseline, kept below as 2.1–2.6).

**Where it stands (2026-10-22): every package is audited.** All eleven grade
`audited` on every track (`docs/package-fidelity/scorecard.md`), none graded out
since Horsemen's GPP Circuits was dropped. Each runs its author's published program as written — five as training
contracts (Wildman, Starting Strength, BJJ, Uphill, Marcus Filly), six as week
templates (Horsemen, CrossFit, Gym Jones, ATG, Kelly Starrett, Ido Portal) — and no
shipped package runs on the modality scheduler any more (its tests use
`test_packages/block_fixture`). What is left, in order:
1. *Ship the stack* — **done 2026-10-22**: #192–#195 merged, each reviewed first; the
   reviews found BJJ's module-only deload week read as ordinary by the analytics
   (`Context.is_deload_session`) and four dropped tracks with no successor, whose stored
   programs answered 422 on a regenerate (`former_ids`). iOS 1.28.0 (build 671) and
   Garmin 1.8.0 carry the rep schemes to the devices.
2. *Assessment gating* — **done 2026-10-22, as advice** (the owner's call, the rule of
   Wildman's layoff: recommended, never enforced). No source writes a pass mark, so a
   framework category's `advice` (`week_template.advice_for`, per level when it differs)
   says the method's recommendation once in each session, at its first movement: ATG's
   ladders (move up a step when it is yours without pain), Ido's versions (set the next
   level in the profile once yours is owned), Built to Move's retests (after day 21).
   The engine never moves a level. Left: Built to Move's tests scored against the
   book's bands (needs a copy of the book).
3. *Hygiene* — **output reviews done 2026-10-22**: every package's programs were read
   against its record (S6, recorded in each `fidelity.yaml` `reviews` and dossier),
   and what they found fixed — the first movement of a for-time or AMRAP piece had no
   count in CrossFit, Gym Jones and Horsemen (55 slots; `progression._parent_count`);
   Starting Strength's work-up forecast named the wrong jump (the deadlift had one
   7.5 kg jump where Rippetoe gives three); BJJ's conditioning appeared in the deload
   week alone (optional work now goes by the last build week's minutes); Uphill's
   Specific long days were apart (R20, `adjacent_to_by_phase`); Gym Jones's day 17
   pressed from the floor where the PDF writes a bench press; Wildman's shortfall notes
   lacked their weeks; `print_package` failed on CrossFit. Media (D3) and D4 now pass
   everywhere but Horsemen. Horsemen's D4 passes too (the plate shuffle read as a
   plank moving a plate; the rest went with GPP Circuits). Left: Horsemen's exercise
   media (15 of 217; content, item 3's kind of work, to be done on its own).
4. *GPP Circuits* — **dropped 2026-10-22** (the owner's choice): the source has no
   circuits program, only a circuit day in the macro, which itself repeats. The track,
   its framework, seven archetypes and the twenty exercises only they used are gone; a
   stored program that names it regenerates as the 4-Month Macro from its first month
   (a track's `former_ids`, `phases.find_track`).
5. *Rep schemes and the phone* — **done 2026-10-22**: a slot's `rep_scheme`
   (`progression.round_count`) carries Fran's [21, 15, 9] and 24 other workouts' schemes
   in CrossFit, Gym Jones and Horsemen, in place of the per-round average or first
   round; the web, the phone (`LoadFormat`, which now also shows an AMRAP's and a
   for-time piece's own count) and both watches show it, the watches each round's own
   count. A for-time piece's movements fold into its round on the Apple Watch, as they
   did on the Garmin, and its step lists them (`for_time` lines `components`). Needs
   the Garmin store release and a TestFlight build to reach the devices.
6. *Each package's "Left"* (step 4 below) — mostly material that is not public:
   Uphill's novice plan, Filly's 4x/5x tracks and Base Camp, CrossFit's scaled
   novice track, Operator Fitness II, the Starrett books; then Wildman's follow-ups
   (step 5), the portability leftovers and the Dev Lab (step 6).

The finding behind it: the contract fixed Wildman, and nothing else moved. Novice
Gym Jones, Horsemen, Filly and Uphill programs are half to three-quarters
substitutes, CrossFit is one AMRAP template, BJJ trains the mat once a week in
five, Starting Strength serves intermediates other sessions inside its novice
track — and the fidelity gate (184 of its 228 findings are intensity splits) sees
none of it. The Dev Lab's Impact tab waits: it explains degraded programs, and
the aim is to stop generating them.

**0. Land what exists (S) — done 2026-10-19.** `wildman-contract` merged as #172
(after a review that found the 422-for-every-infeasible regression, split sessions
refusing contract tracks, requirements ignoring level seeds, iOS never decoding
them, blends refused, and more — all fixed) and `dev_lab` as #173. CI also caught
that the loader listed files in the filesystem's order, so Linux (production) and a
Mac generated different programs from one request; it now sorts. Existing programs
keep their weeks until the athlete regenerates from tomorrow on, which keeps the
elapsed days, their logs and matches.

**1. Make the failures fail (M, engine + content).** A generated-sample check over
every package × track × level (the 2026-10-19 table, reproducible), with each
package's defining claims as failing rules — not intensity splits:
- a novice program is not mostly substitutes; a refused level says so instead;
- BJJ mat sessions cannot be satisfied by gym S&C, and outnumber it;
- CrossFit varies element count, modality and time domain across a cycle;
- Starting Strength serves novice LP to novices and a weekly-progression track
  to intermediates;
- no session is delivered with every slot empty;
- the constraint-impact profiles (no equipment, a knee flag, one bell, 3 days)
  either keep the method or refuse with the constraint that would unblock it.
Run in CI next to `check_fidelity.py`; its baseline only shrinks. Every step below
is judged by it.

**2. Shared fixes for the ten packages still on the old generator (S–M).** Since
2026-10-22 none is: what follows binds only a package written for the modality
scheduler (and Horsemen's excluded GPP Circuits).
1. *Injury data that resolves (S, content)* — **done 2026-10-20.** 54 of 63
   `modified_exercises` pairs and 78 of 143 `excluded_exercises` named no exercise
   (the "94" first counted here predated Horsemen's full catalog). Every id now names
   a catalog exercise, each pair is declared together in one package (a program draws
   only on its own), names the flag's patterns already cover went, and
   `validate_entities.py` holds both.
2. *No silent degradation (S).* A session with no exercise left is refused or
   replaced by a declared substitute, never delivered; `EQUIPMENT_SCALED` stops
   promising scaling — the 44 archetypes' `scaling.equipment_limited` becomes
   structured substitutions or goes.
3. *An acceptance gate for every program (M).* Run the step-1 rules and the
   fidelity errors at generate time, as the contract's `verify` does: 422 with the
   reason, never a saved program that breaks its method.
4. *Level against track (S).* A level a track is not written for is refused with
   the track that fits (or, until one exists, the honest reason), not served other
   sessions.
5. *The fidelity baseline's own items (from before):* intensity splits that cannot
   be met (content); Uphill's base phase never ramps (engine — becomes the weekly
   ramp policy below); deloads keep more than declared; real two-a-days and per-day
   session time; the framework's `progression_model` drives no prescription.

**3. Grow the contract (M each, engine).** The policies the remaining methods need,
each with a schema field, compiler support, a `verify` check and a test:
load per confirmed exposure (Starting Strength, Horsemen strength); a weekly ramp
that restarts after a deload (Uphill, Gym Jones); protected external sessions —
attendance, not exercises (BJJ classes); variation within declared families and
time domains (CrossFit, Gym Jones, Filly conditioning); assessment-gated selection
(Kelly Starrett, ATG, Ido Portal; the one not built, 2026-10-22). Optional modules on free days exist (2026-10-19).

**4. Move packages onto contracts (M–L each, content + engine)**, ordered by how
badly the default misrepresents the method and whether its policies exist:
1. *Starting Strength* — **done 2026-10-20**, audited 2026-10-21. A contract from
   Rippetoe's 2013 articles and Alter's "The Reset": A/B variants alternating A-B-A /
   B-A-B, `load_per_exposure` (a made lift goes up, a miss repeats, two reset 5 %, a lift
   with no weight works up), the Texas Method as the intermediate track
   (`track_for_level`), confirm by lift on both clients. Since 2026-10-21 (branch
   `bjj-strength-deload`) the stall ladder is Alter's: after one reset the week's second
   squat is a light day (80 % of the first, 2×5), after two the squat, bench and press run
   5×3 (`stall.light_day`, `stall.scheme`, `with_stall`); layoff resets are the module's
   `advice`, never applied (I4, the owner's Wildman rule). Left: a stalled Texas Method
   Friday (no source rule), exercise media.
2. *BJJ* — **done 2026-10-19** (`data/packages/bjj/training_contract.yaml`): classes
   grow with the week and always outnumber strength; deloads drop rolling; declared
   substitutes and optional blocks. The compiler gained sets × reps and hold blocks,
   exposures by days, per-block deloads, alternatives and optional blocks. Since
   2026-10-21 the strength is StrengthLog's program as written (module `periods`).
3. *Uphill* — **done 2026-10-21** (branch `uphill-review`): a contract from Uphill
   Athlete's public articles, PDFs and podcasts (the books could not be read) — six days,
   the long day half the aerobic time, the `weekly_volume` ramp (three build weeks of 10 %,
   a recovery week at half, holding from Specific on), the General Strength circuit, max
   strength, the ME PDF's ten workouts, Zone 3 from week 13, a one-week taper; modules in
   named `phases`. It borrows nothing now. Left: a novice track (the beginner plan is sold,
   so on the mountaineering article's numbers), hill ME, exercise media.
4. *Marcus Filly* — **done 2026-10-21** (branch `filly-review`): a contract running
   Persist's two published 3x sample weeks as printed (Pump Condition, Pump Lift: warm-up,
   strength intensity, strength balance, conditioning or a finisher, cooldown; tempo and
   RPE per block), two six-week cycles and a Bridge week at RPE 6–7. The shoulder rehab,
   bodyweight and mobility sessions (no source) are gone. Left: the 4x/5x tracks and a
   novice track on Base Camp (neither public), the within-cycle progression.
5. *Horsemen* — **done 2026-10-19.** Stage 1 corrected the package against the source;
   stage 2 runs the 4-Month Macro as written: each month's example weeks day by day
   (`week_templates`), every named workout of the source (and its API section) an archetype in
   its category's pool, prescribed as written, the athlete's missing equipment passing a
   workout over (`src/week_template.py`, CLAUDE.md). Names with profanity or the slur are
   cleaned; the PT test takes the first and last hard job-specific days. Left: the clients do
   not send a templated day's `category` on a single-session regenerate yet (the server
   infers it from the modality); a session that prescribes one lift twice (the 1RM work-up,
   then sets at a percentage of it) shares one log entry per exercise on every client — logs
   need a slot-scoped key; elliptical, stair master, climbing, paddling and skiing have no
   equipment id; "400 m Rob Shauls" is undefined in the source; GPP Circuits remains an app
   track on its own archetypes.
6. *CrossFit* — **done 2026-10-21** (branch `filly-review`): Glassman's template as week
   templates — three on, one off (and five on, two off), the day types (one element, a
   couplet for time, a triplet for 20 minutes) as pools of named workouts as written:
   Table 4, the Girls, Murph, Michael, J.T. and the 2005 days read; the Girls are
   selectable tests of their standards, recurring irregularly. The single 20-minute AMRAP,
   the every-fourth-week test and `avoid_with: [max_strength, aerobic_base]` are gone.
   Audited on 2026-10-22, once the scorecard's equipment had `rings` (the Gym Jones
   review), the ring dip no longer required a removed `dip`, and Murph came round within
   twelve weeks. Left: a scaled novice track, more of the archive.
7. *Gym Jones* — **done 2026-10-21** (branch `filly-review`): the two plans the
   repository holds, as written, day by day — Operator Fitness (six days: strength,
   recovery, progression, circuit, the pack hike, power endurance, intervals, the
   breathing ladder, accumulation) and Soldier of Steel (hard day, recovery day, one rest
   day; a novice with no track named gets it) — as week templates of one-workout pools.
   The three-block periodization, its deloads, the 2 km row block test and the generic
   strength/EMOM/complex sessions are gone; the old package is the modality scheduler's
   test fixture (`test_packages/block_fixture`). Left: Operator Fitness II (the copy ends
   at day 17).
8. *ATG, Kelly Starrett, Ido Portal* — audited ahead of assessment gating (the owner's
   call, 2026-10-22), each recording the gating as open. *ATG* — **done 2026-10-22**:
   Ben Patrick's own published workouts as week templates of one-workout pools — ATG
   Zero (ten movements, no equipment, three days), Program #2 (two workouts, once each a
   week) and his Knee Ability Pro week (four days); every movement at its pain-free step
   of its ladder, which the engine does not track (Patrick writes no pass marks). The
   Range → Load → Maintain phases, their deload and the post-operative rehab ladder from
   the design document are gone. *Kelly Starrett* — **done 2026-10-22**: Kelly and
   Juliet Starrett's Built to Move 21-Day Challenge (their own day pages), day by day —
   ten vital signs' tests and practices, then the practices stacked (sit-stands one more a
   day to 21) — then day 21 every day; the through-the-day habits (steps, food, standing,
   sleep) in each day's notes. The books were not found to read; the Supple Leopard track
   built from descriptions of them is gone. The tests are practised, not scored: their
   bands are on the book's pages. *Ido Portal* — **done 2026-10-22**: the Floreio Routines
   PDF, all thirteen routines at the athlete's level (beginner, intermediate, advanced),
   six days a week in the PDF's order. The Isolation → Integration → Expression phases and
   the `requires` that locked movements behind exercises the package did not have are
   gone. Assessment gating for all three is advice since 2026-10-22 (step 2 above);
   Built to Move's tests scored against its bands are left.
   A `requires` naming an exercise the package lacks locks that movement below elite;
   Horsemen's did too (`kb_clean_single`, `kb_halo`, `sb_clean`, `sb_squat`), which kept its snatch test, snatch ladder and 12-minute
   complex from ever being placed; fixed 2026-10-22, and the reach check
   (`check_exercise_coverage._pooled`) now counts a pool workout only when the level
   has unlocked every slot.

**Package fidelity method (2026-10-20).** `docs/package-fidelity/` is how every
package is checked and improved from here: the method, `status.yaml` (where each
package stands and which engine shape it needs, gated by
`tools/check_package_status.py`) and the source dossiers. The order below follows it.

**The scorecard (2026-10-20)** is step 1 above made concrete: `tools/evaluate_packages.py`
grades every package × track on Source, Execution, Robustness, Data and Measurement
(`docs/package-fidelity/scorecard.md`), ratchets in CI, and derives `audited`. Audited:
Wildman, BJJ, Horsemen (4-Month Macro), Starting Strength (2026-10-21); Uphill, Marcus
Filly, CrossFit and Gym Jones (2026-10-21/22); ATG, Kelly Starrett and Ido Portal
(2026-10-22) — every package. What the rest failed when the scorecard landed (E3 novices
served frameworks not written for them, E4 one archetype per modality, R1 empty sessions
under injuries, E5 no defining claims, M1 no currency) went with the rebuilds; what
still grades partial is hygiene (S6, D3, D4) and the excluded GPP Circuits.

**The review, reviewed (2026-10-21, branch `package-review`).** The Source grades were
declarations — five headings, a count of inventions, `sources_kind: primary`, `debt: []`
— and nothing compared a program with the source's numbers. Now each package keeps a
record in its folder (`fidelity.yaml`: sources with how much was read, rules with what
enforces each, inventions; `source_weeks.yaml`: the source's own weeks, generated and
compared), `status.yaml` is generated, a claim or lead measure counts only when a rule
cites it, CI runs every gate the README names, and a stale baseline fails (README,
CLAUDE.md). Re-reading the sources: Horsemen's sixteen weeks, Wildman's 32 swing
sessions and Starting Strength's weeks reproduce. Decided by the owner the same day:
BJJ's four classes at six days stand (I7, where BJJEE's week has five); Wildman's
"repeat workouts after a week off" (R11) is recommended in every swing session's note
and never enforced (the contract's module `advice`, I5). BJJ follows StrengthLog (owner,
the same day; branch `bjj-strength-deload`): its strength is StrengthLog's program as the
article prints it — two full-body workouts, six weeks of strength and hypertrophy, the
deload week's own two workouts, five weeks of power, repeating (R4, R6–R9; module
`periods`) — with the athlete's own weights and StrengthLog's rule for adding them (I2);
the grip and joint-maintenance session and the RPE targets are gone. The mat never
deloads on a schedule (I3). BJJ is audited.

**Packages without code (2026-10-21, branch `package-portability`).** R1 reads the
fidelity rules on the scorecard's own constrained profiles too. A Portability dimension:
X1, no code names the package (`tools/check_code_neutral.py`, no baseline — the last
literals went: the scheduler's `'bjj'` mobility branch and Kelly Starrett's archetype ids
became an archetype's `complements`, the selector's level concepts commons data, the
tracker's stale family copy the canonical one, the dead `gym_jones` exercise category,
both builders' `wk_kb_` stripping the server's `exercise_names`); X2, every step resolves
to a watch screen. `test_package_dropin.py` drops three packages in under new ids
(`TRAINING_PACKAGES_DIR`) and runs them end to end with the repository unchanged.
`tools/print_package.py` and the record's `reviews` (S6) are the output review.
Left — what a package still cannot bring in its folder, none of it naming a package.
The list is `tools/portability_gaps.json` (each gap anchored in the code;
`test_portability.py` fails when an anchor goes, so a closed gap changes its status
there), shown per package beside the matrix of what each has in and outside its folder
on Dev Lab ▸ Builder readiness (`GET /api/dev/portability`, `src/portability.py`; on Model
Interactions until 2026-11-13).
Today: the code is package-neutral, the repository is not yet drop-in. In order:
- **9.1 One command to onboard a folder (S).** Done 2026-10-30 (branch `feat/add-package`):
  `tools/add_package.py <id>` checks the folder (schemas, no id another package declares,
  every id in the commons), stubs its dossier, and records its scorecard, fidelity and
  coverage baselines, its `status.yaml` row and its golden hashes for that package only
  (`evaluate_packages.py --update-baseline --package`, `--dry-run`;
  `test_single_lane_golden.py --record --package`), refusing a fidelity finding, an orphan
  or a worse grade; `--check` writes nothing. `validate_entities.py --all` fails on an id
  two packages declare (the loader kept the first archetype, the last framework in the
  library and the first in `load_framework`, the last media entry, silently);
  `test_package_dropin.py` runs its copies beside the shipped packages, through the
  static reference cache and `add_package.py --check` (`test_add_package.py`). Since 2026-10-31
  the records live in the package's folder (`records/`, `dossier.md`;
  `src/package_records.py`), so a new package touches nothing outside it, and so do its
  own tests (`data/packages/<id>/tests/test_*.py`): `run_checks.py` finds them, a rule
  cites one as `test:tests/<file>::<fn>`, and they take the package from their folder, so
  `test_package_dropin.py` runs its renamed copies' tests too. Eleven packages' tests moved
  out of `test_training_contract.py`, `test_week_template.py`, `test_standard_tests.py` and
  `test_wildman.py`. And every composable track is blended: `check_styles.py` pairs each
  contract and templated track round-robin with its own kind and the other (23 pairs
  today, `blend_pairs`), each pair's level, days, minutes, mastery and implements taken
  from the two tracks' data, and fails a pair that composes wrongly or a track that
  composes in none of its pairs; the five named compositions stay for what they pin
  (an event date, two tracks of one package). `test_package_dropin.py` sees its copies
  paired and composed.
- **9.2 Standards in the package (M).** Done 2026-10-30 (branch `feat/package-standards`):
  `data/packages/<id>/standards.yaml` brings a package's own standards and any group it
  adds; `data/benchmarks/` is found by glob and its groups are
  `data/benchmarks/categories.yaml` (the output, order included, is byte for byte what
  the hard-coded lists gave). A package standard is its package's and its borrowers'
  (`validate_entities`, `check_provenance`), a taken id collides, and code naming one
  fails X1. The Cell keeps its own loader (`test_package_standards.py`).
- **9.3 Engine tables to data (M).** Done 2026-10-30 (branch `feat/engine-tables`): a
  modality's `priority_tier` and `typical_duration_minutes` are its file's (the loader's
  table overrode them; `combat_sport` now says its 3 and 60, the phantom `skill_work` is
  gone); an exercise's `sessions_per_week` is its package's (the six lifts the table keyed
  carry it in all seven packages that declare them); what recovers a pattern is
  `movement_patterns.yaml`'s `complements`, what equipment a category needs is
  `data/commons/constraints/category_equipment.yaml` (the table's `dumbbells` category and
  `weight_vest`, neither ever present, are gone); the cross-modality fallback order is the
  modalities' `fallback_rank`, which a framework's `fallback_modalities` overrides. Every
  program is what it was: 13 golden hashes changed only because each exercise now echoes
  its `sessions_per_week`, and were re-recorded for those packages.
- **9.4 Client vocabulary from one file (M–L).** Done 2026-10-30 (branches
  `feat/client-vocab`, `feat/client-vocab-2`). Each modality file and phase kind carries
  a `display` block (label, complication word, order, colour, the web's tint and shade,
  the web / phone / watch icons); the equipment an athlete can have is one list
  (`data/commons/constraints/equipment.yaml`: ids, labels, the pickers' groups,
  Profile's sections) and what a slot logs one table (`data/commons/outcome_fields.yaml`:
  fields by slot type, the exercise rules, the clock, the result kinds).
  `tools/gen_client_vocab.py` writes the web's `lib/gen/clientVocab.ts`, a
  `ClientVocab.swift` per Apple target and the four schemas' equipment enums (which had
  22 to 31 ids); the colour, icon, phase, equipment and outcome code on both clients reads
  them (`test_client_vocab.py`). Every value is what each client drew, but the phone says
  "Movement / Skill", the complication draws the modality colours, the phone's General
  equipment section is indigo like the web's, and the pickers no longer offer
  `assault_bike`, `dip_bar` or `foam_roller`, which nothing named — a stored
  `assault_bike` reads as `bike` (`src/equipment.canonical`, on generate, one session,
  substitute and the profile); `/api/equipment` lists all 30 ids, not 22.
- **9.5 A contract for any implement (M).** Done 2026-10-30 (branch
  `feat/contract-implements`): a contract declares `implement: {equipment, count}` (the
  document's, a track overriding it) instead of `requires_kettlebell_pair`; the engine's
  counts, inventory, notes and refusals read it (`src/implements.py`), as do the API's
  `entry_requirements.implements`, the impact tool, Explore's track card ("a pair of
  bells") and the check tools; the athlete's side is `<equipment>_count` /
  `<equipment>_weights_kg`, so `kettlebell_count` and `kettlebell_weights_kg` keep working.
  Both builders ask for whatever a track needs (the phone's constraints encode any
  `<equipment>_count`). Wildman's programs and wording are unchanged (36 golden hashes
  moved only for the contract's own echo); `test_contract_implements.py` runs a copy on
  a pair of dumbbells.
- **9.6 Watch capture declared (S–M).** Done 2026-10-31 (branch `feat/watch-capture`):
  each template in `watch_vocabulary.json` says what a step on it records, in the
  analytics' need ids (`records`), and `capture.session` what every session does; the
  scorecard's X3 (hygiene) reads each track's lead measure against the screens of the steps
  in its scope (docs/watch.md, "What they record"). Every lead is recorded on the wrist but
  Wildman's — rounds in an EMOM (`interval`) and cadence in a timed set (`timed`), screens
  that record only the step's window — and CrossFit's standards outside test days. Since
  2026-10-31 (branch `watch/record-counts`; Garmin 1.16.0, iOS 1.33.0) both watches record
  them: an interval step its finished rounds and seconds, a timed step its seconds, and a
  step whose slot logs what its screen cannot see carries it in `?spec=1` as `logs`
  (`src/outcome_fields.py`, `capture.asked`) — a timed kettlebell set's reps, which the
  athlete enters at the end (the Garmin's Results menu, the Apple Watch's completion
  screen) as its one set. X3 counts `logs`; Wildman's five tracks now pass.
- **Engine tables to data (M).** Done 2026-10-31 (branch `feat/engine-data`): the training
  levels (`training_levels.yaml`, eleven server copies and seven client ones), the
  intensities (`intensities.yaml`, five server tables, the schema enum and two dialogs that
  disagreed) and the progression constants (`progression.yaml`: RPE load factors, the 10 % /
  8 % ramps, which a framework's `progression_defaults` overrides) are commons data read
  through one module each; the schemas' level, phase-kind and intensity enums and the
  clients' lists are generated (the authoring dialogs offered eight of twelve phase kinds).
  Every program is what it was (131 golden hashes). A `rounds_for_time` slot is now prescribed
  as a for-time piece (it fell to 3 × 5). For the owner: `medium`, `submaximal` and
  `bodyweight` have no zone band; `hard` and `work_pace` have one but are not authorable;
  `progressing` has a band yet counts as load (intensities.yaml says so at its top). What
  stays engine: progression and contract models, slot types, recovery ranking and the 48 h
  floor (`tools/portability_gaps.json`).
- **9.7 Authoring tools (S–M).** Done 2026-10-31 (branch `feat/authoring-tools`):
  `mcp_server.py` checks every file kind a package carries with the gates' own validator
  (`validate_entities`; it knew four schemas, one of them gone, and wrote analytics, watch,
  contract, fidelity and source weeks unchecked), a package with `add_package`'s checks,
  writes where the loader reads (`TRAINING_PACKAGES_DIR`), imports without the SDK;
  `docs/mcp/README.md`, the extraction guide (standards in the package, the fidelity record)
  and the author guide's reference sections (valid values pointed at, not copied; the files;
  the cross-reference rules) are current. Decided by the owner the same day: the API's PUTs
  edit only the `custom` package, as its POSTs and DELETEs did — an authored package is
  changed as files in a branch, where the gates check it (`test_authoring.py`).

By design, not gaps to close: phase kinds, intensities, levels, and progression and
contract models are the engine's vocabulary — a package chooses among them.

**5. Wildman follow-ups (from the handoff).** General Practice runs Wildman's Phase II
since 2026-10-20 (the Nerd Math swing approaches, get-up and deck squat stacked as time
allows, the snatch once confirmed). Since 2026-10-31 the swing minutes alternate two-hand
and hand-to-hand swings by default (the PDF's Option C, R14; two-hand only is the track
option `swing_style`, asked in both builders; both watches name each minute's swing), and
the Codex tracks (I2 Get-Up & Loaded Mobility, I3 Double-Bell Practice) stay, labelled in
both builders as the app's own, as is I1 (owner, 2026-10-31). Left: his get-up and
deck-squat numbers (paid programs; the cycles here are the Nerd Math pattern). Review the double-jerk block (an app
invention) and whether advanced and elite should differ from intermediate; test
the new tracks in both builders and on both watches; close editing paths (moving a
session) that can break module spacing; generalise catalog reachability
(`check_exercise_coverage.py`) to every package once each is on a contract.

**6. Then the Dev Lab (S–M).** Done 2026-11-13 as item 20's steps 20.9–20.12. The Impact tab over `POST /api/dev/constraint-impact`
and the trace's per-candidate reasons — the step-1 report seen per program.

### 10. Progress tracking: what phases A–E left open — P2 · M

The plan of 2026-10-16 (Today's Adherence and Progress cards, the Program /
Progress split, a declared `analytics.yaml` for every package) shipped in
phases A–E. Open:

- **Exercise cards on the phone.** The web's come from `/progression/exercises`,
  whose expected line is `compute_expected_trajectory` — the generator replay
  the analytics engine replaced. Build them from the `/analytics/program`
  document's per-exercise series (`progress[].exercises`), on both clients.
- ~~Capture gaps~~ — closed 2026-10-16: a static hold logs seconds per set on
  the web (it had the reps column), an isometric skill-practice exercise logs
  its hold in seconds and a kettlebell in a timed slot its reps, on both
  clients (`lib/outcomeFields.ts`, `SessionLogging.outcomeFields`), and the
  Apple Watch writes each set's `durationSeconds`. The "clean" tick followed
  the same day (`require_clean`, Ido and Wildman).
- ~~Marcus Filly prescribes kg, not RPE~~ — closed 2026-10-16: a framework's
  `progression_overrides` (modality → model) writes the load; Filly's strength
  work is RPE 8 (6 in a deload) with a suggested starting weight, and his spec
  leads with load at the target RPE.
- ~~A standard per track~~ — closed 2026-10-16: a declared benchmark may be
  `{id, frameworks}`; Wildman declares the five pentathlon events for
  `kb_pentathlon` only.
- **Decision: does the review's score keep completion?** It is
  `0.4 × completion + 0.6 × trends`; Today no longer shows it (Adherence
  carries completion), so nothing depends on the answer but the Progress tab.
- **Watches (phase F).** Garmin glance: a week line from the `days` the watch
  already has (`week=1`), no server change. Apple Watch: the server's
  `completed` flags (it tracks completion locally and resets daily), then a
  complication with the week ring and readiness. One slim server `progress`
  object (week done/due, program %, the headline sentence) for both, read from
  the cached analytics snapshot — never computed on the morning sync. "Last
  time" per exercise in the session screens.

`tools/check_analytics.py` fails on a declared measure that applies in no
track; it caught Wildman's Ballistic load, Ido's Holds, and three measures
scoped to session types their frameworks never schedule.

### 11. Apple accounts: switch on and verify — P2 · S

Built on 2026-10-17 (branch `mobile-sign-up`): the iOS app signs up and in with
Sign in with Apple (supabase-swift `Auth`, `AuthManager.swift`, `Views/Auth/`) —
a native ID token checked against Apple's keys, so no secret, no email and no
domain — keeps password sign-in for web-made accounts, and deletes the account
from Settings ▸ Account (`DELETE /api/account`, `src/account.py`). The web
signs in to the same account with "Continue with Apple" (Supabase's OAuth
redirect). Done in the consoles: Supabase ▸ Apple on with the bundle id; the App
ID has Sign in with Apple; the Services ID `haerdsoft.TrainingCompanion.web`
(domain `<ref>.supabase.co`, return URL `<ref>.supabase.co/auth/v1/callback`);
a Sign in with Apple key (.p8).

1. **Switches left:** Supabase ▸ Apple ▸ Client IDs gains the Services ID beside
   the bundle id (comma-separated), Secret Key gets the output of
   `scripts/apple_client_secret.py`; Authentication ▸ URL Configuration lists
   the web host as redirect URLs (`https://training-e58.pages.dev/**` and
   `https://*.training-e58.pages.dev/**` for the per-deploy hosts);
   `fly secrets set SUPABASE_SERVICE_ROLE_KEY=…` and the 1Password field
   `.env.template` names.
2. **Renew the web secret every six months** (the script prints the date). A
   lapsed one stops only the web's Apple sign-in. A scheduled job could do it
   (the .p8 plus a Supabase access token as CI secrets, the Management API's
   auth config) if the calendar reminder proves unreliable.
3. **Revoke Apple's tokens on account deletion** before App Store or external
   TestFlight review (App Review requires it of apps with Sign in with Apple
   since 2022; Supabase does not). The phone sends the credential's
   `authorizationCode` with the delete; the server exchanges it at
   `appleid.apple.com/auth/token` (client secret signed with the same .p8, `sub`
   the bundle id) and posts the refresh token to `/auth/revoke`.
4. **On a phone** (TestFlight; the simulator has no Apple sign-in): sign up with
   Apple → empty Today; the same account on the web; sign out and back in;
   delete that account; an existing build updating stays signed in (the
   UserDefaults session is handed to the SDK once).
5. **Email code** (built and removed on 2026-10-17): `signInWithOTP` +
   `verifyOTP`, the "Magic Link" and "Confirm signup" templates carrying
   `{{ .Token }}`, Email OTP Length 6, and outgoing mail — Supabase's built-in
   mailer reaches only the organisation's members; a free single-sender SMTP
   (Brevo, or an iCloud alias with an app-specific password) needs no domain.
6. **Passkeys, once the web has a permanent domain** — the relying-party id is
   the domain and can never change without orphaning every saved passkey.
   Supabase's are a beta that adds a passkey to an existing, confirmed account
   (it cannot create one); they need the `webcredentials:` associated domain, an
   `apple-app-site-association` file on the site, supabase-swift's
   `@_spi(Experimental)` passkey calls and supabase-js ≥ 2.118 (Node 22).
### 12. Standards: deploy and verify on the devices — P2 · S

Built on 2026-10-17 in seven phases (each in *Done*): one name and one ladder in the
modality's colour; a history the athlete can manage; only a program's own standards lead;
programs schedule package-declared tests; logged sessions, both watches and imported runs
suggest results the athlete confirms. Left:

1. ~~**Production, in order**~~ — done 2026-10-17: backup, `011`, the `logged_on` backfill,
   `012`, then the deploy (#149). Existing Cell results dropped a level (Cell's own II–V
   words now map to entry…elite).
2. **The Garmin unit tests** — run 2026-10-18 (13 passed, `WireTests.mc` included; see
   item 6.2).
3. **On the watches:** a test day on the fenix (the `standard_target` line, the Results menu
   at Save, the session log arriving with `repsActual` and `standardResults`) and on the
   Apple Watch (the line under the exercise, Save Results / Not a test). Neither screen has
   been seen on a device or a simulator. Then a store release and a TestFlight build.
4. **A partial regenerate in a test week** can run the test twice or drop it when the days
   per week change: the clients keep the days before the cut (`spliceRegenerated`,
   `Regeneration.splice`) and the server places the week's test without knowing them (5 →
   3 days moves Fran from Monday to Tuesday; a kept Monday Fran and a new Tuesday Fran).
   Fix: send the kept weekdays and whether they hold the test; `_plan_week_tests` places
   only on days at or after the cut and skips with `already_tested`. Found in the review of
   #149.
5. **`contraindicated_with: [lumbar_disc_pathology]`** names no flag (the id is
   `lumbar_disc`) on 33 exercises, so it excludes nothing; `validate_entities.py` should
   check contraindications against `injury_flags.yaml`. The two the standards added say
   `lumbar_disc`.
6. **A test tries one session of its modality** (`_test_slot`, the first or the last of the
   week): if that day is too short the test is skipped even when another session of the
   modality sits on a long day.
7. **Not in scope, noted:** 400/800 m best efforts (no standard measures them); best efforts
   from Apple Health or live watch runs (no recorded speed — positions alone would invent
   records).

### 13. Heart rate from the programming: what is left — P2 · M

Since 2026-10-17 heart rate counts only where an exercise prescribes zones
(`src/analytics/hr_plan.py`): the whole recording when every prescription is a zone,
only the watch-timed minutes of the zoned exercises when a session mixes zones with load
(Fran's warm-up, a Starting Strength day's warm-up), nothing otherwise. Open:

- **Ship the watches.** The Garmin app's `exerciseTimeline` (`Wire.timeline`) needs a
  store release, the Apple Watch's step windows a TestFlight build; until then a mixed
  session recorded on the fenix counts nothing in zones (`untimed`). The Garmin unit
  test (`stepWindowsGoUpAsTheTimeline`) compiled but was not run — the Connect IQ
  simulator was in use.
- **Mixed sessions logged without a watch** (phone or web) stay `untimed`. Placing the
  zoned exercises by the plan's order and durations would be an estimate; decide whether
  it is worth showing as one.
- **Fidelity still uses the family rule** for the planned split (`src/fidelity.py`).
  Reading `hr_plan` there instead fires 126 new findings in seven packages — mostly
  strength-family sessions with zoned slots that the frameworks' `intensity_distribution`
  never planned for. Align the packages' distributions first, then the rule.
- **Pauses.** The Garmin app's offsets count its session clock, which stops while
  paused, as its own heart-rate samples do; a Garmin Connect file that becomes the
  canonical row is stamped by the wall clock, so after a pause a window lands late. Sending absolute `startAt`/`endAt`
  (the server already prefers them) would close it.
- **`progressing`** (Starting Strength's three lifts) is a load word that
  `progression._INTENSITY_ZONES` maps to a Zone 2–4 band; `hr_plan` treats it as load.
  Drop it from the map or give the progression its own token.

### 14. Watch parity: the Apple Watch on the server's contract — P2 · M

Added 2026-10-17 (`docs/watch.md` is the process and the parity table). The Garmin app
reads `today-session?spec=1&week=1` and renders the package's screens; the Apple Watch
gets sessions the phone builds from `/user/program` and picks views by slot type, so every
Garmin screen feature had to be rebuilt by hand or never reached it. Slices, each its own
branch:

1. **The missing app and the defects (S) — done on `apple-watch`.** The watch listed the
   app as "TrainingCompanionWatch"; it and both widget extensions now say Training
   Companion, and Settings ▸ Apple Watch says *App not installed* (`isWatchAppInstalled`)
   with where to install it. Fixed: a summary sent twice on finish; Save & End never
   marking the session done; a static hold that restarted its sets after each rest and
   never moved on; AMRAP-movement reps dropped; EMOM and AMRAP clocks that stopped off
   their page (now in `WorkoutManager`'s ticker); a second `WatchSessionManager` per
   `SyncManager.configure`; the phone crashing on a program that starts a week or more
   ahead; the watch saying *iPhone unreachable* while the phone's queued answer was on
   its way (the phone now replies to the request with the day; the watch says
   unreachable only when it is, *Couldn't sync* when the phone could not reach the
   server, and keeps a known state while asking); Settings' watch row not redrawing.
   Seen on a paired simulator (No Program, no program in the dev database); the
   workout fixes not yet seen on a watch.
2. **The phone relays the server's day (M) — done on `watch/relay-day`.** `syncProgram`
   forwards `today-session?date=&spec=1&week=1` as it is (`WatchDayMessage`: compressed,
   2.7 KB for a 20 KB day), the watch decodes `WatchDay` (in `WatchModels.swift`, which
   both targets compile); the phone's week/day maths, slot-type guesses, load wording, its
   own max HR and week list and its stored readiness copy are gone. The server adds
   `maxHR` with `?spec=1`; meta blocks (a BJJ round) now reach the watch, logged by name
   as on the Garmin; `not_started` says "Starts Mon 20 Oct". `data/watch_day_fixture.json`
   is written by the route and decoded by `WatchDayTests`. Uploads go live to a reachable
   phone, which answers once the server has them (`WatchUploadMessage`); the queued
   transfer is the fallback — between simulators it was never delivered, so an end-to-end
   run (watch → phone → workout, log, match → `completed` on the next sync) now passes
   there. The watch's done mark keeps the log's `apple_watch_live` source, and
   `standard_results` files that source as the watch's. The phone refreshes when it has stored
   a watch session (`.watchWorkoutStored`), so Today marks it done and the Workout complete
   sheet comes up; an empty first load now counts as the install's first, so the first
   workout ever is news, not history.
3. **Spec rendering (M), in two PRs.**
   - **3a, the shared ground — done on `watch/spec-render`.** `gen_vocab.py` also writes
     `ios/TrainingCompanion/WatchVocab.swift`; `WatchSpecText.swift` ports `ScreenSpec.mc` and
     `SpecRenderer.mc` (title, fields, lines, what LAP does) over a `WatchStepState` the
     engine will fill, with every switch exhaustive. `data/watch_fixtures.json` (28 cases,
     every template, field, title part, line, action and behaviour, and the fallbacks for
     unknown ids) runs in `WatchSpecTests` and, generated by `gen_spec_fixtures.py`, in the
     Garmin's `SpecFixtures.mc`. Sessions decode `screens`; exercises the fields the
     screens read. No screen changes yet.
   - **3b, the screens — done on `watch/spec-screens`.** Every step is the Garmin's data page
     (`DataPageView`: title, two fields, the rule, two lines) over `StepControlsView` (Start,
     then one button for what LAP does, and Skip); the eight slot-type views are gone.
     `WorkoutSessionState` fills `WatchStepState` (`+Page.swift`) and carries the outcome out;
     sides alternate per set, holds count down, a last set's rest leads on, and an AMRAP's
     movements are its round (`WatchSteps`: folded, "Next:" skips them). Seen on the
     simulator for all eight templates through `WatchDebugLaunch` (`TC_SESSION`, `TC_STEP`,
     `TC_RUN`, `TC_LAPS`, `TC_SKIP_HEALTH`, debug builds only).
4. **What the Garmin has (M), in two PRs.**
   - **4a, the list — done on `watch/garmin-features`.** Today ends in the Garmin's menu
     rows: Week (`WeekAheadView`: the server's days → sessions → steps), Progress (this
     week, the programme, the methodology's measure and trend) and Sync (the last sync in
     words, "ok 07:41" / "failed 07:41 · No phone"; a tap syncs). A rest day, or a day whose
     sessions are done, says tomorrow. The words are `WatchListText` (shared, tested), the
     Garmin's ActivityMenu.mc and SyncManager.mc.
   - **4b, the workout — done on `watch/workout-tools`.** The commands page has Set Next (the
     coming sets' reps, weight, RPE) and Edit Set (corrects the last set and carries it
     forward), and switches the metronome — a haptic beat at 60/RPM s while an interval works
     or a timed step runs. The end of a session shows the package's `watch.summary.pages`
     in its order: summary (time, sets, volume kg else kcal), heart rate (average, maximum,
     time per zone), exercises ("3x5 @ 100"); training effect stays the Garmin's
     (`WatchSummaryText`, shared, tested). Not yet: editing the plan before the start, pace
     edit.
5. **Server fields both use (M; 6.3) — done on `watch/server-fields`.** A slot's
   `switch_at_sec` and an interval slot's `rest_until_hr_pct` ride in the load
   (`progression.watch_cues`, also for a test's as-written load); an exercise's `bells: 2`
   marks a double. `_encode_watch_exercise` sends `switchAtSec`, `restUntilHr` — the share
   of the athlete's max HR in bpm — and `bells`, each only where it applies (the library's
   `bells` for a program stored before the field). The packages that prescribe them now
   use them: Wildman's anti-glycolytic practice is 20 × 15 s with each rest ending under
   68 % of max HR (~130 at 190; 90 s cap), Uphill's VO2max hill repeats 6 × 2 min with the
   walk down ending under 66 % (3 min cap) — both planning the minutes their timed blocks
   did, and an HR-gated interval's load carries its zone — and the pentathlon test's five
   events cue a hand switch at 3:00. Both watches switch hands in a timed block as well as
   an interval's work (the Garmin from 1.7.0; the timed title shows Left/Right), end the
   rest 5 s under the target (the Apple Watch through `WatchCues`), and read `bells` only
   from the payload, the id guess gone. The Apple Watch's "still recovering" guess on a
   set's rest is gone: neither watch gates a set's rest.

   `garmin/VERSION` (1.7.0) is read by `build.sh --release` and `--demo`, which print the
   version for the store form and the `ciq-v<VERSION>` tag.

### 15. Program preview: the phone, and what is left — P2 · M

The web and the server landed on 2026-10-20 (`feat/program-preview`): a generated program
is a draft until started (Program ▸ Preview: Overview · Calendar · Held back, Adjust, swaps
on the draft), slots carry `blocked_by`, `POST /programs/impact` opens the Dev Lab's
comparison to every athlete, and the Profile offers a regenerate only when
`POST /programs/constraint-change` says the change moves a session (an unaffected one is
adopted with `PATCH /user/program/constraints`). Before this, adding a kettlebell no
session used asked to rebuild the plan. Left open:

1. **iOS (M) — done 2026-10-20** (`feat/program-preview-ios`). The builder and the
   settings sheet's full regenerate preview a `persist: false` draft
   (`ProgramPreviewView`, design-system §6.39: Plan · Held back, Adjust, swaps on the
   draft) and start it through `saveProgramToServer`; `RegenerateOfferCard` asks
   `/programs/constraint-change` and adopts or offers (§6.17); `ProgramConstraintsDiff`
   ignores `open_space` and carries a contract's confirmations; the equipment and injury
   toggles are one component (§6.38). Left: a replaced *session* on the draft (the web
   has it; the phone swaps exercises only).
2. **Week templates say which check failed (S) — half done 2026-12-02 (item 28.1).**
   `generator._misfit` returns the failed check and a track nothing fits is refused with
   it, a reason a cause. Still open: a single day left out of a week that otherwise fills
   says "equipment, injuries or N minutes" in its compromise.
3. **Held back is slow (S).** 7–10 s for 12 weeks (seven generations; 79 MB peak RSS
   measured). Cached per body in the process; a deploy or a second machine starts cold.
   Consider running the relaxed generations only for the constraints the athlete has
   (already so) and fewer weeks for the comparison.
4. **Every regenerate is previewed — fixed 2026-10-27.** "From tomorrow onwards", the
   injuries sheet and the profile offer (web `hooks/useRegeneratePreview`), and on the
   phone Program settings' "Preview from this week" and the offer card
   (`AppState.previewRegenerateFromCurrentWeek`), open Program ▸ Preview in regenerate
   mode with the days behind the athlete as planned and every changed session marked;
   only its Apply saves. The offers' own "Apply from week N" is gone. It cost a block:
   the web settings sheet's start-date field re-anchored the program to tomorrow in
   memory, "From tomorrow" then counted from it, rebuilt all 16 weeks and saved them
   (repaired with `scripts/restore_program_version.py`). The field is read-only now, and
   `PUT /user/program` refuses an edit that moves the start date (409
   `start_date_changed`); only a started program (`keepDaysBehind`) sets one.
5. **The regenerate offer said nothing after Apply — fixed 2026-10-20.** Apply removes the
   difference the banner (web) and card (iOS) were shown for, so they vanished. Both now
   say "Rebuilt N weeks with these settings" until a new difference appears (web
   `RegenerateFromWeekBanner`'s `outcome`, iOS `AppState.profileOfferOutcome`, which also
   carries "doesn't change"; `preview.test.tsx`).
6. **Programs stored before `blocked_by` (S).** Their empty slots read the older generic
   words ("Nothing fits your equipment") until they are regenerated. Leave it, or fill
   `blocked_by` on read for the current program's empty slots (one selector call per slot).
7. **The impact comparison's totals — fixed 2026-10-20.** `analyse` counted `total` over
   the athlete's sessions while `changed` also counted reference sessions the program no
   longer had, so Horsemen read 48 changed of 26. `total` is now every position either
   program has a session at (`actual` and `reference` beside it), and both clients say
   "N of M sessions change" again (`test_constraint_impact.py`).
8. **The validator's minimum-days warning misleads single-modality methods (S).**
   `MINIMAL_DAYS` says "lower-priority modalities will be dropped" for Starting Strength,
   where nothing is; the preview's Schedule section repeats it. Word it from what the
   scheduler actually dropped (its compromises), or say nothing when one modality runs.
9. **Vite in a worktree under `.claude/` misses file changes (dev tooling, S).** The
   watcher served the first transform of each file until Vite was restarted. Try
   `server.watch.usePolling` or an explicit `server.watch` path when the root is under a
   dot directory; meanwhile restart Vite (`--force`) after edits in a worktree.

---

### 16. Garmin's official Connect API — P2 · M

Added 2026-10-23, from a r/Garmin thread the athlete shared. On 2026-10-21 Garmin
reopened its Connect Developer Program, closed to new applicants since March 2026, as three
tiers ([DC Rainmaker](https://www.dcrainmaker.com/2026/10/garmin-connect-api-revamps-connect-developer.html),
[the5krunner](https://the5krunner.com/2026/10/22/garmin-personal-api/); check
developer.garmin.com for the terms):

- **Personal**: free. One person makes a key in Garmin Connect themselves, with no
  application, and it is read-only. It gives activity summaries, full FIT files, and
  health and women's health summaries. FIT files sent through the API have some fields
  Garmin calls proprietary removed. VO2 max, recovery time and training status or load are
  not listed.
- **Startup**: free, for up to 1,000 users, and approval is said to be almost immediate. It
  has the same data plus the **Training and Courses APIs**: structured workouts and courses
  pushed to Garmin Connect, which sends them on to the watch. Data arrives by push only,
  with no historical backfill.
- **Enterprise**: historical backfill, support, and more than 1,000 users. There is a
  $1,000 entry fee, then a fee per monthly active user, payable from 2027-04-01.

**What exists.** `src/garmin_connect.py` (OAuth 2.0 + PKCE, activity fetch, backfill), the
webhook and `src/garmin_worker.py` with its `garmin_webhook_events` queue. Because the portal
was closed, all of it was written against a local stub (`test_garmin_webhook.py`). The
module docstring says its hosts, paths and scope are unverified. The web's Settings ▸
Connections has the Garmin button.

1. **A Personal key on the athlete's own account (S).** This is a spike: pull one activity
   and one day's health summary, and compare them with what the Connect IQ app and the
   Apple Health relay send now. Check which FIT fields are removed (HR series, laps, sets),
   whether sleep, HRV, Body Battery and resting HR are in the health summary, and the rate
   limits.
2. **Apply for Startup and verify the integration (S).** Check every endpoint in
   `garmin_connect.py` against the real documentation. The backfill call is Enterprise-only,
   so connecting an account must manage without it: say "from today on", or ask for a
   manual FIT upload of older workouts. Then turn it on in production.
3. **Activities by webhook (S).** For a Garmin user this replaces Garmin → Apple Health →
   relay and the manual FIT upload. Dedup already ranks the `garmin` source; check that the
   matcher and `fastest_seconds` get the speed they need from an API FIT file.
4. **Health summaries (M).** Daily resting HR, sleep, Body Battery and stress, read by
   `_bio_for_scoring`. It could replace the Connect IQ wellness posts (item 2) and the
   phone relay's resting HR, which only gets there after Garmin Connect has synced to Apple
   Health. Keep one series per method (`wellness.merge_for_scoring`), never a day-by-day mix.
5. **Push the program's sessions as Garmin workouts (M–L).** This is the big one: today's
   and the week's sessions arrive on any Garmin, without the Connect IQ app, and run in the
   watch's own workout player and summary. Map each watch template to Garmin's workout
   steps (sets with exercise, reps and weight; intervals; repeats; time and distance
   targets). Note what does not carry over: AMRAP rounds, for-time clocks, the lead-in and
   test results. Decide what that means for the Connect IQ app: keep it for what the
   native player cannot do, or offer both.

---

### 17. Explore: each philosophy's page read from its package — P2 · M

Added 2026-10-27 from an audit of Explore ▸ Philosophies (web
`components/explore/PhilosophyPanel.tsx`, iOS `PhilosophyDetailSheet.swift`). Nearly
every value on the page comes from the package, but the browser decides what it means,
with its own copies of engine logic, and what makes each method distinctive is not on it:

- **Exercise pools are empty.** The web's slot matcher (`PATTERN_ALIASES`,
  `exerciseMatchesSlot`) reads a slot's pattern or category, never `exercise_ids`, which
  1,748 of the 1,769 slots use, so almost every slot shows no exercise. The server has
  the right rule (`selector._matches_slot_filter`, already used by `src/explore_links.py`).
- **Archetypes in one flat list, some hidden.** Seven packages are mostly `pool_only`
  named workouts (Horsemen 195, Gym Jones 48, CrossFit 45, Ido Portal 35…), listed
  ungrouped; 21 archetypes (tests, off-framework modalities) are filtered out by the
  client's "modality in some framework" guess.
- **The browser computes the profile.** The modality radar adds every framework's
  `sessions_per_week` unweighted (a 1-week taper counts as much as a 16-week base);
  "Weekly shape" mirrors `goals._main_framework` and is the framework's, not the training
  contract's or the week template's that five packages actually run on; a modality's
  "×/wk" is the first framework's.
- **What the package says is missing or reduced to ids.** Phase `description`,
  `adaptations`, `intensity` and `tests`; training-contract modules; week templates and
  workout categories; `borrows_from`; the 125 cited rules of `fidelity.yaml` (the method's
  own claims, quoted from the source) and its inventions. `core_principles`,
  `intensity_model` and `progression_philosophy` are snake_case ids put into words by a
  regex on both clients. The Modalities section is commons text, the same on every page.
- **Colour off the system.** The header is violet for every philosophy (Mixed Modal's
  colour: Starting Strength reads as CrossFit) and frameworks blue (Aerobic Base's);
  `SessionsPerWeekRows` paints every modality in the philosophy's accent; levels have
  colours (`LEVEL_COLORS`, against frontend-design §8.1); recovery cost uses the status
  traffic light; the committed / core tiers are red and orange, Max Strength's and
  Strength Endurance's.

The rule, as for the analytics specs (`src/analytics/describe.py`): the server writes
one document per philosophy from its package, both clients lay it out, and no client
recomputes selection, frameworks or wording.

1. **The document (M).** `GET /api/philosophies/<id>/describe` (`src/explore_philosophy.py`),
   static, built once: identity (summary, sources, accent modality, levels, equipment by
   name, the two models in words); tracks with every phase's words, its week's source
   (contract modules, template days, framework) and modality mix, its intensity split and
   tests in words, and the track's mix weighted by phase weeks; the rules and inventions
   of `fidelity.yaml`; the sessions grouped by modality, then by category for named
   workouts, tests apart, each slot's exercises by the selector's rule; borrows;
   expectations. The web page is rebuilt on it in the order a reader asks — what it is,
   what a week holds, how it runs over time, what it holds true, its sessions, what it
   measures, what it needs — and the client's matcher, radar and framework mirror go.
   Raw ids and framework internals move behind a dev-build disclosure.
2. **One colour system (S).** Modality colour for what kind of training (mix, week, session
   groups), phase colour for where in the program, HR-zone colours for intensity, neutral
   surfaces otherwise. A *fingerprint* — the track's mix as a strip of modality colours —
   on the hero and on every landing card, replacing the radar. Levels, tiers and recovery
   cost lose their colours.
3. **A sample week per phase (M).** One week generated per phase for the reference athlete
   (`tools/check_styles.py` already generates every phase; ~40 s for all), shown in the
   Program ▸ Calendar's session cards. Generation is too slow per request on the 256 MB
   machine: build it into a checked-in file with a staleness check, or cache it per
   process on a data digest.
4. **Words the packages lack (S, content).** A one-line `tagline` per philosophy, the
   intensity and progression models in a commons vocabulary (label + sentence), and
   `notes` split where it addresses authors (Wildman's "Executable rules live in…").
5. **iOS (S).** `PhilosophyDetailSheet` reads the same document in the same order
   (design-system §6.18).

Acceptance: a new package with no code change gets a complete page (`test_package_dropin.py`
copies three); no slot of a shipped package shows "no exercises" when the selector finds
some; the page names no colour outside §8.

**Progress.** Slice 1 landed 2026-10-27 (`feat/explore-describe`): the document, the web page
on it (`components/explore/philosophy/`; `PhilosophyPanel` and `PhilosophySetupCard` gone),
and Explore ▸ Archetypes' slot exercises from `/explore/links` instead of the client's
pattern copy. Of slice 2, the header and framework colours went with the old page, levels
lost theirs in the archetype card and `SessionsPerWeekRows` draws each modality in its own
colour; the fingerprint is on the page's header, not yet on the landing cards (that needs
the mix in `/philosophies`). Found on the way: every phase of every shipped package runs a
contract or a week template — none reads its framework's `sessions_per_week` any more —
and several `notes` speak to authors ("src/week_template.py", "training_contract.yaml"),
which slice 4's `summary` should replace on the page. Not checked at phone width (the
headless shot opens the nav drawer).

**Glance first** (2026-10-27, `feat/explore-glance`). The page greets with marks, not prose:
spec tiles, the fingerprint, every track as a row on one week scale, phase cards with a
seven-day glyph and an intensity bar, goals and requirements as chips, the method and the
sessions as tiles; every paragraph opens in a sheet. The numbers are the server's `glance`
(`GET /api/philosophies/glance`, the same keys for every philosophy) — which is what a
**compare** view will set side by side (next). The landing keeps the outline and card of the
other Explore landings (frontend-design §13.6): its cards read the glance as a metadata line and
chips, not the fingerprint. Noticed: Uphill's phase frameworks declare a 360-minute
"ideal session" (its long day), so its tiles read "60–360′"; a package-side
`ideal_long_session_minutes` would fix it.

**Compare** (2026-10-27, `feat/explore-compare`). Two or three philosophies side by side on
both clients: `GET /api/philosophies/compare` sets their glances in rows and says what they
share, what only one has and which rows read alike (`src/explore_compare.py`); "For you" runs
each one's track on the athlete's stored profile (`POST /api/philosophies/<id>/for-me`, one
column at a time, never saved) and says what it would give — or why it cannot run as they
are. Web: Explore's landing Compare mode, "Compare with…" and the Similar rows
(frontend-design §13.11); phone: the builder's methodology step with two or three picked, the
methodology sheet's menu, `compare?ids=` (design-system §6.42). `src/profile_constraints.py`
is the server's first copy of "the profile as constraints" — the builders still build their
own, and a builder that read it would keep the two from parting. Noticed: at five days a week
(the default with no schedule) Uphill, Gym Jones, Kelly Starrett, Starting Strength and Wildman
all refuse; an empty profile makes the For you rows mostly "Not as you are".

**Added sessions** (2026-10-30, `feat/added-sessions`). A rest day can take a session on
the fly — mobility, an easy run — on both clients: `POST /sessions/generate` with `add`
picks one from any package (the library's mobility is all ATG's and Kelly Starrett's own
named workouts, which the selector never picks by modality, so the add path takes named
workouts that fit as written), and the session counts only once done. Not yet: adding from
the watches themselves, and a Garmin-side resync after a phone add (the Garmin app reads the
added session at its next sync).

### 18. Phone design and interaction uplift — P2 · L

A review of every phone screen on 2026-11-11 (about 60 screens and sheets) against
`ios/docs/design-system.md` and the iOS 26 SDK the app already targets. Decided with the
athlete: the amber accent as designed, with modality, phase, zone and status colours
unchanged; every hidden action gets a visible twin and keeps its gesture; Liquid Glass on
chrome and floating controls, content cards solid. The five tabs and their sections stay.
Seven phases, each one PR ending in the simulator with the design system updated.

**Done — 1. Foundation** (1.35.0, `feat/ios-design-foundation`). The system exists in code:
`AppColor`, `AppFont` (`AppTheme.swift`), the `AppMetrics` scale, three `AppAnimation`
springs that crossfade under Reduce Motion, one card (`AppCard` / `.appCard()`, radius 16),
one `SectionLabel`, one button family (`.appButton`). `AccentColor` is amber in all four
targets (it was empty: the app shipped system blue). `DesignTokenTests` fails on a fixed
font size, a colour literal, a bare `withAnimation`, a curve or a button style outside
their owners. Design-system §2, §4, §5, §6.4, §6.6, §7 rewritten to what ships.

**Done — 2. States** (1.36.0, `feat/ios-states`). `Views/AppStates.swift`: one reading of
a load (`AppLoadPhase`), `AppLoadingState` (the screen's shape, redacted), `AppEmptyState`,
`AppFailedState`, `AppErrorBanner`. A failed program load says so on Today, Program and
Overview with Try again (it read "No Program"); History, Log ▸ Activity, a history
version, Profile and Recovery got the error state they lacked; eight hand-built empty
states and every full-screen spinner are gone. Design-system §6.3, §7.3.

**Done — 3. Navigation and chrome** (1.37.0, `feat/ios-chrome`). The `Tab` API, the bar
shrinking on a scroll; the kept workout as the tab bar's accessory on every tab (it was a
card on Today); `.appActionBar` and `AppFloatingControls` — the four bottom bars and the
player's controls in glass, cards solid; `AppNavigation.swift`: sheet heights by content,
exercise reference and swap pushed inside a sheet, zoom from a session card, an Analytics
card, a workout row, Start workout and the accessory. The sub-tab picker stays an inset
(`safeAreaBar` still blurs the title on 26.2). Design-system §6.45, §6.47, §6.48.

**Done — 4. Discoverable actions** (1.38.0, `feat/ios-actions`). Every swipe and long
press has a visible twin: "…" on session cards and Calendar rows and "+ Add session" on a
rest day; Today's days and the Calendar's weeks as `AppPager` with chevrons, a title that
returns to today, and Today's `WeekStrip`; a log circle and "…" on exercise rows; "…" in
Log ▸ Linking, on a standard's results; remove buttons on logger sets and custom injuries
(per row, not an `EditButton`: those toolbars are taken); schedule chips as menus;
`MeasureRow` one push target with a chart button; the Progress chart's readout shown
before the first touch; two TipKit tips. Design-system §6.43, §6.49–§6.52.

**Done — 5. Screen passes** (1.39.0, `feat/ios-screens`). Today is `Views/Today/`: the
day's session as the hero card with Start workout on it, the inbox, Readiness / Adherence
/ Progress as three tiles; the pager is as tall as its page and titled with the date. The
builder is `Views/ProgramBuilder/`, a file a step: a step indicator, the glance facts on
each methodology card (the phone now reads `/philosophies/glance`), Next / Preview program
in the action bar. Session detail folds done-as-written, notes and fatigue into "After the
session". A workout's charts share one scrubber with a readout line. Profile's selection
cards and zone bar, Settings' Diagnostics row, `.searchable` in Replace, activity names
capitalised in Linking. Design-system §6.10, §6.13, §6.49, §6.53–§6.55.

**Done — 6. Motion** (1.40.0, `feat/ios-motion`). `AppMotion.swift` owns the small
motions, each one modifier and still under Reduce Motion: numbers roll (Today's tiles,
readiness, Load's totals, done of scheduled), symbols answer a state (the log circle, mark
complete, linked pairs, the week strip's marks, pause / play), the card stacks of Today and
Analytics ease in at the scroll's edge, and all 17 charts draw themselves once. Finishing a
session is shown when Today is next seen (`AppState.justCompleted`): the card's stripe
turns emerald, its check scales in, the week strip's dot fills. `DesignTokenTests` keeps
`.contentTransition(`, `.symbolEffect(` and `.scrollTransition(` to that file.
Design-system §7.5, §6.56.

7. *Accessibility and system surfaces* (1.41.0). `AppAccessibility.swift`: 44 pt targets,
   several texts read as one fact, every chart's numbers as its value (`ChartSummary`), a
   symbol beside a colour-only status under Differentiate Without Colour, and rows that
   stack at the accessibility sizes — every tab was laid out at the largest. The widgets
   draw in the tinted and clear modes, Today comes to the Lock Screen and Week Count is
   new there; the Live Activity has Pause / Resume and Skip, run in the app by
   `WorkoutRemote`. Design-system §6.57, §6.58, §6.44. Not seen in the simulator: the
   widgets on a Home or Lock Screen, the Live Activity's buttons (only the island's
   compact form), and Differentiate Without Colour, which `simctl` cannot switch on —
   check them on a phone.

Not in it: the `@Observable` migration (118 `@Published`, no visible change), Control
Centre controls, App Shortcuts.

### 19. Web design and interaction uplift — P2 · L

The phone's uplift (item 18) left the two clients apart: the phone has a design language,
one helper per rule and a test that fails on a breach; the web had a long design document
whose rules lived in prose and copied class strings. Measured on 2026-11-11: ten durations
typed inline in 31 files and a page transition pasted about twenty times whose exit never
ran; six loading looks, three retries in the whole app, no error boundary; no toast, no
optimistic write, three pending styles, four destructive actions with neither a
confirmation nor an undo; a session card that is mouse-only with its complete toggle behind
hover; six hand-copied tab selectors; emerald meaning done and six other things; 14 of 17
chart files with no text alternative.

Decided with the athlete: an action answers **in place**, and a toast appears only where
the result leaves the screen (the undo of a removal, a background save that failed); the
four themes stay, and "do this" and "done" become tokens each theme keeps apart; mobile web
fixes what is broken (a drawer that starts closed, slides, traps focus and closes on
Escape; 44 px targets; nothing behind hover) and gets no bottom tab bar. Seven phases, one
PR each, each updating `docs/frontend-design.md`, adding its row to that document's rules
table (§1.8) and its line to `frontend/test/designRules.test.ts`.

**Done — 1. Foundation** (`feat/web-foundation`). `lib/motion.ts` is the only file that
writes a duration, an easing or a spring — the phone's presets by name (`springStandard`,
`springSnappy`, `layoutChange`, `crossfade`, `chartEntry`) and the props built on them
(`riseIn`, `pressMotion`, `collapseMotion`, `stepVariants`…); `globals.css` carries their
CSS twins (`--motion-fast|base|slow`, `ease-standard`, `ease-exit`) and one
`prefers-reduced-motion` block for everything outside Framer (sheets, dialogs, popovers,
CSS transitions). `components/layout/Page.tsx` is every routed page's root and
`RootLayout` keys the outlet by path, so the page leaving runs its exit — un-keyed, it
never had. Sheets open in 250 ms and close in 150 (they took 500 and 300 beside pages at
250 and 150). `--action` and `--done` exist in every theme; Military's olive and Zen's
sage primaries sat 33° and 10° of hue from emerald, so a primary button read as a finished
one — Military's is khaki and Zen's clay now, and `semanticContrast.test.ts` holds 55° of
hue between the two and AA for the text on each. `--destructive-foreground` is defined (the
button's text colour resolved to nothing). `test/designRules.test.ts` reads the sources
and fails on a transition, duration or easing outside `lib/motion.ts`, a `duration-200`
or `ease-in-out` class, and a page that writes its own transition. Frontend-design §1.7
(the design language), §1.8 (every rule in one table) and §9 rewritten to what ships.

**Done — 2. States** (`feat/web-states`). `components/shared/states/`: `loadPhase` (content
is never replaced by a reload or its failure), `LoadingState` (skeletons in the shape of
what is coming — the one loading look, where there were six), `FailedState` ("Could not
load", the message, Try again), `QueryState` around a query; `ErrorBanner` takes `onRetry`
for a reload that failed over content; `RouteErrorBoundary` keeps the sidebar when a page
throws. Every page and tab reads through them, and the ones that had no state got one:
Analytics ▸ Load drew zeros until its summary answered, Program said "No program generated
yet" while loading and when the load had failed, a workout that could not be fetched read
"Workout not found", Today's Readiness card read "Ready" before any score, Explore's
archetypes and exercises, Profile's injuries and standards, the builder's philosophies and
Today's widgets had no failed state. Retries went from three to every failed state. The
only spinners left are `Spinner` in a working button and `Working` beside the words of a
running action (`ui/spinner.tsx`); `LoadingCard` and `DumbbellLoader` are gone. The dashed
border stays where it means absent or optional and the test lists those files. Design test:
*three states before content*. Frontend-design §11.2–11.3.

**Done — 3. Feedback** (`feat/web-feedback`). `Button` takes `loading` (the spinner in the
icon's place, the label unchanged; there were three pending styles and labels that turned
to "Saving…"), and every pending button uses it. `lib/toast.ts` over sonner with two uses
only — `toast.undo` and `toast.failed` — and `Toaster` in the theme's surface colours.
Removing an imported workout no longer happens without a way back: the row leaves, the
server is told when the six-second Undo closes; removing an added session can be undone
the same way. Disconnecting Garmin or Strava asks first (`ConfirmDialog`, saying what stops
and what stays). Deleting a result and confirming or dismissing a suggestion show at once
and roll back with a toast when the write fails. Completing a session scales its check in
(`DoneMark`) and is said to a screen reader (`announce`, `LiveRegion`). Design test: *every
action answers*. Frontend-design §11.5–11.8. Left for 4: a new link's row settling in
Log ▸ Linking, and Today's first card arriving after Start, which need the list motion.

**Done — 4. Motion** (`feat/web-motion`). `components/motion/`: `RollingNumber` (Load's
totals under a period switch, Today's adherence and readiness), `TabPanels` (Log,
Analytics, Profile, Settings), `Collapse`, `PresenceList`, `Stagger`. `SubTabs` replaces
the six tab selectors — a tablist with arrow keys, a pill that slides to the selection,
44 px on touch — and `PageHeader` the eleven hand-written headers; Profile's section moved
into `?tab=`. Every chart series draws through `useChartEntry` (one timing, off under
Reduce Motion; there were three regimes and eight series switched off). The navigation
under `md` is a drawer on `ui/sheet` that starts closed, where a persisted flag used to
open an overlay over every page on a phone. Design test: *what changed, and where it came
from*. Frontend-design §11.9, §12.1, §13.1, §17.2–17.5. Not done, and left to the page
passes (7): the session card growing into its side panel by a shared `layoutId`, a new
link's row settling in Log ▸ Linking and Today's first card arriving after Start —
`PresenceList` and `Stagger` exist and have no caller yet.

**Done — 5. Actions** (`feat/web-actions`). Today's week grid: each session card is one
stretched button with a "…" menu (Open · Mark complete · Move to a day) and an
always-visible complete toggle, where the card was a `div` with `onClick` and the toggle
appeared on hover; the drag has a keyboard (Space, arrows, Space) with announcements, and
un-completing from the grid now reaches the server (it only ever cleared the local tick).
`WorkoutRow` the same shape. Focus ring, press and the 44 px touch target are three
blocks in `globals.css`; `Tip` replaces `title` on buttons and shows shortcuts; `g` +
letter, `[` `]` and `?` come from `lib/shortcuts.ts`; scrollers keep their place per
history entry (`lib/useScrollRestore.ts`). Design test: *nothing behind hover*.
Frontend-design §11.10. Left to the page passes: scroll restoration for Explore's and
Profile's inner panels, Workout detail and Preview; a keyboard drag in Log ▸ Linking
(select-then-pick is its twin today).

**Done — 6. Colour** (`feat/web-colour`). Done is the `--done` token and a verdict
`--good` / `--warn` / `--bad`, each theme's own and AA as text on the page, a card and its
own tint (the contrast test computes it from the CSS; the light `--done` was darkened to
pass). The 136 raw emerald and green classes are gone, and every hex literal left the
components for a named constant (`lib/dataColors.ts` beside the modality, phase, zone and
movement modules). All 17 chart files draw inside `ChartFrame`, one image whose name is
what it draws and its numbers in the phone's words (`lib/chartSummary.ts`). A skip link,
one `h1` a page (Today had two), form labels tied to their controls, and
`eslint-plugin-jsx-a11y` in the lint. Design test: *hue is data, emerald is done*.
Frontend-design §8.3, §8.8, §8.12, §12.11. Left: about 150 amber, red and orange classes
that are notices rather than verdicts keep their `-700 dark:-300` pairs; focus returning
to a sheet's trigger is Radix's own and was not re-tested per sheet.

**Done — 7. Page passes** (`feat/web-pages`). Every page read at 390 px: no page scrolls
sideways and each has one `h1`; Today's week, seven columns squeezed into a phone, now
scrolls in its own strip and opens on today. The amber, red and orange notice classes
phase 6 left are the `warn` and `bad` tokens (32 files), a recorded workout's metric icons
are named data (`METRIC_ICON`), and the design test fails on a raw warm hue outside the
colour modules. Explore's topics, Profile ▸ Standards and the Settings tabs keep their
scroll per history entry (`ScrollPanel`), as do WorkoutDetail and the preview.
Frontend-design §16 is now the reading order for a page, each line a row of §1.8; CLAUDE.md
lists the web's helpers. Not done, and not planned as phases: the session card growing into
its side panel (shared `layoutId`), `PresenceList` and `Stagger`, which exist and no page
uses yet, a keyboard drag in Linking (select-then-pick stands in), `PageHeader` on
ProgramHistoryDetail and WorkoutDetail's own header bars. Not checked on a device: the
44 px touch targets under `pointer: coarse`, OS Reduce Motion, and the Light, Military and
Zen themes page by page (their contrast is computed, their look was not reviewed).

**Done — review fixes** (`feat/web-review`, after six reviews of the stack). On touch the
week card's "…" and complete toggle shared one 44 px target (a tap on the menu completed
the session): they take opposite corners. A replace keeps a panel's scroll. Analytics ▸
Load keeps the last period's answer while another loads or fails; a failed workout
request is an error, not "not found"; a failed session-log load is not "nothing recorded";
a failed disconnect says so. Program saves are serialised and an undone removal returns to
its index. The leaving page keeps its location; the drawer closes when the window passes
`md`; a refused correction is answered in its row; shortcuts wait for an open select;
`RollingNumber` reads "1,234" and "4:58"; Light's `--warn` moved off the red's hue. Left: a
workout removed inside the undo window is not deleted when the tab is closed at once (the
request needs the token, read asynchronously — a `keepalive` send with a cached token);
shortcuts during a keyboard drag; `QueryState` has no caller.

**2. States.** `components/shared/states/`: one reading of a load (`loadPhase` — content is
never replaced by a reload or its failure), `LoadingState` (the one loading look, in the
content's shape), `FailedState` with Try again, `ErrorBanner` with a retry, `QueryState`
around a query; a route error boundary that keeps the sidebar. Every page and tab that
lacks a loading or failed state gets one; the hand-made spinners, "Loading…" lines and
dashed empty blocks go.

**3. Feedback.** `Button`'s `loading` prop in place of the three pending styles; the one
toast (undo, failed background save); a confirmation that names what stops for a
disconnect, an undo for a removal; the completion moment (stripe, check and week dot in
one spring); optimistic standards results with rollback; pending and saved announced.

**4. Motion.** `components/motion/` — a number that rolls when it changes, lists whose
rows arrive and leave, a collapse, tab panels that crossfade by direction; one `SubTabs`
(a tablist with arrow keys and a pill that slides) for the six copies and one `PageHeader`
for the eleven; charts drawn once through `lib/chartMotion.ts` and still under Reduce
Motion; the mobile drawer; a detail that grows from the card that opened it.

**5. Actions, keyboard and touch.** A visible twin for every hover-only control and a "…"
menu holding Move · Replace · Remove as on the phone; every clickable `div` a button with
a focus ring, a press state and a 44 px touch target; tooltips with names for icon
buttons; drag and drop from the keyboard; scroll restored per route; a few shortcuts.

**7. The page passes.** Each page against the rules table, in sidebar order, at desktop
and 390 px in two themes; §16's checklist rewritten to point at §1.8.

Not doing: a bottom tab bar on mobile web; new modality or phase colours; in-app motion or
density settings; a number computed on the client.

### 20. LLM package builder: the foundation — P1 · L

The next feature is a builder: an athlete describes a method, a model writes a whole
package, and the running app picks it up. Item 9 made the *code* package-neutral and a
folder droppable into a checkout; this item is what stands between that and a package
written while the app runs. Analysed on 2026-11-13 — what holds: no code names a package,
generation re-reads the packages on every call, `mcp_server.py` writes and validates a
whole folder (a local developer process), standards live in the package. What does not is
the list in `tools/portability_gaps.json`, each gap anchored in the code and citing its
step here, shown on **Dev Lab ▸ Builder readiness** (`GET /api/dev/portability`).

Decided with the athlete: a built package is **for any user and private to its owner**,
stored in Postgres and laid over the shipped packages for that athlete only; a package
**may bring its own vocabulary** (modalities, movement patterns, equipment) in its folder,
as it already brings its standards; the Dev Lab is refreshed to the engines that run and
says where the foundation stands. The builder itself (the model, its prompt, its screen)
is planned once this is in.

Stays the engine's, by design: slot types, progression and contract models, phase kinds,
levels, intensities, watch templates and icons (compiled into the watches).

Readiness, in order:

- **20.1 The gaps recorded and shown (S).** Done 2026-11-13: twenty open gaps in
  `tools/portability_gaps.json` (a gap now closes as `done` with the day and the test
  that holds it), the Builder readiness tab (`components/devlab/ReadinessPanel.tsx`) —
  the steps with their gaps, then the per-package table that was on Model Interactions.
- **20.2 Callable gates (M).** Done 2026-11-13: `src/package_gate.check_package(folder)`
  → `{ok, problems: [{stage, code, file, message}], warnings, ran, skipped, tracks}`, the
  stages in order and each only when the ones before found nothing — files (a
  philosophy whose id is the folder's), schema (`validate_entities`), ids (the files a
  package needs, collisions, the commons: `portability.problems`, add_package's checks
  moved there), smoke (every track and phase validates and generates on its framework and
  places its tests: `src/package_smoke.py`, check_styles' loop, which now calls it),
  provenance (`audit_program`, check_provenance's, on the smoke run's programs). About a
  second a package. `mcp_server.validate_package` answers from it. A folder outside the
  loader's packages directory is checked as far as its schema and the rest is `skipped`,
  never passed — the overlay (20.3) lifts that. `test_package_gate.py`.
- **20.3 Roots, overlay, quarantine, caches (L).** Done 2026-11-13. The loader reads the
  shipped root and, for the caller in context, an overlay of its own (`loader.overlay`,
  a context variable set for a request or a job and always reset — a reused server thread
  sees nothing of the caller before it, a thread started inside a view inherits none);
  every module reaches a package through `package_dirs` / `package_dir` /
  `package_files`. The overlay only adds: a folder named as a shipped package is set
  aside, a shipped framework, archetype, philosophy or media id keeps the shipped copy,
  and the gate takes `owner_prefix` — every id an athlete's package declares for itself
  carries it (an exercise may instead be one a shipped package declares). An overlay
  package that does not load is set aside whole (`loader.quarantined`); the shipped root
  stays fail-fast. What a module keeps from the packages is kept per view
  (`loader.view_store`, `scoped_cache`; the four most recent overlays) and
  `api.invalidate_package_data()` forgets all of it. An overlay directory is immutable: a
  changed set is a new directory. Without an overlay the loader returns exactly what it
  did (the one-track golden programs unchanged). Nothing names an overlay for a request
  yet — storage does (20.5). `test_package_overlay.py`.
- **20.4 Reference routes per athlete (M).** Done 2026-11-13. `api.static_json` reads the
  bearer token when there is one (`auth.optional_user_id`, never an error) and asks the
  store for that athlete's overlay. None — nobody signed in, no package — is the shared
  answer, from the build, exactly as before. With one, the route is built in their view
  (one build at a time, as the shared ones) and kept in `_USER_STATIC`: at most 96
  answers and 12 MB, least recently used first out, keyed by the overlay directory, whose
  name is the athlete's packages' revisions — an install or a removal is a new key, so
  nothing is cleared and the build is never abandoned. Sent `Cache-Control: private,
  no-cache` and `Vary: Authorization`; a route their packages do not change keeps the
  shared bytes. The store reads on the thread's read connection (a new one per athlete a
  minute would have used up the pooler). `test_static_cache.py`.
- **20.5 Storage and install (M).** Done 2026-11-13 (migration 013 **not yet run on
  production** — `scripts/backup_prod.sh` first; until then `src/package_store.py` makes
  the table lazily, row security on and no policy). `user_packages`: one row per athlete
  and package, a capped file map of YAML text (200 files, 512 KB, only the paths a
  package holds; 20 packages an athlete). The store lays an athlete's set out as folders
  under `TRAINING_USER_PACKAGES_DIR` (the temp directory without it) in a directory named
  from every (package, revision) — built beside the old one and renamed in, the same from
  any process — and `require_auth` names it as the request's overlay (`auth._as_user`:
  asked only when a loader runs, at most one query a minute per athlete and process,
  always reset; the Garmin worker names it for its own thread). `POST /api/packages`
  `{files}` runs every gate with the owner's prefix (`u<8 hex>_`) and the athlete's other
  packages beside it, stores it when it passes and answers 422 with the gate's problems
  when not (`dry_run` checks only; one at a time, 429 `busy`); `GET /api/packages` (with
  the prefix and the limits) and `/<id>` (its files); `DELETE` removes — the row is kept
  and marked — and answers 409 `in_use` while the athlete's program is built from it.
  All behind the authoring gate until the builder ships. Account deletion empties the
  table like every public table with a `user_id`. Found on the way: the validator's
  cross-file checks raised on a sibling file that does not parse; they report now.
  `test_private_packages.py`.
- **20.6 Vocabulary: movement patterns and modalities (M).** Done 2026-11-13. A package's
  optional `vocabulary.yaml` (`docs/schemas/vocabulary.schema.json`,
  `loader.load_vocabulary`, kept per view): `modalities` — each a modality (recovery
  cost, session position, progression model, `display`) with the analytics `family` it
  rolls up into — and `movement_patterns` — each with the body `regions` it loads and the
  injury flags that rule it out (`excluded_by`, required: `[]` is an answer). The loader
  adds the modalities after the commons' (tagged `_package`), regional recovery reads the
  patterns, `families.family_of` the family, and a pattern joins its flags' excluded
  patterns. Known to a package = the commons ∪ its own ∪ what it borrows from
  (`portability._known_for`; movement patterns are now checked like modalities); an id
  the commons define is refused by the validator and collides in the report; an
  athlete's own must carry the owner's prefix. A modality's `display` is required
  (`modality.schema.json`), so `POST /api/modalities` cannot write one the clients'
  generator dies on. The web draws a modality no build knows from `GET /api/modalities`
  (`lib/modalityColors.registerModalities`; its tint must be a colour family the commons
  use, and an unknown id answers a neutral style instead of `undefined` — 26 lookups
  would have thrown). The phone keeps its neutral fallback (gap `client_vocab_compiled`).
  Three schema texts no longer invite an undeclared modality or pattern.
  `test_package_vocabulary.py`.
- **20.7 Vocabulary: equipment (M).** Server and web done 2026-11-13; **the phone is
  left**. `vocabulary.yaml` `equipment` (id, label). The four schemas' equipment enums
  stay generated from the commons; the validator widens them, for a package's files, by
  what that package and the ones it borrows from add (`_with_package_equipment`).
  `equipment.items()` and `GET /api/equipment` list them after the commons' with their
  `package`; Explore's equipment vocabulary and the gate's "everything" athlete include
  them; an id or alias the commons list is refused. Web: the pickers (builder, Explore ▸
  Equipment) and Profile ▸ Equipment file them under "From your packages"
  (`lib/useEquipmentVocabulary.ts`), `equipmentLabel` says the package's word, and the
  equipment request goes through the API client so it is the athlete's. Left (gap
  `client_vocab_compiled`): the phone and the watches read only their generated tables —
  a package modality draws neutral there, and the phone's picker cannot offer a package
  implement — until the Apple targets read `/api/modalities` and `/api/equipment`.
- **20.8 One package spec; a package from nothing (M).** Done 2026-11-13.
  `docs/schemas/PACKAGE_SPEC.md` — what a package is, the files, how a week is built
  (which shape to start with), what goes in each file, every valid value, the gate, an
  athlete's own package, common mistakes, a worked example — in the one part of `docs/`
  the image carries. Its lists (files, values, gate stages, limits) and its example are
  written by `tools/gen_package_spec.py` from the commons, the schemas, `portability.FILES`,
  the gate and the store; `--check` is a push gate. Served by `GET /api/dev/package-spec`
  (whole and by section, with the asker's prefix and the limits) and the MCP server's
  `get_package_spec`. The MCP skeleton's comments print their value lists from the schemas
  when asked (the typed copy lacked `as_written`); `list_valid_values` answers the sets
  the checks use. `test_packages/scratch_minimal` is the example: written from nothing,
  its own exercises, modality, movement pattern and implement. It goes through
  `test_package_gate.py`, the drop-in test's end-to-end checks, and an install for one
  athlete in a running process (`test_private_packages.py`). `test_package_spec.py`.

The Dev Lab, independent of 20.2–20.8:

- **20.9 The trace says what each engine decided (M).** Done 2026-11-13
  (`generate?trace=1`). Every week says its `engine` (`scheduler`, `week_templates`,
  `training_contract`, `composition`) and its `tests` (placed, skipped with why). A
  contract's week: `scheduler.contract_week` — each module's minutes, period week, step,
  model and deload, the placement chosen and the next best with their scores (days stacked
  or shared with another track, same-modality days back to back, regions loaded close, the
  spread), optional work left short, the test — and each session's `module_steps` (step,
  variant, light day, rounds, lifts). A template's week: `scheduler.template` — the days
  kept and dropped, and per day every pool asked, where its rotation stood, what was
  passed over (done in the last week, or does not fit as written) and what was taken. A
  templated session's reason is `week_template` with its `category` (the category used to
  stand as the reason); a test session carries `test` (what it measures, what it stands in
  for). A composition: each track's own decisions (`lane_weeks`) and the kept days. The
  program is the same with or without the trace (`test_devlab_trace.py` holds it, with a
  composition scenario). Left: why a passed-over workout does not fit (level, equipment,
  injury or minutes).
- **20.10 Pipeline Trace per engine (M).** Done 2026-11-13. The Schedule step's card and
  the pipeline flow draw what built the week from one module (`components/devlab/
  EngineWeek.tsx`, `engine.ts`): a contract's modules (minutes, step, model, deload), its
  placement and why it beat the next best; a template's days kept and dropped, each
  pool's rotation, what was passed over; a composition's tracks, each with its own. The
  scheduler's allocation shows only where the scheduler ran. The form takes a second
  track (a composition), lists the vocabulary's equipment (it typed thirty ids) and can
  be linked to (`/dev?philosophy=…&track=…&second=…&days=…&equipment=all&step=schedule&
  run=1`). A session says its test, its modules' steps, its track, what it stands in
  for and its `preferred` score; days are in the week's order (they were alphabetical);
  the Output step lists compromises, the coverage counts and what the constraints held
  back. Step texts no longer say validation always runs first or that the scheduler
  places blends. Left: a contract track's `options` are not asked in the form.
- **20.11 Model Interactions from data (M).** Done 2026-11-13. `tools/model_map.json`:
  the parts and eleven interactions — a track and its phases, a contract's week, a
  template's week, the scheduler's allocation and its archetype score, slots and
  exercises, loads, compositions, tests, the athlete's constraints, which packages a
  caller sees and what a package may add — each with what it reads from either side, what
  the engine decides, the constants in code, a judgement of how much is code, and
  `anchors` (`path::text`) that `test_model_map.py` holds to the code. The five edges the
  component carried moved there whole; the contract, template, composition, tests,
  constraints and package-view ones are new. `GET /api/dev/model-map`
  (`src/model_map.py`) adds which engine each track the asker sees runs on. The panel
  reads the map one engine at a time (the last program's, else the busiest: twelve tracks
  on contracts, ten on templates, none on the scheduler) and its authoring table from the
  same file, now with the whole-package route. The dead `archetype_trace.selected` read
  is gone.
- **20.12 The Impact tab (S).** Done 2026-11-13 (item 9, step 6). Dev Lab ▸ Impact
  (`components/devlab/ImpactPanel.tsx`) sends the Pipeline Trace form's request to `POST
  /api/dev/constraint-impact` and shows: sessions changed (and how many directly), per
  constraint what lifting it means with its sessions, slots and knock-on, the equipment
  that would restore the most, every change with its causes and reasons — filtered by
  cause — and, for a refused request, what alone would let it generate. Two real answers
  are recorded for its test (`test_constraint_impact.py --write`).

What is left of item 20 after these twelve steps: the phone and the watches reading a
package's modalities and equipment from the API (gap `client_vocab_compiled`); migration
013 on production; and the builder itself.

---

### 21. LLM package builder — P1 · L

An athlete describes a training method in words and gets a method they can build a
program from. Item 20 is what it stands on: storage, one gate, the private overlay, a
package's own vocabulary, the spec. Decided with the athlete on 2026-11-13:

- **Who**: accounts with the Supabase `dev` role first, read from the verified token on
  the server, with a daily build limit; opening it to everyone is `PACKAGE_BUILDER=all`.
- **How**: describe (with days, session length, level, equipment) → a background build →
  the result; then revise with a note, which builds a new revision of the same method.
- **From what**: the athlete's words, pasted text, and web search to ground a named method.
  A method named after a published program is the athlete's version of it, never the
  author's.
- **Where**: inside the program builder's first step on both clients — a "Your methods"
  group and a "Create your own" card. No new Profile or Explore section.
- The athlete reads *method*; the code keeps *package* and *philosophy*.

What the model may write in the first version: the modality scheduler and week templates.
Training contracts are refused. Not planned: push notifications. Sharing a method is item 25.

- **21.1 Who may use it (S).** Done 2026-11-13. `require_auth` keeps the verified claims
  (`g.claims`) and `auth.has_role('dev')` reads `app_metadata.roles` — the claim the web
  reads to show the Dev Lab, now read on the server too. `PACKAGE_BUILDER` = `off | dev |
  all` (default `dev`; local dev is allowed unless off): `api.require_builder` gates the
  `/api/packages` routes (they were behind the developer authoring gate) and `DELETE
  /api/methods/<id>`. `GET /api/methods` always answers 200 — `available`, a `reason`
  (`not_enabled` for the account, `no_model_key` on the server), the athlete's methods
  (name, revision, status, `inUse`) and the limits (`PACKAGE_BUILDER_DAILY_LIMIT`, five a
  day; twenty kept) — so a client shows nothing, or the methods without the way to make
  another. `test_builder_access.py`.
- **21.2 The build as a durable job (M).** Done 2026-11-13 (migration 014 **not yet run
  on production**; `src/build_store.py` makes the table on the first build, row security
  on and no policy — a read never makes it). `package_builds`: a row per build with its
  request, the draft files, the transcript, the progress the clients poll, a result or an
  error, usage, attempts and a heartbeat. `src/build_worker.py`: one thread per process
  claims the oldest (`FOR UPDATE SKIP LOCKED`), gives the builder a `Session` (save,
  check, stop if cancelled), installs what it returns and writes the result; a running
  row with no heartbeat for three minutes is claimed again, twice, then failed as
  `interrupted`; the worker is kicked when a build is queued and on a process's first
  request when one was left open, so a deploy mid-build resumes from the last saved turn
  (Garmin's queue, which it is modelled on, does neither). It holds the process's one
  heavy slot (`src/heavy.py`, shared with `api._heavy_run`) only around each gate check —
  previews keep answering — and `package_store.install(checked=)` takes the passing check
  it was just given instead of running the gates twice. Routes, all behind the builder's
  gate: `POST /api/methods/builds` (`{description, answers, pastedText?, webSearch?}` or
  `{revise: {packageId, note}}`, whose draft starts from the installed files; 202; 422;
  409 `build_running` / `too_many_methods`; 429 `daily_limit`; 503 without a model key),
  `GET …/<id>` (never the draft or the transcript), `POST …/<id>/cancel` (at once when
  waiting, at the next turn when running). `GET /api/methods` lists the builds and what
  is left of the day. The builder itself is `build_worker.BUILDER` — the model loop
  (21.3); the tests script one. `test_package_builds.py`.
- **21.3 The model loop (L).** Done 2026-11-13 (**the real-model eval not yet run** — it
  costs money and waits for a go-ahead; the effort and budgets below are first guesses
  until it has). `src/package_builder.py` is the worker's builder: Claude Opus 5.5 through
  the Anthropic SDK (`anthropic` in requirements; imported with the first build, never at
  startup — it adds some 40 MB to the worker), a loop of our own because every completed
  turn is saved to the build's row and a restart resumes from it. The system prompt is the
  instructions, `PACKAGE_SPEC.md` and the four core schemas — the same bytes for every
  build, cached; the athlete's words, answers and id prefix are the first message. Tools:
  `write_file` (YAML that does not parse is refused at once), `read_file`, `delete_file`,
  `list_files`, `get_schema`, `check_package`, `finish`, `decline`; Anthropic's web search
  and fetch only when the request allows them. `check_package` is the real gate
  (`package_store.check`) and, when it passes, the whole program of each track generated
  **as the athlete who asked** (their days, minutes, level, equipment — `for_this_athlete`:
  `program`, every week in lines with each slot's prescription, and `check_these`, what the
  engine did that authors rarely mean; the gate's own run is one week per phase with every
  implement). A package the builder writes is held to more than the gate asks:
  the gate now reports a session no archetype serves, one replaced by another modality
  and a slot no exercise fills as **warnings** (`package_gate._coverage_warnings`; no
  shipped package has one), and the builder treats them as problems — `exercises: []`
  passed every gate before. Budgets, enforced by the loop: 40 turns, 10 checks, 200 000
  output tokens, 25 minutes; `PACKAGE_BUILDER_EFFORT` (default `high`) and
  `PACKAGE_BUILDER_MODEL` override. A refusal, a turn cut off at the output limit (never
  run, never kept), a paused web search (sent back as it came), a turn of words alone
  (a reminder, three times a failure) and a model that cannot be reached each end or
  continue the build in plain words. Training contracts are refused; a revision keeps its
  package id. `test_package_builder.py` scripts the model (`package_builder.MODEL_TURN`,
  the one place a request leaves the process); `tools/eval_package_builder.py --run`
  runs eight real descriptions against the real model and reports outcome, turns, checks,
  tokens and cost.
- **21.4 Web: the builder in the program builder (M).** Done 2026-11-13. **The priorities
  bug first**: the builder seeded `priority_overrides` from the modality list compiled
  into the build and the server replaces the goal's priorities with an override, so a
  method made of its own modalities was sent as all zeros and generated nothing. The
  vector now covers every modality the source's framework schedules
  (`lib/philosophyPriorities`), and no override is sent that only repeats the source
  (`buildPostBody`, `samePriorities`). Then the screens: in the first step's philosophy
  list a **Your methods** group (`components/methods/YourMethods.tsx`) — each method
  picked like a philosophy, with Revise and Delete (refused in words while the program
  runs on it), the build that is running, and a "Describe your own method" card; absent
  for an account the builder is not on for. `/program/new/method`
  (`pages/MethodBuilder.tsx`, `DescribeMethod`): the athlete's words, days, session
  length and level (from the builder and the profile), the profile's equipment, pasted
  notes, a web-search switch; `?revise=<id>` asks for the change instead.
  `/program/new/method/<build>` (`MethodBuildProgress`) asks the build again every two
  seconds — leaving does not stop it — then shows the method with Build a program, Read
  the method and Revise, or why it was not built with what the checks still found. A
  finished build and a delete have every list of packages read again
  (`refreshAfterMethodChange`). The words are `lib/methodBuild.ts`; the mock answers
  (`mocks/fixtures/methods.json`) are recorded by `test_package_builder.py --write`,
  which fails when the routes' shape parts from them.
- **21.5 Phone: a package's vocabulary (M).** Done 2026-11-14. The phone reads
  `/api/modalities` and `/api/equipment` on every load (`AppState.loadVocabulary`,
  `ServedVocabulary.swift`) for what the compiled tables lack: a package's modality is
  kept in the app group (`ClientVocab.remember`, generated into all four targets) and
  every reader — the phone, its widgets, the watch and its complication — looks a modality
  up through `ClientVocab.modality(_:)`, compiled first, then served, then neutral. A
  package's implements are a "From your methods" group in Profile ▸ Equipment and the
  builder's and the preview's pickers. `today-session` gives a session of a package
  modality `modalityDisplay` (label, short, colour, icon), which the phone relays with
  the day and the Apple Watch remembers; the Garmin draws an unknown modality in its
  neutral colour with the session's name (docs/watch.md). The philosophies are read
  again on every load, so a method built elsewhere appears. `ServedVocabularyTests`,
  `test_package_vocabulary.py`.
- **21.6 Phone: the builder (M).** Done 2026-11-14 (1.43.0 — 1.42.0 had shipped). The
  program builder's first step leads with **Your methods** when the account may build or
  has methods: the build in progress, each method as a card with its "…" (About, Revise,
  Delete, asked before), and **Create your own**. Describe (`MethodDescribeView`: the
  words, days, session length and level from the builder, the equipment said, pasted notes,
  the web switch) and the build (`MethodBuildView`: the four steps, asked again every two
  seconds while the screen is in front; free to leave, offered again on the first step;
  then the method with its tracks and **Build a program with it**, or why there is none)
  are pushed inside the builder. A finished build reads the methods, the methodologies
  and the vocabulary again (`AppState.methodsChanged`). The words are `MethodBuildWords`,
  the web's `lib/methodBuild.ts` in Swift; `MethodBuilderTests` decodes the answers the
  server's test records for the web. `AppLongTextField` is the one multi-line field (the
  session's notes and the workout's now use it). Debug builds open any of the screens with
  `SIMCTL_CHILD_TC_METHOD_BUILDER=describe | revise:<method id> | build:<build id>`.
  No notification when a build ends: the phone has no push.
- **21.7 Dev Lab: the builds (S).** Done 2026-11-14. Dev Lab ▸ **Builds**
  (`components/devlab/BuildsPanel.tsx`, `?tab=builds&build=<id>`): the account's own last
  builds with what each spent and their totals, and one build in full — the request, what
  it spent against `package_builder.LIMITS`, the problems counted by kind, each check with
  its problems and **the program the model was shown**, each turn's calls, answers and own
  tokens (`usage.per_turn`, recorded by the loop from now on), replies thrown away at the
  output limit, and the draft's files. `GET /api/dev/builds` and `/api/dev/builds/<id>`
  (`src/build_report.py`, pure over a row; the builder's gate; the list never reads a
  transcript — `build_store.history`). Own builds only: a transcript holds what its athlete
  wrote and pasted, so an owner's view across accounts is a later decision. The cost is
  tokens at `package_builder.PRICE` (the builder model's list price, which the eval uses
  too); web searches are billed apart. `test_package_builder.py` records
  `mocks/fixtures/builds.json` (`--write`).
- **21.8 Production (S).** For the owner, each with a go-ahead: the real-model eval
  (21.3); `scripts/backup_prod.sh`, migrations 013 and 014; **the machine to 512 MB**
  (`fly scale memory 512`, and `fly.toml`) — measured in the image at 0.25 CPU the worker
  stands at 66 MB, 104 MB once the SDK is loaded and 126 MB after a build, and it was
  killed at 140 MB on 2026-10-27; `fly secrets set ANTHROPIC_API_KEY`; the `dev` role on
  the accounts that try it.
- **21.9 What the simulated eval found (M).** 2026-11-14: the eight eval cases run by
  stand-in models that saw only the system prompt, the request and the builder's tools
  (the real tool code and gates; no API call, so no tokens or cost measured). All eight
  ended as expected, seven on one or two checks — and three of the built methods
  prescribed what the athlete had not asked for, which no check could see. Fixed with it:
  `weekly_increment_kg: 0` was read as missing (one 16 kg kettlebell was prescribed 15,
  22.5, 30 kg; now a load that stays put, shown as written); a `cadence_options` key
  written `"4"` passed the schema and was ignored; the check showed one week of counts
  (now the program); the spec says what the engine does with the files (section 3) and
  lists the colour families; the instructions cover revisions and what a package cannot
  express. **Open, each an engine change of its own:** a computed load starts again at
  every phase (week-in-phase) — carry it across phases; nothing pins a session to a
  weekday on the scheduler; no load is computed as a percentage of a max (5/3/1 is text),
  nothing goes up only after a session went well outside a training contract, an
  as-many-reps set is not recorded as one, a computed `distance` slot drops its `sets`
  and its load (6 × 800 m, a carry's weight), the equipment list has no bench, and
  `MINIMAL_DAYS` warns of dropped modalities on a week template that fits its days. The real-model eval (21.8) still decides the
  effort and the budgets.
- **21.10 Changing a method you have (M).** What an athlete can change in a generated
  method, and where. *Done 2026-11-23:* **words** — the method's name and summary, a
  track's and a phase's name and description, a session's name and notes, a movement's
  note — through `PATCH /api/methods/<id>` (`src/method_edits.py`,
  `package_store.edit_text`): no model, no build, the next revision of the same method;
  the program built from it takes the new names, earlier blocks keep theirs. Rename is on
  the method card in both builders; every word is editable on the method's Explore page
  (web). *Open:* **numbers** — a slot's rounds, reps, rest and minutes, its movement, a
  phase's weeks — through the same route and the full gate, with the running program
  offered a rebuild; the phone's own page for a method. **Structure** (a new session, a
  track, the progression) stays with a revise build. **Never:** the id, another
  athlete's method. (Sharing was a "never" here until 2026-11-25; it is item 25.)
- **21.11 A method on every client, without an update (S).** *Done 2026-11-24.* No client
  downloads a package; each reads the server's answers in the athlete's view. What was
  missing at the edges: the exercise media route named no overlay (a method's own media
  answered `{}`); the phone read philosophies, the glance, the exercise catalog and the
  injury flags once a launch (`AppState.refreshCatalogs`, on every full load now); the
  Garmin never read `modalityDisplay` (grey) and both watches recorded a method's aerobic
  modality as strength (`family` on the display); `tomorrow` carried no display; the web
  left standards and injury flags stale after a change and drew every own modality with
  the dumbbell; the gate read a `watch.yaml` against the schema alone
  (`watch_spec.spec_problems`). *Open:* a modality's SF Symbol names are not checked (a
  misspelt one draws nothing on the phone); deleting a method leaves earlier blocks built
  from it without their derived icons; the builder writes no `watch.yaml`, so a method's
  screens are the slot-type defaults.

---
- **21.12 What the builder is told against what is built (S).** *The five
  contradictions corrected 2026-12-13 (`fix/builder-instructions-true`); the spec's list is open.*
  The model reads `package_builder.INSTRUCTIONS`, `PACKAGE_SPEC.md` and four schemas, and
  they parted in five places:
  1. The instructions list "a load that goes up only after a session went well" and reps
     "that grow week by week at one load" as what a package cannot express. Both are built
     and in the spec's section 3: a slot's `start_kg` and `progress` (`add_reps` to
     `top_reps`, then `add_kg`), and `progress.earned: true` (roadmap 24.1, 24.5;
     `api._replan_earned` runs for any stored program with an earned slot). Still true of
     that list: a percentage of a max, sets that grow (no step adds a set), a weekday on the
     scheduler.
  2. The spec says an athlete's package may carry `training_contract.yaml` (section 2's
     table, section 7's paths) and to read its schema before attempting one (section 3);
     the builder refuses the file (`REFUSED_FILES`) and `get_schema` does not offer that
     schema. The instructions say not to write it, so the model is told both.
  3. "You cannot see the shipped ids" — `list_demos` answers shipped exercise ids, and the
     spec's section 7 lets a package re-declare one.
  4. "The whole program of each track" — the probe shows 16 weeks, two tracks and 14,000
     characters (`PROBE`); the answer says what it cut, the instructions do not.
  5. `fidelity.yaml` may be written, and `get_schema` has no `fidelity` (item 31.6 needs it).

  In the engine and the schemas but not in the spec's prose, so the model meets them only
  as a schema property: `media_from` (the instructions name it), `fixed_days` (without it a
  templated week drops and moves days, which section 3 does not say), `switch_at_sec`,
  `rest_until_hr_pct`, `bells`, `authored_level` / `level_scaling`, `scaling_down`,
  `min_level`, a framework's `schedule_fit`. Decide for each: into the spec, or out of the
  builder's reach on purpose.

  Drift in the repository's own notes, corrected with it: CLAUDE.md said eight tools (nine
  since `list_demos`) and 40 MB for the SDK where the module says 70; the module's docstring
  said a check generates "a week" (the program since 21.9).

  Read and found in agreement: every field the instructions and the spec name is a schema
  property; the computed-load models, the 2.5 kg rounding, the 10 % and 8 % ramps, the
  500 m carry line and mobility's tier are the code's; the gate's stages, the builder's
  promotion of `smoke` warnings and the screen warnings' stage; the check answer's keys.
  Not read: whether a set of as many reps as possible is recorded outside a test slot, and
  which of two texts that disagree the model follows (the eval's question).

  **Done.** 1–5 in the instructions and the `check_package` description (the spec's own
  contract rows stay: it is also read by whoever writes a shipped package, and the
  instructions now say they are not the builder's); `fidelity` through `get_schema`;
  `test_package_builder.test_told_true` holds them — every writable file's schema offered, a
  refused file's not, the "cannot express" list against the slot's `progress` keys, the
  check's limits against `PROBE`, every tool named a tool.

  **To do.** Decide the list above, field by field (through `tools/gen_package_spec.py`: the
  spec is generated). Whether the model writes better for it is the eval's question (21.8).

- **21.13 What the builder must know, asked before it builds (M).** *Planned 2026-12-13;
  the server and both clients are in (steps a–d); the Dev Lab's report and the eval's cases too (e); the real-model run is open.* The form sends four answers (days, minutes, level, equipment:
  `package_builder.answers_of` knows no other key and `api._build_request` drops the rest)
  and the instructions say "where it is silent, make the ordinary choices a careful coach
  would". The goal, how loads move, whether days are fixed, how long it runs, the starting
  weights and the athlete's injuries are guessed, and a wrong guess costs a whole build (one
  of five a day) and a revise. Since 21.12 the builder is told truly what a package can
  express and what it cannot; those are the choices to ask about, because the athlete's
  answer picks between engine shapes the model otherwise picks in silence. A round of at
  most four questions, each two to four options and a line of free text, between Describe
  and the build, as a plan is clarified before it is written.

  **The list is data**: `data/commons/builder_questions.yaml`, an entry an item — `id`, what
  it decides in the package, where it may already be known, the question, the options with a
  line each on what follows, and `assumed` (what the builder does when it is not answered).

  | id | Decides | Known already from | Options, in sketch |
  |---|---|---|---|
  | `goal` | modality priorities, the lead measure | the description | strength · size · conditioning · a skill or an event |
  | `week_shape` | scheduler or week templates | the description | named workouts on fixed days · so many sessions of each kind |
  | `progression` | a slot's `progress`, `progress.earned`, or RPE loads | the description | add every week · add only after a session made · by feel · as the source writes it |
  | `start_loads` | `start_kg` on the main lifts | never | my working weights (typed) · found in week one · conservative |
  | `length` | phases, weeks, `repeatable`, a test week | the description | repeats until changed · a block of so many weeks · toward a date |
  | `easier_weeks` | `deload_protocol` | the description | every fourth week · every sixth · none planned · as the source says |
  | `limits` | movements left out, substitutes written | the profile's injuries, which no build is sent today | the profile's, confirmed · none · other |
  | `source` | web search, how literal | the description, the web switch | as published · my version of it |
  | `not_built` | the nearest form of what the engine lacks | the pre-pass alone | only when the description needs a percentage of a max, a growing number of sets or a weekday on the scheduler: the two nearest forms, in the athlete's terms |

  Days, minutes, level and equipment stay on the form and are never asked again.

  **Stateless: no paused build, no new status.** `build_store.OPEN`, `claim_next`, the
  partial index and the daily count know two open states; a build that waits for an answer
  would have to pass through all of them and both clients.
  1. `POST /api/methods/questions {description, answers, pastedText?, revise?}` →
     `{questions: [{id, header, question, options: [{id, label, description}], multi,
     assumed}], known: [{id, text}], assumed: [{id, text}]}`; the builder's gate, one in
     flight an athlete, a daily cap of its own, never counted as a build.
  2. `src/build_questions.py`, the pre-pass, as `src/session_composer.py` is built: a
     `MODEL_TURN` hook of its own, Sonnet 5.5, one tool, 90 s, inside the request. It is given
     the list, the description, the form's answers and the profile's injuries
     (`profile_constraints.from_profile`), and may only pick ids from the list, say one is
     `known` in the athlete's own words, and reword an item's options for this method. The
     server holds the reply to the list. With no model, or a reply that fails, the list's own
     words are asked for what the profile and the form cannot answer: a round never blocks a
     build.
  3. The build request carries the round — `clarifications: [{id, choice?, text?}]` and
     `assumed: [id]`, kept by `_build_request` and held to the list —
     `package_builder.first_message` says them as `<decided_by_the_athlete>` and
     `<assumed_not_asked>`, and `athlete_program` takes the profile's injury flags, so the
     program a check shows is the athlete's.
  4. The instructions gain a paragraph: what the athlete decided is not the model's to
     change; each `progression` and `week_shape` answer names the engine form it means (the
     text 21.12 made true); every assumed item is named in `finish`'s summary.
     `test_told_true` grows a check that every form an option names is a schema property.
  5. A screen between Describe and the build on both clients, passed over when there is
     nothing to ask: a card a question, one choice or several, Other as free text, the
     `assumed` line under each, "Build with these" and "Skip, use the defaults". Web
     `components/methods/MethodQuestions.tsx`, the radio fieldset of the track options
     question (`components/builder/ReviewGenerate.tsx`) extracted for both; phone
     `MethodQuestionsView`, `.choiceDimmed` rows and `AppLongTextField`; words in
     `lib/methodBuild.ts` and `MethodBuildWords`, changed together. A revise is asked only
     what its note opens.

  **Steps.** (a) the list, the pre-pass, the route, `test_build_questions.py` (scripted, in
  `checks/python_suites.yaml`) and the clients' fixture; (b) the request, the first message,
  the instructions, injuries in the probe; (c) the web's screen; (d) the phone's
  (design-system §6.60); (e) eval cases with a round and without (paid: the owner's
  go-ahead), and the round beside the request in Dev Lab ▸ Builds (`build_report`).

  **Built (a, b).** As planned, with these choices: the pre-pass shares the builder's flag and
  key and has its own model, effort and daily cap (`BUILD_QUESTIONS_MODEL`, `_EFFORT`,
  `_DAILY_LIMIT`, 20 a day, counted in the process; past it the list asks). An option carries
  `means` (the builder's words) and `forms` (the schema properties it names), and only those
  reach the builder — a reworded label never does. `not_built`'s options are the pre-pass's
  own, so the chosen one comes back as `said`. A clarification is `{id, choices, text?, said?}`.
  The reply is not held to a JSON schema: one unknown id would have thrown away the round.

  **Built (e), all but the run.** Dev Lab ▸ Builds shows a build's round beside its request
  (`build_questions.for_report` → `request.round`: what was decided by its label and the
  athlete's line, what was assumed). `tools/eval_package_builder.py` has two cases with a
  round — `plain_asked`, the first case's request with earned steps and typed weights, and
  `earned_asked`, a pass-or-repeat method told to earn its steps on fixed days — each with
  what to read the built package for; and `--questions`, which calls only the pre-pass on
  every case and prints each round (cents: one Sonnet call a case), marking where it did not
  ask or see what the case names. **Open, for the owner:** the run itself — `--questions`
  first, then `--run --cases plain,plain_asked,earned_asked` — and reading both.

  **Built (c, d).** The web's `MethodQuestions` inside the describe page and the phone's
  `MethodQuestionsView` pushed on the describe screen, both skipped when nothing is asked and
  both starting the build without a round when the questions cannot be had. The track options'
  fieldset became `components/shared/OptionList.tsx`. Seen on the phone in the simulator against
  the list's own questions; the web's screen is held by component tests and was not driven in a
  browser. Neither was seen with a real pre-pass's questions (step e).

  **For the owner.** Whether the pre-pass keeps the builder's key and flag or gets its own;
  whether typed working weights are kept on the profile for the next method. Later: the
  builder asking in the middle of a build.


### 22. Pre-workout briefing — P2 · M

Before a session the athlete saw the prescription and one "Last time" line per exercise,
matched by exercise id alone. On a method whose sessions recur with a step each time —
Wildman's swing climbs two reps a clean session through 32 steps — nothing showed the run,
where today stands in it, or what today assumes.

- **22.1 The server and the first package — done.** `data/packages/<id>/briefing.yaml`
  (optional, `docs/schemas/briefing.schema.json`): entries, first match wins, each saying
  what an earlier occurrence is (`same_as`: module, archetype, exercise), which numbers lead,
  how much history, whether the cycle position is said and which suggestions apply. The
  default entries follow a package's own (`src/briefing_spec.py`), so every package has a
  briefing. `src/briefing.py` builds the document, pure; `GET /api/sessions/briefing?key=`
  gathers this program's sessions and logs and earlier programs' logged sessions through the
  version each was written against. Wildman declares its density cycle. `test_briefing.py`.
- **22.2 The phone — done.** One `SessionBriefingView` (`SessionBriefView` since 22.6; design-system §6.61) in the player's
  "Before the start" and in the session detail of an undone session: today's numbers, the
  suggestion, the earlier occurrences with their status and a small bar series of the item's metric, the standard to beat, a banner for a session to confirm first.
- **22.3 The web — done.** The same block in `SessionPanel`, between the header and the exercises.
- **22.4 Other packages — done.** Every track's briefing read beside its program
  (`tools/print_briefings.py`). No package needed its own file; the defaults did: a contract
  session with nothing to earn is read as written, exercise by exercise, and asks for no
  confirmation (`default_as_written`); only a workout with one result has a number to
  beat; a made lift says its next weight before the program is rebuilt; reps written in
  words keep them.
- **22.5 One row and one strip — done.** The block was a card an item with today's numbers,
  a sentence, a progress bar, a chart and five dated lines an exercise: too many numbers, and
  still not every session. Each exercise now carries `run` — every earlier time with one
  `value` in its own `metric` (what moves first: weight, then reps, a count of sets last) —
  and both clients draw one row an exercise: name, today, a strip with a mark for every time
  (height the number, colour how it went), the suggestion. The dated lines, the chart, the
  standard and the session to confirm are the row's sheet.
- **22.6 The session in cards — the phone done (1.54), the web open.** The server adds
  `parts` (the session's blocks joined to the items), `change` per exercise (up, same, down,
  a new stage, new — against the last time), and on the session when it was last done, how
  hard, and the directions counted. The phone pages one card a part, opened on the main
  work, with a change chip beside each strip (design-system §6.61). **Open:** the web's
  session panel still draws 22.5's rows; logged reps, sets and a set's time still do not
  reach an occurrence's `values` (only weight, rounds, RPE, hold, distance and a for-time
  clock do), so a missed rep does not show in the strip; heart rate is the session log's
  own `avgHR` only, never a matched workout's; the bar of parts is not tappable.
- **Later.** A wrist summary (a `today-session` key and both watches, per `docs/watch.md`);
  a missed session said as such (today it is left out of the history).

---

### 23. Levels: every package from novice to elite — P1 · L

**Why.** Before 2026-11-07 a level chose a track, archetypes and unlocked exercises, but
changed almost no number: templated packages prescribe `as_written`, contracts never
called `calculate_load`, and the per-level `starting_load_kg` tables (four packages) were
mostly unread. Four packages refused novices outright.

**Done (2026-11-07, `feat/level-framework`).** The framework (docs/logic/levels.md): a
track's `authored_level`, the commons' per-level shares, a track's own `level_scaling`,
`load_kg` on fixed loads, `scaling_eligible` archetypes, `scaling_down` substitution,
`min_level`, the computed suitability table on Explore, `elite_standards`, the fidelity
check that a scaled level is recorded. CrossFit converted: Rx for the elite, the Level 1
guide's half for a newcomer (R15), the commons' shares between (I7), scaled movements (I8).

**Next, one package a change** (the recipe in docs/logic/levels.md):

1. ~~**Gym Jones**~~ — done 2026-11-07 (`feat/levels-gym-jones`): Operator Fitness written
   for the elite, the commons' shares for advanced and intermediate (I7); Soldier of Steel,
   with its own beginners' lines, is the novice's and never scaled. Its elite standard is
   the 2 km row Operator Fitness rows.
2. ~~**Horsemen**~~ — done 2026-11-08 (`feat/levels-horsemen`): every workout written for the
   elite operator, the commons' shares below, novices taken in (I3) with the full Olympic
   lifts, the rope and the handstand push-up kept for intermediates and up and scaled below;
   % of today's max and ×BW as written; the PT test a protocol for intermediates and up.
   Elite standards: the source's four-month goals (R8).
3. ~~**Uphill**~~ — done 2026-11-08 (`feat/levels-uphill`): no scaling needed — the source
   writes each level's first-week hours (R6), so the novice is the source's 5 hours untrained
   (210 aerobic minutes) and runs the full program (I12; Beginner Mountain Fitness is not
   published). Elite standard: the pack-carry vertical pace. `distance_multiplier` stays:
   only the modality scheduler reads it, and no shipped package runs on it.
4. ~~**Marcus Filly, BJJ**~~ — done 2026-11-08 (`feat/levels-contracts`): the contract hook,
   `training_contract.with_level`, in the module chain generation and `verify` share. Filly's
   3x samples are the elite's, novices taken in (I6); BJJ's strength and competition
   conditioning the elite's, a class a class at every level (I9). Elite standards: the back
   squat (Filly), the bench and max pull-ups (BJJ), the app's choice (the sources name none).
5. ~~**Wildman**~~ — done 2026-11-08 (`feat/levels-rest`): nothing scaled. A level is the
   bell the athlete chooses and the cycle they earn (R9), the modules' levels as written;
   advanced and elite differ from intermediate by those, never by an inferred weight.
6. ~~**Kelly Starrett, ATG**~~ — done: their levels are the source's own (ATG's programs by
   level, Built to Move for all); neither names an elite standard and each says why
   (`no_elite_standard`).
7. ~~**Starting Strength, Ido**~~ — done: the source's own versions; elite standards the five
   lifts and the free handstand. An exercise named only in a version written for higher
   levels now suits from that level (Ido's advanced routines), and the commons' level
   concepts cascade upward (an advanced athlete had lost the ring dip). Horsemen's two
   kettlebell carries required an id that does not exist and were elite-only; fixed.

**Open.** Starting Strength refuses advanced and elite lifters (Practical Programming's
advanced programs are not read). Built to Move's bands would make its tests standards. A
contract's EMOM and timed-cycle progressions are never scaled (Wildman needs none). A
scaled benchmark measures nothing, so a non-elite CrossFit athlete's Progress
has no tested standard; a "scaled" result kind on the standards would let it count. The
benchmarks' own published beginner versions should replace the computed scale where
crossfit.com prints them. `starting_load_kg` has no elite × share fallback yet.

### 24. Manual builder: sessions and tracks composed by hand — P1 · L

An athlete builds a session from existing exercises — sets × reps, supersets, rounds,
AMRAPs, EMOMs, pieces for time, intervals, timed and zone work, distances, holds — puts it
on a day, logs it and sees its numbers move; then lays sessions out as a track. Everything
the app runs for a shipped package is available by hand. In the Dev Lab while it is tested.

Decided with the owner (2026-11-24): a saved session is an archetype of a private package
of the athlete's, "My sessions", stored through the gates like a method; progression is
written (a start and a rule per movement, following the calendar), earned progression comes
with the program builder; per-set weights are later; existing exercises only.

- **24.1 A slot's own weight and steps — done.** `start_kg` and `progress` on a slot, read
  under `as_written` by `progression.written_progress` (docs/logic/progression_models.md
  §10); `SLOT_TYPES` generated for the clients. `test_written_progress.py`.
- **24.2 The session library on the server — done.** `src/manual_builder.py`: the block
  wire shape, `to_archetype` / `from_archetype`, `compose` (one package, one "Library"
  track so it generates), `described` (the blocks, minutes, equipment and the first weeks
  in words). Routes `GET/POST /api/manual/sessions`, `PUT/DELETE …/<id>`,
  `POST /api/manual/preview`, behind `require_builder`. An added session is now filled
  with the movements its own package borrows (`_generate_session_inner`) — a hand-built
  session's are all borrowed, and an added session of a borrowing package had its
  borrowed slots empty. `test_manual_builder.py`.
- **24.3 The web's session builder — done.** Dev Lab ▸ Session builder (`/dev?tab=session`,
  `&edit=<id>` opens a saved session): `components/devlab/sessionbuilder/` over
  `lib/sessionBuilder.ts` (the draft's edits, what an exercise becomes when dropped, the
  search's ranking — pure, tested) and `store/sessionBuilderStore.ts` (the draft survives a
  reload). A library that narrows as it is typed; exercises dragged (pointer or keyboard,
  `lib/dndKeyboard`) into a stage or onto a block, or taken from each block's own search
  field; block editors with the fields their kind takes and the weekly steps; the server's
  reading of the draft beside it (`/manual/preview`: the blocks, minutes, equipment, week by
  week); save; Edit · Duplicate · Add to a day · Delete on the saved list. Run end to end on
  a scratch database on 2026-11-24: saved, added to today, logged, read back by
  `/analytics/program` (prescribed "3 × 5 @ 80 kg", done "80×5, 80×5, 80×5"), the briefing
  and `today-session?spec=1`. Dragging itself was not exercised in a browser, only its
  drop rules.
  **Quieter, and from the keyboard (2026-11-26, the owner's feedback):** the library opens
  on demand (Browse exercises); one list of blocks, a block's part its own choice, a part's
  heading only once a block is outside Main work; notes behind "Add a note"; one Add block,
  offered once every block has its exercise; New and Save at the foot, ⌘/Ctrl+Enter saves;
  the focus follows every edit. Walked in Chrome with the keyboard alone: name, first
  exercise, numbers, Add block, Move earlier, the library's arrows and Enter, Escape.
- **24.4 The program builder — done but for earned progression (24.5).** Decided with the
  owner (2026-11-24): two sessions on a day are one session of both; the grid's weekdays
  win over the profile's schedule; earned progression last.
  - *Engine.* Three framework keys no shipped framework says: `fixed_days` (a hand-laid
    week keeps its weekdays: no day dropped or moved), `progression_defaults.written_weeks:
    track` (a slot's steps count the track's weeks, so phase 2 carries on),
    `deload_light` (every day of a deload week is a light day, on which a slot's own weight
    is lifted at `light_share`, 0.8). `test_written_progress.py`, `test_week_template.py`.
  - *Server.* A track — phases of 1–8 template weeks, a day `{sessions, light?}` — is a
    track of the same package on a framework of its own (`manual_builder.read_track`,
    `track_files`, `stored_tracks`, `described_track`); saving a session keeps the tracks;
    the "Library" track exists only while there is none. Routes `/api/manual/tracks`.
    A placed session cannot be deleted (409 `in_track`), nor a track the program runs.
  - *Web.* Dev Lab ▸ Program builder (`/dev?tab=program&track=<id>`):
    `components/devlab/programbuilder/` over `lib/programBuilder.ts` and
    `store/programBuilderStore.ts`. The saved sessions on a shelf, phases as a strip,
    the phase's weeks as a grid (drag, or each day's Add menu; Move to; Light day;
    Duplicate / Clear / Remove week), the server's reading beside it, save, then
    Preview: start date and length → the existing Program ▸ Preview
    (`?back=` returns there; Start no longer resets a half-built 4-step program for a
    draft from elsewhere). A track the active program runs offers "Preview changes from
    today" (the existing tail regenerate). Your methods hides Revise for the composed
    package on the web.
  - *As the session builder (2026-12-03).* The shelf is behind Browse sessions; each day
    leads with a field that finds any session as it is typed (Enter places it), Tab goes
    day to day, the focus follows every edit, ⌘/Ctrl+Enter saves. The grid's Add menu is gone.
  - *Any existing session (2026-11-26).* A day takes any session in view, not only a saved
    one: the shelf's **All sessions** searches every method's by name, method or movement.
    Another package's session is pooled by reference, never copied — its own day category
    (`x_<id>`), its package under `borrows_from` with `kinds: [archetypes, exercises]` (and
    the movements that package borrows in turn), so the program's session is marked
    "via X" and fills as it does at home. `validate_entities` lets a day category name a
    borrowed package's archetype, and a package that borrows sessions may write none of its
    own (`portability.problems`): a program can be built with no saved session at all. An
    own session has **Edit session** on the shelf and in Explore's session browser
    (`/dev?tab=session&edit=<id>`).
  - Run end to end on a scratch database on 2026-11-24: three sessions, a two-phase
    track (4 + 4 weeks, lighter every fourth, one two-session day) saved, generated with
    other preferred days and started — sessions on the laid days, squat 80 → 82.5 → 85 →
    68 (light) → 90 → 92.5 → 95 → 76 (light).
- **24.5 Earned progression — done on the server and the web.** A movement's `progress`
  may say `earned: true` (the session builder's "Earned from the log"): one step for each
  session made, none for a miss, counted by exposure through the program
  (`src/earned_progress.py`, pure). A session is made when every prescribed set is logged
  complete at its reps (`training_contract._lift_outcome`'s reading; the one-tap `made`
  wins); a day gone by unlogged earns nothing; a weight logged other than the one
  prescribed is where the steps carry on from; a light day neither earns nor counts.
  `replan` runs when a program is generated (the forecast; a regenerated tail carries on
  from what the weeks before it earned) and after every session log
  (`api._replan_earned`): the stored weeks' loads are rewritten in place, no version
  minted, and the log route answers `programChanged` so the web reads the program again.
  Run end to end on 2026-11-24: 80 made → 82.5 next; re-logged as missed → 80 again; the
  same log twice changes nothing; the briefing says the true numbers.
  `test_earned_progress.py`. Also fixed here: a lone session under twenty minutes could
  not be saved (the validator wants twenty minutes of room; on master since 24.2).

- **24.6 Workout forms — on the server and the web, the clients' half to come.** Each block
  kind asks only what it needs (2026-12-10): a count is optional in an EMOM and an interval;
  an AMRAP keeps its counts (they make the round) and *Max reps* is a kind of its own — one
  exercise, its minutes, no count (`max_reps`: a timed step on the watches, scored in reps);
  EMOM and intervals are one kind in the editor; alternating sets rest
  between sets; Distance and Hold take a weight; any block may rest after it
  (`rest_after_sec`). *Rounds of blocks* (`repeat`): blocks done for their rounds, one level
  deep — Fight Gone Bad, Murph — written as a `repeat` on each slot inside, carried in the
  load, drawn as a bracket (`container` on the blocks), counted once a round in the volume
  (`src/repeats.rounds_of`) and unrolled into the watches' steps a round at a time
  (`repeats.unroll`, "Round 2 of 3" in the step's line, `restAfterSec`). `test_repeats.py`.
  The clients (same day): both watches and the phone's player run `restAfterSec` and keep a
  result a round (a log key a round, merged into the exercise at upload: a set a round),
  the phone's offline player unrolls the stored program as the server does
  (`data/repeat_unroll_fixture.json`), and both log forms ask a station's reps a round —
  live once iOS and Connect IQ ship. Still to do: a score for a for-time Repeat as a whole;
  reps per set (below), an RPE target, each side, a distance's target time; the round on a
  sets step's screen (only a timed step's line says it).

**Still to do** — left open on purpose when the session builder was planned (2026-11-24),
in the order they are worth doing:

1. *Earned progression on the phone.* The phone logs a session and does not read the
   program again when the answer says `programChanged` (`AppState.flushSessionLogs`), so
   it shows the forecast until the program is next loaded. Both watches read
   `today-session` from the server and are right at once. The builders' week-by-week
   forecast (`described`, `described_track`) still counts an earned slot by the week.
2. *Per-set reps and weights* — pyramids, 5/3/1, back-off sets. One slot has one weight
   today. Needs a per-set scheme on the slot, the stored load, the web's and phone's
   loggers and both watches (docs/watch.md: one contract, in one change). "5-3-1" as reps
   in words is what there is until then.
3. *Out of the Dev Lab.* Sessions are out (2026-12-09): Explore edits a hand-built session
   in a dialog where it is read (`EditSessionDialog`, frontend-design §13.15) and composes a
   new one, the `/manual/sessions` routes take the methods' gate, and a save offers the new
   version to the program's days ahead (`/manual/sessions/<id>/apply`). Tracks are not:
   the builder moves into `/program/new` beside Your methods once
   24.4 is in; the track routes stay behind `require_builder` (the `dev` role) until then. With
   it: the phone's method card must not offer Revise for the composed package (the web's
   no longer does; `composed` on `/api/methods`), and Explore should show it as the
   athlete's sessions rather than a philosophy.
4. *The phone.* Nothing on iOS builds a session. The wire shape is the server's
   (`/api/manual`), so the phone needs screens only; a saved session already runs on the
   phone, the player and both watches once it is on a day. The web's edit dialog is the model: the
   same routes, the save's `program` and `/apply` for the days ahead — and, for a method the
   builder wrote, `/api/methods/<id>/sessions/<archetype id>` with its `losses`.
5. *Creating an exercise.* Existing exercises only (the shipped catalog and the athlete's
   methods'). A small form — name, category, equipment, movement pattern — into the same
   package's `exercises.yaml`, which `compose` writes empty today.
6. *Fields that are words today.* Tempo, each side, a % of 1RM, an RPE target for a slot
   and a rest after a block go in a note. Each is a slot field the engine would have to
   read (`intensity_pct_1rm` and `rpe_target` exist in the schema and nothing computes
   them outside `rpe_autoregulation`). Heart rate is a zone (Z1–Z5), never a bpm or a pace.
7. *Dragging.* Driven in Chrome on 2026-11-24, both builders, pointer and keyboard: a
   session onto a day and between days, an exercise into a gap and onto a block, a block
   by its handle, and the keyboard's pick up · arrows · drop with its announcements. Two
   fixes came of it: a drop lands on the target under the pointer (`lib/dndCollision.ts`;
   dnd-kit's default asks which target the dragged card's box overlaps most), and drop
   targets are measured all through a drag, since the page moves under it. Still open:
   movements inside a block move by their up and down buttons only (`@dnd-kit/sortable`
   was not added), and dragging near the top or bottom edge scrolls the page under the
   pointer.
8. *One exercise twice in a session.* A log is keyed by exercise, so pull-ups in a superset
   and in the AMRAP share one logged row, and analytics reads the same sets for both. The
   fix is the log's, not the builder's (key by slot role, as the briefing's rows do).
9. *Distance repeats and timed sets under a computed model.* "6 × 800 m" keeps its sets
   only because hand-built sessions are as written; nothing to do unless a hand-built
   track ever takes a computed model.
10. *A session swapped or replaced in a hand-built program* is prescribed by the week of
    its phase, not of its track (`/sessions/generate` and `/exercises/substitute` do not
    know `written_weeks`), so its weight can fall back a phase.
11. *Two separate sessions on a day* (morning and evening, logged apart), *fitting the grid
    to the profile's weekly schedule*, and *a shipped package's sessions in a hand-built
    track* (a category may pool only the package's own) — all left out of 24.4 on purpose.
12. *The preview page's `?back=`* is covered only through the builder's test; no test
    mounts the page itself.

### 25. Sharing: methods, programs and sessions by link — P1 · L

An athlete shares a method of theirs, their program or one session as a link. Nothing could
be shared before: no public page (every web route but `/login` was behind sign-in), no
universal links, no share sheet on the phone, and item 21 ruled it out for methods.

Decided with the owner (2026-11-25):

- **The link** is `https://<web host>/s/<token>`: a public web page with an "Open in the
  app" button (`trainingcompanion://share?token=…`). Universal links replace the button
  once the web has a permanent domain (item 11.6).
- **A method** is shown as Explore describes it and can be saved to the receiver's own
  methods. Every id of an athlete's package carries its owner's prefix, so a save renames
  the sharer's prefix to the receiver's (`sharing.rehome`) and installs through every gate.
  A method that borrows from another of the sharer's travels with it.
- **A program** is a **recipe** — methods, tracks, weights, start phase, length, a
  contract's options — never the weeks: the sharer's loads, schedule and earned progress
  are theirs. The receiver saves the methods they lack, then it is generated on their own
  profile and opens in the preview before Start.
- **A session** is a public, unlisted snapshot as planned, with the sharer's loads and no
  name, revocable; its blocks and movements open in place as on Explore.
- **Receiving needs no builder role** (no model is called): saving, renaming and removing
  a held method are refused only where `PACKAGE_BUILDER=off`.

Steps:

- **25.1 The server (M).** *Done 2026-11-25.* `shares` (`migrations/015_shares.sql`,
  `src/share_store.py`: a token, the sharer, a snapshot; 50 live links an athlete),
  `src/sharing.py` (what each kind carries, `rehome`, `program_recipe`, `availability`,
  `save`) and the routes `POST/GET /api/shares`, `DELETE /api/shares/<token>`, the public
  `GET /api/shares/<token>` and `POST /api/shares/<token>/save`; `GET /api/methods` lists
  held methods for an account that may not build. `test_sharing.py`.
- **25.2 The web's public page and a shared session (M).** *Done 2026-11-25.* `/s/:token` outside
  `ProtectedRoute`; the session drawn with `WorkoutBlocks`, an exercise opening in place
  (`ExercisePanel` extracted from `pages/Explore.tsx`); the share button on a session.
- **25.3 Methods and programs on the web (M).** *Done 2026-11-25.* The method's page fed from the link's
  document, Save to your methods; the program's summary, "Methods it needs" and Build it
  for me into the existing preview; share buttons on a method and on Program ▸ Overview;
  Settings ▸ Account ▸ Shared links. `YourMethods` lists held methods where building is
  not enabled.
- **25.4 The phone receives (L).** *Done 2026-11-25.* `share?token=` in `DeepLink`, kept across sign-in; a
  sheet with the three kinds; the phone's first workout-blocks view.
- **25.5 The phone shares (S).** *Done 2026-11-25.* `ShareLink` from a method, the program and a session;
  Settings ▸ Account ▸ Shared links.

Open:

1. *Production:* the table is made lazily on first use (row security on, no policy); run
   `015` after `scripts/backup_prod.sh` for the own-rows policy.
2. *Universal links* wait for the permanent domain (11.6); until then the page's button
   uses the custom scheme, which does nothing on a device without the app.
3. *A link is a snapshot.* A method revised after it was shared is not what the link
   saves; the sharer shares again. Nothing tells a receiver a newer version exists.
4. *A shared method's words are public* to whoever holds the link; revoking is the only
   moderation. No report or takedown path exists.
6. *The phone's session detail still draws a flat list*: `SessionBlocksView` (design-system
   §6.62) exists for it since 25.4.
7. *Not seen on a device:* the phone's Save and Build it for me (behind a tap; their models
   are tested), the share sheet from a session and the program, and Shared links in Settings.
5. *A program regenerated mid-way* is shared from its first week: the recipe is the whole
   program, not where the sharer stands in it.

---

### 26. Session screens: every warm-up, cool-down and clock is a step — P1 · M

**Why.** A method built with the package builder (twenty-two kettlebell workouts) said
"warm up 5 minutes first" as a category's advice and "every minute on the minute for 20
min" as a load's text. The phone's player and both watches draw a step only where a slot
is and run a clock only where a slot's type has one, so the athlete was told and no
screen was: no warm-up step, a for-time screen where an interval clock belonged. Read the
same way, the shipped packages had warm-up slots only their notes called a warm-up, five
work/rest pieces written as minutes, and two `watch.yaml` overrides keyed to roles no
program has.

**Done (2026-11-30, `feat/session-screens`), all by deploy — no app release.**
- `today-session?spec=1`: `stage` on a step off the main work and `stageLabels`; an
  interval's movements folded into its line; a step with no exercise named by its own role.
- `src/week_template.py`: `cool_down_category`, a category's own `warm_up` / `cool_down`.
- `watch.yaml` `roles:`; Wildman's get-up and paced-set screens reach real sessions.
- `src/prose_structure.py`, `src/watch_coverage.py`, `tools/print_watch_steps.py`,
  `test_watch_coverage.py` (baseline `data/watch_coverage_baseline.json`).
- The package gate warns of a warm-up, cool-down or clock written only in words; the
  builder holds its own packages to none, is told how to write them, and may give an
  exercise a shipped demonstration (`media_from`, the `list_demos` tool).
- Packages: Gym Jones' and Ido's warm-ups staged, five Gym Jones intervals on the clock,
  Horsemen's recovery sessions main work.
- Ten session icons, served as paths by `GET /api/icons`; the web draws served ones.

**Open.**
1. **The kettlebell method itself** — the owner runs Revise on it in production (the
   builder now refuses a warm-up or a clock in words), then rebuilds the program from
   tomorrow. A hand-fixed copy generated as intended locally: a warm-up pool a day type,
   the four EMOMs and the 20/10 stations on the interval clock.
2. **One iOS and one Connect IQ release** (docs/watch.md, the rows marked pending): the
   stage as a label on a step and as groups in the pre-start list; the step's note
   visible while it runs (a `cue` line; the Garmin draws none today); Swift folding
   movements under an interval itself (the server's fold then stays for older builds, by
   the `spec` version a client sends); a rest counted between the rounds of a rounds or
   for-time piece (`round_rest_sec` is already in the load); supersets alternating (a
   `groupId`); the round line beyond three movements; a step's identity by role
   (`stepId`) in logs, timelines and lists, so an easy run that opens and closes a
   session is two steps (`duplicate_exercise_id`, 93 sessions today); icons drawn from
   `GET /api/icons` (a SwiftUI `Shape` from the path, the compiled symbol as fallback).
3. **Prose a package still writes** (`tools/print_watch_steps.py --all --findings`):
   Starting Strength's warm-up sets ("after the warm-up", "warm up with doubles or
   singles") need the contract to prescribe work-up sets from the day's weight; Marcus
   Filly's warm-up and cool-down are one timed row each whose movements are in its note;
   BJJ's class warm-up likewise; Gym Jones' tabata row (blocks of intervals with rests
   between). Each is a change to that package's record.
4. **The icons await the owner's eye** (ios/docs/custom-icons.md: a drawn icon is
   approved before it ships in a symbolset). The kettlebell's per-lift variants stay out
   of the vocabulary as before.
5. **A package modality's icon names are unchecked**: `display.icon` is a lucide name for
   the web and an SF Symbol for the phone and watch, and a name neither has draws nothing.
   The gate needs the two lists checked in to refuse one.
6. **`data/watch_day_fixture.json` carries no staged step**: add a warm-up to its
   synthetic day with the release that reads `stage`, so `WatchDayTests` decode one.

### 27. A save never rewrites a day behind the athlete — P1 · S

**State (2026-12-02).** Steps 1–3 and the tests are in: `api._past_days_changed` (the same
start date and methods only; after `keepDaysBehind`), 409 `past_day_changed` with the dates,
both clients' words, `test_temporary_change.py::test_a_save_never_rewrites_a_day_behind_the_athlete`
(loads and constraints never trip it). **Left:** step 4, the route that takes a session off a
past day and carries the block's links with it.

**Why.** `PUT /api/user/program` accepts any weeks. A save that changes a day before
today (its modality, archetype or session name) makes `program_history.record_version`
switch the version on today instead of continuing the block, and every match, suggestion
and log of the block stays on the old version's uids, which `session_scope` and both
clients hide. On 2026-11-30 an in-app move of a missed session inside its week did that
to the owner's account: "we lost almost all linking information" — nothing was deleted,
and `scripts/restore_elapsed_days.py` put it back. Both clients refuse such a move since
iOS 1.53.1 and #360, but the rule lives only there: an installed older build, a client
with a wrong clock or date, a hand edit and any future writer can still do it.

**What.**
1. `PUT /user/program` compares the stored weeks with the incoming ones for every date
   before the athlete's today (the profile's timezone; `program_history.divergence_date`
   is the comparison, by modality, archetype and name) and answers **409
   `past_day_changed`** with the dates, saving nothing. `keepDaysBehind` (a rebuild of the
   same block) and a program with a new start date are not this case.
2. The same check in `POST /programs/adjust` and the constraints PATCH is a no-op today
   (neither changes a session's identity); a test pins that.
3. Both clients word the 409 ("That day is behind you — add the session to today
   instead") and read the program again.
4. The one legitimate rewrite — taking a session off a past day because it was done on
   another — is its own operation, not a save: a route that removes or moves a past
   session and carries the block's links to the new version in the same transaction
   (`_carry_over` over `same_sessions`), so the block continues.
5. `test_added_sessions.py` / `test_program_history_sql.py`: a past-day save is refused
   and the timeline is unchanged; a today-or-later save still continues the block.

### 28. Profile-aware generation: every refusal explained, every choice shown, days that fit — P1 · L

**Why.** Building a program can fail, or come out thinner, because of what the athlete chose
(equipment, injuries, level, days, minutes) or never chose — and the reason was often lost or
wrong. Only the validator's refusals carried a code and a fix; a contract, a templated track
and a composition refused in prose (some with raw ids, some blaming the wrong thing:
`TEMPLATE_UNFILLED` never named the minutes its fit check tests first), several bodies ended
as a 500, and the phone turned every non-2xx into "Generation failed. Please try again.".
The phone's builder ignored the profile's weekly schedule and custom injuries. A framework's
`applicable_when` refuses fewer days than written *and more* (Starting Strength, Wildman,
Marcus Filly, Horsemen), and nothing can be compressed into fewer days or run over more weeks.

Decided with the owner (2026-12-02): server + iPhone (the web keeps working and reads the
better words; no new web screens); with fewer days the **athlete chooses** compress or
stretch, each with its cost; with more days **never refuse** — the extra days rest, and
finishing sooner is offered where the method's recovery rules allow; with an event date
**the date wins** (no stretch). Every sentence, cause and fix is the server's.

**State (2026-12-02).** Steps 1–5 merged as #364–#370 in one deploy (`9a9d23a`) and are in
production; iOS 1.58.0 holds the phone's side and is not released yet. The design is
`docs/logic/schedule_fit.md`. An independent review of the stack before the merge found no
regression for a request without `schedule_fit`; what it found in stretch was fixed in the
same stack (`test_schedule_fit.test_review_fixes`), with one limit left standing: a
same-days rebuild of a stretched contract program can lay again up to a week of sessions.
**Left:** each package's merge rules and whether its source allows condensing (every compress merge is the
engine's default today — record it as an invention per package or replace it with what the
source says); the phone's effect lines on Profile ▸ Equipment and the Athlete tab; any
web UI for an alternative or a fit; the open points listed under each step.

**Steps.**
1. **Every refusal has a reason — done 2026-12-02.** `src/refusals.py` is the one shape
   (`{code, message, suggested_fix, severity, cause, needs?, have?, fix?: {text, patch}}`);
   the validator, the contracts (`ContractError(cause=…)`; one without a cause is the
   engine's, `ENGINE_INVARIANT`), the templates (`generator._misfit`, `template_refusal`)
   and the compositions answer it; a refused 200 carries `refusal.reasons`, a 422
   `reasons`; the bodies that ended as a 500 are 422 `request` reasons.
   `constraint_impact.follow_fixes` follows a refusal's own fixes to a program, which is
   what `/programs/impact`'s `unblocked_by` now leads with (each entry with its `patch`),
   and `/programs/constraint-change` says `refused` with why. `tools/check_refusals.py`
   sweeps every track × a matrix of athletes and fails on a refusal without a known cause,
   with an id in its words, or whose fix does not reach a program; `test_refusals.py`.
   *Open in this step:* the composition path still runs no per-track pre-flight (each
   engine refuses for itself); a feasible program's `EQUIPMENT_MISSING` warnings are one a
   session (dozens), to be folded per implement when the phone lists warnings by cause. A
   templated day left out of a week that otherwise fills still says "(equipment, injuries
   or N minutes)" in its compromise: the per-workout cause is known (`template_misfits`)
   and not yet said there.
2. **The phone on step 1 — done 2026-12-02 (iOS 1.55.0).** `APIClient` keeps a non-2xx
   body's `reasons` (`APIError.refused`); `Refusal` + `RefusalRows` (design-system §6.64)
   draw the server's reason with its fix as a button that applies the patch and previews
   again, in the preview's refused draft, Held back ▸ Also noted (the warnings that were
   dropped) and the regenerate offer; the builder and the settings sheet say the server's
   reason instead of "Generation failed". The builder starts at the profile schedule's
   days, drops a start phase its track does not have and says what an empty equipment
   list means; the settings sheet reads the program's own days and minutes. On the server
   the equipment warnings are one for each set of missing implements (they were one a
   session) and the injury note names flags and movements. *Left for step 4:* the builder
   still sends days and minutes as two numbers, not the profile's weekly schedule (its
   per-day minutes would change every phone-built program; it belongs with the Fit card);
   custom injuries are not sent (a phone-made one is a description with nothing it rules
   out, so the engine would read it as nothing).
3. **Each profile choice shown against the selected program — done 2026-12-02 (iOS
   1.56.0).** `src/profile_effects.py`, static per track and level
   (`GET /api/philosophies/<id>/profile-effects?track=&level=`): every implement
   `essential | used | unused`, every injury flag `blocks | changes | none`, the levels,
   the days and minutes — each with the server's sentence, iterating the commons' and the
   packages' own vocabulary, so a new implement or flag is answered with no code. Nothing
   is generated: a track is read as its units (a contract's modules at the level, a
   templated track's named workouts) and a choice judged by which units it takes out, by
   the engines' own rules (an `optional` block, `drop_when_injured`, the slot-level injury
   rule; no substitute in a block or a named workout). `tools/check_refusals.py`
   cross-checks it against generation for every implement a track uses and every flag.
   `profile_effects.summary` turns it into reasons for one athlete. On the phone
   `ChoiceEffectRow` (design-system §6.65) puts the sentence under every equipment and
   injury toggle in the builder's Constraints step and the preview's Adjust, and marks a
   choice that stops the track. `gen_client_vocab.py` generates the constraints schema's
   injury enum. *Open:* Profile ▸ Equipment and the Athlete tab's injuries (tile grids of
   their own) do not show the active program's effects yet; a composition shows none
   (each track has its own); days and minutes are in the document but drawn in step 4.
4a. **More days never refuse — done 2026-12-02.** `EXCESSIVE_DAYS` is the info
   `EXTRA_DAYS_REST`: the generator plans on the written days (`validator.written_days_cap`),
   the others rest, and the program says so (`schedule_fit`, its first compromise).
   Starting Strength, Wildman, Marcus Filly and Horsemen build for an athlete with more
   days than they are written for. A composition is unchanged (it never refused for this).
4b. **Compress — done 2026-12-02 (iOS 1.57.0).** `constraints.schedule_fit: {mode:
   compress}` (`src/schedule_fit.py`; absent is as written, and the golden programs are
   unchanged). Too few days is still refused as written, and the refusal now offers two
   ways out: its fix (more days) and `alternatives` — compress. A **templated** week folds
   a day it would drop into a kept day as one more piece of that session
   (`schedule_fit.fold`: the kept day with the fewest pieces, at most two of the week's own
   workouts a day, never the same kind twice; a piece the day's minutes do not hold is left
   out, as any piece is). A **contract** takes the composition's ladder for one track
   (`compress_contract`): optional work, then a session of the module that runs most while
   sessions outnumber the days, then the weekly volume; a cut that breaks the track's own
   rules is undone and never made again; the cuts are recorded on the program
   (`training_contract.cuts`) and every reader derives the contract it ran
   (`contract_as_run`: fidelity, the progression review). A track that cannot be compressed
   says so with the fewest days it can be. A framework may declare
   `schedule_fit.compress: {merge, never}`; no shipped package does yet, so every merge
   today is the engine's default — **the app's invention, to be recorded per package
   (`fidelity.yaml`) or replaced by what each source says.** The sweep runs every track at
   every day count below its written days, compressed. On the phone the refusal shows both
   buttons and a compressed draft's costs are in Held back ▸ Schedule; a rebuild keeps the
   program's fit. *Open:* the builder's Fit card (choosing before the first generate, with
   stretch beside compress — step 5); `schedule_fit.options` with costs before generating;
   a composition's tracks (they keep their own ladder); the web has no button for an
   alternative (it shows the refusal's message and first fix as before).
5a. **Stretch, templated tracks — done 2026-12-02 (iOS 1.58.0).** `schedule_fit: {mode:
   stretch}`: a phase written week by week becomes one ordered run of its training days
   (its templates in order, repeating as the phase does), laid so many a week
   (`schedule_fit.stretch_phase`); the phase's weeks grow and its templates, tests (a
   numbered week moves with its written week's last day) and length are the stretched
   phase's from then on, so nothing downstream knows the difference. Every written workout
   is kept in the written order (pinned on Gym Jones' Operator Fitness: four weeks of six
   days are six weeks of four, the same workouts). A first request counts the method's
   weeks (`num_weeks` 12 becomes 21 calendar weeks); the program answers `schedule_fit:
   {counted: calendar}` in its constraints, and a rebuild that sends those back counts the
   program's own weeks — a rebuild from week 4 is the same weeks. Refused with an event
   date (`STRETCH_WITH_EVENT_DATE`), and never offered beside one. `profile-effects`
   carries `fit`: for each day count the ways the track runs, in words; the phone's
   builder shows them as "Fitting Your Days" (design-system §6.66) and the refusal offers
   stretch beside compress. *Open:* what the source's week loses when its days are re-laid
   (hard and easy days no longer where it put them) is not said beyond "in order"; a
   stretched phase's deload cadence (no templated framework deloads on a schedule today).
5b. **Stretch, contract tracks — done 2026-12-02.** A contract is stretched *after* it
   is built: the program is generated exactly as written, on the least days the track is
   written for, and its sessions are laid in order on the athlete's days
   (`schedule_fit.relay`). So every session is the written one — loads, deload, cycle and
   ramp position — and nothing in the contract engine counts weeks differently. Each
   session keeps `written: {week, day}` and the program `written_weeks`;
   `as_written_view` reads it back, which is how fidelity verifies it against its
   contract. Confirmed progress reads it in order as before. A rebuild of its rest starts
   the method's clock in the written week the calendar week falls in
   (`written_position`), so it can re-lay up to a week's sessions it already laid; cursors
   and loads follow the confirmed state, so nothing done is prescribed again. The length
   shown before building is an estimate (`stretch_contract_phases`: optional work can add
   a session); phases built whole show the weeks they took. The sweep holds every
   stretched contract athlete to the as-written program, session for session and load for
   load. *Open:* a session longer than the day it lands on (a weekly schedule with unequal
   days) is not said; the recovery spacing a contract places by is the athlete's days'
   now, not the method's.
6. **Condense — done 2026-12-02.** `schedule_fit: {mode: condense}`: every written
   session, in order, on more days a week, so the program ends sooner. Decided with the
   owner: **only where the method says so** — a framework declares
   `schedule_fit.condense: {max_days}`, a track is condensed only when every phase's
   framework does, and the engine infers nothing from spacing or the source's densest week.
   No shipped package declares it, so today a request to condense runs as written with the
   note `CONDENSE_NOT_OFFERED`; `profile-effects`' `fit` offers it per day count where it
   is declared, and the phone's Fit card shows whatever the server offers. The laying is
   stretch's the other way (templates before the build, contracts after), the weeks are
   counted the same way, and it is never applied beside an event date. *Open:* which
   methods' sources allow it, each a rule in that package's `fidelity.yaml`.

Supersedes 15.2 (week templates say which check failed: done in step 1) and takes 15.8 and
21.9 (`MINIMAL_DAYS` misleads) into step 4.

### 29. Temporary changes: a constraint for a period, inside one program — P1 · M

**Why.** A constraint could only change for good: travelling with one kettlebell, or resting
a wrist, meant changing the profile, rebuilding the rest and remembering to change it back.

**In (2026-12-02).** The server (`src/temporary_change.py`, `POST
/api/programs/temporary-changes[/preview]`, `DELETE …/<id>`; docs/logic/temporary_changes.md):
the period's days written under the program's constraints with the change over them, the
block carrying on; sessions the method cannot run answered by the athlete with a stand-in
from the sessions that fit, or a rest day. The phone: Program settings ▸ Add a temporary
change, the preview with its picks, the banner on Today and Program ▸ Overview with End now,
the stand-in mark (design-system §6.67). Both clients' rebuild of the rest keeps a live
period. With it, the gear on Program became the current program's settings only and a new
program starts at the bottom of Overview, on both clients.

**Also in (2026-12-02, second pass).** The web's sheet and banner
(`components/program/TemporaryChangeSheet.tsx`, `TemporaryChangeBanner.tsx`; Injuries is a
row of the settings sheet); a contract's days after a period written again from where the
period leaves each module (`after: rebuilt`); a reason per session and stand-ins ranked by
what the days around them load; extend, shorten and several changes at a time
(`PATCH …/<id>`); `standInFor` to the watches and widgets; and item 27's save guard.

**Open.**
1. A contract after an open-ended period, or in a composition, is still only advised a
   rebuild; loads after a rebuild can read a step or two ahead (docs/logic/temporary_changes.md).
2. Extending into a session the method cannot run asks for answers only through the route:
   both clients say to end it and add another.
3. The Garmin's "· stand-in" is built, not yet seen on a watch; the web's sheet is held by a
   component test and was not driven in a browser.

### 30. Add a session: any method's library, or described — P1 · M

**Done 2026-12-02** (`feat/add-session-rework`). Adding a one-off session was a random pick
among five kinds, on settings that were not the athlete's (the web used the program's, the
phone sent none). Now one sheet on both clients (web `AddSessionSheet`, frontend-design
§7.6.1; iOS `AddSessionSheet`, design-system §6.69):

1. **The profile's settings, changeable for this session** — equipment, injuries, level,
   length, how the athlete feels (`session_add.effective`, `POST /sessions/add-options`).
2. **Every method's library** with whether each session fits, why not in words, and the fix
   for missing equipment as a patch; ordered by what the days around the day load.
3. **A session written from the athlete's words** (`POST /sessions/compose`,
   `src/session_composer.py`): a model composes from the exercises the settings allow, the
   engine validates, fills and loads it; Another, Change it, Keep in My sessions. Behind
   `SESSION_COMPOSER` (default `dev`) with a daily cap (`migrations/016`).

Still to do:
- **Run `migrations/016_session_compositions.sql` on production** (after
  `scripts/backup_prod.sh`; the store creates the table lazily without its policy until then).
- **One real call, then open it up.** Every test scripts the model; read a handful of real
  sessions (quality, seconds, tokens in `session_compositions.usage`) before `SESSION_COMPOSER=all`.
- Add in Program ▸ Preview's draft (the options and the composer read the stored program's
  neighbouring days; a draft's are not on the server).
- Add from the watches; a Garmin resync after a phone add.
- No rules-only fallback: where the model is off, the library is the whole sheet.
- The session card says "Added" but not "written for you"; the session detail does not draw
  the writer's reason after it is added.

### 31. Method playbook: what the shipped methods know, as rules for the builder — P1 · L

**Why.** An athlete's own method is written by a model that is told the package format and
nothing about training: its prompt (`package_builder.INSTRUCTIONS`, `PACKAGE_SPEC.md`, four
schemas) says "make the ordinary choices a careful coach would". The eleven shipped packages
hold what a careful coach knows, checked against their sources, and none of it reaches the
builder.

**Found (2026-12-13).** Why a method works has no layer of its own. It is spread over:

- `philosophy.yaml` `core_principles`, `intensity_model`, `progression_philosophy` — labels
  (`density_before_load`, `build_three_weeks_then_recover`) read by Explore, similarity and
  the analytics headline; the generator reads none.
- The phases' `description`, `adaptations`, `intensity` — the rationale in prose, a phase at
  a time, for the athlete.
- `fidelity.yaml` `rules` — the method as numbered statements with their source and what
  enforces each: 127 across the eleven packages.
- `training_contract.yaml`, the frameworks' fields and a phase's `checks:` — the executable
  form (sessions a week, spacing, RPE ceilings, deload cycles, volume ramps, zone caps).
- `fidelity.yaml` `inventions` and `dossier.md` — what the app decided where a source is
  silent (a range read at its middle; 85 / 70 / 50 % of the written dose below the authored
  level).

Three things follow. The rules say what, rarely why (Uphill's R9 is one of the few that
gives a mechanism), so the why is written from the sources, not extracted. Rules of content
("Fran 21-15-9 at 95 lb") and rules of technique (build three weeks then an easy week at
half, Uphill R4; weekly volume up about 10 %, R5; hard sessions 48 hours apart, R10 and
Starting Strength R4; density before load, Wildman R4; the sport outnumbers its support
work, BJJ R1; scale the dose and never the program, CrossFit R15) are mixed and untagged,
and only the second kind transfers. And the techniques the contract packages rest on —
progress earned by a clean session, a miss repeated — cannot be written by the builder,
which writes no contract (21.9's open list).

**Steps.**

- **31.1 Name the techniques (M, content).** `data/commons/techniques.yaml` and its schema:
  per technique an id, one sentence, the why, when it applies (the quality trained, level,
  days a week) and how it is written in a scheduler or a template package. First pass: the
  20–30 a builder's package can express; the earned-progression ones wait for contracts.
  Each why is drafted from the sources the dossiers already cite and reviewed by the owner;
  one no source gives is recorded as an invention.
- **31.2 Packages vouch for them (S).** A `fidelity.yaml` rule takes an optional
  `technique: <id>`, so the evidence stays in the package's own folder. Gates: an id the
  commons do not define fails (`validate_entities`), and so does a technique no shipped rule
  backs.
- **31.3 The playbook (S).** `tools/gen_method_playbook.py` writes
  `docs/schemas/METHOD_PLAYBOOK.md` from the two — each technique, its why, how to write it,
  which methods use it — with `--check` as a push gate, like the spec. It joins the cached
  system prompt (`package_builder.system_text`) and ships in the image.
- **31.4 Chosen for the athlete (M).** The first message lists the techniques that fit the
  request's days, level, equipment and stated goal, picked by the server, not the model. A
  `get_reference_method` tool answers a shipped method's rules and week shape when the
  athlete names one of ours. The stated goal, how loads move and the week's shape are the
  question round's answers (21.13: `goal`, `progression`, `week_shape`), so each option of
  `builder_questions.yaml` names the `techniques` it selects once 31.1 has them.
- **31.5 Checked, not only said (M).** The builder writes a phase's `checks:` for the
  techniques it used (the keys exist: `max_zone`, `volume_change_per_week`,
  `modality_outnumbers`), and `check_these` reads the generated program for what breaks one:
  hard days back to back, a long block with no easier week, a weekly jump over the ramp.
- **31.6 Said to the athlete (S).** The built package records its rules with the technique
  each rests on, and the method's Explore page says why it is built that way.
- **31.7 Evaluated (S).** Cases in `tools/eval_package_builder.py`; the simulated eval first.
  The real-model run costs money and waits for the owner.

- **31.8 A technique is scoped (with 31.1 and 31.2).** `applies_when` also says where a
  technique does not hold (the 10 % weekly ramp is an endurance rule, wrong for a novice
  lifter). One that a single package backs is that method's own practice, offered only
  when the request is like that method. The instructions say a technique is a default the
  athlete's own words override, the override named in the summary. Dev Lab ▸ Builds counts
  31.5's findings per technique, so one that keeps producing problems shows.
- **31.9 Methods we do not ship (M, content).** A fact sheet — structure and progression,
  from a source read and cited as a dossier is — for the methods athletes ask for most
  that no package covers (5/3/1, a marathon build, push/pull/legs), answered by 31.4's
  tool. Which ones: read the requests in Dev Lab ▸ Builds first.
- **31.10 A percentage of a max (M, engine).** A max per lift — entered, or estimated from
  logged sets as the standards' `derived_from` already is — and a slot load written as a
  share of it. The first of the true engine gaps: it opens 5/3/1 and most percentage
  programs. 21.9 lists the smaller ones (a weekday on the scheduler, a `distance` slot's
  sets and load, an as-many-reps set).
- **31.11 One contract shape for the builder (L, engine).** Not the whole contract format
  (Uphill's is 41 KB): one shape the model fills in — a lift that adds weight a session,
  repeats a miss and resets after two — where a slot's earned steps (21.12, finding 1) do
  not reach.

**Order.** 21.12 first (a few lines, and it opens earned progress to the builder); then
31.1–31.8; then 31.10; then 31.11. 31.9 as the requests say.

**For the owner.** Who writes each why (31.1); whether an athlete's method may name the
shipped method a technique comes from — the instructions allow only "in the style of"; and
the first pass's scope.

## Later

Larger items from the IA review. Each needs a backend step first; none is
scheduled ahead of the ranked list.

- **Progress as a section of Program** — Analytics ▸ Progress answers "is it
  working?" (lift and skill trends, the adjustments), Program "am I doing the
  plan?". Since 2026-10-16 Progress takes its compliance from Program's
  scorecard and explains its score (`src/analytics/review.py`); the two could
  become one tab with a Trends section, once trends carry enough data to be
  worth their own place. Both clients, one change (§2 of the IA).
- **Push notifications** — local session reminders exist
  (`NotificationManager`); push would need a device-token table and a sender.
- **Ontology heatmap reads slots by pattern only** — `useHeatmapData` matches a
  slot by `movement_pattern` / `category`, but 1,748 of 1,769 slots name their
  exercises (`exercise_ids`), so the heatmap shows far fewer exercises than the
  selector can pick. Explore's lineage, the philosophy page and the archetype
  card read the server's links (since 2026-10-27); the heatmap should too.
- **Equipment pickers disagree with the engine** — Profile ▸ Equipment
  (`ProfileBenchmarks.tsx`) and the builder (`ConstraintsForm.tsx`) offer
  `dip_bar`, `assault_bike` and `foam_roller`, which no exercise or archetype uses,
  and cannot pick `dip_belt` or `bike`; both should read `lib/equipment.ts`.
  `useExercises({equipment})` filters any-of where the generator needs all-of
  (Explore ▸ Equipment reads the server's needs instead).
- **Regional load on Explore** — the archetype and exercise details could show where
  a session's work lands (`recovery_regions.archetype_load`), served with
  `/api/explore/links`.
- **iOS Library tab** — the contextual exercise sheet exists
  (`ExerciseDetailSheet`, design-system §6.14); a tab only once there is
  content to browse rather than look up.
- **A dev environment the phone can reach: the API on the NAS, over Tailscale** —
  hardware testing is the phone and the watch, with no Mac beside them, and the only
  server either can reach is production. Simulators and worktrees are off production by
  default since 2026-11-30 (#356), after the transfer-quota outage of 2026-11-27; a
  phone has no such target. The server side is the API's Docker image and a Postgres on
  the NAS, published with `tailscale serve` (HTTPS on the NAS's `ts.net` name: the app
  allows plain HTTP to localhost only, and Connect IQ requires HTTPS), on a database
  seeded from a `scripts/backup_prod.sh` dump or a sample history. Three things to
  settle on the app side first:
  - **Which build can switch target — deferred 2026-11-30, the owner's choice.**
    TestFlight builds are release builds and the switch in Settings ▸ Diagnostics is
    debug-only (`SettingsView.apiTargetSection`, `#if DEBUG`). Either (a) the switch
    opens in release builds to accounts with the `dev` role — the role is read from a
    production token, so the phone signs in before it can switch, and the choice must
    survive leaving production; no Mac needed after that, and every tester's build
    carries the code — or (b) a debug build is installed on the phone from the Mac —
    no code in the shipped app, but a Mac each time the build changes, and a
    free-standing debug install expires. (a) fits testing without a Mac; (b) is no
    work now.
  - **Sign-in.** A dev server runs with Supabase unset and answers as `local-dev-user`,
    and the app skips sign-in only for localhost and `.local` hosts
    (`APITarget.isLocal`). The NAS host would need the same treatment (its `ts.net`
    name is reachable only inside the tailnet), or the dev server its own accounts.
  - **The watch.** The Garmin app's API host is a property
    (`resources/properties/properties.xml`, `Config.mc`), set per install from Garmin
    Connect; the Apple Watch follows the phone.

## Parked

Enhancements noted as real opportunities but not gaps against the current spec.
Track here so they are not lost; do not schedule ahead of anything above.

- Container queries for the card grids; `layoutId` shared-element transitions;
  list virtualization for the exercise catalog; `color-mix()` for the alpha
  variants now hand-authored per theme.
- Multiple event dates in a blended program: the primary goal's periodization
  should suppress the secondary's peak and taper. Today the nearest event
  governs and the rest is background.
- Per-phase weight adjustment for blended philosophies.
- Custom injury `side` is stored but applied symmetrically; `severity` does not
  yet force a phase.

## Explicitly not doing

Decided and closed; do not re-open without a defect motivating it. The
reasoning for each is in `frontend-fix-plan.md`.

- Changing modality or phase hex values (mirrored by hand into two Swift files).
- Making Dashboard drop its tab header; converting Explore's wrapped header to
  one row; splitting the two-row headers on ExerciseCatalog and ProgramView.
- Unifying HR-zone colours with modality colours (different semantic axes).
- Conditional loading of theme web fonts (FIX-9, left as-is).

## Done

Shipped items from the absorbed documents, so nobody re-plans them.

**Compositions: several tracks, one program (2026-10-27)**: a program may run two
or more tracks — of different philosophies, or two of one — each in its own phases
and on its own engine, sharing the athlete's week by weight (`src/composition.py`,
CLAUDE.md *Compositions*). A blend used to run one member's track and average the
priorities, so it never mixed two methods' workouts (and dropped a contract
member's modules). Web and iOS build them (track per methodology, weight, start
phase), show each track's phases and cuts, and regenerate every track from its own
phase. Open: when days are tight a template keeps its days in template order, not
by which workouts fit (ATG Program #2's 60-minute Workout 1); a composition's
phase summary on Overview is the lead track's (each track's is served as
`lane_phase_summary`); fidelity reads one-track programs only.

**The scheduler's day order and its high-cost window (2026-10-26)**: a day's
sessions sort by the schema's `session_position` words (first, any/standalone,
last), where `_POSITION_ORDER` knew only words no modality uses, so `last` was
never honoured; and a high-cost pair is held to the larger of the two modalities'
`recovery_hours_min`, never under 48 h, in one rule the scheduler places by and
fidelity audits by (`scheduler.recovery_window`), where both had a fixed 48 h.
Nothing shipped changes: every high-cost modality has 48 h and none says `last`.

**Regional recovery (2026-10-26)**: a session's load on lower body, upper push,
upper pull, trunk and cardio, derived from its exercises' movement patterns, slot
intensity and modality cost (`src/recovery_regions.py`). A soft rule where the app
chooses — the archetype picker (−2 a day after a heavy load on a shared region, −1
two days after) and a contract's placement (after the spacing terms) — and a
`region_back_to_back` info finding in fidelity. No single-philosophy program changes
(their weeks are the source's or a contract's, and every contract's placement already
had its order); of 200 blends, 38 change and heavy-region repeats fall 3182 → 3074.
The picker's trace now adds up to its score (day fit and blocked-equipment terms
were missing).

**Every check runs locally; GitHub runs none (2026-10-26)**: `checks.sh` for the
shared hooks in `../code-checks`. The pre-push hook runs, by the paths a push
touches, every Python check in `checks/python_suites.yaml` (`tools/run_checks.py`:
a clean checkout of the pushed commit outside the repository, eight at a time, a
scratch database for each suite that drops tables, the admin DSN for those that
make their own), the web's lint, build and tests, the iOS unit tests and the Garmin
release build. The Training contracts and Frontend Build workflows are deleted; the
registry replaced the workflow as the list `package_fidelity` and
`check_package_status` read. GitHub ran 20 Python commands on engine changes and the
web's three on web pull requests; the hooks now run 56 suites, and `src/` + `api.py`
line coverage of what runs before a change lands went from 51 % to 79 % (17 files at
0 % to 1). Three suites GitHub never ran had been failing on master since the
Uphill contract (2026-10-21) and Gym Jones's six-day templates; fixed. The hooks
path must be absolute for a `.claude/worktrees/` worktree to run them.

**Recovery windows both ways and across weeks (2026-10-26)**: the scheduler's
checks (`_recovery_safe`, `_score_days`) looked only at earlier days of the same
week, though modalities are placed hardest first, so a session could land the day
before another and a Sunday's heavy day next to Monday's. They now look both ways
and at last week's end (`_neighbours`), and a session placed inside its window
says so in the compromises (`test_recovery_schedule.py`). No single-philosophy
program changed (each is a source's own week or a training contract); of the 200
two-philosophy blends that generate at 4–6 days, 27 moved a session and 8 have fewer
clashes, none more.

**Training contracts alternate and space their programs (2026-10-26)**: the
placement search ranks, after test, stacking and optional fit, by back-to-back
same-modality days, same-modality neighbours (wrapping into next week) and each
module's own spacing (`training_contract._spacing`). Wildman's General Practice
and Double-Bell Practice run his example week at four days (Mon/Thu and Wed/Sat,
`cadence_options`) instead of one program twice and then the other; single-program
tracks run Monday and Friday instead of Monday and Wednesday.

**Explore ▸ Equipment (2026-10-26)**: pick equipment and see the modalities,
frameworks, movements and exercises it enables, by the generator's all-of rule
(open space free; frameworks whole or partly); pick results to narrow the other
lists, and +N on each chip says what adding it would open. Needs come from
`/api/explore/links`' `equipment` block, pinned to `selector._equipment_ok` and
the archetype filter by `test_explore_links.py`.

**Explore: Movements and lineage (2026-10-26)**: a Movements topic (the 42 patterns
exercises declare, grouped as the analytics count them) and, on every detail, what
leads into it and what follows from it, from `GET /api/explore/links`. Selection is
the URL for every topic (`?topic=&id=`), so a pill pushes and Back retraces the
trail. The exercise's progression chain reads `requires` and `unlocks` from both
ends, and an exercise now lists the archetypes whose slots take it.

**Standards, phase 7 (2026-10-17)**: imported runs suggest run results. A standard's YAML
`best_effort` names its distance (1, 3, 5 miles); a FIT run — uploaded, or from Garmin Connect
— is read over exactly that distance from its recorded speed and suggested when it is matched
to a test of the standard or beats the best on one the athlete tracks. Apple Health and live
watch runs carry no speed and are not read; the Standard detail says so. The suggestion row
reads "1-Mile Run 6:23 · Advanced — new best · fastest 1 mile of 5.2 km · Running".

**Standards, phase 6 (2026-10-17)**: the watches. Capture first: the Garmin app's set logs
went up keyed by exercise name with `reps` and no `completed`, so the analytics read none of
them — they now go up in the server's shape (`Wire.mc`), with a round step's rounds, a
for-time clock and a step's distance; the Apple Watch keeps the for-time clock, AMRAP rounds
and distance its views used to drop. A test step shows the standard's best and the number for
the next level on both watches (`standard_target`), and the end of a test session asks for
the results — enter or correct each, then Save results / Not a test — which ride in the
session log (`standardResults`).

**Standards, phase 5 (2026-10-17)**: sessions suggest results. A logged test slot — a
2 km row's clock, Cindy's rounds with the partial round, reps in six minutes, a hold — and a
single that beats the current result on a ×BW lift come back from the session-log save as
suggestions (`standard_result_suggestions`), never as results until the athlete saves them:
Save result · Correct · Not a test, on Profile ▸ Standards' *To confirm*, Today and under the
test, on both clients. A re-logged value reopens a saved one to correct its result; a
dismissal sticks. The session-log PUT now answers 503 when the write fails (it said "saved"
over lost writes) and accepts a watch's decisions in `standardResults`. A for-time slot logs
m:ss on both clients (the web stored whole minutes; the phone prefilled the cap, which a test
nobody changed would have saved as its result), and a test slot asks for its standard's
number first (push-ups in three minutes logged minutes and km).

**Standards, phase 4 (2026-10-17)**: programs test their standards. A phase's `tests:`
places a test archetype (`test:`, scored slots with `standard:`) in place of one session of
its week; the replaced session is still selected so nothing else in the program changes, and
is recorded (`test.instead_of`) so fidelity and the phase summary read the test as that
session. A test is prescribed as written, skipped with a reason when the athlete cannot do it
(level, equipment, time, an injury), and never picked by ordinary selection. Wildman's
pentathlon, Gym Jones' 2 km row, Horsemen's PT test and CrossFit's benchmark girls; CrossFit's
level seed unlocks its own pull-up for intermediates (it was locked for everyone but an
elite). `_DERIVED_FROM` became each standard's `derived_from`; the six standards files are
validated against `benchmark.schema.json`. Both clients badge test sessions and name what
each scored exercise measures; Today says "Test today" on the web.

**Standards, phase 3 (2026-10-17)**: only a program's own standards lead.
`analytics.benchmarks.program_standards` (declared by the package for the frameworks the
program runs, or tested by it) decides Progress's standards, Profile ▸ Standards' *This
program* and Blocks' order; a result alone no longer makes a standard primary (a logged
back squat used to lead a kettlebell block). Progress says how far each moved this block
("+1 level this block", a sparkline from the block's start); Blocks draws each standard as a
chart across blocks; Profile is *This program* · *Your results* · *All standards*
(collapsed). Every standard on Progress and Blocks opens its detail, on both clients.

**Standards, phase 2 (2026-10-17)**: a history the athlete can manage. Every result
can be logged with its day and a note, and corrected or deleted on its own (it used to
be add-only, clearing a web field deleted the whole series, and nothing chose the day).
A ×BW standard may be logged as the load lifted (kg × reps ÷ the bodyweight that day,
Epley past one rep). A result counts for the athlete's day (`logged_on`,
`migrations/011`; readers took the UTC timestamp's day, a day late every evening west of
Greenwich) and falls in the block in force then. Standard detail on both clients: the
ladder, a history chart across blocks, the list. The `benchmark_level` measure now reads
the same estimate as the ladder beside it (`analytics.benchmarks.standing`).

**Standards, phase 1 (2026-10-17)**: one name, one ladder. Every screen on both
clients says *Standards* (Profile's tab included; `?tab=benchmarks` and
`section=benchmarks` land on it) and *result* for a logged value. The server places
and prints every value (`benchmarks_data.level_of`, `format_value`, `parse_input`;
`GET /standards/results` via `src/standards.py`), and one `StandardLadder` per client
draws it in the standard's modality colour. Fixed on the way: the phone's Profile tab
decoded nothing (it required `higher_is_better`, which the server never sent); the web
field wrote twice on Enter and on every blur, and clearing it deleted the standard's
whole history; `POST /health/performance` answered "saved" when the insert failed;
cached analytics keyed on the number of results, so an edit never showed; female
tables read `None` thresholds in the analytics rows; Cell's levels were off by one
(I–IV, now II–V by Cell's own words) and its thruster never loaded; the static
fallback was a male-only third copy of the loader.

**Session logs (2026-10-04)**: production's `session_logs` never had
`exercise_timeline`, the column `health_store.upsert_session_log` has inserted
since 2026-04-04, so once that writer was live there its INSERT died on
`UndefinedColumn` and the swallowed error meant it stored no log at all, while
the PUT routes answered `{saved: ...}`. That was every completion, set log,
note and watch timeline either client sent through the server. The last `web`
or `manual` log in production is dated 2026-04-07; every later row, to
2026-06-10, is a `fit_file` or `watch` one — the sources the phone's own
PostgREST upserts wrote, which never named the column (`d38e401` removed them
on 2026-10-01). The column was added by hand after `scripts/backup_prod.sh`
(additive; the 46 rows untouched); `migrations/008_session_log_timeline.sql`
records it, `health_store._ensure_timeline_column` adds it on first use for any
deployment that is behind, and `test_program_history_sql.py` now builds its
`session_logs` without the column, which is why it had stayed green. Logs sent
while the column was missing are not on the server, and neither client keeps
one it could not save (both hold them in memory and replace them from the
server on load), so they have to be entered again.

**Match writes, and the Uphill replica (2026-10-02)**: `health_store.upsert_match`'s
stub insert violated `workouts.start_time NOT NULL` before Postgres ever
reached its `ON CONFLICT DO NOTHING`, and the swallowed error meant no match
was written in production from 2026-06-10 on — auto-matches on import and
confirms from both clients alike (suggestions, written without a stub, kept
working). Fixed, with `test_dedupe_sql.py` writing a match against the
production-shaped schema. The spring Uphill program, overwritten before
history existed, was reconstructed from the late-April generator and
recorded as a replica block (`source = 'replica'`, 2026-04-27 → 2026-09-20):
33 of its 35 surviving matches and 32 of 33 logs attributed, 6 later
workouts auto-matched, 30 queued as suggestions. The development document
now treats `effectiveTo` as the exclusive end it is.

**Workout metrics cache (2026-10-02)**: the readiness TSB component, the PMC,
the weekly load, the progression routes and the program analytics all read
every workout with its GPS track and HR series; with a year of watch
activities that was a 327 MB peak on a 256 MB worker, an OOM kill per Home
open, and a "CORS error" in the browser (Fly's proxy answers for the dead
worker without headers). `workouts.metrics` (migration 007) caches each
row's zone minutes and TRIMP per max HR and zone version;
`api._workouts_for_load` fills it a few rows per request from the HR series
alone; the program analytics read series only for matches inside the
program's span. Peak is 93 MB on the same data. `test_workout_metrics.py`.

**Development across programs (2026-10-01)**:

- *Server*: `GET /api/analytics/development` (`src/analytics/development.py`,
  pure over its inputs, cached in `progression_snapshots` on a digest of the
  activations, logs, matches, workouts and PRs it read; last 365 days by
  default, `from`/`to` optional). `blocks` is the activation timeline with
  each block's planned and completed sessions and completion %; `lifts` and
  `currencies` are every logged series across the whole span, each point
  keyed to its block through `session_uid`, with per-block first / last /
  best / Δ and a trend over non-deload points; `load` is weekly TRIMP with
  the week's block; `benchmarks` the level ladder per PR date.
  `test_development_analytics.py` runs it on a throwaway two-block history.
- *Web*: Analytics ▸ Development (`components/analytics/DevelopmentTab.tsx`,
  `lib/developmentShaping.ts` with its test): the block strip and cards, lifts
  across blocks with a picker, block bands (`ReferenceArea`) and the per-block
  table, weekly TRIMP coloured by block, standards over time; one block says
  so and points at Progress. Home's Development card links to it.
- *iOS*: Analytics ▸ Blocks (`Views/AnalyticsDevelopmentTab.swift`,
  `DevelopmentModels.swift`, Swift Charts) — the same document; "Blocks"
  because five segments truncate "Development" (design-system §6.20).
  `DevelopmentCodableTests` decodes a real response with a malformed lift.
- *Also*: `GET /health/sessions/recent` names each log from the
  `planned_sessions` row its `session_uid` resolves to, and the phone's
  Log ▸ Sessions shows earlier programs' logs by name — a planned date before
  the current program's start overrides a legacy key that resolves to the
  wrong session (`LogSessionsTests`).

**Follow-up tranche (2026-10-01)**:

- *Partial regenerates continue the numbering*: `POST /programs/generate`
  takes `week_in_program`, the `week_number` of the first generated week;
  `generator._build_phase_entries` numbers from it (the event-date schedule,
  which carries absolute weeks, is untouched). The web's three partial
  regenerates (injuries sheet, "from tomorrow onwards", the profile offer)
  and the phone's pass the kept head's length + 1, so a 4-week plan rebuilt
  from week 2 reads 1, 2, 3, 4 instead of 1, 1, 2, 3, and session keys stay
  unique. `test_week_numbering.py` and the client request tests pin it.
- *iOS Log tab*: the third tab, `LogView` — Workouts (the list that was
  Analytics ▸ Workouts, with the `.fit` importer), Suggestions (the full
  inbox, `SuggestionRowView` with Accept, Review and Dismiss, shared with
  Today's card) and Sessions (`LogSessions.rows`: what was logged against
  planned sessions, newest first, one line per exercise with content; a row
  that resolves opens the session). Analytics keeps Program · Overview ·
  Progress · Recovery. `router.showLog(_:)` and `trainingcompanion://log?section=…`.
  `LogSessionsTests` pins the ordering, the wording and the server's
  timestamp forms.
- *Web Settings page*: `/settings` (Connections · Account · Appearance ·
  Developer in dev builds), URL-driven like the phone's Settings screen.
  Connections (integration toggles, Garmin and Strava accounts, devices) and
  the account switcher and sign-out moved there from Profile, which keeps
  the athlete: six tabs again. The OAuth landing URL names Settings, and
  `/profile?tab=connections` redirects with its query intact. The theme list
  is one export (`THEMES`) shared by the sidebar toggle and
  Settings ▸ Appearance. `settings.test.tsx` pins the tabs and the redirect.
- *"About this methodology" on the phone*: Program ▸ Current shows the
  methodology the plan was generated from under the phase bar (a menu for a
  blend) and opens `PhilosophyDetailSheet` — extracted from the builder, where
  it was private, into its own file so the program can explain itself
  (design-system §6.18). `AppState.programMethodologies()` maps the envelope's
  source ids to catalog cards, skipping the `_blended` marker.
- *Regenerate from this week after a profile change*: both clients compare
  the profile (level, equipment, days per week from the schedule, injuries)
  with the active program's stored constraints — `lib/programConstraintsDiff.ts`
  and `ProgramConstraintsDiff.swift`, the same rules — and offer "Regenerate
  from week N" on the profile tabs that feed constraints (and, on the phone,
  in the Program settings sheet beside the full regenerate). The web goes
  through `useRegenerateFromWeek`; the phone gets `APIClient.generateProgramPreview`
  (generate without persisting), `Regeneration.splice` (kept head + new tail,
  the tail's goal/constraints/validation/coverage report, volume summary left
  to the server) and `AppState.regenerateFromCurrentWeek`, saved through the
  revision-checked PUT. `GenerateProgramRequest` now speaks blends
  (`philosophy_ids` + weights) and `periodization_week`. Until now the web
  offered this for injuries only and the phone only a full regenerate.
- *Phone session logging* (one form for the whole session with one Save, saved on
  the phone first and sent in the background, since 2026-11-12: `SessionLogForm`,
  `SessionLogOutbox`, `AppState.saveSessionLog`, design-system §6.16; what follows
  is how it first shipped): `ExerciseLogSheet` on every session row (leading
  swipe or context menu) — sets for sets × reps and hold slots, the slot's
  currency for the rest, through `SessionLogging` (the web's outcome-field
  table) and `AppState.logExercise` → `PUT /health/sessions/<key>` with
  `{exercises: {<id>: …}}`; the server merges per exercise, so no
  planned-sessions step was needed (it resolves the version id from the key
  itself). `GET /health/sessions/recent` now carries `exercises`;
  `ExercisePerformanceLog` is the web's shape. `trainingcompanion://session?key=…`
  opens the session (the widget's link finally does what it says).
  `SessionLoggingTests` pins the table, the payload and the read-back.
- *Simulator against the local API*: `APITarget` (environment, then the
  `apiBaseURLOverride` default, then the build's URL), a local target needs no
  sign-in (`AuthManager.applyTargetChange`, no bearer sent), an ATS exception
  for localhost, Settings ▸ API target, and `DeepLink` routes
  (`trainingcompanion://today|program|analytics?section=…|profile`) through the
  router. `LOCAL_API=1 ROUTE=… ./ios/run_sim.sh shot.png` builds, points the
  simulator at the local server, opens a section and screenshots it — the
  first way to look at a data screen on the phone without production.
- *iOS saves round-trip the envelope*: the phone's program models decoded only
  the keys they displayed, so every save from the phone (a move, a swap,
  marking a session complete) stripped the goal, constraints, validation,
  coverage report, each exercise's `slot` and every other unmodelled key, and
  sent a blend's weights as `[:]`. `JSONValue` extras on each struct carry the
  rest back untouched (integers stay integers), `ServerProgram` keeps
  `sourceGoalWeights` and unknown envelope keys, and every rebuild in
  `AppState` passes them through. The PUT handler's back-fill now covers
  `coverage_report` too, for older builds. `ProgramRoundTripTests` pins it.

**Adjust, swap, devices and the iOS "Later" tranche (2026-10-01)**:

- *Apply adjustment*: `POST /api/programs/adjust` applies one of the review's
  `adjustments[]` to the stored weeks from a week onward (default: the current
  calendar week) under the same revision check as PUT, and returns the saved
  envelope. `hold_load` freezes the kg at the start week; `reduce_volume_10pct`
  cuts sets and AMRAP rounds per *week* (one off nine weekly sets — 10 % of
  three sets per session rounds to nothing) and minutes/km ×0.9;
  `early_deload` flags the start week and applies the deload scalings;
  `increase_increment` adds the lift's `weekly_increment_kg` cumulatively after
  the start week. `rebuild_habit` is answered 422 — it is about the athlete, not
  the plan. The logic is `apply_adjustment_to_weeks`, pure and testable without
  a DB; the web renders the list on Analytics ▸ Progress with an "Apply from
  week N" button per appliable entry (`ProgressionTab`, `useApplyAdjustment`).
- *Exercise-level swap*: `POST /api/exercises/substitute` runs the selector's
  own filter and score for one archetype slot (`select_exercise(...,
  return_trace=True)`, the session's other exercises excluded) and returns
  ranked, complete assignments with the week's load and the reasons. The web
  shows a swap icon on every exercise row (`SessionPanel` → `SwapExerciseSheet`);
  picking one calls `programStore.replaceExercise` and saves through the
  revision-checked PUT. Nothing is persisted by the endpoint.
- *Web Devices card*: Profile ▸ Connections ▸ Devices lists paired Connect IQ
  watches, claims a pairing code and revokes (`api/devices.ts`,
  `DevicesCard`), against the routes the iOS Settings screen already used.
- *Program header names the stored program*: `ProgramView` read the builder's
  persisted selection for its title, so browsing a philosophy in the builder
  renamed the program the athlete is on; it now reads the envelope's
  `sourceGoalIds`.
- *iOS swap and apply*: `SwapExerciseSheet` (context menu or swipe on a session
  row) and `AdjustmentRow` on Analytics ▸ Progress use the two endpoints above
  through `AppState.replaceExercise` / `applyAdjustment`; a 409 surfaces as
  `programSaveConflict` and reloads. Models in `ProgramEditing.swift`.
- *iOS exercise reference*: `ExerciseDetailSheet` (design-system §6.14) —
  catalog entry, cues, prerequisites and `GET /exercises/<id>/media` — from
  any session row and from the swap list.
- *iOS FIT import through the server*: `FITImportSheet` posts to
  `POST /workouts/parse` (`APIClient.uploadFITFile`) and matches through
  `POST /health/matches`; the raw Supabase upserts `saveWorkoutDirect` /
  `saveMatchDirect` are gone, so a phone upload meets dedup and the matcher.
  (The watch path still bypasses them — ranked item 1.)
- *iOS load analytics from the server*: Analytics ▸ Overview reads
  `/health/load/pmc` and `/health/load/weekly`; the on-device engine is the
  fallback only, and the footnote says which was used.
- *iOS local notifications*: `NotificationManager` schedules one reminder per
  training day over a 14-day horizon from the stored program (completed
  sessions skipped, rescheduled on every program change); Settings ▸
  Notifications holds the toggle and time. `NotificationPlan` is pure and
  tested.
- *`LoadFormat`*: the one prescription formatter on iOS (§1.7 extraction),
  shared by the session, swap and exercise sheets.
- *Watch uploads through the server*: `WatchSessionManager` posted a finished
  watch workout, its match and a second session-log row straight into
  Supabase. The row never met `workout_dedupe` (a Garmin or Apple Health
  copy became a second workout), the match had no `session_uid`, elevation
  loss stayed 0, the GPS enrichment re-upload wiped the heart-rate samples
  and the session name, and the log upsert still targeted the pre-006
  primary key. It now posts `WatchUpload.workoutPayload` to
  `POST /api/health/workouts`, links through `POST /api/health/matches`
  against the listed (canonical) row, and re-sends the whole workout with
  the HealthKit route; `saveWatchWorkoutDirect` / `saveWatchMatchDirect` /
  `supabaseUpsert` are gone. `WatchUploadTests` pins the keys.
- *iOS program scorecard*: Analytics ▸ Program (first section) lays out
  `GET /analytics/program` — frame, scorecard, intensity, a section per
  methodology with a card per metric (status, coverage reason, exercise
  picker, actual-vs-expected chart, stall line, evidence; unlocks and
  benchmark-level bodies), movement balance and load. Tolerant models in
  `ProgramAnalyticsModels.swift` (a failed section is reported, not fatal);
  `AnalyticsStatusStyle` mirrors the web's status colours and copy;
  `AnalyticsCard` is the one card the three analytics sections share
  (design-system §6.15). `ProgramAnalyticsCodableTests` pins the shapes
  against a real response. The archetype table and the benchmark ladder stay
  web-only for now (benchmarks live under Profile on the phone).
- *iOS workout reads through the API*: the list, the matches and the PRs come
  from one `GET /health/snapshot` (`APIClient.HealthSnapshot`, lossy per row
  so one odd workout cannot blank the list), the detail from
  `GET /health/workouts/<id>`, the delete from `DELETE /health/workouts/<id>`.
  The phone's own `canonical_id` filter, the `SupabaseValue` column decoding
  and the JWT `userId` parsing are gone; nothing in the app speaks PostgREST
  now (auth stays with Supabase). `WorkoutHRData` reads 142 or 142.0 — the
  `hr_avg` columns are `real` — and a match confidence written as a number
  reads as a string. `WorkoutReadsCodableTests` pins the shapes.

**Content and engine tranche (2026-10-01)**:

- *Benchmark families*: four new list files under `data/benchmarks/` —
  `kettlebell_pentathlon.yaml` (the five 6-minute events, tiers from the
  archetype's RPM targets), `ruck_and_pt_standards.yaml` (12-mile ruck,
  Uphill's pack vertical pace, Horsemen PT Tests I and II),
  `crossfit_benchmark_wods.yaml` (seven Girls, Murph, Cindy, DT; community
  Rx distributions, flagged as such), `movement_skill_standards.yaml`
  (get-up ×BW, wall and free handstand holds). Entries may set `category`
  (kettlebell · tactical · benchmark_wod · skill) and `unit`;
  `benchmarks_data.BENCHMARK_FILES` is the one list the loader and the static
  dump read. Both web views group by the new categories; iOS grouped by
  category already. 47 standards, up from 21.
- *Cadence and load tables*: `scheduler._CADENCE_OPTIONS` and
  `progression._STARTING_LOADS` / `_LINEAR_INCREMENTS` are gone. Every lift
  already carried `starting_load_kg` / `weekly_increment_kg`, and every
  framework in the table already carried the same `cadence_options`, so only
  the orphaned `polarized_80_20` entry moved — into the four Uphill
  frameworks, which now rotate their weekly pattern as the table intended.
  Starting Strength, CrossFit and Wildman programs are byte-identical before
  and after.
- *Scope cleanup*: the modalities `check_provenance --coverage` listed as
  declared-but-unserved were dropped from nine packages' `scope`; the report
  is clean.
- *Consecutive-day relaxation*: a framework may declare
  `recovery.allow_consecutive` (+ `phases`); `scheduler.consecutive_allowances`
  feeds `_recovery_safe` and `_score_days`. Uphill's specific phase allows
  `[strength_endurance, strength_endurance]`, so at seven days its two ME
  days sit back to back (they were forced apart before); at five and six days
  the allocation holds one ME session, so nothing to relax. Base needs no
  block: aerobic_base has no recovery window, which is why the weekend pair
  was never blocked there.
- *Authoring API*: the six write routes validate against `docs/schemas/*`
  (422 with the error list), `PUT /api/frameworks/<id>` accepts `recovery`,
  and `DELETE /api/exercises/<id>` / `DELETE /api/archetypes/<id>` exist for
  the `custom` package only — authored packages stay YAML-edited.
- *Exercise animations, code half*: the Lottie player is installed and wired;
  the files are the open item above.

**Wrong-data and cheap P2 tranche (2026-10-01)**:

- *FIT dates are the athlete's day.* `fit_import.local_date` reads the FIT
  activity message's `local_timestamp − timestamp`, else the profile's new
  `timezone` key, else UTC; the Garmin webhook passes
  `startTimeOffsetInSeconds`; Strava uses `start_date_local` on the server
  and in the browser parser. `startTime` and the deterministic id stay UTC.
  `test_fit_import.py` pins it. Profile ▸ Athlete sets the zone (one click
  for the browser's); iOS fills it from the device when unset.
- *iOS interactive design steps 4 and 6*: `AppRefresh.perform` carries the
  pull-to-refresh contract (light haptic, 600 ms minimum, success haptic) for
  all seven sites; zero `ForEach(id: \.offset)` remain, with layout animation
  where rows change with data.
- *FIX-5*: `EmptyState` gained a `compact` size; the six chart zero-data views,
  Analytics ▸ Load's period empty state and Recovery's sleep card use it, with
  an Import action where one resolves the state. The slot-sized day cell,
  decorative dashed outlines and informational "not configured" cards stay, as
  the fix plan sanctions. Eight orphan components deleted.
- *FIX-6*: every cursor fill, the "all philosophies" radar reference series
  and the ontology graph labels read tokens; marks are untouched.
- *Female benchmark standards*: `GET /api/benchmarks?sex=`; the web hook
  queries it from the profile's sex (bundled male JSON as the offline
  fallback) and Benchmarks says which tables it shows; iOS has a Sex picker
  and passes it. Multi-standard WODs and the other families are item 1.

**Information-architecture restructure (2026-10-01)** — the layout in
`information-architecture.md`, on both clients:

- *Web*: grouped sidebar (Train / Insight / Library / You / Dev); the builder is
  the flow `/program/new`; Log (`pages/Log.tsx`: Workouts with filters ·
  Suggestions; Import as a sheet through `api/workouts.ts`, no hand-made auth
  header, no manual start-date field); Analytics is Program · Progress · Load ·
  Recovery with URL tabs (Bio Log folded into Recovery, the Dashboard's
  Progress tab moved, Activity and Overview folded into Load); Home has no
  sub-tabs and a compact `ProgressionWidget`; Program has Calendar · Overview ·
  History tabs with "New program", the priority mix beside the phases and
  methodology / standards links into Explore; Explore has a Standards topic,
  "Build with this" on every philosophy (`components/explore/PhilosophyPanel.tsx`)
  and framework (`builderStore.prefillFrom…`), and resolves exercise deep links
  from a session row's "Open in Explore"; Profile has an Athlete tab (level,
  date of birth, sex, bodyweight, account) and the API a writable `sex` key.
  Old paths redirect (`LegacyRedirect`), unknown paths get a 404 page. One
  `SessionPanel` serves the session page and the Home side panel; one
  `WorkoutRow` serves every workout list; `lib/sessionKeys.ts` is the only
  session-key parser; `ExerciseCatalog`, `Philosophies`, `BioLog`,
  `WorkoutImport`, `ProgramHistory` (page), `ExerciseSearch`, `ExerciseDrawer`,
  `PhaseTimeline` and `VolumeBar` are deleted.
- *iOS*: four tabs (Today · Program · Analytics · Profile); the Sync tab
  dissolved into Settings pushed from Profile (`Views/SettingsView.swift`), its
  hidden `resetProgramStartToToday` mutation deleted; Profile ▸ Athlete (level,
  DOB, bodyweight, editable HR zones); Analytics ▸ Progress hosts the
  progression review; Today has a Suggestions card (`GET /health/matches/
  suggestions`, dismiss, review through `WorkoutDetailView`) and a "Generate a
  Program" empty-state button; `ContentView` routes through
  `router.show(.dashboard)`. Defects fixed: settings-sheet init, debounced
  notes, fatigue 1–5, stable sheet identity, check-in notes sent, undo-complete
  through the new `DELETE /api/health/sessions/<key>/completion`, and a visible
  banner on a 409 `stale_revision`. Dead code deleted: `LogView.swift`,
  `DevicesView.swift`, `SyncStatusView.swift`, `ProgramStore.swift`, the stale
  `ios/TrainingCompanionWatch/` folder, and the watch's unreferenced
  `SettingsView` / `SessionOverviewView`.
- *Docs*: `frontend-design.md` §13.2 / §17.8 / §17.9, `ios/docs/design-system.md`
  §6.13, `ios/README.md` rewritten, `CLAUDE.md` updated.

**Functionality & IA review, P1 tranche (2026-10-01)** — the five findings
that were wrong data or let wrong data in, from `information-architecture.md`:

- The iOS builder could not generate a program: step 1 fetched `GET /api/goals`,
  removed on 2026-04-25 (`d079ace`), so the grid never populated and Next stayed
  disabled — for five months. It now picks a methodology from
  `GET /api/philosophies` with a detail sheet per card; the settings sheet's
  picker, the Today header's goal name and `GenerateProgramRequest.philosophyId`
  follow. The settings sheet also got its title and Cancel button, which were
  attached to the `NavigationStack` instead of its content and never rendered.
- iOS PRs were silently lost: Benchmarks appended to `profile.performanceLogs`
  and sent it with the profile, whose server whitelist drops the key. They go
  through `POST /api/health/performance` now, then re-read the series.
- The web could not log rounds, minutes or kilometres: `OutcomeLogger` was
  written in `2e84772` and never mounted. `ExerciseRow` dispatches on
  `slot_type` through `lib/outcomeFields.ts`; `ExerciseRow.test.tsx` pins it.
- Server match suggestions (Garmin webhook, iOS relay) were written and shown
  nowhere. `HealthDataProvider` merges `GET /api/health/matches/suggestions`
  into `bioStore.pendingMatches`; a Home card and an Import ▸ Suggestions tab
  (`SuggestionRow`) let the athlete review or dismiss; `lib/sessionKeys.ts` and
  `lib/activityType.ts` are the first shared helpers of item 12.
- Six unauthenticated YAML-writing authoring routes and a Dev Lab in end-user
  navigation: the routes require `require_auth` + `AUTHORING_ENABLED`
  (`_authoring_enabled()` in `api.py`); Dev Lab's route and nav entry exist only
  in dev builds (`src/lib/featureFlags.ts`, `VITE_DEVLAB=1` to opt a production
  build in).

**Build phases 0–8** (original roadmap): source extraction, schemas, data
population, logic design, MVP generator, validation, KB-only strength
archetypes, exercise variety scoring, methodology review, phase automation from
an event date.

**From `next_features.md`**: multi-goal blending (`philosophy_ids` with
weights); granular equipment picker (grouped checkboxes, profile quick-picks);
carries filter and week-navigation bugs; `ProgramOverview` with phase prose and
volume progression; custom injury flags merged at the API boundary; the
Philosophies page, since grown into the Explore tab; Cell standards exposed.

**From `model-generalization-gaps.md`**: modality drop-in via YAML; exercise
`starting_load_kg` and `weekly_increment_kg`; movement-pattern aliases in
`data/commons/movement_patterns.yaml`; the philosophy endpoint and analytics
spec description.

**From `programming-improvements.md`**: phase-aware `sessions_per_week` (each
Uphill phase is its own framework); archetype leakage across methodologies
(solved structurally by package provenance, `self_contained: true` on all 11);
long-run differentiation (`long_zone_2`, `long_mountain_day`); framework and
goal modality alignment (`check_provenance.py --coverage`).

**From `frontend-fix-plan.md`**: FIX-1 (WCAG AA light-mode text, with a
contrast regression guard in CI), FIX-2 (reduced motion), FIX-3 (theme-aware
basemap), FIX-4 (one HR-zone colour source), FIX-7 (page transitions), FIX-8
(accessible names on icon buttons).

**From `ios/docs/phone-app-plan.md`**: the Today, Program and Profile tabs,
`SessionDetailView` shared between Today and Program, the builder sheet, the
bio check-in, pull-to-refresh and background refresh, and the Apple Health
relay. Its Library tab, phone session logging and notifications are under
*Later*; its four-tab structure is superseded by `information-architecture.md`.

**iOS tests**: `TrainingCompanionTests` is a real unit-test target as of
2026-09-30, hosted by the app, backed by a synchronized folder so new test
files need no project edit, and wired into the shared scheme's test action.
`ios/run_tests.sh` runs it; all 22 tests pass. Two of the three pre-existing
files had drifted: `UserProgramSavePayload` had gained `baseRevision`, and every
test that let an `AppState` go out of scope from a synchronous test method
aborted in the Swift runtime's isolated-deinit path (Xcode 26.2). Those tests
are `async` now, with the reason in the file.

**Watch and iOS**: the full watch bio and GPS pipeline — `CLLocationManager`
and `HKWorkoutRouteBuilder` on the watch, HR sample arrays, per-set
`startOffset`, `transferFile` for large payloads, `exercise_timeline` on the
server (its production column only arrived on 2026-10-04, see Session logs);
watch modality colours match `modalityColors.ts`; program history on
the Program tab; `AppAnimation`, `AppHaptics`, `AppMetrics`, `appTabStyle()`,
`AppSubTabs`.

**Dependabot**: the 64 open alerts on 2026-09-30 (29 high) were all in
`frontend/package-lock.json`, sixteen packages, every one fixable inside the
ranges `package.json` already declared. Cleared by a lockfile-only update;
`npm audit` reports zero. Of the runtime-scoped ones, only React Router's
open redirect through a backslash in `<Link>` and `useNavigate` was reachable
from a browser SPA; `ws`, `form-data` and `follow-redirects` are the Node
adapters of Supabase and axios and never ship in the bundle.

**Program history**: migrations 005 and 006 applied to production; archiving on
read and write; the union matcher index; `session_uid` on every match writer.
The backfill was run in dry-run mode against production on 2026-09-30 and
attributed nothing, correctly: all 46 matches and 46 logs belong to one athlete
and are dated 2026-03-29 to 2026-06-10, while that athlete's only surviving
program starts 2026-09-21. The blocks they belonged to were overwritten before
history existed and are unrecoverable; the script refuses to fabricate them. Those
rows keep working through the legacy key path, and `need merging` is 0, so 006
being applied first cost nothing. Nothing further to do.
