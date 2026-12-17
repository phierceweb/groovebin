"""Drum bars picked to sit with a riff: the fewest kicks and snares in its rests, and the fewest entries with neither.
A riff is its rhythm alone, as bars of sixteenths, read from notes or from a typed lane."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import groupby, pairwise
from typing import NamedTuple

from .._given import given
from ..events import Note
from ..timing import MeterMap
from .drum_picker import least_cost
from .generate import FILL_EVERY, Bar, Pick, Pool, nearest
from .groove import bar_steps, landing_bar
from .index import MAX_BARS
from .pattern import meter_text

REST_STEPS = 2
CHANGE = 1     # what a change of pattern costs, in conflicts


class RiffBar(NamedTuple):
    """A bar of ``steps`` sixteenths, bit 0 the first: the steps a note starts on and those one sounds on, which hold
    every step it starts on."""
    steps: int
    onsets: int
    sounding: int


class Asks(NamedTuple):
    """What a riff's bar asks of the drums: its rest steps, the entries that end a rest, and every onset."""
    steps: int
    rests: int
    entries: int
    onsets: int


class Conflicts(NamedTuple):
    """Kicks and snares on a rest step, and entries with neither on their step."""
    kicks: int
    snares: int
    unmet: int

    @property
    def total(self) -> int:
        return self.kicks + self.snares + self.unmet


@dataclass(frozen=True)
class Fit:
    """How a phrase's picks sit with the riff: each bar's conflicts, how many bars hold a rest, the entries, the misses
    (`misses`) and the changes of pattern, read on the groove under a fill."""
    bars: tuple[Conflicts, ...]
    rests: int
    entries: int
    misses: int
    changes: int

    @property
    def kicks(self) -> int:
        return sum(b.kicks for b in self.bars)

    @property
    def snares(self) -> int:
        return sum(b.snares for b in self.bars)

    @property
    def met(self) -> int:
        return self.entries - sum(b.unmet for b in self.bars)


def _steps(sig: tuple[int, int]) -> int:
    if not (steps := bar_steps(sig)):
        raise ValueError(f"a bar of {meter_text(sig)} holds no whole number of sixteenths: no riff is read in it")
    return steps


def _wrong_length(number: int, found: int, sig: tuple[int, int], steps: int) -> str:
    return f"bar {number} of the riff has {found} step(s): a bar of {meter_text(sig)} has {steps}"


def riff_bars(notes: Iterable[Note], meters: MeterMap) -> tuple[RiffBar, ...]:
    """The bars from bar 1 to the one the last of ``notes`` starts in, one meter throughout. A note sounds from the
    sixteenth its start rounds to up to the one its end rounds to, and for one at least; a start that rounds onto a
    bar line is in the next bar."""
    notes = list(notes)
    bars = landing_bar(max(n.tick for n in notes), meters) if notes else 0
    if bars < 1:
        raise ValueError("the riff has no note")
    if bars > MAX_BARS:
        raise ValueError(f"a riff of {bars} bars: {MAX_BARS} at most")
    sig = meters.meter_at(0)
    for bar in range(2, bars + 1):
        if (other := meters.meter_at(meters.bar_line(bar))) != sig:
            raise ValueError(f"the riff changes meter at bar {bar}, from {meter_text(sig)} to {meter_text(other)}: it is "
                             "followed in one meter")
    steps, onsets, sounding = _steps(sig), 0, 0

    def step(tick: int) -> int:
        return (8 * tick + meters.ppq) // (2 * meters.ppq)

    for n in notes:
        start = step(n.tick)
        stop = min(max(step(n.end), start + 1), bars * steps)
        if start >= 0:
            onsets |= 1 << start
        if stop > 0:
            sounding |= (1 << stop) - (1 << max(start, 0))
    bar_mask = (1 << steps) - 1
    return tuple(RiffBar(steps, onsets >> k * steps & bar_mask, sounding >> k * steps & bar_mask) for k in range(bars))


def parse_lane(text: str, sig: tuple[int, int]) -> tuple[RiffBar, ...]:
    """A riff typed a step per sixteenth: ``x`` a note starting, ``-`` one still sounding, ``.`` silence, with ``|``
    between bars of ``sig``."""
    steps, bars, before = _steps(sig), [], "."
    if set(text) - set("x-.|"):
        raise ValueError(f"{given(text)}: a riff lane holds only x, - and . steps, with | between bars")
    for number, cells in enumerate(text.split("|"), 1):
        if len(cells) != steps:
            raise ValueError(_wrong_length(number, len(cells), sig, steps))
        for at, cell in enumerate(cells, 1):
            if cell == "-" and before == ".":
                raise ValueError(f"step {at} of bar {number} holds a note and none is sounding before it")
            before = cell
        bars.append(RiffBar(steps, sum(1 << s for s, c in enumerate(cells) if c == "x"),
                            sum(1 << s for s, c in enumerate(cells) if c != ".")))
    if not any(b.onsets for b in bars):
        raise ValueError("the riff has no note")
    return tuple(bars)


def asks(riff: Sequence[RiffBar], bars: int) -> tuple[Asks, ...]:
    """What each of ``bars`` bars asks, ``riff`` repeating or cut to them. A rest is `REST_STEPS` silent steps or more
    in a row, counted across bar lines, the time before the first bar and after the last being silent; an entry is
    an onset on the first step after one. A bar the riff is silent through asks nothing."""
    laid = [riff[k % len(riff)] for k in range(bars)]
    sounds = [bool(b.sounding >> s & 1) for b in laid for s in range(b.steps)]
    rest: list[bool] = []
    for sounding, run in groupby(sounds):
        count = len(list(run))
        at_an_end = not rest or len(rest) + count == len(sounds)
        rest += [not sounding and (count >= REST_STEPS or at_an_end)] * count
    out, line = [], 0
    for b in laid:
        here = range(b.steps) if b.sounding else ()
        out.append(Asks(b.steps, sum(1 << s for s in here if rest[line + s]),
                        sum(1 << s for s in here if b.onsets >> s & 1 and (line + s == 0 or rest[line + s - 1])), b.onsets))
        line += b.steps
    return tuple(out)


