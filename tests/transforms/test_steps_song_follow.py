"""transforms.steps.transform_song with a follow step: the chart given or read from the notes, the bars it
is laid over, and what follow could not keep, each count in its own place."""

import pytest

from groovebin.events import Event, Note
from groovebin.harmony import chart
from groovebin.maps import note_map
from groovebin.song import Part, Song
from groovebin.timing import MeterMap
from groovebin.transforms import laid, parse_steps, transform_song

PPQ, BAR = 480, 1920
FOUR = MeterMap(PPQ, ())
EZBASS = note_map("ezbass")
C_MAJOR = [Note(k * 240, 240, 1, p, 80) for k, p in enumerate((48, 50, 52, 53, 55, 57, 59, 60))]


def note(tick, pitch, length=240, velocity=80):
    return Note(tick, length, 1, pitch, velocity)


def steps(*given):
    return parse_steps(list(given), ppq=PPQ)


def song(*parts):
    return Song(PPQ, 1, tuple(parts))


FOLLOW = steps(("preset", "follow=| C | G |"))


def test_follow_reads_the_chart_given_laid_to_the_end_of_the_songs_last_note():
    line, longer = Part(PPQ, [note(0, 45, length=BAR)]), Part(PPQ, [note(2 * BAR, 36, length=BAR)])
    got = transform_song(song(line, longer), FOLLOW, tracks=[0], chords="| Am | F |")
    assert got.chart == chart("| Am | F |")
    assert got.chords == laid(chart("| Am | F |"), FOUR, 3 * BAR) and got.bars == 3


def test_with_no_chart_given_follow_reads_the_chords_from_the_transformed_tracks_notes_but_not_a_keyswitch():
    line = Part(PPQ, [note(0, 45, length=BAR // 2), note(0, 16, length=BAR), note(BAR, 41, length=BAR)])
    longer = Part(PPQ, [note(2 * BAR, 40, length=BAR)])
    got = transform_song(song(line, longer), FOLLOW, tracks=[0], bass_map=EZBASS)
    assert got.chart is None and got.bars == 3
    assert [(s.start, s.end, str(s.chord)) for s in got.chords] == [(0, BAR, "A5"), (BAR, 3 * BAR, "F5")]


def test_no_follow_step_reads_no_chords():
    got = transform_song(song(Part(PPQ, C_MAJOR)), steps(("op", "add:pitch=2")), tracks=[0], chords="| Am |")
    assert (got.chords, got.chart, got.bars, got.kept) == (None, None, 0, (0, 0, 0, 0))


def test_what_follow_could_not_keep_is_summed_over_the_tracks():
    line = Part(PPQ, [note(0, 45, length=2 * BAR), note(BAR - 40, 41, length=BAR)])
    one = transform_song(song(line), FOLLOW, tracks=[0], chords="| Am | F |").kept
    assert one != (0, 0, 0, 0)
    assert transform_song(song(line, line), FOLLOW, tracks=[0, 1], chords="| Am | F |").kept == tuple(2 * k for k in one)


def test_bass_false_follows_a_slash_chord_by_its_root():
    line = song(Part(PPQ, [note(0, 45, length=BAR)]))
    to_c_over_e = steps(("preset", "follow=| C/E |"))
    assert [n.pitch % 12 for n in transform_song(line, to_c_over_e, tracks=[0], chords="| Am |").song.tracks[0].notes] == [4]
    assert [n.pitch % 12 for n in transform_song(line, to_c_over_e, tracks=[0], chords="| Am |",
                                                 bass=False).song.tracks[0].notes] == [0]


def test_follow_with_no_notes_to_read_chords_from_is_refused():
    with pytest.raises(ValueError) as caught:
        transform_song(song(Part(PPQ, [note(0, 16)]), Part(PPQ, [note(0, 45)])), FOLLOW, tracks=[0], bass_map=EZBASS)
    assert str(caught.value) == "no chords to read from the notes: give --chords"


def test_chords_given_as_empty_text_are_chords_given_and_refused_where_the_notes_hold_chords_to_read():
    line = song(Part(PPQ, C_MAJOR))
    assert transform_song(line, FOLLOW, tracks=[0]).chords
    with pytest.raises(ValueError) as caught:
        transform_song(line, FOLLOW, tracks=[0], chords="")
    assert str(caught.value) == '--chords: a chart with no chords: give chords, e.g. "Am F C G" or "| Am | F G |"'


def test_a_last_note_ending_at_tick_1_fills_one_bar_when_a_bar_is_one_tick():
    """At PPQ 1 a 1/4 bar is one tick, so a note ending at tick 1 sounds in bar 1 alone and one ending at 2 in bar 2."""
    one_tick_bars = Event(0, bytes([0xFF, 0x58, 4, 1, 2, 24, 8]))
    for length, bars in ((1, 1), (2, 2)):
        line = Song(1, 1, (Part(1, [Note(0, length, 1, 45, 80)], [one_tick_bars]),))
        assert transform_song(line, parse_steps([("preset", "follow=| C |")], ppq=1), tracks=[0],
                              chords="| Am |").bars == bars


def test_follows_bars_run_to_the_bar_the_songs_last_note_ends_in():
    """A note one bar long ends in bar 1; one tick longer, it sounds in bar 2. With a chart given and with the chords
    read from the notes."""
    for length, bars in ((BAR, 1), (BAR + 1, 2)):
        line = song(Part(PPQ, [note(0, 45, length=length)]))
        assert [transform_song(line, FOLLOW, tracks=[0], chords=given).bars for given in ("| Am | F |", None)] == [
            bars, bars]


@pytest.mark.parametrize(("notes", "source", "target", "kit", "kept"), [
    ([note(BAR - 60, 60, length=30), note(BAR, 67)], "| C | G |", "| C | F |", None, (1, 0, 0, 0)),
    ([note(BAR - 480, 60, length=2 * BAR), Note(BAR - 480, 2 * BAR, 2, 64, 80)], "| C | C | C |", "| C | F | Am |", None,
     (0, 1, 0, 0)),
    ([note(0, 63), note(0, 64), Note(0, 240, 2, 64, 80)], "| C |", "| Am |", None, (0, 0, 1, 0)),
    ([note(0, 60)], "| C |", "| F |", EZBASS, (0, 0, 0, 1)),
], ids=["anticipated", "ringing", "doubled", "folded"])
def test_each_of_follows_four_counts_comes_back_in_its_own_place(notes, source, target, kit, kept):
    """Each input makes one count alone: a note a 32nd before a change, a note held into a chord it is not in, two
    notes of one start and channel landing on one pitch, and a note the move takes out of EZbass's register."""
    got = transform_song(song(Part(PPQ, notes)), steps(("preset", f"follow={target}")), tracks=[0], chords=source,
                         bass_map=kit)
    assert got.kept == kept
