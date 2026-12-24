"""Drum bars picked to a riff: beats only, whole patterns in their own order, and of those the phrase whose kicks and
snares fall on the riff's notes. A riff is its rhythm alone, as bars of sixteenths, read from notes or a typed lane."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import log2
from typing import NamedTuple

from .._given import given
from ..events import Note
from ..timing import MeterMap
from .beat import MAX_STROKES_A_SECOND, MAX_TIMEKEEPING_A_SECOND, MIN_TIMEKEEPING, TWO_FOUR, beats, heard
from .drum_picker import least_cost
from .generate import FILL_EVERY, Bar, Pick, Pool, nearest
from .groove import bar_steps, landing_bar
from .index import MAX_BARS
from .pattern import meter_text

CHANGE = 3     # what a change of pattern costs, in misses
LANE_RULE = "a riff lane holds only x, - and . steps, with | between bars"


class RiffBar(NamedTuple):
    """A bar of ``steps`` sixteenths, bit 0 the first: the steps a note starts on and those one sounds on, which hold
    every step it starts on."""
    steps: int
    onsets: int
    sounding: int


@dataclass(frozen=True)
class Fit:
    """How a phrase sits with the riff: its bars, its misses (`misses`), its changes of pattern, read on the groove
    under a fill, and how many of the pool's patterns are a beat at ``bpm``."""
    bars: int
    misses: int
    changes: int
    beats: int
    patterns: int
    bpm: float | None


def _steps(sig: tuple[int, int]) -> int:
    if not (steps := bar_steps(sig)):
        raise ValueError(f"a bar of {meter_text(sig)} holds no whole number of sixteenths: no riff is read in it")
    return steps


def _wrong_length(number: int, found: int, sig: tuple[int, int], steps: int) -> str:
    return f"bar {number} of the riff has {found} step(s): a bar of {meter_text(sig)} has {steps}"


def sixteenth(tick: int, ppq: int) -> int:
    """The sixteenth nearest ``tick``, the later of two as near, counted from tick 0."""
    return (8 * tick + ppq) // (2 * ppq)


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
    for n in notes:
        start = sixteenth(n.tick, meters.ppq)
        stop = min(max(sixteenth(n.end, meters.ppq), start + 1), bars * steps)
        if start >= 0:
            onsets |= 1 << start
        if stop > 0:
            sounding |= (1 << stop) - (1 << max(start, 0))
    bar_mask = (1 << steps) - 1
    return tuple(RiffBar(steps, onsets >> k * steps & bar_mask, sounding >> k * steps & bar_mask) for k in range(bars))


def is_lane(text: str) -> bool:
    """Whether ``text`` holds only the characters a riff lane is typed in (`parse_lane`)."""
    return not set(text) - set("x-.|")


def parse_lane(text: str, sig: tuple[int, int]) -> tuple[RiffBar, ...]:
    """A riff typed a step per sixteenth: ``x`` a note starting, ``-`` one still sounding, ``.`` silence, with ``|``
    between bars of ``sig``."""
    steps, bars, before = _steps(sig), [], "."
    if not is_lane(text):
        raise ValueError(f"{given(text)}: {LANE_RULE}")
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


def laid[T](riff: Sequence[T], bars: int) -> tuple[T, ...]:
    """``riff`` repeating or cut to ``bars`` bars."""
    if not 1 <= bars <= MAX_BARS:
        raise ValueError(f"a phrase of {bars} bar(s): 1 to {MAX_BARS}")
    if not riff:
        raise ValueError("the riff has no bar")
    return tuple(riff[k % len(riff)] for k in range(bars))


def _laid(pool: Pool, riff: Sequence[RiffBar], bars: int) -> tuple[RiffBar, ...]:
    out = laid(riff, bars)
    steps = _steps(pool.sig)
    for number, bar in enumerate(riff, 1):
        if bar.steps != steps:
            raise ValueError(_wrong_length(number, bar.steps, pool.sig, steps))
    return out


def misses(kick: int, snare: int, bar: RiffBar) -> int:
    """The steps where a kick or a snare strikes and no note of the riff starts, or one starts and neither strikes; 0
    for a bar no note starts in."""
    return ((kick | snare) ^ bar.onsets).bit_count() if bar.onsets else 0


def _onto(before: Bar | None) -> int:
    return before.carried if before else 0


def _at(bpm: float | None) -> str:
    return "at its own tempo" if bpm is None else f"at {bpm:g} bpm"


def tempo_tie(bar: Bar, bpm: float | None) -> int:
    """How far ``bar``'s tagged tempo is from ``bpm`` by ratio, half and double alike; 0 with either missing."""
    return 0 if bpm is None or bar.tempo is None else round(1000 * abs(log2(bar.tempo / bpm)))


