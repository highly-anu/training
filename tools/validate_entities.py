#!/usr/bin/env python3
"""
Validate training system YAML entity files against their JSON schemas.

Usage:
    python tools/validate_entities.py data/packages/horsemen_gpp/frameworks/gpp_circuits.yaml
    python tools/validate_entities.py data/packages/horsemen_gpp/
    python tools/validate_entities.py --all

Requires: jsonschema  (pip install jsonschema)
"""
import sys
import os
import glob
import json
import argparse

import yaml

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed. Run: pip install jsonschema")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Schema detection: infer which schema applies to a file/directory
# ---------------------------------------------------------------------------

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SCHEMA_DIR = os.path.join(_ROOT, 'docs', 'schemas')

_PATH_TO_SCHEMA = {
    'philosophies': 'philosophy.schema.json',
    'frameworks':   'framework.schema.json',
    'modalities':   'modality.schema.json',
    'archetypes':   'archetype.schema.json',
    'exercises':    'exercise.schema.json',
    'goals':        'goal_profile.schema.json',
    # benchmarks: detected by path in _detect_schema — the list files against
    # benchmark.schema.json; cell_standards.yaml keeps its nested format
}

# Schemas that wrap a list (exercises file has top-level `exercises:` list)
_LIST_SCHEMAS = {'exercises'}


def _detect_schema(path: str) -> tuple[str | None, bool]:
    """Return (schema_filename, is_list_file) for a given path, or (None, False)."""
    norm = path.replace('\\', '/')
    basename = os.path.basename(norm)
    if basename == 'training_contract.yaml':
        return 'training_contract.schema.json', False
    # Vertical packages name files rather than nesting them in a typed directory.
    if basename == 'philosophy.yaml':
        return 'philosophy.schema.json', False
    if basename == 'exercises.yaml':
        return 'exercise.schema.json', True
    if basename == 'analytics.yaml':
        return 'analytics.schema.json', False
    if basename == 'watch.yaml':
        return 'watch.schema.json', False
    if basename == 'briefing.yaml':
        return 'briefing.schema.json', False
    if basename == 'fidelity.yaml':
        return 'fidelity.schema.json', False
    if basename == 'source_weeks.yaml':
        return 'source_weeks.schema.json', False
    if basename == 'recovery_regions.yaml':
        return 'recovery_regions.schema.json', False
    if basename in ('intensities.yaml', 'training_levels.yaml', 'progression.yaml') and '/commons/' in norm:
        return basename.replace('.yaml', '.schema.json'), False
    # The standards' list files (benchmarks_data.commons_files); the order of
    # their categories; The Cell's file keeps its own nested format and stays
    # unvalidated. A package's own standards: standards.yaml in its folder.
    if '/data/benchmarks/' in norm and basename == 'categories.yaml':
        return 'standard_categories.schema.json', False
    if '/data/benchmarks/' in norm and basename.endswith('.yaml') and basename != 'cell_standards.yaml':
        return 'benchmark.schema.json', True
    if basename == 'standards.yaml' and os.path.exists(os.path.join(os.path.dirname(path), 'philosophy.yaml')):
        return 'standards.schema.json', False
    if basename == 'vocabulary.yaml' and os.path.exists(os.path.join(os.path.dirname(path), 'philosophy.yaml')):
        return 'vocabulary.schema.json', False
    for part in norm.split('/'):
        if part in _PATH_TO_SCHEMA:
            return _PATH_TO_SCHEMA[part], part in _LIST_SCHEMAS
    return None, False


def _load_schema(schema_filename: str) -> dict:
    path = os.path.join(_SCHEMA_DIR, schema_filename)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Extra checks beyond JSON Schema
# ---------------------------------------------------------------------------

