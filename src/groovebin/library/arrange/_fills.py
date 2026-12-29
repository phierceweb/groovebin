"""The fills an arrangement is given: how long each size is, which of the library's suit the beat, and which comes next."""

from __future__ import annotations

import random
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import ceil

from ...events import Note
from ...maps import translate
from ..index import PPQ
from ._fit import Ordinary, bell_step, kind_of, steps, suits
from ._kit import kit
from ._paradiddles import WRITTEN, paradiddle
from .source import Beat
from ._takes import SIXTEENTHS, Take, grid_of, same, words

SMALL_SECONDS = 0.9
HAND = ("traded", "traded", "doubles", "paradiddle", "bell", "roll")
ENOUGH = 4
NEAREST = 3
BELL_LENGTH, BELL_VELOCITY = 480, 118


@dataclass(frozen=True, slots=True)
class Found:
    """A fill to lay in: ``notes`` in the beat's map, ticks from its start, over ``ticks``. ``take`` is the recorded one
    it is, None for one written here, and ``source`` the take's id or the written one's name."""
    take: Take | None
    ticks: int
    notes: tuple[Note, ...]
    kind: str
    source: str


def fill_lengths(size: str, beat: Beat) -> tuple[int, ...]:
    """How long a fill of ``size`` can be: a large one the bar; a small one the beats that last 0.9 seconds, a beat less
    than the bar at most, or a beat under that where two are left."""
    if size == "large":
        return (beat.bar,)
    most = beat.bar // beat.beat - 1
    beats = max(min(ceil(round(SMALL_SECONDS * beat.bpm / 60 * 960 / beat.beat, 6)), most), 1)
    return tuple(b * beat.beat for b in (beats, beats - 1) if b <= most and (b >= 2 or b == beats))


class Fills:
    """The fills that suit a beat, dealt in turn like cards: two traded with the kick, one of doubles, a paradiddle, one
    with the ride's bell and a roll to a hand, no kind twice running while another fits, the least used of a kind first."""

    def __init__(self, takes: Iterable[Take], beat: Beat, rng: random.Random, categories: Iterable[str] = ()) -> None:
        self._beat, self._rng, self._kit = beat, rng, kit(beat.map)
        self._lengths = {size: fill_lengths(size, beat) for size in ("small", "large")}
        self._hand: list[str] = []
        self._last: str | None = None
        self._used: Counter[str] = Counter()
        names = list(categories)
        takes = [t for t in takes if not names or any(same(t.category, name) for name in names)]
        self._pool: dict[tuple[str, int], list[Found]] = self._recorded(takes, bool(names))
        self._write()

    def _recorded(self, takes: list[Take], named: bool) -> dict[tuple[str, int], list[Found]]:
        beat, grid = self._beat, grid_of(self._beat)
        shortest, per_beat = min(b for ls in self._lengths.values() for b in ls), beat.beat // grid
        rows = [(t, steps(t.notes, kit(t.map), grid, t.ticks)) for t in takes if t.ticks >= shortest]
        ordinary = Ordinary((row for _, row in rows), per_beat)
        suited: dict[tuple[str, ...], tuple[float, Take, Found]] = {}
        for take, row in rows:
            if row not in suited and suits(take.notes, row, kit(take.map), take.ticks, beat, grid):
                if (notes := self._mapped(take)) is not None:
                    suited[row] = ordinary.score(row), take, Found(take, take.ticks, notes, kind_of(row), take.id)
        floor = statistics.median(score for score, *_ in suited.values()) if suited else 0.0
        reached = {found.ticks for score, _, found in suited.values() if score >= floor}
        own: dict[tuple[str, int], list[Found]] = defaultdict(list)
        every: dict[tuple[str, int], list[Found]] = defaultdict(list)
        for row, (score, take, found) in suited.items():
            if score < floor and found.ticks in reached:                # an odd fill beats none of its length
                continue
            for f in (found, self._belled(found, bell_step(row, per_beat), grid)):
                if f is not None:
                    every[f.kind, f.ticks].append(f)
                    if named or self._alike(take):
                        own[f.kind, f.ticks].append(f)
        return {key: own[key] if len(own[key]) >= ENOUGH else fills for key, fills in every.items()}

    def _alike(self, take: Take) -> bool:
        """Whether ``take`` is from the beat's own song, or from a category that shares a word with its own."""
        return (take.song is not None and take.song == self._beat.song) or bool(words(take.category) & words(self._beat.category))

    def _mapped(self, take: Take) -> tuple[Note, ...] | None:
        if take.map == self._beat.map:
            return take.notes
        pitches = [p for n in take.notes if (p := translate(n.pitch, take.map, self._beat.map)) is not None]
        return None if len(pitches) < len(take.notes) else tuple(
            replace(n, pitch=p) for n, p in zip(take.notes, pitches, strict=True))

    def _belled(self, found: Found, step: int | None, grid: int) -> Found | None:
        bell = self._kit.bell_note
        if step is None or bell is None:
            return None
        at = min((n.tick for n in found.notes if n.pitch in self._kit.kick and (n.tick + grid // 2) // grid == step), default=step * grid)
        note = Note(at, BELL_LENGTH, 10, bell, BELL_VELOCITY)
        return replace(found, kind="bell", notes=tuple(sorted((*found.notes, note), key=lambda n: n.tick)))

    def _write(self) -> None:
        """Add the paradiddles, at the lengths that have a recorded fill to go between them."""
        if self._beat.beat != PPQ or grid_of(self._beat) != SIXTEENTHS:
            return
        for ticks in sorted({length for lengths in self._lengths.values() for length in lengths}):
            beats = ticks // PPQ
            self._pool["paradiddle", ticks] = [
                Found(None, ticks, paradiddle(where, beats, self._beat, self._kit, self._rng), "paradiddle", f"{where} {beats}")
                for where, written in WRITTEN.items() if beats in written]

    def _of(self, kind: str, size: str) -> list[Found]:
        """The fills of ``kind`` and ``size``, those whose song's beat is nearest first."""
        found = (f for ticks in self._lengths[size] for f in self._pool.get((kind, ticks), ()))
        return sorted(found, key=lambda f: (0.0 if f.take is None else f.take.far, f.source))

    def _dealt(self, size: str) -> dict[str, list[Found]]:
        return {kind: fills for kind in dict.fromkeys(self._hand) if kind != self._last and (fills := self._of(kind, size))}

    def choose(self, size: str) -> Found | None:
        """The next fill of ``size``; None where no recorded one suits the beat."""
        if not any(self._of(kind, size) for kind in (*HAND, "plain") if kind != "paradiddle"):
            return None
        ways = self._dealt(size)
        if not ways:
            self._hand = list(HAND)
            ways = self._dealt(size)
        ways = ways or {kind: fills for kind in ("plain",) if (fills := self._of(kind, size))} or {
            kind: fills for kind in HAND if (fills := self._of(kind, size))}
        most = max(self._hand.count(kind) for kind in ways)
        kind = self._rng.choice([k for k in ways if self._hand.count(k) == most])
        least = min(self._used[f.source] for f in ways[kind])
        fills = [f for f in ways[kind] if self._used[f.source] == least]
        fill = self._rng.choice(fills[:max(len(fills) // 2, NEAREST)])
        self._used[fill.source] += 1
        self._last = kind
        if kind in self._hand:
            self._hand.remove(kind)
        return fill
