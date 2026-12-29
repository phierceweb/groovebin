"""One beat written as a song's sections: its hats, ride, crashes, fills and volumes set for each."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from ...events import Event, Note
from ...song import Part, Song
from ..generate import ended
from ..index import PPQ
from ._crashes import place_crashes, voice_crashes
from ._fills import Fills
from ._hands import lift_pedal, open_up, set_hands
from ._kit import kit
from ._layout import Place, lay_out
from .sections import Section
from .source import Beat, cut
from ._takes import load_takes
from ._volumes import even_hands, find_lender, flat_drums, lend, level_fills

VOLUMES = ("auto", "played")


@dataclass(frozen=True, slots=True)
class Arranged:
    """``places`` is each section as it was written. ``straight``: the beat was long enough to play through;
    ``left_out`` counts its notes that play nowhere. ``flat`` names the drums that were flat, and ``lender`` is the
    pattern their volumes came from, None when none was found."""
    beat: Beat
    seed: int
    notes: tuple[Note, ...]
    bars: int
    places: tuple[Place, ...]
    straight: bool
    left_out: int
    flat: tuple[str, ...]
    lender: str | None
    volumes: str
    indexed: bool

    @property
    def ticks(self) -> int:
        return self.bars * self.beat.bar


def _written(places: list[Place]) -> tuple[Note, ...]:
    """Every note of the song in order, the louder of two on a tick with one note."""
    loudest: dict[tuple[int, int], Note] = {}
    for n in (n for p in places for n in (*p.drums, *p.hands, *p.crashes, *(n for f in p.fills for n in f.notes))):
        same = loudest.get((n.tick, n.pitch))
        if same is None or n.velocity > same.velocity:
            loudest[n.tick, n.pitch] = n
    return tuple(ended(sorted(loudest.values(), key=lambda n: (n.tick, n.pitch))))


def _on_one_channel(places: list[Place], beat: Beat) -> None:
    """The fills laid in, on the channel most of the beat's notes have."""
    used = Counter(n.channel for n in beat.notes)
    channel = min(used, key=lambda c: (-used[c], c), default=10)
    for fill in (f for p in places for f in p.fills if f.size is not None):
        fill.notes = [replace(n, channel=channel) for n in fill.notes]


def as_own_part(sections: Iterable[Section]) -> tuple[Section, ...]:
    """``sections`` for a part that plays straight through: its own fills stay where the text sets none."""
    return tuple(s if "fills" in s.typed else replace(s, fills=None) for s in sections)


def arrange(beat: Beat, sections: Iterable[Section], *, seed: int, db_path: Path | None = None,
            categories: Iterable[str] = (), volumes: str | None = None) -> Arranged:
    """``beat`` written section by section. One as long as the sections together plays straight through, a shorter one
    starts again at each and repeats inside it. A file that plays straight through keeps its fills and volumes unless
    ``fills`` is typed and ``volumes`` given. Fills, and the take that lends volumes, come from the index at ``db_path``,
    held to ``categories`` where any are named; with no index there are none. ``volumes`` is ``auto`` or ``played``."""
    if volumes is not None and volumes not in VOLUMES:
        raise ValueError(f"volumes {volumes!r}: auto or played")
    if seed < 0:
        raise ValueError(f"seed {seed}: a seed is 0 or more")
    sections, categories, k = tuple(sections), tuple(categories), kit(beat.map)
    total = sum(s.bars for s in sections)
    if not total:
        raise ValueError("no sections to arrange")
    bars = cut(beat, total)
    if not bars.straight and len({usec for _, usec in beat.tempos.points}) > 1:
        raise ValueError(f"{beat.name} changes tempo and is {beat.bars} bars against {total} of sections: a beat that"
                         " repeats needs one tempo")
    if bars.straight and beat.id is None:
        sections, volumes = as_own_part(sections), volumes or "played"
    volumes = volumes or "auto"
    takes = load_takes(db_path, beat) if db_path is not None and any(s.fills for s in sections) else ()
    fills = Fills(takes, beat, random.Random(seed), categories)
    places = lay_out(beat, bars, sections, k, fills.choose)
    for place in places:
        set_hands(place, beat, k)
        place_crashes(place, beat, k)
        lift_pedal(place, beat, k)
    flat = flat_drums(places, k) if volumes == "auto" else ()
    lender = find_lender(db_path, beat, flat, categories) if flat and db_path is not None else None
    if lender is not None:
        lend(places, beat, k, lender, flat)
    for place in places:
        level_fills(place, k)
        if volumes == "auto":
            even_hands(place, beat)
        open_up(place, beat, k)
    voice_crashes(places, beat, k)
    _on_one_channel(places, beat)
    return Arranged(beat, seed, _written(places), total, tuple(places), bars.straight, bars.left_out,
                    flat, None if lender is None else lender.id, volumes, db_path is not None)


def arranged_song(a: Arranged) -> Song:
    """``a`` as a format 1 song at 960 PPQ: its tempo and meter on the conductor track, the drums after."""
    num, den = a.beat.sig
    points = [(t, usec) for t, usec in a.beat.tempos.points if t < a.ticks] if a.straight else [
        (0, usec) for _, usec in a.beat.tempos.points[:1]]
    events = [Event(t, b"\xff\x51\x03" + usec.to_bytes(3, "big")) for t, usec in points]
    conductor = Part(PPQ, (), (*events, Event(0, bytes([0xFF, 0x58, 4, num, den.bit_length() - 1, 24, 8]))))
    drums = Part(PPQ, a.notes, (Event(0, b"\xff\x03\x08Arranged"),), end=a.ticks)
    return Song(PPQ, 1, (conductor, drums))
