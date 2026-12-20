"""`compare`: where two songs' notes differ, on songs the test builds."""

import pytest

from groovebin.compare import Changed, Difference, TrackDifference, compare
from groovebin.events import Note
from groovebin.song import Part, Song


def song(notes, events=(), ppq=480, end=None):
    return Song(ppq, 0, (Part(ppq, notes, events, end=end),))


def two_tracks(first, second, ppq=480):
    return Song(ppq, 1, (Part(ppq, first), Part(ppq, second)))


KICK = Note(0, 120, 1, 36, 100)


def test_a_song_compared_with_itself_is_the_same():
    s = song((KICK, Note(480, 60, 2, 38, 90, 64)))
    assert compare(s, s).same and compare(s, s) == Difference(None, None, None, (), (), ())


@pytest.mark.parametrize(("second", "fields"), [
    (Note(0, 120, 1, 36, 110), ("velocity",)),
    (Note(0, 60, 1, 36, 100), ("length",)),
    (Note(0, 120, 1, 36, 100, 64), ("off_velocity",)),
    (Note(0, 60, 1, 36, 110, 0), ("length", "velocity", "off_velocity")),
])
def test_a_changed_velocity_length_or_note_off_velocity_is_one_changed_note_naming_its_fields(second, fields):
    d = compare(song((KICK,)), song((second,)))
    assert d.tracks == (TrackDifference(1, 1, changed=(Changed(KICK, second, fields),)),)
    assert not d.same


@pytest.mark.parametrize("second", [Note(1, 120, 1, 36, 100), Note(0, 120, 2, 36, 100), Note(0, 120, 1, 38, 100)])
def test_a_note_at_another_tick_channel_or_pitch_is_only_in_its_own_song(second):
    d = compare(song((KICK,)), song((second,)))
    assert d.tracks == (TrackDifference(1, 1, only_first=(KICK,), only_second=(second,)),)


def test_notes_sharing_a_key_pair_the_equal_ones_first():
    a, b = Note(0, 10, 1, 36, 100), Note(0, 20, 1, 36, 50)
    c = Note(0, 30, 1, 36, 1)
    d = compare(song((a, b)), song((b, c)))
    assert d.tracks == (TrackDifference(1, 2, changed=(Changed(a, c, ("length", "velocity")),)),)
    extra = Note(0, 40, 1, 36, 2)
    d = compare(song((a, b)), song((b, c, extra)))
    assert d.tracks[0].changed == (Changed(a, c, ("length", "velocity")),)
    assert d.tracks[0].only_second == (extra,) and d.tracks[0].only_first == ()


def test_notes_sharing_a_key_pair_the_rest_by_length_velocity_and_note_off_velocity():
    first = (Note(0, 20, 1, 36, 5), Note(0, 10, 1, 36, 9, 3), Note(0, 10, 1, 36, 9))
    second = (Note(0, 21, 1, 36, 5), Note(0, 10, 1, 36, 8, 3), Note(0, 10, 1, 36, 8))
    d = compare(song(first), song(second))
    assert d.tracks[0].changed == (Changed(first[1], second[1], ("velocity",)),
                                   Changed(first[2], second[2], ("velocity",)),
                                   Changed(first[0], second[0], ("length",)))


def test_the_same_music_at_two_ppqs_differs_in_ppq_alone():
    a = song((Note(35, 120, 1, 36, 100), Note(480, 480, 1, 38, 90)), ppq=480)
    b = song((Note(7, 24, 1, 36, 100), Note(96, 96, 1, 38, 90)), ppq=96)
    d = compare(a, b)
    assert d.ppq == (480, 96) and d.tracks == () and not d.same
    assert d.format is None and d.track_count is None


def test_a_length_at_two_ppqs_is_compared_in_quarter_notes():
    d = compare(song((Note(0, 120, 1, 36, 100),), ppq=480), song((Note(0, 48, 1, 36, 100),), ppq=96))
    assert d.tracks[0].changed[0].fields == ("length",)


def test_format_and_track_count_are_compared_and_a_track_one_song_lacks_is_named():
    a = song((KICK,))
    b = two_tracks((KICK,), (KICK,))
    d = compare(a, b)
    assert (d.format, d.ppq, d.track_count) == ((0, 1), None, (1, 2))
    assert d.only_second == (2,) and d.only_first == () and d.tracks == ()
    assert compare(b, a).only_first == (2,)


def test_tracks_limits_the_tracks_compared_and_never_the_header():
    a = two_tracks((KICK,), (KICK,))
    b = two_tracks((Note(0, 120, 1, 36, 1),), (KICK,))
    assert compare(a, b, tracks=[2]).tracks == () and compare(a, b, tracks=[2]).same
    assert [t.number for t in compare(a, b, tracks=[1]).tracks] == [1]
    c = two_tracks((KICK,), (KICK,), ppq=96)
    assert compare(a, c, tracks=[2]).ppq == (480, 96)
    one = song((KICK,))
    d = compare(one, a, tracks=[1])
    assert (d.format, d.track_count, d.only_second, d.tracks) == ((0, 1), (1, 2), (), ())
    assert compare(one, a, tracks=[2]).only_second == (2,)


@pytest.mark.parametrize("number", [3, 0, -1])
def test_a_track_neither_song_holds_is_refused(number):
    a = two_tracks((KICK,), (KICK,))
    with pytest.raises(ValueError, match=rf"^track {number} is in neither song: they hold 2 and 2 track\(s\)$"):
        compare(a, a, tracks=[number])


def test_the_count_of_notes_is_the_first_songs():
    d = compare(song((KICK, Note(480, 10, 1, 38, 50))), song((Note(0, 120, 1, 36, 1),)))
    assert d.tracks[0].notes == 2


def test_notes_left_at_a_key_pair_with_no_note_off_velocity_before_one_of_0():
    first = (Note(0, 10, 1, 36, 9, 0), Note(0, 10, 1, 36, 9))
    second = Note(0, 10, 1, 36, 9, 5)
    d = compare(song(first), song((second,)))
    assert d.tracks[0].changed == (Changed(first[1], second, ("off_velocity",)),)
    assert d.tracks[0].only_first == (first[0],)


def test_no_tracks_compares_none_and_the_header_all_the_same():
    a, b = two_tracks((KICK,), (KICK,)), two_tracks((Note(0, 120, 1, 36, 1),), (KICK,), ppq=96)
    d = compare(a, b, tracks=[])
    assert d.tracks == () and d.ppq == (480, 96)


def test_a_track_count_that_differs_is_a_difference_when_no_track_compared_differs():
    d = compare(song((KICK,)), two_tracks((KICK,), (KICK,)), tracks=[1])
    assert d.format is not None and not d.same
    d = compare(Song(480, 1, (Part(480, (KICK,)),)), two_tracks((KICK,), (KICK,)), tracks=[1])
    assert (d.format, d.track_count, d.tracks, d.only_second) == (None, (1, 2), (), ()) and not d.same
