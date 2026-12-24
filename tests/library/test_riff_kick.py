"""A riff read as strums, and the kicks its strums ask for."""

import pytest
from kick_cases import BAR, FOUR, STEP, flat, mask, riff

from groovebin.events import Note
from groovebin.library.riff_kick import Strum, riff_kicks, riff_strums
from groovebin.timing import MeterMap


def asked(*bars):
    return [{s for s in range(16) if m >> s & 1} for m in riff_kicks(riff(*bars))]


def test_the_notes_in_one_eighth_are_one_strum_at_the_first_ones_place():
    """The first note is neither the lowest nor the loudest, and the lowest is not the loudest."""
    assert riff([(2, 45, 80), (3, 40, 70), (3, 52, 99)]) == ((Strum(2, 40 % 12, 99),),)
    assert riff([(1, 45, 80), (2, 40, 70)]) == ((Strum(1, 9, 80), Strum(2, 4, 70)),)


def test_the_lowest_note_is_read_by_pitch_not_by_letter():
    """C2 is under B1's letter and over its pitch."""
    assert riff([(0, 36, 90), (0, 35, 90)]) == ((Strum(0, 11, 90),),)


def test_a_strums_place_is_its_first_note_whatever_order_the_notes_are_given_in():
    late, first = Note(STEP, 200, 1, 40, 90), Note(0, 200, 1, 52, 80)
    assert riff_strums([late, first], FOUR) == riff_strums([first, late], FOUR) == ((Strum(0, 4, 90),),)


