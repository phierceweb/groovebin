"""Where two songs differ: their format, PPQ and track count, and per track the notes that changed or that one song
alone holds, the other events one song holds more of, what stands in another order at one tick, and the end. Positions
and lengths are compared in quarter notes, so two PPQs compare; a note is the same note in both only at the same
position, channel and pitch, and nothing is matched by nearness."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

from .events import Event, Note
from .song import Part, Song


@dataclass(frozen=True, slots=True)
class Changed:
    """A note both songs hold at one position, channel and pitch, with ``fields`` naming what differs: of
    ``length``, ``velocity`` and ``off_velocity``, in that order, never none."""
    first: Note
    second: Note
    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TrackDifference:
    """How one track both songs hold differs; ``notes`` counts the first song's notes in it. Each tuple is in its
    song's own order. ``reordered`` and ``notes_reordered`` are the first song's ticks where the events, or the notes,
    both songs hold there stand in another order; ``end`` is the two ends where they differ."""
    number: int
    notes: int
    changed: tuple[Changed, ...] = ()
    only_first: tuple[Note, ...] = ()
    only_second: tuple[Note, ...] = ()
    events_only_first: tuple[Event, ...] = ()
    events_only_second: tuple[Event, ...] = ()
    reordered: tuple[int, ...] = ()
    notes_reordered: tuple[int, ...] = ()
    end: tuple[int | None, int | None] | None = None


@dataclass(frozen=True, slots=True)
class Difference:
    """Where two songs differ: a header field as (first, second) where it differs, the compared tracks both hold that
    differ, and the numbers of compared tracks one song alone holds."""
    format: tuple[int, int] | None
    ppq: tuple[int, int] | None
    track_count: tuple[int, int] | None
    tracks: tuple[TrackDifference, ...]
    only_first: tuple[int, ...]
    only_second: tuple[int, ...]

    @property
    def same(self) -> bool:
        return not (self.format or self.ppq or self.track_count or self.tracks or self.only_first or self.only_second)


def _differs(x: object, y: object) -> tuple | None:
    return None if x == y else (x, y)


def _fields(a: Note, a_ppq: int, b: Note, b_ppq: int) -> tuple[str, ...]:
    pairs = (("length", Fraction(a.length, a_ppq), Fraction(b.length, b_ppq)),
             ("velocity", a.velocity, b.velocity), ("off_velocity", a.off_velocity, b.off_velocity))
    return tuple(name for name, x, y in pairs if x != y)


def _keyed(part: Part) -> dict[tuple[Fraction, int, int], list[int]]:
    groups: dict[tuple[Fraction, int, int], list[int]] = defaultdict(list)
    for i, n in enumerate(part.notes):
        groups[Fraction(n.tick, part.ppq), n.channel, n.pitch].append(i)
    return groups


def _rank(n: Note, ppq: int) -> tuple[Fraction, int, int]:
    return Fraction(n.length, ppq), n.velocity, -1 if n.off_velocity is None else n.off_velocity


def _notes(a: Part, b: Part) -> tuple[list[tuple[int, int]], list[tuple[int, int]], list[int], list[int]]:
    """(equal, changed, only in a, only in b) as indices into each part's notes."""
    ga, gb = _keyed(a), _keyed(b)
    equal: list[tuple[int, int]] = []
    pairs: list[tuple[int, int]] = []
    only_a: list[int] = []
    only_b: list[int] = []
    for key in ga.keys() | gb.keys():
        rest, left = [], list(gb.get(key, []))
        for i in ga.get(key, []):
            j = next((j for j in left if not _fields(a.notes[i], a.ppq, b.notes[j], b.ppq)), None)
            if j is None:
                rest.append(i)
            else:
                left.remove(j)
                equal.append((i, j))
        rest.sort(key=lambda i: _rank(a.notes[i], a.ppq))
        left.sort(key=lambda j: _rank(b.notes[j], b.ppq))
        n = min(len(rest), len(left))
        pairs += zip(rest[:n], left[:n], strict=True)
        only_a += rest[n:]
        only_b += left[n:]
    return equal, sorted(pairs), sorted(only_a), sorted(only_b)


def _note_value(n: Note, ppq: int) -> tuple[Fraction, int, int, int, int | None]:
    return Fraction(n.length, ppq), n.channel, n.pitch, n.velocity, n.off_velocity


