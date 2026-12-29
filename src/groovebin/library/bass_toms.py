"""Bass runs on a drum part's tom fills: a note on each tom and kick, down a scale onto the next bar's bass note, laid
over a finished bassline."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Literal

from ..events import Note
from ..harmony import Chord, Scale, Span, chart_spans, refuse_narrow
from ..maps import NoteMap
from ..timing import MeterMap, TempoMap
from .arrange._kit import kit
from .arrange._stretch import fill_start
from .bass_drums import Register, bass_register, refuse_keyswitch_register
from .bass_rules import CHANNEL, BassLine, counted
from .bass_tones import nearest
from .groove import beat_ticks

RUN_TOP = 55
SOFTER, QUIETEST, LOUDEST = 14, 88, 112
FLAM, CLOSEST = 0.030, 0.075        # seconds
MIN_TOMS = 2


@dataclass(frozen=True)
class TomFill:
    """A bar (from 1) that ends in toms, in the drums' ticks: ``start`` where its fill starts, ``first`` its first tom
    there and ``end`` the next bar line. ``large``: the fill is the whole bar."""
    bar: int
    start: int
    first: int
    end: int
    large: bool


@dataclass(frozen=True)
class TomRuns:
    """What `follow_toms` did: the scale, how many tom fills the drums hold, how many of them were asked for, the bar
    and the notes of each run, and each bar left as it was, with the whole milliseconds between its two closest strokes,
    or None for a rest in the chart."""
    key: Scale
    fills: int
    asked: int
    runs: tuple[tuple[int, int], ...]
    left: tuple[tuple[int, int | None], ...]


def chart_key(spans: Sequence[Span]) -> Scale:
    """The key of the first chord's root: minor, unless its major holds more of the chords' notes, each by its length."""
    chords = [(s.end - s.start, {*s.chord.tones, s.chord.lowest}) for s in spans]

    def held(scale: Scale) -> int:
        return sum(ticks * len(tones & scale.pitch_classes) for ticks, tones in chords)

    major, minor = (Scale(spans[0].chord.root, kind) for kind in ("major", "minor"))
    return major if held(major) > held(minor) else minor


def _apart(first: int, second: int, tempos: TempoMap, ppq: int) -> float:
    return round(tempos.seconds(second, ppq) - tempos.seconds(first, ppq), 9)


def _hits(strokes: Sequence[Note], tempos: TempoMap, ppq: int) -> list[tuple[int, int]]:
    """``strokes``, in order, as ``(tick, velocity)``: one under 30 ms after a hit shares it, at the louder's velocity."""
    hits: list[tuple[int, int]] = []
    for n in strokes:
        if hits and _apart(hits[-1][0], n.tick, tempos, ppq) < FLAM:
            hits[-1] = (hits[-1][0], max(hits[-1][1], n.velocity))
        else:
            hits.append((n.tick, n.velocity))
    return hits


def _closest(hits: Sequence[tuple[int, int]], tempos: TempoMap, ppq: int) -> float:
    return min(_apart(a[0], b[0], tempos, ppq) for a, b in pairwise(hits))


