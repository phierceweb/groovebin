"""A riff as bars of sixteenths: its grid, its rests and entries, and what a drum bar does against it."""

import pytest

from groovebin.events import Note
from groovebin.library.riff import Asks, Conflicts, RiffBar, asks, conflicts, misses, parse_lane, riff_bars
from groovebin.timing import MeterMap

PPQ = 480
STEP = PPQ // 4
BAR = 16 * STEP


def four(*given, ppq=PPQ):
    return MeterMap(ppq, given)


def notes(*spans):
    return [Note(start, length, 1, 40, 90) for start, length in spans]


def steps(*on):
    return sum(1 << s for s in on)


def lane(text):
    """A bar's lane, as `parse_lane` reads it."""
    return parse_lane(text, (4, 4))


def shown(bars):
    """``bars`` written back as a lane, a held step told from a struck one."""
    return "|".join("".join("x" if b.onsets >> s & 1 else "-" if b.sounding >> s & 1 else "." for s in range(b.steps))
                    for b in bars)


def test_a_note_sounds_from_the_sixteenth_its_start_rounds_to_up_to_the_one_its_end_rounds_to():
    # starts 59 late (step 1), ends 59 late (step 4); the next starts 60 late (step 7, half up), ends 60 late (step 9)
    got = riff_bars(notes((STEP + 59, 3 * STEP), (6 * STEP + 60, 2 * STEP)), four())
    assert shown(got) == ".x--...x-......."


