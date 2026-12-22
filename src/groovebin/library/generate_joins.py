"""The joins between bars from different patterns, smoothed: each bar's velocities levelled to one kick and snare
median, and a crash on the downbeat after each fill."""

from __future__ import annotations

import statistics
from dataclasses import replace
from typing import TYPE_CHECKING

from ..events import Note
from ..maps import drum_map
from .groove import HANDS, families, voices
from .pattern import SIXTEENTH

if TYPE_CHECKING:
    from .generate import Pick


def _level(notes: list[Note], map_name: str) -> float | None:
    kick, snare = families(map_name)
    velocities = [n.velocity for n in notes if n.pitch in kick or n.pitch in snare]
    return statistics.median(velocities) if velocities else None


def levelled(bars: list[list[Note]], maps: list[str]) -> tuple[list[list[Note]], float | None]:
    """Each bar's velocities scaled so its kick-and-snare median meets the first bar's that has one, and that
    median; a bar with no kick or snare is left as it is."""
    levels = [_level(bar, m) for bar, m in zip(bars, maps, strict=True)]
    target = next((lv for lv in levels if lv), None)
    if target is None:
        return bars, None
    return [[replace(n, velocity=min(max(round(n.velocity * target / lv), 1), 127)) for n in bar] if lv else bar
            for bar, lv in zip(bars, levels, strict=True)], target


def crashed(picks: list[Pick], bars: list[list[Note]], maps: list[str]) -> tuple[list[list[Note]], tuple[int, ...]]:
    """A crash — the bar's map's ``cymbal 1`` — on the downbeat of each bar after a fill, in place of the hands (the
    hi-hat but not its pedal, and the ride) on that downbeat, and the bars (0-based) that took one. The downbeat is the
    bar's first 32nd note: a note that starts in it is on the downbeat. The crash is as loud as the loudest note on the
    downbeat, else the loudest note in the fill bar, a crash it took itself included, else velocity 100, on the
    channel of the bar's first note on the downbeat, in the order the bar holds them, else of the bar's first note,
    else of the fill bar's first, else 10. A bar with a ``cymbal`` note (a term starting ``cymbal``, which the ride's
    is not) on its downbeat already is left alone."""
    bars, added = list(bars), []
    for k in range(1, len(picks)):
        kit = drum_map(maps[k])
        crash, on = kit.find("cymbal 1"), [n for n in bars[k] if n.tick < SIXTEENTH // 2]
        if not picks[k - 1].fill or crash is None or any(n.pitch in kit.family("cymbal") for n in on):
            continue
        hands = voices(maps[k])
        velocity = max((n.velocity for n in on), default=max((n.velocity for n in bars[k - 1]), default=100))
        kept = [n for n in bars[k] if not (n.tick < SIXTEENTH // 2 and hands.get(n.pitch) == HANDS)]
        channel = next((group[0].channel for group in (on, bars[k], bars[k - 1]) if group), 10)
        bars[k] = [*kept, Note(0, SIXTEENTH, channel, crash, velocity)]
        added.append(k)
    return bars, tuple(added)
