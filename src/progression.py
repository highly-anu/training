"""Calculate load targets per exercise slot."""
from __future__ import annotations

import math
import os
from functools import lru_cache
from typing import Optional

import yaml

from . import intensities, levels, phases

# Loads come from the exercise YAML: `starting_load_kg` by level and
# `weekly_increment_kg`. The Python tables that used to shadow them are gone —
# every exercise they named carries the fields in its package.
_DEFAULT_INCREMENT_KG = 2.5

# How often a lift is trained a week, which multiplies its weekly increment
# into a linear load: the exercise's `sessions_per_week` in its package, this
# without one (a table here keyed six shared lifts until 2026-10-30).
_DEFAULT_SESSIONS_PER_WEEK = 2

# The progression constants (data/commons/progression.yaml): RPE -> load
# factor against a working weight at RPE 8, and the weekly ramps a framework's
# `progression_defaults` may override for its own weeks.
@lru_cache(maxsize=1)
def _constants() -> dict:
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'data', 'commons', 'progression.yaml')
    with open(path, encoding='utf-8') as fh:
        doc = yaml.safe_load(fh) or {}
    return {'rpe': {int(k): float(v) for k, v in (doc.get('rpe_load_factors') or {}).items()},
            'ramps': {k: float(v) for k, v in (doc.get('ramps') or {}).items()}}


def ramps_for(framework: dict | None) -> dict:
    """The weekly ramps a framework's weeks use: the commons', each overridden
    by its `progression_defaults`."""
    own = ((framework or {}).get('progression_defaults') or {}).get('ramps') or {}
    return {**_constants()['ramps'], **{k: float(v) for k, v in own.items()}}


def _round_kg(kg: float, step: float = 2.5) -> float:
    return round(kg / step) * step


# ---------------------------------------------------------------------------
# Progression model implementations
# ---------------------------------------------------------------------------

def _linear_load(exercise: dict, slot: dict, week: int,
                 level: str, is_deload: bool, deload_keep: float | None = None) -> dict:
    start = (exercise.get('starting_load_kg') or {}).get(level)
    # An increment of 0 is a load that stays put (one bell, one stone): only a
    # missing one takes the default. `or` read 0 as missing, so an athlete with a
    # single 16 kg kettlebell was prescribed 15, 22.5, 30 kg week by week.
    increment = exercise.get('weekly_increment_kg')
    if increment is None:
        increment = _DEFAULT_INCREMENT_KG
    fixed = increment == 0
    sessions_pw = exercise.get('sessions_per_week') or _DEFAULT_SESSIONS_PER_WEEK

    sets = slot.get('sets', 3)
    reps = slot.get('reps', 5)

    if start is None:
        # No predefined starting load — note depends on whether exercise takes external load
        if exercise.get('category') in ('bodyweight', 'mobility', 'skill'):
            note = 'Scale reps to ability.'
        else:
            note = 'Add weight each session. Record your working weight.'
        return {'sets': sets, 'reps': reps, 'load_note': note}

    total_sessions = (week - 1) * sessions_pw
    weight = start + total_sessions * increment

    if is_deload:
        deload_sc = slot.get('scaling', {}) if isinstance(slot.get('scaling'), dict) else {}
        intensity_pct = deload_sc.get('intensity_pct', 0.9)
        vol_mult = deload_sc.get('volume_multiplier', deload_keep if deload_keep is not None else 0.6)
        if not fixed:
            weight = _round_kg(weight * intensity_pct)
        sets = max(1, round(sets * vol_mult))
        load_note = 'Deload — fewer sets' if fixed else 'Deload — reduced intensity'
    elif fixed:
        load_note = 'The same load every week'
    elif week == 1:
        load_note = 'Establish baseline load'
    else:
        inc_str = f'{increment:g}kg'
        load_note = f'+{inc_str} from last session'

    # A load that never moves is the implement's own weight, shown as written (16 kg, not 15).
    return {'sets': sets, 'reps': reps, 'weight_kg': weight if fixed else _round_kg(weight), 'load_note': load_note}


