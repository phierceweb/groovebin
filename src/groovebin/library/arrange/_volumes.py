"""Volumes with a player's variation: a drum the beat plays at one velocity takes a livelier take's, a fill meets the
groove it is laid in, and hands that leap in volume are evened out."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from ...events import Note
from ...timing import MeterMap
from ..blobs import unpack_notes
from ..groove import distance, from_json, rhythm
from ..index import PPQ
from ..pattern import SIXTEENTH, meter_text
from ..search import full_rows
from ._takes import NEAR, same
from ._kit import Kit, kit
from ._layout import Place
from .source import Beat
from ._stretch import EARLY

LOUD = 64
FLAT = 0.6
LIVELY = 1 / 3
LENDER_BARS = (4, 16)
MIN_LOUD = {"kick": 8, "snare": 6}
LENDER_LEVEL = 100
SOFTER = 20
LEAP = 25
KEPT = 4
DRUMS = ("kick", "snare", "hands")


@dataclass(frozen=True, slots=True)
class Lender:
    """A take whose volumes are lent: ``strokes`` each drum's loud ones as (bar, sixteenth, velocity)."""
    id: str
    bars: int
    strokes: dict[str, tuple[tuple[int, int, int], ...]]


def drum(pitch: int, kit: Kit) -> str | None:
    return "kick" if pitch in kit.kick else "snare" if pitch in kit.snare else "hands" if kit.hand(pitch) else None


def sameness(velocities: Iterable[int]) -> float:
    """The share of the strokes at 64 or over that are at their commonest velocity, 0 with none."""
    loud = [v for v in velocities if v >= LOUD]
    return Counter(loud).most_common(1)[0][1] / len(loud) if loud else 0.0


def _played(notes: Iterable[Note], kit: Kit) -> dict[str, list[int]]:
    """The velocities of the loud strokes in ``notes``, by drum."""
    played: dict[str, list[int]] = defaultdict(list)
    for n in notes:
        if n.velocity >= LOUD and (name := drum(n.pitch, kit)):
            played[name].append(n.velocity)
    return played


def flat_drums(places: list[Place], kit: Kit) -> tuple[str, ...]:
    """The drums of the song's groove, kick, snare and hands, with 60% or more of their loud strokes at one velocity."""
    played = _played((n for p in places for n in (*p.drums, *p.hands)), kit)
    return tuple(name for name in DRUMS if sameness(played[name]) >= FLAT)


