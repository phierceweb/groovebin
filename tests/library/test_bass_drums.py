"""library.bass_drums.bass_by_rules: a bassline over a drum part as `groovebin bass` writes one by rules — the strokes
picked out through the drum map, a chart laid over the drums' bars with its rests read, the refusals in the command's
order, and a line with no notes refused."""

import math
from dataclasses import replace

import pytest

from doc_sentences import holds, section

from groovebin.events import Note
from groovebin.harmony import Span, chart, chart_spans, parse_chord
from groovebin.library.bass_drums import bass_by_rules, refuse_keyswitch_register
from groovebin.library.bass_rules import NO_APPROACH, CloseChords, TooFewTicks, bass_line
from groovebin.maps import note_map
from groovebin.timing import MeterMap

PPQ, BAR = 960, 3840
FOUR = MeterMap(PPQ, ())
EZBASS = note_map("ezbass")
EMPTY = "no kick falls inside a chord: the bassline would have no notes"


def drum(tick, pitch, velocity=100):
    return Note(tick, 120, 10, pitch, velocity)


def kicks_on(bars, ticks=(0, 1920)):
    return [drum(b * BAR + t, 36) for b in range(bars) for t in ticks]


def rests(text):
    return chart(text, rests=True)


def by_rules(drums, given, **options):
    return bass_by_rules(drums, drum_map="gm", meters=options.pop("meters", FOUR), chart=rests(given),
                         seed=options.pop("seed", 4), **options)


def refusal(call):
    with pytest.raises(ValueError) as caught:
        call()
    return str(caught.value)


def test_the_kicks_and_snares_are_the_drum_maps_and_the_chart_is_laid_over_the_drums_bars():
    drums = [drum(0, 36, 90), drum(960, 38, 80), drum(1920, 35, 70), drum(2880, 37, 60), drum(480, 42),
             drum(BAR, 36, 100), drum(BAR + 960, 40, 50)]
    kicks, snares = [(0, 90), (1920, 70), (BAR, 100)], [(960, 80), (2880, 60), (BAR + 960, 50)]
    spans = chart_spans(rests("| Am |"), FOUR, 2)
    assert by_rules(drums, "| Am |") == bass_line(kicks, [t for t, _v in snares], spans, PPQ, seed=4)
    assert by_rules(drums, "| Am |", snares=True) == bass_line(kicks, [t for t, _v in snares], spans, PPQ, seed=4,
                                                               snare_hits=snares)


def test_snares_asked_for_and_not_in_the_drums_are_counted_as_0_and_not_asked_for_are_not_counted():
    assert by_rules(kicks_on(1), "| Am |", snares=True).on_snares == 0
    assert by_rules(kicks_on(1), "| Am |").on_snares is None


def test_spans_are_taken_as_they_are():
    spans = [Span(0, BAR, parse_chord("A5")), Span(BAR, 2 * BAR, parse_chord("F5"))]
    got = bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=spans, seed=2)
    assert got == bass_line([(t.tick, 100) for t in kicks_on(2)], [], spans, PPQ, seed=2)


@pytest.mark.parametrize("given", ["| A5 | C - |", "| A5 | C | - |"])
def test_a_rest_anywhere_in_the_chart_means_no_approach_notes_and_a_rate_above_0_is_refused(given):
    drums = kicks_on(2)
    spans = chart_spans(rests(given), FOUR, 2)
    assert sum(bass_line([(d.tick, 100) for d in drums], [], spans, PPQ, seed=s).approaches for s in range(30)) > 0
    assert all(by_rules(drums, given, seed=s).approaches == 0 for s in range(30))
    assert refusal(lambda: by_rules(drums, given, approach=0.5)) == NO_APPROACH


GAPS = {   # spans over two 4/4 bars of kicks that leave a tick without a chord, and whether bass_line sees the rest
    "after the last chord": ([(0, 960, "A5"), (960, 1920, "C")], False),
    "one tick short of the drums' end": ([(0, BAR, "A5"), (BAR, 2 * BAR - 1, "C")], False),
    "one tick into the first bar": ([(1, BAR, "A5"), (BAR, 2 * BAR, "C")], True),
    "between two chords": ([(0, BAR, "A5"), (BAR + 1, 2 * BAR, "C")], True),
}


def spans_of(given):
    return [Span(start, end, parse_chord(name)) for start, end, name in given]


