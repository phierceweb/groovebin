"""What an arrangement holds by the usage page's words: worked out from how a made beat was built and from the typed
settings, not by the package's own steps."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from arrange_cases import Made

DEFAULTS = {"verse": ("closed", "0", "0.125", "4:small,8:large"), "pre-chorus": ("slight", "2", "0.25", "4:small,8:large"),
            "chorus": ("ride", "0", "0.75", "4:small,8:large"), **dict.fromkeys(("intro", "bridge", "outro"), ("played", "0", "played", "played"))}


@dataclass
class Bar:
    """A bar of the song: its section, the beat's bar it plays (0-based), and the tick, from the song's start, its
    fill starts on, None with no fill; ``size`` where the fill is one asked for."""
    line: int
    plays: int
    fill: int | None = None
    size: str | None = None


@dataclass
class Part:
    """A section by its words. ``bars`` are its bars; ``fills_typed`` whether its text has ``fills=``."""
    start: int
    end: int
    hands: str
    opens: int
    crashes: float | None
    velocity: int | None
    fills: str
    fills_typed: bool
    bars: list[Bar] = field(default_factory=list)


def parts(c: Made, laid: dict[int, int]) -> list[Part]:
    """Each section, its bars, and the fills in them. ``laid`` is the song's bars (0-based) a fill was laid in, with the
    beats it lasts: which fills fit is not worked out here, only how long one can be."""
    beat, size, found, first = c.beat, c.beat.bar, [], 0
    count = size // beat.beat
    playable = sum(int(t.split()[1]) for t in c.text.split(" | ")) if c.straight else beat.bars - hit_only(c)
    for text in c.text.split(" | "):
        name, bars, *settings = text.split()
        given = dict(s.split("=") for s in settings)
        hands, opens, crashes, fills = (given.get(k, d) for k, d in zip(("hands", "opens", "crashes", "fills"), DEFAULTS[name], strict=True))
        if hands not in ("closed", "slight"):
            opens = "0"
        if c.straight and beat.id is None and "fills" not in given:
            fills = "played"
        p = Part(first * size, (first + int(bars)) * size, hands, int(opens), None if crashes == "played" else float(crashes),
                 int(given["crash-velocity"]) if "crash-velocity" in given else None, fills, "fills" in given)
        for i in range(int(bars)):
            k = first + i if c.straight else i % playable
            b = Bar((first + i) * size, k)
            asked = due(fills, i + 1)
            if asked and first + i in laid:
                seconds = 60 / beat.bpm * beat.beat / 960
                small = max(min(math.ceil(round(0.9 / seconds, 6)), count - 1), 1)
                assert laid[first + i] in ((count,) if asked == "large" else (small, small - 1) if small > 2 else (small,)), c.number
                b.fill, b.size = b.line + (count - laid[first + i]) * beat.beat, asked
            if k in c.own and fills != "played" and (b.size or not asked):
                b.plays = instead(c, k, playable)
            if b.size is None and b.plays in c.own:
                b.fill = b.line + c.own[b.plays] * beat.beat
            p.bars.append(b)
        found.append(p)
        first += int(bars)
    return found


def due(fills: str, bar: int) -> str | None:
    if fills in ("none", "played"):
        return None
    asked = [(int(n), size) for n, size in (one.split(":") for one in fills.split(",")) if bar % int(n) == 0]
    return max(asked)[1] if asked else None


def hit_only(c: Made) -> int:
    """1 where the beat's last bar holds only a hit on its downbeat."""
    line = (c.beat.bars - 1) * c.beat.bar
    last = [n.tick - line for n in c.beat.notes if n.tick >= line]
    return int(c.beat.bars > 1 and bool(last) and max(last) < 120)


def instead(c: Made, k: int, playable: int) -> int:
    """The bar that plays in place of bar ``k``, which ends in a fill: the last before it that does not, else the first."""
    grooves = [b for b in range(playable) if b not in c.own]
    return max((b for b in grooves if b < k), default=grooves[0] if grooves else k)


def groove(c: Made, part: Part) -> list[tuple[int, int, int]]:
    """The beat's strokes, as (tick, note, velocity), that play in ``part`` up to its fills, each bar with the strokes up
    to a 32nd ahead of its line, and the beat's own fills whole."""
    return [(max(tick, 0), pitch, velocity) for bar in part.bars for tick, pitch, velocity in _plays(c, bar)
            if bar.fill is None or tick < bar.fill - 120]


def _plays(c: Made, bar: Bar) -> list[tuple[int, int, int]]:
    """Every stroke of the beat's bar that ``bar`` plays, at the song's ticks."""
    size, line, strokes = c.beat.bar, bar.plays * c.beat.bar, []
    last = (c.beat.bars - (0 if c.straight else hit_only(c))) * size
    for n in c.beat.notes:
        out = last - 120 <= n.tick < last
        if (n.tick + 120) // size == bar.plays or out and c.straight and line + size == last:      # with no bar after it, it stays
            strokes.append((bar.line + n.tick - line, n.pitch, n.velocity))
        elif out and not c.straight and bar.plays == 0:                       # what leads out of the last bar leads into the first
            strokes.append((bar.line + n.tick - last, n.pitch, n.velocity))
    return strokes


def own_fills(c: Made, part: Part) -> list[tuple[int, int, int]]:
    """The strokes of the beat's own fills that ``part`` plays."""
    return [(max(tick, 0), pitch, velocity) for bar in part.bars if bar.fill is not None and bar.size is None
            for tick, pitch, velocity in _plays(c, bar) if tick >= bar.fill - 120]


def near(ticks, tick: int, within: float = 120) -> bool:
    return any(abs(t - tick) <= within for t in ticks)
