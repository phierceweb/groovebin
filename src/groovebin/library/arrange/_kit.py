"""What an arrangement asks a drum map: which notes are its hats, open and closed, its ride, cymbals, toms, kick and
snare."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from functools import cache

from ...events import Note
from ...maps import NoteMap, drum_map
from ..groove import families

OPEN_STEPS = ("hihat open a", "hihat open b", "hihat open c", "hihat open d")


@dataclass(frozen=True, slots=True)
class Kit:
    """``opens`` is the open hats from the least open to the widest: four, or the one a map has. ``toms`` gives each
    tom note its number, 1 the highest, and ``tom_notes`` is one note a tom, highest first. ``bells`` are the rides' bells;
    ``bell_note`` is the first ride's, None where the map has none."""
    map: str
    kick: frozenset[int]
    snare: frozenset[int]
    closed: frozenset[int]
    pedal: frozenset[int]
    hats: frozenset[int]
    ride: frozenset[int]
    cymbals: frozenset[int]
    toms: dict[int, int]
    bells: frozenset[int]
    opens: tuple[int, ...]
    closed_note: int
    ride_note: int
    crashes: tuple[int, ...]
    kick_note: int
    snare_note: int
    tom_notes: tuple[int, ...]
    bell_note: int | None

    def hand(self, pitch: int) -> bool:
        """Whether ``pitch`` is a hi-hat, its pedal aside, or a ride."""
        return pitch in self.hats or pitch in self.ride

    def keeps_time(self, pitch: int) -> bool:
        return self.hand(pitch) or pitch in self.cymbals


def commonest(notes: Iterable[Note], pitches: Collection[int]) -> int | None:
    """The one of ``pitches`` most of ``notes`` play, the lowest of equals; None where none does."""
    played = Counter(n.pitch for n in notes if n.pitch in pitches)
    return min(played, key=lambda p: (-played[p], p), default=None)


def _note(m: NoteMap, term: str) -> int:
    note = m.find(term)
    if note is None:
        raise ValueError(f"{m.name} names no {term} to arrange with")
    return note


@cache
def kit(map_name: str) -> Kit:
    m = drum_map(map_name)
    kick, snare = families(map_name)
    hats = {n: m.term(n) or "" for n in m.family("hihat")}
    pedal = frozenset(n for n, term in hats.items() if term.startswith("hihat pedal"))
    opens = tuple(n for step in OPEN_STEPS if (n := m.find(step)) is not None) or (_note(m, "hihat open"),)
    toms = {n: int((m.term(n) or "").split()[1]) for n in m.family("tom")}
    return Kit(map_name, kick, snare, frozenset(n for n, term in hats.items() if term.startswith("hihat closed")), pedal,
               frozenset(hats) - pedal, frozenset(m.family("ride")), frozenset(m.family("cymbal")), toms,
               frozenset(n for n in m.family("ride") if (m.term(n) or "").endswith("bell")), opens, _note(m, "hihat closed"),
               _note(m, "ride"), (_note(m, "cymbal 1"), _note(m, "cymbal 2")), _note(m, "kick"), _note(m, "snare"),
               tuple(_note(m, f"tom {number}") for number in sorted(set(toms.values()))), m.find("ride bell"))
