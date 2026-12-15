import itertools

import pytest
from doc_sentences import CHANGELOG_0_12_0, holds, section

from groovebin.harmony import (QUALITIES, Chord, chart, chart_spans, into_register, note_number, parse_chord, pitch_class, pitch_name,
                               refuse_narrow,
                               revoice)
from groovebin.timing import MeterMap

CHORDS = {
    "C": Chord(0, "maj"), "Am": Chord(9, "min"), "F#m7": Chord(6, "min7"), "Bb7": Chord(10, "7"),
    "Ebmaj7": Chord(3, "maj7"), "Bm7b5": Chord(11, "m7b5"), "Gdim": Chord(7, "dim"), "Gdim7": Chord(7, "dim7"),
    "Caug": Chord(0, "aug"), "Dsus4": Chord(2, "sus4"), "Dsus2": Chord(2, "sus2"), "A6": Chord(9, "6"),
    "Am6": Chord(9, "min6"), "E5": Chord(4, "5"), "C/G": Chord(0, "maj", 7), "Am7/G": Chord(9, "min7", 7),
}


@pytest.mark.parametrize(("text", "chord"), CHORDS.items())
def test_symbols_read_and_write_back(text, chord):
    assert parse_chord(text) == chord
    assert str(chord) == text


@pytest.mark.parametrize(("text", "chord"), [("Amin", Chord(9, "min")), ("A-", Chord(9, "min")),
                                             ("Cmaj", Chord(0, "maj")), ("Db", Chord(1, "maj")),
                                             ("C#", Chord(1, "maj")), ("Gb/Bb", Chord(6, "maj", 10)),
                                             ("CM7", Chord(0, "maj7")), ("Cø", Chord(0, "m7b5")),
                                             ("C°", Chord(0, "dim")), ("C+", Chord(0, "aug")), (" am ", Chord(9, "min"))])
def test_other_spellings(text, chord):
    assert parse_chord(text) == chord


@pytest.mark.parametrize("bad", ["", "H", "Cx", "C/", "C/H", "Am/7", "C##"])
def test_a_symbol_that_is_not_a_chord_is_refused(bad):
    with pytest.raises(ValueError, match="not a chord symbol"):
        parse_chord(bad)


def test_every_quality_spells_its_tones_up_from_the_root():
    spelled = {name: parse_chord(name).tones for name in
               ("C", "Cm", "Cdim", "Caug", "Csus2", "Csus4", "C5", "C6", "Cm6", "C7", "Cmaj7", "Cm7", "Cm7b5", "Cdim7")}
    assert {parse_chord(name).quality for name in spelled} == set(QUALITIES)
    assert spelled == {"C": (0, 4, 7), "Cm": (0, 3, 7), "Cdim": (0, 3, 6), "Caug": (0, 4, 8), "Csus2": (0, 2, 7),
                       "Csus4": (0, 5, 7), "C5": (0, 7), "C6": (0, 4, 7, 9), "Cm6": (0, 3, 7, 9), "C7": (0, 4, 7, 10),
                       "Cmaj7": (0, 4, 7, 11), "Cm7": (0, 3, 7, 10), "Cm7b5": (0, 3, 6, 10), "Cdim7": (0, 3, 6, 9)}


def test_tones_and_the_lowest_note():
    assert Chord(9, "min7").tones == (9, 0, 4, 7)
    assert Chord(0, "maj", 7).tones == (0, 4, 7)
    assert (Chord(0, "maj", 7).lowest, Chord(9, "min").lowest) == (7, 9)
    assert Chord(9, "min").third == 0 and Chord(0, "maj").third == 4 and Chord(2, "sus4").third is None
    assert Chord(9, "min").fifth == 4 and Chord(7, "dim").fifth == 1


def test_pitch_classes_and_names():
    assert [pitch_class(p) for p in ("C", "c#", "Db", "B", "Cb", "E#")] == [0, 1, 1, 11, 11, 5]
    assert [pitch_name(p) for p in (0, 1, 10, 40)] == ["C", "C#", "A#", "E"]
    assert str(Chord(10, "7")) == "Bb7" and str(Chord(1, "maj")) == "Db"


