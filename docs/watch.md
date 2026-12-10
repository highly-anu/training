# Watches

Two watch apps run the same sessions: the Garmin Connect IQ app (`garmin/`) and the
Apple Watch app (`ios/TrainingCompanionWatch Watch App/`, relayed by the phone). This
document is how they are kept in step: the contract they share, the rule for a new
watch feature, and where each one stands. The ranked work is `docs/roadmap.md`
item 14; the Garmin layout and the add-a-philosophy walk-through are
`garmin/TrainingCompanionCIQ/README.md`.

## The rule

**A watch feature lands with its server key and both watches, in one branch**
(`watch/<feature>`). If one watch has to follow later, its row below says *pending*
and names the roadmap item. Platform-native work (the table's last section) is the
only exception.

**The phone is the third reader** (since 2026-11-11). Its workout player
(`WorkoutPlayerView`, design-system §6.44) runs a session on the Apple Watch's engine
(`WorkoutSessionState`, compiled into both apps) from the same payload, for an athlete who
records with a band and reads the steps on the phone. A step feature that changes the
engine or the screens reaches it for free; one that needs the phone's own view gets its
cell in the *Phone* column, *pending* when it follows. The phone keeps no heart rate.

## One contract

`GET /api/user/today-session?date=<watch's day>&spec=1&week=1` is what a watch reads
(`api.today_session`, `encode_watch_session`, `_encode_watch_exercise`). The Garmin
calls it with its `ciqdev_` token; the phone calls it for the Apple Watch and forwards
the body unchanged over WatchConnectivity (`WatchDayMessage`), and the watch decodes it
(`WatchDay`). The phone keeps no day logic of its own.

- A new feature starts as a payload key, pinned in `test_today_session.py` or
  `test_watch_spec.py`. `?spec=` only adds keys; a build that does not know one ignores it.
- **The server writes the words and the numbers** — `loadDescription`, `last`,
  `standard`, `progress.headline`, `tomorrow`. Neither watch formats what the server can.
- **A step exists only where a slot does**, and a clock runs only where the slot's type
  has one. A package that writes "warm up five minutes first" in a note has told the
  athlete and no screen: `tools/print_watch_steps.py <package>` prints every session as
  the watches get it with what it writes only in words (`src/prose_structure.py`), and
  `test_watch_coverage.py` holds the count.
- Uploads go through the same two routes from both watches: `POST /health/workouts`
  and `PUT /health/sessions/<key>`, keyed by exercise id (`garmin/core/source/engine/Wire.mc`,
  `ios/TrainingCompanion/WatchUpload.swift`). The Apple Watch hands its session to the phone
  live while the phone is reachable; the phone stores it and answers `stored`, and only
  without that answer is the copy queued (`WatchUploadMessage`). Queued alone, a workout
  reached the server whenever the system delivered it — between simulators, never.

## The phone follows a watch's workout

Starting a session on either watch starts it on the phone too, when the phone is in range
(since 2026-12-04). The watch stays the one that runs and records it; the phone shows the
same step and clocks. Both watches say where the workout stands in **one shape**
(`src/live_workout.py`, `ios/TrainingCompanion/WorkoutLive.swift`, `Wire.live` on the
Garmin): the step, the sets and rounds done on it, what each running clock read, and when
(`at`). The phone plays it on its own copy of the engine (`WorkoutSessionState.follow`), which
counts the seconds on, so a watch sends a state **when the workout moves** — a step, a set,
a round counted, a rest, a clock started, pause, the end — never for a second of a clock.

- **Apple Watch → phone**: `LiveWorkoutMessage` over WatchConnectivity (`sendMessage`, which
  wakes the phone's app; nothing is queued for a phone out of range). The phone's Pause and
  Resume go back the same way and are answered with the state after them; the phone asks
  where a workout stands when its app comes to the front (`live_request`).
- **Garmin → server → phone**: `PUT /api/user/live-workout` with the watch's device token
  (it is in `auth.DEVICE_ROUTES`), also every two minutes while nothing moves — a long run
  is one step, and the server drops a workout silent for ten. The phone reads
  `GET /api/user/live-workout` when its app opens, every 20 s while it is open and every 5 s
  while it follows one. Nothing can wake a closed app (there is no push), and the Garmin
  hears nothing back: a Garmin's workout cannot be paused from the phone. An interval's
  rounds turn on the clock, so the Garmin sends them only where a rest ends on heart rate,
  which the phone cannot see.
- **The state is kept in the API's process**, never in the database: it is worth seconds,
  and a phone that follows asks for it every few. One more thing that assumes one process.
- **The phone's own workout comes first**: with a workout kept by the player, a watch's is
  not followed. The follower logs nothing — the watch's upload is the one log.
- `data/live_workout_fixture.json` is the shape's contract: `test_live_workout.py`
  validates every state, `LiveWorkoutTests` follows each one and checks an engine's own
  state followed by another stands where the first does; the Garmin's is
  `WireTests.mc` (`theLiveStateSaysWhereTheWorkoutStands`).
- A Live Activity is started only while the app is in front (ActivityKit's rule): a phone
  woken behind the Lock Screen follows at once and shows it from the next time it is opened.
  Mirroring the HealthKit session to the phone would lift that; it is not built.

## One vocabulary

`data/commons/watch_vocabulary.json` lists the templates, fields, title parts, lines,
LAP actions and behaviours; each package's `watch.yaml` picks from it and
`src/watch_spec.py` resolves it into the payload's `screens`. Nothing in either
watch's renderer names a philosophy or an archetype (`garmin/tools/check_core_neutral.py`).

A package keys a screen by archetype and slot (`archetypes.<id>.slots.<role>`) or, for
any session, by the step's stored role (`roles.<role>`): a training contract's steps are
`<module id>_<block role>`, a composed day's `warm_up__<id>__<role>`, and a module that
shares another's day rides in that module's archetype. A `watch.yaml` entry no generated
session reaches fails `test_watch_coverage.py`.

An id is added to the JSON and implemented on both watches in the same change. The
Garmin's renderer is `garmin/core/source/spec/SpecRenderer.mc` (with `Vocab.mc`
generated by `garmin/tools/gen_vocab.py`); the Apple Watch's is `ios/TrainingCompanion/WatchSpecText.swift`,
over `WatchVocab.swift` (generated by the same tool), whose switches are exhaustive: an id
added to the JSON does not build until the Apple Watch draws it. `Views/StepPageView.swift`
draws every step with it (design-system §9.6).

## What they record

Each template in `watch_vocabulary.json` says what a step on it sends the server
(`records`, in the analytics' need ids: `sets` and `rpe` for sets, `hold`, `rounds` for
the round-counting screens and an `interval`'s finished rounds, `minutes` for a for-time
clock, a `timed` block's and an interval's seconds, `km` for distance), and
`capture.session` what every session sends (the log, the heart rate, the minutes). It is
what both watches send — `Wire.mc` on the Garmin, `WorkoutSessionState` and `WatchUpload`
on the Apple Watch — so a template that starts recording something changes on both and
here. A test step also asks for its standard's result at the end, whatever its template.

What a step's screen cannot see the athlete enters at the end: `capture.asked` lists the
outcome fields a watch asks for (`reps` today), and with `?spec=1` each step whose slot
logs one its screen does not record carries it as `logs` (`src/outcome_fields.py`, from
`data/commons/outcome_fields.yaml`, the table the web and the phone log from). A timed
kettlebell set logs `["reps"]`: its reps over its seconds are Wildman's cadence. The
Garmin's Results menu (Save) and the Apple Watch's completion screen list those steps
after the tests; the count goes up as the step's one set (`repsActual`). An interval left
mid-work counts the rounds whose work was done (`intervalRoundsDone` on both).

The scorecard reads a methodology's lead measure against it, a step's `logs` included
(X3, `tools/evaluate_packages.py`): since 2026-10-31 every package's lead is recorded on
the wrist but CrossFit's standards, which are recorded only where a session tests them.
Until then Wildman's were not — rounds in an EMOM and cadence in a timed set ran on
screens that recorded only the step's window, and the athlete logged them on the phone.

## Where they stand

As of 2026-10-18. *Server* is the payload key; *—* means the server has no part.

| Feature | Server | Garmin | Apple Watch | Phone (player) |
|---|---|---|---|---|
| Today's sessions | `sessions` | yes | yes — the day relayed as it is | any day of the program (`date=` from the session sheet), picked by `sessionId` |
| Screens by template (package `watch.yaml`) | `screens`, `screen` | yes | yes — the same data page (`StepPageView`) | yes — the same specs at a phone's size (`PlayerStepView`) |
| Done today, on any device | `completed` | yes | yes | — (Start workout leaves a done session's sheet) |
| Last time per exercise | `last` | yes | yes | yes, under the step and in the step list |
| A temporary change's stand-in says so | `standInFor` on the session (only a stand-in carries it) | "· stand-in" after the minutes in the Workouts menu (built, not yet seen on a watch) | "· stand-in" after the minutes on the Today row and the day-ahead row | "Stand-in for …" under the name on Today's card; the widget's line |
| A package's own modality: its label, colour and icon | `modalityDisplay` (only on a session whose modality the commons lack) | its colour (`Theme.servedColour`: the session's accent where its package names none, the glance and tomorrow too); the session's name, never a modality's label | yes — remembered from the relayed day (`ClientVocab.remember`), the complication too | yes — also from `/api/modalities` |
| A package's own modality: what the recording is | `modalityDisplay.family` | an aerobic or durability family that moves records as a run with GPS (`isCardioSession`); the sub-sport by family | `WatchActivityKind.of`: aerobic a run, durability a hike (both outdoor), skill flexibility, intervals cross training, else strength | — (the phone records nothing) |
| Test step: best and the next level, Save results / Not a test | `standard` | yes | yes | yes: the completion screen's Results, Save results / Not a test |
| Week progress | `progress.week` | glance, Progress page | This Week count, complication ring | — (Today has it) |
| Programme %, headline, trend | `progress.program`, `.headline` | Progress page | Progress page (Today ▸ Progress) | — (Analytics has it) |
| Week ahead | `days` (`week=1`) | Week menu | Week page: days → sessions → steps | — (Program ▸ Calendar) |
| Tomorrow on a rest day | `tomorrow` | yes | yes, and once the day's sessions are done | — |
| Readiness | `readiness` | ring | dot and score | — (Today has it) |
| Program not started yet | `status`, `startsOn` | not checked | "Starts Mon 20 Oct" | — |
| Max HR for the zone alerts | `maxHR` | — (the watch's own zones) | yes | — (no heart rate: the band records) |
| Sync failure in words | — | yes | Sync row: "ok 07:41" / "failed 07:41 · No phone" (`WatchListText`) | Not saved — try again (the workout is kept) |
| Edit set before, next and after; pace | — | yes | Set Next and Edit Set (commands page, carried forward); pace edit and the pre-start plan pending | the set logger after Complete set: reps, kg, RPE, prefilled |
| Metronome | `targetRpm`, `metronome_rpm` | yes | yes: a haptic beat while paced, switched on the commands page | pending |
| Summary pages | `watch.summary.pages` | yes: after "Saving" / "Activity Saved", a list (Done, All Stats and a row per page with its number) opens the loop | summary, heart rate (it carries the zones, so `hr_zones` draws it once), exercises; training effect and training status are the Garmin's own | the completion screen: summary, steps |
| Lead-in "Work in 3, 2, 1, go" before work on a clock (a rest's last seconds, a rest-less interval's; after Start with Countdown Start) and its settings | — (`cues.lead_in` in the vocabulary) | tones you pick (Settings ▸ Lead-in Tones) and a vibration; Settings: Tones, Vibration, Lead-in, Countdown Start (also in Garmin Connect Mobile) | a click on each count, the start haptic on the go, spoken with Voice on; Settings on the Today list: Lead-in, Countdown Start, Voice | a tone and a tap on each count, spoken with Voice on; Settings ▸ Workout: Count in before work, Count in after Start, Voice |
| Hand switch | `switchAtSec` (slot `switch_at_sec`: the pentathlon test's five events at 3:00) | in a timed block (1.7.0) and an interval's work: Left/Right, a Switch hands alert | the same, with the turn haptic for the new hand | the same (the shared engine), a tone with the tap |
| Rest that ends on heart rate | `restUntilHr` in bpm (slot `rest_until_hr_pct` × max HR: Wildman's anti-glycolytic sets, Uphill's hill repeats) | the interval's rest ends 5 s under it; HR TO and the time so far | the same (`WatchCues.RestGate`); the rest screen's "still recovering" guess is gone | its cap: "until HR < n" shown, no reading |
| A round's movements and their reps, a rep scheme | `repsPerRound`, `repScheme` (slot `rep_scheme`: Fran's [21, 15, 9]) | a row a movement under the rule (`SpecRenderer.roundRows`, `ExerciseScreen.drawRoundRows`): the step's own movement, then the folded ones, this round's reps right-aligned in a column; four rows, past four "+ n more"; "21-15-9 for time" in the step lists | a row a movement (`WatchSpecText.roundRows`), every one (the page scrolls); a for-time piece's movements fold into its round, as the Garmin's always did | the same rows, larger |
| Session icon (its main exercise, in its modality's colour) | `icon` (src/session_icon.py; also on `tomorrow`) | the session hero, activity header and summary: `Icons.forSession` (`cat_kettlebell`), else the archetype category's | the session list (`SessionIcon`, the `kettlebell` symbol in the watch's catalog), the complication; else the modality's | — (the session sheet has it) |
| An interval's count | `repsPerRound`, `eachSide` (a contract block's `each_side`) | the coming work says it: "1:00  5 reps", "1:00  5 each side" (`interval_next`) | the same | the same |
| Double bells | `bells` (exercises.yaml) | 2x24 and both bells in the volume | the same; neither watch reads it off the id any more | the same |
| Upload: sets by id, rounds, clock, distance | — | `Wire.mc` | `WatchUpload` | `WorkoutPlayerModel.sessionLog` → `PUT /health/sessions/by-uid/<sessionUid>`, `source: phone`, step windows with `startAt`/`endAt` |
| Interval rounds, timed seconds; reps counted at the end | `logs` | `noteStepEnd`, Results menu | `stepLeft`, completion screen | the completion screen |
| An interval's new round is shown as it begins | — | a 3 s "Work n/N" alert when the work is a minute or longer (`StepAlertView`) | "Round n" over the buttons for 2 s; the lead-in word counts a rest-less minute out | a band "ROUND n" across the step; the clock leads the page in a ring that empties with the round (`PlayerStepView`) |
| Pause the whole workout (every clock, the session's time) | — | START: the red Paused menu (Resume / Save / Discard), the recording held with it | pause.fill on every page and in a rest, Pause on the commands page; `WorkoutPausedView` (Resume, End Session); the HealthKit session paused with the engine, and the watch's own pause (both buttons) holds the engine too | Pause on every step and rest, `PlayerPausedView`, the Live Activity's Pause / Resume (`pauseWorkout`) |
| A workout started on the watch is followed on the phone | `PUT` / `GET /api/user/live-workout` (the Garmin's path; kept in the process) | its state to the server at each move and every two minutes (`Wire.live`, `sendLiveIfMoved`); the phone follows while its app is open, and cannot pause it | its state to the phone at each move over WatchConnectivity, which wakes the app (`WorkoutManager.liveState`); takes the phone's Pause and Resume | `WorkoutFollower`: the tab bar's accessory and `WorkoutFollowView` on the player's own views; a Live Activity for an Apple Watch's workout |
| An alternating interval names each round's movement (Option C) | `alternateName` | `roundName` | `WatchSpecText.roundName` | the same |
| Where a step sits: warm-up, finisher, cool-down | `stage` on a step off the main work, `stageLabels` once a session (`session_blocks.step_stages`) | *pending* (roadmap 26) | *pending* (roadmap 26) | *pending* (roadmap 26) |
| An interval whose rounds are several movements | the movements folded into the interval's `focus` ("2 Clean · 1 Press · 3 Front squat"), its lines `focus` | yes — the served line | yes — the served line | yes — the served line |
| A step's note while it runs | `coachingCue`, `loadNote` | *pending* (roadmap 26): never drawn | *pending*: listed before the start only | behind Notes |
| A rest between the rounds of a rounds or for-time piece | `round_rest_sec` in the load; no key yet | *pending* (roadmap 26) | *pending* | *pending* |
| Rounds of blocks (Fight Gone Bad, Murph): every round a step | the server writes the rounds out (`src/repeats.unroll`): each step `round`, `rounds`, `repeatId`, "Round 2 of 3" in its `focus` | yes — the served steps and line | yes — the served steps and line | yes; offline, `WatchRepeats.unroll` over the stored program (`data/repeat_unroll_fixture.json`) |
| A rest after a step (between rounds of blocks, a block's rest after it) | `restAfterSec` | `nextExercise` rests once before moving on (after a last set, the longer of the two) | `restAfterStep`: a rest that leads on; a timed step after it starts by itself | the same engine; the Live Activity's forecast includes it |
| A result a round (the same exercise in several rounds) | — (each round its own step) | kept by `WorkoutController.logKey` ("Wall ball#2"), merged by `Wire.exercises`: a set a round, seconds summed | kept by `WatchExercise.logKey`, merged by `WatchLogKey.merged` in `WatchUpload` | the same; the log forms ask a station's reps a round (web `OutcomeLogger`, phone `SessionLogForm`) |
| An AMRAP of one movement, max reps | `maxReps`; its screen the timed template's, `logs: ["reps"]` (`watch_spec.step_type`) | yes — a countdown, the reps asked at the end | yes | yes |
| A superset's sets alternating | — (`group` is not sent) | *pending* (roadmap 26) | *pending* | *pending* |
| Session icons beyond the kettlebell | `GET /api/icons` (paths on a 100 box) | its category bitmap | *pending* (roadmap 26): the modality's icon | *pending*: the modality's icon |
| **Native, not shared** | | glance (64 KB; Next up or Day bar, `glanceStyle`; a press opens Today), wellness posting, pairing QR | HealthKit workout and route, complication, overtime prompt | Live Activity and lock-screen cues, resume after a relaunch, the stored program when offline |

## Tests

| What | Server | Garmin | Apple Watch |
|---|---|---|---|
| Payload | `test_today_session.py`, `test_watch_spec.py`, `test_last_time.py` | — | `WatchDayTests` on `data/watch_day_fixture.json` (route-written) and the demo sessions |
| Generated files current | `test_watch_spec.py` (`gen_vocab --check`, `check_core_neutral`) | — | — |
| Rendering | — | `SpecFixtures.mc` on `data/watch_fixtures.json` (`build.sh --test`, simulator open) | `WatchSpecTests` on the same file |
| Lead-in rule | — | `CuesTests.mc` | `WatchStepsTests.testTheLeadInTicksThreeThenGoes` |
| Upload shape | — | `WireTests.mc` | `WatchUploadTests` |
| Engine, clock, forecast (both Apple apps) | — | — | `WorkoutEngineTests`, `WorkoutLockScreenTests` (the phone's lock screen) |
| The live state the phone follows | `test_live_workout.py` | `WireTests.mc` | `LiveWorkoutTests` on `data/live_workout_fixture.json` |

`data/watch_fixtures.json` is the screens' contract: a server-shaped exercise, its spec
and the engine's state in; the title, the two fields, the gauge field, the two lines and
what LAP does out. `WatchSpecTests` runs it through `WatchSpecText` and checks every
vocabulary id is drawn by some case; `garmin/tools/gen_spec_fixtures.py` turns it into
`garmin/core/test/SpecFixtures.mc`, which runs it through `SpecRenderer`. Change a screen
in the JSON, never in one renderer. Swift logic the tests should reach goes in a file
both the app and the watch compile (the watch target's membership exceptions:
`WatchModels.swift`, `WatchVocab.swift`, `WatchSpecText.swift`, and the engine:
`WorkoutSessionState.swift` with `+Page` and `+Clock`, `WorkoutCues.swift`, `WorkoutLive.swift`). The engine
never touches a device: its cues go through `WorkoutCueOutput` (`WatchCueOutput` on the
wrist, `PhoneCueOutput` on the phone), its clock is `tick`/`catchUp(to:)` (a locked
phone's seconds caught up silently), and `forecast` says what the clock will do next —
`WorkoutEngineTests` drives every template on a simulated clock.

## Releases

The phone answers a watch's sync request in the reply (`sendMessage` with a reply
handler) and queues the same day with `transferUserInfo`; the watch says *iPhone
unreachable* only when `isReachable` is false.

The Apple Watch app is embedded in the phone app: `./ios/archive.sh` gives the watch
app and both widget extensions the phone's version and build, and one TestFlight
upload carries all four. On the tester's devices:

- TestFlight ▸ Training Companion ▸ *Automatic Updates* on, and the Watch app ▸
  General ▸ *Automatic App Install* on — then a phone update carries the watch app.
- If the watch app is missing, the phone says so (Settings ▸ Connections ▸ Apple Watch:
  *App not installed*); install it from the Watch app ▸ My Watch ▸ Available Apps.
- Up to 1.18.0 the watch listed the app as "TrainingCompanionWatch" (its display name),
  easy to miss when looking for Training Companion.

The Garmin app's version is `garmin/VERSION` (MAJOR.MINOR.PATCH, as `ios/VERSION`). The
manifest has none: it is typed into the store's upload form, which `build.sh --release`
(and `--demo`: the demo shares the app id and the sequence) prints with its tag,
`ciq-v<VERSION>`. A feature counts as shipped when both watches' releases carry it —
`ios-v…` and `ciq-v…`.
