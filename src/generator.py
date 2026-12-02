"""Main program generator — orchestrates all modules."""
from __future__ import annotations

from . import blockers, level_scaling, loader, phases, provenance, recovery_regions, standard_tests, week_template
from .scheduler import schedule_week, select_framework
from .selector import populate_session, select_archetype
from .progression import calculate_load, ramps_for
from .validator import validate
from .output import format_program
from typing import NamedTuple


# Movement patterns → the patterns that recover them (data/commons/movement_patterns.yaml).
_COMPLEMENTS: dict[str, list[str]] = loader._load_yaml(
    loader._data_path('commons', 'movement_patterns.yaml')).get('complements') or {}


def _select_complementary(
    session_exercises: list,
    all_exercises: dict,
    n: int = 3,
) -> list[dict]:
    """Select n mobility/rehab exercises that address patterns stressed in this session."""
    # Collect movement patterns used in this session
    used_patterns: set[str] = set()
    for ea in session_exercises:
        ex = ea.get('exercise') or {}
        used_patterns.update(ex.get('movement_patterns', []))

    if not used_patterns:
        return []

    # Map to recovery-relevant patterns
    recovery_targets: set[str] = set()
    for p in used_patterns:
        recovery_targets.update(_COMPLEMENTS.get(p, []))

    if not recovery_targets:
        return []

    # Score mobility/rehab exercises by overlap with recovery targets
    candidates: list[tuple[int, dict]] = []
    for ex in all_exercises.values():
        if ex.get('category') not in ('mobility', 'rehab'):
            continue
        overlap = len(set(ex.get('movement_patterns', [])) & recovery_targets)
        if overlap > 0:
            candidates.append((overlap, ex))

    candidates.sort(key=lambda x: -x[0])
    return [ex for _, ex in candidates[:n]]


def _has_archetype(modality: str, archetypes: list, constraints: dict, phase: str,
                   relax_equipment: bool = False) -> bool:
    """True if `select_archetype` would find an archetype for this modality.

    It asks the selector itself. A copy of its filters used to live here, with
    a different default session time (90 against 75), its own time-limited
    discount and no short-day cap, so this pass could say yes where selection
    then found nothing, or say no and relax the equipment for no reason.
    """
    return select_archetype(modality, constraints, phase, False, {}, archetypes,
                            relax_equipment=relax_equipment) is not None


def _build_phase_entries(
    phase_seq: list, start_phase: str | None, start_wip: int, num_weeks: int,
    first_week_number: int = 1,
) -> list[dict]:
    """Expand phase_sequence into per-week entries starting at start_phase/start_wip.

    `start_phase` is a `phase_id` from the sequence (resolve a request with
    `phases.resolve_start_phase`); None starts at the first phase. Every entry
    carries its phase's framework, including the padding past the end of the
    sequence — padding used to drop it and run the goal's default framework.

    `first_week_number` is the `week_in_program` of the first entry. A partial
    regenerate passes the kept head's length + 1 so its tail continues the
    numbering; until it did, every partial regenerate numbered its tail from
    1 again and a program read 1, 1, 2, 3.
    """
    first = max(1, int(first_week_number or 1))
    if not phase_seq:
        raise phases.PhaseResolutionError('The goal has no phase sequence.')

    start_id = start_phase or phase_seq[0].get('phase_id')
    start_idx = next(
        (i for i, e in enumerate(phase_seq) if e.get('phase_id') == start_id), None)
    if start_idx is None:
        raise phases.PhaseResolutionError(
            f"Phase '{start_phase}' is not in this track: "
            f"{[e.get('phase_id') for e in phase_seq]}"
        )

    entries: list[dict] = []
    week_in_program = first
    for idx in range(start_idx, len(phase_seq)):
        phase_entry = phase_seq[idx]
        phase_weeks = int(phase_entry.get('weeks') or 1)
        first_wip = max(1, int(start_wip or 1)) if idx == start_idx else 1
        for wip in range(first_wip, phase_weeks + 1):
            entries.append(phases.week_entry(phase_entry, wip, week_in_program))
            week_in_program += 1
            if len(entries) >= num_weeks:
                return entries

    # Sequence exhausted before num_weeks — continue the last phase, counting on
    # from its last emitted week so deload cadence and loads keep running.
    last = phase_seq[-1]
    if entries and entries[-1].get('phase_id') == last.get('phase_id'):
        extra_wip = entries[-1]['week_in_phase'] + 1
    else:
        extra_wip = max(1, int(start_wip or 1)) if start_idx == len(phase_seq) - 1 else 1
    while len(entries) < num_weeks:
        entries.append(phases.week_entry(last, extra_wip, week_in_program))
        week_in_program += 1
        extra_wip += 1

    return entries


def fallback_order(framework: dict | None, modalities: dict) -> tuple:
    """The modalities that stand in for a session no archetype serves, in
    order: the framework's `fallback_modalities`, else every modality with a
    `fallback_rank`, by rank (data/commons/modalities: aerobic base, durability,
    mobility)."""
    own = (framework or {}).get('fallback_modalities')
    if own:
        return tuple(own)
    ranked = [(m.get('fallback_rank'), mid) for mid, m in modalities.items() if m.get('fallback_rank')]
    return tuple(mid for _, mid in sorted(ranked))


def _resolve_session(sessions: list, archetypes: list, fallback_archetypes: list,
                     constraints: dict, phase: str, fallbacks: tuple = ()) -> list:
    """
    Replace sessions whose modality has no archetype for the current phase
    with the best available substitute.

    Three-pass strategy:
      Pass 1: primary-sources archetypes, normal equipment filter (current behaviour).
      Pass 2: fallback_archetypes, equipment filter relaxed — same modality, but a
              bodyweight/equipment-limited alternative. Marks '_commons_fallback'.
              NOTE: data/commons/ holds no archetypes, so this is NOT a commons pool:
              it is the policy-allowed packages when strict, else the whole library.
      Pass 3: cross-modality substitution from primary-sources archetypes only,
              in `fallbacks`' order (fallback_order: the framework's, else the
              modalities' fallback_rank — aerobic_base → durability → mobility). Marks
              '_substituted_for' with the modality it replaced, so the session,
              the compromises and the coverage report can say so — it used to
              change the modality and leave no trace.
    If no pass resolves, the session is passed through (produces null archetype output).
    """
    resolved = []
    for session in sessions:
        modality = session['modality']
        if session.get('_forced_archetype'):
            # A template day's named workout, picked as written (week_template).
            resolved.append(session)
            continue

        # Pass 1: primary-sources archetypes, normal equipment filter
        if _has_archetype(modality, archetypes, constraints, phase):
            resolved.append(session)
            continue

        # Pass 2: same modality from the fallback pool, equipment filter relaxed
        if _has_archetype(modality, fallback_archetypes, constraints, phase, relax_equipment=True):
            resolved.append({**session, '_commons_fallback': True})
            continue

        # Pass 3: cross-modality substitution (primary-sources only)
        substituted = False
        for fallback in fallbacks:
            if fallback == modality:
                continue
            if _has_archetype(fallback, archetypes, constraints, phase):
                resolved.append({**session, 'modality': fallback, '_substituted_for': modality})
                substituted = True
                break
        if not substituted:
            resolved.append(session)  # pass through; archetype will be None
    return resolved


def _slot_level_policy(populated: dict, ea: dict, level_policy: dict | None) -> dict | None:
    """The track's level policy for one slot, when its archetype lets it
    scale (`scaling_eligible`: the archetype is the authored level's, and the
    levels below reach it by scaling); a composed day's slots carry the flag
    from their own piece (week_template._prefixed)."""
    if not level_policy:
        return None
    if (ea.get('slot') or {}).get('scaling_eligible') or (populated.get('archetype') or {}).get('scaling_eligible'):
        return level_policy
    return None


def _unscored(populated: dict, ea: dict, level_policy: dict | None, level: str) -> None:
    """A named workout that carries a standard (a selectable test: Fran) done
    scaled is not that standard's result: below the authored level its scored
    slot is prescribed like any other and measures nothing (`scaled_standard`
    names what it would have). A test a phase places is the protocol, as
    written, at every level it is offered to."""
    policy = _slot_level_policy(populated, ea, level_policy)
    if not policy or not ea.get('standard') or standard_tests.is_test_only(populated.get('archetype')):
        return
    if level_scaling.factors(level, policy) is None:
        return
    ea['slot'] = {k: v for k, v in (ea.get('slot') or {}).items() if k != 'standard'}
    ea['scaled_standard'] = ea.pop('standard')['id']


def _fits_as_written(arch: dict, constraints: dict, phase: str, populate) -> bool:
    """Whether the athlete can do a named workout as written: their level, the
    phase, every piece of its equipment (open space is assumed) and every
    movement fillable (an injury or a phase exclusion can rule one out)."""
    return _misfit(arch, constraints, phase, populate) is None


