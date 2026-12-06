"""A transform's steps run over one Part (`apply_steps`), in order, and over a song's tracks (`transform_song`), as
`groovebin transform` runs them."""

from __future__ import annotations

import random
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal, cast

from ..harmony import MODES, Chord, Scale, Span, chart, from_signature, parse_key, roots, scale_of
from ..song import (KEY_SIGNATURE, Part, Song, key_map, key_signature, meter_map, nested_overlaps, tempo_map)
from .edits import masked
from .follow import follow, laid
from .presets import run
from .select import Range, apply_all, position_ticks, time_ticks
from .select import select as picked
from .steps_parse import OpsStep, PresetStep, Step, reads_key, refuse_follow_order, refuse_moved_keys
from .theory import Hold, Keys, key_at, no_hold

if TYPE_CHECKING:
    from ..maps import NoteMap
    from ..timing import MeterMap


@dataclass(frozen=True)
class Stepped:
    """A part after its steps, and what its follow steps could not keep, summed (`Followed`'s counts)."""
    part: Part
    anticipated: int
    ringing: int
    doubled: int
    folded: int


def _selected(part: Part, wanted: set[int] | None) -> frozenset[int] | None:
    return None if wanted is None else frozenset(k for k, n in enumerate(part.notes) if n.tag in wanted)


def _unheld(part: Part, mask: frozenset[int] | None, hold: Hold) -> frozenset[int]:
    return frozenset(k for k in (range(len(part.notes)) if mask is None else mask) if not hold(part.notes[k].pitch))


def _in_mode(major: int, target: Scale) -> Scale:
    """An estimated key in ``target``'s mode: notes alone cannot tell C major from A minor."""
    if target.kind not in MODES:
        raise ValueError(f"change-key to {target} needs the key the notes are in: give --key")
    return Scale((major + MODES[target.kind]) % 12, target.kind)


def _landed(before: dict[object, int], part: Part, hold: Hold, map_name: str) -> None:
    for n in part.notes:
        if not hold(before[n.tag]) and hold(n.pitch):
            raise ValueError(f"note {before[n.tag]} would move to {n.pitch}, an {map_name} keyswitch: it would play an "
                             "articulation, not a note")


def _from(spans: Sequence[Span], start: int) -> list[Span]:
    return [Span(s.start - start, s.end - start, s.chord) for s in spans]