def _lender(row: dict, notes: list[Note], k: Kit, bar: int) -> Lender:
    strokes: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
    for n in notes:
        if n.velocity >= LOUD and (name := drum(n.pitch, k)):
            b = (n.tick + EARLY) // bar
            strokes[name].append((b, max(n.tick - b * bar + SIXTEENTH // 2, 0) // SIXTEENTH, n.velocity))
    kept = {}
    for name, found in strokes.items():
        level = statistics.median(v for *_, v in found) - SOFTER
        kept[name] = tuple(s for s in found if s[2] >= level)
    return Lender(row["id"], row["bars"], kept)


def find_lender(db_path: Path, beat: Beat, flat: Collection[str], categories: Iterable[str] = ()) -> Lender | None:
    """The take that lends ``flat`` drums their volumes: a groove of 4 to 16 bars in the beat's map and meter, within 15%
    of its tempo and not a copy of it, whose kick and snare are loud and lively, and its hands too where the beat's are
    flat. The nearest in kick and snare, then one of ``categories``, else of the beat's own, then the nearest tempo."""
    names, k = list(categories) or [c for c in (beat.category,) if c], kit(beat.map)
    meters = MeterMap(PPQ, ((0, *beat.sig),))
    mine, own = rhythm(beat.notes, meters, beat.bars, beat.map), [(n.tick, n.pitch, n.velocity) for n in beat.notes]
    near = f"{beat.bpm * (1 - NEAR):.3f}-{beat.bpm * (1 + NEAR):.3f}"
    best: tuple[tuple, dict, list[Note]] | None = None
    for row in full_rows(db_path, meter=meter_text(beat.sig), fill=False, tempo=near):
        if row["map"] != beat.map or not LENDER_BARS[0] <= row["bars"] <= LENDER_BARS[1]:
            continue
        gap = distance(mine, from_json(row["rhythm"]), (0, 1))
        if gap is None:
            continue
        order = (gap, not any(same(row["category"], name) for name in names), abs(row["tempo"] / beat.bpm - 1), row["id"])
        if best is not None and order >= best[0]:
            continue
        notes = list(unpack_notes(row["notes"]))
        played = _played(notes, k)
        lively = all(len(played[d]) >= least and sameness(played[d]) <= LIVELY and statistics.median(played[d]) >= LENDER_LEVEL
                     for d, least in MIN_LOUD.items())
        if (lively and ("hands" not in flat or played["hands"] and sameness(played["hands"]) < FLAT)
                and [(n.tick, n.pitch, n.velocity) for n in notes] != own):
            best = order, row, notes
    return None if best is None else _lender(best[1], best[2], k, beat.bar)


def lend(places: list[Place], beat: Beat, kit: Kit, lender: Lender, flat: Collection[str]) -> None:
    """Give each loud stroke of the ``flat`` drums, fills aside, the velocity of the lender's in the same bar and
    sixteenth, its bars coming round, else of its next in turn. A drum's lent velocities are moved by one ratio, so that
    the loudest is the one the drum was played at most, and none goes under 64."""
    played = _played((n for p in places for n in (*p.drums, *p.hands)), kit)
    raised = {}
    for name in (name for name in flat if played[name] and lender.strokes.get(name)):
        ratio = Counter(played[name]).most_common(1)[0][0] / max(v for *_, v in lender.strokes[name])
        raised[name] = [(bar, step, max(round(v * ratio), LOUD)) for bar, step, v in lender.strokes[name]]
    at: dict[tuple[str, int, int], int] = {}
    for name, strokes in raised.items():
        for bar, step, velocity in strokes:
            at.setdefault((name, bar % lender.bars, step), velocity)
    turns: Counter[str] = Counter()

    def lent(n: Note) -> Note:
        name = drum(n.pitch, kit)
        if name is None or n.velocity < LOUD or not (strokes := raised.get(name)):
            return n
        bar = (n.tick + EARLY) // beat.bar
        velocity = at.get((name, bar % lender.bars, max(n.tick - bar * beat.bar + SIXTEENTH // 2, 0) // SIXTEENTH))
        if velocity is None:
            velocity = strokes[turns[name] % len(strokes)][2]
            turns[name] += 1
        return replace(n, velocity=velocity)
    for place in places:
        place.drums = [lent(n) for n in place.drums]
        place.hands = [lent(n) for n in place.hands]


def _middle(notes: Iterable[Note]) -> float | None:
    velocities = [n.velocity for n in notes]
    loud = [v for v in velocities if v >= LOUD] or velocities
    return statistics.median(loud) if loud else None


def level_fills(place: Place, kit: Kit) -> None:
    """Scale each fill laid in so that its loud strokes' middle is the groove's kick and snare's, or less where its
    loudest would pass 127: one ratio a fill, so its accents stay."""
    target = _middle(n for n in place.drums if n.pitch in kit.kick or n.pitch in kit.snare)
    for fill in place.fills:
        middle = _middle(fill.notes)
        if fill.size is not None and target and middle:
            ratio = min(target / middle, 127 / max(n.velocity for n in fill.notes))
            fill.notes = [replace(n, velocity=max(round(n.velocity * ratio), 1)) for n in fill.notes]


def even_hands(place: Place, beat: Beat) -> None:
    """Where two of the section's hand strokes one after the other, at one sixteenth of the beat, are 25 or more apart in
    velocity, keep every stroke a quarter of the way from its sixteenth's middle velocity to its own."""
    def spot(n: Note) -> int:
        return (n.tick + SIXTEENTH // 2) // SIXTEENTH % max(beat.beat // SIXTEENTH, 1)
    hands = place.hands
    if not any(spot(a) == spot(b) and abs(a.velocity - b.velocity) >= LEAP for a, b in zip(hands, hands[1:], strict=False)):
        return
    middles = {s: statistics.median(n.velocity for n in hands if spot(n) == s) for s in {spot(n) for n in hands}}
    place.hands = [replace(n, velocity=round(middles[spot(n)] + (n.velocity - middles[spot(n)]) / KEPT)) for n in hands]
    place.evened = True
