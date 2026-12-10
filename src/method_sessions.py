"""A session of one of the athlete's own methods, edited whole, in place.

A method the builder wrote (src/package_builder.py) is a package of the
athlete's; its sessions are archetypes. The session edit dialog speaks blocks
(src/manual_builder.py: `from_archetype` reads one, `to_archetype` writes it),
and the builder writes archetypes much as the dialog does, but not always in
the same spelling or with only what the dialog shows. So before a session is
offered for editing it is read and written back without a change, and what
the program would read of the two is compared slot by slot (`reading`): the
exercises, the kind of slot and where it sits, its stage, its intensity, the
prescription its first weeks give, its notes and anything the dialog does not
show. What differs is said in words (`losses`), and the athlete decides.

A save (`written`) merges the dialog's slots, name, notes and minutes into the
archetype as it is stored, keeping everything else the method wrote — its
phases and levels, category, sources, test marks — and the equipment no
exercise of it implies (open space, say). The package is then installed as its
next revision through every gate (src/package_store.install).

Only a method whose loads are written (`progression_model: as_written` on the
frameworks that run the session) is editable: elsewhere the engine works the
numbers out week by week, and the dialog's fixed numbers would mean nothing.

Pure but for `catalog()`, which the caller passes in. test_method_sessions.py.
"""
from __future__ import annotations

import yaml

from src import manual_builder

# What the dialog reads and writes of a slot: anything else is the method's
# own, and is lost when the slot is written again.
EDITOR_KEYS = {
    'role', 'slot_type', 'parent_slot_role', 'exercise_filter', 'stage', 'group', 'sets', 'reps', 'rest_sec',
    'intensity', 'hold_seconds', 'duration_minutes', 'duration_sec', 'distance_m', 'rounds', 'time_cap_sec',
    'work_sec', 'rest_until_hr_pct', 'reps_per_round', 'rep_scheme', 'start_kg', 'load', 'notes', 'progress',
    'max_reps', 'rest_after_sec', 'repeat',
}
# What the dialog writes of the archetype itself; the rest is kept as stored.
WRITTEN_TOP = ('name', 'notes', 'modality', 'duration_estimate_minutes', 'slots')

# A slot key the dialog does not show, in the athlete's words.
_FIELD_WORDS = {
    'standard': 'the standard it tests',
    'switch_at_sec': 'its hand switch',
    'alternate': 'the movement it alternates with',
    'tempo': 'its tempo',
    'load_kg': 'its written weight',
    'percent_1rm': 'its share of your best',
    'rpe': 'its effort target',
    'scaling_down': 'its easier versions',
}


def archetype_path(files: dict, archetype_id: str) -> str | None:
    """The file of the package that holds the archetype, or None."""
    for path, text in (files or {}).items():
        if path.startswith('archetypes/') and path.endswith(('.yaml', '.yml')):
            try:
                doc = yaml.safe_load(text) or {}
            except yaml.YAMLError:
                continue
            if isinstance(doc, dict) and doc.get('id') == archetype_id:
                return path
    return None


def _frameworks(files: dict) -> list[dict]:
    out = []
    for path, text in (files or {}).items():
        if path.startswith('frameworks/'):
            try:
                doc = yaml.safe_load(text) or {}
            except yaml.YAMLError:
                continue
            if isinstance(doc, dict):
                out.append(doc)
    return out


def not_editable(files: dict, archetype_id: str) -> str | None:
    """Why the method's session cannot be edited in the dialog, in the
    athlete's words, or None. The frameworks that list it in a day's pool —
    else all of the method's — must write their loads as they are."""
    frameworks = _frameworks(files)
    listing = [f for f in frameworks
               if any(archetype_id in (c or {}).get('archetypes', []) for c in (f.get('categories') or {}).values())]
    running = listing or frameworks
    if not running or any(f.get('progression_model') != 'as_written' for f in running):
        return ('This method works its numbers out week by week, which the editor does not write. '
                'Change its sessions with Revise.')
    if any(path.startswith(('contract', 'training_contract')) for path in files or {}):
        return 'This method runs as a training contract; change its sessions with Revise.'
    return None


def _exercise_name(cat: dict, ex_id) -> str:
    ex = cat['exercises'].get(ex_id) if ex_id else None
    return (ex or {}).get('name') or str(ex_id or 'An exercise').replace('_', ' ')