@pytest.mark.parametrize("gap", GAPS)
def test_spans_that_leave_a_tick_of_the_drums_without_a_chord_mean_no_approach_notes_and_a_rate_above_0_is_refused(
        gap):
    """As a rest in a chart does. `bass_line` sees a gap before or between chords as a rest, and writes approach
    notes over one after the last chord, which it cannot see."""
    (given, seen), drums = GAPS[gap], kicks_on(2)
    spans = spans_of(given)
    alone = sum(bass_line([(d.tick, 100) for d in drums], [], spans, PPQ, seed=s).approaches for s in range(30))
    assert (alone == 0) == seen
    lines = [bass_by_rules(drums, drum_map="gm", meters=FOUR, spans=spans, seed=s) for s in range(30)]
    assert [line.approaches for line in lines] == [0] * 30
    assert refusal(lambda: bass_by_rules(drums, drum_map="gm", meters=FOUR, spans=spans, seed=0, approach=0.5)) == (
        NO_APPROACH)


def test_spans_out_of_order_that_reach_the_drums_end_leave_the_approach_rate_as_given():
    spans = spans_of([(BAR, 2 * BAR, "C"), (0, BAR, "A5")])
    lines = [bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=spans, seed=s, approach=0.5)
             for s in range(30)]
    assert sum(line.approaches for line in lines) > 0


def test_no_spans_are_refused_as_no_chords_before_the_approach_rate():
    assert refusal(lambda: bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=[], seed=0, approach=0.5)) == (
        "a bassline needs chords: no chords given")


def test_a_chart_of_rests_over_the_drums_is_refused():
    assert refusal(lambda: by_rules(kicks_on(2), "| - | N.C. | Am |")) == (
        "the chart holds only rests over the 2 bar(s) of drums: a bassline needs a chord")


def test_drums_under_8_ticks_a_quarter_note_are_refused_as_too_coarse():
    coarse = MeterMap(4, ())
    drums = [Note(0, 1, 10, 36, 100), Note(8, 1, 10, 36, 100)]
    for given in ("| Am |", "| " + "Am " * 17 + "|"):
        with pytest.raises(TooFewTicks) as caught:
            by_rules(drums, given, meters=coarse)
        assert str(caught.value) == "a PPQ of 4: the rules need 8 ticks a quarter note or more, a tick to a 32nd"


RATE_ORDER = ("`bass_by_rules(drums, drum_map=, meters=, chart=, seed=)` takes the kicks, and with `snares=True` the "
              "snares, through the drum map, lays a chart read with `rests=True` over the drums' bars (or takes `spans=` "
              "in its place, a tick of the drums' bars they leave without a chord read as a rest), and refuses as the "
              "command does — a chart under which the line would have no note, keyswitches aside, among the rest; drums "
              "under 8 ticks a quarter note raise `bass_rules.TooFewTicks`, a `ValueError`.",
              "Where a chord is given, an approach rate above 0 over a rest can be refused before the drums' PPQ is, "
              "and is refused before the faults `bass_line` refuses in the chords, the seed, the register or the "
              "rate.")
FAULTS = {   # a fault bass_line refuses: (bar 1's spans in place of one A5, bar 1 of a chart, options), over 2 bars of kicks
    "chords that overlap": ([(0, BAR, "A5"), (960, BAR, "C")], None, {}),
    "a chord with no length": ([(0, BAR, "A5"), (BAR, BAR, "C")], None, {}),
    "chords a 32nd apart": ([(0, 120, "A5"), (120, BAR, "C")], "A5 C " * 16, {}),
    "a seed under 0": ([], "A5", {"seed": -1}),
    "a register of 11 notes": ([], "A5", {"register": (40, 50)}),
    "a rate above 1": ([], "A5", {"approach": 1.5}),
}
REACHED = [(path, fault) for fault, (_spans, bar_1, _options) in FAULTS.items() for path in ("chart", "spans")
           if path == "spans" or bar_1 is not None]   # a chart holds neither overlapping chords nor one with no length


def faulty(path, fault, *, rest):
    """A call reaching ``fault``, over the chords as a chart or as spans, with a rest (after the last chord) or not."""
    spans, bar_1, options = FAULTS[fault]
    options = {"seed": 0, "approach": 0.5} | options
    if path == "chart":
        return lambda: by_rules(kicks_on(2), f"| {bar_1} | C {'- ' * rest}|", **options)
    chords = spans_of([*(spans or [(0, BAR, "A5")]), (BAR, 2 * BAR - (960 if rest else 0), "D")])
    return lambda: bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=chords, **options)