def _rpe_autoregulation(exercise: dict, slot: dict, level: str, is_deload: bool,
                        deload_keep: float | None = None) -> dict:
    sets = slot.get('sets', 3)
    reps = slot.get('reps', 5)
    target_rpe = 6 if is_deload else int(slot.get('rpe_target', 8))
    if is_deload:
        # A deload cuts volume as well as effort, the same share _linear_load
        # keeps (the slot's own scaling first, then the framework's protocol).
        deload_sc = slot.get('scaling', {}) if isinstance(slot.get('scaling'), dict) else {}
        vol_mult = deload_sc.get('volume_multiplier', deload_keep if deload_keep is not None else 0.6)
        sets = max(1, round(sets * vol_mult))
    rir = 10 - target_rpe  # reps in reserve

    base_load = (exercise.get('starting_load_kg') or {}).get(level)

    result: dict = {
        'sets': sets,
        'reps': reps,
        'target_rpe': target_rpe,
        'rir': rir,
    }

    if base_load is not None:
        factor = _constants()['rpe'].get(target_rpe, 1.00)
        result['suggested_weight_kg'] = _round_kg(base_load * factor)
        result['load_note'] = (
            f'RPE {target_rpe} ({rir} RIR) — '
            f'start near {result["suggested_weight_kg"]}kg, adjust by feel'
        )
    else:
        result['load_note'] = (
            f'RPE {target_rpe} ({rir} reps in reserve) — self-regulate load to feel'
        )

    return result


# Canonical intensity token -> (zone_lower, zone_upper, label).
# Archetype slots carry intensity as one of these tokens; everything downstream
# (the watch HR band, the web zone chip) needs a real 1-5 zone range, not the raw
# token. Previously only 'zone2' produced a parseable label, so every Z3/Z4/Z5
# prescription reached the client with no HR bounds at all.
_INTENSITY_ZONES: dict[str, tuple[int, int, str]] = intensities.zones()   # data/commons/intensities.yaml


def zone_band(intensity) -> tuple[Optional[int], Optional[int], Optional[str]]:
    """(lower, upper, label) for an archetype intensity token, or (None, None, token)."""
    if not isinstance(intensity, str):
        return None, None, None
    entry = _INTENSITY_ZONES.get(intensity.strip().lower())
    if entry is None:
        return None, None, intensity
    return entry[0], entry[1], entry[2]


def _kind_adjusted_keep(phase: str, deload_keep: float | None, default: float) -> float:
    """The deload share for time and distance, which the phase kind already caps.

    In a kind that is itself the deload (a taper), `volume_multiplier` has
    already cut a slot's time and distance, and the framework's share is the
    total, not a second cut on top: Uphill's taper kept 0.6 x 0.5 = 30 % where
    its prose says volume drops 40-60 %. Sets, rounds and session length are
    not capped by the kind, so they take the framework's share as it is.
    """
    if deload_keep is None:
        return default
    if phases.kind_flag(phase, 'counts_as_deload'):
        return min(1.0, deload_keep / (phases.volume_multiplier(phase) or 1.0))
    return deload_keep


def _time_to_task(slot: dict, week: int, phase: str, is_deload: bool,
                  max_minutes: int | None = None, deload_keep: float | None = None,
                  ramps: dict | None = None) -> dict:
    # Use slot's duration_minutes if defined, otherwise duration_sec, otherwise default 90 min
    if 'duration_minutes' in slot:
        base_sec = slot['duration_minutes'] * 60
    else:
        base_sec = slot.get('duration_sec', 5400)  # default 90 min

    # The phase kind sets the ceiling (data/commons/phase_kinds.yaml).
    target_sec = int(base_sec * phases.volume_multiplier(phase))

    # The weekly ramp (10 % by default) up to target
    current_sec = min(base_sec * (1 + (week - 1) * (ramps or ramps_for(None))['time']), target_sec)
    if is_deload:
        current_sec *= _kind_adjusted_keep(phase, deload_keep, 0.60)

    minutes = max(1, round(current_sec / 60))
    # Never exceed the athlete's session time limit
    if max_minutes is not None:
        minutes = min(minutes, max_minutes)
    intensity = slot.get('intensity', 'zone2')
    lo, hi, label = zone_band(intensity)
    out = {'duration_minutes': minutes, 'zone_target': label or intensity}
    if slot.get('pack_load_kg') is not None:
        out['pack_load_kg'] = slot['pack_load_kg']
    if lo is not None:
        out['zone_lower'] = lo
        out['zone_upper'] = hi
    return out


