"""Terminal and JSON output for `groovebin diff`."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import Any

from ._views import joined
from ._views_timing import _bpm
from .compare import Changed, Difference, TrackDifference
from .events import Event, Note
from .harmony import signature_name
from .maps import stroke
from .song import (KEY_SIGNATURE, TEMPO, TIME_SIGNATURE, TRACK_NAME, Part, Song, key_signature, meter_map, usable_meter,
                   usable_tempo)
from .timing import MeterMap

SHOWN = ("velocity", "length", "off_velocity")
ON_A_LINE = {"velocity": "vel", "length": "len", "off_velocity": "off vel"}
COUNTED = {"velocity": "velocity", "length": "length", "off_velocity": "note-off velocity"}
MARKS = ("~", "-", "+", "")


def event_text(event: Event, ppq: int) -> str:
    """An event by its kind where groovebin names it; any other, and a tempo, time or key signature the song skips,
    as its kind and its bytes in hex."""
    kind = event.kind
    if kind == "meta":
        meta, payload = event.meta_type, event.payload
        if meta == TEMPO and usable_tempo(event):
            return f"tempo {_bpm(int.from_bytes(payload))}"
        if meta == TIME_SIGNATURE and usable_meter(event, ppq):
            return f"time signature {payload[0]}/{1 << payload[1]}"
        if meta == KEY_SIGNATURE and (key := key_signature(event)) is not None:
            return f"key signature {signature_name(*key)}"
        if meta == TRACK_NAME:
            return f"track name {payload.decode('latin-1')!r}"
        return f"meta 0x{meta:02x}" + (f" {payload.hex()}" if payload else "")
    if kind in ("sysex", "escape"):
        return f"{kind} {event.data.hex()}"
    head = f"ch {event.channel:2d}  {kind}"
    if kind in ("control", "polytouch"):
        return f"{head} {event.data[1]} = {event.value}"
    if kind == "bend":
        return f"{head} {event.bend}"
    return f"{head} {event.value}"


def same_line(first: str, second: str, tracks: list[int] | None, bytes_differ: bool) -> str:
    line = f"{first} and {second} hold the same notes and events"
    if tracks:
        numbers = sorted(set(tracks))
        line += f" in track{'s' * (len(numbers) > 1)} {joined(numbers)}"
    elif bytes_differ:
        line += "; the files' bytes differ"
    return line


def _label(part: Part) -> str:
    return f" {part.name!r}" if part.name else ""


def _off(value: int | None) -> str:
    return "-" if value is None else str(value)


class _Lines:
    """One track's lines under its heading: each with its place in time order, the text it prints, and what it stands
    for, so lines that would read the same can be told apart."""

    def __init__(self, a: Song, b: Song, map_name: str | None) -> None:
        self.a, self.b, self.map_name = a, b, map_name
        self.meters = meter_map(a), meter_map(b)
        self.rows: list[tuple[tuple, str, str, str, bool]] = []

    def _ppq(self, side: int) -> str:
        return f", PPQ {(self.a, self.b)[side].ppq}" if self.a.ppq != self.b.ppq else ""

    def _add(self, side: int, tick: int, mark: str, kind: int, pitch: int, text: str, ident: str,
             shown: bool = False) -> None:
        song = (self.a, self.b)[side]
        where = (Fraction(tick, song.ppq), MARKS.index(mark), kind, pitch)
        self.rows.append((where, mark, f"bar {self.meters[side].bar(tick):8.3f}  {text}", ident + self._ppq(side), shown))

    def _stroke(self, pitch: int) -> str:
        return f"  {stroke(self.map_name, pitch) or '-'}" if self.map_name else ""

    def note(self, side: int, mark: str, n: Note) -> None:
        text = (f"ch {n.channel:2d}  note {n.pitch:3d}  vel {n.velocity:3d}  len {n.length:6d}{self._stroke(n.pitch)}")
        self._add(side, n.tick, mark, 1, n.pitch, text, _note_ident(n))

    def changed(self, c: Changed, others: tuple[Note, ...]) -> None:
        """``others``: the first file's other notes; one of them at this note's key with its values in the changed
        fields would read as this line, so the line then names its note."""
        def shown(name: str, n: Note) -> str:
            value = getattr(n, name)
            return _off(value) if name == "off_velocity" else str(value)

        changes = "  ".join(f"{ON_A_LINE[f]} {shown(f, c.first)} -> {shown(f, c.second)}" for f in SHOWN if f in c.fields)
        n = c.first
        text = f"ch {n.channel:2d}  note {n.pitch:3d}  {changes}{self._stroke(n.pitch)}"
        like = any(o != n and (o.tick, o.channel, o.pitch) == (n.tick, n.channel, n.pitch)
                   and all(getattr(o, f) == getattr(n, f) for f in c.fields) for o in others)
        self._add(0, n.tick, "~", 1, n.pitch, text, _note_ident(n), like)

    def event(self, side: int, mark: str, e: Event) -> None:
        self._add(side, e.tick, mark, 0, 0, event_text(e, (self.a, self.b)[side].ppq), f"tick {e.tick}, {e.data.hex()}")

    def order(self, tick: int, kind: int, what: str) -> None:
        self._add(0, tick, "", kind, 128, f"{what} in another order", f"tick {tick}")

    def lines(self) -> list[str]:
        """The lines in time order; those that would read the same and stand for different things each end with what
        they stand for."""
        alike: dict[str, set[tuple[str, str]]] = defaultdict(set)
        for _, mark, text, ident, _ in self.rows:
            alike[text].add((mark, ident))
        out = []
        for _, mark, text, ident, shown in sorted(self.rows, key=lambda row: row[0]):
            line = f"  {mark} {text}" if mark else f"  {text}"
            out.append(f"{line}  [{ident}]" if shown or len(alike[text]) > 1 else line)
        return out


def _note_ident(n: Note) -> str:
    return f"tick {n.tick}, vel {n.velocity}, len {n.length}, off vel {_off(n.off_velocity)}"


def _track_heading(d: TrackDifference, label: str) -> str:
    parts = []
    if d.changed:
        counts = [f"{k} {COUNTED[f]}" for f in SHOWN if (k := sum(f in c.fields for c in d.changed))]
        parts.append(f"{len(d.changed)} of {d.notes} note(s) changed ({', '.join(counts)})")
    if d.only_first:
        parts.append(f"{len(d.only_first)} only in the first")
    if d.only_second:
        parts.append(f"{len(d.only_second)} only in the second")
    if events := len(d.events_only_first) + len(d.events_only_second) + len(d.reordered):
        parts.append(f"{events} other event(s) differ")
    if d.notes_reordered:
        parts.append(f"notes in another order at {len(d.notes_reordered)} tick(s)")
    if d.end is not None:
        parts.append("its end differs")
    return f"track {d.number}{label}: {', '.join(parts)}"


def _end(tick: int | None, meters: MeterMap) -> str:
    return "-" if tick is None else f"bar {meters.bar(tick):8.3f}"


def _track_lines(d: TrackDifference, a: Song, b: Song, map_name: str | None) -> list[str]:
    rows = _Lines(a, b, map_name)
    for c in d.changed:
        rows.changed(c, a.tracks[d.number - 1].notes)
    for side, mark, notes, events in ((0, "-", d.only_first, d.events_only_first),
                                      (1, "+", d.only_second, d.events_only_second)):
        for n in notes:
            rows.note(side, mark, n)
        for e in events:
            rows.event(side, mark, e)
    for tick in d.reordered:
        rows.order(tick, 0, "other events")
    for tick in d.notes_reordered:
        rows.order(tick, 1, "notes")
    out = [_track_heading(d, _label(a.tracks[d.number - 1])), *rows.lines()]
    if d.end is not None:
        out.append(f"  ends {_end(d.end[0], rows.meters[0])} -> {_end(d.end[1], rows.meters[1])}")
    return out


def difference_lines(first: str, second: str, a: Song, b: Song, diff: Difference, map_name: str | None) -> list[str]:
    """The counts, the header fields that differ, then each track that differs, by number."""
    alone = [(n, 0, a.tracks[n - 1]) for n in diff.only_first] + [(n, 1, b.tracks[n - 1]) for n in diff.only_second]
    changed = sum(len(t.changed) for t in diff.tracks)
    only = [sum(len(t.only_first) for t in diff.tracks), sum(len(t.only_second) for t in diff.tracks)]
    events = sum(len(t.events_only_first) + len(t.events_only_second) + len(t.reordered) for t in diff.tracks)
    for _, side, part in alone:
        only[side] += len(part.notes)
        events += len(part.events)
    head = (f"{first} -> {second}: {changed} note(s) changed, {only[0]} only in the first, {only[1]} only in the "
            f"second, {events} other event(s) differ")
    if ordered := sum(len(t.notes_reordered) for t in diff.tracks):
        head += f", notes in another order at {ordered} tick(s)"
    if ends := sum(t.end is not None for t in diff.tracks):
        head += f", {ends} track end(s) differ"
    lines = [head]
    for word, pair in (("format", diff.format), ("PPQ", diff.ppq)):
        if pair:
            lines.append(f"  {word} {pair[0]} -> {pair[1]}")
    if diff.track_count:
        lines.append(f"  {diff.track_count[0]} track(s) -> {diff.track_count[1]}")
    sections: list[tuple[int, list[str]]] = [(t.number, _track_lines(t, a, b, map_name)) for t in diff.tracks]
    for n, side, part in alone:
        sections.append((n, [f"track {n}{_label(part)}: only in the {('first', 'second')[side]}, "
                             f"{len(part.notes)} note(s), {len(part.events)} other event(s)"]))
    for _, section in sorted(sections, key=lambda s: s[0]):
        lines += section
    return lines


def _note_record(n: Note, meters: MeterMap) -> dict[str, Any]:
    return {"tick": n.tick, "bar": meters.bar(n.tick), "channel": n.channel, "pitch": n.pitch, "velocity": n.velocity,
            "length": n.length, "off_velocity": n.off_velocity}


def _event_record(e: Event, meters: MeterMap, ppq: int) -> dict[str, Any]:
    return {"tick": e.tick, "bar": meters.bar(e.tick), "bytes": e.data.hex(), "text": event_text(e, ppq)}


def _track_record(d: TrackDifference, a: Song, b: Song) -> dict[str, Any]:
    ma, mb = meter_map(a), meter_map(b)
    return {
        "track": d.number, "name": a.tracks[d.number - 1].name, "notes": d.notes,
        "changed": [{"tick": c.first.tick, "bar": ma.bar(c.first.tick), "channel": c.first.channel,
                     "pitch": c.first.pitch, "velocity": c.first.velocity, "length": c.first.length,
                     "off_velocity": c.first.off_velocity, "first": {f: getattr(c.first, f) for f in c.fields},
                     "second": {f: getattr(c.second, f) for f in c.fields}} for c in d.changed],
        "only_first": [_note_record(n, ma) for n in d.only_first],
        "only_second": [_note_record(n, mb) for n in d.only_second],
        "events_only_first": [_event_record(e, ma, a.ppq) for e in d.events_only_first],
        "events_only_second": [_event_record(e, mb, b.ppq) for e in d.events_only_second],
        "reordered": list(d.reordered), "notes_reordered": list(d.notes_reordered),
        "end": list(d.end) if d.end is not None else None}


def difference_record(first: str, second: str, a: Song, b: Song, diff: Difference, bytes_differ: bool) -> dict:
    """``--json``'s record: each header field as [first, second] where it differs, and per track that differs its
    notes and events, each at its own file's tick and bar."""
    def pair(value: tuple[int, int] | None) -> list[int] | None:
        return list(value) if value else None

    return {"first": first, "second": second, "same": diff.same, "bytes_differ": bytes_differ,
            "format": pair(diff.format), "ppq": pair(diff.ppq), "track_count": pair(diff.track_count),
            "tracks_only_first": list(diff.only_first), "tracks_only_second": list(diff.only_second),
            "tracks": [_track_record(t, a, b) for t in diff.tracks]}
