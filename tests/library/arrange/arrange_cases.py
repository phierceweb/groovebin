"""Generated beats, sections and an index of fills and lively takes, for `library.arrange`'s property tests. What a bar
is, a groove or one that ends in a fill and from which beat, is known from how it was made."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from arrange_fixture import library, smf

from groovebin.events import Note
from groovebin.library.arrange.source import Beat
from groovebin.timing import TempoMap

SIGS = ((4, 4), (4, 4), (4, 4), (3, 4), (6, 8), (12, 8), (2, 4), (5, 4), (7, 8))
NOTES = {
    "addictive-drums-2": {"kick": (36,), "snare": (38,), "closed": (49, 50), "open": (54, 55, 56, 57), "pedal": (48,), "ride": (60, 84),
                          "cymbal": (77, 79, 81), "tom": (71, 69, 67, 65)},
    "gm": {"kick": (36, 35), "snare": (38, 40), "closed": (42,), "open": (46,), "pedal": (44,), "ride": (51, 59, 53),
           "cymbal": (49, 57, 52, 55), "tom": (50, 48, 47, 45)}}
BELL = {"addictive-drums-2": 61, "gm": 53}
SETTINGS = {
    "hands": ("closed", "slight", "open", "ride", "played"), "opens": ("0", "1", "2", "3", "9"),
    "crashes": ("0", "0.125", "0.25", "0.5", "0.75", "1", "1.5", "4", "played"), "crash-velocity": ("1", "90", "127"),
    "fills": ("none", "played", "4:small", "2:large", "1:small", "3:small,2:large", "2:small,4:large", "4:small,8:large")}


@dataclass
class Made:
    """``own`` gives each bar of the beat (0-based) that ends in a fill the beat (0-based) its fill starts on."""
    number: int
    beat: Beat
    text: str
    own: dict[int, int]
    seed: int
    volumes: str | None
    categories: tuple[str, ...]
    names: dict[str, tuple[int, ...]]
    straight: bool = field(default=False)


def _bar(rng: random.Random, names: dict[str, tuple[int, ...]], count: int, beat: int, own: int | None, level: dict[str, int],
         swing: int, hands: list[int], every: int) -> list[Note]:
    """One bar from tick 0: a groove whose hands play to its last beat, or one whose fill starts on beat ``own``."""
    notes = []

    def add(tick: int, pitch: int, velocity: int, late: int = 20) -> None:
        notes.append(Note(tick + rng.randint(-late, late), rng.choice((40, 120, 700)), 10, pitch, min(max(velocity, 1), 127)))

    def loud(name: str) -> int:
        return level[name] if rng.random() < 0.8 else level[name] - rng.randint(1, swing)

    stop = count if own is None else own
    for tick in range(0, stop * beat, every):
        if tick % beat == 0 or rng.random() < 0.9:
            add(tick, rng.choice(hands), loud("hands") if rng.random() < 0.85 else rng.randint(20, 63))
    for name, chance in (("kick", 0.3), ("snare", 0.15), ("pedal", 0.05), ("cymbal", 0.05)):
        for tick in range(0, stop * beat, 240):
            if rng.random() < chance + (0.5 if tick % beat == 0 and name in ("kick", "snare") else 0):
                add(tick, rng.choice(names[name]), loud("hands" if name in ("pedal", "cymbal") else name))
    if rng.random() < 0.3:
        add(rng.randrange(0, stop * beat, 240) if stop else 0, names["snare"][0], rng.randint(20, 60))
    if own is None and rng.random() < 0.2:
        add(rng.randrange(0, count * beat, 240), rng.choice(names["tom"]), loud("snare"))
    if own is not None:
        for i, tick in enumerate(range(own * beat, count * beat, (count - own) * beat // 6 // 40 * 40)):
            add(tick, names["tom"][min(i // 2, 3)] if rng.random() < 0.8 else names["snare"][0], rng.randint(80, 127), 5)
        if rng.random() < 0.3:
            add(own * beat, names["pedal"][0], 80, 5)
        if own + 1 < count and rng.random() < 0.3:                            # a beat free of hands before it: in the fill
            add(rng.randrange(own + 1, count) * beat, BELL["gm" if names is NOTES["gm"] else "addictive-drums-2"], 110)
    return notes


def case(number: int) -> Made:
    rng = random.Random(number)
    kit = "addictive-drums-2" if rng.random() < 0.7 else "gm"
    names, sig = NOTES[kit], rng.choice(SIGS)
    beat = 3840 // sig[1] * (3 if sig[1] == 8 and sig[0] % 3 == 0 and sig[0] > 3 else 1)
    size = 3840 * sig[0] // sig[1]
    count = size // beat
    bars = rng.choice((1, 2, 3, 4, 5, 8, 12, 16))
    level = {"kick": rng.randint(80, 127), "snare": rng.randint(80, 127), "hands": rng.randint(70, 127)}
    swing = rng.choice((1, 10, 50))
    hands = rng.choice([[names["closed"][0]], list(names["closed"]), list(names["open"]), list(names["ride"]),
                        [*names["closed"], *names["open"]], [names["closed"][0], names["ride"][0]]])
    every = rng.choice([t for t in (beat, beat // 2, 240) if beat % t == 0])
    own, notes = {}, []
    other = random.Random(f"time {number}")                                   # draws of its own: the others stay
    time, foot = other.choices(("hands", "cymbals", "pedal", "none"), (76, 8, 8, 8))[0], other.random() < 0.3
    driven = other.random() < 0.08                                            # a kick and one hand stroke on every beat, for a crash to take
    if driven:
        every, foot = beat, True
    if time in ("cymbals", "pedal"):
        hands = [names["cymbal"][1] if time == "cymbals" else names["pedal"][0]]
    for b in range(bars):
        if rng.random() < 0.25:
            own[b] = rng.randrange(count)
        if foot:                                                              # the foot on every beat, a fill's too
            notes += [Note(b * size + t, 60, 10, names["pedal"][0], 75) for t in range(0, size, beat)]
        if driven:
            notes += [Note(b * size + t, 60, 10, names["kick"][0], 100) for t in range(0, own.get(b, count) * beat, beat)]
        notes += [Note(b * size + n.tick, n.length, n.channel, n.pitch, n.velocity)
                  for n in _bar(rng, names, count, beat, own.get(b), level, swing, hands, every)]
        if b and rng.random() < 0.15:                                         # a downbeat kick and cymbal a 32nd ahead or nearer
            ahead = rng.choice((30, 90, 120))
            notes += [Note(b * size - ahead, 60, 10, p, 110) for p in (names["kick"][0], names["cymbal"][0])[:1 if own.get(b) == 0 else 2]]
    if rng.random() < 0.1:
        ahead = 0 if own.get(0) == 0 or bars - 1 in own else 60
        notes.append(Note(bars * size - rng.choice((0, ahead)), 60, 10, names["cymbal"][0], 120))       # the hit it ends on
    notes = sorted((n if n.tick >= 0 else Note(0, n.length, n.channel, n.pitch, n.velocity) for n in notes), key=lambda n: (n.tick, n.pitch))
    if time != "hands":
        gone = {p for name in ("closed", "open", "ride") for p in names[name]} | {BELL[kit]} | set(names["cymbal"] if time != "cymbals" else ())
        gone |= set(names["pedal"] if time == "none" else ())
        some = other.choice((1, 2, bars + 1))                                 # the pedal in every bar, in every other, or in the first
        notes = [n for n in notes if n.pitch not in gone and not (n.pitch in names["pedal"] and (n.tick + 120) // size % some)]
    bpm = rng.choice((62, 78, 90, 111, 120, 133, 150, 181, 200, 230))
    points = () if rng.random() < 0.05 else ((0, round(60_000_000 / bpm)),)
    texts = []
    for _ in range(rng.randint(1, 3)):
        name = rng.choice(("verse", "pre-chorus", "chorus", "intro", "bridge", "outro"))
        given = {key: rng.choice(values) for key, values in SETTINGS.items() if rng.random() < 0.35}
        if driven and not texts:
            given |= {"hands": other.choice(("slight", "open")), "crashes": "4"}
        if given.get("hands", {"verse": "closed", "pre-chorus": "slight"}.get(name)) not in ("closed", "slight"):
            given.pop("opens", None)
        if given.get("crashes") in ("0", "played") or name in ("intro", "bridge", "outro") and "crashes" not in given:
            given.pop("crash-velocity", None)
        texts.append(" ".join([name, str(rng.choice((1, 2, 3, 4, 5, 8))), *(f"{k}={v}" for k, v in given.items())]))
    known = {"id": "made", "category": rng.choice(("Metal", "Rock"))} if rng.random() < 0.5 else {}
    last = max((n.tick for n in notes), default=0)
    song = Beat("beat", kit, sig, max(bars, last // size + 1), tuple(notes), TempoMap(points), **known)
    total = sum(int(t.split()[1]) for t in texts)
    line = (song.bars - 1) * size
    hit = song.bars > 1 and line <= last < line + 120                         # a hit it ends on, which keeps no time
    heard = {n.pitch for n in notes if n.tick < line or not hit}
    if not heard & {BELL[kit], *(p for name in ("closed", "open", "ride", "cymbal") for p in names[name])}:
        own = {}                                                              # nothing that stops for a fill
    return Made(number, song, " | ".join(texts), own, rng.randrange(1000), rng.choice((None, None, "auto", "played")),
                rng.choice(((), (), ("rock",))), names, song.bars >= total)


def _recorded(rng: random.Random, names: dict[str, tuple[int, ...]], kind: str, size: int, start: int, beat: int) -> list[Note]:
    """A bar with a hat on each beat up to ``start``, then a fill of ``kind`` down the kit in sixteenths."""
    count, toms = (size - start) // 240, names["tom"]
    strokes = [Note(t, 100, 10, names["closed"][0], 90) for t in range(0, start, beat)]
    for i in range(count):
        tom = toms[min(i * 4 // count, 3)]
        drums = {"doubles": [names["snare"][0] if i // 2 % 2 == 0 else tom], "roll": [tom], "traded": [tom if i % 4 else names["snare"][0]] if i % 4 < 2 else names["kick"][:1],
                 "rest": [tom] if abs(i - 4) > 1 else names["kick"][:1] if i == 4 else []}[kind]
        strokes += [Note(start + i * 240, 100, 10, p, rng.randint(70, 127)) for p in drums]
    strokes += [Note(t, 100, 10, names["pedal"][0], 90) for t in range(start, size, beat)]
    return strokes


def index(folder: Path) -> Path:
    """Fills of each length and kind, and lively takes, in 4/4, 3/4, 6/8 and 12/8 at tempos the generated beats have, in Addictive Drums 2's notes."""
    names, files, rng = NOTES["addictive-drums-2"], {}, random.Random(5)
    for num, den in ((4, 4), (3, 4), (6, 8), (12, 8)):
        size = 3840 * num // den
        for bpm in (62, 78, 90, 111, 133, 150, 181, 200, 230):
            for k in range(3):
                strokes = [Note(t, 100, 10, names["tom"][min(i * 4 * 480 // size, 3)] if rng.random() < 0.85 else names["snare"][0],
                                rng.randint(70, 127)) for i, t in enumerate(range(0, size, 480))]
                files[f"{('Metal', 'Rock', 'Punk')[k]}/{num}-{den} {bpm}/Fill {k}.mid"] = smf(strokes, bpm=bpm, sig=(num, den), end=size)
            beat = 1440 if den == 8 else 960
            for beats in range(1, size // beat + 1):
                for kind in ("doubles", "traded", "rest", "roll"):
                    if kind != "rest" or beats > 1 and den == 4:
                        strokes = _recorded(rng, names, kind, size, size - beats * beat, beat)
                        files[f"{rng.choice(('Metal', 'Rock'))}/{num}-{den} {bpm}/Fill {kind} {beats}.mid"] = smf(strokes, bpm=bpm, sig=(num, den), end=size)
            if num == 4 or bpm > 120:
                groove = [Note(b * size + t, 100, 10, p, rng.randint(90, 126)) for b in range(4) for t in range(0, size, 480)
                          for p in ((names["kick"] if t % 1920 == 0 else names["snare"] if t % 960 == 0 else ()) + names["closed"][:1])]
                files[f"Metal/{num}-{den} {bpm}/Verse.mid"] = smf(groove, bpm=bpm, sig=(num, den), end=4 * size)
    return library(folder, files)
