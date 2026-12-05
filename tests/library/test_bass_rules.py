"""A bassline by rules: a note on every kick, the chord's bass note on every change, chord tones between, voice-led
octaves and legato lengths; snares, mutes, rests and refusals. Approach notes are in `test_bass_rules_approach.py`."""

import pytest
from bass_fixture import BAR, PPQ, kicks, rested, spans

from groovebin.harmony import Chord, Span, chart, chart_spans, parse_chord
from groovebin.library.bass_rules import bass_line
from groovebin.timing import MeterMap


def test_a_note_on_every_kick_and_the_root_on_the_first():
    line = bass_line(kicks(0, 1920, BAR, BAR + 1920), [], spans("Am"), PPQ, seed=1, approach=0)
    assert [n.tick for n in line.notes] == [0, 1920, BAR, BAR + 1920]
    assert line.notes[0].pitch % 12 == 9
    assert all(n.pitch % 12 in Chord(9, "min").tones for n in line.notes)
    assert line.on_kicks == 4


def test_every_change_gets_the_chords_bass_note_kick_or_not():
    line = bass_line(kicks(0), [], spans("| Am F | C/G |"), PPQ, seed=1, approach=0)
    at = {n.tick: n.pitch % 12 for n in line.notes}
    assert (at[0], at[1920], at[BAR]) == (9, 5, 7)
    assert line.on_changes == 2


def test_a_repeated_chord_is_not_a_change():
    line = bass_line(kicks(0), [], spans("| Am | Am |"), PPQ, seed=1, approach=0)
    assert [n.tick for n in line.notes] == [0]


def test_octaves_follow_the_line_inside_the_register():
    line = bass_line(kicks(*range(0, 2 * BAR, 480)), [], spans("| C | G |"), PPQ, seed=5, approach=0, register=(28, 50))
    pitches = [n.pitch for n in line.notes]
    assert all(28 <= p <= 50 for p in pitches)
    assert all(abs(a - b) <= 7 for a, b in zip(pitches, pitches[1:], strict=False))


def test_legato_to_the_next_note_and_no_further_than_two_quarter_notes():
    line = bass_line(kicks(0, 480, BAR), [], spans("Am", bars=2), PPQ, seed=1, approach=0)
    assert [n.length for n in line.notes] == [480, 2 * PPQ, 2 * PPQ]


def test_a_snare_the_bass_leaves_open_gets_the_mute_keyswitch():
    line = bass_line(kicks(0, 1920), [960, 1920 + 30, 2880], spans("Am", bars=1), PPQ, seed=1, approach=0, mute=15)
    mutes = sorted(n.tick for n in line.notes if n.pitch == 15)
    assert mutes == [960, 2880] and line.mutes == 2


def test_the_same_seed_gives_the_same_line():
    args = (kicks(*range(0, 2 * BAR, 480)), [], spans("| Am F | G C |"), PPQ)
    assert bass_line(*args, seed=9).notes == bass_line(*args, seed=9).notes


def test_refusals():
    with pytest.raises(ValueError, match="no chords"):
        bass_line(kicks(0), [], [], PPQ, seed=1)
    with pytest.raises(ValueError, match="a register"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=1, register=(40, 45))
    with pytest.raises(ValueError, match="0 to 1"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=1, approach=2)


def test_a_change_on_a_kick_takes_the_kicks_velocity():
    line = bass_line(kicks(0, velocity=111), [], spans("Am", bars=1), PPQ, seed=1, approach=0)
    assert line.notes[0].velocity == 111


def test_chords_out_of_order_give_the_line_they_give_in_order_and_are_judged_a_32nd_apart_in_time():
    """Library callers can pass spans out of order: F before Am, with kicks at 0 and 1500 so the kick in F is not on
    its start, gives the in-order line with and without approach notes; two chords a 32nd apart are named in time
    order."""
    am, f = parse_chord("Am"), parse_chord("F")
    for rate in (0, 1):
        in_order, reversed_ = ([Span(0, 960, am), Span(960, 1920, f)], [Span(960, 1920, f), Span(0, 960, am)])
        assert bass_line(kicks(0, 1500), [], reversed_, PPQ, seed=1, approach=rate).notes == \
            bass_line(kicks(0, 1500), [], in_order, PPQ, seed=1, approach=rate).notes
    with pytest.raises(ValueError, match=r"^chords at ticks 0 and 120: "):
        bass_line(kicks(0), [], [Span(120, 960, f), Span(0, 120, am)], PPQ, seed=1, approach=0)