def beats_or_refuse(pool: Pool, bpm: float | None) -> Pool:
    """`beat.beats` of ``pool`` at ``bpm``, refused where no pattern is one."""
    drums = beats(pool, bpm)
    if not drums.patterns:
        two_four = pool.sig == TWO_FOUR
        raise ValueError(f"none of the {len(pool.patterns)} pattern(s) is a beat {_at(bpm)}: every bar of a beat has a kick, a snare "
                         f"or sidestick on {'an eighth' if two_four else 'a beat'} after the first, {MIN_TIMEKEEPING} "
                         f"timekeeping strokes or more and no tom, and plays at most {MAX_STROKES_A_SECOND:g} strokes a "
                         f"second, at most {MAX_TIMEKEEPING_A_SECOND:g} of them timekeeping"
                         + ("; in 2/4 the hi-hat's pedal is a timekeeping stroke" if two_four else ""))
    return drums


def pick_riff(pool: Pool, bars: int, rng: random.Random, *, fills: bool = False, riff: Sequence[RiffBar],
              bpm: float | None = None) -> list[Pick]:
    """``bars`` picks for ``riff``, repeating or cut to them (`laid`), from the patterns of ``pool`` that are a beat at
    ``bpm`` (`beat.beats`), each entered at its first bar and played in its own order: the sequence with the fewest
    `misses`, a change of pattern counting as `CHANGE`. Of equal sequences, the one whose bars' tagged tempos are
    nearest ``bpm`` by ratio, then the one ``rng`` favours. With ``fills`` every fourth bar is, of the fills that are
    not too busy at ``bpm``, the one leaving the fewest misses in its own bar and the next, then the nearest to the bar
    it replaces, then ``rng``'s. A bar is read with what the pick before it plays onto its line (`Bar.carried`) and
    with its sidestick as a snare. A pick's distance is its misses; a fill's is its steps from the bar it replaces."""
    asked = _laid(pool, riff, bars)
    drums, steps = beats_or_refuse(pool, bpm), asked[0].steps
    if fills and not drums.fills:
        raise ValueError(f"none of the {len(pool.fills)} fill bar(s) plays at most {MAX_STROKES_A_SECOND:g} strokes a "
                         f"second {_at(bpm)}")
    grooves = drums.bars
    ties = [tempo_tie(b, bpm) for b in grooves]
    unit = bars * (max(ties) + 1) + 1     # more than the ties a phrase can add up, so they only order equal misses

    def missed(bar: Bar, onto: int, here: RiffBar) -> int:
        return misses(*heard(bar, steps, onto), here)

    def costs(here: RiffBar, onto: int) -> list[int]:
        return [missed(b, onto, here) * unit + tie for b, tie in zip(grooves, ties, strict=True)]

    per = {here: {onto: costs(here, onto) for onto in {0} | {b.carried for b in grooves}} for here in set(asked)}
    path = least_cost(drums, [per[here][0] for here in asked], rng, change=CHANGE * unit,
                      after=[per[here] for here in asked], first_only=True)
    picks: list[Pick] = []
    for k, (bar, here) in enumerate(zip(path, asked, strict=True), 1):
        onto = _onto(picks[-1].bar if picks else None)
        if fills and k % FILL_EVERY == 0:
            fill_misses = [missed(f, onto, here) + (missed(path[k], f.carried, asked[k]) if k < bars else 0)
                           for f in drums.fills]
            low = min(fill_misses)
            fewest = tuple(f for f, n in zip(drums.fills, fill_misses, strict=True) if n == low)
            fill, near = nearest(fewest, bar.onsets, rng)
            picks.append(Pick(fill, True, near, bar))
        else:
            picks.append(Pick(bar, False, missed(bar, onto, here)))
    return picks


def fit(pool: Pool, picks: Sequence[Pick], riff: Sequence[RiffBar], bpm: float | None = None) -> Fit:
    """How ``picks`` from ``pool`` sit with ``riff``, repeating or cut to them, the beats counted at ``bpm``."""
    asked = _laid(pool, riff, len(picks))
    steps = asked[0].steps
    missed = sum(misses(*heard(p.bar, steps, _onto(picks[k - 1].bar if k else None)), here)
                 for k, (p, here) in enumerate(zip(picks, asked, strict=True)))
    grooves = [p.replaces or p.bar for p in picks]
    return Fit(len(picks), missed, sum(pool.following(a) is not b for a, b in pairwise(grooves)),
               len(beats(pool, bpm).patterns), len(pool.patterns), bpm)