def conflicts(kick: int, snare: int, bar: Asks) -> Conflicts:
    """How a drum bar's ``kick`` and ``snare`` steps, a bit a sixteenth, sit against a riff's bar."""
    return Conflicts((kick & bar.rests).bit_count(), (snare & bar.rests).bit_count(),
                     (bar.entries & ~(kick | snare)).bit_count())


def misses(kick: int, snare: int, bar: Asks) -> int:
    """The steps where a kick or a snare strikes and no note of the riff starts, or one starts and neither strikes; 0
    for a bar no note starts in."""
    return ((kick | snare) ^ bar.onsets).bit_count() if bar.onsets else 0


def _struck(onsets: int, onto: int, steps: int) -> tuple[int, int]:
    """The kick and the snare steps heard in a bar: its own ``onsets``, and on its first step what the bar before
    plays ``onto`` its line (`generate.carried`)."""
    return onsets & (1 << steps) - 1 | onto & 1, onsets >> steps | onto >> 1


def _onto(before: Bar | None) -> int:
    return before.carried if before else 0


def _own(bar: Bar, steps: int) -> int:
    """``bar``'s onsets with its sidestick's steps among the snare's."""
    return bar.onsets | bar.sidestick << steps


def _asked(pool: Pool, riff: Sequence[RiffBar], bars: int) -> tuple[Asks, ...]:
    if not 1 <= bars <= MAX_BARS:
        raise ValueError(f"a phrase of {bars} bar(s): 1 to {MAX_BARS}")
    if not riff:
        raise ValueError("the riff has no bar")
    steps = _steps(pool.sig)
    for number, bar in enumerate(riff, 1):
        if bar.steps != steps:
            raise ValueError(_wrong_length(number, bar.steps, pool.sig, steps))
    return asks(riff, bars)


def pick_riff(pool: Pool, bars: int, rng: random.Random, *, fills: bool = False, riff: Sequence[RiffBar],
              strike: bool = False) -> list[Pick]:
    """``bars`` picks that sit with ``riff``, repeating or cut to them (`asks`): the sequence with the least total of
    `Conflicts`, each costing 1, and changes of pattern, each costing `CHANGE`. Among sequences of equal cost: with
    ``strike`` the one with the fewest `misses`, then as `least_cost`. With ``fills`` every fourth bar is the fill that
    leaves the phrase the fewest conflicts, then with ``strike`` the fewest misses, then the nearest to the bar it
    replaces, then ``rng``'s. A bar is read with what the pick before it plays onto its line (`Bar.carried`) and with
    its sidestick as a snare. A pick's distance is its conflicts; a fill's is its steps from the bar it replaces."""
    asked = _asked(pool, riff, bars)
    steps = asked[0].steps
    unit = steps * bars + 1     # more than every miss a phrase can hold, so misses only order equal costs

    @cache
    def cost(onsets: int, onto: int, bar: Asks) -> int:
        struck = _struck(onsets, onto, steps)
        return conflicts(*struck, bar).total * unit + (misses(*struck, bar) if strike else 0)

    def costs(bar: Asks, onto: int) -> list[int]:
        each = {onsets: cost(onsets, onto, bar) for onsets in set(owns)}
        return [each[onsets] for onsets in owns]

    grooves = pool.bars
    owns = [_own(b, steps) for b in grooves]
    per = {bar: {onto: costs(bar, onto) for onto in {0} | {b.carried for b in grooves}} for bar in set(asked)}
    path = least_cost(pool, [per[bar][0] for bar in asked], rng, change=CHANGE * unit, after=[per[bar] for bar in asked])
    picks: list[Pick] = []
    for k, (bar, here) in enumerate(zip(path, asked, strict=True), 1):
        onto = _onto(picks[-1].bar if picks else None)
        if fills and k % FILL_EVERY == 0:
            fill_costs = [cost(_own(f, steps), onto, here) + (cost(_own(path[k], steps), f.carried, asked[k]) if k < bars else 0)
                          for f in pool.fills]
            low = min(fill_costs)
            fill, near = nearest(tuple(f for f, c in zip(pool.fills, fill_costs, strict=True) if c == low), bar.onsets, rng)
            picks.append(Pick(fill, True, near, bar))
        else:
            picks.append(Pick(bar, False, conflicts(*_struck(_own(bar, steps), onto, steps), here).total))
    return picks


def fit(pool: Pool, picks: Sequence[Pick], riff: Sequence[RiffBar]) -> Fit:
    """How ``picks`` from ``pool`` sit with ``riff``, repeating or cut to them."""
    asked = _asked(pool, riff, len(picks))
    steps = asked[0].steps
    played = [_struck(_own(p.bar, steps), _onto(picks[k - 1].bar if k else None), steps) for k, p in enumerate(picks)]
    grooves = [p.replaces or p.bar for p in picks]
    return Fit(tuple(conflicts(*v, bar) for v, bar in zip(played, asked, strict=True)),
               sum(bool(b.rests) for b in asked), sum(b.entries.bit_count() for b in asked),
               sum(misses(*v, bar) for v, bar in zip(played, asked, strict=True)),
               sum(pool.following(a) is not b for a, b in pairwise(grooves)))
