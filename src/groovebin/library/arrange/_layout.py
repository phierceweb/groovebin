"""The song's bars laid out section by section: which bar of the beat plays in each, and where the fills go."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from ...events import Note
from ._kit import Kit
from .sections import Section
from .source import Beat, Cut
from ._stretch import EARLY, fill_start, is_fill

if TYPE_CHECKING:
    from ._fills import Found, Take

Chooser = Callable[[str], "Found | None"]


@dataclass(slots=True)
class Fill:
    """A fill in the song, ``start`` to ``end`` in ticks of the song: one laid in, or with no ``size`` the beat's own.
    ``bar`` is its bar of the section, from 1; ``take`` the recorded fill it is, None for the beat's own and for a
    paradiddle, which is written; ``kind`` what one laid in is."""
    bar: int
    start: int
    end: int
    notes: list[Note]
    size: str | None = None
    take: Take | None = None
    kind: str | None = None


@dataclass(slots=True)
class Place:
    """A section in the song from tick ``start`` to ``end``: its groove as ``drums`` and ``hands`` (the hi-hats but the
    pedal, and the rides), its fills apart from both. ``missing`` is each (bar, size) no fill was found for. ``bare``:
    it has no hand stroke or cymbal to set; ``evened``: its hands' volumes were; ``steps``: the open hats it goes through."""
    section: Section
    start: int
    end: int
    drums: list[Note] = field(default_factory=list)
    hands: list[Note] = field(default_factory=list)
    fills: list[Fill] = field(default_factory=list)
    missing: list[tuple[int, str]] = field(default_factory=list)
    crashes: list[Note] = field(default_factory=list)
    asked: int = 0
    bare: bool = False
    evened: bool = False
    steps: int = 0


def due(section: Section, bar: int) -> str | None:
    """The size of the fill the section asks for in its bar ``bar``, from 1: the largest N that divides it decides."""
    return next((size for every, size in reversed(section.fills or ()) if bar % every == 0), None)


def lay_out(beat: Beat, cut: Cut, sections: tuple[Section, ...], kit: Kit, choose: Chooser) -> list[Place]:
    """Every section with its bars and fills. A bar the section wants a fill in plays the beat up to it; where ``choose``
    finds none the bar stays. A stroke ahead of the song is held at its start. In a section that sets its fills, a bar of
    the beat that is a fill anywhere else is played as the nearest bar before it that is not, else after it. A beat with
    no hi-hat, ride or cymbal, a hit it ends on aside, has nothing that stops for a fill, so none of its bars is one."""
    timed = any(kit.keeps_time(n.pitch) for n in beat.notes if n.tick < (beat.bars - beat.landing) * beat.bar)
    own = [timed and is_fill(b, kit, beat.bar, beat.beat) for b in cut.bars]
    grooves = [k for k, fills in enumerate(own) if not fills]
    places, first = [], 0
    for section in sections:
        place = Place(section, first * beat.bar, (first + section.bars) * beat.bar)
        for i in range(section.bars):
            k, line = cut.source(first + i, first), (first + i) * beat.bar
            size, found = due(section, i + 1), None
            if size is not None and (found := choose(size)) is None:
                place.missing.append((i + 1, size))
            if section.fills is not None and own[k] and grooves and (found or size is None):
                k = next((g for g in reversed(grooves) if g < k), grooves[0])
            bar = [replace(n, tick=max(line + n.tick, 0)) for n in cut.bars[k]]
            end = line + beat.bar
            if found:
                start = end - found.ticks
                fill = Fill(i + 1, start, end, [replace(n, tick=max(start + n.tick, 0)) for n in found.notes], size, found.take, found.kind)
            elif own[k]:
                fill = Fill(i + 1, line + fill_start(cut.bars[k], kit, beat.bar, beat.beat), end, [])
                fill.notes = [n for n in bar if n.tick >= fill.start - EARLY]
            else:
                fill = None
            if fill:
                place.fills.append(fill)
                bar = [n for n in bar if n.tick < fill.start - EARLY]
            for n in bar:
                (place.hands if kit.hand(n.pitch) else place.drums).append(n)
        places.append(place)
        first += section.bars
    return places