def _on_eighths(hits: Sequence[tuple[int, int]], line: int, ppq: int) -> list[tuple[int, int]]:
    """The hits within a 32nd of an eighth of the bar that starts at ``line``."""
    return [(tick, v) for tick, v in hits if abs((tick - line + ppq / 4) % (ppq / 2) - ppq / 4) <= ppq // 8]


def tom_fills(drums: Sequence[Note], *, drum_map: str, meters: MeterMap, tempos: TempoMap) -> list[TomFill]:
    """The bars of ``drums`` that end in a fill with two tom strokes or more, a flam one of them, where the next bar
    does not. A bar's fill starts on the first beat after its last hi-hat (not its pedal), ride or cymbal stroke. A
    stroke up to a 32nd ahead of a beat or a bar line counts on it."""
    k, ppq, early = kit(drum_map), meters.ppq, meters.ppq // 8
    bars: dict[int, list[Note]] = defaultdict(list)
    for n in sorted(drums, key=lambda n: n.tick):
        bars[meters.bar_of(n.tick + early)].append(n)
    found: dict[int, TomFill] = {}
    for bar in sorted(bars):
        line = meters.bar_line(bar)
        size, beat = meters.bar_ticks(line), beat_ticks(meters.meter_at(line), ppq)
        start = line + fill_start([replace(n, tick=n.tick - line) for n in bars[bar]], k, size, beat, early)
        toms = _hits([n for n in bars[bar] if n.pitch in k.toms and n.tick >= start - early], tempos, ppq)
        if len(toms) >= MIN_TOMS:
            found[bar] = TomFill(bar, start, toms[0][0], line + size, start == line)
    return [fill for bar, fill in found.items() if bar + 1 not in found]


def _spread(pitches: Sequence[int], count: int) -> list[int]:
    return [pitches[i * len(pitches) // count] for i in range(count)]


def _walk(start: int, end: int, count: int, scale: Sequence[int]) -> list[int]:
    """``count`` pitches from ``start`` by step toward ``end``, which comes next; repeated evenly where the steps
    between are fewer."""
    way = [p for p in scale if start < p < end] or [p for p in reversed(scale) if end < p < start]
    return [start, *way[len(way) - count + 1:]] if count <= len(way) + 1 else _spread([start, *way], count)


def _pitches(count: int, changes: Sequence[tuple[int, int]], goal: int, key: Scale,
             register: tuple[int, int]) -> tuple[list[int], int]:
    """A run's ``count`` pitches and the one it lands on: down ``key`` by step to ``goal``, or to its octave below where
    ``goal`` leaves too few steps under the register's top. ``changes`` gives the notes, each with its pitch class, that
    are a new chord's bass note: each in the octave nearest the next."""
    low, top = register
    scale = [p for p in range(low, top + 1) if p % 12 in key.pitch_classes]
    while True:
        marks = [(count, goal)]
        for i, pc in reversed(changes):
            marks.insert(0, (i, nearest(pc, marks[0][1], register)))
        lead, landing = marks[0]
        above = [p for p in scale if p > landing][:lead]
        if len(above) == lead or goal - 12 < low:
            break
        goal -= 12
    run = _spread(above[::-1] or [landing], lead)
    for (i, a), (j, b) in pairwise(marks):
        run += _walk(a, b, j - i, scale)
    return run, goal


def _chord(spans: Sequence[Span], tick: int) -> Chord | None:
    return next((s.chord for s in spans if s.start <= tick < s.end), None)


def _held_to(spans: Sequence[Span], tick: int) -> int:
    """Where the chords that follow one another from ``tick`` on end; ``tick`` where it is in a rest."""
    for s in spans:
        if s.start <= tick < s.end:
            tick = s.end
    return tick


def follow_toms(line: BassLine, drums: Sequence[Note], *, drum_map: str, meters: MeterMap, tempos: TempoMap,
                spans: Sequence[Span], chart: Sequence[Sequence[Chord | None]] | None = None,
                which: int | Literal["large"] = 1, key: Scale | None = None,
                register: Register = (None, None), snares: bool = False,
                bass_map: NoteMap | None = None) -> tuple[BassLine, TomRuns]:
    """``line``, a `bass_by_rules` line over ``drums`` and ``spans``, with a run on every ``which``-th of the drums'
    `tom_fills`, or on the ``large`` ones. From a fill's first tom to the bar's end the line's notes give way to one on
    each tom and kick, and with ``snares`` each snare, going down ``key`` by step inside ``register`` onto the bass note
    of the next bar's chord: the line's own note where it has one within a 32nd of the downbeat, else one added there.
    ``key`` is `chart_key`'s unless given. ``chart``, as given to `bass_by_rules`, names the chord after the last bar,
    where no note is added. Where two of a run's notes would be under 75 ms apart it has only those on an eighth of the
    bar. A fill where two still are, or with a rest in it or after it, is left as it was. An end of ``register`` left
    None is `bass_register`'s: E1 to G3, or the first octave of it above ``bass_map``'s keyswitches, which a register may
    not reach; give the map ``line`` was written with."""
    if which != "large" and which < 1:
        raise ValueError(f"every {which} fills: a whole number of 1 or more, or large")
    ends = bass_register(register, bass_map, top=RUN_TOP)
    if bass_map is not None:
        refuse_keyswitch_register(ends, bass_map)
    refuse_narrow(ends)
    spans = sorted(spans, key=lambda s: s.start)
    if key is None:
        key = chart_key(chart_spans(chart, MeterMap(960, ()), len(chart)) if chart else spans)
    k, ppq, early = kit(drum_map), meters.ppq, meters.ppq // 8
    fills = tom_fills(drums, drum_map=drum_map, meters=meters, tempos=tempos)
    asked = [f for f in fills if f.large] if which == "large" else fills[which - 1::which]
    last = meters.bar_of(max((n.tick for n in drums), default=0))
    after = chart[last % len(chart)][0] if chart else spans[-1].chord
    voices = k.kick | frozenset(k.toms) | (k.snare if snares else frozenset())
    played = sorted((n for n in drums if n.pitch in voices), key=lambda n: n.tick)
    runs: list[tuple[int, int]] = []
    left: list[tuple[int, int | None]] = []
    for f in asked:
        coming = after if f.bar >= last else _chord(spans, f.end)
        if coming is None or _held_to(spans, f.start) < f.end:
            left.append((f.bar, None))
            continue
        hits = _hits([n for n in played if f.first <= n.tick < f.end - early], tempos, ppq)
        hits = [(tick if _chord(spans, tick) else f.start, v) for tick, v in hits]      # ahead of the fill, in a rest
        closest = _closest(hits, tempos, ppq)
        if closest < CLOSEST and len(eighths := _on_eighths(hits, meters.bar_line(f.bar), ppq)) >= 2:
            hits, closest = eighths, _closest(eighths, tempos, ppq)
        if closest < CLOSEST:
            left.append((f.bar, int(closest * 1000)))
            continue
        line = _laid(line, f, hits, coming, spans=spans, key=key, register=ends, ppq=ppq, land=f.bar < last)
        runs.append((f.bar, len(hits)))
    return counted(line), TomRuns(key, len(fills), len(asked), tuple(runs), tuple(left))


def _changes(spans: Sequence[Span], hits: Sequence[tuple[int, int]], start: int, early: int) -> list[tuple[int, int]]:
    """The hits that are the first on or after a new bass note from ``start`` on, one up to a 32nd ahead of it included,
    each as its place in the run and that note's pitch class."""
    found: dict[int, int] = {}
    for previous, s in zip([None, *spans[:-1]], spans, strict=True):
        if start <= s.start and (previous is None or previous.chord.lowest != s.chord.lowest):
            first = next((i for i, (tick, _v) in enumerate(hits) if tick >= s.start - early), None)
            if first is not None:
                found[first] = s.chord.lowest
    return sorted(found.items())


def _laid(line: BassLine, fill: TomFill, hits: Sequence[tuple[int, int]], coming: Chord, *, spans: Sequence[Span],
          key: Scale, register: tuple[int, int], ppq: int, land: bool) -> BassLine:
    """``line`` with one run on ``hits``, landing on ``coming``'s bass note where ``land``."""
    early = ppq // 8
    start, stop = fill.first - early, fill.end - early
    muted = {t for t, what in line.origins if what == "mute"}
    notes = [n for n in line.notes if n.tick not in muted]
    before, rest = [n for n in notes if n.tick < start], [n for n in notes if n.tick >= stop]
    own = next((n for n in rest if land and n.tick <= fill.end + early), None)
    beside = own or (before[-1] if before else None)
    goal = nearest(coming.lowest, beside.pitch if beside else None, register)
    pitches, goal = _pitches(len(hits), _changes(spans, hits, start, early), goal, key, register)
    velocities = [min(max(v - SOFTER, QUIETEST), LOUDEST) for _tick, v in hits]
    until = min([fill.end, *(n.tick for n in rest)])
    if own is not None:
        rest[0], until = replace(own, pitch=goal), own.tick
    elif land:
        held = min([_held_to(spans, fill.end), fill.end + 2 * ppq, *(n.tick for n in rest)])
        rest.insert(0, Note(fill.end, held - fill.end, CHANNEL, goal, velocities[-1]))
    run = [Note(a, min(b - a, 2 * ppq), CHANNEL, p, v) for (a, b), p, v in
           zip(pairwise([*(tick for tick, _v in hits), until]), pitches, velocities, strict=True)]
    if before:
        ringing = before[-1]
        length = 2 * ppq if any(n.tick == ringing.end for n in notes if start <= n.tick < stop) else ringing.length
        before[-1] = replace(ringing, length=min(length, hits[0][0] - ringing.tick))
    struck = [n.tick for n in run] + ([rest[0].tick] if land else [])
    origins = tuple((t, what) for t, what in line.origins
                    if not (start <= t < stop or (what == "mute" and any(abs(t - tick) <= early for tick in struck))))
    mutes = {t for t, what in origins if what == "mute"}
    kept = [n for n in line.notes if n.tick in mutes]
    return replace(line, origins=origins,
                   notes=tuple(sorted([*before, *run, *rest, *kept], key=lambda n: (n.tick, n.pitch))))