def _misfit(arch: dict, constraints: dict, phase: str, populate) -> dict | None:
    """Why the athlete cannot do a named workout as written, or None when they
    can: `{cause, ...}` with `cause` one of level, phase, equipment, injury or
    movement (a slot nothing fills, for a reason that is not the athlete's),
    and what it needs — the levels it is written for, the equipment missing,
    the flags in the way. The checks are `_fits_as_written`'s, in its order."""
    level = constraints.get('training_level', 'intermediate')
    if arch.get('training_levels') and level not in arch['training_levels']:
        return {'cause': 'level', 'training_levels': list(arch['training_levels'])}
    if arch.get('applicable_phases') and phase not in arch['applicable_phases']:
        return {'cause': 'phase'}
    have = set(constraints.get('equipment') or []) | {'open_space'}
    missing = sorted(set(arch.get('required_equipment') or []) - have)
    if missing:
        return {'cause': 'equipment', 'equipment': missing}
    populated = populate(arch)
    if not populated.get('archetype'):
        return {'cause': 'movement'}
    for ea in populated.get('exercises', []):
        if ea.get('exercise') is not None or ea.get('meta') or (ea.get('slot') or {}).get('skip_exercise'):
            continue
        blocked = ea.get('blocked_by') or {}
        if blocked.get('cause') == 'injury' or (ea.get('injury_skip') and not blocked):
            return {'cause': 'injury', 'flags': list(blocked.get('flags') or [])}
        if blocked.get('cause') == 'equipment':
            return {'cause': 'equipment', 'equipment': sorted(blocked.get('needs') or [])}
        if blocked.get('cause') == 'level':
            return {'cause': 'level', 'training_levels': [blocked['level']] if blocked.get('level') else []}
        return {'cause': 'phase' if blocked.get('cause') == 'phase' else 'movement'}
    return None


def _whole_refusal(exc, attempt, constraints: dict, error, limit: int = 12) -> None:
    """Everything of one cause a contract refuses for, gathered into its fix.

    A contract stops at the first thing in the way — one movement's barbell,
    then the next one's rings — so its fix alone only uncovered the next
    refusal. `attempt(constraints)` builds the program again with the fix
    applied; while it refuses for the same cause, that fix joins this one
    (`exc.patch`, `exc.fix`, `exc.needs`). The sentence stays the first."""
    from . import refusals
    cause, merged = getattr(exc, 'cause', None), dict(getattr(exc, 'patch', None) or {})
    if cause not in ('equipment', 'injury', 'proficiency') or not merged:
        return
    said = [exc.fix] if exc.fix else []
    for _ in range(limit):
        try:
            attempt(refusals.apply_patch(constraints, merged))
            break
        except error as nxt:
            if getattr(nxt, 'cause', None) != cause or not getattr(nxt, 'patch', None):
                break
            grown = refusals.merge_patches([merged, nxt.patch])
            if grown == merged:
                break
            merged = grown
            if nxt.fix and nxt.fix not in said:
                said.append(nxt.fix)
    exc.patch = merged
    if cause == 'equipment':
        missing = merged.get('equipment_add') or []
        exc.fix = f"Add {refusals.words(refusals.equipment_names(missing))} to your equipment."
        exc.needs = {**(exc.needs or {}), 'equipment': missing}
    elif cause == 'injury':
        flags = merged.get('injury_flags_remove') or []
        data = loader.load_injury_flags()
        names = [(data.get(f) or {}).get('name') or str(f).replace('_', ' ') for f in flags]
        exc.fix = f"Build it without {refusals.words(names)} marked, only if that no longer applies to you."
    else:
        exc.fix = ' '.join(said)


