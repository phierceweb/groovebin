"""A bass run on a quick tom fill: which strokes it plays, and when the line stays as it was."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR
from tom_fixture import BEAT, HALF, at, drums, followed, played

from groovebin.timing import MeterMap


def quick(*ticks, bpm=125, more=(), text="| E5 |", **how):
    """A run on toms at ``ticks`` of a bar whose hat stops on its first beat: the notes from the first of them on, and what was followed."""
    toms = [at(BAR + t, "tom1") for t in ticks]
    line, new, runs = followed(drums(BEAT, {"closed": "x..............."}, BEAT, HALF, BEAT, more=[*toms, *more]), text, bpm=bpm, **how)
    assert runs.left or played(new, BAR + ticks[-1] + 960, 2 * BAR) == []
    return [t - BAR for t, _ in played(new, BAR + ticks[0] - 120, 2 * BAR - 120)], runs, (line, new)


def test_a_run_with_notes_under_75_ms_apart_plays_the_strokes_on_the_eighths_alone():
    sixteenths = [1920 + 240 * i for i in range(8)]
    assert quick(*sixteenths, bpm=200)[0] == sixteenths and quick(*sixteenths, bpm=201)[0] == sixteenths[::2]        # 75 ms, then 74.6
    assert quick(*sixteenths, bpm=201)[1].runs == ((2, 4), (4, 4))
    assert quick(1920, 2069, 2880)[0] == [1920, 2880] and quick(1920, 2070, 2880)[0] == [1920, 2070, 2880]           # 74.5 ms, then 75
    assert quick(1920, 1979, 2160, 2880, bpm=125)[0] == [1920, 2160, 2880]                                           # a flam is one stroke, and close to none


@pytest.mark.parametrize(("tick", "plays"), [(2280, True), (2279, False), (2520, True), (2521, False), (2160, False)])
def test_a_stroke_is_on_an_eighth_within_a_32nd_of_it(tick, plays):
    assert quick(1920, tick, 3360, 3490)[0] == [1920, *([tick] if plays else []), 3360]                                 # the last two are 65 ms apart


def test_the_eighths_are_counted_from_the_bar_line():
    seven = MeterMap(960, ((0, 7, 16),))
    notes = [at(0, "closed"), *(at(1680 + 240 * i, "tom1") for i in range(6)), at(3360, "kick"), at(3360, "closed")]
    _, new, runs = followed(notes, "| E5 |", bpm=240, meters=seven)
    assert [t - 1680 for t, _ in played(new, 1680, 3360)] == [0, 480, 960] and runs.runs == ((2, 3),)


def test_the_line_gives_way_from_the_first_tom_though_the_run_starts_on_a_later_stroke():
    kicks = [at(BAR + t, "kick") for t in (1200, 2160)]
    ticks, runs, (line, new) = quick(2040 + 1, 2160, 2400, 2640, 2880, more=kicks)
    assert (BAR + 2160) in dict(played(line)) and ticks == [2400, 2880] and runs.runs[0] == (2, 2)
    assert [(n.tick - BAR, n.end - BAR) for n in new.notes if n.tick < BAR + 2400][-1] == (1200, 2400)                 # rings on to the run


def test_a_change_between_the_first_tom_and_the_run_is_the_runs_first_note():
    toms = [2041, 2160, 2400, 2640, 2880, 3360]
    notes = drums(BEAT, {"closed": "x..............."}, BEAT, more=[at(BAR + t, "tom1") for t in toms])
    text = "| E5 | " + " ".join(["E5"] * 9 + ["G5"] * 7) + " | E5 |"                          # to G just before the third stroke
    assert dict(played(followed(notes, text, bpm=125)[1]))[BAR + 2400] % 12 == 7


def test_a_run_too_quick_on_its_eighths_is_left_as_it_was_and_still_counts():
    _, runs, (line, new) = quick(1920, 2030)
    assert runs.left == ((2, 55),) and runs.runs == ((4, 4),) and played(new, 0, 3 * BAR) == played(line, 0, 3 * BAR)     # both on one eighth
    assert quick(1920, 2030, 2880, 3000)[1].left == ((2, 55),)
    _, runs, (line, new) = quick(2160, 2290)                                                                               # one of them on an eighth
    assert runs.left == ((2, 65),) and played(new, 0, 3 * BAR) == played(line, 0, 3 * BAR)
    assert quick(1920, 2030, 2160, 2400, 2500)[1].left == ((2, 50),)                       # as close as what it would play
