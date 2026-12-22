"""What a beat is at a tempo: a groove bar a drummer keeps time with, not too busy for the tempo it is played at, with
a kick, a snare on a beat after the first (in 2/4, an eighth) and no tom. Every drum note is asked of the bar's own
map."""

from __future__ import annotations

from functools import cache

from ..maps import drum_map
from .generate import Bar, Pool
from .groove import beat_ticks
from .index import PPQ
from .pattern import SIXTEENTH, bar_ticks

MAX_STROKES_A_SECOND = 13.1
MAX_TIMEKEEPING_A_SECOND = 5.4
MIN_TIMEKEEPING = 2
TWO_FOUR = (2, 4)


@cache
def timekeeping(map_name: str, *, pedal: bool = False) -> frozenset[int]:
    """The notes ``map_name`` calls a hi-hat, its pedal only with ``pedal``, a ride or a cymbal."""
    m = drum_map(map_name)
    hats = (n for n in m.family("hihat") if pedal or not (m.term(n) or "").startswith("hihat pedal"))
    return frozenset((*hats, *m.family("ride"), *m.family("cymbal")))


@cache
def toms(map_name: str) -> frozenset[int]:
    return frozenset(drum_map(map_name).family("tom"))


def bar_seconds(sig: tuple[int, int], bpm: float) -> float:
    """How long a bar of ``sig`` lasts at ``bpm`` quarter notes a minute."""
    return sig[0] * 4 / sig[1] * 60 / bpm


def heard(bar: Bar, steps: int, onto: int = 0) -> tuple[int, int]:
    """The kick steps and the snare steps heard in ``bar``, a bit a sixteenth: its own, its sidestick among the
    snare's, and on its first step what the bar before plays ``onto`` its line (`Bar.carried`)."""
    return bar.onsets & (1 << steps) - 1 | onto & 1, bar.onsets >> steps | bar.sidestick | onto >> 1


def _within(count: int, limit: float, sig: tuple[int, int], bpm: float | None, bar: Bar) -> bool:
    tempo = bar.tempo if bpm is None else bpm
    return tempo is None or count / bar_seconds(sig, tempo) <= limit


def fits_tempo(bar: Bar, sig: tuple[int, int], bpm: float | None) -> bool:
    """Whether ``bar`` plays at most `MAX_STROKES_A_SECOND` notes a second at ``bpm``, else at its own tempo; with
    neither it does."""
    return _within(len(bar.notes), MAX_STROKES_A_SECOND, sig, bpm, bar)


def is_beat(bar: Bar, sig: tuple[int, int], bpm: float | None, onto: int = 0) -> bool:
    """Whether ``bar`` is a beat at ``bpm``, else at its own tempo: it `fits_tempo`, plays at most
    `MAX_TIMEKEEPING_A_SECOND` and at least `MIN_TIMEKEEPING` hi-hat, ride and cymbal notes, and has a kick, a snare
    or sidestick on a beat after the first, and no tom. In 2/4 the snare or sidestick may be on any eighth after the
    first, and the hi-hat's pedal is a timekeeping note too. A note is a stroke wherever it falls in the bar."""
    steps, two_four = bar_ticks(sig) // SIXTEENTH, sig == TWO_FOUR
    kick, snare = heard(bar, steps, onto)
    every = 2 if two_four else round(beat_ticks(sig, PPQ) / SIXTEENTH)
    backbeat = sum(1 << s for s in range(every, steps, every))
    keeping = sum(n.pitch in timekeeping(bar.map, pedal=two_four) for n in bar.notes)
    return (fits_tempo(bar, sig, bpm) and _within(keeping, MAX_TIMEKEEPING_A_SECOND, sig, bpm, bar)
            and keeping >= MIN_TIMEKEEPING and bool(kick) and bool(snare & backbeat)
            and not any(n.pitch in toms(bar.map) for n in bar.notes))


def beats(pool: Pool, bpm: float | None) -> Pool:
    """``pool`` with the patterns whose every bar `is_beat` on its own strokes, nothing played onto its line counted,
    so it is one whatever comes before it; and the fills that `fits_tempo`."""
    kept = {key: bars for key, bars in pool.patterns.items() if all(is_beat(b, pool.sig, bpm) for b in bars)}
    return Pool(pool.sig, kept, tuple(f for f in pool.fills if fits_tempo(f, pool.sig, bpm)), pool.left_out)