def test_a_chart_is_bars_of_evenly_split_chords():
    assert chart("| Am | F G | % | C |") == [(Chord(9, "min"),), (Chord(5, "maj"), Chord(7, "maj")),
                                          (Chord(5, "maj"), Chord(7, "maj")), (Chord(0, "maj"),)]


def test_a_chart_without_bar_lines_is_a_chord_a_bar():
    assert chart("Am F C G") == [(Chord(9, "min"),), (Chord(5, "maj"),), (Chord(0, "maj"),), (Chord(7, "maj"),)]


def test_a_chart_needs_a_chord_and_a_repeat_needs_a_bar_before_it():
    for bad, message in (("", "no chords"), ("| |", "an empty bar"), ("% Am", "nothing to repeat"),
                         ("| Am | X |", "not a chord symbol")):
        with pytest.raises(ValueError, match=message):
            chart(bad)


def test_the_seventh_is_a_sevenths_and_not_a_sixths():
    assert [Chord(0, q).seventh for q in ("7", "maj7", "min7", "m7b5", "dim7", "6", "maj")] == [10, 11, 10, 10, 9, None, None]



AM, F, C_OVER_G = Chord(9, "min"), Chord(5, "maj"), Chord(0, "maj", 7)


@pytest.mark.parametrize(("pitch", "source", "target", "expected"), [
    (45, AM, F, 41),
    (40, AM, F, 36),
    (48, AM, F, 45),
    (45, AM, C_OVER_G, 43),
    (41, Chord(7, "7"), Chord(0, "7"), 46),
    (41, Chord(7, "7"), Chord(0, "maj7"), 47),
    (47, AM, F, 43),
])
def test_revoice_moves_a_note_from_its_chord_to_another(pitch, source, target, expected):
    """The bass note goes to the new bass note, a third, fifth or seventh to the new chord's own, anything else
    moves with the root; the octave keeps the line's contour, moved the shorter way."""
    assert revoice(pitch, source, target) == expected


def test_with_own_tones_only_the_chords_own_third_fifth_and_seventh_take_the_targets():
    c, a, c7, g7 = Chord(0, "maj"), Chord(9, "maj"), Chord(0, "7"), Chord(7, "7")
    assert [revoice(p, c, a, own_tones=True) for p in (64, 63, 67, 66)] == [61, 60, 64, 63]
    assert [revoice(p, c7, g7, own_tones=True) for p in (70, 71)] == [65, 66]
    assert [revoice(p, c, c, own_tones=True) for p in range(48, 72)] == list(range(48, 72))
    assert revoice(63, c, a) == 61
    assert revoice(70, c7, Chord(7, "maj7"), own_tones=True) == 66
    assert revoice(66, Chord(0, "dim"), Chord(7, "maj"), own_tones=True) == 62
    assert revoice(68, Chord(0, "aug"), Chord(9, "min"), own_tones=True) == 64
    power, sus = Chord(0, "5"), Chord(0, "sus4")
    assert [revoice(p, power, Chord(9, "min"), own_tones=True) for p in (63, 64)] == [60, 60]
    assert revoice(64, sus, Chord(9, "min"), own_tones=True) == 60 and revoice(64, power, power, own_tones=True) == 64


@pytest.mark.parametrize(("name", "number"), [("Cb1", 23), ("B#0", 24), ("Cb4", 59), ("B#3", 60), ("B1", 35),
                                              ("C1", 24), ("Bb0", 22), ("E1", 28)])
def test_a_note_name_across_the_octave_line_keeps_its_octave(name, number):
    assert note_number(name) == number


@pytest.mark.parametrize("text", ["٣٦", "²", "E١", "C²"])
def test_a_note_takes_ascii_digits_only(text):
    with pytest.raises(ValueError, match="is not a note: a name with its octave"):
        note_number(text)


def test_a_note_number_out_of_range_is_refused():
    with pytest.raises(ValueError, match="C10 is note 132, not 0-127"):
        note_number("C10")


