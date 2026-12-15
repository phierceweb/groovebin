"""`library.bass_rules.bass_line` refusals: each names its rule, and the chords' own come before every other."""

import pytest
from bass_fixture import BAR, PPQ, kicks, spans

from groovebin.harmony import Span, chart, chart_spans, parse_chord
from groovebin.library.bass_rules import TooFewTicks, bass_line
from groovebin.timing import MeterMap


def test_refusals():
    with pytest.raises(ValueError, match="no chords"):
        bass_line(kicks(0), [], [], PPQ, seed=1)
    with pytest.raises(ValueError, match="a register"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=1, register=(40, 45))
    with pytest.raises(ValueError, match="0 to 1"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=1, approach=2)


@pytest.mark.parametrize("chords", [(0, "Am"), (BAR // 2, "Am")], ids=["a note", "no note"])
@pytest.mark.parametrize(("register", "said"), [
    ((40, 50), "a register of 40-50: a register holds 12 notes or more"),
    ((52, 40), "a register of 52-40 is upside down: its low note is above its high note"),
], ids=["11 notes", "upside down 12 apart"])
def test_a_register_of_fewer_than_12_notes_or_upside_down_is_refused(register, said, chords):
    """With the chord after the only kick the line has no note, so no note's octave refuses the register first."""
    start, name = chords
    with pytest.raises(ValueError) as e:
        bass_line(kicks(0), [], [Span(start, BAR, parse_chord(name))], PPQ, seed=1, register=register)
    assert str(e.value) == said


def test_a_seed_is_0_or_more():
    with pytest.raises(ValueError, match="a seed is 0 or more"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=-1)


@pytest.mark.parametrize("ppq", [1, 3, 4, 7, 8])
def test_a_ppq_below_8_is_refused(ppq):
    """Below 8 ticks a quarter note a 32nd is no tick; at 8 the rules write a line."""
    meters = MeterMap(ppq, ((0, 4, 4),))
    chords = chart_spans(chart("| C | G |"), meters, 2)
    if ppq < 8:
        with pytest.raises(TooFewTicks, match=rf"^a PPQ of {ppq}: the rules need 8 ticks a quarter note or more, a tick "
                                              r"to a 32nd$"):
            bass_line([(0, 100)], [], chords, ppq, seed=1)
    else:
        assert bass_line([(0, 100)], [], chords, ppq, seed=1).notes


@pytest.mark.parametrize("approach", [None, 0.5])
@pytest.mark.parametrize("order", [1, -1])
def test_chords_that_overlap_are_refused_and_chords_that_touch_are_not(order, approach):
    """Before any other refusal: an overlap is not a rest, so an approach rate is not refused for one."""
    am, f = parse_chord("Am"), parse_chord("F")
    with pytest.raises(ValueError, match=r"^chords at ticks 0 and 959 overlap: each ends by the next one's start$"):
        bass_line(kicks(0), [], [Span(0, 960, am), Span(959, 1920, f)][::order], PPQ, seed=1, approach=approach)
    assert bass_line(kicks(0), [], [Span(0, 960, am), Span(960, 1920, f)][::order], PPQ, seed=1, approach=approach).notes


@pytest.mark.parametrize("approach", [None, 0.5])
def test_a_chord_with_no_length_is_refused_by_name(approach):
    am, f = parse_chord("Am"), parse_chord("F")
    with pytest.raises(ValueError, match=r"^a chord at tick 1920 has no length: each ends after it starts$"):
        bass_line(kicks(0, 1900), [], [Span(0, 960, am), Span(1920, 1920, f)], PPQ, seed=1, approach=approach)


AM, F, C = parse_chord("Am"), parse_chord("F"), parse_chord("C")
GOOD = [Span(0, 960, AM), Span(960, 1920, F), Span(1920, 3840, C)]
DEFECTS = {
    "no length, first": ([Span(0, 0, AM), *GOOD[1:]], "a chord at tick 0 has no length"),
    "no length, in the middle": ([GOOD[0], Span(960, 960, F), GOOD[2]], "a chord at tick 960 has no length"),
    "ending before it starts, last": ([*GOOD[:2], Span(1920, 1900, C)], "a chord at tick 1920 has no length"),
    "overlapping, first two": ([Span(0, 1000, AM), *GOOD[1:]], "chords at ticks 0 and 960 overlap"),
    "overlapping, last two": ([GOOD[0], Span(960, 2000, F), GOOD[2]], "chords at ticks 960 and 1920 overlap"),
}
OTHERS = {
    "seed": ((), {"seed": -1}, "seed -1: a seed is 0 or more"),
    "ppq": ((), {"ppq": 4}, "a PPQ of 4"),
    "register": ((), {"register": (40, 45)}, "a register of 40-45"),
    "approach rate": ((), {"approach": 2.0}, "an approach rate of 2: 0 to 1"),
    "approach with a push": ((), {"approach": 0.5, "push": True}, "approach notes are not written"),
    "mute with snare_hits": ((), {"mute": 26, "snare_hits": [(960, 100)]}, "mute and snare_hits do not go together"),
    "chords a 32nd apart": ((Span(3840, 3900, AM), Span(3900, 4800, F)), {}, "chords at ticks 3840 and 3900"),
}


@pytest.mark.parametrize("other", OTHERS)
@pytest.mark.parametrize("defect", DEFECTS)
def test_a_chord_with_no_length_and_chords_that_overlap_are_refused_before_every_other_refusal(defect, other):
    """Each other refusal is reached by the good chords with its input; with the defect too, the defect's comes first."""
    chords, message = DEFECTS[defect]
    extra, given, refusal = OTHERS[other]
    given = {"seed": 1, "ppq": PPQ, **given}
    ppq = given.pop("ppq")
    with pytest.raises(ValueError, match=f"^{refusal}"):
        bass_line(kicks(0), [], [*GOOD, *extra], ppq, **given)
    with pytest.raises(ValueError, match=f"^{message}"):
        bass_line(kicks(0), [], [*chords, *extra], ppq, **given)


def test_mutes_and_snare_notes_do_not_go_together():
    with pytest.raises(ValueError, match="^mute and snare_hits do not go together$"):
        bass_line(kicks(0), [960], spans("Am", 1), PPQ, seed=1, snare_hits=[(960, 90)], mute=15)
