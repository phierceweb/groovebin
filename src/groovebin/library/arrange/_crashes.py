"""Where a section's crashes go: on a kick or a snare, the downbeats first, spread over the section."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import replace
from itertools import islice, takewhile
from math import floor

from ...events import Note
from ..pattern import SIXTEENTH
from ._kit import Kit
from ._layout import Place
from .source import Beat
from ._stretch import EARLY, near

TOGETHER = 0.02
SOFTEST = 108
SPREAD = (0, 4, 2, 6, 1, 5, 3, 7)


def together(beat: Beat) -> float:
    """The ticks in 20 ms at the beat's tempo: strokes no farther apart are one hit."""
    return TOGETHER * beat.bpm / 60 * 960


def _lines(place: Place, beat: Beat) -> Iterator[int]:
    """The section's beats in the order they take a crash: its first downbeat, each after a fill, then the downbeats
    spread over every eight bars, then the beats from the bar's middle one on, then those before it."""
    bars, count = place.section.bars, beat.bar // beat.beat
    spread = [b for r in SPREAD for b in range(r, bars, len(SPREAD))]
    after = [(f.end - place.start) // beat.bar for f in place.fills if f.end < place.end]
    order = [(b, 0) for b in (0, *after, *spread)]
    order += [(b, k) for k in (*range(max(count // 2, 1), count), *range(1, count // 2)) for b in spread]
    for b, k in dict.fromkeys(order):
        yield place.start + b * beat.bar + k * beat.beat


def _solid(place: Place, kit: Kit) -> list[Note]:
    """The groove's kicks and snares, in order."""
    return sorted((n for n in place.drums if n.pitch in kit.kick or n.pitch in kit.snare), key=lambda n: n.tick)


def _hit(solid: list[Note], tick: int, within: float) -> list[Note]:
    """Those of ``solid`` within ``within`` ticks of ``tick``, the nearest first."""
    first = bisect_left(solid, tick - within, key=lambda n: n.tick)
    hits = list(takewhile(lambda n: n.tick <= tick + within, islice(solid, first, None)))
    return sorted(hits, key=lambda n: (abs(n.tick - tick), n.tick))


def place_crashes(place: Place, beat: Beat, kit: Kit) -> None:
    """Write the section's crashes, each in place of the hand strokes within a 32nd of it: as many as its rate times its
    bars, a half rounded up, or as many beats as have a kick or snare of the groove within 20 ms."""
    if place.section.crashes is None:
        return
    place.asked = floor(round(place.section.crashes * place.section.bars, 6) + 0.5)
    solid = _solid(place, kit)
    for line in _lines(place, beat):
        if len(place.crashes) == place.asked:
            break
        hits = _hit(solid, line, together(beat))
        if hits:
            place.crashes.append(Note(hits[0].tick, SIXTEENTH, hits[0].channel, kit.crashes[0], SOFTEST))
    place.crashes.sort(key=lambda n: n.tick)
    struck = [c.tick for c in place.crashes]
    place.hands = [n for n in place.hands if not near(struck, n.tick, EARLY)]


def voice_crashes(places: list[Place], beat: Beat, kit: Kit) -> None:
    """The crashes on the kit's first two cymbals by turns through the song, each as loud as the kick or snare under it
    and 108 or more, or as its section says."""
    turn = 0
    for place in places:
        voiced, solid = [], _solid(place, kit)
        for c in place.crashes:
            loudest = max(n.velocity for n in _hit(solid, c.tick, together(beat)))
            velocity = place.section.crash_velocity or max(loudest, SOFTEST)
            voiced.append(replace(c, pitch=kit.crashes[turn % len(kit.crashes)], velocity=velocity))
            turn += 1
        place.crashes = voiced