def _extra_checks(data: dict, schema_filename: str, path: str | None = None) -> list[str]:
    """Return a list of error strings for checks not covered by JSON Schema."""
    errors = []

    if schema_filename in ('archetype.schema.json', 'exercise.schema.json') and data.get('icon'):
        # A workout icon is one the commons vocabulary lists (src/session_icon.py).
        sys.path.insert(0, _ROOT)
        from src import session_icon
        if data['icon'] not in session_icon.icon_ids():
            errors.append(f"icon '{data['icon']}' is not in data/commons/workout_icons.json")

    if schema_filename == 'philosophy.schema.json' and path:
        # Track and phase ids unique; every phase's framework is this package's.
        sys.path.insert(0, _ROOT)
        from src import phases
        fw_dir = os.path.join(os.path.dirname(path), 'frameworks')
        own = {os.path.splitext(os.path.basename(f))[0]
               for f in glob.glob(os.path.join(fw_dir, '*.yaml'))}
        errors.extend(phases.validate_philosophy_tracks(data, own))
        # Each test a phase declares is one of this package's test archetypes.
        own_tests, pool_only = {}, {}
        for f in glob.glob(os.path.join(os.path.dirname(path), 'archetypes', '**', '*.yaml'), recursive=True):
            with open(f, encoding='utf-8') as fh:
                arch = yaml.safe_load(fh) or {}
            own_tests[arch.get('id')] = 'test' in arch
            pool_only[arch.get('id')] = bool(arch.get('pool_only'))
        frameworks = {}
        for f in glob.glob(os.path.join(fw_dir, '*.yaml')):
            with open(f, encoding='utf-8') as fh:
                fw = yaml.safe_load(fh) or {}
            frameworks[fw.get('id')] = fw
        pooled = set()
        for track in data.get('tracks') or []:
            for ph in track.get('phases') or []:
                # A week template names its framework's day categories, whose
                # pools are this package's pool-only named workouts.
                if not ph.get('week_templates'):
                    continue
                fw = frameworks.get(ph.get('framework_id')) or {}
                cats = fw.get('categories') or {}
                where = f"{track.get('id')}/{ph.get('id')}"
                if not cats:
                    errors.append(f"{where}: week_templates on a framework with no categories")
                named = {c for w in ph['week_templates'] for d in w if d != 'rest'
                         for c in ([d] if isinstance(d, str) else d if isinstance(d, list) else d['categories'])}
                named |= set(ph.get('drop_order') or [])
                # What opens or closes a day: the framework's, a category's own,
                # a template day's.
                for which in ('warm_up', 'cool_down'):
                    if fw.get(f'{which}_category'):
                        named.add(fw[f'{which}_category'])
                    named |= {c[which] for c in cats.values() if isinstance(c.get(which), str)}
                    named |= {d[which] for w in ph['week_templates'] for d in w
                              if isinstance(d, dict) and isinstance(d.get(which), str)}
                for c in sorted(named - set(cats)):
                    errors.append(f"{where}: day category '{c}' is not in {fw.get('id')}'s categories")
                for cid, cat in cats.items():
                    for other in cat.get('fallback') or []:
                        if other not in cats:
                            errors.append(f"{fw.get('id')}: category '{cid}' falls back to unknown '{other}'")
                    for aid in cat['archetypes']:
                        pooled.add(aid)
                        if aid not in pool_only and aid not in _borrowed_archetypes(data):
                            errors.append(f"{fw.get('id')}: category '{cid}' names '{aid}', not an archetype of this "
                                          "package or of one it borrows sessions from")
        for aid, flag in pool_only.items():
            if flag and aid not in pooled and frameworks:
                errors.append(f"'{aid}' is pool_only but no day category of a templated phase names it")
        for track in data.get('tracks') or []:
            for ph in track.get('phases') or []:
                for t in ph.get('tests') or []:
                    for aid in t.get('archetypes') or ([t['archetype']] if t.get('archetype') else []):
                        if aid not in own_tests:
                            errors.append(f"{track.get('id')}/{ph.get('id')}: test '{aid}' is not an archetype of this package")
                        elif not own_tests[aid]:
                            errors.append(f"{track.get('id')}/{ph.get('id')}: '{aid}' is tested but declares no `test:`")

    if schema_filename == 'archetype.schema.json':
        # A standard slot points at a standard that exists, with a result its
        # slot type and the standard's metric agree on, and an exercise it
        # names; a test has at least one.
        sys.path.insert(0, _ROOT)
        from src import standard_tests
        from src.analytics import benchmarks_data
        known = benchmarks_data.by_id()
        scored = 0
        for slot in data.get('slots') or []:
            if not slot.get('standard'):
                continue
            scored += 1
            ref = standard_tests.standard_ref(slot)
            b = known.get(ref['id'])
            if b is None:
                errors.append(f"slot '{slot.get('role')}': unknown standard '{ref['id']}'")
                continue
            errors.extend(f"slot '{slot.get('role')}': {e}" for e in _standard_reference_errors(path, ref['id'], b))
            kind = ref.get('result')
            spec = standard_tests.RESULTS.get(kind or '')
            if spec is None:
                errors.append(f"slot '{slot.get('role')}': no result kind fits slot type "
                              f"'{slot.get('slot_type')}' and metric '{b['metric_type']}' — say `result:`")
            elif b['metric_type'] not in spec['metrics']:
                errors.append(f"slot '{slot.get('role')}': result '{kind}' cannot be a {b['metric_type']} "
                              f"({ref['id']})")
            if not (slot.get('exercise_filter') or {}).get('exercise_ids'):
                errors.append(f"slot '{slot.get('role')}' measures {ref['id']} but names no exercise_ids")
        if 'test' in data and not scored:
            errors.append("a test archetype with no slot that measures a standard")
        # A rep scheme is one count a round: as long as its piece's rounds, and
        # never beside a single count.
        rounds_of = {s.get('role'): s.get('rounds') for s in data.get('slots') or []}
        for slot in data.get('slots') or []:
            scheme = slot.get('rep_scheme')
            if not scheme:
                continue
            if slot.get('reps_per_round'):
                errors.append(f"slot '{slot.get('role')}': rep_scheme and reps_per_round both given")
            rounds = slot.get('rounds') or rounds_of.get(slot.get('parent_slot_role'))
            if rounds and rounds != len(scheme):
                errors.append(f"slot '{slot.get('role')}': rep_scheme {scheme} in {rounds} rounds")
        errors.extend(_repeat_errors(data.get('slots') or []))

    if schema_filename == 'benchmark.schema.json':
        # A standard's `derived_from` lifts link it to every program that
        # schedules one (analytics.benchmarks.program_standards): an id no
        # package owns links it to nothing (three did, until 2026-10-23).
        sys.path.insert(0, _ROOT)
        from src import loader
        catalog, _ = loader.load_all_exercises()
        for ex_id in (data.get('derived_from') or {}).get('exercises') or []:
            if ex_id not in catalog:
                errors.append(f"derived_from names '{ex_id}', which no package's exercises.yaml has")

    if schema_filename == 'framework.schema.json':
        # intensity_distribution must sum to 1.0
        dist = data.get('intensity_distribution') or {}
        if dist:
            total = sum(dist.values())
            if not (0.995 <= total <= 1.005):
                errors.append(
                    f"intensity_distribution sums to {total:.4f}, expected 1.0 "
                    f"(values: {dict(dist)})"
                )

    if schema_filename == 'goal_profile.schema.json':
        # priorities must sum to ~1.0
        priorities = data.get('priorities') or {}
        if priorities:
            total = sum(priorities.values())
            if not (0.95 <= total <= 1.05):
                errors.append(
                    f"priorities sum to {total:.3f}, expected ~1.0 ±0.05 "
                    f"(values: {dict(priorities)})"
                )

    return errors


