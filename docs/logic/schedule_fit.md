# Schedule fit: a program on the days an athlete has

How a method written for one number of days a week runs on another. The code is
`src/schedule_fit.py`; the request key is `constraints.schedule_fit: {mode}`. Roadmap
item 28 has the history; `CLAUDE.md` ▸ Key Engine Behaviors has the rules a change must keep.

## The four cases

| The athlete has | Mode | What happens |
|---|---|---|
| more days than the method's most | any | Never refused. It runs as written on the best spaced of their days and the others rest (`validator.written_days_cap`). |
| more days than a written week trains | `condense` | Every written session, in order, on more days a week, so it ends sooner — **only where the method says it may**. Never with an event date. |
| fewer than its least | `as_written` (absent) | Refused for the days, offering three ways out: more days (the fix), compress, stretch (`alternatives`). |
| fewer | `compress` | The same weeks on fewer days: sessions share a day, and what cannot is cut. |
| fewer | `stretch` | Every written session kept, in order, over more weeks. Never with an event date. |

The program records what was done and what it cost: `schedule_fit: {mode, days, costs:
[{kind, text}], …}`, with the same sentences first in `compromises`.

## Compress

**A templated week** (`week_templates`) folds each day it would drop into a day it keeps, as
one more piece of that day's session (`fold`).

- The host is the kept day with the fewest pieces, the nearest in the week on a tie.
- A day takes at most `MAX_PIECES` (2) of the week's own workouts, never the same category twice.
- A framework may say what it allows: `schedule_fit.compress: {merge: [[a, b], …], never: […]}`.
  No shipped package does, so every merge today is the engine's default — an invention.
- A piece the day's minutes do not hold is left out, as any piece is, and the week says so.

**A contract** takes the composition's cut ladder for one track (`compress_contract`).

1. Modules already share a day where the placement allows; nothing is cut for that.
2. Optional work is left out.
3. While essential sessions outnumber the days: one weekly session off the module that runs most.
4. Otherwise the weekly volume, 20 % a step down to 40 %; then a session again.

A cut that breaks one of the track's own phase rules is undone and never made again. When
no cut is left the track is refused with the fewest days it *can* be compressed into. The
cuts are applied to the contract's data (`composition.derived_contract`) and recorded on the
program (`training_contract.cuts`, `.days`); a reader that checks a stored program against
its contract derives it with `contract_as_run`.

## Stretch

**A templated phase** becomes one ordered run of its written training days (its templates
in order, repeating as the phase does), laid so many a week (`stretch_phase`). The phase's
`weeks`, `week_templates` and tests are the stretched phase's from then on: the generator
swaps the goal's `phase_sequence`, and nothing downstream knows the difference. A track
whose weeks were laid out by hand (`fixed_days`) is never stretched.

**A contract** is stretched after it is built (`relay`). It is generated exactly as written,
on the least days it is written for, and its sessions are laid in order on the athlete's
days, each phase starting a new week. So every session keeps its written loads, deload and
cycle position, and the contract engine is untouched. Each session carries `written: {week,
day}` and the program `written_weeks`; `as_written_view` reads it back for verification.
Every session must fit the shortest day it lands on.

## Condense

The method's recovery is its own business, so the engine infers nothing here. A framework
says the most days its weeks may be condensed onto — `schedule_fit.condense: {max_days}` —
and a track is condensed only when the framework of every one of its phases says so
(`condense_days`: the athlete's days, up to the least any phase allows). **No shipped
package declares it today**, so asked to condense, every shipped track runs as written and
says `CONDENSE_NOT_OFFERED`.

Where it is declared, the laying is stretch's, the other way: a templated phase's training
days in order, more to a week (`stretch_phase(…, condense=True)`); a contract built as
written and re-laid on the allowed days (`relay`). Weeks are counted as for a stretched
program (below), and the program says `schedule_fit: {mode: condense, …, costs: [{kind:
weeks_saved}]}`. Beside an event date it runs as written.

## Counting weeks

A stretched program has two week counts, and the request says which it speaks.

- **A first request counts the method's weeks.** `num_weeks: 12` becomes 21 calendar weeks
  on three days of a six-day method.
- **The program answers** `constraints.schedule_fit: {mode: stretch, counted: calendar,
  days: N}`. A request that sends that back — a rebuild of its rest, a new program from its
  settings — counts the program's own weeks, as counted on `N` days.
- **A rebuild on other days** is re-counted from the days it was counted on (`rebase`): the
  same sessions done, the same sessions left, on the new days. If the days are now enough,
  the rest runs as written and the stored `counted` is dropped.

Clients must send the stored object whole.

## Known limits

- A same-days rebuild of a stretched **contract** program restarts the method's week clock
  at the start of the written week the calendar week falls in. It can lay again up to a
  week of sessions already laid, so deload timing and volume ramps can shift by under one
  written week. Loads follow confirmed progress, so nothing done is prescribed again.
- A stretched contract's length before it is built is an estimate: optional work can add a
  session. Phases built whole show the weeks they took.
- Re-laying a week keeps its order and loses where the source put its hard and easy days;
  recovery spacing is the athlete's days', not the method's.
- A composition's tracks keep their own ladder; `schedule_fit` does not apply to them.
- No shipped method declares `condense`; whether any should is a reading of its source.

## What holds it

- `test_schedule_fit.py` — the fold rules, the ladder on a scripted engine, both stretches
  against the as-written program, rebuilds, and what the review of 2026-12-02 found.
- `tools/check_refusals.py` — every track at every day count below its written days,
  compressed and stretched: never more days than asked, always saying what it cost, and a
  stretched contract equal to the as-written program session for session.
- `GET /api/philosophies/<id>/profile-effects` carries `fit`: per day count, the ways the
  track runs, in words. The phone's builder shows them before the first generate.