def _notes_reordered(a: Part, b: Part, equal: list[tuple[int, int]]) -> tuple[int, ...]:
    at_a: dict[Fraction, list] = defaultdict(list)
    at_b: dict[Fraction, list] = defaultdict(list)
    for i in sorted(i for i, _ in equal):
        at_a[Fraction(a.notes[i].tick, a.ppq)].append(_note_value(a.notes[i], a.ppq))
    for j in sorted(j for _, j in equal):
        at_b[Fraction(b.notes[j].tick, b.ppq)].append(_note_value(b.notes[j], b.ppq))
    return tuple(sorted(int(where * a.ppq) for where, values in at_a.items() if values != at_b[where]))


def _surplus(indices: list[int], events: tuple[Event, ...], extra: Counter[bytes]) -> tuple[list[int], list[int]]:
    """(kept, surplus): the last of each event ``extra`` counts more of are the surplus."""
    kept, surplus, extra = [], [], Counter(extra)
    for i in reversed(indices):
        if extra[events[i].data]:
            extra[events[i].data] -= 1
            surplus.append(i)
        else:
            kept.append(i)
    return kept[::-1], surplus


def _events(a: Part, b: Part) -> tuple[list[int], list[int], list[int]]:
    """(only in a, only in b) as indices into each part's events, and a's ticks where the rest stand in another
    order."""
    at_a: dict[Fraction, list[int]] = defaultdict(list)
    at_b: dict[Fraction, list[int]] = defaultdict(list)
    for i, e in enumerate(a.events):
        at_a[Fraction(e.tick, a.ppq)].append(i)
    for j, e in enumerate(b.events):
        at_b[Fraction(e.tick, b.ppq)].append(j)
    only_a: list[int] = []
    only_b: list[int] = []
    reordered = []
    for where in at_a.keys() | at_b.keys():
        xs, ys = at_a.get(where, []), at_b.get(where, [])
        count_a, count_b = Counter(a.events[i].data for i in xs), Counter(b.events[j].data for j in ys)
        kept_a, surplus_a = _surplus(xs, a.events, count_a - count_b)
        kept_b, surplus_b = _surplus(ys, b.events, count_b - count_a)
        only_a += surplus_a
        only_b += surplus_b
        if [a.events[i].data for i in kept_a] != [b.events[j].data for j in kept_b]:
            reordered.append(a.events[xs[0]].tick)
    return sorted(only_a), sorted(only_b), sorted(reordered)


def _when(tick: int | None, ppq: int) -> Fraction | None:
    return None if tick is None else Fraction(tick, ppq)


def _track(number: int, a: Part, b: Part) -> TrackDifference:
    equal, pairs, only_a, only_b = _notes(a, b)
    events_a, events_b, reordered = _events(a, b)
    return TrackDifference(
        number, len(a.notes),
        changed=tuple(Changed(a.notes[i], b.notes[j], _fields(a.notes[i], a.ppq, b.notes[j], b.ppq)) for i, j in pairs),
        only_first=tuple(a.notes[i] for i in only_a), only_second=tuple(b.notes[j] for j in only_b),
        events_only_first=tuple(a.events[i] for i in events_a), events_only_second=tuple(b.events[j] for j in events_b),
        reordered=tuple(reordered), notes_reordered=_notes_reordered(a, b, equal),
        end=None if _when(a.end, a.ppq) == _when(b.end, b.ppq) else (a.end, b.end))


def compare(first: Song, second: Song, *, tracks: Iterable[int] | None = None) -> Difference:
    """Where ``second`` differs from ``first``. ``tracks``, numbers from 1, limits the tracks compared, never the
    format, PPQ and track count; a number neither song holds is refused."""
    count = max(len(first.tracks), len(second.tracks))
    if tracks is None:
        numbers = list(range(1, count + 1))
    else:
        wanted = list(tracks)
        for n in wanted:
            if not 1 <= n <= count:
                raise ValueError(f"track {n} is in neither song: they hold {len(first.tracks)} and "
                                 f"{len(second.tracks)} track(s)")
        numbers = sorted(set(wanted))
    found, only_a, only_b = [], [], []
    for n in numbers:
        if n > len(second.tracks):
            only_a.append(n)
        elif n > len(first.tracks):
            only_b.append(n)
        elif (d := _track(n, first.tracks[n - 1], second.tracks[n - 1])) != TrackDifference(n, d.notes):
            found.append(d)
    return Difference(_differs(first.format, second.format), _differs(first.ppq, second.ppq),
                      _differs(len(first.tracks), len(second.tracks)), tuple(found), tuple(only_a), tuple(only_b))
