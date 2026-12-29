"""Whether a take suits a beat as a fill: played as a drummer would at its tempo, and as ordinary as the library's own."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from itertools import groupby
from math import log2

from ...events import Note
from ._kit import Kit
from .source import Beat
from ._stretch import EARLY
from ._takes import on_lines, onsets

MIN_HITS, MIN_TOMS = 3, 2
CLOSEST, WIDEST = 0.7, 2.5                  # lines of the grid between two hits
SHARE_ON_GRID = 0.95
SAME_VELOCITY = 1 / 3
LEAN = 8
QUICK, ROLLING = 0.5, 0.8
PAIRED, MIN_PAIRED = 0.6, 6

Steps = tuple[str, ...]


def steps(notes: Iterable[Note], kit: Kit, grid: int, ticks: int) -> Steps:
    """What is struck on each line of ``grid``: ``s`` a snare or ``h``, ``m``, ``l`` a high, middle or low tom, ``.``
    neither, then ``k`` with a kick."""
    count = ticks // grid
    ranks = sorted(set(kit.toms.values()))
    hands, feet = ["."] * count, [False] * count
    for n in notes:
        i = min(max((n.tick + grid // 2) // grid, 0), count - 1)
        if n.pitch in kit.kick:
            feet[i] = True
        elif n.pitch in kit.toms:
            hands[i] = "hml"[ranks.index(kit.toms[n.pitch]) * 3 // len(ranks)]
        elif n.pitch in kit.snare and hands[i] == ".":
            hands[i] = "s"
    return tuple(h + ("k" if f else "") for h, f in zip(hands, feet, strict=True))


class Ordinary:
    """How likely a fill's steps are, each after the one before at its place in the beat, in the fills it was made from."""

    def __init__(self, rows: Iterable[Steps], per_beat: int) -> None:
        self._per_beat = per_beat
        self._after: dict[tuple[int, str], Counter[str]] = defaultdict(Counter)
        self._at: dict[int, Counter[str]] = defaultdict(Counter)
        for row in rows:
            for i, step in enumerate(row):
                self._after[i % per_beat, row[i - 1] if i else "^"][step] += 1
                self._at[i % per_beat][step] += 1

    def score(self, row: Steps) -> float:
        """The mean log of its steps' shares: the higher, the more ordinary."""
        return statistics.fmean(log2(self._share(i, row[i - 1] if i else "^", step)) for i, step in enumerate(row))

    def _share(self, i: int, before: str, step: str) -> float:
        at, after = self._at[i % self._per_beat], self._after[i % self._per_beat, before]
        base = (at[step] + 1) / (at.total() + 10)
        return (after[step] + LEAN * base) / (after.total() + LEAN)


def turns(row: Steps) -> int:
    """How often the toms go back up the kit."""
    toms = ["hml".index(step[0]) for step in row if step[0] in "hml"]
    return sum(b < a for a, b in zip(toms, toms[1:], strict=False))


def lone_kicks(row: Steps) -> int:
    """The kicks alone on every other line of the grid with no kick on the line before."""
    return sum(step == ".k" and i % 2 == 1 and not row[i - 1].endswith("k") for i, step in enumerate(row))


def suits(notes: Sequence[Note], row: Steps, kit: Kit, ticks: int, beat: Beat, grid: int) -> bool:
    """Whether ``notes``, from their fill's start, fill its ``ticks`` at the beat's tempo as a drummer would: on the
    beat's own grid with no rushed hits and no hole, on two toms or more, down the kit, not at one volume."""
    hits = onsets((n.tick for n in notes), beat.bpm)
    if len(hits) < MIN_HITS or len({kit.toms[n.pitch] for n in notes if n.pitch in kit.toms}) < MIN_TOMS:
        return False
    gaps = [b - a for a, b in zip(hits, hits[1:], strict=False)]
    most = Counter(n.velocity for n in notes).most_common(1)[0][1]
    return (min(gaps) >= CLOSEST * grid and max(gaps) <= WIDEST * grid
            and hits[0] <= EARLY and ticks - hits[-1] <= beat.beat // 2 + EARLY // 2
            and on_lines(grid, hits, beat.bpm) >= SHARE_ON_GRID * len(hits) and most <= max(SAME_VELOCITY * len(notes), 3)
            and turns(row) <= (ticks == beat.bar) and lone_kicks(row) <= 1)


def _paired(hands: Sequence[str]) -> int:
    """The strokes that come two and two on one drum."""
    return sum(2 for drum, strokes in groupby(hands) if drum != "." and len(list(strokes)) == 2)


def kind_of(row: Steps) -> str:
    """``doubles``, two strokes a drum; ``traded``, quick between hands and feet; ``roll``, quick on the hands; else
    ``plain``."""
    hands = [step[0] for step in row]
    drums, alone = set(hands) - {"."}, sum(step == ".k" for step in row)
    struck = [i for i, step in enumerate(row) if step != "."]
    quick = sum(b - a == 1 for a, b in zip(struck, struck[1:], strict=False)) / max(len(struck) - 1, 1)
    if _paired(hands) >= max(MIN_PAIRED, PAIRED * sum(h != "." for h in hands)) and len(drums) >= 2:
        return "doubles"
    if quick >= QUICK and alone >= 2 and "s" in drums:
        return "traded"
    return "roll" if quick >= ROLLING and alone < 2 else "plain"


def bell_step(row: Steps, per_beat: int) -> int | None:
    """The first beat after the fill's first where the hands rest, with a line of the grid either side, and play on
    after it; None where there is none."""
    hands = [step[0] for step in row]
    return next((i for i in range(per_beat, len(hands) - 2, per_beat)
                 if set(hands[i - 1:i + 2]) == {"."} and set(hands[i + 2:]) != {"."}), None)
