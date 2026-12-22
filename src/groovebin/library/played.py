"""A typed kick and snare played exactly in a phrase's groove bars, around what the picked bars play. A stroke counts
on the sixteenth nearest its start; a fill's strokes stay, and so does one a groove bar plays onto a fill's
downbeat."""

from __future__ import annotations

import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from typing import NamedTuple, cast

from ..events import Note
from ..maps import drum_map
from .groove import VOICES, Bar, sidesticks
from .pattern import SIXTEENTH, bar_ticks

KICK, SNARE = VOICES.index("kick"), VOICES.index("snare")
SIDESTICK, OTHER = -1, -2
LOUD = 64
DEFAULT_VELOCITY = 100


class Played(NamedTuple):
    added: int
    left_out: int


def check(rhythm: Sequence[Bar], voices: Sequence[int], sig: tuple[int, int]) -> None:
    """Refuses a rhythm with no bars, with lanes other than a kick, a snare or both, or with a bar that is not one of
    ``sig``'s in sixteenths."""
    if not rhythm or not set(voices) <= {KICK, SNARE} or not voices:
        raise ValueError("a typed rhythm gives a kick lane, a snare lane or both")
    steps = bar_ticks(sig) // SIXTEENTH
    for number, typed in enumerate(rhythm, 1):
        if typed.steps != steps:
            raise ValueError(f"bar {number} of the rhythm has {typed.steps} step(s): a bar of {sig[0]}/{sig[1]} "
                             f"has {steps}")


def play(notes: Sequence[Note], bars_of: Sequence[int], fills: Sequence[bool], *, rhythm: Sequence[Bar],
         voices: Sequence[int], map_name: str, sig: tuple[int, int]) -> tuple[list[Note], list[Note], tuple[Played, ...]]:
    """``rhythm``'s lanes for ``voices`` played exactly in each bar of the phrase ``fills`` does not mark, but for a
    stroke a fill plays onto its downbeat, over ``notes`` in ``map_name``, each from the bar ``bars_of`` gives: the
    notes kept, the strokes added (on their sixteenths, not yet moved) and each bar's strokes added and left out. A
    stroke added has the channel and length of a stroke of its drum, from its own bar where it has one; with no stroke
    of its drum in the phrase, the first note's channel."""
    check(rhythm, voices, sig)
    steps, bars = bar_ticks(sig) // SIXTEENTH, len(fills)
    kit = drum_map(map_name)
    drums = dict.fromkeys(sidesticks(map_name), SIDESTICK) | dict.fromkeys(kit.family("kick"), KICK)
    drums |= dict.fromkeys(kit.family("snare"), SNARE)
    where = [divmod((n.tick + SIXTEENTH // 2) // SIXTEENTH, steps) for n in notes]

    def typed(bar: int, drum: int) -> int:
        lanes = rhythm[bar % len(rhythm)]
        return lanes.kick if drum == KICK else lanes.snare

    kept, left = [], [0] * bars
    for n, src, (k, s) in zip(notes, bars_of, where, strict=True):
        drum = drums.get(n.pitch, OTHER)
        groove = not fills[src] and (k == bars or not fills[k])
        if groove and (drum in voices and not typed(k, drum) >> s & 1 or drum == SIDESTICK and SNARE in voices):
            left[min(k, bars - 1)] += 1
        else:
            kept.append(n)
    strokes, added = [], [0] * bars
    for k in range(bars):
        for drum in () if fills[k] else sorted(set(voices)):
            ours = [n for n, (b, _s) in zip(notes, where, strict=True) if b == k and drums.get(n.pitch) == drum]
            struck = {s for (b, s), n in zip(where, notes, strict=True) if b == k and drums.get(n.pitch) == drum}
            alike = _alike(ours or [n for n in notes if drums.get(n.pitch) == drum])
            for s in (s for s in range(steps) if typed(k, drum) >> s & 1 and s not in struck):
                tick = (k * steps + s) * SIXTEENTH
                if alike is None:
                    pitch = cast(int, kit.find(VOICES[drum]))       # every drum map names a kick and a snare
                    channel = notes[0].channel if notes else 10
                    strokes.append(Note(tick, SIXTEENTH // 2, channel, pitch, DEFAULT_VELOCITY))
                else:
                    strokes.append(replace(alike, tick=tick))
                added[k] += 1
    return kept, strokes, tuple(Played(a, lo) for a, lo in zip(added, left, strict=True))


def _alike(strokes: list[Note]) -> Note | None:
    """The first of ``strokes`` with their commonest note, at their median velocity, those at `LOUD` or more alone
    where there are any; None with no strokes."""
    loud = [n for n in strokes if n.velocity >= LOUD] or strokes
    if not loud:
        return None
    pitch = Counter(n.pitch for n in loud).most_common(1)[0][0]
    first = next(n for n in loud if n.pitch == pitch)
    return replace(first, velocity=round(statistics.median(n.velocity for n in loud)))