def test_a_line_and_its_mutes_are_on_channel_1():
    line = bass_line(kicks(0, BAR), [960], spans("| Am | F |"), PPQ, seed=1, mute=15)
    assert line.mutes == 1 and {n.channel for n in line.notes} == {1}


def test_a_seed_is_0_or_more():
    with pytest.raises(ValueError, match="a seed is 0 or more"):
        bass_line(kicks(0), [], spans("Am"), PPQ, seed=-1)


def test_snare_hits_get_a_note_as_kicks_do():
    line = bass_line(kicks(0, 1920), [], spans("Am", 1), PPQ, seed=1, approach=0, snare_hits=[(960, 90), (2880, 70)])
    assert [(n.tick, n.velocity) for n in line.notes] == [(0, 100), (960, 90), (1920, 100), (2880, 70)]
    assert (line.on_kicks, line.on_snares) == (2, 2)


def test_without_snare_hits_the_count_is_none_and_the_line_as_before():
    line = bass_line(kicks(0, 1920), [960, 2880], spans("Am", 1), PPQ, seed=1, approach=0)
    assert [n.tick for n in line.notes] == [0, 1920] and line.on_snares is None and line.pushes is None


def test_a_snare_on_a_kick_is_one_note_on_the_kick():
    line = bass_line(kicks(0, 1920), [], spans("Am", 1), PPQ, seed=1, approach=0, snare_hits=[(1930, 60)])
    assert [(n.tick, n.velocity) for n in line.notes] == [(0, 100), (1920, 100)]
    assert (line.on_kicks, line.on_snares) == (2, 0)


def test_a_snare_at_a_change_is_the_changes_note():
    line = bass_line(kicks(0), [], spans("| Am | F |"), PPQ, seed=1, approach=0, snare_hits=[(BAR - 20, 77)])
    assert [(n.tick, n.pitch % 12, n.velocity) for n in line.notes][-1] == (BAR, 5, 77)
    assert (line.on_kicks, line.on_snares, len(line.notes)) == (1, 1, 2)


def test_root_only_plays_each_chords_bass_note():
    line = bass_line(kicks(*range(0, 2 * BAR, 480)), [], spans("| Am | C/G |"), PPQ, seed=2, approach=0, root_only=True)
    assert {n.pitch % 12 for n in line.notes if n.tick < BAR} == {9}
    assert {n.pitch % 12 for n in line.notes if n.tick >= BAR} == {7}


def test_mutes_and_snare_notes_do_not_go_together():
    with pytest.raises(ValueError, match="^mute and snare_hits do not go together$"):
        bass_line(kicks(0), [960], spans("Am", 1), PPQ, seed=1, snare_hits=[(960, 90)], mute=15)


def test_no_note_starts_or_rings_in_a_rest():
    line = bass_line(kicks(0, 960, 1920, 2880), [], rested("| Am - |", 1), PPQ, seed=1, approach=0, root_only=True)
    assert [(n.tick, n.length) for n in line.notes] == [(0, 960), (960, 960)]


def test_a_chord_back_after_a_rest_is_no_change_and_a_new_one_is():
    same = bass_line(kicks(0), [], rested("| Am - | Am - |"), PPQ, seed=1, approach=0)
    new = bass_line(kicks(0), [], rested("| Am - | F - |"), PPQ, seed=1, approach=0)
    assert [n.tick for n in same.notes] == [0] and same.on_changes == 0
    assert [n.tick for n in new.notes] == [0] and new.on_changes == 1


