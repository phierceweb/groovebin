"""A bassline by rules, over a drum part's kicks and a chord chart. The rates are close to EZbass's own grooves' (docs):
the chord's bass note on every change, chord tones between changes by how often those grooves play them, and an
approach note one or two sixteenths before a change."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import cast

from ..events import Note
from ..harmony import Span, refuse_narrow
from .bass_tones import APPROACHES, approach, degree, nearest

APPROACH_RATE = 0.588
REGISTER = (28, 50)
CHANNEL = 1
CHANGE_VELOCITY = 85
APPROACH_SHARE = 0.8
MUTE_LENGTH = 10
MIN_PPQ = 8
NO_APPROACH = "approach notes are not written with a push, roots only or a rest in the chart: give an approach rate of 0"


class TooFewTicks(ValueError):
    """Drums at a PPQ under `MIN_PPQ`, which the rules cannot place a 32nd in; a caller holding the file can name it."""


class CloseChords(ValueError):
    """Chords starting at ticks ``first`` and ``second``, a 32nd note or less apart; a caller with a meter map can name
    the bar."""

    def __init__(self, first: int, second: int) -> None:
        super().__init__(f"chords at ticks {first} and {second}: chords start more than a 32nd note apart")
        self.first, self.second = first, second

    def __reduce__(self) -> tuple[type[CloseChords], tuple[int, int]]:
        return CloseChords, (self.first, self.second)


@dataclass(frozen=True)
class BassLine:
    """A line and what went into it; ``pushes`` is the notes a push moved to another pitch class, None with no push.
    ``origins`` gives each note counted here its tick and ``kick``, ``snare``, ``approach``, ``push`` or ``mute``, a
    pushed note twice."""
    notes: tuple[Note, ...]
    on_kicks: int
    on_changes: int
    approaches: int
    mutes: int
    on_snares: int | None = None
    pushes: int | None = None
    origins: tuple[tuple[int, str], ...] = field(default=(), compare=False, repr=False)


def bass_line(kicks: list[tuple[int, int]], snares: list[int], spans: list[Span], ppq: int, *, seed: int,
              approach: float | None = None, register: tuple[int, int] = REGISTER, mute: int | None = None,
              snare_hits: list[tuple[int, int]] | None = None, root_only: bool = False,
              push: bool = False) -> BassLine:
    """A note on the kicks ``(tick, velocity)`` inside the chords, and on ``snare_hits`` inside them; strokes within a
    32nd of each other or of a change can share one. It refuses chords that start a 32nd note or less apart, the same
    chord repeated included. It refuses a ``ppq`` below 8. The chords (``spans``) may come in any order; a chord with no
    length, and chords that overlap, are refused before anything else. The chord's bass note on its first beat and on
    every change (a new bass note), stroke or not; a chord tone between, or with ``root_only`` the bass note again. A
    gap between the chords, or before the first, is a rest: no note starts or rings in it, and the chord after it gets
    no note of its own: its first note is its bass note. A stroke in ``kicks`` or ``snare_hits`` in a rest a 32nd
    or less before the chord after it can give that chord its bass note, at that chord's start. With ``push`` a note in
    the eighth before a change, or a 32nd ahead of that eighth, plays the new bass note — never across a rest, never a
    chord's first stroke after one, never a note on a change — and such a change loses the note it would get with no
    stroke's note on it. A sixteenth is ``ppq // 4`` ticks, an eighth ``ppq // 2`` and a 32nd ``ppq // 8``. With
    probability ``approach`` (the measured rate by default) a change with no other note starting in the two sixteenths
    before it gets an approach note, its interval from the new bass note drawn at the measured rates (``APPROACHES``): a
    half or whole step below or above, or the fifth. The fifth goes a fourth below or a fifth above the new bass note,
    whichever is nearer the note before the approach, and when both are as near, the lower of those inside ``register``.
    An approach that would fall outside ``register``, or within a 32nd after the start of the note before it, is left
    out. With ``push``, ``root_only`` or a rest none is written: the default is 0 and a rate above it is refused. Every
    note but an approach note takes the octave nearest the note before it (an approach note does not count as that
    note), inside ``register``, and lasts until the next note, a rest or the end of the last chord, two quarter notes at
    most. ``mute`` is a keyswitch on every snare inside the chords with no note of the line, keyswitches aside, starting
    within a 32nd of it. Keyswitches are not notes in these rules: none is the note before another or the next note, and
    each ends by the next keyswitch, the next rest or the end of the last chord. ``mute`` is refused with
    ``snare_hits``. The same inputs and seed give the same line."""
    spans, approach = _checked(spans, seed=seed, ppq=ppq, register=register, approach=approach, push=push,
                               root_only=root_only, mute=mute, snare_hits=snare_hits)
    rng, window = random.Random(seed), ppq // 8
    ends, begins = _runs(spans)
    changes = [s for i, s in enumerate(spans) if i == 0 or s.chord.lowest != spans[i - 1].chord.lowest]
    onsets, starts = _on_changes(_onsets(kicks, snare_hits, spans=spans, window=window), spans, changes=changes,
                                 window=window)
    planned = _pitch_classes(onsets, starts, spans=spans, window=window, rng=rng, root_only=root_only)
    pushed: list[int] = []
    if push:
        planned, pushed = _pushed(planned, changes, onsets=onsets, starts=starts, begins=begins, spans=spans, ppq=ppq)
    leads = _leads(planned, changes, rng=rng, approach=approach, ppq=ppq)
    placed, led = _octaves(planned, leads, register=register, window=window)
    notes = _held(placed, spans, ends=ends, window=window, ppq=ppq)
    mutes = _mutes(snares, spans, notes=notes, window=window)
    if mute is not None:
        notes += _mute_notes(mutes, mute, spans=spans, ends=ends, window=window)
    origins = [(tick, source) for tick, (_v, source) in onsets.items() if source is not None]
    origins += [(t, "approach") for t in led] + [(t, "push") for t in pushed]
    origins += [(t, "mute") for t in mutes] if mute is not None else []
    return counted(BassLine(tuple(sorted(notes, key=lambda n: (n.tick, n.pitch))), 0, len(changes) - 1, 0, 0,
                            0 if snare_hits is not None else None, 0 if push else None, tuple(sorted(origins))))


def counted(line: BassLine) -> BassLine:
    """``line`` with its counts taken from its ``origins``; a count that is None, for an option not asked for, stays."""
    n = Counter(what for _tick, what in line.origins)
    return replace(line, on_kicks=n["kick"], approaches=n["approach"], mutes=n["mute"],
                   on_snares=None if line.on_snares is None else n["snare"],
                   pushes=None if line.pushes is None else n["push"])


def too_few_ticks(ppq: int) -> TooFewTicks:
    """The refusal of drums at ``ppq``, under `MIN_PPQ`, naming it."""
    return TooFewTicks(f"a PPQ of {ppq}: the rules need {MIN_PPQ} ticks a quarter note or more, a tick to a 32nd")


def _checked(spans: list[Span], *, seed: int, ppq: int, register: tuple[int, int], approach: float | None,
             push: bool, root_only: bool, mute: int | None,
             snare_hits: list[tuple[int, int]] | None) -> tuple[list[Span], float]:
    """``spans`` by start and the approach rate, after `bass_line`'s refusals in its order."""
    if not spans:
        raise ValueError("a bassline needs chords: no chords given")
    spans = sorted(spans, key=lambda s: s.start)
    empty = next((s for s in spans if s.end <= s.start), None)
    if empty:
        raise ValueError(f"a chord at tick {empty.start} has no length: each ends after it starts")
    overlap = next(((a, b) for a, b in pairwise(spans) if b.start < a.end), None)
    if overlap:
        raise ValueError(f"chords at ticks {overlap[0].start} and {overlap[1].start} overlap: each ends by the next one's "
                         "start")
    if seed < 0:
        raise ValueError(f"seed {seed}: a seed is 0 or more")
    if ppq < MIN_PPQ:
        raise too_few_ticks(ppq)
    refuse_narrow(register)
    rests = spans[0].start != 0 or any(before.end != s.start for before, s in pairwise(spans))
    apart = push or root_only or rests
    if approach is None:
        approach = 0 if apart else APPROACH_RATE
    if not 0 <= approach <= 1:
        raise ValueError(f"an approach rate of {approach:g}: 0 to 1")
    if approach and apart:
        raise ValueError(NO_APPROACH)
    if mute is not None and snare_hits is not None:
        raise ValueError("mute and snare_hits do not go together")
    close = next(((a, b) for a, b in pairwise(spans) if b.start - a.start <= ppq // 8), None)
    if close:
        raise CloseChords(close[0].start, close[1].start)
    return spans, approach


def _chord_at(spans: list[Span], window: int, tick: int) -> Span | None:
    """The chord span ``tick`` plays in: its own, or the one starting within a 32nd (``window``) after it."""
    return next((s for s in spans if s.start <= tick < s.end), None) or next(
        (s for s in spans if 0 < s.start - tick <= window), None)


def _runs(spans: list[Span]) -> tuple[dict[int, int], dict[int, int]]:
    """For each chord's start, the end and the start of the chords it is one of with no rest between."""
    ends: dict[int, int] = {}
    begins: dict[int, int] = {}
    for s in reversed(spans):
        ends[s.start] = ends.get(s.end, s.end)
    for before, s in zip([None, *spans[:-1]], spans, strict=True):
        begins[s.start] = begins[before.start] if before and before.end == s.start else s.start
    return ends, begins


def _onsets(kicks: list[tuple[int, int]], snare_hits: list[tuple[int, int]] | None, *, spans: list[Span],
            window: int) -> dict[int, tuple[int, str | None]]:
    """Each stroke that plays in a chord, kicks first and each in time, unless one kept already is within a 32nd of
    it: its velocity and the voice it came from."""
    onsets: dict[int, tuple[int, str | None]] = {}
    for source, strokes in (("kick", kicks), ("snare", snare_hits or ())):
        for tick, velocity in sorted(strokes):
            if _chord_at(spans, window, tick) is not None and not any(abs(tick - t) <= window for t in onsets):
                onsets[tick] = (velocity, source)
    return onsets


def _on_changes(strokes: dict[int, tuple[int, str | None]], spans: list[Span], *, changes: list[Span],
                window: int) -> tuple[dict[int, tuple[int, str | None]], set[int]]:
    """The onsets with a note on each change, a stroke within a 32nd of it moved there, and a stroke near a chord
    after a rest moved to its start; and the first note of each of those chords, which plays its bass note."""
    onsets = dict(strokes)
    after_rest = {s.start for before, s in pairwise(spans) if before.end != s.start} | ({spans[0].start} - {0})
    starts, changed = set(), {s.start for s in changes}
    for i, s in enumerate(spans):
        if s.start not in changed and s.start not in after_rest:
            continue
        # a stroke in the rest after this chord is the next chord's
        near = [onsets.pop(t) for t in [t for t in onsets if abs(t - s.start) <= window and t < s.end]]
        if near or s.start not in after_rest:
            onsets[s.start] = near[0] if near else (CHANGE_VELOCITY, None)
        held = s.end
        for b in spans[i + 1:]:
            if b.start != held or b.chord.lowest != s.chord.lowest:
                break
            held = b.end
        starts.add(s.start if s.start in onsets else min((t for t in onsets if s.start <= t < held), default=s.start))
    return onsets, starts


def _pitch_classes(onsets: dict[int, tuple[int, str | None]], starts: set[int], *, spans: list[Span], window: int,
                   rng: random.Random, root_only: bool) -> list[tuple[int, int, int]]:
    """Each onset's ``(tick, pitch class, velocity)``: the bass note on ``starts`` and with ``root_only``, else a
    chord tone drawn by rate."""
    planned: list[tuple[int, int, int]] = []
    for tick in sorted(onsets):
        chord = cast(Span, _chord_at(spans, window, tick)).chord   # every onset is inside a chord
        pc = chord.lowest if tick in starts or root_only else degree(chord, rng)
        planned.append((tick, pc, onsets[tick][0]))
    return planned


def _pushed(planned: list[tuple[int, int, int]], changes: list[Span], *, onsets: dict[int, tuple[int, str | None]],
            starts: set[int], begins: dict[int, int], spans: list[Span],
            ppq: int) -> tuple[list[tuple[int, int, int]], list[int]]:
    """``planned`` with each note in the eighth before a change, or a 32nd ahead of it, on the new bass note, and a
    change's own note dropped where one was pushed onto it; and the ticks of those that changed pitch class."""
    window = ppq // 8
    moved: set[int] = set()
    pushed: list[int] = []
    for s in changes[1:]:
        hit = [i for i, (tick, _pc, _v) in enumerate(planned)
               if s.start - ppq // 2 - window <= tick < s.start and tick not in starts and tick not in moved
               and begins[cast(Span, _chord_at(spans, window, tick)).start] == begins[s.start]]
        pushed += [planned[i][0] for i in hit if planned[i][1] != s.chord.lowest]
        planned = [(tick, s.chord.lowest, v) if i in hit else (tick, pc, v) for i, (tick, pc, v) in enumerate(planned)]
        moved.update(planned[i][0] for i in hit)
        if hit and s.start in onsets and onsets[s.start][1] is None:
            planned = [p for p in planned if p[0] != s.start]
    return planned, pushed


def _leads(planned: list[tuple[int, int, int]], changes: list[Span], *, rng: random.Random, approach: float,
           ppq: int) -> dict[int, tuple[int, int, int]]:
    """For each change drawn at rate ``approach`` with no note starting in the two sixteenths before it: the approach
    note's tick, its interval drawn from ``APPROACHES`` and its velocity, by the change's tick."""
    leads: dict[int, tuple[int, int, int]] = {}
    for s in changes[1:]:
        lead = ppq // 4 * rng.choice((1, 2))
        if rng.random() >= approach or any(s.start - 2 * (ppq // 4) <= t < s.start for t, _pc, _v in planned):
            continue
        step = rng.choices(list(APPROACHES), weights=list(APPROACHES.values()))[0]
        prior = max((t, v) for t, _pc, v in planned if t < s.start)[1]
        leads[s.start] = (s.start - lead, step, round(prior * APPROACH_SHARE))
    return leads


def _octaves(planned: list[tuple[int, int, int]], leads: dict[int, tuple[int, int, int]], *,
             register: tuple[int, int], window: int) -> tuple[list[tuple[int, int, int]], list[int]]:
    """``(tick, pitch, velocity)`` in time, each note in the octave nearest the one before, with the approach notes
    that fit; and the ticks of those."""
    placed: list[tuple[int, int, int]] = []
    led: list[int] = []
    previous = None
    for tick, pc, velocity in sorted(planned):
        pitch = nearest(pc, previous, register)
        if tick in leads:
            at_tick, step, soft = leads[tick]
            lead_pitch = approach(pitch, step, cast(int, previous), register)   # the first chord's note comes first
            if lead_pitch is not None and at_tick - placed[-1][0] > window:
                placed.append((at_tick, lead_pitch, soft))
                led.append(at_tick)
        placed.append((tick, pitch, velocity))
        previous = pitch
    return placed, led


def _held(placed: list[tuple[int, int, int]], spans: list[Span], *, ends: dict[int, int], window: int,
          ppq: int) -> list[Note]:
    """Each note held to the next, a rest or the end of the last chord, two quarter notes at most."""
    notes = []
    for i, (tick, pitch, velocity) in enumerate(placed):
        following = placed[i + 1][0] if i + 1 < len(placed) else spans[-1].end
        length = min(following - tick, 2 * ppq, max(ends[cast(Span, _chord_at(spans, window, tick)).start] - tick, 1))
        notes.append(Note(tick, length, CHANNEL, pitch, min(max(velocity, 1), 127)))
    return notes


def _mutes(snares: list[int], spans: list[Span], *, notes: list[Note], window: int) -> list[int]:
    """The snares inside the chords with no note of the line starting within a 32nd."""
    return [t for t in sorted(set(snares)) if any(s.start <= t < s.end for s in spans)
            and not any(abs(t - n.tick) <= window for n in notes)]


def _mute_notes(mutes: list[int], mute: int, *, spans: list[Span], ends: dict[int, int], window: int) -> list[Note]:
    next_mute = dict(pairwise(mutes))
    return [Note(t, min(MUTE_LENGTH, ends[cast(Span, _chord_at(spans, window, t)).start] - t,
                        next_mute.get(t, t + MUTE_LENGTH) - t), CHANNEL, mute, CHANGE_VELOCITY) for t in mutes]
