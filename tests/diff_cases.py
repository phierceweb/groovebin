"""Generated pairs for `groovebin diff`'s properties: a song, and a copy of it with up to four edits drawn from every
kind of difference a file can hold, each pair written as two files."""

import random
from dataclasses import dataclass, replace

from groovebin.events import RANK, Event, Note
from groovebin.midi import write
from groovebin.song import Part, Song, rescale

KINDS = ("velocity", "length", "off velocity", "pitch", "start", "note added", "note dropped", "notes swapped",
         "event added", "event dropped", "event changed", "events swapped", "end", "track added", "track dropped",
         "format", "ppq", "bytes")
PITCHES = (36, 38, 42, 46)
ORPHAN = b"\x00\x80\x7f\x00"     # a note-off for a key nothing strikes


@dataclass(frozen=True)
class Case:
    seed: int
    kinds: tuple[str, ...]
    first: bytes
    second: bytes


def _note(rng, ppq):
    grid = (0, 1, ppq // 4, ppq // 2, ppq, ppq + 1, 2 * ppq, 3 * ppq - 1)
    return Note(rng.choice(grid), rng.choice((0, 1, ppq // 8, ppq // 4, ppq)), rng.randint(1, 3),
                rng.choice(PITCHES), rng.choice((1, 64, 100, 127)), rng.choice((None, None, 0, 64)))


def _sharing(rng, n):
    """Another note at ``n``'s tick and pitch: on its channel with other fields, or on another with its length."""
    if rng.random() < 0.5:
        return replace(n, channel=n.channel % 3 + 1, velocity=rng.choice((2, 90)))
    return replace(n, length=n.length + rng.choice((1, 5)), velocity=rng.choice((n.velocity, 3)))


def _event(rng, ppq, *, conductor):
    tick = rng.choice((0, ppq, 2 * ppq, ppq + 1))
    ch = rng.randint(0, 2)
    kinds = [lambda: bytes([0xB0 | ch, rng.choice((0, 1, 7, 32)), rng.randint(0, 127)]),
             lambda: bytes([0xC0 | ch, rng.randint(0, 127)]),
             lambda: bytes([0xE0 | ch, rng.randint(0, 127), rng.randint(0, 127)]),
             lambda: b"\xf0\x7e" + bytes([rng.randint(0, 127)]) + b"\xf7",
             lambda: b"\xff\x03\x03" + rng.choice((b"Kit", b"Bas"))]
    if conductor:
        kinds += [lambda: b"\xff\x51\x03" + rng.choice((500000, 500001, 600000)).to_bytes(3),
                  lambda: b"\xff\x58\x04" + bytes([rng.choice((3, 4)), 2, rng.choice((24, 36)), 8])]
    return Event(tick, rng.choice(kinds)())


def _part(rng, ppq, *, conductor):
    notes = [_note(rng, ppq) for _ in range(rng.randint(0, 8))]
    notes += [_sharing(rng, n) for n in notes if rng.random() < 0.3]
    events = [_event(rng, ppq, conductor=conductor) for _ in range(rng.randint(0, 5))]
    events += [replace(_event(rng, ppq, conductor=conductor), tick=e.tick) for e in events if rng.random() < 0.4]
    return Part(ppq, notes, events, end=rng.choice((None, None, 4 * ppq)))


def song(rng):
    ppq, count = rng.choice((96, 480, 960)), rng.randint(1, 3)
    return Song(ppq, rng.choice((0, 1)) if count == 1 else 1,
                [_part(rng, ppq, conductor=i == 0) for i in range(count)])


def _with(s, i, part):
    return replace(s, tracks=s.tracks[:i] + (part,) + s.tracks[i + 1:])


def _a_note(rng, s, field, values):
    held = [(i, j) for i, t in enumerate(s.tracks) for j, n in enumerate(t.notes)]
    if not held:
        return None
    i, j = rng.choice(held)
    n = s.tracks[i].notes[j]
    value = rng.choice([v for v in values(s.ppq) if v != getattr(n, field)])
    notes = list(s.tracks[i].notes)
    notes[j] = replace(n, **{field: value})
    return _with(s, i, replace(s.tracks[i], notes=notes))


def _swapped(rng, s, attr, alike):
    pairs = [(i, j) for i, t in enumerate(s.tracks) for j in range(len(getattr(t, attr)) - 1)
             if alike(getattr(t, attr)[j], getattr(t, attr)[j + 1])]
    if not pairs:
        return None
    i, j = rng.choice(pairs)
    items = list(getattr(s.tracks[i], attr))
    items[j], items[j + 1] = items[j + 1], items[j]
    return _with(s, i, replace(s.tracks[i], **{attr: items}))


def _dropped(rng, s, attr):
    held = [(i, j) for i, t in enumerate(s.tracks) for j in range(len(getattr(t, attr)))]
    if not held:
        return None
    i, j = rng.choice(held)
    items = list(getattr(s.tracks[i], attr))
    del items[j]
    return _with(s, i, replace(s.tracks[i], **{attr: items}))


def _added(rng, s, item):
    i = rng.randrange(len(s.tracks))
    attr = "notes" if isinstance(item, Note) else "events"
    return _with(s, i, replace(s.tracks[i], **{attr: (*getattr(s.tracks[i], attr), item)}))


def _event_changed(rng, s):
    held = [(i, j) for i, t in enumerate(s.tracks) for j, e in enumerate(t.events) if e.kind != "meta"]
    if not held:
        return None
    i, j = rng.choice(held)
    e = s.tracks[i].events[j]
    data = bytearray(e.data)
    data[-2 if e.kind == "sysex" else -1] ^= 1
    events = list(s.tracks[i].events)
    events[j] = Event(e.tick, bytes(data))
    return _with(s, i, replace(s.tracks[i], events=events))


def _rescaled(rng, s):
    ppq = rng.choice((2 * s.ppq, 5 * s.ppq, s.ppq // 2 if s.ppq % 2 == 0 else 3 * s.ppq))
    return Song(ppq, s.format, [rescale(t, ppq) for t in s.tracks])


EDITS = {
    "velocity": lambda rng, s: _a_note(rng, s, "velocity", lambda ppq: (1, 63, 100, 127)),
    "length": lambda rng, s: _a_note(rng, s, "length", lambda ppq: (0, 1, ppq // 2, 2 * ppq)),
    "off velocity": lambda rng, s: _a_note(rng, s, "off_velocity", lambda ppq: (None, 0, 64, 127)),
    "pitch": lambda rng, s: _a_note(rng, s, "pitch", lambda ppq: (*PITCHES, 49)),
    "start": lambda rng, s: _a_note(rng, s, "tick", lambda ppq: (0, 1, ppq // 4, ppq, ppq + 1)),
    "note added": lambda rng, s: _added(rng, s, _note(rng, s.ppq)),
    "note dropped": lambda rng, s: _dropped(rng, s, "notes"),
    "notes swapped": lambda rng, s: _swapped(rng, s, "notes", lambda x, y: (x.tick, x.pitch, x.length)
                                              == (y.tick, y.pitch, y.length) and x != y),
    "event added": lambda rng, s: _added(rng, s, _event(rng, s.ppq, conductor=True)),
    "event dropped": lambda rng, s: _dropped(rng, s, "events"),
    "event changed": _event_changed,
    "events swapped": lambda rng, s: _swapped(rng, s, "events", lambda x, y: x.tick == y.tick
                                               and RANK[x.kind] == RANK[y.kind] and x != y),
    "end": lambda rng, s: (lambda i: _with(s, i, replace(s.tracks[i], end=rng.choice((None, 7 * s.ppq, 9 * s.ppq)))))(
        rng.randrange(len(s.tracks))),
    "track added": lambda rng, s: replace(s, tracks=(*s.tracks, _part(rng, s.ppq, conductor=False)))
    if s.format == 1 else None,
    "track dropped": lambda rng, s: replace(s, tracks=s.tracks[:-1]) if len(s.tracks) > 1 else None,
    "format": lambda rng, s: replace(s, format=1 - s.format) if len(s.tracks) == 1 else None,
    "ppq": _rescaled,
}


def _orphaned(data):
    """``data`` with a note-off for a key nothing strikes at the start of its first track: the same song in other
    bytes."""
    start = data.index(b"MTrk")
    size = int.from_bytes(data[start + 4:start + 8])
    return data[:start + 4] + (size + len(ORPHAN)).to_bytes(4) + ORPHAN + data[start + 8:]


def case(seed):
    """Seeds ending 0 make no edit, 6 to 8 two to four drawn at random, the rest one edit, each kind in turn."""
    rng = random.Random(seed)
    first = song(rng)
    second, kinds, wanted = first, [], (0, 1, 1, 1, 1, 1, 2, 3, 4, 1)[seed % 10]
    turn = seed // 10 * 6 + (0, 0, 1, 2, 3, 4, 0, 0, 0, 5)[seed % 10]
    while len(kinds) < wanted:
        kind = KINDS[turn % len(KINDS)] if wanted == 1 else rng.choice(KINDS)
        edited = second if kind == "bytes" else EDITS[kind](rng, second)
        if edited is None:
            turn += wanted == 1
            continue
        second = edited
        kinds.append(kind)
    data = write(second)
    return Case(seed, tuple(kinds), write(first), _orphaned(data) if "bytes" in kinds else data)
