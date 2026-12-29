"""The library's fills as takes: what each plays, how fast, and how near its song's beat is to the one arranged."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import inf
from pathlib import Path

from ...events import Note
from ...maps import NAMES
from ...timing import MeterMap
from ..groove import beat_ticks, distance, from_json, rhythm
from ..index import PPQ
from ..pattern import bar_ticks, meter_text, pattern
from ..search import full_rows
from ._kit import kit
from .source import Beat
from ._stretch import EARLY, fill_start

NEAR = 0.15
FLAM = 30                       # milliseconds
ON_GRID = 25                    # milliseconds
SIXTEENTHS, TRIPLETS = 240, 320             # ticks


@dataclass(frozen=True, slots=True)
class Take:
    """A library fill's own fill: ``notes`` its kick, snare and toms, ticks from its start, over ``ticks``. ``far`` is
    how far the nearest beat of its song is from the one arranged, in kick and snare."""
    id: str
    category: str | None
    song: tuple[str | None, str] | None
    map: str
    tempo: float
    ticks: int
    notes: tuple[Note, ...]
    far: float = inf


def milliseconds(ticks: float, bpm: float) -> float:
    return ticks / 960 * 60_000 / bpm


def onsets(ticks: Iterable[int], bpm: float) -> list[int]:
    """The strokes in ``ticks`` as separate hits: one under 30 ms after the last hit counted is a flam's, not its own."""
    hits: list[int] = []
    for tick in sorted(ticks):
        if not hits or milliseconds(tick - hits[-1], bpm) >= FLAM:
            hits.append(tick)
    return hits


def on_lines(grid: int, ticks: Iterable[int], bpm: float) -> int:
    """How many of ``ticks`` are within 25 ms of a line of ``grid``."""
    return sum(milliseconds(abs((t + grid // 2) % grid - grid // 2), bpm) <= ON_GRID for t in ticks)


def grid_of(beat: Beat) -> int:
    """The ticks between the lines the beat's strokes lie on: triplet eighths where its beat divides in three of them
    and more strokes lie there, else sixteenths."""
    ticks = [n.tick for n in beat.notes]
    triplets = beat.beat % TRIPLETS == 0 and on_lines(TRIPLETS, ticks, beat.bpm) > on_lines(SIXTEENTHS, ticks, beat.bpm)
    return TRIPLETS if triplets else SIXTEENTHS


def same(a: str | None, b: str | None) -> bool:
    return a is not None and b is not None and a.strip().casefold() == b.strip().casefold()


def words(category: str | None) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", (category or "").casefold()))


def row_take(row: dict) -> Take | None:
    """A fill pattern's row as a take: None with no drum map, no tempo, more than one meter, or no fill in its bar."""
    if row["map"] not in NAMES or not row["tempo"]:
        return None
    p = pattern(row)
    index = p.fill_bar_index()
    if p.meter is None or index is None:
        return None
    k, bar = kit(row["map"]), bar_ticks(p.meter)
    line = index * bar
    notes = [replace(n, tick=n.tick - line) for n in p.notes if line - EARLY <= n.tick < line + bar - EARLY]
    start = fill_start(notes, replace(k, bells=frozenset()), bar, round(beat_ticks(p.meter, PPQ)))     # a bell would leave a hole
    drums = tuple(replace(n, tick=max(n.tick - start, 0)) for n in notes
                  if n.tick >= start - EARLY and (n.pitch in k.kick or n.pitch in k.snare or n.pitch in k.toms))
    if not drums:
        return None
    group = row["group_name"]
    return Take(row["id"], row["category"], None if group is None else (row["library"], group), row["map"],
                row["tempo"], bar - start, drums)


def load_takes(db_path: Path, beat: Beat) -> list[Take]:
    """The library's fills in the beat's meter within 15% of its tempo, in key order."""
    near = f"{beat.bpm * (1 - NEAR) - 0.001:.3f}-{beat.bpm * (1 + NEAR) + 0.001:.3f}"
    meter = meter_text(beat.sig)
    found = {row["key"]: take for row in full_rows(db_path, meter=meter, fill=True, tempo=near) if (take := row_take(row))}
    songs = {take.song for take in found.values() if take.song is not None}
    mine = rhythm(beat.notes, MeterMap(PPQ, ((0, *beat.sig),)), beat.bars, beat.map)
    far: dict[tuple[str | None, str] | None, float] = {}
    for row in full_rows(db_path, meter=meter, fill=False, tempo=near) if songs else ():
        song = None if row["group_name"] is None else (row["library"], row["group_name"])
        if song in songs and (gap := distance(mine, from_json(row["rhythm"]), (0, 1))) is not None:
            far[song] = min(gap, far.get(song, inf))
    return [replace(found[key], far=far.get(found[key].song, inf)) for key in sorted(found)]