def _borrowed_archetypes(philosophy: dict) -> set:
    """The archetype ids of the packages a philosophy borrows sessions from
    (`borrows_from` with `kinds` naming archetypes, or naming no kind): a day
    category may pool one of those beside the package's own."""
    sys.path.insert(0, _ROOT)
    from src import loader
    out: set = set()
    for entry in philosophy.get('borrows_from') or []:
        entry = {'package': entry} if isinstance(entry, str) else entry
        if 'archetypes' not in (entry.get('kinds') or ['archetypes']):
            continue
        listed = set(entry.get('archetypes') or [])
        try:
            folder = loader.package_dir(entry.get('package'))
        except Exception:
            continue
        for f in glob.glob(os.path.join(folder or '', 'archetypes', '**', '*.yaml'), recursive=True):
            with open(f, encoding='utf-8') as fh:
                aid = (yaml.safe_load(fh) or {}).get('id')
            if aid and (not listed or aid in listed):
                out.add(aid)
    return out


def _category_errors(item: dict, own: set) -> list[str]:
    """A standard's category is one of data/benchmarks/categories.yaml, or one
    its own package's standards.yaml declares (`own`)."""
    if not item.get('category'):
        return []
    with open(os.path.join(_ROOT, 'data', 'benchmarks', 'categories.yaml'), encoding='utf-8') as f:
        commons = {c['id'] for c in (yaml.safe_load(f) or {}).get('categories') or []}
    if item['category'] in commons | own:
        return []
    return [f"category '{item['category']}' is in neither data/benchmarks/categories.yaml nor this "
            "package's own categories"]