@pytest.mark.parametrize("ppq", [24, 90, 96, 480, 960])
def test_the_grid_is_the_same_at_any_ppq(ppq):
    beat = four(ppq=ppq)
    got = riff_bars(notes((0, ppq), (ppq * 2, ppq // 2), (ppq * 5, ppq)), beat)
    assert shown(got) == "x---....x-......|....x---........"


def test_a_note_shorter_than_a_sixteenth_sounds_for_one():
    assert riff_bars(notes((0, 1), (5 * STEP, 0)), four()) == (RiffBar(16, steps(0, 5), steps(0, 5)),)


def test_a_riff_is_read_from_any_iterable_of_notes():
    assert riff_bars(iter(notes((0, STEP), (BAR, STEP))), four()) == (RiffBar(16, 1, 1), RiffBar(16, 1, 1))


def test_a_note_that_rounds_onto_a_bar_line_starts_the_next_bar():
    assert shown(riff_bars(notes((0, STEP), (BAR - 30, STEP)), four())) == "x...............|x..............."


def test_a_note_held_over_a_bar_line_sounds_in_the_next_bar_and_past_the_last_bar_is_cut():
    got = riff_bars(notes((14 * STEP, 4 * STEP), (BAR + 12 * STEP, 9 * STEP)), four())
    assert shown(got) == "..............x-|--..........x---"


def test_the_riff_runs_from_bar_1_to_the_bar_its_last_note_starts_in():
    assert shown(riff_bars(notes((2 * BAR, STEP)), four())) == "................|................|x..............."


def test_a_bar_is_the_meters_length():
    assert [b.steps for b in riff_bars(notes((0, STEP), (12 * STEP, STEP)), four((0, 3, 4)))] == [12, 12]
    assert [b.steps for b in riff_bars(notes((0, STEP)), four((0, 7, 8)))] == [14]


def test_a_note_before_bar_1_starts_nowhere_in_the_riff_and_sounds_into_it():
    got = riff_bars(notes((-2 * STEP, 4 * STEP), (-3 * STEP, STEP), (8 * STEP, STEP)), four())
    assert shown(got) == "--......x......."
    assert shown(riff_bars(notes((-2 * STEP, 3 * STEP), (8 * STEP, STEP)), four())) == "-.......x......."
    with pytest.raises(ValueError, match="^the riff has no note$"):
        riff_bars(notes((-2 * STEP, 4 * STEP)), four())


def test_a_riff_is_refused_with_no_note_a_meter_change_or_no_whole_sixteenths():
    with pytest.raises(ValueError, match="^the riff has no note$"):
        riff_bars([], four())
    with pytest.raises(ValueError, match="^the riff changes meter at bar 2, from 4/4 to 3/4: it is followed in one meter$"):
        riff_bars(notes((0, STEP), (BAR, STEP)), four((0, 4, 4), (BAR, 3, 4)))
    with pytest.raises(ValueError, match="^a bar of 5/32 holds no whole number of sixteenths: no riff is read in it$"):
        riff_bars(notes((0, STEP)), four((0, 5, 32)))
    with pytest.raises(ValueError, match="^a riff of 4097 bars: 4096 at most$"):
        riff_bars(notes((4096 * BAR, STEP)), four())
    assert len(riff_bars(notes((4095 * BAR, STEP)), four())) == 4096


def test_a_meter_change_after_the_riffs_last_bar_is_not_the_riffs():
    assert len(riff_bars(notes((0, STEP)), four((0, 4, 4), (BAR, 3, 4)))) == 1


def test_a_meter_that_changes_and_comes_back_before_the_riffs_last_bar_is_refused():
    back = BAR + 12 * STEP
    with pytest.raises(ValueError, match="^the riff changes meter at bar 2, from 4/4 to 3/4: it is followed in one meter$"):
        riff_bars(notes((0, STEP), (back, STEP)), four((0, 4, 4), (BAR, 3, 4), (back, 4, 4)))


def test_a_note_rounding_onto_a_bar_in_another_meter_is_refused():
    with pytest.raises(ValueError, match="changes meter at bar 2"):
        riff_bars(notes((0, STEP), (BAR - 30, STEP)), four((0, 4, 4), (BAR, 3, 4)))


def test_a_typed_lane_is_struck_held_and_silent_steps():
    assert lane("x-x---..x......x|--..x-----------") == (
        RiffBar(16, steps(0, 2, 8, 15), steps(0, 1, 2, 3, 4, 5, 8, 15)),
        RiffBar(16, steps(4), steps(0, 1, *range(4, 16))))


def test_a_lane_is_read_in_its_meter():
    assert parse_lane("x.....|x.x.x.", (3, 8)) == (RiffBar(6, 1, 1), RiffBar(6, 0b10101, 0b10101))


@pytest.mark.parametrize(("text", "message"), [
    ("x...o...........", "a riff lane holds only x, - and . steps, with | between bars"),
    ("x... ...........", "a riff lane holds only x, - and . steps, with | between bars"),
    ("x..............", "bar 1 of the riff has 15 step(s): a bar of 4/4 has 16"),
    ("x...............|x...............x", "bar 2 of the riff has 17 step(s): a bar of 4/4 has 16"),
    ("x...............|", "bar 2 of the riff has 0 step(s): a bar of 4/4 has 16"),
    ("", "bar 1 of the riff has 0 step(s): a bar of 4/4 has 16"),
    ("-...x...........", "step 1 of bar 1 holds a note and none is sounding before it"),
    ("x-.-............", "step 4 of bar 1 holds a note and none is sounding before it"),
    ("x...............|-...............", "step 1 of bar 2 holds a note and none is sounding before it"),
    ("................|................", "the riff has no note"),
])
def test_a_lane_is_refused(text, message):
    with pytest.raises(ValueError) as refused:
        lane(text)
    assert str(refused.value).removeprefix(f"{text}: ") == message


def test_a_lane_in_a_meter_with_no_whole_sixteenths_is_refused():
    with pytest.raises(ValueError, match="5/32 holds no whole number of sixteenths"):
        parse_lane("x.", (5, 32))


def test_an_eighth_of_silence_is_a_rest_and_a_sixteenth_is_not():
    (bar,) = asks(lane("x.x--..x-x...x--"), 1)
    assert bar.rests == steps(5, 6, 10, 11, 12)
    assert bar.entries == steps(0, 7, 13)


def test_a_rest_is_counted_across_a_bar_line():
    first, second = asks(lane("x--------------.|.x--------------"), 2)
    assert (first.rests, second.rests) == (steps(15), steps(0))
    assert (first.entries, second.entries) == (steps(0), steps(1))
    apart = asks(lane("x--------------.|x---------------"), 2)
    assert [(b.rests, b.entries) for b in apart] == [(0, steps(0)), (0, 0)]


def test_the_time_before_the_first_bar_and_after_the_last_is_silent():
    (bar,) = asks(lane(".x-------------."), 1)
    assert (bar.rests, bar.entries) == (steps(0, 15), steps(1))


def test_a_bar_the_riff_is_silent_through_asks_nothing_and_the_note_after_it_is_an_entry():
    got = asks(lane("x-------........|................|x---------------"), 3)
    assert got == (Asks(16, steps(*range(8, 16)), steps(0), steps(0)), Asks(16, 0, 0, 0), Asks(16, 0, steps(0), steps(0)))


def test_a_bar_a_note_is_held_through_is_not_a_silent_one():
    got = asks(lane("x---------------|----............"), 2)
    assert (got[1].rests, got[1].entries) == (steps(*range(4, 16)), 0)


def test_a_repeated_riff_reads_its_join_like_any_bar_line():
    riff = lane(".x-------------.")
    assert [(b.rests, b.entries) for b in asks(riff, 2)] == [(steps(0, 15), steps(1))] * 2
    joined = lane("x--------------.")
    assert [b.entries for b in asks(joined, 2)] == [steps(0), 0]
    assert [b.rests for b in asks(joined, 2)] == [0, steps(15)]


def test_a_riff_cut_short_is_silent_after_the_cut():
    assert [b.rests for b in asks(lane("x--------------.|x---------------"), 1)] == [steps(15)]


def test_a_kick_and_a_snare_in_a_rest_are_a_conflict_each_and_outside_one_are_none():
    (bar,) = asks(lane("x---....x-------"), 1)
    assert conflicts(steps(0, 6, 8), steps(2, 4, 5, 6, 12), bar) == Conflicts(1, 3, 0)
    assert conflicts(steps(0, 6, 8), steps(2, 4, 5, 6, 12), bar).total == 4
    assert conflicts(steps(0, 2, 8), steps(12), bar) == Conflicts(0, 0, 0)


@pytest.mark.parametrize(("kick", "snare", "unmet"), [((4,), (), 0), ((), (4,), 0), ((4,), (4,), 0), ((5,), (3,), 1)])
def test_an_entry_is_met_by_a_kick_or_a_snare_on_its_step(kick, snare, unmet):
    (bar,) = asks(lane("....x-----------"), 1)
    got = conflicts(steps(*kick), steps(*snare), bar)
    assert got.unmet == unmet and got.total == got.kicks + got.snares + unmet


def test_a_miss_is_a_step_struck_off_the_riffs_notes_or_a_note_with_no_stroke():
    (bar,) = asks(lane("x---x---x---x---"), 1)
    assert misses(steps(0, 8), steps(4, 12), bar) == 0
    assert misses(steps(0, 2), steps(4, 6), bar) == 4      # struck at 2 and 6; nothing on the notes at 8 and 12
    assert misses(steps(0, 2), steps(2, 4, 8, 12), bar) == 1     # a kick and a snare together are one step


def test_a_bar_no_note_starts_in_has_no_miss():
    got = asks(lane("x---------------|----------------|................"), 3)
    assert [misses(steps(0, 8), steps(4), bar) for bar in got] == [2, 0, 0]
