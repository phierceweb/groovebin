"""Parts and songs: notes and events per track, note on/off pairing, and the maps a song carries.

``pair`` turns a track's messages, as ``(absolute tick, bytes)``, into a Part; ``unpair`` turns a
Part back into messages in an order ``pair`` reads back to the same Part.
"""

from __future__ import annotations

from bisect import bisect_right, insort
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .events import RANK, Event, Note, order_key
from .timing import KeyMap, MeterMap, TempoMap

END_OF_TRACK = b"\xff\x2f\x00"
TEMPO, TIME_SIGNATURE, TRACK_NAME, KEY_SIGNATURE = 0x51, 0x58, 0x03, 0x59
MAX_DENOMINATOR_POWER = 6


@dataclass(frozen=True, slots=True)
class Part:
    ppq: int
    notes: tuple[Note, ...] = ()
    events: tuple[Event, ...] = ()
    end: int | None = None
    orphan_offs: int = field(default=0, compare=False)
    nested_ons: int = field(default=0, compare=False)     # note-offs that found two of their key open

    if TYPE_CHECKING:   # any iterable is taken and sorted; the fields hold tuples
        def __init__(self, ppq: int, notes: Iterable[Note] = (), events: Iterable[Event] = (),
                     end: int | None = None, orphan_offs: int = 0, nested_ons: int = 0) -> None: ...

    def __post_init__(self) -> None:
        if self.ppq < 1:
            raise ValueError(f"a PPQ of {self.ppq} is not 1 or more")
        object.__setattr__(self, "notes", tuple(sorted(self.notes, key=order_key)))
        object.__setattr__(self, "events", tuple(sorted(self.events, key=order_key)))

    @property
    def name(self) -> str | None:
        found = next((e for e in self.events if e.meta_type == TRACK_NAME), None)
        return found.payload.decode("latin-1") if found else None

    @property
    def last_tick(self) -> int:
        ticks = [n.end for n in self.notes] + [e.tick for e in self.events]
        if self.end is not None:
            ticks.append(self.end)
        return max(ticks, default=0)


@dataclass(frozen=True, slots=True)
class Song:
    ppq: int
    format: int
    tracks: tuple[Part, ...]

    if TYPE_CHECKING:   # any iterable of parts is taken
        def __init__(self, ppq: int, format: int, tracks: Iterable[Part]) -> None: ...

    def __post_init__(self) -> None:
        object.__setattr__(self, "tracks", tuple(self.tracks))
        if self.ppq < 1:
            raise ValueError(f"a PPQ of {self.ppq} is not 1 or more")
        if self.format not in (0, 1):
            raise ValueError(f"format {self.format} is not supported: only format 0 and format 1")
        if self.format == 0 and len(self.tracks) != 1:
            raise ValueError(f"a format 0 song holds {len(self.tracks)} tracks, not one")
        for i, track in enumerate(self.tracks, 1):
            if track.ppq != self.ppq:
                raise ValueError(f"track {i} is at PPQ {track.ppq}, not the song's {self.ppq}")


def pair(messages: Iterable[tuple[int, bytes]], *, ppq: int) -> Part:
    """A track's messages, in file order, as a Part. Each note-off closes the earliest open note of
    its channel and pitch — first in, first out, as Logic Pro's own import pairs them; ``nested_ons``
    counts the note-offs that found more than one open, where the file left the pairing ambiguous.
    A note still open at the track's end closes there."""
    open_notes: dict[tuple[int, int], deque[tuple[int, int]]] = defaultdict(deque)
    closed: list[tuple[int, int, int, int, int, int | None]] = []
    events: list[Event] = []
    end, orphans, nested = 0, 0, 0
    for tick, data in messages:
        end = max(end, tick)
        high = data[0] & 0xF0
        if data == END_OF_TRACK:
            continue
        if high not in (0x80, 0x90):
            events.append(Event(tick, data))
            continue
        key = (data[0] & 0x0F, data[1])
        if high == 0x90 and data[2]:
            open_notes[key].append((tick, data[2]))
        elif open_notes[key]:
            nested += len(open_notes[key]) > 1
            start, velocity = open_notes[key].popleft()
            closed.append((start, tick, *key, velocity, data[2] if high == 0x80 else None))
        else:
            orphans += 1
    for key, starts in open_notes.items():
        closed += [(start, end, *key, velocity, None) for start, velocity in starts]
    notes = [Note(start, stop - start, channel + 1, pitch, velocity, off_velocity)
             for start, stop, channel, pitch, velocity, off_velocity in closed]
    return Part(ppq, notes, events, end=end, orphan_offs=orphans, nested_ons=nested)


