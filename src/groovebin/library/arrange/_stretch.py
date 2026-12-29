"""Where a bar's fill is: what its drums play once its hats, rides and cymbals have stopped."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable, Sequence

from ...events import Note
from ..pattern import SIXTEENTH
from ._kit import Kit

EARLY = SIXTEENTH // 2
MIN_STROKES = 3


def near(ticks: Sequence[int], tick: int, within: float) -> bool:
    """Whether one of ``ticks``, in order, is within ``within`` of ``tick``."""
    i = bisect_left(ticks, tick - within)
    return i < len(ticks) and ticks[i] <= tick + within


def fill_start(notes: Iterable[Note], kit: Kit, bar: int, beat: float, early: int = EARLY) -> int:
    """The tick, from a bar's line, its fill starts on: the first beat after its last hi-hat (its pedal aside), ride or
    cymbal stroke, one up to a 32nd (``early``) ahead of a beat counting on it. ``bar`` when they play to its end, 0
    when it has none. A last one that is a ride's bell, with the whole beat before its own free of them, is an accent in
    the fill."""
    struck = sorted((int((n.tick + early) // beat), n.tick, n.pitch in kit.bells) for n in notes if kit.keeps_time(n.pitch))
    if struck and struck[-1][-1] and struck[-1][0] - (struck[-2][0] if len(struck) > 1 else -1) >= 2:
        struck.pop()
    return min(round((struck[-1][0] + 1) * beat), bar) if struck else 0


def is_fill(notes: Sequence[Note], kit: Kit, bar: int, beat: int) -> bool:
    """Whether a bar ends in a fill: a beat or more of it with no hi-hat, ride or cymbal, holding three snare or tom
    strokes."""
    start = fill_start(notes, kit, bar, beat)
    return sum(n.tick >= start - EARLY and (n.pitch in kit.snare or n.pitch in kit.toms) for n in notes) >= MIN_STROKES