def _distance_slot(slot: dict, week: int, level: str, phase: str, is_deload: bool,
                   deload_keep: float | None = None, ramps: dict | None = None) -> dict:
    base_m = slot.get('distance_m', 8000)
    intensity = slot.get('intensity', 'zone2')

    # Short fixed per-set distances (e.g. 40m carry sets) — no scaling
    lo, hi, label = zone_band(intensity)
    pack = slot.get('pack_load_kg')
    if base_m < 500:
        short = {'distance_m': base_m, 'intensity': intensity}
        if pack is not None:
            short['pack_load_kg'] = pack
        if lo is not None:
            short['zone_target'] = label
            short['zone_lower'] = lo
            short['zone_upper'] = hi
        return short

    distance_m = (base_m
                  * levels.distance_multiplier(level)       # data/commons/training_levels.yaml
                  * phases.volume_multiplier(phase)
                  * (1 + (week - 1) * (ramps or ramps_for(None))['distance']))

    if is_deload:
        distance_m *= _kind_adjusted_keep(phase, deload_keep, 0.60)

    out = {'distance_km': round(distance_m / 1000, 1), 'intensity': intensity}
    if pack is not None:
        out['pack_load_kg'] = pack
    if lo is not None:
        out['zone_target'] = label
        out['zone_lower'] = lo
        out['zone_upper'] = hi
    return out


