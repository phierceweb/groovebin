"""transforms.steps.apply_steps with ``start``: a part whose tick 0 sits at ``start`` on the song's timeline, its key
points and chords on that timeline, gets the notes the same part gets when it is placed there, moved back by
``start``. Starts include one a sixteenth past a bar line, where a grid read from the part's own tick 0 would be off;
a lead of 2,400 ticks puts the first note after the key change, so the key change-key reads depends on ``start``."""

import random
from dataclasses import replace

import pytest

from groovebin.events import Note
from groovebin.harmony import Scale, chart
from groovebin.song import Part
from groovebin.timing import MeterMap
from groovebin.transforms import apply_steps, laid, parse_steps

PPQ, BAR = 960, 3840
METERS = {"4/4": MeterMap(PPQ, ()), "4/4 then 6/8": MeterMap(PPQ, ((0, 4, 4), (2 * BAR, 6, 8)))}
STARTS = (BAR, BAR + 240, BAR + 1920)
KINDS = {
    "add position and pitch": [("op", "add:position=1/16"), ("op", "add:pitch=2")],
    "quantize": [("op", "quantize:position=1/8")],
    "swing": [("preset", "swing=62%")],
    "scale-quantize": [("preset", "scale-quantize")],
    "diatonic": [("preset", "diatonic=1")],
    "change-key": [("preset", "change-key=D major")],
    "follow": [("preset", "follow=| C | G | Am | F |")],
}


def placed(rng: random.Random, start: int) -> Part:
    lead = rng.choice((480, 2400))
    return Part(PPQ, [Note(start + lead + rng.randrange(0, 3 * BAR), rng.randrange(60, 1200), 1, rng.randrange(40, 65),
                           rng.randrange(30, 111)) for _ in range(rng.randrange(6, 13))])


def moved(part: Part, by: int) -> Part:
    return replace(part, notes=tuple(replace(n, tick=n.tick + by) for n in part.notes))


def fields(part: Part):
    return [(n.tick, n.length, n.channel, n.pitch, n.velocity) for n in part.notes]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("meter", METERS)
@pytest.mark.parametrize("start", STARTS)
def test_a_part_placed_at_start_gets_the_notes_it_gets_on_the_songs_timeline(kind, meter, start):
    meters, given = METERS[meter], parse_steps(KINDS[kind], ppq=PPQ)
    keys = [(0, Scale(9, "minor")), (start + 2000, Scale(0, "major"))]
    for seed in range(50):
        song_part = placed(random.Random(seed), start)
        chords = laid(chart("| Am | F | Dm | E |"), meters, start + 5 * BAR)
        on_song = apply_steps(song_part, given, meters=meters, seed=seed, keys=keys, chords=chords)
        in_region = apply_steps(moved(song_part, -start), given, meters=meters, seed=seed, keys=keys, chords=chords,
                                start=start)
        assert fields(moved(in_region.part, start)) == fields(on_song.part), seed
        assert (in_region.anticipated, in_region.ringing, in_region.doubled, in_region.folded) == (
            on_song.anticipated, on_song.ringing, on_song.doubled, on_song.folded), seed