def test_a_chart_takes_rests_only_when_asked():
    am = parse_chord("Am")
    assert chart("| Am - | N.C. | % |", rests=True) == [(am, None), (None,), (None,)]
    for text in ("| Am - |", "Am N.C."):
        with pytest.raises(ValueError, match="a rest"):
            chart(text)


def test_a_rest_leaves_a_gap_between_spans():
    four = MeterMap(960, ((0, 4, 4),))
    spans = chart_spans(chart("| Am - | - F |", rests=True), four, 2)
    assert [(s.start, s.end, str(s.chord)) for s in spans] == [(0, 1920, "Am"), (3840 + 1920, 7680, "F")]


@pytest.mark.parametrize(("pitch", "register", "moved"), [
    (40, (28, 50), 40), (28, (28, 50), 28), (50, (28, 50), 50),        # inside, and on each end
    (27, (28, 50), 39), (3, (28, 50), 39), (51, (28, 50), 39), (75, (28, 50), 39),
])
def test_a_pitch_moves_by_octaves_up_into_a_register_then_down_into_it(pitch, register, moved):
    assert into_register(pitch, register) == moved


INTO_REGISTER = ("`into_register(pitch, register)` moves a pitch by octaves into `register`, a (low, high) pair, and "
                 "leaves one already inside where it is; a register that holds fewer than 12 notes, or is upside "
                 "down, is refused, as `refuse_narrow(register)` refuses it.")
INTO_REGISTER_CHANGE = ("`harmony.into_register`: a pitch moved by octaves into a register, and `harmony.refuse_narrow`, "
                        "the refusal of a register that holds fewer than 12 notes or is upside down, which it "
                        "makes; "
                        "`transforms.theory.no_hold`, the `Hold` that keeps no pitch, the `hold` default of "
                        "`scale_quantize`, `diatonic`, `change_key` and `follow`.")


def test_the_into_register_sentences_are_in_the_api_page_and_the_changelog():
    assert holds(section("docs/api.md", "## Harmony"), INTO_REGISTER)
    assert holds(section(*CHANGELOG_0_12_0), INTO_REGISTER_CHANGE)


EDGES = (*range(0, 15), *range(40, 55), *range(113, 128))


def test_a_pitch_ends_inside_a_register_of_12_notes_or_more_and_a_smaller_or_upside_down_one_is_refused():
    """Every pitch 0-127 into every register whose ends are each 0-14, 40-54 or 113-127: each count of notes from none
    (upside down) through 11 to 12 and more, at both ends of the MIDI range. A register holds its two ends."""
    reached = set()
    for pitch, low, high in itertools.product(range(128), EDGES, EDGES):
        held = len(range(low, high + 1))
        if held < 12:
            with pytest.raises(ValueError) as caught:
                into_register(pitch, (low, high))
            assert str(caught.value) == (f"a register of {low}-{high} is upside down: its low note is above its high note"
                                         if high < low else
                                         f"a register of {low}-{high}: a register holds 12 notes or more")
            reached.add("upside down" if high < low else "under 12 notes")
            continue
        got = into_register(pitch, (low, high))
        assert got % 12 == pitch % 12 and low <= got <= high
        assert got == pitch or not low <= pitch <= high
        reached.add("inside" if got == pitch else "from above" if pitch > high else "from below")
        reached.add("12 notes exactly" if held == 12 else "more")
    assert reached == {"upside down", "under 12 notes", "inside", "from above", "from below", "12 notes exactly", "more"}


@pytest.mark.parametrize(("register", "said"), [
    ((40, 50), "a register of 40-50: a register holds 12 notes or more"),
    ((40, 40), "a register of 40-40: a register holds 12 notes or more"),
    ((-5, 5), "a register of -5-5: a register holds 12 notes or more"),
    ((41, 40), "a register of 41-40 is upside down: its low note is above its high note"),
    ((50, 40), "a register of 50-40 is upside down: its low note is above its high note"),
    ((127, 0), "a register of 127-0 is upside down: its low note is above its high note"),
])
def test_refuse_narrow_refuses_a_register_of_fewer_than_12_notes_or_upside_down(register, said):
    with pytest.raises(ValueError) as caught:
        refuse_narrow(register)
    assert str(caught.value) == said
    refuse_narrow((40, 51))