def test_a_chord_after_a_rest_comes_in_on_its_first_stroke_with_its_bass_note():
    line = bass_line(kicks(0, BAR + 3360), [], rested("| Am - | - C/G |"), PPQ, seed=1, approach=0)
    assert [(n.tick, n.pitch % 12) for n in line.notes] == [(0, 9), (BAR + 3360, 7)]
    start = bass_line(kicks(2880), [], rested("| - Am |", 1), PPQ, seed=1, approach=0, push=True)
    assert [(n.tick, n.pitch % 12) for n in start.notes] == [(2880, 9)]


def test_a_stroke_just_ahead_of_a_chord_after_a_rest_plays_on_the_chord_not_in_the_rest():
    line = bass_line(kicks(0, BAR - 20), [], rested("| Am - | Am - |"), PPQ, seed=1, approach=0, root_only=True)
    assert [(n.tick, n.pitch % 12) for n in line.notes] == [(0, 9), (BAR, 9)]


def test_the_same_chord_back_after_a_rest_comes_in_on_its_bass_note():
    for seed in range(12):
        line = bass_line(kicks(0, BAR - 60, BAR + 960, BAR + 1920), [], rested("| A - | A |"), PPQ, seed=seed, approach=0)
        assert [n.tick for n in line.notes] == [0, BAR, BAR + 960, BAR + 1920]
        assert line.notes[1].pitch % 12 == 9 and line.on_changes == 0


@pytest.mark.parametrize(("chart", "bars", "snares", "keyswitches"), [
    ("| Am - | F |", 2, [960, 1915], [(960, 10), (1915, 5)]),     # a rest between chords
    ("| Am - |", 1, [960, 1915], [(960, 10), (1915, 5)]),         # a rest that ends the chart
    ("| Am |", 1, [960, 3835], [(960, 10), (3835, 5)]),           # the chart's end
    ("| Am Am7 |", 1, [1915], [(1915, 10)]),                      # a new chord with the same bass note: no cut
    ("| Am |", 1, [960, 965], [(960, 5), (965, 10)]),            # the next keyswitch 5 ticks on
])
def test_a_mute_keyswitch_ends_by_the_next_keyswitch_rest_or_end_of_the_last_chord(chart, bars, snares, keyswitches):
    """A snare 5 ticks before the end, or before the next snare, gets a keyswitch 5 ticks long; one mid-chord, or
    before a chord that keeps the bass note, keeps its 10."""
    line = bass_line(kicks(0), snares, rested(chart, bars), PPQ, seed=1, approach=0, mute=26)
    assert [(n.tick, n.length) for n in line.notes if n.pitch == 26] == keyswitches


def test_no_mute_lands_in_a_rest():
    line = bass_line(kicks(0, BAR), [960, 2880], rested("| Am - | F - |"), PPQ, seed=3, mute=15)
    assert all(n.tick < 1920 or n.tick >= BAR for n in line.notes)
    assert sorted(n.tick for n in line.notes if n.pitch == 15) == [960]


def test_a_chord_after_a_rest_takes_its_bass_note_on_a_first_stroke_in_a_later_bar():
    for seed in range(12):
        line = bass_line(kicks(BAR + 960), [], rested("| - A | A |"), PPQ, seed=seed, approach=0)
        assert [(n.tick, n.pitch % 12) for n in line.notes] == [(BAR + 960, 9)]


def test_a_stroke_just_after_a_chord_starts_plays_on_its_start():
    after_rest = bass_line(kicks(0, BAR + 20), [], rested("| Am - | Am - |"), PPQ, seed=1, approach=0, root_only=True)
    at_change = bass_line(kicks(0, BAR + 20), [], spans("| Am | F |"), PPQ, seed=1, approach=0)
    assert [(n.tick, n.pitch % 12) for n in after_rest.notes] == [(0, 9), (BAR, 9)]
    assert [(n.tick, n.pitch % 12) for n in at_change.notes] == [(0, 9), (BAR, 5)]