def unpair(part: Part) -> list[tuple[int, bytes]]:
    """The Part's messages in write order, without the end-of-track event."""
    keyed: list[tuple[tuple[int, ...], bytes, int]] = []
    for e in part.events:
        keyed.append(((*order_key(e), 0), e.data, e.tick))
    for n in part.notes:
        keyed.append(((*order_key(n), 0), bytes([0x90 | n.channel - 1, n.pitch, n.velocity]), n.tick))
        off = (bytes([0x90 | n.channel - 1, n.pitch, 0]) if n.off_velocity is None
               else bytes([0x80 | n.channel - 1, n.pitch, n.off_velocity]))
        key = (n.tick, RANK["note"], n.pitch, 0, 1) if n.length == 0 else (n.end, -1, n.pitch, n.tick, 0)
        keyed.append((key, off, n.end))
    return [(tick, data) for _, data, tick in sorted(keyed, key=lambda k: k[0])]


def merged(song: Song) -> Part:
    """Every track's notes and events in one Part, its orphan note-offs and nested note-ons summed."""
    ends = [t.end for t in song.tracks if t.end is not None]
    return Part(song.ppq, [n for t in song.tracks for n in t.notes],
                [e for t in song.tracks for e in t.events], end=max(ends) if ends else None,
                orphan_offs=sum(t.orphan_offs for t in song.tracks), nested_ons=sum(t.nested_ons for t in song.tracks))


def _metas(song: Song, meta_type: int) -> list[Event]:
    return sorted((e for t in song.tracks for e in t.events if e.meta_type == meta_type),
                  key=lambda e: e.tick)


def _usable_tempo(e: Event) -> bool:
    return len(e.payload) == 3 and any(e.payload)


def tempo_map(song: Song) -> TempoMap:
    """Tempo events from every track; a zero tempo or one not three bytes long is skipped — `skipped_tempos` counts
    those."""
    return TempoMap(tuple((e.tick, int.from_bytes(e.payload)) for e in _metas(song, TEMPO) if _usable_tempo(e)))


def skipped_tempos(song: Song) -> int:
    return sum(not _usable_tempo(e) for e in _metas(song, TEMPO))


def _usable_meter(e: Event, ppq: int) -> bool:
    """A time signature long enough to read, with a numerator and a bar ``ppq`` holds in whole ticks."""
    return (len(e.payload) >= 2 and bool(e.payload[0]) and e.payload[1] <= MAX_DENOMINATOR_POWER
            and (ppq * 4 * e.payload[0]) % (1 << e.payload[1]) == 0)


def meter_map(song: Song) -> MeterMap:
    """Time signatures from every track; one with a zero numerator, a denominator past 64, or a bar
    the song's PPQ cannot hold in whole ticks is skipped — ``skipped_meters`` counts those."""
    changes = [(e.tick, e.payload[0], 1 << e.payload[1]) for e in _metas(song, TIME_SIGNATURE)
               if _usable_meter(e, song.ppq)]
    return MeterMap(song.ppq, tuple(changes))


def skipped_meters(song: Song) -> int:
    """How many of the song's time signatures ``meter_map`` leaves out. A caller that shows bar
    positions says so: the bars it prints are counted in the meters that remain."""
    return sum(not _usable_meter(e, song.ppq) for e in _metas(song, TIME_SIGNATURE))


def key_signature(e: Event) -> tuple[int, bool] | None:
    """(sharps, minor) of a key-signature event; None for any other event, or one that is not two bytes, has more
    than seven sharps or flats, or a mode other than 0 (major) and 1 (minor)."""
    if e.meta_type != KEY_SIGNATURE or len(e.payload) != 2 or e.payload[1] not in (0, 1):
        return None
    sharps = e.payload[0] - 256 if e.payload[0] > 127 else e.payload[0]
    return (sharps, bool(e.payload[1])) if -7 <= sharps <= 7 else None


