"""Riffs given as notes on sixteenths, pools of beats, and what a `kick_phrase` over them strikes."""

from dataclasses import replace

from riff_cases import drum_bars, mask

from groovebin.events import Note
from groovebin.library.generate import Pool
from groovebin.library.riff_kick import kick_phrase, riff_strums
from groovebin.maps import drum_map
from groovebin.timing import MeterMap

PPQ, STEP, BAR = 960, 240, 3840
FOUR = MeterMap(PPQ, ((0, 4, 4),))
BACK = (4, 12)                          # a snare on beats 2 and 4


def riff(*bars):
    """Strums of ``bars``, each its notes as (step, pitch, velocity)."""
    return riff_strums([Note(k * BAR + step * STEP, 200, 1, pitch, velocity)
                        for k, bar in enumerate(bars) for step, pitch, velocity in bar], FOUR)


def flat(*bars):
    """A riff of one pitch at one velocity, each bar its steps."""
    return riff(*([(step, 40, 90) for step in bar] for bar in bars))


def beats_of(sig=(4, 4), tempo=120.0, **patterns):
    """A pool of patterns, each a list of (kick steps, snare steps[, sidestick steps]) bars, tagged ``tempo``."""
    steps = 16 * sig[0] // sig[1]
    return Pool(sig, {key: drum_bars(key, bars, steps, tempo=tempo) for key, bars in patterns.items()}, (), 0)


def joined(*pools):
    return Pool((4, 4), {key: bars for p in pools for key, bars in p.patterns.items()}, (), 0)


def struck_at(pool, key, velocities, word="kick"):
    """``pool`` with pattern ``key``'s ``word`` strokes at ``velocities``, in order of time."""
    left = list(velocities)

    def loud(n):
        return replace(n, velocity=left.pop(0)) if term(n.pitch, pool.patterns[key][0].map) == word else n

    bars = tuple(replace(bar, notes=tuple(loud(n) for n in bar.notes)) for bar in pool.patterns[key])
    assert not left
    return Pool(pool.sig, {**pool.patterns, key: bars}, pool.fills, pool.left_out)


def term(pitch, map_name="gm"):
    return (drum_map(map_name).term(pitch) or "").split()[0]


def lane(ph, word):
    """The steps ``word`` strikes in each bar of the phrase, a stroke on the sixteenth nearest it."""
    bars = [set() for _ in ph.picks]
    for n in ph.notes:
        bar, step = divmod((n.tick + STEP // 2) // STEP, 16)
        if term(n.pitch, ph.map) == word and bar < len(bars):
            bars[bar].add(step)
    return bars


def made(pool, strums, bars=None, seed=1, **options):
    return kick_phrase(pool, strums, bars=bars or len(strums), seed=seed, **options)


def kicks(pool, strums, bars=None, **options):
    return lane(made(pool, strums, bars, **options)[0], "kick")


__all__ = ["BACK", "BAR", "FOUR", "PPQ", "STEP", "beats_of", "flat", "joined", "kicks", "lane", "made", "mask", "riff",
           "struck_at", "term"]