def _package_of(path: str) -> str | None:
    """The package folder a file is in (the nearest one up with a philosophy.yaml)."""
    folder = os.path.dirname(os.path.abspath(path))
    for _ in range(6):
        if os.path.exists(os.path.join(folder, 'philosophy.yaml')):
            return folder
        folder = os.path.dirname(folder)
    return None


def _vocabulary_equipment(pkg_dir: str) -> set:
    """The implements a package may name beyond the commons': its own
    vocabulary.yaml's and those of the packages it borrows from."""
    def read(folder, name):
        try:
            with open(os.path.join(folder, name), encoding='utf-8') as fh:
                doc = yaml.safe_load(fh)
            return doc if isinstance(doc, dict) else {}
        except (OSError, yaml.YAMLError):
            return {}
    folders = [pkg_dir]
    borrows = read(pkg_dir, 'philosophy.yaml').get('borrows_from') or []
    if borrows:
        if _ROOT not in sys.path:
            sys.path.insert(0, _ROOT)
        from src import loader
        folders += [loader.package_dir(b) for b in borrows if isinstance(b, str)]
    return {e.get('id') for f in folders for e in read(f, 'vocabulary.yaml').get('equipment') or []
            if isinstance(e, dict) and e.get('id')}


def _with_package_equipment(schema: dict, path: str) -> dict:
    """The schema with its equipment enums — generated from the commons' list —
    widened by what the file's package adds in its vocabulary.yaml."""
    pkg_dir = _package_of(path) if path else None
    extra = sorted(_vocabulary_equipment(pkg_dir)) if pkg_dir else []
    if not extra:
        return schema

    def widen(node):
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                enum = value.get('items', {}).get('enum') if isinstance(value, dict) \
                    and isinstance(value.get('items'), dict) else None
                if key in ('equipment', 'required_equipment') and isinstance(enum, list):
                    out[key] = {**value, 'items': {**value['items'], 'enum': enum + [e for e in extra if e not in enum]}}
                else:
                    out[key] = widen(value)
            return out
        return [widen(v) for v in node] if isinstance(node, list) else node
    return widen(schema)


