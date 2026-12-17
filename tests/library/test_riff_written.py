"""A phrase picked to a riff from an indexed library whose bars play onto the next bar line: what `fit` counts
against the kicks and snares read back from the notes written."""

import random
from functools import partial

import pytest
from smf_bytes import csv_row, pattern_file, write_csv
from test_riff_properties import A_STROKE, said, truth, typed

from groovebin.library.generate import load_pool, phrase
from groovebin.library.groove import rhythm
from groovebin.library.index import build
from groovebin.library.riff import fit, parse_lane, pick_riff
from groovebin.timing import MeterMap

BAR, STEP = 3840, 240
KICK, SNARE, HAT, TOM, SIDESTICK = 0x24, 0x26, 0x31, 0x47, 42
EARLY = (1, 10, 40, 110)     # ticks ahead of a bar line: each rounds onto it, and still does moved by the phrase's timing


def some_bar(rng, onto):
    """Kicks, and snares or sidesticks, up to 110 ticks off a sixteenth, a hi-hat, and with ``onto`` either or both
    ahead of the next line."""
    notes = [(0, HAT, 70)]
    for pitch in (KICK, rng.choice((SNARE, SNARE, SIDESTICK))):
        for step in range(16):
            if rng.random() < 0.2:
                notes.append((max(step * STEP + rng.choice((0, 0, -110, -20, 20, 110)), 0), pitch, 90))
        if rng.random() < onto:
            notes.append((BAR - rng.choice(EARLY), pitch, 100))
    return notes


def bars_file(bars):
    return pattern_file(960, [(k * BAR + t, p, v, 60) for k, b in enumerate(bars) for t, p, v in b])


@pytest.fixture(scope="module")
def drums(tmp_path_factory):
    rng, folder = random.Random(14), tmp_path_factory.mktemp("riff-written")
    files = [(f"beat{i}", f"Verse {i:02d}", True, bars_file([some_bar(rng, 0.5) for _ in range(rng.randint(1, 3))])) for i in range(8)]
    files += [(f"fill{i}", f"Fills {i:02d}", False, bars_file([[(0, TOM, 90), *some_bar(rng, 0.6)]])) for i in range(5)]
    rows = [csv_row(f"g/{name}.mid", "Grooves", variant, "Rock", "4/4", "120", beat, "0.5", "0.7", data)
            for name, variant, beat, data in files]
    db = folder / "lib.sqlite"
    build(db, csv_path=write_csv(folder / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    return load_pool(db, sig=(4, 4), fills=True)


def test_the_pool_plays_onto_the_next_line_from_grooves_and_from_fills_and_holds_sidesticks(drums):
    assert {b.carried for b in drums.bars} == {0, 1, 2, 3} and {f.carried for f in drums.fills} > {0}
    assert sum(bool(b.sidestick) for b in drums.bars) >= 3 and any(f.sidestick for f in drums.fills)


def test_the_counts_are_those_of_the_kicks_and_snares_written_where_none_is_within_the_phrases_timing_of_halfway_between_two_sixteenths(drums):
    assert said(A_STROKE)
    seen = {"a kick in a rest": 0, "a snare in a rest": 0, "an entry not met": 0, "onto a line, in a rest": 0,
            "onto a line, on an entry": 0, "a fill": 0}
    for case in range(400):
        rng = random.Random(case)
        bars, options = rng.randint(1, 9), {"fills": case % 2 == 0, "crash": case % 4 == 0, "level": case % 8 == 0}
        lane = typed(rng, rng.randint(1, bars), 16)
        if "x" not in lane:
            continue
        riff = parse_lane(lane, (4, 4))
        ph = phrase(drums, bars=bars, seed=case, pick=partial(pick_riff, riff=riff, strike=case % 3 == 0), **options)
        counted, wanted = fit(drums, ph.picks, riff), truth(lane, bars, 16)
        written = rhythm(ph.notes, MeterMap(960, ((0, 4, 4),)), bars, ph.map)
        for k, (got, heard, (rests, entries, _)) in enumerate(zip(counted.bars, written, wanted, strict=True)):
            kick, snare = ({s for s in range(16) if lane_ >> s & 1} for lane_ in (heard.kick, heard.snare))
            assert tuple(got) == (len(kick & rests), len(snare & rests), len(entries - kick - snare)), (case, k)
            onto = ph.picks[k - 1].bar.carried if k else 0
            seen["onto a line, in a rest"] += bool(onto and 0 in rests)
            seen["onto a line, on an entry"] += bool(onto and 0 in entries)
        assert counted.misses == sum(len(({s for s in range(16) if (h.kick | h.snare) >> s & 1}) ^ w[2]) if w[2] else 0
                                     for h, w in zip(written, wanted, strict=True)), case
        seen["a kick in a rest"] += counted.kicks > 0
        seen["a snare in a rest"] += counted.snares > 0
        seen["an entry not met"] += counted.met < counted.entries
        seen["a fill"] += any(p.fill for p in ph.picks)
    assert min(seen.values()) >= 20, seen
