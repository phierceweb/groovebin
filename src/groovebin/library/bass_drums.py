"""A bassline over a drum part, as `groovebin bass` writes one: by rules (`bass_by_rules`), the strokes picked out
through the drum map and a chart's rests read, or from a bass library (`bass_from_library`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ..events import Event, Note
from ..harmony import Chord, Span, chart_spans
from ..maps import NoteMap, note_map
from ..timing import MeterMap
from .bass_picker import BassPick, lay, load_bass_bars, pick_bass
from .bass_rules import MIN_PPQ, NO_APPROACH, REGISTER, BassLine, CloseChords, bass_line, too_few_ticks
from .groove import VOICES, rhythm, voices

_MUTE = "keyswitch repeat loud mute"
Register = tuple[int | None, int | None]


def _keyswitches(bass_map: NoteMap) -> list[int]:
    return [n for n in range(128) if bass_map.is_keyswitch(n)]


def bass_register(register: Register, bass_map: NoteMap | None, *, top: int = REGISTER[1]) -> tuple[int, int]:
    """``register`` with each end that is None filled in: E1 for the low one and ``top`` for the high one, both moved up
    by octaves until E1 is above ``bass_map``'s keyswitches."""
    low, high = register
    highest, up = max(_keyswitches(bass_map) if bass_map else (), default=-1), 0
    while REGISTER[0] + up <= highest:
        up += 12
    return REGISTER[0] + up if low is None else low, top + up if high is None else high


def refuse_keyswitch_register(register: tuple[int, int], bass_map: NoteMap) -> None:
    """Refuse a register whose lowest note is at or below one of ``bass_map``'s keyswitches."""
    switches = _keyswitches(bass_map)
    if switches and register[0] <= max(switches):
        raise ValueError(f"a register from note {register[0]} reaches {bass_map.name}'s keyswitches "
                         f"({min(switches)}-{max(switches)}): start it above them")


def _first_bar_without_chord(spans: Sequence[Span], meters: MeterMap, bars: int) -> int | None:
    """The first of bars 1 to ``bars`` holding a tick no span covers, None where every tick is under a chord."""
    end, reached = meters.bar_line(bars + 1), 0
    for s in sorted(spans, key=lambda s: s.start):
        if s.start > reached:
            break
        reached = max(reached, s.end)
    return meters.bar_of(reached) if reached < end else None


def bass_by_rules(drums: Sequence[Note], *, drum_map: str, meters: MeterMap,
                  chart: Sequence[Sequence[Chord | None]] | None = None, spans: Sequence[Span] | None = None,
                  seed: int, approach: float | None = None, register: Register = (None, None),
                  bass_map: NoteMap | None = None, mute: bool = False, snares: bool = False, root_only: bool = False,
                  push: bool = False) -> BassLine:
    """`bass_line` over ``drums``, notes at ``meters``' PPQ: its kicks, and with ``snares`` its snares and sidesticks,
    as ``drum_map`` names them. The chords are a ``chart`` as `harmony.chart` reads it with rests, laid from bar 1 to
    the bar of the last drum note and repeated when shorter, or ``spans``. A rest anywhere in the chart, even past
    the drums, or a tick of the drums' bars that ``spans`` leave without a chord, writes no approach note:
    ``approach`` (0 to 1) is then 0 unless given, and a rate above 0 is refused. ``mute`` puts ``bass_map``'s
    loud-mute keyswitch on the snares the line leaves open. An end of ``register`` left None is `bass_register`'s: E1 to
    D3, or the first octave of it above ``bass_map``'s keyswitches. Refused, among others: a chart that leaves the drums with
    no chord, a register reaching ``bass_map``'s keyswitches, a PPQ under 8 (`TooFewTicks`), and a chart under which
    the line would have no note, keyswitches aside."""
    if (chart is None) == (spans is None):
        raise ValueError("a bassline by rules takes a chart or spans, not both" if chart is not None
                         else "a bassline by rules needs a chart or spans")
    if mute and (bass_map is None or bass_map.find(_MUTE) is None):
        raise ValueError("a mute needs a bass map with a mute keyswitch, such as ezbass")
    if not drums:
        raise ValueError("no drum notes to play a bassline over")
    bars = meters.bar_of(max(n.tick for n in drums))
    if chart is not None:
        try:
            spans = chart_spans(chart, meters, bars)
        except ValueError as e:
            if meters.ppq < MIN_PPQ:
                raise too_few_ticks(meters.ppq) from e
            raise
    ends = bass_register(register, bass_map)
    if bass_map is not None:
        refuse_keyswitch_register(ends, bass_map)
    table = voices(drum_map)
    kicks = [(n.tick, n.velocity) for n in drums if table.get(n.pitch) == VOICES.index("kick")]
    hits = [(n.tick, n.velocity) for n in drums if table.get(n.pitch) == VOICES.index("snare")]
    if chart is not None and not spans:
        raise ValueError(f"the chart holds only rests over the {bars} bar(s) of drums: a bassline needs a chord")
    if (any(c is None for cell in chart for c in cell) if chart is not None
            else spans and _first_bar_without_chord(spans, meters, bars) is not None):
        if approach is not None and approach > 0:
            raise ValueError(NO_APPROACH)
        approach = 0 if approach is None else approach
    if meters.ppq < MIN_PPQ:
        raise too_few_ticks(meters.ppq)
    try:
        line = bass_line(kicks, [t for t, _v in hits], list(spans or ()), meters.ppq, seed=seed, register=ends,
                         approach=approach, mute=bass_map.find(_MUTE) if mute and bass_map is not None else None,
                         snare_hits=hits if snares else None, root_only=root_only, push=push)
    except CloseChords as e:
        raise ValueError(f"a chord in bar {meters.bar_of(e.first)} starts a 32nd note or less before the next: chords "
                         "start more than a 32nd note apart") from e
    if len(line.notes) == line.mutes:
        raise ValueError(f"no {'kick or snare' if snares else 'kick'} falls inside a chord: the bassline would have "
                         "no notes")
    return line


