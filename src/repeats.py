"""Rounds of blocks: several blocks done for their rounds (Fight Gone Bad's
three rounds of five one-minute stations, Murph's run, rounds and run).

An archetype writes them as a `repeat` on every slot of the blocks inside
(src/manual_builder.py), and the load carries it (progression.watch_cues),
since the slot does not survive storage. The generator never reads it: each
slot is filled once, as written. Two readers need its rounds:

- `rounds_of` — what a slot's volume and minutes are multiplied by
  (fidelity, the week's volume, the summary, the planned minutes).
- `unroll` — the watches' steps (api.encode_watch_session, and
  watch_coverage.sketch, which reads programs as the watches get them):
  the blocks inside, step by step, once a round, each step saying its round
  in its `focus` line and carrying `round`, `rounds` and `repeatId`, the rest
  between rounds after a round's last step and the rest after the last round
  after the last (`restAfterSec`) — the last that is not a piece's movement,
  which every client folds into its piece. The watches run a flat list of steps, so
  this is all they need to run it: their clocks, rests and per-round results.

Pure. test_repeats.py.
"""
from __future__ import annotations

KEY = '_repeat'


def of(entry: dict | None) -> dict | None:
    """The rounds a slot or a load is in, if any."""
    rep = (entry or {}).get('repeat')
    return rep if isinstance(rep, dict) and rep.get('id') else None


def rounds_of(entry: dict | None) -> int:
    """How many times the slot or load is done: its rounds of blocks', else once."""
    rep = of(entry)
    try:
        return max(1, int((rep or {}).get('rounds') or 1))
    except (TypeError, ValueError):
        return 1


def round_label(round_: int, rounds: int, for_time: bool = False) -> str:
    """"Round 2 of 3"; one round raced is "For time"."""
    if rounds <= 1:
        return 'For time' if for_time else 'One round'
    return f'Round {round_} of {rounds}'


def unroll(steps: list[dict], key: str = KEY) -> list[dict]:
    """Encoded watch steps with their rounds of blocks written out. A step's
    rounds are under `key` (dropped from every step); a step in none is
    unchanged but for that."""
    out: list[dict] = []
    i = 0
    while i < len(steps):
        rep = steps[i].get(key) if isinstance(steps[i].get(key), dict) else None
        if not rep or not rep.get('id'):
            out.append({k: v for k, v in steps[i].items() if k != key})
            i += 1
            continue
        run = []
        while i < len(steps) and isinstance(steps[i].get(key), dict) and steps[i][key].get('id') == rep['id']:
            run.append(steps[i])
            i += 1
        rounds = rounds_of({'repeat': rep})
        # The rests go on the round's last step that is not a piece's movement:
        # a client folds those into their piece and never ends them.
        last = max((k for k, step in enumerate(run) if not step.get('parentSlotRole')), default=len(run) - 1)
        for r in range(1, rounds + 1):
            for k, step in enumerate(run):
                s = {kk: vv for kk, vv in step.items() if kk != key}
                if rounds > 1 or rep.get('for_time'):
                    label = round_label(r, rounds, bool(rep.get('for_time')))
                    s['focus'] = f"{label} · {s['focus']}" if s.get('focus') else label
                s.update(round=r, rounds=rounds, repeatId=rep['id'])
                if k == last:
                    rest = rep.get('rest_sec') if r < rounds else rep.get('rest_after_sec')
                    if rest:
                        s['restAfterSec'] = rest
                out.append(s)
    return out
