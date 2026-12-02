# Temporary changes

A constraint that holds for a period inside one program: travelling with one kettlebell for
two weeks, resting a wrist for ten days, three training days instead of five until the
holidays are over. The program stays the same program — its block, its links and logs, its
own constraints — and goes back to its own plan when the period ends.

`src/temporary_change.py` (pure) · routes in `api.py` · `test_temporary_change.py`.

## The model

```
currentProgram.constraints          what the program was built for — never touched
currentProgram.temporary_changes    [{id, from, until | null, changes, stand_ins, created_at}]
session.temporary = <id>            a session the period wrote
session.stands_in_for = {archetype_id, name}   the athlete's pick for one the method cannot run
```

- `changes` may hold `equipment` (the whole set for the period, so it can take away or add),
  `injury_flags`, `days_per_week`, `session_time_minutes`. Level is not a temporary change.
- `until: null` is "until I end it". A period lasts at most 12 weeks and starts today or later.
- One live change at a time (a second that overlaps answers 409).
- All of it is outside the skeleton hash's inputs except the sessions themselves, and a period
  only ever rewrites days from the athlete's today on, so `record_version` continues the block.

## What happens on apply

1. The rest of the program is generated twice from the period's first week
   (`tail_body`, the server's reading of the clients' `tailResume`): with the program's own
   constraints and with `effective(base, changes)`.
2. `changed_days` — the period's days the two tails plan differently. Comparing the tails,
   not the stored weeks, keeps the athlete's own swaps and generator drift out of it.
3. `splice` writes those days from the period's tail; every other day is the stored one.
4. `unfit_sessions` — stored sessions of the period the method cannot run: all of them when
   the period's tail is refused (with the refusal's first reason), a session its day lost
   though the days a week did not change, one left with a slot nothing fills.
5. For each, the server lists `alternatives`: sessions that fit the period as written, the
   same modality first, then its family's, closest in length (the Add session picker,
   `list_candidates`). The athlete answers each: an alternative, `rest`, or `keep` (only
   where the period has a version of it). Apply answers 422 `choices_needed` until all are.
6. A stand-in replaces the planned session (it counts as planned, not as an extra) and
   carries no contract module, so it earns the method no progress.

`DELETE` ends a change now: its marked days from today on are generated again under the
program's own constraints. `PATCH {until}` extends or shortens one (null: until the athlete
ends it): those days are restored the same way and the period planned again from today for
its new end, in one save, with the answers it already has (422 `choices_needed`, with the
document, when the longer period reaches a session that has none; the body may carry more
`stand_ins`). A period that simply ends needs no write — the days after it are the plan's
own — and the entry stops being served. Several changes may be live as long as their periods
do not meet (409 otherwise).

## A contract after the period

A period that runs a contract module's sessions in another number (a stand-in, a rest day,
fewer days) leaves the stored days after it forecasting from a step the period never
reaches, and `confirmed_state` would stop counting them. On apply, for one contract track
and a period with an end, `_temporary_rebuild_after` writes the days after it again:

1. the period's own sessions are read as done clean — `training_contract.confirmed_state`
   over `confirmation_outcomes`, the athlete's one-tap answer — from the state the period's
   tail was generated from, so a stand-in or a rest day moves nothing on;
2. the rest is generated from the day after under the program's own constraints with that
   state (`module_progression_state`), and every day after the period that no other live
   period covers is taken from it, unmarked;
3. the rebuild's first week usually begins inside the period: the sessions it places there
   are not taken, so the state is first set back by their number (`module_counts`). A
   module with fewer confirmed steps than that has its later sessions numbered from the
   step it is on instead; their loads read that many steps ahead until the next rebuild.

The preview says `after: rebuilt` (once every unfit session is answered),
`rebuild_advised` where it cannot be done (a composition, an open-ended period, a contract
that no longer loads), else `kept`. Progress resumes from what is **confirmed**, as after
any rebuild: sessions behind the athlete that were never logged earn nothing.

## Where it is said

- **Why a session cannot run**: its own reason where it has one (`session_reason`:
  equipment its movements need that the period lacks, a movement a period's injury rules
  out), else the method's (the refusal's first reason: days, minutes).
- **Stand-ins are ranked** by kind (the same modality, then its family's), then by how
  little they load what the days around them load heavily (`recovery_regions`, the day
  before and after in the period as written), then by length; `why` says when one clashes.
- **The watches and widgets** get `standInFor` on a stand-in's session in `today-session`
  (only there, so an older build parses what it parsed): the Apple Watch's Today row, the
  Garmin's Workouts menu and the phone's Today widget say "· stand-in" after the minutes.

## Rebuilds while a period is live

Both clients' tail splices keep the days of a live period exactly as they keep the days
behind the athlete (`spliceRegenerated`, `Regeneration.splice`), and `PUT /user/program`
keeps each stored entry whose sessions the save still holds when the client sends none.

## Known limits

- **A contract after an open-ended period, or in a composition**, is not rebuilt
  (`after: rebuild_advised`): "Preview from this week" once it is over.
- **Loads after a rebuild** read a step or two ahead for a module with almost no confirmed
  progress (above), and a `load_per_exposure` lift's forecast weight counts the sessions the
  rebuild placed inside the period; logged outcomes correct both.
- **A profile change adopted during a period** does not reach the period's own days.
- **Extending on the phone or the web** into a session the method cannot run is refused
  with the way out (end it, add another): only the route takes more answers.
- **`phase_summary`** averages a period into its phase.
- **The Garmin's mark** is built for every device and not yet seen on a watch.
