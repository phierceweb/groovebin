"""The paradiddles an arrangement writes: which drum each stroke is on, how loud, and how even."""

from __future__ import annotations

import random

import pytest
from arrange_fixture import FOUR, made

from groovebin.events import Note
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._paradiddles import WRITTEN, paradiddle

ALL = [(where, beats) for where, each in WRITTEN.items() for beats in each]
#  the sixteenths of each: s a loud snare, g a quiet one, 2 to 4 a loud tom, then the kicks
DRUMS = {("toms and snare", 2): ("2ggg4ggg", [0]), ("toms and snare", 3): ("2ggg3ggg4ggg", [0, 8]), ("toms and snare", 4): ("sggg2ggg3ggg4ggg", [0, 8]),
         ("toms, snare and kick", 2): ("2s..s4..", [2, 3, 6, 7]), ("toms, snare and kick", 3): ("2s..s3..4s..", [2, 3, 6, 7, 10, 11]),
         ("toms, snare and kick", 4): ("2s..s2..3s..s4..", [2, 3, 6, 7, 10, 11, 14, 15])}
NOTES = {"addictive-drums-2": {"s": 38, "2": 69, "3": 67, "4": 65}, "drum-kit-designer": {"s": 38, "2": 48, "3": 45, "4": 41}}


def played(where, beats, seed=1, map_name="addictive-drums-2", **known):
    beat = made({} if map_name != "addictive-drums-2" else FOUR, map_name=map_name, **known)
    return paradiddle(where, beats, beat, kit(map_name), random.Random(seed))


def test_there_are_two_ways_round_the_kit_of_two_three_and_four_beats():
    assert sorted(ALL) == sorted(DRUMS)


@pytest.mark.parametrize(("where", "beats"), ALL)
@pytest.mark.parametrize("map_name", NOTES)
def test_each_stroke_is_on_its_drum_and_sixteenth(where, beats, map_name):
    hands, feet = DRUMS[where, beats]
    notes = played(where, beats, map_name=map_name)
    assert sorted((round(n.tick / 240), n.pitch) for n in notes if n.pitch != 36) == [
        (i, NOTES[map_name][c.replace("g", "s")]) for i, c in enumerate(hands) if c != "."]
    assert sorted(round(n.tick / 240) for n in notes if n.pitch == 36) == feet
    assert list(notes) == sorted(notes, key=lambda n: n.tick) and {(n.length, n.channel) for n in notes} == {(120, 10)}


@pytest.mark.parametrize(("where", "beats"), ALL)
def test_the_toms_ring_out_over_a_quiet_snare_and_no_stroke_is_quite_even(where, beats):
    hands, feet = DRUMS[where, beats]
    reached = {name: set() for name in ("loud", "quiet", "kick", "second", "late", "foot", "first")}
    for seed in range(200):
        for n in played(where, beats, seed):
            i = round(n.tick / 240)
            if n.pitch != 36:
                reached["quiet" if hands[i] == "g" else "loud"].add(n.velocity)
            elif where == "toms and snare":
                reached["foot"].add((n.tick - 240 * i, n.velocity))
            else:
                reached["second" if i - 1 in feet else "kick"].add(n.velocity)
            if i and (n.pitch != 36 or where != "toms and snare"):
                reached["late"].add(n.tick - 240 * i)
            assert n.tick >= 0
            if i == 0:
                reached["first"].add(n.tick)
    assert reached["loud"] == set(range(118, 127)) and reached["late"] == set(range(-10, 11)) and reached["first"] == set(range(11))
    if where == "toms and snare":                                             # the feet keep the time
        assert reached["quiet"] == set(range(51, 60)) and reached["foot"] == {(0, v) for v in range(113, 120)}
    else:
        assert reached["kick"] == set(range(112, 121)) and reached["second"] == set(range(104, 113))


def test_it_is_on_the_snare_and_kick_the_beat_plays_most():
    more = [Note(t, 60, 10, p, 90) for t, p in ((0, 40), (240, 40), (480, 38), (0, 35), (240, 35), (480, 36))]
    notes = paradiddle("toms, snare and kick", 2, made({}, more=more, map_name="gm"), kit("gm"), random.Random(1))
    assert {n.pitch for n in notes} == {48, 41, 35, 40}


def test_the_seed_decides_it():
    assert played("toms and snare", 4, 3) == played("toms and snare", 4, 3) != played("toms and snare", 4, 4)
