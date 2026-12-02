"""Validate goal + constraints feasibility before generation."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List

from . import levels as _levels, loader, phases, refusals, schedule_fit
from .goals import FrameworkResolutionError
from .scheduler import select_framework


@dataclass
class ValidationResult:
    feasible: bool = True
    errors: List[dict] = field(default_factory=list)
    warnings: List[dict] = field(default_factory=list)
    info: List[dict] = field(default_factory=list)

    # Every entry is a `refusals.reason`: what the athlete chose that it is
    # about (`cause`), the numbers it names and a fix a client can apply.
    def add_error(self, code: str, message: str, suggested_fix: str = None, *,
                  cause: str = 'engine', **more):
        self.errors.append(refusals.reason(code, message, cause=cause, fix=suggested_fix, **more))
        self.feasible = False

    def add_warning(self, code: str, message: str, suggested_fix: str = None, *,
                    cause: str = 'engine', **more):
        self.warnings.append(refusals.reason(code, message, cause=cause, severity='warning',
                                             fix=suggested_fix, **more))

    def add_info(self, code: str, message: str, *, cause: str = 'engine', **more):
        self.info.append(refusals.reason(code, message, cause=cause, severity='info', **more))

    def add(self, entry: dict):
        '''An error an engine answered (already a reason, or `{code, message}`).'''
        entry = refusals.complete(entry)
        if entry not in self.errors:
            self.errors.append(entry)
        self.feasible = False



def validate(
    goal: dict,
    constraints: dict,
    archetypes: list,
    modalities: dict,
    injury_flags_data: dict,
    policy=None,
) -> ValidationResult:
    """Pre-flight feasibility.

    `archetypes` must already be scoped to the policy — pass the same list the
    generator will use, or the two check different libraries.
    """
    result = ValidationResult()
    _check_request(constraints, injury_flags_data, result)
    _check_forced_framework(goal, constraints, result)
    _check_equipment(goal, constraints, archetypes, result)
    _check_days(goal, constraints, result)
    _check_session_time(goal, constraints, archetypes, result)
    _check_injury_conflicts(goal, constraints, modalities, injury_flags_data, result)
    _check_phase(goal, constraints, result)
    _check_schedule(goal, constraints, result)
    _check_coverage(goal, archetypes, policy, result)
    return result


def check_level_coverage(substituted: dict, constraints, archetypes, policy, result):
    """Warn for each modality the generator scheduled as another one
    (`coverage_report.substituted_sessions`, as {replaced: {scheduled as}})
    because no archetype for it is written for the athlete's training level.

    Run after generation, on what was actually substituted: before it, a
    priority the day count drops anyway would be warned about for nothing.
    Wildman's General Practice asks a novice for strength endurance and max
    strength, and both of its archetypes start at intermediate. A warning: the
    substitute is a session of the same method, and whether a novice should do
    the work at all is the methodology's call. A substitution for another
    reason (the phase) is in the compromises; `_check_coverage` reports a
    modality with no archetype at any level.
    """
    level = constraints.get('training_level')
    if not level or not substituted:
        return
    by_modality: dict = {}
    for a in archetypes:
        by_modality.setdefault(a.get('modality'), []).append(a)
    where = policy.describe() if policy is not None else 'the allowed packages'
    for modality in sorted(substituted):
        found = by_modality.get(modality)
        if not found:
            continue
        # An archetype that names no levels is open to every level, as the
        # selector reads it: then the level is not the cause (the phase is).
        if any(not a.get('training_levels') for a in found):
            continue
        levels = {lv for a in found for lv in a['training_levels']}
        if level in levels:
            continue
        name = modality.replace('_', ' ')
        written_for = ', '.join(sorted(levels, key=_levels.rank))
        result.add_warning(
            'LEVEL_COVERAGE_GAP',
            f"No {name} session in {where} is written for a {level} athlete "
            f"(only {written_for}). Those sessions are scheduled as "
            f"{' or '.join(sorted(m.replace('_', ' ') for m in substituted[modality]))} instead.",
            cause='level', have={'training_level': level},
            needs={'training_levels': sorted(levels, key=_levels.rank)},
            suggested_fix=(
                f"Author a {level} {name} archetype, or keep {name} out of the "
                f"framework's sessions at this level."
            ),
        )


def _check_request(constraints, injury_flags_data, result):
    '''Ids the request names that nothing defines. They used to be read as
    nothing at all: an unknown injury flag excluded no movement, and an unknown
    implement served no exercise, without a word.'''
    from . import equipment as _equipment
    known = set(_equipment.ids())
    unknown = sorted(str(e) for e in constraints.get('equipment') or [] if not isinstance(e, str) or e not in known)
    if unknown:
        result.add_warning(
            'UNKNOWN_EQUIPMENT',
            f"The equipment list names {refusals.words(unknown)}, which the app does not know; "
            f"no exercise can use it.", cause='request', have={'equipment': unknown})
    flags = sorted(str(f) for f in constraints.get('injury_flags') or []
                   if not isinstance(f, str) or f not in injury_flags_data)
    if flags:
        result.add_warning(
            'UNKNOWN_INJURY_FLAG',
            f"The injuries name {refusals.words(flags)}, which the app does not know; "
            f"nothing is excluded for it.", cause='request', have={'injury_flags': flags})


def _check_coverage(goal, archetypes, policy, result):
    """Modalities the goal schedules that its packages own no archetype for.

    A warning, not an error: a program missing one modality is still useful, and
    injury_skip already establishes that a blank slot is information rather than
    failure. Only a goal whose top priorities are all uncoverable is infeasible.
    """
    if policy is None or not policy.strict:
        return

    priorities = goal.get('priorities', {})
    if not priorities:
        return

    covered = {a.get('modality') for a in archetypes}
    uncovered = sorted(m for m in priorities if m not in covered)
    if not uncovered:
        return

    where = policy.describe()
    for modality in uncovered:
        result.add_warning(
            'PACKAGE_COVERAGE_GAP',
            f"No {modality.replace('_', ' ')} archetype in {where}. "
            f"Those sessions will be left unfilled rather than taken from "
            f"another philosophy.",
            cause='method',
            suggested_fix=(
                f"Add a {modality} archetype to the package, or declare a "
                f"borrows_from entry covering {modality}."
            ),
        )

    top = sorted(priorities.items(), key=lambda kv: kv[1], reverse=True)[:2]
    if top and all(m in uncovered for m, _ in top):
        result.add_error(
            'PHILOSOPHY_NOT_GENERATABLE',
            f"{where} has no archetype for either of its top priorities "
            f"({', '.join(m for m, _ in top)}).",
            cause='method',
            suggested_fix="Author the missing archetypes or declare borrows_from.",
        )


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_forced_framework(goal, constraints, result):
    forced_id = constraints.get('forced_framework')
    if not forced_id:
        return
    primary_sources = goal.get('primary_sources', [])
    if not primary_sources:
        return  # blended goal — skip ownership check

    owned: set = set()
    fw_sel = goal.get('framework_selection', {})
    if fw_sel.get('default_framework'):
        owned.add(fw_sel['default_framework'])
    for alt in fw_sel.get('alternatives', []):
        # Alternatives are {framework_id, condition} dicts; plain ids are tolerated.
        owned.add(alt['framework_id'] if isinstance(alt, dict) else alt)
    for phase in goal.get('phase_sequence', []):
        if phase.get('framework_id'):
            owned.add(phase['framework_id'])

    if forced_id not in owned:
        phil_id = primary_sources[0]
        result.add_error(
            'FRAMEWORK_PHILOSOPHY_MISMATCH',
            f"Framework '{forced_id}' does not belong to philosophy '{phil_id}'. "
            f"Owned frameworks: {sorted(owned)}.",
            cause='request',
            suggested_fix=f"Remove framework_id or use one of: {sorted(owned)}.",
        )


def _check_equipment(goal, constraints, archetypes, result):
    """Sessions of the top modalities that need equipment the athlete lacks:
    one entry for each set of missing implements, naming the sessions — it
    used to be one a session, dozens for a method read without a barbell."""
    available = set(constraints.get('equipment', []))
    priorities = goal.get('priorities', {})
    top_mods = {m for m, _ in sorted(priorities.items(), key=lambda x: x[1], reverse=True)[:3]}

    scaled: dict = {}
    missing_for: dict = {}
    for arch in archetypes:
        if arch.get('modality') not in top_mods:
            continue
        required = set(arch.get('required_equipment', [])) - {'open_space'}
        missing = tuple(sorted(required - available))
        if not missing:
            continue
        into = scaled if arch.get('scaling', {}).get('equipment_limited') else missing_for
        into.setdefault(missing, []).append(arch['name'])

    def said(names: list) -> str:
        shown = [f"'{n}'" for n in names[:3]]
        return refusals.words(shown + ([f'{len(names) - 3} more'] if len(names) > 3 else []))

    for missing, names in scaled.items():
        result.add_info(
            'EQUIPMENT_SCALED',
            f"{said(names)} {'runs' if len(names) == 1 else 'run'} in the limited-equipment version "
            f"without {refusals.words(refusals.equipment_names(missing))}.",
            cause='equipment', needs={'equipment': list(missing)},
        )
    for missing, names in missing_for.items():
        gear = refusals.words(refusals.equipment_names(missing))
        result.add_warning(
            'EQUIPMENT_MISSING',
            f"{said(names)} {'needs' if len(names) == 1 else 'need'} {gear}, which is not in your equipment. "
            f"{'It is' if len(names) == 1 else 'They are'} passed over while another session fits, "
            f"and held back where none does.",
            f"Add {gear} to your equipment.",
            cause='equipment', needs={'equipment': list(missing), 'sessions': len(names)},
            patch={'equipment_add': list(missing)},
        )


def _phase_frameworks(goal, constraints) -> list:
    """(phase entry, framework) for every phase the program will run, start first.

    Checks used to run against the goal's default framework only, so a phase
    on a different framework (Uphill's taper, say) was never checked at all.
    Without a resolvable start phase this is just the selected framework.
    """
    seq = goal.get('phase_sequence') or []
    try:
        start = phases.resolve_start_phase(
            seq, constraints.get('start_phase'), constraints.get('training_phase'))
    except phases.PhaseResolutionError:
        start = None
    out: list = []
    seen: set = set()
    started = False
    for entry in seq:
        if not started and entry.get('phase_id') != start:
            continue
        started = True
        fid = entry.get('framework_id')
        if not fid or fid in seen:
            continue
        seen.add(fid)
        try:
            out.append((entry, loader.load_framework(fid)))
        except FileNotFoundError:
            continue
    if not out:
        out.append((None, select_framework(goal, constraints)))
    return out


def written_days_floor(goal, constraints) -> int | None:
    """The fewest days a week the program is written for (the start phase's
    framework's `days_per_week_min`, what `_check_days` refuses under)."""
    try:
        fw = _phase_frameworks(goal, constraints)[0][1]
    except FrameworkResolutionError:
        return None
    return (fw.get('applicable_when') or {}).get('days_per_week_min')


def written_days_cap(goal, constraints) -> int | None:
    """The most days a week the program is written for, when the athlete has
    more: the start phase's framework's `applicable_when.days_per_week_max`
    (the framework `_check_days` reads). None when they do not have more."""
    try:
        fw = _phase_frameworks(goal, constraints)[0][1]
    except FrameworkResolutionError:
        return None
    most = (fw.get('applicable_when') or {}).get('days_per_week_max')
    days = constraints.get('days_per_week', 5)
    return most if most and days > most else None


def _check_days(goal, constraints, result):
    try:
        checked = _phase_frameworks(goal, constraints)
    except FrameworkResolutionError as exc:
        result.add_error(
            'FRAMEWORK_UNRESOLVED', str(exc), cause='method',
            suggested_fix="Give the philosophy a track whose phases name a framework_id.",
        )
        return

    days = constraints.get('days_per_week', 5)
    # Later phases on another framework: a warning per phase whose framework
    # does not fit, never an error — the start phase decides feasibility.
    for entry, later in checked[1:]:
        lw = later.get('applicable_when', {})
        lo, hi = lw.get('days_per_week_min', 1), lw.get('days_per_week_max', 7)
        if not (lo <= days <= hi):
            result.add_warning(
                'PHASE_DAYS_MISMATCH',
                f"Phase '{entry.get('name') or entry.get('phase_id')}' runs "
                f"'{later['name']}', which is written for {lo}–{hi} training days a week; you have {days}.",
                cause='days', needs={'days_per_week_min': lo, 'days_per_week_max': hi},
                have={'days_per_week': days},
            )
    fw = checked[0][1]

    applicable = fw.get('applicable_when', {})
    min_days = applicable.get('days_per_week_min', 1)
    max_days = applicable.get('days_per_week_max', 7)

    seq = goal.get('phase_sequence') or []
    contract = goal.get('training_contract')
    level = constraints.get('training_level')
    if days < min_days and schedule_fit.mode(constraints) == 'stretch' and schedule_fit.can_stretch(seq, contract):
        _, cost = (schedule_fit.stretch_contract_phases(seq, contract, min_days, days, level) if contract
                   else schedule_fit.stretch_phases(seq, days))
        result.add_info(
            'DAYS_STRETCHED',
            f"{fw['name']} is written for at least {min_days} training days a week; on your {days} it is "
            f"stretched over more weeks" + (f" ({cost['weeks']} instead of {cost['written_weeks']})." if cost else '.'),
            cause='days', needs={'days_per_week_min': min_days}, have={'days_per_week': days},
        )
    elif days < min_days and schedule_fit.mode(constraints) == 'compress':
        # Asked for: the engine fits it to the days (src/schedule_fit.py) and
        # the program says what that cost, or refuses saying why it cannot.
        result.add_info(
            'DAYS_COMPRESSED',
            f"{fw['name']} is written for at least {min_days} training days a week; it is compressed "
            f"into your {days}.",
            cause='days', needs={'days_per_week_min': min_days}, have={'days_per_week': days},
        )
    elif days < min_days:
        result.add_error(
            'INSUFFICIENT_DAYS',
            f"{fw['name']} needs at least {min_days} training days a week; you have {days}.",
            suggested_fix=f"Train {min_days} days a week.",
            cause='days', needs={'days_per_week_min': min_days}, have={'days_per_week': days},
            patch={'days_per_week': min_days},
            alternatives=[a for a in (schedule_fit.compress_fix(days),
                                      schedule_fit.stretch_fix(seq, days, contract, min_days, level)) if a],
        )
    elif days > max_days and schedule_fit.mode(constraints) == 'condense' \
            and (schedule_fit.condense_days(seq, days) or 0) > max_days:
        # Condensed, as the method allows: the generator lays it on those days.
        result.add_info(
            'DAYS_CONDENSED',
            f"{fw['name']} is written for at most {max_days} training days a week and may be done on "
            f"{schedule_fit.condense_days(seq, days)}: it is condensed, and ends sooner.",
            cause='days', needs={'days_per_week_max': max_days}, have={'days_per_week': days},
        )
    elif days > max_days:
        # More days than the method is written for is not a refusal (it was
        # until 2026-12-02, so Starting Strength refused a five-day athlete):
        # the program runs on its written days, the best spaced of the
        # athlete's, and the others rest (`written_days_cap`, read by the
        # generator).
        result.add_info(
            'EXTRA_DAYS_REST',
            f"{fw['name']} is written for at most {max_days} training days a week; "
            f"it runs as written on the best spaced of your {days} days, and the others stay rest days.",
            cause='days', needs={'days_per_week_max': max_days}, have={'days_per_week': days},
        )
    elif days == min_days:
        result.add_warning(
            'MINIMAL_DAYS',
            f"Running at minimum {min_days} day(s)/week — "
            f"lower-priority modalities will be dropped.",
            cause='days', needs={'days_per_week_min': min_days}, have={'days_per_week': days},
        )

    if schedule_fit.mode(constraints) == 'condense' and schedule_fit.condense_days(seq, days) is None:
        # Asked for and not the method's to give: said, and it runs as written.
        result.add_info(
            'CONDENSE_NOT_OFFERED',
            f"{fw['name']} does not say it may be done on more days a week, so it runs as written.",
            cause='method',
        )

    levels = applicable.get('training_level') or []
    level = constraints.get('training_level', 'intermediate')
    if levels and level not in levels:
        result.add_warning(
            'LEVEL_MISMATCH',
            f"{fw['name']} is written for {refusals.words(list(levels))} athletes; you are {level}.",
            cause='level', needs={'training_levels': list(levels)}, have={'training_level': level},
        )


# Under this a session is refused outright (the schema's own floor is lower).
MIN_SESSION_MINUTES = 20


def _check_session_time(goal, constraints, archetypes, result):
    weekday = constraints.get('weekday_session_minutes')
    weekend = constraints.get('weekend_session_minutes')
    if weekday and weekend:
        # Weighted average: 5 weekday sessions + 2 weekend sessions per week
        session_time = round((weekday * 5 + weekend * 2) / 7)
    else:
        session_time = constraints.get('session_time_minutes', 75)
    if session_time < MIN_SESSION_MINUTES:
        result.add_error(
            'SESSION_TOO_SHORT',
            f"Sessions of {session_time} minutes are too short to train in; "
            f"the least is {MIN_SESSION_MINUTES}.",
            suggested_fix=f"Give each session at least {MIN_SESSION_MINUTES} minutes.",
            cause='minutes', needs={'session_time_minutes': MIN_SESSION_MINUTES},
            have={'session_time_minutes': session_time},
            patch={'session_time_minutes': MIN_SESSION_MINUTES},
        )
        return

    priorities = goal.get('priorities', {})
    top_mods = {m for m, _ in sorted(priorities.items(), key=lambda x: x[1], reverse=True)[:2]}
    relevant = [a for a in archetypes if a.get('modality') in top_mods]
    if not relevant:
        return

    min_duration = min(a.get('duration_estimate_minutes', 60) for a in relevant)
    if session_time < min_duration:
        has_scaled = any(a.get('scaling', {}).get('time_limited') for a in relevant)
        if has_scaled:
            result.add_warning(
                'SESSION_TIME_SCALED',
                f"Session time ({session_time} min) is below standard archetype duration "
                f"({min_duration} min) — time-limited scaling will be applied.",
                cause='minutes', needs={'session_time_minutes': min_duration},
                have={'session_time_minutes': session_time},
            )
        else:
            result.add_warning(
                'SESSION_TIME_SHORT',
                f"Session time ({session_time} min) may be insufficient for primary archetypes "
                f"(shortest is {min_duration} min). Program will attempt generation.",
                f"Give each session {min_duration} minutes.",
                cause='minutes', needs={'session_time_minutes': min_duration},
                have={'session_time_minutes': session_time},
                patch={'session_time_minutes': min_duration},
            )


def _check_injury_conflicts(goal, constraints, modalities, injury_flags_data, result):
    flags = constraints.get('injury_flags', [])
    if not flags:
        return

    excl_patterns: set = set()
    for flag_id in flags:
        flag = injury_flags_data.get(flag_id, {})
        excl_patterns.update(flag.get('excluded_movement_patterns', []))

    names = refusals.words([(injury_flags_data.get(f) or {}).get('name') or str(f).replace('_', ' ')
                            for f in flags])
    patterns = refusals.words([p.replace('_', ' ') for p in sorted(excl_patterns)])
    result.add_info(
        'INJURY_ACTIVE',
        f"With {names} marked, exercises are chosen around "
        + (f"these movements: {patterns}." if patterns else "the movements it rules out."),
        cause='injury', have={'injury_flags': list(flags)},
        needs={'movement_patterns': sorted(excl_patterns)},
    )


def _check_phase(goal, constraints, result):
    """The start phase must be one of the track's phases.

    It used to be a warning, after which generation ran a flat list of the
    unknown phase on the default framework.
    """
    seq = goal.get('phase_sequence', [])
    if not seq:
        result.add_error(
            'NO_PHASES', f"Goal '{goal['id']}' has no phase sequence.", cause='method',
            suggested_fix="Give the philosophy a track with phases.",
        )
        return
    try:
        phases.resolve_start_phase(
            seq, constraints.get('start_phase'), constraints.get('training_phase'))
    except phases.PhaseResolutionError as exc:
        result.add_error(
            'PHASE_NOT_IN_TRACK', str(exc),
            suggested_fix=f"Start at {seq[0].get('name') or seq[0].get('phase_id')}, the track's first phase.",
            cause='phase', needs={'phases': [p.get('phase_id') for p in seq]},
            have={'start_phase': constraints.get('start_phase') or constraints.get('training_phase')},
            patch={'start_phase': seq[0].get('phase_id')},
        )
        return
    if phases.legacy_kind_missing(seq, constraints.get('start_phase'),
                                  constraints.get('training_phase')):
        first = seq[0]
        result.add_warning(
            'PHASE_KIND_NOT_IN_TRACK',
            f"This track has no '{constraints.get('training_phase')}' phase; "
            f"starting at {first.get('name') or first.get('phase_id')}.",
            cause='phase',
        )


def _check_schedule(goal, constraints, result):
    """
    Validate user schedule against framework expectations.

    Warnings:
    - Total weekly time < framework min_session_minutes × min_days_per_week
    - Days available < framework min_days_per_week

    Info:
    - Schedule matches or exceeds framework ideals
    """
    day_configs = constraints.get('day_configs', {})
    if not day_configs:
        return

    # Calculate total weekly minutes and days available
    total_minutes = sum(cfg.get('minutes', 0) for cfg in day_configs.values())
    days_available = len([d for d in day_configs.values() if d.get('minutes', 0) > 0])

    # Get framework expectations (the start phase's framework)
    try:
        fw = _phase_frameworks(goal, constraints)[0][1]
    except FrameworkResolutionError:
        return  # _check_days has said so
    expectations = fw.get('expectations', {})
    if not expectations:
        return

    min_session_minutes = expectations.get('min_session_minutes', 45)
    min_days = expectations.get('min_days_per_week', 3)
    ideal_days = expectations.get('ideal_days_per_week', 5)
    ideal_session_minutes = expectations.get('ideal_session_minutes', 60)

    # Validate days
    if days_available < min_days and (schedule_fit.mode(constraints) == 'compress' or (
            schedule_fit.mode(constraints) == 'stretch'
            and schedule_fit.can_stretch(goal.get('phase_sequence') or [], goal.get('training_contract')))):
        pass   # _check_days has said it is compressed or stretched
    elif days_available < min_days:
        result.add_error(
            'SCHEDULE_INSUFFICIENT_DAYS',
            f"Your schedule provides {days_available} training day(s) but this program "
            f"needs at least {min_days}.",
            suggested_fix=f"Add {min_days - days_available} more training day(s) to your schedule.",
            cause='days', needs={'days_per_week_min': min_days}, have={'days_per_week': days_available},
            patch={'days_per_week': min_days},
            alternatives=[a for a in (schedule_fit.compress_fix(days_available),
                                      schedule_fit.stretch_fix(goal.get('phase_sequence') or [], days_available,
                                                               goal.get('training_contract'), min_days,
                                                               constraints.get('training_level'))) if a],
        )
    elif days_available < ideal_days:
        result.add_warning(
            'SCHEDULE_BELOW_IDEAL_DAYS',
            f"Your schedule provides {days_available} day(s) (ideal: {ideal_days}). "
            f"Some modalities may be compressed or dropped.",
            cause='days', needs={'days_per_week_ideal': ideal_days}, have={'days_per_week': days_available},
        )

    # Validate time
    min_weekly = min_session_minutes * min_days
    ideal_weekly = ideal_session_minutes * ideal_days

    if total_minutes < min_weekly:
        result.add_warning(
            'SCHEDULE_INSUFFICIENT_TIME',
            f"Your schedule provides {total_minutes} min/week (minimum: {min_weekly}). "
            f"Sessions will be scaled down.",
            cause='minutes', needs={'weekly_minutes': min_weekly}, have={'weekly_minutes': total_minutes},
        )
    elif total_minutes >= ideal_weekly:
        result.add_info(
            'SCHEDULE_MEETS_IDEAL',
            f"Your schedule ({days_available} days, {total_minutes} min/week) meets or exceeds "
            f"framework recommendations.",
            cause='days',
        )
