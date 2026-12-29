"""Generated drum parts with tom fills, charts and options, for `library.bass_toms`' property tests."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from groovebin.events import Note
from groovebin.timing import MeterMap, TempoMap

KICK, SNARE, TOMS = 36, 38, (71, 69, 67, 65)
HANDS, PEDAL = (49, 54, 60, 77), 48                    # a hi-hat closed and open, a ride and a crash
BELL = 61                                               # the ride's
NAMES = ("E5", "Em", "G", "C", "D5", "A5", "C/E", "Am", "B5")


@dataclass
class Case:
    number: int
    meters: MeterMap
    tempos: TempoMap
    drums: list[Note]
    bars: int
    text: str
    which: int | str
    snares: bool
    options: dict = field(default_factory=dict)
    register: tuple[int, int] = (28, 50)
    top: int = 55


def case(number: int) -> Case:
    rng = random.Random(number)
    ppq, (num, den) = rng.choice((960, 960, 480, 100, 24)), rng.choice(((4, 4), (4, 4), (3, 4), (6, 8), (7, 8)))
    bar, early, bars = ppq * 4 * num // den, ppq // 8, rng.randint(2, 6)
    grid = ppq // rng.choice((2, 2, 3, 4))
    drums = [Note((bars - 1) * bar, 1, 10, rng.choice((PEDAL, *HANDS)), 80)]
    for b in range(bars):
        opens = rng.choice((0, 0, bar // 2, bar // 4 * 3, bar))          # where the bar's toms start; at its end, none
        for t in range(0, bar, grid):
            at = max(b * bar + t + rng.choice((0, 0, 0, 0, early, -early, -early - 1, 1, -1, rng.randint(-early, early))), 0)
            if t < opens and rng.random() < 0.6:
                drums.append(Note(at, 1, 10, rng.choice(HANDS), 90))
            if t >= opens and rng.random() < 0.8:
                drums.append(Note(at, 1, 10, rng.choice(TOMS), rng.randint(60, 127)))
                if rng.random() < 0.15:
                    drums.append(Note(at + rng.randint(0, ppq // 16), 1, 10, rng.choice(TOMS), rng.randint(60, 127)))
            if rng.random() < 0.3:
                drums.append(Note(at, 1, 10, rng.choice((KICK, KICK, SNARE, PEDAL)), rng.randint(60, 127)))
        if rng.random() < 0.25:
            drums.append(Note(max(b * bar + rng.randrange(0, bar, ppq // 2) + rng.choice((0, 0, early, -early, -early - 1)), 0), 1, 10, BELL, 118))
    names = NAMES if rng.random() < 0.7 else (*NAMES, "-")
    text = "| " + " | ".join(" ".join(rng.choice(names) for _ in range(rng.choice((1, 1, 2, 4)))) for _ in range(rng.randint(1, bars))) + " |"
    slow, fast = (round(60_000_000 / rng.uniform(90, 230)) for _ in range(2))
    tempos = TempoMap(rng.choice(((), ((0, slow),), ((0, slow), (bar + bar // 2, fast)))))
    snares, low = rng.random() < 0.4, rng.choice((28, 28, 33, 38))
    options = {"push": rng.random() < 0.2, "mute": not snares and rng.random() < 0.3, "root_only": rng.random() < 0.3}
    if "-" not in text and not options["push"] and not options["root_only"]:
        options["approach"] = rng.choice((0, 0.6, 1))
    up = 12 if options["mute"] else 0           # over the keyswitches of the map the mutes are from
    return Case(number, MeterMap(ppq, ((0, num, den),)), tempos, sorted(drums, key=lambda n: (n.tick, n.pitch)), bars, text,
                rng.choice((1, 1, 1, 2, 3, "large")), snares, options, (low + up, low + up + 22), rng.choice((55, 55, low + 14, 60)) + up)
