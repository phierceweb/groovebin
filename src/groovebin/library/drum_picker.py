"""Drum bars picked to a typed kick and snare — a picker, not a model. The sequence of pool bars with the fewest
sixteenths where a typed lane and the bar differ, a change of pattern costing one such step, so one pattern plays
in its own order for as long as it fits."""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence

from . import groove
from .beat import toms
from .generate import FILL_EVERY, Bar, Pick, Pool, nearest
from .index import MAX_BARS
from .pattern import SIXTEENTH, bar_ticks
from .played import check

CHANGE = 1
KICK, SNARE = groove.VOICES.index("kick"), groove.VOICES.index("snare")


def least_cost(pool: Pool, costs: Sequence[Sequence[float]], rng: random.Random, *, change: int,
               after: Sequence[Mapping[int, Sequence[int]]] | None = None, first_only: bool = False) -> list[Bar]:
    """One pool bar per entry of ``costs``, which gives each of ``pool.bars`` its cost there: the sequence with the
    least total, where infinity keeps a bar out of that place and a bar that is not the one after the bar before it in its own pattern costs ``change``; among
    sequences of equal cost, the one entering fewer patterns past their first bar, then the one ``rng`` favours.
    With ``after``, a bar that follows one whose ``carried`` is not 0 costs ``after[entry][carried]`` in place of
    ``costs[entry]``. With ``first_only`` a pattern is entered at its first bar only, at the start and after a
    change."""
    states, bars = pool.bars, len(costs)
    count = len(states)
    at = {id(b): i for i, b in enumerate(states)}
    before = [at[id(pool.patterns[b.key][(b.index - 1) % b.count])] for b in states]
    rank = list(range(count))
    rng.shuffle(rank)
    late, unit = count * (bars + 1), count * (bars + 1) * (bars + 1)
    entry = [rank[i] + (late if b.index else 0) for i, b in enumerate(states)]
    barred = [first_only and b.index != 0 for b in states]
    cost: list[float] = [math.inf if barred[i] else costs[0][i] * unit + entry[i] for i in range(count)]
    onto = [b.carried if after else 0 for b in states]
    kinds = sorted(set(onto))
    kind_before, others = [kinds.index(onto[i]) for i in before], range(1, len(kinds))
    came: list[tuple[list[int], bytearray]] = []     # the cheapest bar of each kind before a step, and the kind jumped from
    for k in range(1, bars):
        there = [after[k][kind] if after and kind else costs[k] for kind in kinds]
        best = [min((i for i in range(count) if onto[i] == kind), key=cost.__getitem__) for kind in kinds]
        jumps = [cost[i] + change * unit for i in best]
        new: list[float] = [0] * count
        jumped = bytearray(count)
        for i in range(count):
            stay = cost[before[i]] + there[kind_before[i]][i] * unit
            jump, kind = jumps[0] + there[0][i] * unit, 0
            for j in others:
                if (other := jumps[j] + there[j][i] * unit) < jump:
                    jump, kind = other, j
            if barred[i] or stay <= jump + entry[i]:
                new[i] = stay
            else:
                new[i], jumped[i] = jump + entry[i], kind + 1
        cost = new
        came.append((best, jumped))
    i = min(range(count), key=cost.__getitem__)
    path = [i]
    for best, jumped in reversed(came):
        i = best[jumped[i] - 1] if jumped[i] else before[i]
        path.append(i)
    return [states[i] for i in reversed(path)]


def pick_drums(pool: Pool, bars: int, rng: random.Random, *, fills: bool = False, rhythm: Sequence[groove.Bar],
               voices: Sequence[int]) -> list[Pick]:
    """``bars`` picks for ``rhythm``, its bars repeating, read on the ``voices`` given (kick, snare or both). A groove
    bar that holds a tom is never picked, and a pool with no other is refused. Each step where a bar's lane differs from
    the typed one costs 1, and so does each bar that is not the one after the pick before it in its own pattern; among
    sequences of equal cost, the one entering fewer patterns past their first bar, then the one ``rng`` favours. With
    ``fills`` every fourth bar is the fill nearest the bar it replaces, as `generate` picks it. A pick's distance is
    its steps off."""
    if not 1 <= bars <= MAX_BARS:
        raise ValueError(f"a phrase of {bars} bar(s): 1 to {MAX_BARS}")
    check(rhythm, voices, pool.sig)
    steps = bar_ticks(pool.sig) // SIXTEENTH
    lane = (1 << steps) - 1
    care = (lane if KICK in voices else 0) | (lane << steps if SNARE in voices else 0)
    targets = [(typed.kick | typed.snare << steps) & care for typed in rhythm]
    held = [any(n.pitch in toms(b.map) for n in b.notes) for b in pool.bars]
    if all(held):
        raise ValueError(f"every bar of the {len(pool.patterns)} pattern(s) holds a tom: a typed rhythm is picked from bars "
                         "without one")
    off = [[math.inf if tom else ((b.onsets ^ t) & care).bit_count() for b, tom in zip(pool.bars, held, strict=True)]
           for t in targets]
    path = least_cost(pool, [off[k % len(targets)] for k in range(bars)], rng, change=CHANGE)
    picks = []
    for k, bar in enumerate(path):
        if fills and (k + 1) % FILL_EVERY == 0:
            fill, near = nearest(pool.fills, bar.onsets, rng)
            picks.append(Pick(fill, True, near, bar))
        else:
            picks.append(Pick(bar, False, ((bar.onsets ^ targets[k % len(targets)]) & care).bit_count()))
    return picks
