"""Whether a take suits a beat as a fill, how ordinary it is, and what kind of fill it is."""

from __future__ import annotations

from math import log2

import pytest
from arrange_fixture import BAR, FOUR, MAP, bar, made

from groovebin.events import Note
from groovebin.library.arrange._fit import Ordinary, bell_step, kind_of, lone_kicks, steps, suits, turns
from groovebin.library.arrange._kit import kit

KIT = kit(MAP)
LIVELY = (127, 96, 118, 88, 124, 101, 112, 92, 121, 105)


def row(text):
    return tuple(text.split())


def test_a_step_is_the_drum_struck_on_a_line_and_whether_a_kick_is_with_it():
    lanes = {"snare": "xx..x...........", "tom1": "..x.x...........", "tom2": "...x............", "tom3": "......x.........", "tom4": ".......x........",
             "kick": "x.......x......."}
    assert steps(bar(lanes), KIT, 240, BAR) == row("sk s h h h . m l .k . . . . . . .")
    both = [Note(t, 60, 10, p, 90) for t, p in ((0, 65), (10, 38), (240, 38), (250, 65))]                  # a tom and a snare on one line, either first
    assert steps(both, KIT, 240, 960) == row("l l . .")
    three = kit("drum-kit-designer")
    assert steps([Note(240 * i, 60, 10, p, 90) for i, p in enumerate((48, 45, 41))], three, 240, 960) == row("h m l .")


@pytest.mark.parametrize(("tick", "line"), [(-30, 0), (0, 0), (119, 0), (120, 1), (359, 1), (360, 2), (840, 3), (959, 3)])
def test_a_stroke_is_on_the_line_nearest_it_inside_the_fill(tick, line):
    assert [i for i, s in enumerate(steps([Note(tick, 60, 10, 38, 90)], KIT, 240, 960)) if s == "s"] == [line]


def test_the_grid_gives_a_beat_its_steps():
    assert steps([Note(320 * i, 60, 10, 38, 90) for i in (0, 2)], KIT, 320, 960) == row("s . s")


def test_a_step_is_as_ordinary_as_it_is_common_after_the_one_before_at_its_place_in_the_beat():
    seen = Ordinary([row("s h m l")] * 9 + [row("s l m h")], 4)
    assert seen.score(row("s h m l")) > seen.score(row("s l m h")) > seen.score(row("l s h m"))
    one = Ordinary([row("s h")], 4)                    # a share of (1 + 8 x 2/11) / 9 for each: eight parts of its place's own, which it is smoothed with
    assert one.score(row("s h")) == pytest.approx(log2(3 / 11)) and one.score(row("m")) == pytest.approx(log2(8 / 9 / 11))
    assert one.score(row("h")) == pytest.approx(log2(8 / 9 / 11)) and one.score(row(". h")) > one.score(row(". m"))         # common at line 2, whatever came before


def test_the_place_is_the_beats_so_every_beat_counts_together():
    seen = Ordinary([row("s h m l s h m l")] * 5, 4)
    assert seen.score(row("s h m l s h m l")) > seen.score(row("h m l s h m l s"))
    assert Ordinary([row("s . s . h .")] * 5, 2).score(row("s . s .")) > Ordinary([row("s . s . h .")] * 5, 4).score(row("s . s ."))


def test_a_longer_fill_is_not_less_ordinary():
    seen = Ordinary([row("s s s s s s s s")] * 20, 4)
    assert seen.score(row("s s s s s s s s")) >= seen.score(row("s s"))


@pytest.mark.parametrize(("text", "count"), [("s h m l", 0), ("s h m h l", 1), ("h . sk l h l m", 2), ("h h m m", 0), ("s . .k", 0), ("lk .k h", 1)])
def test_the_toms_turn_back_where_they_go_up(text, count):
    assert turns(row(text)) == count