def _commons_vocabulary() -> dict:
    """What the commons define that a package's vocabulary.yaml is checked
    against: modality ids and the tints they use, movement patterns, body
    regions, families, injury flags, progression models."""
    commons = os.path.join(_ROOT, 'data', 'commons')
    modalities, tints = set(), set()
    for f in glob.glob(os.path.join(commons, 'modalities', '*.yaml')):
        with open(f, encoding='utf-8') as fh:
            mod = yaml.safe_load(fh) or {}
        modalities.add(mod.get('id'))
        tints.add((mod.get('display') or {}).get('tint'))
    with open(os.path.join(commons, 'recovery_regions.yaml'), encoding='utf-8') as fh:
        regions = yaml.safe_load(fh) or {}
    with open(os.path.join(commons, 'modality_families.json'), encoding='utf-8') as fh:
        families = set((json.load(fh).get('families') or {}))
    with open(os.path.join(commons, 'constraints', 'injury_flags.yaml'), encoding='utf-8') as fh:
        flags = {f.get('id') for f in (yaml.safe_load(fh) or {}).get('injury_flags') or []}
    models = set(_load_schema('framework.schema.json')['properties']['progression_model'].get('enum') or [])
    with open(os.path.join(commons, 'constraints', 'equipment.yaml'), encoding='utf-8') as fh:
        listed = (yaml.safe_load(fh) or {}).get('equipment') or []
    equipment = {e.get('id') for e in listed} | {a for e in listed for a in e.get('aliases') or []} | {'none'}
    return {'equipment': equipment,'modalities': modalities, 'tints': tints - {None}, 'families': families, 'flags': flags,
            'models': models, 'regions': set(regions.get('regions') or {}),
            'patterns': set(regions.get('patterns') or {}) | set(regions.get('unloaded') or [])}


def _package_vocabulary_errors(data: dict, schema: dict) -> list[str]:
    """A package's vocabulary.yaml: its shape; each modality a modality
    (modality.schema.json) with a family, a progression model and a tint the
    commons know; each pattern's regions and injury flags the commons'; every
    id new. (An id another package declares fails the --all collision gate.)"""
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as e:
        return [e.message]
    errors, commons = [], _commons_vocabulary()
    modality_schema = _load_schema('modality.schema.json')
    own = {m.get('id') for m in data.get('modalities') or []}
    for i, mod in enumerate(data.get('modalities') or []):
        where = f"modalities[{i}] ({mod.get('id', '?')})"
        try:   # a modality, less the key only a package's carries
            jsonschema.validate(instance={k: v for k, v in mod.items() if k != 'family'}, schema=modality_schema)
        except jsonschema.ValidationError as e:
            errors.append(f'{where}: {e.message}')
            continue
        if mod['id'] in commons['modalities']:
            errors.append(f"{where}: the commons already define '{mod['id']}' (data/commons/modalities); "
                          'a package modality needs an id of its own')
        if mod['family'] not in commons['families']:
            errors.append(f"{where}: family '{mod['family']}' is not one of {sorted(commons['families'])} "
                          '(data/commons/modality_families.json)')
        if mod['progression_model'] not in commons['models']:
            errors.append(f"{where}: progression_model '{mod['progression_model']}' is not one of the engine's "
                          f"({sorted(commons['models'])})")
        if mod['display']['tint'] not in commons['tints']:
            errors.append(f"{where}: display.tint '{mod['display']['tint']}' is not a colour family the clients "
                          f"carry ({sorted(commons['tints'])})")
        for key in ('compatible_in_session_with', 'incompatible_in_session_with'):
            for other in mod.get(key) or []:
                if other not in commons['modalities'] and other not in own:
                    errors.append(f"{where}: {key} names '{other}', which is neither a commons modality nor this "
                                  "package's")
    for i, item in enumerate(data.get('equipment') or []):
        if item['id'] in commons['equipment']:
            errors.append(f"equipment[{i}] ({item['id']}): the commons already list '{item['id']}' "
                          '(data/commons/constraints/equipment.yaml, an id or an alias); a package implement needs '
                          'an id of its own')
    seen = set()
    for i, pat in enumerate(data.get('movement_patterns') or []):
        where = f"movement_patterns[{i}] ({pat.get('id', '?')})"
        if pat['id'] in commons['patterns']:
            errors.append(f"{where}: the commons already define '{pat['id']}' (data/commons/recovery_regions.yaml); "
                          'a package pattern needs an id of its own')
        if pat['id'] in seen:
            errors.append(f'{where}: declared twice')
        seen.add(pat['id'])
        for region in pat['regions']:
            if region not in commons['regions']:
                errors.append(f"{where}: region '{region}' is not one of {sorted(commons['regions'])}")
        for flag in pat['excluded_by']:
            if flag not in commons['flags']:
                errors.append(f"{where}: excluded_by names '{flag}', which is not an injury flag "
                              '(data/commons/constraints/injury_flags.yaml)')
    return errors


