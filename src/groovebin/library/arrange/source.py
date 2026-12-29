"""The beat an arrangement is made from, a drum file's notes or a library pattern's, and its bars: a stroke up to a
32nd ahead of a bar line goes with the bar it leads into."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from ...events import Note
from ...song import Song, merged, meter_map, rescale, tempo_map
from ...timing import TempoMap
from ..groove import beat_ticks
from ..index import PPQ
from ..pattern import bar_ticks, pattern
from ._stretch import EARLY

DEFAULT_BPM = 120.0


@dataclass(frozen=True, slots=True)
class Beat:
    """Notes at 960 PPQ from bar 1. ``id``, ``category`` and ``song`` (library and group) are a pattern's, None for a
    file; ``events`` counts what an arrangement does not carry over."""
    name: str
    map: str
    sig: tuple[int, int]
    bars: int
    notes: tuple[Note, ...]
    tempos: TempoMap
    id: str | None = None
    category: str | None = None
    song: tuple[str | None, str] | None = None
    events: int = 0

    @property
    def bar(self) -> int:
        return bar_ticks(self.sig)

    @property
    def beat(self) -> int:
        """A beat's ticks: a dotted quarter in 6/8, 9/8 and 12/8."""
        return round(beat_ticks(self.sig, PPQ))

    @property
    def bpm(self) -> float:
        """Quarter notes a minute at the start, 120 where it has no tempo."""
        return DEFAULT_BPM if self.tempos.defaulted else self.tempos.bpm(0)

    @property
    def landing(self) -> bool:
        """Whether the last bar holds only strokes on its first 32nd, the hit a part ends on."""
        line = (self.bars - 1) * self.bar
        last = [n for n in self.notes if n.tick >= line]
        return self.bars > 1 and bool(last) and all(n.tick < line + EARLY for n in last)


def file_beat(song: Song, map_name: str, name: str, tracks: Iterable[int] | None = None) -> Beat:
    """The notes of ``song``'s ``tracks`` (0-based, every one by default) as a beat of one meter. Its bars run to its
    last note's, or to its tracks' end where that is more than a 32nd past every note's own."""
    chosen = song.tracks if tracks is None else tuple(song.tracks[i] for i in sorted(set(tracks)))
    part, meters = merged(Song(song.ppq, 1, chosen)), meter_map(song)
    if not part.notes:
        raise ValueError(f"{name} has no notes on the tracks read")
    last, end = part.notes[-1].tick, (part.end or 0) - song.ppq // 8
    if end > max(n.end for n in part.notes):
        last = max(last, end - 1)
    sig = meters.meter_at(0)
    if any(tick <= last and (num, den) != sig for tick, num, den in meters.changes):
        raise ValueError(f"{name} changes meter: an arrangement needs a beat in one meter")
    scale = tempo_map(song)
    points = tuple(((t * PPQ + song.ppq // 2) // song.ppq, usec) for t, usec in scale.points)
    return Beat(name, map_name, sig, meters.bar_of(last), rescale(part, PPQ).notes, TempoMap(points),
                events=sum(e.kind != "meta" for e in part.events))


def pattern_beat(row: dict) -> Beat:
    """The library row ``row`` (`search.get`) as a beat; refused with no drum map, or with more than one meter."""
    p = pattern(row)
    if not p.map:
        raise ValueError(f"pattern {p.id} has no drum map: arranging needs one to find its hats, cymbals and toms")
    if p.meter is None:
        raise ValueError(f"pattern {p.id} changes meter: an arrangement needs a beat in one meter")
    points = ((0, round(60_000_000 / p.tempo)),) if p.tempo and 60_000_000 / 0xFFFFFF < p.tempo <= 60_000_000 else ()
    group = row.get("group_name")
    return Beat(f"pattern {p.id}", p.map, p.meter, len(p.bars), p.notes, TempoMap(points), p.id, row.get("category"),
                None if group is None else (row.get("library"), group), len(p.events))


@dataclass(frozen=True, slots=True)
class Cut:
    """A beat's bars, ticks from each bar's line and down to a 32nd before it. ``straight``: long enough to play
    through; else its bars repeat. ``left_out`` counts the notes that play in none of ``bars``."""
    bars: tuple[tuple[Note, ...], ...]
    straight: bool
    left_out: int

    def source(self, bar: int, first: int) -> int:
        """Which of ``bars`` plays in the song's bar ``bar`` (0-based), its section starting at ``first``."""
        return bar if self.straight else (bar - first) % len(self.bars)


def cut(beat: Beat, total: int) -> Cut:
    """``beat``'s bars to play for ``total`` bars. One that repeats does so without a last bar that is only a landing,
    and a stroke that leads out of its last bar leads into its first."""
    straight = beat.bars >= total
    count = total if straight else beat.bars - beat.landing
    bars: list[list[Note]] = [[] for _ in range(count)]
    left_out = 0
    for n in beat.notes:
        k = (n.tick + EARLY) // beat.bar
        line = k * beat.bar
        if k == count and n.tick < line and total >= beat.bars:
            k, line = (k - 1, line - beat.bar) if straight else (0, line)
        if k < count:
            bars[k].append(replace(n, tick=n.tick - line))
        else:
            left_out += 1
    return Cut(tuple(tuple(sorted(b, key=lambda n: (n.tick, n.pitch))) for b in bars), straight, left_out)
