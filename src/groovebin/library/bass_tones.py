"""Which pitch a bass note takes: a chord tone drawn by about how often EZbass's own grooves play each degree, an approach
note at its interval from the new bass note, and the octave nearest the note before."""

from __future__ import annotations

import random

from ..harmony import Chord, refuse_narrow

DEGREES = {"root": 54.3, "fifth": 12.8, "third": 7.0, "seventh": 6.5}
APPROACHES = {-1: 13.1, 2: 11.4, 1: 11.3, -2: 8.0, 7: 15.0}


def degree(chord: Chord, rng: random.Random) -> int:
    """A pitch class of ``chord`` drawn at the `DEGREES` rates: its root, fifth, third or seventh, the root where the
    chord has none of the one drawn."""
    targets = {"root": chord.root, "fifth": chord.fifth, "third": chord.third, "seventh": chord.seventh}
    kind = rng.choices(list(DEGREES), weights=list(DEGREES.values()))[0]
    target = targets[kind]
    return chord.root if target is None else target


def approach(target: int, step: int, previous: int, register: tuple[int, int]) -> int | None:
    """``step`` from ``target``, the fifth (7) a fourth below or a fifth above it, on the side nearer ``previous``
    (on a tie, the lower of the sides inside ``register``); None where that is outside ``register``."""
    def outside(p: int) -> bool:
        return not register[0] <= p <= register[1]

    sides = (target - 5, target + 7) if step == 7 else (target + step,)
    pitch = min(sides, key=lambda p: (abs(p - previous), outside(p), p))
    return None if outside(pitch) else pitch


def nearest(pc: int, previous: int | None, register: tuple[int, int]) -> int:
    """The pitch of ``pc`` inside ``register`` nearest the note before it — the first a third of the way up. A
    register of fewer than 12 notes, or upside down, is refused (`refuse_narrow`)."""
    refuse_narrow(register)
    aim = register[0] + (register[1] - register[0]) // 3 if previous is None else previous
    return min((p for p in range(register[0], register[1] + 1) if p % 12 == pc), key=lambda p: (abs(p - aim), p))