def test_only_the_returning_chord_takes_the_first_strokes_bass_note():
    lines = [bass_line(kicks(2880), [], rested("| - A D |", 1), PPQ, seed=seed, approach=0).notes for seed in range(24)]
    assert all([(n.tick, n.pitch % 12) for n in line[:-1]] == [(2560, 2)] and line[-1].tick == 2880 for line in lines)
    heard = {line[-1].pitch % 12 for line in lines}
    assert len(heard) > 1 and heard <= {2, 6, 9}


def test_a_snare_adds_no_note_only_next_to_a_stroke_that_has_one():
    drag = bass_line([], [], spans("Am", 1), PPQ, seed=1, snare_hits=[(960, 90), (1060, 90), (1160, 90)], root_only=True)
    assert [n.tick for n in drag.notes] == [0, 960, 1160] and drag.on_snares == 2
    by_a_kick = bass_line(kicks(960), [], spans("Am", 1), PPQ, seed=1, snare_hits=[(1060, 90), (1160, 90)], root_only=True)
    assert [n.tick for n in by_a_kick.notes] == [0, 960, 1160] and (by_a_kick.on_kicks, by_a_kick.on_snares) == (1, 1)
    resting = bass_line(kicks(1925), [], rested("| Am - |", 1), PPQ, seed=1, snare_hits=[(1850, 90)])
    assert [n.tick for n in resting.notes] == [0, 1850] and (resting.on_kicks, resting.on_snares) == (0, 1)


@pytest.mark.parametrize("strokes, after", [
    ([(960, 90), (1080, 120)], [(960, 90), (BAR, 85)]),     # 120 ticks is a 32nd at PPQ 960: the window's edge
    ([(960, 120), (1080, 90)], [(960, 120), (BAR, 85)]),
    ([(BAR - 60, 90), (BAR + 60, 120)], [(BAR, 90)]),
    ([(BAR - 120, 90), (BAR, 120)], [(BAR, 90)]),
    ([(BAR - 120, 90), (BAR + 120, 110)], [(BAR, 90)]),
])
def test_kicks_within_a_32nd_share_the_earlier_ones_note(strokes, after):
    line = bass_line([(0, 100), *strokes], [], spans("| Am | F |"), PPQ, seed=1, approach=0)
    assert [(n.tick, n.velocity) for n in line.notes] == [(0, 100), *after]


def test_two_kicks_on_one_tick_share_a_note_at_the_lower_velocity():
    line = bass_line([(0, 100), (BAR, 120), (BAR, 90)], [], spans("| Am | F |"), PPQ, seed=1, approach=0)
    assert [(n.tick, n.velocity) for n in line.notes] == [(0, 100), (BAR, 90)]


def test_a_kick_keeps_the_note_over_a_snare_within_a_32nd():
    for kick, snare, note in (((960, 90), (1080, 120), (960, 90)), ((1080, 90), (960, 120), (1080, 90))):
        line = bass_line([(0, 100), kick], [snare[0]], spans("| Am | F |"), PPQ, seed=1, approach=0,
                         snare_hits=[snare])
        assert [(n.tick, n.velocity) for n in line.notes] == [(0, 100), note, (BAR, 85)]


@pytest.mark.parametrize("ppq", [1, 3, 4, 7, 8])
def test_a_ppq_below_8_is_refused(ppq):
    """Below 8 ticks a quarter note a 32nd is no tick; at 8 the rules write a line."""
    meters = MeterMap(ppq, ((0, 4, 4),))
    chords = chart_spans(chart("| C | G |"), meters, 2)
    if ppq < 8:
        with pytest.raises(ValueError, match=rf"^a PPQ of {ppq}: the rules need 8 ticks a quarter note or more, a tick "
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


def test_a_keyswitch_runs_on_past_a_snare_that_gets_none():
    """The snare at 880 is a 32nd from the note at 1000, so it gets no keyswitch; the one at 875 keeps its 10 ticks."""
    line = bass_line(kicks(0, 1000), [875, 880], spans("| Am |", 1), PPQ, seed=1, approach=0, mute=26)
    assert [(n.tick, n.length) for n in line.notes if n.pitch == 26] == [(875, 10)]