def _gated_rounds(rounds: int, cycle: int, week: int, phase: str | None, is_deload: bool,
                  max_minutes: int | None, deload_keep: float | None, ramps: dict | None = None) -> int:
    """An interval whose rest ends on heart rate is a volume of work, not a
    protocol on the clock (Tabata's 8 x 20s/10s keeps its rounds): its rounds
    follow the phase kind, the weekly ramp, a deload and the session limit as
    the minutes of the timed block it stands for do (_time_to_task), so a
    competition phase still comes down."""
    target = rounds * phases.volume_multiplier(phase)
    current = min(rounds * (1 + (week - 1) * (ramps or ramps_for(None))['time']), target)
    if is_deload:
        current *= _kind_adjusted_keep(phase, deload_keep, 0.60)
    n = max(1, round(current))
    if max_minutes:
        n = max(1, min(n, (max_minutes * 60) // max(1, cycle)))
    return n


def _density_slot(slot: dict, week: int, is_deload: bool, deload_keep: float | None = None,
                  phase: str | None = None, max_minutes: int | None = None, ramps: dict | None = None) -> dict:
    keep = deload_keep if deload_keep is not None else 0.70
    duration_sec = slot.get('duration_sec', slot.get('time_cap_sec', 1200))
    slot_type = slot.get('slot_type', 'amrap')

    # Structured intervals (work_sec/rest_sec) are prescriptions, not something to
    # derive. Tabata is 8 x 20s/10s: `sets` IS the round count and `duration_sec`
    # IS the work period. Collapsing that into rounds = duration/180 destroyed the
    # protocol -- it produced "5 min / 1 round" for a 4-minute 8-round block.
    work_sec = slot.get('work_sec')
    rest_sec = slot.get('rest_sec')
    if work_sec is None and slot_type == 'emom' and slot.get('sets'):
        work_sec = duration_sec          # emom slots carry the work period here

    if work_sec:
        rounds = slot.get('sets') or max(1, round(duration_sec / max(1, work_sec)))
        cycle = work_sec + (rest_sec or 0)
        gated = bool(slot.get('rest_until_hr_pct') and rest_sec)
        if gated:
            rounds = _gated_rounds(rounds, cycle, week, phase, is_deload, max_minutes, deload_keep, ramps)
        elif is_deload:
            rounds = max(1, round(rounds * keep))
        out = {
            'time_minutes': max(1, round((rounds * cycle) / 60)),
            'target_rounds': rounds,
            'work_sec': work_sec,
            'rest_sec': rest_sec or 0,
            'format': slot_type.upper(),
        }
        # A rest that ends on heart rate makes the interval a heart-rate
        # prescription: the work carries its zone, as a timed block does.
        lo, hi, label = zone_band(slot.get('intensity'))
        if gated and lo is not None:
            out.update({'zone_target': label, 'zone_lower': lo, 'zone_upper': hi})
        return out

    base_rounds = max(1, round(duration_sec / 180))
    rounds = base_rounds + max(0, week - 1)

    if is_deload:
        rounds = max(1, round(rounds * keep))
        duration_sec = round(duration_sec * (deload_keep if deload_keep is not None else 0.75))

    return {
        'time_minutes': max(5, round(duration_sec / 60)),
        'target_rounds': rounds,
        'format': slot_type.upper(),
    }


def _skill_slot(slot: dict) -> dict:
    # Honor duration_sec and sets/rest_sec. movement_flow prescribes 3 x 5-min
    # floreio blocks as {sets: 3, duration_sec: 300, rest_sec: 90}; discarding all
    # three rendered it as a single undifferentiated "15 min".
    if 'duration_minutes' in slot:
        minutes = slot['duration_minutes']
    elif 'duration_sec' in slot:
        minutes = max(1, round(slot['duration_sec'] / 60))
    else:
        minutes = 15
    out = {'duration_minutes': minutes, 'focus': 'movement quality over quantity'}
    sets = slot.get('sets')
    if sets and sets > 1:
        out['sets'] = sets
    if slot.get('rest_sec'):
        out['rest_sec'] = slot['rest_sec']
    return out


def written_steps(slot: dict, week: int = 1, is_deload: bool = False) -> int:
    """How many steps of its own `progress` a slot has taken by this week of
    the phase: one every `every_weeks`, none in the first, and a deload week
    takes none (it repeats the week before it)."""
    rule = slot.get('progress') or {}
    behind = max(0, int(week or 1) - 1 - (1 if is_deload else 0))
    return behind // max(1, int(rule.get('every_weeks') or 1))


def written_progress(slot: dict, week: int = 1, is_deload: bool = False,
                     steps: int | None = None) -> tuple[dict, float | None]:
    """A slot as its author wrote it for this week of the phase, and its weight.

    A slot may carry its own numbers and how they move (a session composed by
    hand): `start_kg`, and `progress` — `add_kg`, `add_reps` (with `top_reps`:
    reps climb to the top, then start again with `add_kg` more), `add_sec`
    (a hold, a timed piece), `add_m`, `add_rounds`. The count is the phase's
    weeks (`written_steps`); nothing else scales it. A slot with neither key
    comes back as it is, with no weight."""
    rule = slot.get('progress') or {}
    start = slot.get('start_kg')
    if not rule:
        return slot, (float(start) if start is not None else None)
    # `steps` given: the steps the slot has earned (src/earned_progress.py), not the calendar's.
    steps = written_steps(slot, week, is_deload) if steps is None else max(0, int(steps))
    out = dict(slot)
    add_kg = float(rule.get('add_kg') or 0)
    add_reps = int(rule.get('add_reps') or 0)
    reps = slot.get('reps')
    kg_steps = steps
    if add_reps and isinstance(reps, int) and not isinstance(reps, bool):
        top = rule.get('top_reps')
        if top and top > reps:
            cycle = math.ceil((top - reps) / add_reps) + 1
            kg_steps, at = divmod(steps, cycle)
            out['reps'] = min(reps + at * add_reps, top)
        else:
            out['reps'] = reps + steps * add_reps
            kg_steps = steps if not top else 0
    if rule.get('add_sec'):
        more = steps * int(rule['add_sec'])
        if slot.get('slot_type') == 'static_hold' or 'hold_seconds' in slot:
            out['hold_seconds'] = slot.get('hold_seconds', slot.get('duration_sec', 30)) + more
        elif 'duration_minutes' in slot:
            out['duration_minutes'] = max(1, round(slot['duration_minutes'] + more / 60))
        elif slot.get('duration_sec'):
            out['duration_sec'] = slot['duration_sec'] + more
        elif slot.get('work_sec'):
            out['work_sec'] = slot['work_sec'] + more
    if rule.get('add_m') and slot.get('distance_m'):
        out['distance_m'] = slot['distance_m'] + steps * int(rule['add_m'])
    if rule.get('add_rounds'):
        key = 'rounds' if 'rounds' in slot else 'sets'
        if slot.get(key):
            out[key] = slot[key] + steps * int(rule['add_rounds'])
    weight = None if start is None else round(float(start) + kg_steps * add_kg, 2)
    return out, weight


def _as_written(slot: dict, week: int = 1, is_deload: bool = False, steps: int | None = None) -> dict:
    """The prescription exactly as the source writes it (Horsemen): no weekly
    ramp, no level, phase or deload scaling. The slot's `load` text says what
    to lift — "75% of today's 1RM", "24 kg (53 lb)", "1.25x bodyweight" —
    because the source loads from a max worked up to on the day, fixed
    weights and multiples of bodyweight, none of which the app can compute.
    A slot that writes its own weight and steps (`start_kg`, `progress`) is
    read for the week first (`written_progress`)."""
    slot, weight = written_progress(slot, week, is_deload, steps)
    slot_type = slot.get('slot_type', 'sets_reps')
    minutes = (slot['duration_minutes'] if 'duration_minutes' in slot
               else max(1, round(slot['duration_sec'] / 60)) if slot.get('duration_sec') else None)
    if slot_type == 'sets_reps':
        # No reps written (a stretch "5 rounds") shows the sets alone.
        out: dict = {'sets': slot.get('sets', 1), **({'reps': slot['reps']} if slot.get('reps') else {})}
    elif slot_type == 'static_hold':
        out = {'sets': slot.get('sets', 1),
               'hold_seconds': slot.get('hold_seconds', slot.get('duration_sec', 30))}
    elif slot_type in ('time_domain', 'skill_practice') and 0 < (slot.get('duration_sec') or 60) < 60 \
            and 'duration_minutes' not in slot:
        # A piece under a minute (30 s of GHD sit-ups) is an interval, never
        # "1 min": its seconds, rounds and the rest between them.
        out = {'target_rounds': slot.get('sets') or 1, 'work_sec': slot['duration_sec'],
               'rest_sec': slot.get('rest_sec') or 0}
    elif slot_type in ('time_domain', 'skill_practice') and not minutes:
        # The source leaves the length to the athlete; never invent one.
        out = {'focus': 'length as you choose'}
    elif slot_type in ('time_domain', 'skill_practice'):
        out = {'duration_minutes': minutes}
        if (slot.get('sets') or 1) > 1:
            out['sets'] = slot['sets']
    elif slot_type == 'distance':
        metres = slot.get('distance_m', 400)
        out = {'distance_m': metres} if metres < 1000 else {'distance_km': round(metres / 1000, 2)}
        if (slot.get('sets') or 1) > 1:
            out['sets'] = slot['sets']
    elif slot_type in ('amrap', 'emom') and slot.get('work_sec'):
        rounds = slot.get('sets') or slot.get('rounds') or 1
        cycle = slot['work_sec'] + (slot.get('rest_sec') or 0)
        out = {'target_rounds': rounds, 'work_sec': slot['work_sec'], 'rest_sec': slot.get('rest_sec') or 0,
               'time_minutes': max(1, math.ceil(rounds * cycle / 60)), 'format': slot_type.upper()}
        out.update(round_count(slot))
    elif slot_type == 'amrap' and slot.get('max_reps'):
        # As many reps as possible of one movement (a Fight Gone Bad station):
        # a countdown the watches run as a timed step, scored in reps.
        out = {'time_minutes': minutes or 1, 'duration_minutes': minutes or 1, 'format': 'MAX REPS'}
    elif slot_type in ('amrap', 'emom'):
        out = {'time_minutes': minutes or 10, 'format': slot_type.upper()}
        out.update(_parent_count(slot))
    elif slot_type in ('for_time', 'rounds_for_time'):
        if slot_type == 'rounds_for_time' and slot.get('rest_sec') is not None:
            # Rounds with a written rest between them (even none) are a
            # circuit, never a race: the rest rides in the load (under its own
            # key: `rest_sec` there is an interval's), since the
            # slot does not survive storage (session_blocks reads it).
            out = {'target_rounds': slot.get('rounds', 1), 'round_rest_sec': slot['rest_sec']}
        else:
            out = {'target_rounds': slot.get('rounds', 1), 'format': 'FOR TIME'}
        cap = slot.get('time_cap_sec') or slot.get('duration_sec')
        if cap:
            out['time_minutes'] = max(1, round(cap / 60))
        out.update(_parent_count(slot))
    elif slot_type == 'amrap_movement' and slot.get('distance_m'):
        # A chipper's row or run is metres, not reps (Till U Collapse's 250 m).
        out = {'distance_m': slot['distance_m'], **round_count(slot)}
    elif slot_type == 'amrap_movement' and slot.get('duration_sec') and not round_count(slot):
        out = ({'duration_minutes': round(slot['duration_sec'] / 60)} if slot['duration_sec'] >= 60
               else {'work_sec': slot['duration_sec'], 'target_rounds': 1})
    elif slot_type == 'amrap_movement':
        # No count is the source's (Nicole's max pull-ups, Linda's ladder): its
        # note says how many, never an invented one a round.
        out = round_count(slot)
    else:
        out = {'sets': slot.get('sets', 1), 'reps': slot.get('reps', 1)}
    lo, hi, label = zone_band(slot.get('intensity'))
    if lo is not None and slot_type in ('time_domain', 'distance'):
        out.update(zone_target=label, zone_lower=lo, zone_upper=hi)
    if weight is not None and slot.get('light_share'):
        # A light day (week_template): a share of the week's weight, to the half kilo.
        weight = round(weight * float(slot['light_share']) * 2) / 2
    if weight is not None:
        out['weight_kg'] = int(weight) if float(weight).is_integer() else weight
    if slot.get('load'):
        out['load_note'] = slot['load']
    if slot.get('pack_load_kg') is not None:
        out['pack_load_kg'] = slot['pack_load_kg']
    return out



def round_count(slot: dict) -> dict:
    """A movement's reps a round: the same every round (`reps_per_round`), or
    round by round (`rep_scheme`, Fran's 21-15-9); nothing when the source
    gives none."""
    if slot.get('rep_scheme'):
        return {'rep_scheme': list(slot['rep_scheme'])}
    if slot.get('reps_per_round'):
        return {'reps_per_round': slot['reps_per_round']}
    return {}


def rep_scheme_text(scheme: list) -> str:
    """[21, 15, 9] → "21-15-9", as the sources write it."""
    return '-'.join(str(n) for n in scheme)


def _parent_count(slot: dict) -> dict:
    """What a round's own first movement is (Cindy's 5 pull-ups, a 400 m run):
    the slot that carries the rounds or the minutes is a movement too."""
    out: dict = round_count(slot)
    if slot.get('distance_m'):
        out['distance_km'] = round(slot['distance_m'] / 1000, 2)
    return out

# ---------------------------------------------------------------------------
# Public dispatcher
# ---------------------------------------------------------------------------

def calculate_load(
    exercise: dict,
    slot: dict,
    progression_model: str,
    week_number: int,
    phase: str,
    training_level: str,
    is_deload: bool,
    session_time_minutes: int | None = None,
    deload_keep: float | None = None,
    ramps: dict | None = None,
    level_policy: dict | None = None,
    sex: str | None = None,
    written_week: int | None = None,
    earned_steps: int | None = None,
) -> dict:
    """Calculate the load prescription for one exercise in one slot.

    `deload_keep` is the framework's `deload_protocol.volume_reduction_pct`,
    the share of volume a deload week keeps; None keeps the model defaults
    (0.6 of time, distance and sets, 0.7 of rounds). An archetype's own
    `scaling.deload.volume_multiplier` still wins for its sets. `ramps` are
    the week's framework's (`ramps_for`); None takes the commons'.
    `level_policy` is the track's (`level_scaling.policy_for`), passed only
    for a slot its archetype lets scale: the written prescription is then
    done at the athlete's share of it (src/level_scaling.py).
    `written_week` is the week a slot's own `progress` counts from when it
    is not the phase's (a framework whose `progression_defaults.written_weeks`
    is `track`: the week of the track, so a step carries into the next phase).
    `earned_steps` gives the steps outright, for a slot that earns them from
    the log (src/earned_progress.py).
    """
    if slot.get('standard'):
        # A test of a standard is a protocol: prescribed exactly as written
        # (src/standard_tests.py), never ramped, levelled or deloaded.
        from src.standard_tests import protocol_load
        return protocol_load(exercise, slot)
    if progression_model == 'as_written':
        load = _as_written(slot, written_week or week_number, is_deload, earned_steps)
    else:
        load = _calculate_load(exercise, slot, progression_model, week_number, phase,
                               training_level, is_deload, session_time_minutes, deload_keep, ramps)
    if level_policy:
        from src.level_scaling import scale_prescription
        bell = 'kettlebell' in ((exercise or {}).get('equipment') or [])
        load = scale_prescription(load, slot, training_level, level_policy, sex, kg_step=4.0 if bell else None)
    rpm = paced_rpm(exercise, slot)
    if rpm is not None and isinstance(load, dict):
        load['target_rpm'] = rpm
    if isinstance(load, dict):
        load.update(watch_cues(slot))
    return load


def paced_rpm(exercise: dict, slot: dict) -> int | None:
    """A paced slot's target RPM: the exercise's competition cap per minute
    (an IKMF pentathlon jerk scores at most 120 in 6 min, so 20). None when the
    slot is not paced or the exercise names no cap — never a made-up default."""
    pace = (exercise or {}).get('competition_pace') if slot.get('paced') else None
    if not pace or not pace.get('max_reps') or not pace.get('minutes'):
        return None
    return round(pace['max_reps'] / pace['minutes'])


def watch_cues(slot: dict) -> dict:
    """What a slot asks of the athlete's watch beyond the load, carried in the
    load because the slot does not survive storage: a hand switch so many
    seconds into the work, an interval rest that ends on heart rate
    (a share of max HR; api._encode_watch_exercise turns it into bpm), an
    AMRAP scored in reps and a rest after the block."""
    out = {}
    if slot.get('switch_at_sec'):
        out['switch_at_sec'] = int(slot['switch_at_sec'])
    if slot.get('rest_until_hr_pct') and slot.get('slot_type') == 'emom' and slot.get('rest_sec'):
        out['rest_until_hr_pct'] = slot['rest_until_hr_pct']
    # An AMRAP scored in reps, and a rest after the block (session_blocks, the
    # watches' restAfterSec).
    if slot.get('max_reps') and slot.get('slot_type') == 'amrap':
        out['max_reps'] = True
    if slot.get('rest_after_sec'):
        out['rest_after_sec'] = int(slot['rest_after_sec'])
    # Rounds of blocks the slot is in (src/repeats.py): what the volume, the
    # blocks and the watches' unrolled steps read on a stored session.
    if isinstance(slot.get('repeat'), dict):
        out['repeat'] = dict(slot['repeat'])
    return out


def _calculate_load(
    exercise: dict,
    slot: dict,
    progression_model: str,
    week_number: int,
    phase: str,
    training_level: str,
    is_deload: bool,
    session_time_minutes: int | None = None,
    deload_keep: float | None = None,
    ramps: dict | None = None,
) -> dict:
    slot_type = slot.get('slot_type', 'sets_reps')

    if slot_type == 'sets_reps':
        if progression_model in ('linear_load', 'volume_block', 'density'):
            return _linear_load(exercise, slot, week_number, training_level, is_deload, deload_keep)
        elif progression_model == 'rpe_autoregulation':
            return _rpe_autoregulation(exercise, slot, training_level, is_deload, deload_keep)
        else:
            sets = slot.get('sets', 3)
            reps = slot.get('reps', 5)
            return {'sets': sets, 'reps': reps}

    elif slot_type == 'time_domain':
        return _time_to_task(slot, week_number, phase, is_deload, session_time_minutes, deload_keep, ramps)

    elif slot_type == 'distance':
        return _distance_slot(slot, week_number, training_level, phase, is_deload, deload_keep, ramps)

    elif slot_type in ('amrap', 'emom'):
        return _density_slot(slot, week_number, is_deload, deload_keep, phase, session_time_minutes, ramps)

    elif slot_type == 'amrap_movement':
        # Component movement within an AMRAP — show reps per round only
        return round_count(slot) or {'reps_per_round': 10}

    elif slot_type in ('for_time', 'rounds_for_time'):
        # Rounds for time is a for-time piece scored by rounds (it fell to the
        # 3x5 default below until 2026-10-31; only as-written slots use it).
        if 'distance_m' in slot:
            return _distance_slot(slot, week_number, training_level, phase, is_deload, deload_keep, ramps)
        return _density_slot(slot, week_number, is_deload, deload_keep, ramps=ramps)

    elif slot_type == 'skill_practice':
        return _skill_slot(slot)

    elif slot_type == 'static_hold':
        # Four of the five static_hold archetypes write duration_sec, not
        # hold_seconds, and were silently falling back to the 30s default.
        duration = slot.get('hold_seconds')
        if duration is None:
            duration = slot.get('duration_sec', 30)
        sets = slot.get('sets', 3)
        return {'sets': sets, 'hold_seconds': duration}

    else:
        return {'sets': slot.get('sets', 3), 'reps': slot.get('reps', 5)}