def test_the_order_sentence_is_in_the_api_page():
    assert holds(section("docs/api.md", "## Bass"), RATE_ORDER[1], RATE_ORDER[0])


@pytest.mark.parametrize(("path", "fault"), REACHED)
def test_an_approach_rate_over_a_rest_is_refused_before_the_faults_bass_line_refuses(path, fault):
    """Each fault alone gets its own refusal; with a rest after the last chord, the rate is refused first."""
    with pytest.raises(ValueError) as caught:
        faulty(path, fault, rest=False)()
    assert str(caught.value) != NO_APPROACH and (fault != "chords a 32nd apart" or isinstance(caught.value.__cause__,
                                                                                            CloseChords))
    assert refusal(faulty(path, fault, rest=True)) == NO_APPROACH


@pytest.mark.parametrize("path", ["chart", "spans"])
def test_only_a_rate_above_0_is_refused_for_a_rest_and_one_under_0_is_out_of_range(path):
    """A rest after the last chord, or none: a rate under 0 gets the range refusal either way, 0 writes a line, and the
    least rate above 0 is refused for the rest."""
    def call(rest, approach):
        if path == "chart":
            return lambda: by_rules(kicks_on(2), f"| A5 | C {'- ' * rest}|", seed=0, approach=approach)
        chords = spans_of([(0, BAR, "A5"), (BAR, 2 * BAR - (960 if rest else 0), "D")])
        return lambda: bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=chords, seed=0, approach=approach)

    for rest in (False, True):
        assert refusal(call(rest, -0.5)) == "an approach rate of -0.5: 0 to 1"
        assert refusal(call(rest, math.nextafter(0, -1))) == "an approach rate of -4.94066e-324: 0 to 1"
        assert call(rest, 0)().approaches == 0
    assert refusal(call(True, math.nextafter(0, 1))) == NO_APPROACH


@pytest.mark.parametrize("options", [{}, {"seed": -1}, {"register": (40, 50)}, {"approach": 1.5}],
                         ids=["the rate alone", "a seed under 0", "a register of 11 notes", "a rate above 1"])
def test_where_no_chord_is_given_the_rate_over_the_rest_is_not_what_is_refused(options):
    """No spans, and a chart of rests alone, give no chord: each keeps its own refusal ahead of the rate and of the
    faults a chord would have let through."""
    options = {"seed": 0, "approach": 0.5} | options
    assert refusal(lambda: bass_by_rules(kicks_on(2), drum_map="gm", meters=FOUR, spans=[], **options)) == (
        "a bassline needs chords: no chords given")
    assert refusal(lambda: by_rules(kicks_on(2), "| - | N.C. |", **options)) == (
        "the chart holds only rests over the 2 bar(s) of drums: a bassline needs a chord")


@pytest.mark.parametrize("path", ["chart", "spans"])
def test_drums_under_8_ticks_raise_too_few_ticks_and_a_rate_over_a_rest_laid_at_their_ppq_is_refused_first(path):
    coarse, bar = MeterMap(4, ()), 16
    drums = [Note(t, 1, 10, 36, 100) for t in range(0, 2 * bar, 8)]

    def call(rest, approach):
        if path == "chart":
            return lambda: by_rules(drums, "| A5 | C - |" if rest else "| A5 | C |", meters=coarse, approach=approach)
        chords = spans_of([(0, bar, "A5"), (bar, 2 * bar - (4 if rest else 0), "D")])
        return lambda: bass_by_rules(drums, drum_map="gm", meters=coarse, spans=chords, seed=0, approach=approach)

    for rest, approach in ((False, None), (False, 0.5), (True, None), (True, 0)):
        with pytest.raises(TooFewTicks):
            call(rest, approach)()
    assert refusal(call(True, 0.5)) == NO_APPROACH


def test_a_chart_the_drums_ticks_cannot_lay_is_refused_for_their_ppq_before_a_rate_over_its_rest():
    """Bar 1 holds 32 chords, more than the 16 ticks of a bar at 4 ticks a quarter note; bar 2 holds a rest."""
    drums = [Note(t, 1, 10, 36, 100) for t in range(0, 32, 8)]
    with pytest.raises(TooFewTicks):
        by_rules(drums, f"| {'A5 C ' * 16}| C - |", meters=MeterMap(4, ()), approach=0.5)


