"""A kick written on a riff's notes in 4/4, around a snare on beats 2 and 4: the kicks the riff asks for, a real beat's
between them, over the hands of one pattern or of the bars a picker gives. A strum is the riff's notes in one eighth of a bar."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import NamedTuple

from ..events import Note
from ..maps import drum_map
from ..timing import MeterMap
from .beat import heard
from .generate import Bar, Phrase, Pick, Pool, phrase
from .groove import Bar as Lanes
from .groove import families
from .index import PPQ
from .pattern import meter_text
from .played import KICK, LOUD, SNARE
from .riff import beats_or_refuse, laid, riff_bars, sixteenth, tempo_tie

FOUR_FOUR = (4, 4)
STEPS, EIGHTHS = 16, 8
BACKBEAT = 1 << 4 | 1 << 12
BACK_EIGHTHS = 0b11 << 4 | 0b11 << 12     # the eighths that beats 2 and 4 start


class Strum(NamedTuple):
    """The sixteenth of its bar the first note is on, the lowest note's pitch class and the loudest's velocity."""
    step: int
    note: int
    velocity: int


@dataclass(frozen=True)
class RiffKick:
    """What `kick_phrase` wrote its kick from: the strums in the phrase's bars, the kicks they ask for, those filled in
    from the kick of ``beat``'s pattern (None where the pool has none to fill in from), the lanes each bar plays, how
    many of the pool's patterns are a beat at ``bpm``, and how many of the hands' cymbals are left out for want of a
    snare or a kick asked for. With none asked for or filled in the kick lanes are empty, and the kick is the picked
    bars' own."""
    strums: int
    asked: int
    filled: int
    beat: Bar | None
    lanes: tuple[Lanes, ...]
    beats: int
    patterns: int
    bpm: float | None
    cymbals_left_out: int