@pytest.mark.parametrize(("text", "count"), [("s .k s .k", 2), ("s s .k s", 0), (".k .k s .k", 1), ("sk .k s sk", 0), ("s .k", 1), (". .k sk .k", 1)])
def test_a_lone_kick_is_between_two_eighths_with_none_just_before(text, count):
    assert lone_kicks(row(text)) == count


HITS = [(0, 38), (480, 71), (960, 71), (1440, 69), (1920, 69), (2400, 65), (2880, 65), (3360, 65)]


def fits(hits, bpm=120, grid=240, velocities=LIVELY, ticks=BAR, sig=(4, 4)):
    beat = made(FOUR if sig == (4, 4) else {"kick": "x"}, bpm=bpm, sig=sig)
    notes = [Note(t, 60, 10, p, velocities[i % len(velocities)]) for i, (t, p) in enumerate(sorted(hits))]
    return suits(notes, steps(notes, KIT, grid, ticks), KIT, ticks, beat, grid)


def test_eighths_round_the_kit_suit_a_beat_and_a_flam_is_one_hit():
    assert fits(HITS) and fits(HITS, bpm=190) and fits([*HITS, (2, 36)])


def test_three_hits_are_enough_and_two_are_not():
    assert fits([(0, 38), (480, 71), (720, 65)], ticks=960)
    assert not fits([(0, 71), (480, 65)], ticks=960) and not fits([(0, 71), (20, 38), (480, 65)], ticks=960)


def test_it_plays_two_toms_or_more():
    assert fits([(0, 38), (480, 38), (960, 71), (1440, 65)], ticks=1920)
    assert not fits([(0, 38), (480, 38), (960, 71), (1440, 71)], ticks=1920)
    assert not fits([(0, 38), (480, 38), (960, 71), (1440, 72)], ticks=1920)            # one tom by its two notes


@pytest.mark.parametrize(("gap", "good"), [(168, True), (167, False), (600, True), (601, False)])
def test_its_hits_are_seven_tenths_to_two_and_a_half_lines_apart(gap, good):
    ticks = (0, gap, 700, 1100, 1500, 1920, 2400, 2880, 3360) if gap < 240 else (0, 480, 480 + gap, 1500, 1920, 2400, 2880, 3360)
    hits = [(t, p) for t, p in zip(ticks, (38, 71, 71, 71, 69, 69, 65, 65, 65), strict=False)]
    assert fits(hits, bpm=300) is good                                        # 25 ms is 120 ticks: every hit is on the grid


@pytest.mark.parametrize(("first", "good"), [(120, True), (121, False)])
def test_its_first_hit_is_within_a_32nd_of_its_start(first, good):
    assert fits([(first, 38), *HITS[1:]], bpm=320) is good


@pytest.mark.parametrize(("last", "good"), [(3300, True), (3299, False)])
def test_its_last_hit_is_in_the_last_half_beat_or_a_64th_before_it(last, good):
    assert fits([*HITS[:-1], (last, 65)], bpm=240) is good


def test_its_hits_lie_on_the_beats_own_grid():
    def late(by, *which):
        return [(t + by if i in which else t, p) for i, (t, p) in enumerate(HITS)]
    assert fits(late(50, 3), bpm=125) and not fits(late(51, 3), bpm=125)                # 25 ms, then 25.5
    many = [(240 * i, p) for i, p in enumerate([38] * 4 + [71] * 4 + [69] * 4 + [65] * 4)]
    twenty = [*many, *((BAR + 240 * i, 65) for i in range(4))]
    def one_late(hits):
        return [(t + (60 if i == 5 else 0), p) for i, (t, p) in enumerate(hits)]
    assert fits(one_late(twenty), bpm=125, ticks=4800, sig=(5, 4)) and not fits(one_late(many), bpm=125)      # one in 20 is 5%, and one in 16 more
    triplets = [(320 * i, p) for i, p in enumerate([38, 71, 71, 71, 69, 69, 69, 67, 67, 65, 65, 65])]
    assert fits(triplets, grid=320) and not fits(triplets) and not fits(HITS, grid=320)


