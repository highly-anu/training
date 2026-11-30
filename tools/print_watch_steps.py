#!/usr/bin/env python
"""Every session of a package as the watches and the phone's player get it.

For each distinct session a package generates (the ideal athlete of every
track, and each level a contract is written for): its steps in order — name,
slot type, the screen it resolves to (template, the two fields, the lines),
its stage — and what the session writes only in words: a warm-up or cool-down
with no step, a clock with no interval screen, a rest no screen counts, a
superset the screens run one movement after the other (src/prose_structure.py).
Then the package's watch.yaml entries no session reached.

Read it after touching a package's archetypes, contract or watch.yaml, the
watch vocabulary or the encoder. A step's note (its cue) is drawn during the
step by no watch today: the Garmin never shows it, the Apple Watch lists it
before the start, the phone keeps it behind Notes — so what a note says must
be a step to be seen.

    SUPABASE_URL='' .venv/bin/python tools/print_watch_steps.py wildman_kettlebell
    SUPABASE_URL='' .venv/bin/python tools/print_watch_steps.py --all --findings [--out /tmp/steps.md]
        [--weeks 4] [--packages-dir <dir with one more package>]
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('SUPABASE_URL', '')

from src import loader, prose_structure, watch_coverage  # noqa: E402


def _session(s: dict, findings_only: bool) -> list[str]:
    if findings_only and not s['findings']:
        return []
    out = [f"### {s['name']} (`{s['archetype_id']}`) — {s['track']}"
           + (f" / {s['phase']}" if s['phase'] else '') + f" · {s['profile']}",
           f"icon {s['icon'] or '—'} · screens {s['screens_bytes']} B"
           + (f" · screens from `{s['package']}`" if s.get('package') else ''), '']
    if not findings_only:
        out += ['| # | Step | Slot type | Screen | A | B | Lines | Stage | Note |', '|---|---|---|---|---|---|---|---|---|']
        for i, st in enumerate(s['steps'], 1):
            name = ('↳ ' if st['parent'] else '') + (st['name'] or '') + (' *(no exercise)*' if st['meta'] else '')
            note = ' + '.join(w for w, on in (('cue', st['cue']), ('load note', st['load_note'])) if on) or '—'
            out.append(f"| {i} | {name}<br>`{st['role']}` · {st['load'] or ''} | {st['slot_type']} | {st['template']} "
                       f"| {st['a']} | {st['b']} | {st['lines']}{': ' + st['focus'] if st['lines'] == 'focus' and st['focus'] else ''} "
                       f"| {st['stage']} | {note} |")
        out.append('')
    for f in s['findings']:
        out.append(f"- **{f['code']}** {prose_structure.say(f)}")
    if s['findings']:
        out.append('')
    return out


def render(result: dict, findings_only: bool = False) -> str:
    out = ['# Sessions as the watches and the phone get them', '']
    for pkg, entry in sorted(result.items()):
        out += [f'## {pkg}', '',
                f"{entry['programs']} programs, {len(entry['sessions'])} distinct sessions"
                + (f"; refused: {', '.join(entry['refused'])}" if entry['refused'] else ''), '']
        counts = {k: v for k, v in entry['counts'].items() if v}
        out += ['Findings: ' + (', '.join(f'{k} {v}' for k, v in sorted(counts.items())) or 'none'), '']
        for d in entry['dead']:
            out.append(f'- **dead_override** `{d}`')
        if entry['dead']:
            out.append('')
        for s in entry['sessions']:
            out += _session(s, findings_only)
    return '\n'.join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('package', nargs='?')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--findings', action='store_true', help='only the sessions with findings, without their steps')
    ap.add_argument('--weeks', type=int, help='at most this many weeks of each program')
    ap.add_argument('--packages-dir', help="an overlay: a folder of packages added to the shipped ones")
    ap.add_argument('--out')
    args = ap.parse_args()
    if not args.package and not args.all:
        ap.error('name a package or pass --all')

    def run() -> str:
        return render(watch_coverage.review(args.package, max_weeks=args.weeks), args.findings)

    if args.packages_dir:
        with loader.overlay(os.path.abspath(args.packages_dir)):
            text = run()
    else:
        text = run()
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(text + '\n')
        print(f'wrote {args.out}')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