def reading(arch: dict, cat: dict) -> list[dict]:
    """What the program reads of each slot, in order, with nothing that only
    names it (its role, its group's id): the exercises, the slot's kind and
    where it sits, its stage, intensity and notes, the prescription of its
    first weeks in words, and what the dialog does not show."""
    from src import session_blocks
    from src.analytics.exercise_series import prescribed_text
    from src.progression import calculate_load
    slots = arch.get('slots') or []
    at = {s.get('role'): i for i, s in enumerate(slots)}
    groups: dict = {}
    repeats: dict = {}
    out = []
    for i, s in enumerate(slots):
        flt = s.get('exercise_filter') or {}
        ids = list(flt.get('exercise_ids') or [])
        ex = cat['exercises'].get(ids[0]) if ids else None
        gid = (s.get('group') or {}).get('id')
        loads = []
        for week in (1, 2, 5):
            try:
                loads.append(prescribed_text(calculate_load(ex or {}, s, 'as_written', week, 'build',
                                                            'intermediate', False)))
            except Exception:  # noqa: BLE001 — a slot the engine cannot word is compared by its fields
                loads.append(None)
        out.append({
            'exercises': ids,
            'filter': {k: v for k, v in flt.items() if k not in ('exercise_ids', 'ordered')},
            'type': s.get('slot_type'),
            'parent': at.get(s.get('parent_slot_role')) if s.get('parent_slot_role') else None,
            'group': (groups.setdefault(gid, i), (s.get('group') or {}).get('kind')) if gid else None,
            # Rounds of blocks by where they start and what they say, not their id.
            'repeat': (repeats.setdefault(rep['id'], i), *(rep.get(k) for k in (
                'rounds', 'rest_sec', 'for_time', 'time_cap_sec', 'rest_after_sec', 'notes')))
            if isinstance((rep := s.get('repeat')), dict) and rep.get('id') else None,
            'stage': session_blocks.stage_of(s.get('role'), s.get('stage')),
            'title': session_blocks.step_name(s.get('role')),
            'intensity': s.get('intensity'),
            'rest': s.get('rest_sec') or 0,
            'rest_after': s.get('rest_after_sec') or 0,
            'notes': s.get('notes') or None,
            'loads': loads,
            'other': {k: v for k, v in s.items() if k not in EDITOR_KEYS},
        })
    return out


def _seconds(value) -> str:
    return f'{value} s' if value else 'not at all'


def _slot_losses(before: dict, after: dict | None, cat: dict) -> list[str]:
    name = _exercise_name(cat, (before['exercises'] or [None])[0])
    if after is None:
        return [f'{name} would be left out.']
    out = []
    if before['exercises'] != after['exercises']:
        if len(before['exercises']) > 1:
            names = ' or '.join(_exercise_name(cat, e) for e in before['exercises'])
            out.append(f'{name} offers {names}; the editor keeps one.')
        else:
            out.append(f'{name} would become {_exercise_name(cat, (after["exercises"] or [None])[0])}.')
    if before['filter'] and before['filter'] != after['filter']:
        out.append(f'{name} is picked by its movement, which the editor does not write.')
    if (before['type'], before['parent'], before['group']) != (after['type'], after['parent'], after['group']):
        out.append(f'{name} would sit in its block differently.')
    if before['repeat'] != after['repeat']:
        out.append(f'{name} would be done in other rounds.' if before['repeat']
                   else f'{name} would be done in rounds with other blocks.')
    if before['stage'] != after['stage']:
        out.append(f'{name} would move from {before["stage"]} to {after["stage"]}.')
    if before['title'] != after['title'] and before['title']:
        out.append(f'{name} would lose its heading ({before["title"]}).')
    if before['intensity'] != after['intensity']:
        out.append(f'{name} would lose its own intensity ({before["intensity"]}).' if before['intensity']
                   else f'{name} would take an intensity of {after["intensity"]}.')
    if before['loads'] != after['loads']:
        was = next((t for t in before['loads'] if t), None)
        now = next((t for t in after['loads'] if t), None)
        out.append(f'{name} would read "{now}" instead of "{was}".' if was and now
                   else f'{name} would be prescribed differently.')
    if before['rest'] != after['rest']:
        out.append(f'{name} would rest {_seconds(after["rest"])} instead of {_seconds(before["rest"])}.')
    if before['rest_after'] != after['rest_after']:
        out.append(f'{name} would rest {_seconds(after["rest_after"])} after its block instead of '
                   f'{_seconds(before["rest_after"])}.')
    if before['notes'] != after['notes']:
        out.append(f'{name} would lose part of its note.')
    for key in before['other']:
        if before['other'][key] != after['other'].get(key):
            out.append(f'{name} would lose {_FIELD_WORDS.get(key, "something the editor does not show")}.')
    return out