def _package_standards_errors(data: dict, schema: dict, path: str) -> list[str]:
    """A package's standards.yaml: the file's shape, each entry against
    benchmark.schema.json, each category known, each id new. (An id another
    package declares fails the --all collision gate.)"""
    errors = []
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as e:
        return [e.message]
    entry_schema = _load_schema('benchmark.schema.json')
    own = {c['id'] for c in data.get('categories') or []}
    with_commons = set()
    for fname in sorted(glob.glob(os.path.join(_ROOT, 'data', 'benchmarks', '*.yaml'))):
        if os.path.basename(fname) in ('categories.yaml', 'cell_standards.yaml'):
            continue
        with open(fname, encoding='utf-8') as f:
            with_commons |= {e.get('id') for e in (yaml.safe_load(f) or [])}
    for i, item in enumerate(data.get('standards') or []):
        where = f"[{i}] ({item.get('id', '?')})"
        try:
            jsonschema.validate(instance=item, schema=entry_schema)
        except jsonschema.ValidationError as e:
            errors.append(f"{where}: {e.message}")
            continue
        errors.extend(f'{where}: {e}' for e in _category_errors(item, own))
        if item['id'] in with_commons or item['id'].startswith('cell_'):
            errors.append(f"{where}: the commons already define '{item['id']}' (data/benchmarks/); "
                          'a package standard needs an id of its own')
    return errors


def _repeat_errors(slots: list) -> list[str]:
    """Rounds of blocks (a slot's `repeat`): its slots are consecutive, carry
    the same object, and a piece's movements are in their piece's rounds."""
    errors: list[str] = []
    seen: dict = {}
    closed: set = set()
    previous = None
    by_role = {s.get('role'): s for s in slots if isinstance(s, dict)}
    for slot in slots:
        if not isinstance(slot, dict):
            continue
        rep = slot.get('repeat') if isinstance(slot.get('repeat'), dict) else None
        rid = rep.get('id') if rep else None
        if previous and previous != rid:
            closed.add(previous)
        if rid:
            if rid in closed:
                errors.append(f"slot '{slot.get('role')}': repeat '{rid}' is not one run of slots")
            elif rid in seen and seen[rid] != rep:
                errors.append(f"slot '{slot.get('role')}': repeat '{rid}' differs from its first slot's")
            seen.setdefault(rid, rep)
        parent = by_role.get(slot.get('parent_slot_role'))
        if parent is not None and (parent.get('repeat') or None) != (rep or None):
            errors.append(f"slot '{slot.get('role')}': not in the same rounds as its piece "
                          f"'{slot.get('parent_slot_role')}'")
        previous = rid
    return errors


def _standard_reference_errors(path: str | None, sid: str, b: dict) -> list[str]:
    """A package's standard may be referenced by that package and by a
    philosophy that borrows from it, as its exercises may."""
    owner = b.get('package')
    if not owner or not path:
        return []
    parts = os.path.abspath(path).replace('\\', '/').split('/')
    if 'archetypes' not in parts:
        return []
    pkg_dir = '/'.join(parts[:parts.index('archetypes')])
    pkg = os.path.basename(pkg_dir)
    if pkg == owner:
        return []
    try:
        with open(os.path.join(pkg_dir, 'philosophy.yaml'), encoding='utf-8') as f:
            borrows = (yaml.safe_load(f) or {}).get('borrows_from') or []
    except OSError:
        borrows = []
    if owner in borrows:
        return []
    return [f"standard '{sid}' is {owner}'s, and {pkg} does not borrow from {owner}"]