def apply_steps(part: Part, steps: Sequence[Step], *, meters: MeterMap, seed: int | random.Random = 0,
                selected: Collection[int] | None = None, keys: Keys | None = None, estimated: bool = False,
                chords: Sequence[Span] | None = None, end: int | None = None, first: int | None = None,
                bass_map: NoteMap | None = None, bass: bool = True, start: int = 0) -> Stepped:
    """``steps`` in order over ``part``, whose tick 0 is ``start`` on the song's timeline (``meters``, key points and
    spans are on that timeline). ``selected`` is indices into ``part.notes`` (what `select` gives; None is every note),
    and each step acts on those same notes wherever the steps before have moved them; an index the part lacks is
    refused, as `apply_all` refuses it.

    A bass map's keyswitches keep their pitch: its pitch operations and reverse-pitch skip them, and a step that moves
    a played note onto one is refused; follow keeps the notes in its ``range``. A drum map holds nothing.
    ``keys`` is the key the notes are in, for the theory presets; with ``estimated`` it is one Scale guessed from the
    notes as a major key, and change-key takes it in the target's mode. ``chords`` is what follow moves the notes from; its
    chart is laid to ``end`` (default: ``start`` plus the part's last note's end). Change-key reads its source at part
    tick ``first`` (default: the first note that is not a keyswitch). Notes keep their tags; ``part`` is left as it
    was."""
    if estimated and keys is not None and not isinstance(keys, Scale):
        raise ValueError("estimated takes one Scale, the key guessed from the notes, not key points")
    rng = seed if isinstance(seed, random.Random) else random.Random(seed)
    holding = bass_map is not None and bass_map.kind == "bass"
    hold = cast("NoteMap", bass_map).is_keyswitch if holding else no_hold
    register = cast("NoteMap", bass_map).range if holding else None
    tags = [n.tag for n in part.notes]
    if first is None:
        first = min((n.tick for n in part.notes if not hold(n.pitch)), default=0)
    if end is None:
        end = start + max((n.end for n in part.notes), default=0)
    wanted = None if selected is None else masked(part, frozenset(selected))
    kept = [0, 0, 0, 0]
    part = replace(part, notes=tuple(replace(n, tag=k) for k, n in enumerate(part.notes)))
    for step in steps:
        before = {n.tag: n.pitch for n in part.notes}
        if isinstance(step, OpsStep):
            pitched = [o for o in step.operations if o.field == "pitch"] if holding else []
            if pitched:
                part = apply_all(part, _unheld(part, _selected(part, wanted), hold), pitched, seed=rng, meters=meters,
                                 start=start)
            rest = [o for o in step.operations if o not in pitched]
            if rest:
                part = apply_all(part, _selected(part, wanted), rest, seed=rng, meters=meters, start=start)
        else:
            mask = _selected(part, wanted)
            if holding and step.name == "reverse-pitch":
                mask = _unheld(part, mask, hold)
            if step.name == "change-key":
                target = cast(Scale, step.value)
                source = None if keys is None else (
                    _in_mode(cast(Scale, keys).tonic, target) if estimated else key_at(keys, start + first))
                part = run(part, mask, step.name, target, seed=rng, meters=meters, keys=source, hold=hold, at=first)
                keys, estimated = target, False
            elif step.name == "follow":
                if chords is None:
                    raise ValueError("follow needs the chords the notes were played over")
                try:
                    target_spans = laid(cast(Sequence[Sequence[Chord | None]], step.value), meters, end)
                except ValueError as e:
                    raise ValueError(f"{step.text!r}: {e}") from e
                got = follow(part, mask, _from(chords, start), _from(target_spans, start), hold=hold,
                             register=register, bass=bass)
                part, chords = got.part, target_spans
                kept = [a + b for a, b in zip(kept, (got.anticipated, got.ringing, got.doubled, got.folded), strict=True)]
            else:
                part = run(part, mask, step.name, step.value, seed=rng, meters=meters, start=start, keys=keys, hold=hold)
        _landed(before, part, hold, bass_map.name if bass_map is not None else "")
    return Stepped(replace(part, notes=tuple(replace(n, tag=tags[cast(int, n.tag)]) for n in part.notes)), *kept)


@dataclass(frozen=True)
class Transformed:
    """What `transform_song` did. ``song`` is the song after it; ``tracks`` is (index, notes selected) for each track
    transformed, in order. ``keys`` and ``key_from`` (``"given"``, ``"signatures"`` or ``"estimated"``) are set when a
    step read the key: the Scale given, the file's key signatures as (tick, Scale) points, or the major key the notes
    were estimated in. ``chords`` and ``bars`` are set when a follow step read the chords, laid over the song's
    ``bars`` bars; ``chart`` is the chart given, None when the chords were read from the notes. ``kept`` is follow's
    four counts summed (`Stepped`); ``nested`` counts the note pairs a reader would swap (`nested_overlaps`).
    ``landed`` is the last change-key's target; ``left`` counts the key signatures in other keys a change of mode
    left as they were; ``others`` is the tracks not transformed that hold a key signature."""
    song: Song
    tracks: tuple[tuple[int, int], ...]
    keys: Keys | None
    key_from: Literal["given", "signatures", "estimated"] | None
    chords: list[Span] | None
    chart: list[tuple[Chord, ...]] | None
    bars: int
    kept: tuple[int, int, int, int]
    nested: int
    landed: Scale | None
    left: int
    others: tuple[int, ...]


def _refuse_tracks(song: Song, tracks: Sequence[int]) -> None:
    for i in tracks:
        if not 0 <= i < len(song.tracks):
            raise ValueError(f"track index {i} is not in the song, which holds {len(song.tracks)} track(s)")
    if (repeated := next((i for k, i in enumerate(tracks) if i in tracks[:k]), None)) is not None:
        raise ValueError(f"track index {repeated} is given twice")