def losses(original: dict, rewritten: dict, cat: dict) -> list[str]:
    """What writing the session back would change for the program, in words;
    empty when nothing. Each slot is compared with the one that is still it
    (the same exercise in the same kind of slot, in order), as a save keeps it."""
    before, after = reading(original, cat), reading(rewritten, cat)
    unused = list(range(len(after)))
    out: list[str] = []
    for slot in before:
        match = next((i for i in unused if after[i]['exercises'][:1] == slot['exercises'][:1]
                      and after[i]['type'] == slot['type']), None)
        if match is None:
            match = next((i for i in unused if after[i]['type'] == slot['type']), None)
        if match is not None:
            unused.remove(match)
        out += _slot_losses(slot, after[match] if match is not None else None, cat)
    for i in unused:
        out.append(f'{_exercise_name(cat, (after[i]["exercises"] or [None])[0])} would be added.')
    had, has = set(original.get('required_equipment') or []), set(rewritten.get('required_equipment') or [])
    for e in sorted(had - has):
        out.append(f'It would no longer ask for {e.replace("_", " ")}.')
    for e in sorted(has - had):
        out.append(f'It would also ask for {e.replace("_", " ")}.')
    return list(dict.fromkeys(out))


def _lead_id(slot: dict):
    return ((slot.get('exercise_filter') or {}).get('exercise_ids') or [None])[0]


def _kept_of_slots(original: list[dict], rewritten: list[dict]) -> list[dict]:
    """The dialog's slots, each that is still a slot of the method's — the same
    exercise in the same kind of slot, taken in order — keeping what the
    dialog does not show of it: its role, the method's own keys, its choice of
    exercises, a movement's own intensity where the dialog has one a block
    (a piece's later movements, a group's after its first, a hold's), and a
    rest the method wrote on each movement of a group. The stage is the
    dialog's, written only where the role does not already say it, so a
    warm-up's slots still open the day it is composed into."""
    from src import session_blocks
    unused = list(range(len(original)))
    out = []
    firsts, seen = set(), set()      # the dialog's roles that lead their group
    for slot in rewritten:
        gid = (slot.get('group') or {}).get('id')
        if gid and gid not in seen:
            seen.add(gid)
            firsts.add(slot['role'])
    had_rest: set = set()   # the dialog's roles of group members the method gave a rest of their own
    renamed: dict = {}      # the dialog's role → the method's, for a slot still the method's
    method_groups: set = set()
    for slot in rewritten:
        slot = dict(slot)
        slot['_stage'] = slot.pop('stage', None) or 'main'
        match = next((i for i in unused if _lead_id(original[i]) == _lead_id(slot)
                      and original[i].get('slot_type') == slot.get('slot_type')), None)
        if match is not None:
            unused.remove(match)
            was = original[match]
            for key, value in was.items():
                if key not in EDITOR_KEYS:
                    slot[key] = value
            slot['exercise_filter'] = was['exercise_filter']
            follows = slot.get('parent_slot_role') or (slot.get('group') and slot['role'] not in firsts) \
                or slot.get('slot_type') in ('static_hold', 'skill_practice')
            if follows:
                if was.get('intensity'):
                    slot['intensity'] = was['intensity']
                else:
                    slot.pop('intensity', None)
            if slot.get('slot_type') == 'rounds_for_time' and 'rest_sec' not in was and not slot.get('rest_sec'):
                # The method wrote no rest: rounds for time (progression's as_written reading).
                slot.pop('rest_sec', None)
            if slot.get('group') and was.get('rest_sec') is not None:
                had_rest.add(slot['role'])
            # Its role too: a block's title is its role in words ("Easy skipping").
            renamed[slot['role']] = was.get('role') or slot['role']
            key = f"group:{(slot.get('group') or {}).get('id')}"
            was_gid = (was.get('group') or {}).get('id')
            # A group keeps the method's id; a group the dialog split off gets its own.
            if was_gid and slot.get('group') and key not in renamed and was_gid not in method_groups:
                renamed[key] = was_gid
                method_groups.add(was_gid)
        out.append(slot)
    # The dialog says a group's rest once, on its last movement; a method that
    # wrote it on each movement keeps it there, at the group's rest.
    for slot in out:
        if slot['role'] in had_rest and slot.get('rest_sec') is None:
            rest = next((o.get('rest_sec') for o in reversed(out)
                         if (o.get('group') or {}).get('id') == slot['group']['id'] and o.get('rest_sec') is not None), None)
            if rest is not None:
                slot['rest_sec'] = rest
    kept = set(renamed.values())
    for slot in out:
        role = renamed.get(slot['role'])
        if role is None:
            # A slot the dialog added: its own role, unless the method's has it.
            role, n = slot['role'], 2
            while role in kept or role in method_groups:
                role, n = f"{slot['role']}_{n}", n + 1
            renamed[slot['role']] = role
            kept.add(role)
    for slot in out:
        slot['role'] = renamed[slot['role']]
        if slot.get('parent_slot_role'):
            slot['parent_slot_role'] = renamed.get(slot['parent_slot_role'], slot['parent_slot_role'])
        if slot.get('group'):
            gid = slot['group']['id']
            slot['group'] = {**slot['group'], 'id': renamed.get(f'group:{gid}') or renamed.get(gid, gid)}
        stage = slot.pop('_stage')
        if session_blocks.stage_of(slot['role'], None) != stage:
            slot['stage'] = stage
    return out