def test_a_register_reaching_the_bass_maps_keyswitches_is_refused():
    said = "a register from note 20 reaches ezbass's keyswitches (9-20): start it above them"
    assert refusal(lambda: refuse_keyswitch_register((20, 40), EZBASS)) == said
    refuse_keyswitch_register((21, 40), EZBASS)
    refuse_keyswitch_register((0, 40), note_map("gm"))
    assert refusal(lambda: by_rules(kicks_on(1), "| Am |", register=(20, 40), bass_map=EZBASS)) == said


def test_a_mute_is_the_bass_maps_mute_keyswitch():
    drums = [*kicks_on(1, (0,)), drum(960, 38), drum(2880, 38)]
    mute = EZBASS.find("keyswitch repeat loud mute")
    assert by_rules(drums, "| Am |", bass_map=EZBASS, mute=True) == bass_line([(0, 100)], [960, 2880],
                                                                              chart_spans(rests("| Am |"), FOUR, 1),
                                                                              PPQ, seed=4, mute=mute)
    said = "a mute needs a bass map with a mute keyswitch, such as ezbass"
    assert refusal(lambda: by_rules(drums, "| Am |", mute=True)) == said
    without = replace(EZBASS, notes={n: row for n, row in EZBASS.notes.items() if n != mute})
    assert without.find("keyswitch repeat loud mute") is None and without.is_keyswitch(16)
    assert refusal(lambda: by_rules(drums, "| Am |", bass_map=without, mute=True)) == said


def test_a_chart_under_which_no_kick_falls_inside_a_chord_is_refused():
    first_halves = kicks_on(2, (0, 960))
    assert refusal(lambda: by_rules(first_halves, "| - Am |")) == EMPTY
    with_snares = [*first_halves, drum(480, 38)]
    assert refusal(lambda: by_rules(with_snares, "| - Am |", snares=True)) == (
        "no kick or snare falls inside a chord: the bassline would have no notes")
    by_rules([*first_halves, drum(2880, 38)], "| - Am |", snares=True)


def test_a_line_of_mutes_alone_is_refused():
    drums = [*kicks_on(1, (0, 960)), drum(2880, 38)]
    assert refusal(lambda: by_rules(drums, "| - Am |", bass_map=EZBASS, mute=True)) == EMPTY


def test_the_chords_come_as_a_chart_or_as_spans_and_the_drums_hold_notes():
    spans = chart_spans(rests("| Am |"), FOUR, 1)
    assert refusal(lambda: bass_by_rules(kicks_on(1), drum_map="gm", meters=FOUR, chart=rests("| Am |"), spans=spans,
                                         seed=0)) == "a bassline by rules takes a chart or spans, not both"
    assert refusal(lambda: bass_by_rules(kicks_on(1), drum_map="gm", meters=FOUR, seed=0)) == (
        "a bassline by rules needs a chart or spans")
    assert refusal(lambda: by_rules([], "| Am |")) == "no drum notes to play a bassline over"


DENSE = "| " + "Am " * 33 + "|"
ORDER = {
    "a chart that cannot be laid before the register": (
        dict(given=DENSE, register=(20, 40), bass_map=EZBASS, meters=MeterMap(8, ())), "bar 1 of the chart holds 33 chords"),
    "the register before the drum map": (
        dict(given="| Am |", register=(20, 40), bass_map=EZBASS, drum_map="ezbass"), "a register from note 20"),
    "the drum map before a chart of rests": (dict(given="| - |", drum_map="ezbass"), "ezbass is a bass map"),
    "a chart of rests before the approach rate": (dict(given="| - |", approach=0.5), "the chart holds only rests"),
    "the approach rate before too few ticks": (
        dict(given="| Am - |", approach=0.5, meters=MeterMap(4, ())), NO_APPROACH),
    "too few ticks before the rules' own refusals": (
        dict(given="| Am |", register=(30, 35), meters=MeterMap(4, ())), "a PPQ of 4"),
    "the rules' own refusals before an empty line": (dict(given="| - Am |", register=(30, 35)), "a register of 30-35"),
}


@pytest.mark.parametrize("case", ORDER)
def test_of_two_refusals_one_input_reaches_the_earlier_answers(case):
    options, said = ORDER[case]
    meters = options.pop("meters", FOUR)
    scale = meters.ppq / PPQ
    drums = [Note(round(d.tick * scale), 1, 10, d.pitch, 100) for d in kicks_on(1, (0, 960))]
    given = options.pop("given")
    got = refusal(lambda: bass_by_rules(drums, drum_map=options.pop("drum_map", "gm"), meters=meters,
                                        chart=rests(given), seed=0, **options))
    assert got.startswith(said), got