def _package_catalogs() -> dict[str, set]:
    """Each package's exercise ids, with those of the packages it borrows from."""
    own, borrows = {}, {}
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from src import loader   # the folder the loader reads (TRAINING_PACKAGES_DIR in a test)
    for pkg_dir in sorted(glob.glob(os.path.join(loader._PACKAGES_DIR, '*'))):
        pkg = os.path.basename(pkg_dir)
        ex_path = os.path.join(pkg_dir, 'exercises.yaml')
        if not os.path.exists(ex_path):
            continue
        with open(ex_path, encoding='utf-8') as f:
            data = yaml.safe_load(f) or []
        items = data if isinstance(data, list) else (data.get('exercises') or [])
        own[pkg] = {e.get('id') for e in items}
        with open(os.path.join(pkg_dir, 'philosophy.yaml'), encoding='utf-8') as f:
            borrows[pkg] = [b['package'] for b in (yaml.safe_load(f) or {}).get('borrows_from') or []]
    return {pkg: ids.union(*(own.get(b, set()) for b in borrows[pkg])) for pkg, ids in own.items()}


def _injury_flag_errors(data: dict) -> list[str]:
    """Every exercise an injury flag names exists, and each substitution pair
    is declared together in one package: a program draws only on its own
    packages, so a pair split across two could never be given."""
    catalogs = _package_catalogs()
    every = set().union(*catalogs.values())
    errors = []
    for flag in data.get('injury_flags') or []:
        fid = flag.get('id')
        for eid in flag.get('excluded_exercises') or []:
            if eid not in every:
                errors.append(f"{fid}: excluded exercise {eid!r} is in no package")
        for mod in flag.get('modified_exercises') or []:
            was, use = mod.get('instead_of'), mod.get('use')
            if not any(was in ids and use in ids for ids in catalogs.values()):
                errors.append(f"{fid}: {was!r} -> {use!r} are not declared together in any package")
    return errors


# ---------------------------------------------------------------------------
# Validation logic
# ---------------------------------------------------------------------------

def validate_file(path: str, verbose: bool = True) -> list[str]:
    """Validate a single YAML file. Returns list of error strings (empty = OK)."""
    errors = []

    # Load YAML
    try:
        with open(path, encoding='utf-8') as f:
            data = yaml.safe_load(f)
    except Exception as e:
        return [f"YAML parse error: {e}"]

    if data is None:
        return ["File is empty"]

    if os.path.basename(path) == 'injury_flags.yaml':
        return _injury_flag_errors(data)

    schema_filename, is_list_file = _detect_schema(path)
    if schema_filename is None:
        if verbose:
            print(f"  SKIP  {path} (no schema detected for this path)")
        return []

    schema = _with_package_equipment(_load_schema(schema_filename), path)

    # For exercise files: validate each item in the list individually
    if is_list_file:
        # An exercises file may wrap its list; a standards file is the list.
        items = data if isinstance(data, list) else (data.get('exercises') or [])
        if not isinstance(items, list):
            return [f"Expected top-level 'exercises:' list, got {type(items).__name__}"]
        for i, item in enumerate(items):
            try:
                jsonschema.validate(instance=item, schema=schema)
            except jsonschema.ValidationError as e:
                errors.append(f"[{i}] ({item.get('id', '?')}): {e.message}")
            extra = _extra_checks(item, schema_filename)
            errors.extend(f"[{i}] ({item.get('id', '?')}): {e}" for e in extra)
            if schema_filename == 'benchmark.schema.json':
                errors.extend(f"[{i}] ({item.get('id', '?')}): {e}" for e in _category_errors(item, set()))
    elif schema_filename == 'standards.schema.json':
        errors.extend(_package_standards_errors(data, schema, path))
    elif schema_filename == 'vocabulary.schema.json':
        errors.extend(_package_vocabulary_errors(data, schema))
    else:
        try:
            jsonschema.validate(instance=data, schema=schema)
        except jsonschema.ValidationError as e:
            errors.append(e.message)
        # The checks beside the schema read the package's other files (a
        # philosophy its frameworks and archetypes, a slot its standards). One
        # of those that does not parse or is not the shape expected is that
        # file's own finding; here it must be an error, never a raise — the
        # gate for one package (src/package_gate.py) runs this on files nobody
        # has read.
        try:
            extra = _extra_checks(data, schema_filename, path)
        except Exception as e:  # noqa: BLE001
            extra = [f"could not be checked against the package's other files ({type(e).__name__}: "
                     f"{str(e).splitlines()[0] if str(e) else 'no detail'}); fix the file that does not load first"]
        errors.extend(extra)

    return errors