def merged(original: dict, rewritten: dict, cat: dict) -> dict:
    """The archetype as stored with the dialog's version written over it: its
    slots, name, notes, modality and minutes; every other key the method's.
    Equipment is what the exercises need, what the method named that no
    exercise of it implied, and what it named that they still need."""
    out = {k: v for k, v in original.items() if k not in WRITTEN_TOP and not k.startswith('_')}
    for key in WRITTEN_TOP:
        if rewritten.get(key) is not None:
            out[key] = rewritten[key]
    out['slots'] = _kept_of_slots(original.get('slots') or [], rewritten['slots'])
    def needs(slots, union=False):
        # A slot that offers several exercises needs what every one of them needs.
        out = set()
        for slot in slots:
            kits = [set((cat['exercises'].get(x) or {}).get('equipment') or [])
                    for x in (slot.get('exercise_filter') or {}).get('exercise_ids') or []]
            if kits:
                out |= set.union(*kits) if union else set.intersection(*kits)
        return out
    written = original.get('required_equipment') or []
    # What the exercises need — an id the schema knows, or one the method named
    # (an implement of its own vocabulary) — and what the method named that no
    # exercise of it implied (open space).
    own = [e for e in written if e not in needs(original.get('slots') or [], union=True)]
    wanted = needs(out['slots'])
    equipment = sorted({e for e in wanted if e in cat['equipment'] or e in written} | set(own))
    if equipment:
        out['required_equipment'] = equipment
    else:
        out.pop('required_equipment', None)
    return out


def read(arch: dict, cat: dict) -> tuple[dict, list[str]]:
    """The session as the dialog edits it, and what saving it unchanged would
    change for the program (empty: nothing)."""
    from src import session_blocks
    session = manual_builder.from_archetype(arch)
    unnamed = [f'{session_blocks.step_name(s.get("role"))} is picked by its movement, which the editor does not write.'
               for s in arch.get('slots') or [] if not _lead_id(s)]
    if unnamed:
        return session, unnamed
    rewritten, problems = manual_builder.to_archetype(session, arch['id'], cat)
    if rewritten is None:
        return session, [f'The editor cannot write this session back: {p["message"]}' for p in problems] \
            or ['The editor cannot write this session back.']
    return session, losses(arch, merged(arch, rewritten, cat), cat)


def written(files: dict, archetype_id: str, session: dict, cat: dict) -> tuple[dict | None, dict | None, list[dict]]:
    """(the package's files with the session written in, the archetype,
    problems): the dialog's session merged into the stored archetype at its own
    path. Problems name the block and movement, as the hand-built save's do."""
    path = archetype_path(files, archetype_id)
    if path is None:
        return None, None, [{'block': None, 'movement': None, 'field': None, 'message': 'This session is not in the method.'}]
    original = yaml.safe_load(files[path]) or {}
    rewritten, problems = manual_builder.to_archetype(session, archetype_id, cat)
    if rewritten is None:
        return None, None, problems
    arch = merged(original, rewritten, cat)
    if session.get('minutes') is None and original.get('duration_estimate_minutes'):
        # The method's own estimate, moved by what the edit adds or takes away
        # (the dialog sends none; its own estimate is rougher than the author's).
        base, _ = manual_builder.to_archetype(manual_builder.from_archetype(original), archetype_id, cat)
        if base is not None:
            arch['duration_estimate_minutes'] = max(5, original['duration_estimate_minutes']
                                                    + manual_builder.minutes_of(rewritten['slots'])
                                                    - manual_builder.minutes_of(base['slots']))
    return {**files, path: yaml.safe_dump(arch, sort_keys=False, allow_unicode=True, width=100)}, arch, []