def test_no_velocity_is_on_more_than_a_third_of_its_strokes_or_three():
    nine, ten = [*HITS, (3600, 65)], [*HITS, (240, 38), (3600, 65)]
    assert fits(nine, velocities=(127, 90, 127, 91, 127, 92, 93, 94, 95)) and not fits(nine, velocities=(127, 90, 127, 91, 127, 92, 127, 94, 95))
    assert not fits(ten, velocities=(127, 90, 127, 91, 127, 92, 127, 94, 95, 96))
    twelve = [*ten, (720, 71), (1200, 71)]
    assert fits(twelve, velocities=(127, 90, 91) * 4) and not fits(twelve, velocities=(127, 90, 91, 127, 92, 93, 127, 94, 127, 127, 95, 96))
    assert fits([(0, 38), (480, 71), (720, 65)], ticks=960, velocities=(100,))                 # three alike are a small fill's own


def test_the_toms_turn_back_up_once_in_a_whole_bar_and_never_in_a_shorter_one():
    def on(*pitches):
        return [(480 * i, p) for i, p in enumerate(pitches)]
    assert fits(on(38, 71, 67, 65, 71, 67, 65, 65)) and not fits(on(38, 71, 67, 71, 65, 71, 65, 65))
    assert fits(on(71, 67, 65, 65), ticks=1920) and not fits(on(71, 65, 67, 65), ticks=1920)


def test_one_kick_at_most_is_alone_between_the_eighths():
    def with_kicks(*steps_):
        return fits([*[h for h in HITS if h[0] // 240 not in steps_], *((240 * s, 36) for s in steps_)])
    assert with_kicks(3) and not with_kicks(3, 7) and with_kicks(4, 5) and with_kicks(2, 6, 10)


@pytest.mark.parametrize(("text", "kind"), [
    ("s s h h l l . .", "doubles"), ("s s h h l . . .", "roll"), ("s s . s s . s s .", "plain"), ("s s s h h h l l l", "roll"),
    ("s s h h l l s h m l", "doubles"), ("s s h h l l s h m l s", "roll"),                                     # six of ten, and of eleven
    ("s h .k .k m l .k .k", "traded"), ("h m .k .k l l .k .k", "plain"), ("s h .k m l s h m", "roll"),
    ("s h .k .k . m . l . l", "traded"), ("s h .k .k . m . l . l . l", "plain"),                                      # half of its steps are quick, then fewer
    ("s h m l . l l", "roll"), ("s h m . l l . l l l l", "plain"),                          # eight in ten, then fewer
    ("s s l l s s", "doubles"), ("h h m .k .k m l l l l", "plain"), ("h h m .k m l l l l l", "roll"),         # two drums are enough; two kicks alone in a roll
    ("sk h m lk", "roll"), ("s . h . m . l .", "plain"), ("s", "plain")])
def test_the_kind_of_a_fill(text, kind):
    assert kind_of(row(text)) == kind


@pytest.mark.parametrize(("text", "at"), [
    ("s h m . . . m l", 4), ("s h m . .k . m l", 4), ("s h m . . . . .", None), ("s h m . . m l l", None), ("s h m l . . m l", None),
    (". . . . s . h . . . m l", 8), ("s h m . . . m . . . m l", 4), ("s h m h m l h . . . . l", 8), (". . h m l l l l", None), ("s h m . . . .k l", 4)])
def test_a_bell_goes_on_the_first_beat_after_the_first_where_the_hands_rest_and_play_on(text, at):
    assert bell_step(row(text), 4) == at


def test_a_bell_is_on_a_beat_of_the_beats_own_length():
    assert bell_step(row("s . . . m l"), 2) == 2 and bell_step(row("s . . . m l"), 3) is None and bell_step(row("s h . . . l"), 3) == 3
    assert bell_step(row("s . . . m ."), 2) == 2 and bell_step(row("s . . . ."), 2) is None