def validate_path(path: str, verbose: bool = True) -> dict[str, list[str]]:
    """Validate a file or directory. Returns {filepath: [errors]}."""
    results = {}
    path = os.path.abspath(path)

    if os.path.isfile(path):
        results[path] = validate_file(path, verbose)
    elif os.path.isdir(path):
        for yaml_path in sorted(glob.glob(os.path.join(path, '**', '*.yaml'), recursive=True)):
            results[yaml_path] = validate_file(yaml_path, verbose)
    else:
        print(f"ERROR: path not found: {path}")

    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description='Validate training system YAML entity files against JSON schemas.'
    )
    parser.add_argument(
        'paths',
        nargs='*',
        help='YAML file(s) or directories to validate'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Validate all entity files in data/'
    )
    parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='Only print errors, suppress OK messages'
    )
    args = parser.parse_args()

    if not args.paths and not args.all:
        parser.print_help()
        sys.exit(0)

    targets = list(args.paths)
    if args.all:
        # Everything lives under data/packages/ since the vertical migration; the
        # old top-level data/<type>/ directories are gone, so --all used to find
        # nothing and report "0/0 files valid".
        if _ROOT not in sys.path:
            sys.path.insert(0, _ROOT)
        from src import loader
        packages_dir = loader._PACKAGES_DIR   # the folder the loader reads
        if os.path.isdir(packages_dir):
            targets.append(packages_dir)
        commons_dir = os.path.join(_ROOT, 'data', 'commons')
        if os.path.isdir(commons_dir):
            targets.append(commons_dir)
        benchmarks_dir = os.path.join(_ROOT, 'data', 'benchmarks')
        if os.path.isdir(benchmarks_dir):
            targets.append(benchmarks_dir)

    all_results: dict[str, list[str]] = {}
    for target in targets:
        all_results.update(validate_path(target, verbose=not args.quiet))

    def _safe_print(msg: str):
        """Print with ASCII fallback for terminals that don't support Unicode."""
        try:
            print(msg)
        except UnicodeEncodeError:
            print(msg.encode('ascii', errors='replace').decode('ascii'))

    # Print results
    total_files = 0
    error_files = 0
    skip_files = 0

    for filepath, errors in all_results.items():
        rel = os.path.relpath(filepath, _ROOT)
        if errors is None:
            skip_files += 1
            continue
        total_files += 1
        if errors:
            error_files += 1
            _safe_print(f"  FAIL  {rel}")
            for e in errors:
                _safe_print(f"        - {e}")
        elif not args.quiet:
            _safe_print(f"  OK    {rel}")

    # Ids two packages declare: the loader keeps one copy without a word
    # (the first archetype, the last framework in the library, the last media
    # entry), so a dropped-in package could reshape another's sessions.
    # Exercise ids are shared by design; each package keeps its prescription.
    collided = []
    if args.all:
        sys.path.insert(0, _ROOT)
        from src import portability
        collided = portability.id_collisions()
        for c in collided:
            _safe_print(f"  FAIL  {c['kind']} '{c['id']}' is declared by {', '.join(c['packages'])} "
                        f"(the loader keeps {c['kept']}); give each package its own id")

    print()
    ok_files = total_files - error_files
    print(f"Results: {ok_files}/{total_files} files valid"
          + (f", {skip_files} skipped" if skip_files else "")
          + (f"; {len(collided)} id(s) two packages declare" if collided else ""))

    if error_files or collided:
        sys.exit(1)


if __name__ == '__main__':
    main()