def template_refusal(misfits: dict, constraints: dict) -> list[dict]:
    """Why none of a templated track's named workouts can be done, as reasons:
    one for each cause that keeps workouts out, the one behind the most first.
    `misfits` is {archetype id: its `_misfit`, or {'cause': 'minutes', 'minutes': n}}."""
    from . import levels as _levels, refusals
    level = constraints.get('training_level', 'intermediate')
    by_cause: dict = {}
    for why in misfits.values():
        by_cause.setdefault(why['cause'], []).append(why)
    total = len(misfits)
    out = []

    def count(n: int) -> str:
        return "All of this track's named workouts" if n == total else \
            f"{n} of this track's {total} named workouts"

    for cause, found in sorted(by_cause.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n = count(len(found))
        if cause == 'equipment':
            missing = sorted({e for w in found for e in w.get('equipment') or []})
            names = refusals.words(refusals.equipment_names(missing)) or 'equipment'
            out.append(refusals.reason(
                'TEMPLATE_UNFILLED',
                f"{n} need equipment you do not have ({names}).",
                cause='equipment', fix=f'Add {names} to your equipment.',
                needs={'equipment': missing}, have={'equipment': sorted(constraints.get('equipment') or [])},
                patch={'equipment_add': missing} if missing else None))
        elif cause == 'level':
            written = sorted({lv for w in found for lv in w.get('training_levels') or []}, key=_levels.rank)
            nearest = min(written, key=lambda lv: abs(_levels.rank(lv) - _levels.rank(level))) if written else None
            out.append(refusals.reason(
                'TEMPLATE_UNFILLED',
                f"{n} are written for "
                f"{refusals.words(written) or 'another level'} athletes, not {level}.",
                cause='level', fix=f'Build it at {nearest}.' if nearest else None,
                needs={'training_levels': written}, have={'training_level': level},
                patch={'training_level': nearest} if nearest else None))
        elif cause == 'injury':
            flags = sorted({f for w in found for f in w.get('flags') or []}) or \
                list(constraints.get('injury_flags') or [])
            known = loader.load_injury_flags()
            names = refusals.words([(known.get(f) or {}).get('name') or str(f).replace('_', ' ') for f in flags])
            out.append(refusals.reason(
                'TEMPLATE_UNFILLED',
                f"{n} have a movement your injuries rule out, "
                'and a named workout is done as written or not at all.',
                cause='injury', have={'injury_flags': flags},
                fix=f'Build it without {names} marked, only if that no longer applies to you.' if names else None,
                patch={'injury_flags_remove': flags} if flags else None))
        elif cause == 'minutes':
            need = min(int(w['minutes']) for w in found)
            have = constraints.get('session_time_minutes')
            out.append(refusals.reason(
                'TEMPLATE_UNFILLED',
                f"{n} take longer than your sessions; the shortest "
                f'needs {need} minutes.',
                cause='minutes', fix=f'Give each session {need} minutes.',
                needs={'session_time_minutes': need}, have={'session_time_minutes': have},
                patch={'session_time_minutes': need}))
        else:
            out.append(refusals.reason(
                'TEMPLATE_UNFILLED',
                f"{n} cannot be filled as written"
                + (' in this phase.' if cause == 'phase' else '.'),
                cause='method'))
    return out or [refusals.reason(
        'TEMPLATE_UNFILLED', "None of this track's named workouts can be done as written.", cause='method')]


_GEN_DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def _test_slot(resolved_by_day: dict, modalities: list, day_pref: str, taken: set):
    """(day, index, session) of the session a test replaces: the first (or
    last) of the week in the first of `modalities` that has one. A session
    that is already a stand-in (another modality's substitute, a relaxed-
    equipment fallback) or already taken by another test is not a candidate."""
    days = sorted(resolved_by_day)
    if day_pref == 'last':
        days = list(reversed(days))
    for mod in modalities:
        for day in days:
            sessions = list(enumerate(resolved_by_day[day]))
            if day_pref == 'last':
                sessions.reverse()
            for idx, sess in sessions:
                if mod not in (sess.get('modality'), sess.get('category')) or (day, idx) in taken:
                    continue
                if sess.get('_substituted_for') or sess.get('_commons_fallback'):
                    continue
                return day, idx, sess
    return None


def _stand_in(session: dict) -> dict:
    """The session a test replaced: its archetype, planned minutes and minutes
    per intensity bucket (src/fidelity.py's reading), so a test counts as the
    work it stands in for wherever the plan's volume and intensity are read."""
    from src import fidelity
    arch = session.get('archetype') or {}
    return {
        'archetype': arch.get('id'), 'name': arch.get('name'), 'modality': session.get('modality'),
        'minutes': round(fidelity.session_minutes(session), 1),
        'buckets': {b: round(m, 1) for b, m in fidelity.session_buckets(session).items() if m},
    }


def _plan_week_tests(entry: dict, resolved_by_day: dict, archetypes: list, constraints: dict,
                     is_deload: bool, populate) -> tuple[dict, list]:
    """The week's tests (src/standard_tests.tests_for_week), each put in place
    of one session — {(day, index): {session, populated}} — and the ones the
    athlete cannot do, with why.

    A test goes in only when the athlete can do it as written: their level,
    their equipment (a test is never equipment-scaled: the score would not
    compare), a session of the modality to replace, the time (a test past
    1.1× the session limit needs a long day), and every scored slot filled
    (an injury can rule a movement out). The rotation's next archetype is tried
    before the test is skipped; a skipped test leaves the week as scheduled.
    """
    specs = standard_tests.tests_for_week(entry)
    if not specs:
        return {}, []
    by_id = {a.get('id'): a for a in archetypes}
    level = constraints.get('training_level', 'intermediate')
    equipment = set(constraints.get('equipment') or [])
    day_configs = constraints.get('day_configs') or {}
    cap = constraints.get('session_time_minutes')
    placed: dict = {}
    skipped: list = []
    taken: set = set()
    for spec in specs:
        record = {'archetypes': spec['archetypes'], 'phase_id': entry.get('phase_id'),
                  'week_in_phase': entry.get('week_in_phase')}
        if constraints.get('fatigue_state') == 'overreached':
            skipped.append({**record, 'reason': 'overreached'})
            continue
        if is_deload and spec['on_deload'] == 'skip':
            skipped.append({**record, 'reason': 'deload'})
            continue
        reason = None
        for aid in spec['archetypes']:
            arch = by_id.get(aid)
            if not arch or not standard_tests.is_test(arch):
                reason = reason or 'archetype_unavailable'
                continue
            if arch.get('training_levels') and level not in arch['training_levels']:
                reason = 'level'
                continue
            if not (set(arch.get('required_equipment') or []) - {'open_space'}) <= equipment:
                reason = 'equipment_gap'
                continue
            found = _test_slot(resolved_by_day, spec['in_place_of'] or [arch.get('modality')], spec['day'], taken)
            if found is None:
                reason = 'no_session_of_modality'
                continue
            day, idx, session = found
            types = (day_configs.get(day) or {}).get('session_types') or []
            # The tolerance tools/check_fidelity.py allows a session (1.1×).
            if cap and (arch.get('duration_estimate_minutes') or 0) > cap * 1.1 and 'long' not in types:
                reason = 'session_too_short'
                continue
            # In a composition, the minutes the other tracks leave on the day.
            room = (constraints.get('day_room') or {}).get(day)
            if room is not None and (arch.get('duration_estimate_minutes') or 0) > room:
                reason = 'session_too_short'
                continue
            # A templated day keeps its category (the day the test stands in
            # for); the replaced day's pieces and warm-up are not the test's.
            test_session = {k: v for k, v in session.items()
                            if not k.startswith('_') and k not in ('pieces', 'warm_up', 'cool_down', 'light', 'category_name')}
            test_session['modality'] = arch.get('modality')
            populated = populate(test_session, arch)
            # The scored piece is every slot with a standard and the movements
            # inside it (Helen's swings and pull-ups): all of it, or no test.
            eas = populated.get('exercises', [])
            scored_roles = {ea.get('slot_role') for ea in eas if standard_tests.standard_ref(ea.get('slot'))}
            piece = [ea for ea in eas if ea.get('slot_role') in scored_roles
                     or (ea.get('slot') or {}).get('parent_slot_role') in scored_roles]
            if not scored_roles or any(ea.get('exercise') is None and not ea.get('meta') for ea in piece):
                gap = next((ea for ea in piece if ea.get('exercise') is None and not ea.get('meta')), {})
                reason = ('injury_skip' if any(ea.get('injury_skip') for ea in piece)
                          else gap.get('gap_reason') or 'equipment_gap')
                continue
            populated['test'] = {
                'archetype': aid, 'standards': standard_tests.standards_of(arch),
                'phase_id': entry.get('phase_id'), 'week_in_phase': entry.get('week_in_phase'),
                'in_place_of': session.get('modality'),
            }
            placed[(day, idx)] = {'session': test_session, 'populated': populated}
            taken.add((day, idx))
            reason = None
            break
        if reason:
            skipped.append({**record, 'reason': reason})
    return placed, skipped




def _build_coverage_report(program: dict, policy) -> dict:
    """What the philosophy could not cover, and what it borrowed to cover it.

    Sibling of `compromises`. Compromises explain a substitution in prose; this
    is the structured record of where the package fell short, so the UI can show
    it and tools/check_provenance.py can assert on it.
    """
    unfilled_sessions: list[dict] = []
    unfilled_slots: list[dict] = []
    borrowed_sessions: list[dict] = []
    substituted_sessions: list[dict] = []
    placed_tests: list[dict] = []
    skipped_tests: list[dict] = []
    seen_slots: set = set()

    for week in program.get('weeks', []):
        # The engine's weeks carry `week_number` and integer day keys; the
        # report used to read `week` (always None) and pass the integer on,
        # where the clients' types expect a number and a day name.
        week_no = week.get('week_number', week.get('week'))
        for t in week.get('tests_skipped') or []:
            skipped_tests.append({'week': week_no, **t})
        for day_key, sessions in (week.get('schedule') or {}).items():
            day_name = (_GEN_DAY_NAMES[day_key - 1] if isinstance(day_key, int) and 1 <= day_key <= 7
                        else day_key)
            for session in sessions:
                arch = session.get('archetype')
                if session.get('test'):
                    placed_tests.append({'week': week_no, 'day': day_name, **session['test']})
                if session.get('substituted_for'):
                    substituted_sessions.append({
                        'week': week_no, 'day': day_name,
                        'modality': session.get('modality'),
                        'substituted_for': session['substituted_for'],
                        'archetype': (arch or {}).get('id'),
                        'reason': {'level': 'NO_ARCHETYPE_FOR_LEVEL', 'phase': 'NO_ARCHETYPE_FOR_PHASE'}.get(
                            session.get('substitution_cause'), 'NO_ARCHETYPE_FOR_PHASE_OR_LEVEL'),
                    })
                if not arch:
                    unfilled_sessions.append({
                        'week': week_no, 'day': day_name,
                        'modality': session.get('modality'),
                        'reason': 'NO_ARCHETYPE_IN_ALLOWED_PACKAGES',
                    })
                    continue

                tag = provenance.origin(arch, policy, kind='archetype')
                if tag and tag.get('borrowed'):
                    borrowed_sessions.append({
                        'week': week_no, 'day': day_name,
                        'archetype': arch.get('id'),
                        'from_package': tag.get('package'),
                        'label': tag.get('label'),
                        'reason': tag.get('reason'),
                    })

                for ea in session.get('exercises', []):
                    if not ea.get('coverage_gap'):
                        continue
                    key = (arch.get('id'), ea.get('slot_role'))
                    if key in seen_slots:
                        continue
                    seen_slots.add(key)
                    unfilled_slots.append({
                        'archetype': arch.get('id'),
                        'slot_role': ea.get('slot_role'),
                        'reason': ea.get('gap_reason'),
                    })

    return {
        'philosophy': sorted(policy.owner_packages)[0] if policy.owner_packages else None,
        'strict': policy.strict,
        'unfilled_sessions': unfilled_sessions,
        'unfilled_slots': unfilled_slots,
        'borrowed_sessions': borrowed_sessions,
        'substituted_sessions': substituted_sessions,
        'placed_tests': placed_tests,
        'skipped_tests': skipped_tests,
    }


def generate(
    goal_id: str | None,
    constraints: dict,
    num_weeks: int = 4,
    output_format: str = 'markdown',
    phase_schedule: list[dict] | None = None,
    extra_injury_flags: dict | None = None,
    goal_dict: dict | None = None,
    include_trace: bool = False,
    policy: 'provenance.SourcePolicy | None' = None,
    start_week_number: int | None = None,
) -> str | dict:
    """
    Generate a training program.

    Args:
        goal_id:        Identifier for logging/trace only; goal_dict supplies the content.
        constraints:    Dict matching constraints.schema.json
        num_weeks:      Weeks to generate (default 4); ignored when phase_schedule provided
        start_week_number: `week_number` of the first generated week (default 1).
                        A partial regenerate passes the kept head's length + 1.
                        Ignored with phase_schedule, which carries absolute weeks.
        output_format:  'markdown' (default) or 'dict'
        phase_schedule: Optional list of {phase, week_in_phase, week_in_program} dicts.
                        When provided, generates exactly these weeks spanning phases.
        goal_dict:      The goal to generate for. Required — see src/goals.py.
        policy:         Package SourcePolicy; derived from the goal when omitted.
                        Pass the one api.py validated against so the two paths
                        can never check different libraries.

    Returns:
        Formatted markdown string, or raw dict if output_format='dict'.
    """
    # --- Load data -----------------------------------------------------------
    # goal_dict is always supplied by api.py and the tools; loader.load_goal was
    # removed with the data/goals/ directory in the vertical migration, so calling
    # it here raised AttributeError rather than reporting a missing goal.
    if goal_dict is None:
        raise ValueError(
            f"generate() needs goal_dict. Goals are no longer loaded by id "
            f"(got goal_id={goal_id!r}); build one with src.goals.philosophy_to_goal."
        )
    goal = goal_dict
    data = loader.load_all_data()

    # Narrow the library to the packages this goal may draw from. Archetypes used
    # to be matched by a substring search over their free-text `sources:` prose,
    # which let any package claiming "Gym Jones" in its bibliography into a Gym
    # Jones program; ownership is `_package`, not attribution.
    if policy is None:
        policy = provenance.resolve_source_policy(goal)
    lib = provenance.scope(data, policy)

    archetypes = lib['archetypes']
    exercises  = lib['exercises']
    modalities = lib['modalities']
    injury_flags_data = lib['injury_flags']
    if extra_injury_flags:
        injury_flags_data = {**injury_flags_data, **extra_injury_flags}

    # --- Validate feasibility ------------------------------------------------
    validation = validate(goal, constraints, archetypes, modalities, injury_flags_data)
    if not validation.feasible:
        # Honour output_format here too — callers asking for a dict were getting
        # a markdown string back on this path.
        if output_format == 'dict':
            return {'weeks': [], 'compromises': [],
                    'coverage_report': _build_coverage_report({}, policy),
                    'validation_errors': list(validation.errors)}
        return format_program({'weeks': []}, goal, constraints, validation)

    # More days than the method is written for: it runs on its written days
    # (each engine takes the best spaced of the athlete's) and the rest stay
    # rest days. Said once, and recorded on the program (`schedule_fit`).
    from .validator import written_days_cap
    from . import schedule_fit
    fit = None
    # Condense: only where the method says how many days it may be done on, and
    # never beside an event date (it would end before it).
    asked_days = constraints.get('days_per_week', 5)
    condense_to = (schedule_fit.condense_days(goal.get('phase_sequence') or [], asked_days)
                   if schedule_fit.mode(constraints) == 'condense' and not phase_schedule else None)
    cap = written_days_cap(goal, constraints)
    if condense_to and not goal.get('training_contract'):
        # A templated track is laid on those days: no cap to its written days.
        cap = None
        constraints = {**constraints, 'days_per_week': condense_to}
    if cap:
        asked = constraints.get('days_per_week', 5)
        fit = {'mode': 'as_written', 'written_days': cap, 'days': asked,
               'text': next((i['message'] for i in validation.info if i['code'] == 'EXTRA_DAYS_REST'), None)}
        constraints = {**constraints, 'days_per_week': cap}

    fit_mode = schedule_fit.mode(constraints)

    def _fitted(program):
        if fit_mode == 'compress' and isinstance(program, dict) and program.get('weeks') \
                and not program.get('schedule_fit'):
            # A templated track: what each week folded or left out is in its
            # compromises (week_template.plan_week); the program says it ran compressed.
            folded = [c for c in program.get('compromises', []) if 'share a day' in c or 'leaves out' in c]
            if folded:
                program['schedule_fit'] = {'mode': 'compress', 'days': constraints.get('days_per_week'),
                                           'costs': [{'kind': 'merged' if 'share a day' in c else 'left_out',
                                                      'text': c} for c in folded]}
        if stretch_cost and isinstance(program, dict) and program.get('weeks'):
            days = constraints.get('days_per_week', 5)
            text = schedule_fit.fit_cost_text(fit_mode, stretch_cost, days)
            program['schedule_fit'] = {'mode': fit_mode, 'days': days, 'counted': 'calendar', **stretch_cost,
                                       'costs': [{'kind': 'weeks_saved' if fit_mode == 'condense'
                                                  else 'weeks_added', 'text': text}]}
            program['compromises'] = [text, *[c for c in program.get('compromises', []) if c != text]]
            # The phases as this program runs them, for whoever shows or stores its goal.
            program['phase_sequence'] = goal['phase_sequence']
        if fit and isinstance(program, dict) and program.get('weeks') and not program.get('schedule_fit'):
            program['schedule_fit'] = fit
            if fit['text'] and fit['text'] not in program.get('compromises', []):
                program['compromises'] = [fit['text'], *program.get('compromises', [])]
        return program

    # Stretch: the track's phases laid on the athlete's days, over more weeks
    # (src/schedule_fit.py). The goal the rest of this run reads is the
    # stretched one — entries, a regenerate's replay, the tests' weeks.
    stretch_cost = None
    if (fit_mode == 'stretch' or (fit_mode == 'condense' and condense_to)) and not goal.get('training_contract') \
            and schedule_fit.can_stretch(goal.get('phase_sequence') or []):
        written_seq = goal['phase_sequence']
        now_days = constraints.get('days_per_week', 5)
        stretched_seq, stretch_cost = schedule_fit.stretch_phases(written_seq, now_days,
                                                                  condense=fit_mode == 'condense')
        if stretch_cost and phase_schedule:
            # Only when something would be stretched: on the days the source
            # trains, a stored fit beside an event date changes nothing.
            from . import refusals
            return {'weeks': [], 'compromises': [], 'validation_errors': [refusals.reason(
                'STRETCH_WITH_EVENT_DATE',
                'A stretched program ends later than it is written to, so it cannot be aimed at an event date.',
                cause='days', fix='Remove the event date, or compress the program instead.',
                alternatives=[schedule_fit.compress_fix(constraints.get('days_per_week', 0))])]}
        was_days = schedule_fit.counted_days(constraints)
        if was_days and was_days != now_days and not phase_schedule:
            # A rebuild of a stretched program's rest on other days: its weeks
            # were counted on the old days. The same training days, on the new.
            start_id = phases.resolve_start_phase(written_seq, constraints.get('start_phase'),
                                                  constraints.get('training_phase'))
            phase = next((p for p in written_seq if p.get('phase_id') == start_id), written_seq[0])
            most = max((len([d for d in w if d != 'rest']) for w in phase.get('week_templates') or [[]]), default=1)
            at, num_weeks = schedule_fit.rebase(constraints.get('periodization_week', 1) or 1, num_weeks,
                                                min(was_days, most), min(now_days, most))
            constraints = {**constraints, 'periodization_week': at}
        if stretch_cost and not phase_schedule:
            if not schedule_fit.counted_in_calendar_weeks(constraints):
                # A first request counts the method's weeks; the program runs longer.
                num_weeks = schedule_fit.stretched_weeks(
                    written_seq, stretched_seq,
                    phases.resolve_start_phase(written_seq, constraints.get('start_phase'),
                                               constraints.get('training_phase')),
                    num_weeks, constraints.get('days_per_week', 5))
            goal = {**goal, 'phase_sequence': stretched_seq}

    # --- Build week entries --------------------------------------------------
    if phase_schedule:
        entries = phase_schedule
    else:
        phase_seq = goal.get('phase_sequence', [])
        # Default start: the track's first phase (never a hard-coded 'base'),
        # so Uphill Athlete starts at transition.
        start_phase = phases.resolve_start_phase(
            phase_seq, constraints.get('start_phase'), constraints.get('training_phase'))
        start_week = constraints.get('periodization_week', 1)
        entries = _build_phase_entries(
            phase_seq, start_phase, start_week, num_weeks,
            first_week_number=start_week_number or 1,
        )

    track_id = (goal.get('track') or {}).get('id')
    if goal.get('training_contract'):
        from . import training_contract
        def _contract(with_constraints: dict, trace: bool = False, contract: dict | None = None) -> dict:
            built = training_contract.generate(contract or goal['training_contract'], entries, with_constraints,
                                               {**data, 'injury_flags': injury_flags_data}, policy,
                                               loader.load_all_frameworks(), trace)
            training_contract.verify_phase_rules(built, goal)
            return built

        def _refused(exc) -> dict:
            from . import refusals
            _whole_refusal(exc, _contract, constraints, training_contract.ContractError)
            if getattr(exc, 'cause', None) == 'days' and fit_mode != 'compress':
                # Too few days has two ways out: more days, or the program compressed.
                exc.alternatives = [schedule_fit.compress_fix(constraints.get('days_per_week', 0))]
            return {'weeks': [], 'compromises': [], 'validation_errors': [
                refusals.from_exception(exc, 'TRAINING_CONTRACT_UNFULFILLED')],
                'training_contract': {'status': 'unfulfilled'}}

        # Stretch: the program built exactly as written (on the least days the
        # track is written for), then its sessions laid in order on the
        # athlete's days (schedule_fit.relay). Deloads, periods and volume
        # ramps are the method's, by construction.
        relaid = None
        from .validator import written_days_floor
        floor = written_days_floor(goal, constraints)
        asked = constraints.get('days_per_week', 5)
        was_days = schedule_fit.counted_days(constraints) if fit_mode == 'stretch' else None
        # Condense: built as written on the days in hand, laid on the days the
        # method allows — when that is more than a written week's sessions.
        relay_to = built_on = None
        if fit_mode == 'stretch' and floor and asked < floor:
            relay_to, built_on = asked, floor
        elif condense_to:
            _start = phases.resolve_start_phase(goal['phase_sequence'], constraints.get('start_phase'),
                                                constraints.get('training_phase'))
            _per = schedule_fit.contract_sessions(goal['training_contract'], _start, asked,
                                                  constraints.get('training_level'))
            was = schedule_fit.counted_days(constraints)
            if condense_to > _per:
                relay_to, built_on = condense_to, asked
            if was and was != (relay_to or _per):
                # A rebuild of a condensed program's rest on other days.
                _at, num_weeks = schedule_fit.rebase(constraints.get('periodization_week', 1) or 1, num_weeks,
                                                     was, relay_to or _per)
                constraints = {**constraints, 'periodization_week': _at}
                if not relay_to:
                    entries = _build_phase_entries(goal['phase_sequence'], _start, _at, num_weeks,
                                                   first_week_number=start_week_number or 1)
        if was_days and floor and was_days != asked and was_days < floor and not phase_schedule:
            # A rebuild of a stretched program's rest on other days: its weeks
            # were counted on the old days (so many sessions a week).
            _start = phases.resolve_start_phase(goal['phase_sequence'], constraints.get('start_phase'),
                                                constraints.get('training_phase'))
            _per = schedule_fit.contract_sessions(goal['training_contract'], _start, floor,
                                                  constraints.get('training_level'))
            _at, num_weeks = schedule_fit.rebase(constraints.get('periodization_week', 1) or 1, num_weeks,
                                                 was_days, asked if asked < floor else _per)
            constraints = {**constraints, 'periodization_week': _at}
            if asked >= floor:
                # Enough days now: the rest runs as written, from that written week.
                entries = _build_phase_entries(goal['phase_sequence'], _start, _at, num_weeks,
                                               first_week_number=start_week_number or 1)
        if relay_to:
            from . import refusals
            condensing = fit_mode == 'condense'
            if phase_schedule:
                return {'weeks': [], 'compromises': [], 'validation_errors': [refusals.reason(
                    'STRETCH_WITH_EVENT_DATE',
                    'A stretched program ends later than it is written to, so it cannot be aimed at an event date.',
                    cause='days', fix='Remove the event date, or compress the program instead.',
                    alternatives=[schedule_fit.compress_fix(asked)])]}
            contract, level = goal['training_contract'], constraints.get('training_level')
            written_seq = goal['phase_sequence']
            stretched_seq, estimate = schedule_fit.stretch_contract_phases(written_seq, contract, built_on, relay_to,
                                                                           level, condense=condensing)
            calendar = schedule_fit.counted_in_calendar_weeks(constraints)
            start_id = phases.resolve_start_phase(written_seq, constraints.get('start_phase'),
                                                  constraints.get('training_phase'))
            at = constraints.get('periodization_week', 1) or 1
            if calendar:
                # A rebuild of its rest: the method's clock starts in the written
                # week this calendar week falls in, and builds enough to fill the weeks asked.
                phase = next((p for p in written_seq if p.get('phase_id') == start_id), written_seq[0])
                written_at = schedule_fit.written_position(contract, phase, built_on, relay_to, at, level)
                per_week = schedule_fit.contract_sessions(contract, start_id, built_on, level)
                written_count = -(-num_weeks * relay_to // per_week) + 1
                # Never past the track's end: the rest of the track is then
                # laid whole (it may run a week over what was asked for).
                to_end, seen = 0, False
                for p in written_seq:
                    if p.get('phase_id') == start_id:
                        seen = True
                        to_end += int(p.get('weeks') or 1) - written_at + 1
                    elif seen:
                        to_end += int(p.get('weeks') or 1)
                reaches_end = written_count >= to_end > 0
                written_count = min(written_count, to_end) if to_end > 0 else written_count
            else:
                written_at, written_count, reaches_end = at, num_weeks, True
            before = 0
            for p in written_seq:
                if p.get('phase_id') == start_id:
                    break
                before += int(p.get('weeks') or 1)
            first_written = (before + written_at) if calendar else (start_week_number or 1)
            entries = _build_phase_entries(written_seq, start_id, written_at, written_count,
                                           first_week_number=first_written)
            # The days it is laid on, and the shortest of them: every session
            # must fit the day it lands on, as it must as written.
            named = sorted(constraints.get('preferred_days') or [])
            pool = named[:relay_to] if len(named) >= relay_to else list(schedule_fit._SPREAD[max(1, min(relay_to, 7))])
            configs = constraints.get('day_configs') or {}
            day_minutes = [configs[d].get('minutes', 0) for d in pool if d in configs]
            as_written = {k: v for k, v in constraints.items()
                          if k not in ('weekly_schedule', 'day_configs', 'preferred_days', 'forced_rest_days',
                                       'weekday_session_minutes', 'weekend_session_minutes', 'allow_split_sessions')}
            as_written['days_per_week'] = built_on
            if day_minutes:
                as_written['session_time_minutes'] = min(day_minutes)
            try:
                built = _contract(as_written, include_trace)
            except training_contract.ContractError as exc:
                return _refused(exc)
            relaid = schedule_fit.relay(built, relay_to, pool,
                                        first_week_number=start_week_number or 1,
                                        first_week_in_phase=at if calendar else 1)
            if calendar and not reaches_end:
                relaid['weeks'] = relaid['weeks'][:num_weeks]
            # The phases as the program runs them: the weeks it took where a
            # whole phase was built, the estimate for the rest.
            ran = {}
            for w in relaid['weeks']:
                ran[w.get('phase_id')] = ran.get(w.get('phase_id'), 0) + 1
            built_weeks = {}
            for w in built['weeks']:
                built_weeks[w.get('phase_id')] = built_weeks.get(w.get('phase_id'), 0) + 1
            shown = [({**q, 'weeks': ran[p.get('phase_id')], 'written_weeks': int(p.get('weeks') or 1)}
                      if not calendar and built_weeks.get(p.get('phase_id')) == int(p.get('weeks') or 1) else q)
                     for p, q in zip(written_seq, stretched_seq)]
            cost = {'written_weeks': sum(int(p.get('weeks') or 1) for p in written_seq),
                    'weeks': sum(int(p.get('weeks') or 1) for p in shown),
                    'phases': [{'phase_id': p.get('phase_id'), 'name': p.get('name') or p.get('phase_id'),
                                'written_weeks': int(p.get('weeks') or 1), 'weeks': int(q.get('weeks') or 1)}
                               for p, q in zip(written_seq, shown) if q is not p]}
            text = schedule_fit.fit_cost_text(fit_mode, cost, relay_to)
            relaid['schedule_fit'] = {'mode': fit_mode, 'days': relay_to, 'written_days': built_on,
                                      'counted': 'calendar', **cost,
                                      'costs': [{'kind': 'weeks_saved' if condensing else 'weeks_added',
                                                 'text': text}]}
            relaid['compromises'] = [text, *[c for c in relaid.get('compromises') or [] if c != text]]
            relaid['phase_sequence'] = shown
        try:
            program = relaid if relaid is not None else _contract(constraints, include_trace)
        except training_contract.ContractError as exc:
            if fit_mode != 'compress' or getattr(exc, 'cause', None) != 'days':
                return _refused(exc)
            # Compress: the ladder for one track (src/schedule_fit.py) — the
            # contract cut as little as fits the days, each cut said.
            days = constraints.get('days_per_week', 0)
            try:
                program, cuts = schedule_fit.compress_contract(
                    goal['training_contract'], days,
                    lambda c: _contract(constraints, include_trace, c), training_contract.ContractError)
            except training_contract.ContractError as last:
                # Nothing more can be cut (a session the track tests on, a rule
                # of its own a cut would break): said as that, with the reason.
                name = (goal.get('track') or {}).get('name') or 'This track'
                # The fewest days it can be compressed into: the fix.
                least = None
                for more in range(days + 1, 8):
                    wider = {**constraints, 'days_per_week': more}
                    try:
                        try:
                            _contract(wider)
                        except training_contract.ContractError as exc_more:
                            if getattr(exc_more, 'cause', None) != 'days':
                                raise
                            schedule_fit.compress_contract(goal['training_contract'], more,
                                                           lambda c, w=wider: _contract(w, False, c),
                                                           training_contract.ContractError)
                        least = more
                        break
                    except training_contract.ContractError:
                        continue
                final = training_contract.ContractError(
                    f"{name} cannot be compressed into {days} training day{'' if days == 1 else 's'} "
                    f"a week without breaking the method's own rules. {last}",
                    cause='days', have={'days_per_week': days},
                    needs={'days_per_week_min': least} if least else getattr(last, 'needs', None),
                    fix=f'Train {least} days a week: the fewest it can be compressed into.' if least
                    else 'Train on more days.',
                    patch={'days_per_week': least} if least else None)
                return _refused(final)
            costs = schedule_fit.cut_costs(goal['training_contract'], cuts, days)
            program['training_contract'] = {**program.get('training_contract', {}), 'days': days,
                                            **({'cuts': cuts} if schedule_fit.has_cuts(cuts) else {})}
            program['schedule_fit'] = {'mode': 'compress', 'days': days, 'costs': costs}
            program['compromises'] = [c['text'] for c in costs] + list(program.get('compromises') or [])
        if fit_mode == 'compress' and not program.get('schedule_fit') and \
                any(i['code'] == 'DAYS_COMPRESSED' for i in validation.info):
            # Fewer days than the method's least, and the contract placed it
            # without a cut: its sessions share days.
            text = (f"On {constraints.get('days_per_week')} training days the week's sessions share days "
                    "where the method allows; nothing is cut.")
            program['schedule_fit'] = {'mode': 'compress', 'days': constraints.get('days_per_week'),
                                       'costs': [{'kind': 'merged', 'text': text}]}
            program['compromises'] = [text, *(program.get('compromises') or [])]
        program['coverage_report'] = _build_coverage_report(program, policy)
        _fitted(program)
        if output_format == 'dict':
            return program
        return format_program(program, goal, constraints, validation)
    run = start(goal, constraints, data, lib, policy, injury_flags_data, include_trace)
    run.prime(entries)
    for week_index, entry in enumerate(entries):
        run.week(week_index, entry)
    return _fitted(run.finish(entries, output_format, validation))


class ProgramRun(NamedTuple):
    prime: object
    week: object
    note_regions: object
    finish: object
    program: dict


def start(goal: dict, constraints: dict, data: dict, lib: dict, policy, injury_flags_data: dict,
          include_trace: bool = False) -> ProgramRun:
    """The goal ready to generate week by week (what `generate` loops over):
    `prime(entries)` replays a templated track's elapsed weeks, `week(index,
    entry)` builds one week and appends it to `program`, `finish(entries,
    output_format, validation)` closes the program. A composition
    (src/composition.py) passes a week its own `plan_constraints` (the days and
    minutes the other tracks leave) and has `note_regions` record what the
    other tracks load each day."""
    archetypes = lib['archetypes']
    exercises  = lib['exercises']
    modalities = lib['modalities']
    # Pool used when the philosophy's own archetypes cannot cover a scheduled
    # modality. Under a strict policy that stays inside the allowed packages and
    # the session is reported as a coverage gap; otherwise it is the whole
    # library, which is the legacy permissive behaviour.
    fallback_archetypes = archetypes if policy.strict else lib['all_archetypes']
    # Each archetype's heavily loaded regions, for the picker's regional rule.
    arch_regions = {a['id']: recovery_regions.heavy(recovery_regions.archetype_load(a, lib['all_exercises'], modalities))
                    for a in fallback_archetypes}
    track_id = (goal.get('track') or {}).get('id')
    level_policy = (goal.get('track') or {}).get('level_policy')
    program = {'weeks': []}
    # A templated phase's rotation through each category's workouts, and
    # whether each workout fits the athlete as written (per phase).
    template_rotation: dict = {}
    template_fits: dict = {}
    # Each named workout that did not fit, with why (`_misfit`, or its minutes):
    # what a program in which nothing fits is refused with.
    template_misfits: dict = {}
    template_recent: list = []
    archetypes_by_id = {a['id']: a for a in archetypes}

    def _template_fits(entry: dict):
        """Whether the athlete can do a named workout as written in this
        week's phase, in so many minutes (cached per phase)."""
        _phase, _week = entry['phase'], entry['week_in_phase']
        _excluded = frozenset(entry.get('exclude_exercises') or ())
        _key = entry.get('phase_id') or _phase

        def fits(arch: dict, minutes: float) -> bool:
            key = (arch['id'], _key)
            if key not in template_fits:
                template_fits[key] = _misfit(
                    arch, constraints, _phase,
                    lambda a: populate_session(
                        {'modality': a.get('modality')}, goal, constraints, exercises, archetypes,
                        injury_flags_data, _phase, _week, [], [], forced_archetype=a,
                        exercises_by_package=lib.get('exercises_by_package'), policy=policy,
                        level_seeds=lib.get('level_seeds'), exclude_exercise_ids=_excluded,
                        pinned_lifts=None, unfilled_cache={}))
            why = template_fits[key]
            need = arch.get('duration_estimate_minutes') or 0
            if why is None and need > minutes:
                # Only its length is in the way (the shortest day it was asked for).
                seen = template_misfits.get(arch['id'])
                if seen is None or seen['cause'] == 'minutes':
                    template_misfits[arch['id']] = {'cause': 'minutes', 'minutes': need}
                return False
            if why is not None:
                template_misfits[arch['id']] = why
                return False
            template_misfits.pop(arch['id'], None)   # it fits somewhere: not a reason
            return True
        return fits


    def prime(entries: list) -> None:
        """Replay the weeks before a mid-track regenerate's first."""
        if entries and entries[0].get('week_template'):
            # A regenerate from mid-track carries on where the track stands: the
            # weeks before it are planned again (cheaply: fits are cached) so each
            # pool's rotation and the last week's picks are what they were.
            all_frameworks = loader.load_all_frameworks()
            for prior in week_template.prior_entries(goal.get('phase_sequence') or [], entries[0]):
                fw = all_frameworks.get(prior.get('framework_id')) or {}
                if fw.get('categories'):
                    week_template.plan_week(prior, fw, constraints, archetypes_by_id, template_rotation,
                                            _template_fits(prior), template_recent)
    recent_arch_ids: list[str] = []
    recent_ex_ids:   list[str] = []
    # Each phase's main lifts, (archetype id, slot index) -> exercise id; reset
    # when the phase changes, because a new phase may move to a new lift.
    pinned_lifts: dict = {}
    unfilled_cache: dict = {}  # why a slot came up empty, explained once per phase
    pinned_phase = None
    # Last week's {day: [modality]}: its end counts against this week's start.
    prev_week_modalities: dict | None = None
    all_compromises: list[str] = []  # Collect compromises from all weeks
    # Day of the program (week index x 7 + day) -> the regions its sessions
    # loaded heavily, so the picker knows what yesterday asked of the body.
    region_days: dict[int, frozenset] = {}

    # Progression model for each modality (static, load from modalities data)
    prog_model_for = {
        mod_id: mod.get('progression_model', 'linear_load')
        for mod_id, mod in modalities.items()
    }

    generation_trace: dict | None = {
        'weeks': [],
        'primary_sources': goal.get('primary_sources', []),
        'philosophy_mode': 'synthetic_goal' if goal.get('is_synthetic') else 'explicit_goal',
    } if include_trace else None


    def week(week_index: int, entry: dict, plan_constraints: dict | None = None) -> dict:
        """Build one week; `plan_constraints` (a composition's) decide its days
        and minutes in place of the athlete's whole week."""
        nonlocal pinned_lifts, unfilled_cache, pinned_phase, prev_week_modalities
        phase          = entry['phase']
        week_in_phase  = entry['week_in_phase']
        week_in_program = entry.get('week_in_program', week_in_phase)
        phase_framework_id = entry.get('framework_id')  # Phase-specific framework override
        phase_excluded = frozenset(entry.get('exclude_exercises') or ())
        phase_key = entry.get('phase_id') or phase
        if phase_key != pinned_phase:
            pinned_lifts, unfilled_cache, pinned_phase = {}, {}, phase_key
        week_pins = None if entry.get('rotate_main_lifts') else pinned_lifts

        # 1. Build the modality→day schedule
        sched_result = schedule_week(goal, constraints, data, phase, week_in_phase,
                                     phase_framework_id=phase_framework_id,
                                     collect_trace=include_trace, prev_week=prev_week_modalities)
        week_schedule = sched_result['schedule']
        is_deload     = sched_result['is_deload']
        framework     = sched_result['framework']
        deload_keep   = (framework.get('deload_protocol') or {}).get('volume_reduction_pct')
        ramps         = ramps_for(framework)
        # A slot's own steps count the phase's weeks, or the track's where the
        # framework says so (a track laid out by hand carries on across phases).
        written_week  = (phases.week_in_track(goal.get('phase_sequence'), entry)
                         if (framework.get('progression_defaults') or {}).get('written_weeks') == 'track' else None)

        # Collect compromises from this week (only unique ones)
        week_compromises = sched_result.get('compromises', [])
        template_left_out: dict = {}
        if entry.get('week_template') and framework.get('categories'):
            # The source's own week, day by day: each day the next named
            # workout of its category the athlete can do as written.
            template_trace = {} if include_trace else None
            light_week = is_deload and (framework.get('progression_defaults') or {}).get('deload_light')
            week_schedule, week_compromises = week_template.plan_week(
                {**entry, 'light_week': True} if light_week else entry,
                framework, plan_constraints or constraints, archetypes_by_id, template_rotation,
                _template_fits(entry), template_recent, template_left_out, template_trace)
        for compromise in week_compromises:
            if compromise not in all_compromises:
                all_compromises.append(compromise)
        prev_week_modalities = {d: [s['modality'] for s in ss if s.get('modality')]
                                for d, ss in week_schedule.items()}

        week_trace: dict | None = None
        if include_trace:
            week_trace = {
                'week_number': week_in_program,
                'week_in_phase': week_in_phase,
                'phase': phase,
                'is_deload': is_deload,
                # What built the week: the modality scheduler, or the source's
                # own week (a training contract's weeks say `training_contract`).
                'engine': 'scheduler',
                'scheduler': sched_result.get('scheduler_trace', {}),
                'sessions': {},
            }
            if entry.get('week_template') and framework.get('categories'):
                # The source's week decided the days, not the modality schedule.
                week_trace['engine'] = 'week_templates'
                week_trace['scheduler'] = {
                    'week_template': entry['week_template'], 'is_deload': is_deload,
                    'framework_selection': {'selected_id': framework['id'],
                                            'selection_reason': 'week_template'},
                    # What the week decided: the days kept and dropped, and for
                    # each day the pools asked, where each rotation stood, what
                    # was passed over and why (week_template.plan_week).
                    'template': template_trace}

        # 2. Populate each session with archetype + exercises + loads
        populated_schedule: dict[int, list] = {}

        # Resolve every day first (pure), so the week's tests can be put in
        # place of the sessions they replace before anything is populated.
        fallbacks = fallback_order(framework, modalities)
        resolved_by_day = {day: _resolve_session(week_schedule[day], archetypes, fallback_archetypes,
                                                 constraints, phase, fallbacks)
                           for day in sorted(week_schedule.keys())}

        def _populate_test(test_session: dict, arch: dict) -> dict:
            return populate_session(
                test_session, goal, constraints, exercises, archetypes,
                injury_flags_data, phase, week_in_phase,
                recent_arch_ids, recent_ex_ids,
                forced_archetype=arch,
                exercises_by_package=lib.get('exercises_by_package'),
                policy=policy, level_seeds=lib.get('level_seeds'),
                exclude_exercise_ids=phase_excluded,
                pinned_lifts=None, deload_keep=deload_keep, unfilled_cache={},
            )

        # A templated day nothing fitted may still take the phase's test (the
        # PT test on a hard job-specific day the athlete's injury emptied).
        categories = framework.get('categories') or {}
        for day, cat in template_left_out.items():
            resolved_by_day[day] = [{'modality': categories[cat]['modality'], 'category': cat, '_placeholder': True}]
        placed_tests, skipped_tests = _plan_week_tests(entry, resolved_by_day, archetypes,
                                                       plan_constraints or constraints, is_deload, _populate_test)
        for day in template_left_out:
            if (day, 0) not in placed_tests:
                del resolved_by_day[day]
        week_schedule = {d: v for d, v in week_schedule.items()} | {d: [] for d in template_left_out
                                                                     if d in resolved_by_day}

        for day in sorted(week_schedule.keys()):
            populated_sessions = []
            day_name = _GEN_DAY_NAMES[day - 1] if 1 <= day <= 7 else f'Day {day}'
            day_session_traces: list[dict] = []

            # A split day's mobility session prefers an archetype that declares
            # it `complements` the day's primary modality (scheduler pairing).
            day_cfg = constraints.get('day_configs', {}).get(day, {})
            complements = day_cfg.get('mobility_complements')
            # Every one that does; the selector filters them (level, equipment,
            # phase) before the preference applies.
            mobility_hint = frozenset(a['id'] for a in archetypes if a.get('modality') == 'mobility'
                                      and complements in (a.get('complements') or [])) if complements else None
            day_session_types = day_cfg.get('session_types')

            program_day = week_index * 7 + day
            recent_regions = [((program_day - d) * 24, regions) for d, regions in region_days.items()
                              if 0 < program_day - d <= 2 and regions]
            for idx, session in enumerate(resolved_by_day[day]):
                test = placed_tests.get((day, idx))
                # Determine if this session should use the mobility hint
                preferred_arch = None
                if session['modality'] == 'mobility' and mobility_hint:
                    preferred_arch = mobility_hint

                forced = session.pop('_forced_archetype', None)
                # Commons fallback: use full archetype pool with relaxed equipment
                is_commons_fallback = session.pop('_commons_fallback', False)
                substituted_for = session.pop('_substituted_for', None)
                session_archetypes = fallback_archetypes if is_commons_fallback else archetypes

                # Record compromise message for commons fallback (once per unique substitution)
                if is_commons_fallback:
                    orig_modality = session['modality'].replace('_', ' ')
                    msg = f"{orig_modality} substituted with bodyweight/equipment-limited alternative (no matching gym equipment)"
                    if msg not in all_compromises:
                        all_compromises.append(msg)

                # Select archetype + exercises. A test was populated when it was
                # placed; the session it stands in for is still selected, so the
                # rest of the program rotates exactly as it would have without
                # the test (its picks feed the recency lists below).
                # A placeholder day (nothing fitted; the test took it) stands
                # in for no session.
                rotation_source = {'exercises': []} if session.pop('_placeholder', False) else populate_session(
                    session, goal, constraints, exercises, session_archetypes,
                    injury_flags_data, phase, week_in_phase,
                    recent_arch_ids, recent_ex_ids,
                    collect_trace=include_trace,
                    forced_archetype=forced,
                    exercises_by_package=lib.get('exercises_by_package'),
                    preferred_archetype_id=preferred_arch,
                    day_session_types=day_session_types,
                    relax_equipment=is_commons_fallback,
                    policy=policy,
                    level_seeds=lib.get('level_seeds'),
                    exclude_exercise_ids=phase_excluded,
                    pinned_lifts=None if forced else week_pins,
                    deload_keep=deload_keep,
                    unfilled_cache=unfilled_cache,
                    recent_regions=recent_regions,
                    arch_regions=arch_regions,
                )
                populated = test['populated'] if test is not None else rotation_source

                session_trace: dict | None = None
                if include_trace:
                    session_trace = rotation_source.pop('session_trace', {}) if test is None \
                        else populated.pop('session_trace', {})
                    session_trace['progression'] = []

                # Detect slots that could not be filled and surface a compromise message.
                # This fires only when all selection passes failed (rare — equipment + package gap).
                for ea in populated.get('exercises', []):
                    if ea.get('exercise') is None and not ea.get('injury_skip'):
                        arch_name = (populated.get('archetype') or {}).get('name', session['modality'])
                        slot_role = ea.get('slot_role', 'slot')
                        # Why, as the selector found it (`blocked_by`). This used to
                        # compare the slot's exercise *category* with the equipment
                        # list and tell the athlete to add "strength" to their
                        # equipment, whatever had left the slot empty.
                        from . import refusals as _refusals
                        blocked = ea.get('blocked_by') or {}
                        what = (exercises.get(blocked.get('exercise')) or {}).get('name')
                        if blocked.get('cause') == 'equipment' and blocked.get('needs'):
                            needs = _refusals.words(_refusals.equipment_names(blocked['needs']))
                            msg = (f"{arch_name}: '{slot_role}' is left empty — "
                                   f"{what or 'its exercise'} needs {needs}, which is not in your equipment.")
                        elif blocked.get('cause') == 'level':
                            msg = (f"{arch_name}: '{slot_role}' is left empty — "
                                   f"{what or 'its exercise'} is not unlocked at your training level yet.")
                        elif blocked.get('cause') == 'phase':
                            msg = (f"{arch_name}: '{slot_role}' is left empty — "
                                   f"{what or 'its exercise'} is not part of this phase yet.")
                        else:
                            msg = (f"{arch_name}: '{slot_role}' slot skipped — no matching exercises "
                                   f"found for current equipment and training level.")
                        if msg not in all_compromises:
                            all_compromises.append(msg)

                # Calculate load for each exercise slot
                mod_id = session['modality']
                # The week's framework may prescribe a modality its own way
                # (Filly's strength work as RPE targets); else the modality's.
                from .training_contract import resolve_model
                prog = resolve_model(framework, mod_id, modalities)

                # The session a test stands in for, prescribed as it would have
                # been: what the week would have trained, recorded on the test
                # so the plan's minutes and intensity read it as that session.
                if test is not None:
                    for ea in rotation_source.get('exercises', []):
                        if ea.get('exercise') is not None:
                            ea['load'] = calculate_load(
                                ea['exercise'], ea['slot'], prog, week_in_phase, phase,
                                constraints.get('training_level', 'intermediate'), is_deload,
                                session_time_minutes=constraints.get('session_time_minutes', 75),
                                deload_keep=deload_keep, ramps=ramps,
                                level_policy=_slot_level_policy(rotation_source, ea, level_policy),
                                sex=constraints.get('sex'))
                    populated['test']['instead_of'] = _stand_in(rotation_source)

                for ea in populated.get('exercises', []):
                    _unscored(populated, ea, level_policy, constraints.get('training_level', 'intermediate'))
                    if ea.get('exercise') is None:
                        # A structural round (a class's drilling minutes) is
                        # prescribed by the selector; it scales the same way.
                        _meta_policy = _slot_level_policy(populated, ea, level_policy) if ea.get('meta') else None
                        if _meta_policy:
                            ea['load'] = level_scaling.scale_prescription(
                                ea.get('load') or {}, ea.get('slot') or {},
                                constraints.get('training_level', 'intermediate'), _meta_policy,
                                constraints.get('sex'))
                        continue
                    load = calculate_load(
                        ea['exercise'],
                        ea['slot'],
                        prog,
                        week_in_phase,
                        phase,
                        constraints.get('training_level', 'intermediate'),
                        is_deload,
                        session_time_minutes=constraints.get('session_time_minutes', 75),
                        deload_keep=deload_keep,
                        ramps=ramps,
                        level_policy=_slot_level_policy(populated, ea, level_policy),
                        sex=constraints.get('sex'),
                        written_week=written_week,
                    )
                    ea['load'] = load

                    if include_trace and session_trace is not None:
                        session_trace['progression'].append({
                            'exercise_id': ea['exercise']['id'],
                            'exercise_name': ea['exercise'].get('name', ''),
                            'slot_role': ea.get('slot_role', ''),
                            'slot_type': ea['slot'].get('slot_type', ''),
                            'model': prog,
                            'week': week_in_phase,
                            'phase': phase,
                            'level': constraints.get('training_level', 'intermediate'),
                            'is_deload': is_deload,
                            'output': dict(load),
                        })

                    # Track exercise variety (from the session a test stands in for)
                    if test is None:
                        recent_ex_ids.append(ea['exercise']['id'])
                        if len(recent_ex_ids) > 40:
                            recent_ex_ids.pop(0)
                if test is not None:
                    for ea in rotation_source.get('exercises', []):
                        if ea.get('exercise') is not None:
                            recent_ex_ids.append(ea['exercise']['id'])
                            if len(recent_ex_ids) > 40:
                                recent_ex_ids.pop(0)

                # A session scheduled as another modality because the package
                # has no archetype for this one in this phase at this level
                # (_resolve_session pass 3). Say so on the session, once in the
                # compromises, and in the coverage report.
                # Picked with the equipment filter relaxed (pass 2): the
                # archetype's equipment the athlete lacks, so the session can
                # say it runs scaled instead of only the compromise line.
                if is_commons_fallback and test is None:
                    lacking = blockers.missing_equipment(
                        (populated.get('archetype') or {}).get('required_equipment'),
                        constraints.get('equipment'))
                    if lacking:
                        populated['equipment_scaled'] = lacking

                if substituted_for:
                    populated['substituted_for'] = substituted_for
                    level = constraints.get('training_level', 'intermediate')
                    # Name the cause: no archetype written for this level at
                    # all, or none for this phase (an archetype naming no
                    # levels is open to all of them).
                    own = [a for a in archetypes if a.get('modality') == substituted_for]
                    level_gap = bool(own) and all(a.get('training_levels') and level not in a['training_levels']
                                                  for a in own)
                    populated['substitution_cause'] = 'level' if level_gap else 'phase'
                    why = f"for a {level} athlete" if level_gap else f"for the {phase} phase"
                    msg = (f"No {substituted_for.replace('_', ' ')} session in {policy.describe()} {why} — "
                           f"scheduled as {session['modality'].replace('_', ' ')} instead.")
                    if msg not in all_compromises:
                        all_compromises.append(msg)

                if rotation_source.get('archetype'):
                    recent_arch_ids.append(rotation_source['archetype']['id'])
                    if len(recent_arch_ids) > 14:
                        recent_arch_ids.pop(0)

                # Tag which package this session actually came from, so a borrowed
                # session can be labelled instead of silently passing as the
                # philosophy's own.
                if populated.get('archetype'):
                    tag = provenance.origin(populated['archetype'], policy, kind='archetype')
                    if tag:
                        populated['provenance'] = tag

                # Complementary recovery work — mobility/rehab exercises targeting stressed patterns
                session_package = (populated.get('archetype') or {}).get('_package')
                recovery_exercises = data['exercises_by_package'].get(session_package, {})
                # A named workout is the day as the source writes it: no extras.
                comp = None if forced else _select_complementary(populated.get('exercises', []), recovery_exercises)
                if comp:
                    populated['complementary_work'] = [
                        {
                            'exercise': ex,
                            'prescription': {
                                'sets': 2,
                                'duration_sec': 60,
                                'note': 'Hold or flow through full range — quality over speed',
                            },
                        }
                        for ex in comp
                    ]

                populated_sessions.append(populated)
                if include_trace and session_trace is not None:
                    # A test, said as one: what it measures and the session it
                    # stands in for (the archetype's own reason says only how
                    # the day was placed).
                    if populated.get('test'):
                        session_trace['test'] = {
                            'archetype': populated['test'].get('archetype'),
                            'standards': [s.get('id') if isinstance(s, dict) else s
                                          for s in populated['test'].get('standards') or []],
                            'instead_of': (populated['test'].get('instead_of') or {}).get('archetype')}
                    for key in ('category', 'substituted_for', 'substitution_cause'):
                        if populated.get(key):
                            session_trace[key] = populated[key]
                    day_session_traces.append(session_trace)

            populated_schedule[day] = populated_sessions
            region_days[program_day] = region_days.get(program_day, frozenset()).union(
                *(recovery_regions.heavy(recovery_regions.session_load(s, modalities)) for s in populated_sessions))
            if include_trace and week_trace is not None:
                week_trace['sessions'][day_name] = day_session_traces

        week_out = {
            'week_number':    week_in_program,
            'week_in_phase':  week_in_phase,
            'phase':          phase,
            'is_deload':      is_deload,
            'schedule':       populated_schedule,
            'framework':      framework['id'],
        }
        if entry.get('phase_id'):
            week_out['phase_id'] = entry['phase_id']
        if entry.get('phase_name'):
            week_out['phase_name'] = entry['phase_name']
        if track_id:
            week_out['track_id'] = track_id
        if skipped_tests:
            week_out['tests_skipped'] = skipped_tests
        program['weeks'].append(week_out)
        if include_trace and generation_trace is not None and week_trace is not None:
            week_trace['tests'] = {
                'placed': [{'day': _GEN_DAY_NAMES[d - 1], 'archetype': (s.get('test') or {}).get('archetype')}
                           for d, ss in sorted(populated_schedule.items()) for s in ss if s.get('test')],
                'skipped': [{'archetypes': t.get('archetypes'), 'reason': t.get('reason')} for t in skipped_tests]}
            generation_trace['weeks'].append(week_trace)
        return week_out

    def note_regions(week_index: int, day: int, regions: frozenset) -> None:
        """What another track's session loads on a day, for the picker's regional rule."""
        key = week_index * 7 + day
        region_days[key] = region_days.get(key, frozenset()) | regions

    def finish(entries: list, output_format: str = 'dict', validation=None):
        # Add compromises to program
        program['compromises'] = all_compromises
        if entries and all(e.get('week_template') for e in entries) and \
                not any(w['schedule'] for w in program['weeks']):
            # Nothing of the source fits as written (Horsemen has no novice path;
            # an athlete without its gear gets none of its workouts): say so
            # rather than hand back weeks of rest.
            return {'weeks': [], 'compromises': all_compromises,
                    'coverage_report': _build_coverage_report({}, policy),
                    'validation_errors': template_refusal(template_misfits, constraints)}
        program['coverage_report'] = _build_coverage_report(program, policy)

        if output_format == 'dict':
            if include_trace and generation_trace is not None:
                program['generation_trace'] = generation_trace
            return program

        return format_program(program, goal, constraints, validation)

    return ProgramRun(prime=prime, week=week, note_regions=note_regions, finish=finish, program=program)