@pytest.mark.parametrize(("tick", "step"), [(0, 0), (STEP // 2 - 1, 0), (STEP // 2, 1), (2 * STEP - STEP // 2 - 1, 1),
                                            (2 * STEP - STEP // 2, 2)])
def test_a_note_is_on_the_sixteenth_nearest_its_start_and_in_that_sixteenths_eighth(tick, step):
    assert riff_strums([Note(8 * STEP, 200, 1, 40, 90), Note(tick, 200, 1, 40, 90)], FOUR) == (
        (Strum(step, 4, 90), Strum(8, 4, 90)),)


def test_a_note_is_in_the_eighth_its_sixteenth_is_in_not_the_one_it_starts_in():
    """Both ticks start before the second eighth; the later one is on its sixteenth."""
    apart = 2 * STEP - STEP // 2
    assert riff_strums([Note(0, 200, 1, 40, 90), Note(apart, 200, 1, 40, 90)], FOUR) == ((Strum(0, 4, 90), Strum(2, 4, 90)),)
    assert riff_strums([Note(0, 200, 1, 40, 90), Note(apart - 1, 200, 1, 40, 90)], FOUR) == ((Strum(0, 4, 90),),)


def test_a_note_that_rounds_onto_a_bar_line_is_in_the_next_bar():
    notes = [Note(0, 200, 1, 40, 90), Note(BAR - 100, 200, 1, 43, 80)]
    assert riff_strums(notes, FOUR) == ((Strum(0, 4, 90),), (Strum(0, 7, 80),))


def test_a_bar_with_no_note_start_has_no_strum_and_a_note_before_bar_1_is_none():
    notes = [Note(-STEP, 4 * STEP, 1, 40, 90), Note(2 * BAR, 200, 1, 40, 90)]
    assert riff_strums(notes, FOUR) == ((), (), (Strum(0, 4, 90),))


@pytest.mark.parametrize("ppq", [24, 90, 96, 480, 960])
def test_a_strum_is_the_same_at_any_ppq(ppq):
    notes = [Note(0, 9, 1, 40, 90), Note(ppq // 2, 9, 1, 43, 80), Note(5 * ppq, 9, 1, 45, 70)]
    assert riff_strums(iter(notes), MeterMap(ppq, ())) == ((Strum(0, 4, 90), Strum(2, 7, 80)), (Strum(4, 9, 70),))


@pytest.mark.parametrize("sig", [(3, 4), (2, 4), (2, 2), (8, 8), (6, 8)])
def test_a_riff_not_in_4_4_is_refused(sig):
    with pytest.raises(ValueError) as refused:
        riff_strums([Note(0, 200, 1, 40, 90)], MeterMap(960, ((0, *sig),)))
    assert str(refused.value) == (f"a riff in {sig[0]}/{sig[1]}: a kick is written on a riff in 4/4 alone, around a snare on "
                                  "beats 2 and 4")


def test_a_riff_is_refused_as_riff_bars_refuses_it():
    with pytest.raises(ValueError, match="^the riff has no note$"):
        riff_strums([], FOUR)
    with pytest.raises(ValueError, match="^the riff changes meter at bar 2, from 4/4 to 3/4: it is followed in one meter$"):
        riff_strums([Note(BAR, 200, 1, 40, 90)], MeterMap(960, ((0, 4, 4), (BAR, 3, 4))))


STEADY = [(s, 40, 90) for s in range(0, 16, 2)]       # every eighth, one pitch, one velocity: nothing to kick on


def on_step(step, pitch=40, velocity=90, without=()):
    """`STEADY` with the strum on ``step`` as given and those on ``without`` left out."""
    return [(s, *((pitch, velocity) if s == step else (40, 90))) for s, _, _ in STEADY if s not in without]


def test_a_steady_riff_on_one_note_asks_for_no_kick():
    assert asked(STEADY, STEADY) == [set(), set()]


def test_a_strum_on_another_note_than_the_last_gets_a_kick_and_so_does_the_return():
    """Softer than both its neighbours, so its velocity asks for nothing."""
    assert asked(on_step(6, pitch=43, velocity=80)) == [{6, 8}]


def test_an_octave_is_the_same_note():
    assert asked(on_step(6, pitch=52)) == [set()]


def test_the_first_strum_after_an_eighth_with_none_gets_a_kick():
    assert asked(on_step(6, without=(4,))) == [{6}]
    assert asked(on_step(14, without=(8, 10, 12))) == [{14}]


def test_a_strum_late_in_the_eighth_before_is_in_it():
    """The strum on the last sixteenth of an eighth and the one two sixteenths on are an eighth apart, not a rest."""
    late = [(s, 40, 90) for s in (0, 2, 4, 7, 8, 10, 12, 14)]
    assert asked(late) == [set()]
    early = [(s, 40, 90) for s in (0, 2, 4, 6, 9, 10, 12, 14)]
    assert asked(early) == [set()]


@pytest.mark.parametrize(("before", "at", "after", "kick"), [
    (90, 91, 90, True), (90, 91, 91, True), (90, 91, 92, False), (90, 90, 80, False), (90, 89, 80, False)])
def test_a_strum_louder_than_the_last_and_no_softer_than_the_next_gets_a_kick(before, at, after, kick):
    """The strums on 6, 8 and 10; the one on 12 is on beat 4, so what 10 is to it asks for nothing."""
    bar = [(6, 40, before), (8, 40, at), (10, 40, after), *((s, 40, before) for s in (0, 2, 4, 12, 14))]
    assert (8 in asked(bar)[0]) is kick


def test_a_louder_strum_with_none_in_the_next_eighth_gets_a_kick_whatever_the_next_strums_velocity():
    bar = [(0, 40, 90), (2, 40, 90), (4, 40, 90), (6, 40, 91), (12, 40, 127), (14, 40, 90)]
    assert asked(bar) == [{6}]


def test_a_rest_can_be_a_whole_bar():
    """The strums on 2 follow one in the eighth before: the first is louder than it, the second softer."""
    assert asked([(0, 40, 90), (2, 40, 95)], [], [(0, 40, 90), (2, 40, 85)]) == [{0, 2}, set(), {0}]


@pytest.mark.parametrize("step", [4, 5, 12, 13])
def test_no_kick_is_asked_for_in_the_eighth_beat_2_or_beat_4_starts(step):
    """A new note, after a rest, and the loudest, at either sixteenth of the eighth; the strum in the next eighth holds
    its note."""
    assert asked([(0, 40, 90), (step, 43, 127), (step + 3 - step % 2, 43, 90)]) == [{0}]


@pytest.mark.parametrize("step", [3, 6, 11, 14])
def test_the_sixteenths_beside_those_eighths_can_get_one(step):
    assert step in asked([(0, 40, 90), (step, 43, 127)])[0]


def test_a_riff_is_read_round_so_its_first_strum_follows_its_last():
    assert asked(STEADY, on_step(14, pitch=43, velocity=80)) == [{0}, {14}]
    assert asked(STEADY, on_step(None, without=(14,))) == [{0}, set()]
    assert asked(on_step(0, velocity=95), on_step(14, velocity=96)) == [set(), {14}]


def test_a_riff_of_one_strum_asks_for_it():
    assert riff_kicks(flat((), (6,))) == (0, mask(6))