def transform_song(song: Song, steps: Sequence[Step], *, tracks: Sequence[int], select: dict[str, Range] | None = None,
                   key: str | None = None, chords: str | None = None, bass_map: NoteMap | None = None,
                   bass: bool = True, seed: int | random.Random = 0) -> Transformed:
    """``steps`` over each of ``tracks`` (indices into ``song.tracks``) in turn, one random generator drawn on across
    them (`apply_steps`); the other tracks stay as they are. ``select`` is `parse_select`'s result, its positions in
    bars or milliseconds, picked from each track as it was read. ``key`` is the key the notes are in, as text
    (`parse_key`); without it a step that reads the key takes the file's key signatures, or else an estimate from
    the transformed tracks' notes. ``chords`` is the chart the notes were played over, as text (`chart`); without it
    follow reads them from those notes (`roots`). A bass map's keyswitches are left out of both. Change-key reads its
    source at the earliest note of the transformed tracks that is not a keyswitch, and follow's charts are laid to
    the end of the song's last note on any track.

    Refused, in this order: a track index out of range or given twice, the steps' order (`refuse_follow_order`), the
    selection's positions, the key, the file's changing keys after a speed change or a change-key
    (`refuse_moved_keys`), the chords, then each track's steps."""
    _refuse_tracks(song, tracks)
    refuse_follow_order(steps, key_given=key is not None)
    meters = meter_map(song)
    conditions = {f: r for f, r in (select or {}).items() if f not in ("tick", "time")}
    if select and "tick" in select:
        conditions["tick"] = position_ticks(select["tick"], meters)
    if select and "time" in select:
        conditions["tick"] = time_ticks(select["time"], tempo_map(song), ppq=song.ppq)
    hold = cast("NoteMap", bass_map).is_keyswitch if bass_map is not None and bass_map.kind == "bass" else no_hold
    played = [n for i in tracks for n in song.tracks[i].notes if not hold(n.pitch)]
    keys: Keys | None = None
    key_from: Literal["given", "signatures", "estimated"] | None = None
    if any(reads_key(s) for s in steps):
        if key is not None:
            keys, key_from = parse_key(key), "given"
        elif (signed := key_map(song)).points:
            keys = list(dict.fromkeys((t, from_signature(s, m)) for t, s, m in signed.points))
            key_from = "signatures"
        elif (major := scale_of(played)) is not None:
            keys, key_from = Scale(major), "estimated"
        else:
            raise ValueError("no key to move notes in: the file has no key signature and too few pitch classes to "
                             "estimate one; give --key")
        refuse_moved_keys(steps, keys)
    end = max((n.end for t in song.tracks for n in t.notes), default=0)
    spans, given, bars = None, None, 0
    if any(isinstance(s, PresetStep) and s.name == "follow" for s in steps):
        bars = meters.bar_of(max(end - 1, 0))
        if chords is not None:
            try:
                given = chart(chords)
                spans = laid(given, meters, end)
            except ValueError as e:
                raise ValueError(f"--chords: {e}") from e
        elif not (spans := roots(played, meters, bars)):
            raise ValueError("no chords to read from the notes: give --chords")
    first = min((n.tick for n in played), default=0)
    rng = seed if isinstance(seed, random.Random) else random.Random(seed)
    after, done, kept, nested = list(song.tracks), [], [0, 0, 0, 0], 0
    for i in tracks:
        wanted = picked(song.tracks[i], **conditions) if select else None
        got = apply_steps(song.tracks[i], steps, meters=meters, seed=rng, selected=wanted, keys=keys,
                          estimated=key_from == "estimated", chords=spans, end=end, first=first, bass_map=bass_map,
                          bass=bass)
        after[i] = got.part
        done.append((i, len(song.tracks[i].notes) if wanted is None else len(wanted)))
        kept = [a + b for a, b in zip(kept, (got.anticipated, got.ringing, got.doubled, got.folded), strict=True)]
        nested += len(nested_overlaps(got.part))
    changed = [cast(Scale, s.value) for s in steps if isinstance(s, PresetStep) and s.name == "change-key"]
    landed = changed[-1] if changed and tracks else None
    others = tuple(k for k, t in enumerate(song.tracks)
                   if k not in tracks and any(e.meta_type == KEY_SIGNATURE for e in t.events))
    return Transformed(replace(song, tracks=tuple(after)), tuple(done), keys, key_from, spans, given, bars,
                       (kept[0], kept[1], kept[2], kept[3]), nested, landed,
                       _left(song, after, tracks, landed, first) if landed is not None else 0, others)


def _left(song: Song, after: list[Part], tracks: Sequence[int], landed: Scale, first: int) -> int:
    """Key signatures in other keys than ``landed`` that the steps left as they were, on a change of mode."""
    signed = key_map(song)
    base = signed.at(first) or (signed.points[0][1:] if signed.points else None)
    if base is None or base[1] == (landed.kind == "minor"):
        return 0
    return sum(1 for i in tracks for e in after[i].events if (found := key_signature(e))
               and e in song.tracks[i].events and from_signature(*found) != landed)