def riff_strums(notes: Iterable[Note], meters: MeterMap) -> tuple[tuple[Strum, ...], ...]:
    """The strums of each bar `riff_bars` reads ``notes`` as, which refuses what it refuses, and any meter but 4/4."""
    notes = list(notes)
    bars = riff_bars(notes, meters)
    if (sig := meters.meter_at(0)) != FOUR_FOUR:
        raise ValueError(f"a riff in {meter_text(sig)}: a kick is written on a riff in 4/4 alone, around a snare on beats "
                         "2 and 4")
    struck: list[dict[int, list[tuple[int, Note]]]] = [{} for _ in bars]
    for n in notes:
        bar, step = divmod(sixteenth(n.tick, meters.ppq), STEPS)
        if bar >= 0:
            struck[bar].setdefault(step // 2, []).append((step, n))
    return tuple(tuple(Strum(min(s for s, _ in there), min(n.pitch for _, n in there) % 12,
                             max(n.velocity for _, n in there)) for _, there in sorted(eighths.items()))
                 for eighths in struck)


def riff_kicks(riff: Sequence[Sequence[Strum]]) -> tuple[int, ...]:
    """The steps each bar of ``riff`` asks for a kick on, a bit a sixteenth: where a strum's note is not the last one's;
    where none is in the eighth before it; and where it is louder than the last and, with one in the eighth after it, as
    loud as that. None in the eighth beat 2 or beat 4 starts. The strum before the first is the last."""
    strums = [(k * EIGHTHS + s.step // 2, s) for k, bar in enumerate(riff) for s in bar]
    kicks, around = [0] * len(riff), len(riff) * EIGHTHS
    for i, (eighth, strum) in enumerate(strums):
        (last, before), (then, after) = strums[i - 1], strums[(i + 1) % len(strums)]
        first = (eighth - last) % around != 1
        louder = strum.velocity > before.velocity and (
            (then - eighth) % around != 1 or strum.velocity >= after.velocity)
        if (strum.note != before.note or first or louder) and not 1 << strum.step & BACK_EIGHTHS:
            kicks[eighth // EIGHTHS] |= 1 << strum.step
    return tuple(kicks)


def _figure(drums: Pool, places: Sequence[int], bpm: float | None) -> tuple[Bar, ...]:
    """The pattern of ``drums`` whose own kick is nearest ``places``, the strums' steps in each bar, of those with a
    snare or sidestick on beats 2 and 4 alone; empty with none."""
    def off(bars: tuple[Bar, ...]) -> int:
        own = laid([heard(b, STEPS)[0] for b in bars], len(places))
        return sum(((kick ^ here) & ~BACK_EIGHTHS).bit_count() + 2 * (kick & BACK_EIGHTHS).bit_count()
                   for kick, here in zip(own, places, strict=True))

    fit = {key: bars for key, bars in drums.patterns.items() if all(heard(b, STEPS)[1] == BACKBEAT for b in bars)}
    return min(fit.items(), key=lambda kb: (off(kb[1]), tempo_tie(kb[1][0], bpm), kb[0]), default=("", ()))[1]


def _kicks(figure: Sequence[Bar], bars: int) -> list[int]:
    """The kick steps ``figure`` plays in each of ``bars`` bars, one just ahead of a bar line on the next bar's first."""
    played = laid(figure, bars)
    return [heard(b, STEPS, last.carried if last else 0)[0] for last, b in zip((None, *played), played, strict=False)]


def _filled(asked: Sequence[int], places: Sequence[int], own: Sequence[int]) -> list[int]:
    """``asked`` with the kicks of ``own`` outside the eighths beats 2 and 4 start, less one in an eighth with no strum
    right after an eighth with a kick asked for."""
    def eighths(bars: Sequence[int]) -> set[int]:
        return {k * EIGHTHS + s // 2 for k, bar in enumerate(bars) for s in range(STEPS) if bar >> s & 1}

    kicked, strummed, around = eighths(asked), eighths(places), len(asked) * EIGHTHS
    kicks = list(asked)
    for k, bar in enumerate(own):
        for s in range(STEPS):
            eighth = k * EIGHTHS + s // 2
            if bar & ~BACK_EIGHTHS & 1 << s and (eighth in strummed or (eighth - 1) % around not in kicked):
                kicks[k] |= 1 << s
    return kicks


def _hands(drums: Pool, asked: Sequence[int], bpm: float | None, rng: random.Random) -> list[Pick]:
    """One pattern of ``drums`` from its first bar, in order: the one whose kick and snare are nearest ``asked`` and a
    snare on beats 2 and 4 over the phrase, then nearest ``bpm``, then the one ``rng`` favours."""
    options = [[(b, (b.onsets ^ (kicks | BACKBEAT << STEPS)).bit_count())
                for b, kicks in zip(laid(bars, len(asked)), asked, strict=True)] for bars in drums.patterns.values()]
    offs = [(sum(off for _, off in option), tempo_tie(option[0][0], bpm)) for option in options]
    nearest = rng.choice([option for option, off in zip(options, offs, strict=True) if off == min(offs)])
    return [Pick(b, False, off) for b, off in nearest]


def firmed(ph: Phrase) -> Phrase:
    """``ph`` with no kick softer than the middle one of its kicks at velocity `LOUD` or more, the higher of the two in
    the middle of an even count; with none that loud, as it is."""
    kicks = families(ph.map)[0]
    loud = sorted(n.velocity for n in ph.notes if n.pitch in kicks and n.velocity >= LOUD)
    if not loud:
        return ph
    floor = loud[len(loud) // 2]
    return replace(ph, notes=tuple(replace(n, velocity=max(n.velocity, floor)) if n.pitch in kicks else n
                                   for n in ph.notes))


def _lifted(ph: Phrase) -> Phrase:
    """``ph`` with the loudest snare on each sixteenth, where softer than `LOUD`, at the middle velocity of its snares at
    `LOUD` or more, the higher of the two in the middle of an even count; with none that loud, as it is."""
    snares = [(i, n) for i, n in enumerate(ph.notes) if n.pitch in families(ph.map)[1]]
    loud = sorted(n.velocity for _, n in snares if n.velocity >= LOUD)
    if not loud:
        return ph
    top: dict[int, tuple[int, Note]] = {}
    for i, n in snares:
        at = sixteenth(n.tick, PPQ)
        if at not in top or n.velocity > top[at][1].velocity:
            top[at] = i, n
    quiet = {i for i, n in top.values() if n.velocity < LOUD}
    return replace(ph, notes=tuple(replace(n, velocity=loud[len(loud) // 2]) if i in quiet else n
                                   for i, n in enumerate(ph.notes)))


def _accents(ph: Phrase, asked: Sequence[int]) -> Phrase:
    """``ph`` less the notes its map calls a cymbal (a crash, a china, a splash) on any sixteenth but beats 2 and 4 and
    those ``asked`` for in each bar; as it is where they are on at least twice as many sixteenths as it has bars."""
    cymbals, around = drum_map(ph.map).family("cymbal"), len(asked) * STEPS
    at = [sixteenth(n.tick, PPQ) % around if n.pitch in cymbals else None for n in ph.notes]
    if len(set(at) - {None}) >= 2 * len(asked):
        return ph
    return replace(ph, notes=tuple(n for n, s in zip(ph.notes, at, strict=True)
                                   if s is None or (asked[s // STEPS] | BACKBEAT) >> s % STEPS & 1))


def kick_phrase(pool: Pool, riff: Sequence[Sequence[Strum]], *, bars: int, seed: int, bpm: float | None = None,
                map_name: str | None = None, unmapped: str = "keep", level: bool = False,
                pick: Callable[..., list[Pick]] | None = None) -> tuple[Phrase, RiffKick]:
    """``bars`` bars with a kick written on ``riff`` (`riff_strums`), repeated or cut to them, and what it is written
    from. The kicks are those the riff asks for at its own length (`riff_kicks`) and, between them, those of the beat at
    ``bpm`` (`beat.beats`) whose kick is nearest the strums; the hands and the other drums are one beat's, or with
    ``pick`` those of the bars it picks, called as `phrase` calls one. The kick and a snare on beats 2 and 4 are played
    exactly (`phrase` with ``rhythm``), and soft kicks are raised (`firmed`). A crash, a china or a splash on neither
    that snare nor a kick the riff asks for is left out, unless the phrase has them on at least twice as many sixteenths
    as bars.
    With ``pick`` a quiet snare is brought up to the phrase's others, the loudest stroke of each beat 2 and 4 (`_lifted`).
    ``seed``, ``map_name``, ``unmapped`` and ``level`` are `phrase`'s; no fills are asked of ``pick``."""
    if pool.sig != FOUR_FOUR:
        raise ValueError(f"a kick is written on a riff in 4/4 alone: the pool is in {meter_text(pool.sig)}")
    places = [sum(1 << s.step for s in bar) for bar in laid(riff, bars)]
    asked = laid(riff_kicks(riff), bars)
    drums = beats_or_refuse(pool, bpm)
    figure = _figure(drums, places, bpm)
    kicks = _filled(asked, places, _kicks(figure, bars)) if figure else list(asked)
    lanes = tuple(Lanes(STEPS, kick, BACKBEAT, 0) for kick in kicks)

    def nearest(_pool: Pool, _bars: int, rng: random.Random, *, fills: bool = False) -> list[Pick]:
        return _hands(drums, asked, bpm, rng)

    ph = phrase(pool, bars=bars, seed=seed, map_name=map_name, unmapped=unmapped, level=level, pick=pick or nearest,
                rhythm=lanes, voices=(KICK, SNARE) if any(kicks) else (SNARE,))
    count, accented = sum(kick.bit_count() for kick in asked), _accents(ph, asked)
    found = RiffKick(sum(place.bit_count() for place in places), count, sum(kick.bit_count() for kick in kicks) - count,
                     figure[0] if figure else None, lanes, len(drums.patterns), len(pool.patterns), bpm,
                     len(ph.notes) - len(accented.notes))
    return firmed(accented if pick is None else _lifted(accented)), found
