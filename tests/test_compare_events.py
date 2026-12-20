"""`compare`: other events, their order at one tick, notes of one key in another order, and a track's end."""

import pytest

from groovebin.compare import compare
from groovebin.events import Event, Note
from groovebin.song import Part, Song

TEMPO = Event(0, b"\xff\x51\x03\x07\xa1\x20")
SLOWER = Event(0, b"\xff\x51\x03\x09\x27\xc0")
BANK = Event(480, b"\xb0\x00\x01")
FINE = Event(480, b"\xb0\x20\x00")
PROGRAM = Event(480, b"\xc0\x05")
NAME = Event(480, b"\xff\x03\x03Kit")


def song(events=(), notes=(), ppq=480, end=None):
    return Song(ppq, 0, (Part(ppq, notes, events, end=end),))


def track(d):
    assert [t.number for t in d.tracks] == [1]
    return d.tracks[0]


def test_an_event_one_song_lacks_is_only_in_the_other():
    d = compare(song((BANK,)), song((TEMPO, BANK)))
    assert track(d).events_only_second == (TEMPO,) and track(d).events_only_first == ()
    assert track(d).reordered == ()


def test_a_changed_event_is_one_removed_and_one_added():
    d = compare(song((TEMPO,)), song((SLOWER,)))
    assert (track(d).events_only_first, track(d).events_only_second) == ((TEMPO,), (SLOWER,))


def test_an_event_held_twice_against_once_is_surplus_once():
    d = compare(song((BANK, FINE, BANK)), song((BANK, FINE)))
    assert track(d).events_only_first == (BANK,) and track(d).events_only_second == ()
    assert track(d).reordered == ()


def test_two_controllers_at_one_tick_in_another_order_are_reordered_and_nothing_else():
    d = compare(song((BANK, FINE)), song((FINE, BANK)))
    assert track(d).reordered == (480,)
    assert track(d).events_only_first == () and track(d).events_only_second == ()


def test_an_event_added_between_two_is_surplus_and_the_two_left_are_in_order():
    d = compare(song((BANK, FINE)), song((BANK, Event(480, b"\xb0\x07\x64"), FINE)))
    assert track(d).events_only_second == (Event(480, b"\xb0\x07\x64"),) and track(d).reordered == ()


def test_the_order_left_once_the_surplus_is_out_is_what_is_reordered():
    d = compare(song((BANK, FINE, NAME)), song((FINE, BANK)))
    assert track(d).events_only_first == (NAME,) and track(d).reordered == (480,)


def test_events_of_different_kinds_at_one_tick_are_never_reordered():
    assert compare(song((PROGRAM, BANK)), song((BANK, PROGRAM))).same


def test_notes_of_one_tick_pitch_and_length_in_another_order_are_reordered_and_nothing_else():
    one, two = Note(240, 60, 1, 36, 100), Note(240, 60, 2, 36, 90)
    a, b = song(notes=(one, two)), song(notes=(two, one))
    assert a != b
    d = compare(a, b)
    assert track(d).notes_reordered == (240,) and not d.same and track(d).reordered == ()
    assert track(d).changed == () and track(d).only_first == () and track(d).only_second == ()


def test_the_second_and_fourth_of_four_events_swapped_are_another_order():
    """Every event of the tick is compared in its place, not every other one."""
    volume, pan = Event(480, b"\xb0\x07\x64"), Event(480, b"\xb0\x0a\x40")
    d = compare(song((BANK, FINE, volume, pan)), song((BANK, pan, volume, FINE)))
    assert not d.same
    assert track(d).reordered == (480,) and track(d).events_only_first == track(d).events_only_second == ()


def test_notes_left_in_order_once_the_changed_ones_are_out_are_not_reordered():
    one, two = Note(240, 60, 1, 36, 100), Note(240, 60, 2, 36, 90)
    d = compare(song(notes=(one, two)), song(notes=(two, Note(240, 60, 1, 36, 101))))
    assert track(d).notes_reordered == () and len(track(d).changed) == 1


def test_an_end_that_differs_is_given_and_one_that_is_the_same_musical_time_is_not():
    assert track(compare(song(end=1920), song(end=3840))).end == (1920, 3840)
    d = compare(song(end=1920, ppq=480), song(end=384, ppq=96))
    assert d.tracks == () and d.ppq == (480, 96)
    assert track(compare(song(end=None), song(end=1920))).end == (None, 1920)
    assert track(compare(song(end=1920), song(end=None))).end == (1920, None)


def test_events_at_the_same_musical_position_in_two_ppqs_are_the_same():
    d = compare(song((Event(480, b"\xb0\x00\x01"),), ppq=480), song((Event(96, b"\xb0\x00\x01"),), ppq=96))
    assert d.tracks == ()


PAIRS = [
    (song((BANK,)), song((TEMPO, BANK))),
    (song((TEMPO,)), song((SLOWER,))),
    (song((BANK, FINE, BANK)), song((BANK, FINE))),
    (song((BANK, FINE)), song((FINE, BANK))),
    (song((PROGRAM, BANK)), song((BANK, PROGRAM))),
    (song(notes=(Note(0, 1, 1, 36, 9), Note(0, 1, 2, 36, 9))), song(notes=(Note(0, 1, 2, 36, 9), Note(0, 1, 1, 36, 9)))),
    (song(end=1920), song(end=3840)),
    (song(end=None), song(end=0)),
    (song((TEMPO,), end=5), song((TEMPO,), end=5)),
]


@pytest.mark.parametrize(("a", "b"), PAIRS)
def test_same_is_whether_the_songs_are_equal(a, b):
    assert compare(a, b).same == (a == b)