@dataclass(frozen=True)
class FromLibrary:
    """A line from a bass library: its notes and channel events, the bar picked for each drum bar, and how many of
    the notes are keyswitches of the library's bass map."""
    notes: tuple[Note, ...]
    events: tuple[Event, ...]
    picks: tuple[BassPick, ...]
    keyswitches: int


def bass_from_library(drums: Sequence[Note], *, drum_map: str, meters: MeterMap, spans: Sequence[Span], db: Path,
                      seed: int, register: Register = (None, None), role: str | None = None,
                      tempo: str | None = None, bass_map: NoteMap | None = None) -> FromLibrary:
    """For each bar of ``drums`` the bass bar of the index at ``db`` whose onsets best meet its kicks
    (`pick_bass`), laid over ``spans`` in ``register`` (`lay`), an end of it left None being
    `bass_register`'s for the library's map. ``role`` and ``tempo`` narrow the bars as `search`
    does. Refused, among others: spans that leave a tick of the drums' bars without a chord, bars in a bass map other
    than ``bass_map`` (the refusal names it as the command's ``--map``), and a register reaching the library map's
    keyswitches."""
    if not drums:
        raise ValueError("no drum notes to play a bassline over")
    bars = meters.bar_of(max(n.tick for n in drums))
    if (bare := _first_bar_without_chord(spans, meters, bars)) is not None:
        raise ValueError(f"bar {bare} has a tick with no chord: a line from a bass library takes a chord over every "
                         "tick of the drums' bars")
    sigs = {meters.meter_at(meters.bar_line(b)) for b in range(1, bars + 1)}
    pool = [b for sig in sorted(sigs) for b in load_bass_bars(db, sig=sig, role=role, tempo=tempo)]
    maps = {b.map for b in pool}
    if bass_map is not None and maps != {bass_map.name}:
        raise ValueError(f"the library's bars follow {', '.join(sorted(maps))}, not --map {bass_map.name}")
    kit = note_map(pool[0].map)
    ends = bass_register(register, kit)
    refuse_keyswitch_register(ends, kit)
    picks = pick_bass(pool, rhythm(drums, meters, bars, drum_map), seed=seed)
    notes, events = lay(picks, list(spans), meters, meters.ppq, ends, pool[0].map)
    return FromLibrary(notes, events, tuple(picks), sum(kit.is_keyswitch(n.pitch) for n in notes))