def key_map(song: Song) -> KeyMap:
    """Key signatures from every track; one `key_signature` cannot read is skipped — `skipped_keys` counts those."""
    return KeyMap(tuple((e.tick, *found) for e in _metas(song, KEY_SIGNATURE) if (found := key_signature(e))))


def skipped_keys(song: Song) -> int:
    return sum(key_signature(e) is None for e in _metas(song, KEY_SIGNATURE))


def _with_metas(song: Song, meta_type: int, events: list[Event]) -> Song:
    """``song`` with every ``meta_type`` event gone from every track and ``events`` in track 1."""
    if not song.tracks:
        raise ValueError("a song with no tracks has nowhere to write")
    tracks = [replace(t, events=tuple(e for e in t.events if e.meta_type != meta_type)) for t in song.tracks]
    tracks[0] = replace(tracks[0], events=tracks[0].events + tuple(events))
    return replace(song, tracks=tuple(tracks))


def with_tempo(song: Song, tempos: TempoMap) -> Song:
    """``song`` with ``tempos`` as its only tempo events, in track 1 — the conductor in format 1."""
    return _with_metas(song, TEMPO, [Event(t, b"\xff\x51\x03" + usec.to_bytes(3)) for t, usec in tempos.points])


def with_keys(song: Song, keys: KeyMap) -> Song:
    """``song`` with ``keys`` as its only key signatures, in track 1."""
    return _with_metas(song, KEY_SIGNATURE, [Event(t, bytes([0xFF, 0x59, 2, sharps & 0xFF, int(minor)]))
                                              for t, sharps, minor in keys.points])


def rescale(part: Part, ppq: int) -> Part:
    """The Part at another PPQ: note starts, note ends and event ticks each round half up. Of the notes of one pitch and
    channel that start on one tick at the new PPQ, where none rounds to a length, those that had a length and started
    on the earliest old tick of any that had a length keep one tick, and the rest keep none. The part's end, where it
    has one, is the later of its own end rounded half up and the latest note end."""
    def scale(tick: int) -> int:
        return (tick * ppq + part.ppq // 2) // part.ppq

    sounding = {(n.channel, n.pitch, scale(n.tick)) for n in part.notes if scale(n.end) > scale(n.tick)}
    earliest: dict[tuple[int, int, int], int] = {}
    notes = []
    for n in part.notes:
        start, length = scale(n.tick), scale(n.end) - scale(n.tick)
        if n.length and not length and (n.channel, n.pitch, start) not in sounding:
            length = int(earliest.setdefault((n.channel, n.pitch, start), n.tick) == n.tick)
        notes.append(replace(n, tick=start, length=length))
    events = [replace(e, tick=scale(e.tick)) for e in part.events]
    end = None if part.end is None else max([scale(part.end)] + [n.end for n in notes])
    return Part(ppq, notes, events, end=end, orphan_offs=part.orphan_offs, nested_ons=part.nested_ons)


def nested_overlaps(part: Part) -> list[tuple[Note, Note]]:
    """(outer, inner) pairs of one channel and pitch where inner starts later and ends earlier,
    which pairing on read gives back with their lengths swapped."""
    by_key: dict[tuple[int, int], list[Note]] = defaultdict(list)
    for n in part.notes:
        by_key[n.channel, n.pitch].append(n)
    return [(notes[i], notes[j]) for notes in by_key.values() for i, j in sorted(_nested(notes))]


def _nested(notes: list[Note]) -> list[tuple[int, int]]:
    """(outer, inner) indices into ``notes``, which are in tick order."""
    started: list[tuple[int, int]] = []
    found, ready = [], 0
    for j, inner in enumerate(notes):
        while notes[ready].tick < inner.tick:
            insort(started, (notes[ready].end, ready))
            ready += 1
        found += [(i, j) for _, i in started[bisect_right(started, (inner.end, len(notes))):]]
    return found

