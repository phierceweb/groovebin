"""Small pools of drum bars, given as steps, and the picks a typed riff gets from them."""

import random

from groovebin.events import Note
from groovebin.library.generate import Bar, Pool, carried, families, onsets
from groovebin.library.groove import sidesticks
from groovebin.library.pattern import SIXTEENTH
from groovebin.library.riff import parse_lane, pick_riff
from groovebin.maps import drum_map

FOUR = (4, 4)
EARLY = 10     # ticks ahead of the next bar line, for a stroke on step ``steps``


def mask(*steps):
    return sum(1 << s for s in steps)


def drum_bars(key, bars, steps=16, *, tempo=120.0, hats=(0, 4, 8, 12), toms=(), map_name="gm"):
    """A pattern of ``bars``, each its kick steps, its snare steps and, where given, its sidestick steps, with a closed
    hi-hat on each of ``hats`` and a tom on each of ``toms``; step ``steps`` is a stroke played onto the next bar's
    line."""
    kit = drum_map(map_name)
    kick_snare, side = families(map_name), sidesticks(map_name)

    def at(step):
        return step * SIXTEENTH if step < steps else steps * SIXTEENTH - EARLY

    def bar(i, kick, snare, side_steps=()):
        notes = sorted((Note(at(s), SIXTEENTH // 2, 10, kit.find(term), 100)
                        for term, lane in (("kick", kick), ("snare", snare), ("sidestick", side_steps),
                                           ("hihat closed", hats), ("tom", toms))
                        for s in lane), key=lambda n: (n.tick, n.pitch))
        return Bar(key, key, i, len(bars), tuple(notes), onsets(notes, steps, kick_snare), tempo, map_name,
                   carried(notes, steps, (kick_snare[0], kick_snare[1] | side)), onsets(notes, steps, (side, frozenset())))
    return tuple(bar(i, *lanes) for i, lanes in enumerate(bars))


def pool(patterns, fills=(), sig=FOUR, **notes):
    steps = 16 * sig[0] // sig[1]
    return Pool(sig, {key: drum_bars(key, bars, steps, **notes) for key, bars in patterns.items()},
                tuple(drum_bars(f"fill {i}", [bar], steps, **notes)[0] for i, bar in enumerate(fills)), 0)


def picks(drums, lane, bars=None, seed=1, **options):
    riff = parse_lane(lane, drums.sig)
    return pick_riff(drums, bars or len(riff), random.Random(seed), riff=riff, **options)


def names(got):
    return [(p.bar.key, p.bar.index) for p in got]
