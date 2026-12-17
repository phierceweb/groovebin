"""Small pools of drum bars, given as steps, and the picks a typed riff gets from them."""

import random

from groovebin.library.generate import Bar, Pool
from groovebin.library.riff import parse_lane, pick_riff

FOUR = (4, 4)


def mask(*steps):
    return sum(1 << s for s in steps)


def drum_bars(key, bars, steps=16):
    """A pattern of ``bars``, each its kick steps, its snare steps and, where given, its sidestick steps; step ``steps``
    is a stroke played onto the next bar's line."""
    def inside(lane):
        return mask(*(s for s in lane if s < steps))

    def bar(i, kick, snare, side=()):
        return Bar(key, key, i, len(bars), (), inside(kick) | inside(snare) << steps, 120.0, "gm",
                   (steps in kick) | (steps in (*snare, *side)) << 1, inside(side))
    return tuple(bar(i, *lanes) for i, lanes in enumerate(bars))


def pool(patterns, fills=(), sig=FOUR):
    steps = 16 * sig[0] // sig[1]
    return Pool(sig, {key: drum_bars(key, bars, steps) for key, bars in patterns.items()},
                tuple(drum_bars(f"fill {i}", [bar], steps)[0] for i, bar in enumerate(fills)), 0)


def picks(drums, lane, bars=None, seed=1, **options):
    riff = parse_lane(lane, drums.sig)
    return pick_riff(drums, bars or len(riff), random.Random(seed), riff=riff, **options)


def names(got):
    return [(p.bar.key, p.bar.index) for p in got]
