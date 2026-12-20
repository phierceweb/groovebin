"""The lines and the JSON record of a comparison, on songs the test builds."""

import pytest

from groovebin._views_diff import difference_lines, difference_record, event_text, same_line
from groovebin.compare import compare
from groovebin.events import Event, Note
from groovebin.song import Part, Song

TEMPO = Event(0, b"\xff\x51\x03\x07\xa1\x20")
FOUR = Event(0, b"\xff\x58\x04\x04\x02\x18\x08")
KIT = Event(0, b"\xff\x03\x03Kit")
KICK_NOTE = Note(0, 120, 1, 36, 100)
HEAD = "a.mid -> b.mid: "


def one(notes=(), events=(), ppq=480, end=None, fmt=0):
    return Song(ppq, fmt, (Part(ppq, notes, events, end=end),))


def lines(a, b, map_name=None, tracks=None):
    return difference_lines("a.mid", "b.mid", a, b, compare(a, b, tracks=tracks), map_name)


def test_a_velocity_change_reads_on_one_line_under_its_track_and_the_counts():
    conductor = Part(480, (), (TEMPO,))
    a = Song(480, 1, (conductor, Part(480, (Note(0, 120, 10, 36, 100), Note(480, 120, 10, 38, 90)), (KIT,))))
    b = Song(480, 1, (conductor, Part(480, (Note(0, 120, 10, 36, 110), Note(480, 120, 10, 38, 90)), (KIT,))))
    assert lines(a, b, "gm") == [
        HEAD + "1 note(s) changed, 0 only in the first, 0 only in the second, 0 other event(s) differ",
        "track 2 'Kit': 1 of 2 note(s) changed (1 velocity)",
        "  ~ bar    1.000  ch 10  note  36  vel 100 -> 110  Bass Drum 1"]


def test_each_changed_field_reads_on_the_changed_line_and_in_the_track_counts():
    a = one((Note(0, 120, 1, 36, 100), Note(0, 120, 1, 38, 100, 64), Note(0, 120, 1, 40, 100)))
    b = one((Note(0, 60, 1, 36, 101, 5), Note(0, 120, 1, 38, 100), Note(0, 120, 1, 40, 100)))
    assert lines(a, b) == [
        HEAD + "2 note(s) changed, 0 only in the first, 0 only in the second, 0 other event(s) differ",
        "track 1: 2 of 3 note(s) changed (1 velocity, 1 length, 2 note-off velocity)",
        "  ~ bar    1.000  ch  1  note  36  vel 100 -> 101  len 120 -> 60  off vel - -> 5",
        "  ~ bar    1.000  ch  1  note  38  off vel 64 -> -"]


def test_a_note_in_one_file_only_is_a_minus_or_a_plus_line_the_firsts_before_the_seconds():
    a = one((Note(0, 120, 1, 36, 100), Note(480, 60, 1, 79, 121)))
    b = one((Note(0, 120, 1, 36, 100), Note(480, 60, 1, 57, 121), Note(960, 60, 1, 40, 80)))
    assert lines(a, b) == [
        HEAD + "0 note(s) changed, 1 only in the first, 2 only in the second, 0 other event(s) differ",
        "track 1: 1 only in the first, 2 only in the second",
        "  - bar    1.250  ch  1  note  79  vel 121  len     60",
        "  + bar    1.250  ch  1  note  57  vel 121  len     60",
        "  + bar    1.500  ch  1  note  40  vel  80  len     60"]


def test_a_tempo_change_is_a_minus_and_a_plus_line_and_counts_two_other_events():
    slower = Event(0, b"\xff\x51\x03\x09\x27\xc0")
    assert lines(one(events=(TEMPO,)), one(events=(slower,))) == [
        HEAD + "0 note(s) changed, 0 only in the first, 0 only in the second, 2 other event(s) differ",
        "track 1: 2 other event(s) differ",
        "  - bar    1.000  tempo 120 bpm",
        "  + bar    1.000  tempo 100 bpm"]


def test_events_come_before_notes_at_one_position_and_lines_run_in_time_order():
    a = one((Note(480, 10, 1, 36, 9),), (Event(960, b"\xb0\x01\x02"),))
    b = one((Note(0, 10, 1, 36, 9),), (Event(0, b"\xb0\x01\x02"),))
    assert lines(a, b)[2:] == [
        "  + bar    1.000  ch  1  control 1 = 2",
        "  + bar    1.000  ch  1  note  36  vel   9  len     10",
        "  - bar    1.250  ch  1  note  36  vel   9  len     10",
        "  - bar    1.500  ch  1  control 1 = 2"]


def test_format_ppq_and_track_count_come_before_any_track():
    a = one((Note(0, 120, 1, 36, 100),))
    b = Song(960, 1, (Part(960, (Note(0, 240, 1, 36, 100),)), Part(960, (Note(0, 1, 1, 1, 1),))))
    assert lines(a, b) == [
        HEAD + "0 note(s) changed, 0 only in the first, 1 only in the second, 0 other event(s) differ",
        "  format 0 -> 1", "  PPQ 480 -> 960", "  1 track(s) -> 2",
        "track 2: only in the second, 1 note(s), 0 other event(s)"]


def test_a_track_only_one_file_holds_is_one_line_and_its_notes_are_in_the_counts():
    bass = Part(480, (Note(0, 10, 2, 40, 9), Note(10, 10, 2, 41, 9)), (Event(0, b"\xff\x03\x04Bass"),))
    a = Song(480, 1, (Part(480, (Note(0, 120, 1, 36, 100),)), bass))
    b = Song(480, 1, (Part(480, (Note(0, 120, 1, 36, 99),)),))
    assert lines(a, b) == [
        HEAD + "1 note(s) changed, 2 only in the first, 0 only in the second, 1 other event(s) differ",
        "  2 track(s) -> 1",
        "track 1: 1 of 1 note(s) changed (1 velocity)",
        "  ~ bar    1.000  ch  1  note  36  vel 100 -> 99",
        "track 2 'Bass': only in the first, 2 note(s), 1 other event(s)"]


def test_events_in_another_order_and_an_end_that_differs_each_get_a_line_and_the_first_line_counts_the_end():
    bank, fine = Event(480, b"\xb0\x00\x01"), Event(480, b"\xb0\x20\x00")
    assert lines(one(events=(bank, fine), end=1920), one(events=(fine, bank), end=3840)) == [
        HEAD + "0 note(s) changed, 0 only in the first, 0 only in the second, 1 other event(s) differ, "
               "1 track end(s) differ",
        "track 1: 1 other event(s) differ, its end differs",
        "  bar    1.250  other events in another order",
        "  ends bar    2.000 -> bar    3.000"]
    assert lines(one(end=None), one(end=1920))[-1] == "  ends - -> bar    2.000"


def test_notes_in_another_order_get_a_line_and_are_counted():
    x, y = Note(240, 60, 1, 36, 100), Note(240, 60, 2, 36, 90)
    assert lines(one((x, y)), one((y, x))) == [
        HEAD + "0 note(s) changed, 0 only in the first, 0 only in the second, 0 other event(s) differ, "
               "notes in another order at 1 tick(s)",
        "track 1: notes in another order at 1 tick(s)",
        "  bar    1.125  notes in another order"]


@pytest.mark.parametrize(("data", "ppq", "text"), [
    (b"\xff\x51\x03\x07\xa1\x20", 480, "tempo 120 bpm"),
    (b"\xff\x51\x03\x00\x00\x00", 480, "meta 0x51 000000"),
    (b"\xff\x58\x04\x06\x03\x18\x08", 480, "time signature 6/8"),
    (b"\xff\x58\x04\x00\x02\x18\x08", 480, "meta 0x58 00021808"),
    (b"\xff\x58\x04\x03\x03\x18\x08", 1, "meta 0x58 03031808"),
    (b"\xff\x59\x02\x02\x00", 480, "key signature D major"),
    (b"\xff\x59\x02\x02\x02", 480, "meta 0x59 0202"),
    (b"\xff\x03\x03Kit", 480, "track name 'Kit'"),
    (b"\xb0\x40\x7f", 480, "ch  1  control 64 = 127"),
    (b"\xc4\x05", 480, "ch  5  program 5"),
    (b"\xdf\x5a", 480, "ch 16  pressure 90"),
    (b"\xe0\x00\x40", 480, "ch  1  bend 8192"),
    (b"\xa0\x3c\x5a", 480, "ch  1  polytouch 60 = 90"),
    (b"\xff\x06\x02hi", 480, "meta 0x06 6869"),
    (b"\xff\x2f\x00", 480, "meta 0x2f"),
    (b"\xf0\x7e\x7f\xf7", 480, "sysex f07e7ff7"),
    (b"\xf7\x01\x02", 480, "escape f70102"),
])
def test_each_kind_of_event_reads_by_name_and_any_other_as_its_bytes(data, ppq, text):
    assert event_text(Event(0, data), ppq) == text


def test_two_events_that_read_alike_print_their_tick_and_bytes():
    later = Event(0, b"\xff\x51\x03\x07\xa1\x21")
    clocks = Event(0, b"\xff\x58\x04\x04\x02\x24\x08")
    assert lines(one(events=(TEMPO, FOUR)), one(events=(later, clocks)))[2:] == [
        "  - bar    1.000  tempo 120 bpm  [tick 0, ff510307a120]",
        "  - bar    1.000  time signature 4/4  [tick 0, ff580404021808]",
        "  + bar    1.000  tempo 120 bpm  [tick 0, ff510307a121]",
        "  + bar    1.000  time signature 4/4  [tick 0, ff580404022408]"]


def test_two_notes_that_read_alike_print_their_tick_and_fields():
    a, b = one((Note(0, 120, 1, 36, 100),), ppq=960), one((Note(1, 120, 1, 36, 100),), ppq=960)
    assert lines(a, b)[2:] == [
        "  - bar    1.000  ch  1  note  36  vel 100  len    120  [tick 0, vel 100, len 120, off vel -]",
        "  + bar    1.000  ch  1  note  36  vel 100  len    120  [tick 1, vel 100, len 120, off vel -]"]


def test_lines_that_read_alike_across_two_ppqs_print_the_ppq_too():
    a, b = one((Note(1, 2, 1, 36, 100),), ppq=960), one((Note(1, 2, 1, 36, 100),), ppq=1920)
    assert lines(a, b)[3:] == [
        "  + bar    1.000  ch  1  note  36  vel 100  len      2  [tick 1, vel 100, len 2, off vel -, PPQ 1920]",
        "  - bar    1.000  ch  1  note  36  vel 100  len      2  [tick 1, vel 100, len 2, off vel -, PPQ 960]"]


def test_two_changed_notes_of_one_key_that_read_alike_print_the_firsts_fields():
    a = one((Note(0, 10, 1, 36, 100), Note(0, 20, 1, 36, 100)))
    b = one((Note(0, 10, 1, 36, 110), Note(0, 20, 1, 36, 110)))
    assert lines(a, b)[2:] == [
        "  ~ bar    1.000  ch  1  note  36  vel 100 -> 110  [tick 0, vel 100, len 10, off vel -]",
        "  ~ bar    1.000  ch  1  note  36  vel 100 -> 110  [tick 0, vel 100, len 20, off vel -]"]


def test_two_equal_notes_only_in_one_file_read_the_same_with_no_brackets():
    n = Note(0, 10, 1, 36, 100)
    assert lines(one((n, n)), one())[2:] == ["  - bar    1.000  ch  1  note  36  vel 100  len     10"] * 2


def test_a_bar_is_read_from_each_files_own_time_signatures():
    three = Event(0, b"\xff\x58\x04\x03\x02\x18\x08")
    found = lines(one((Note(1440, 10, 1, 36, 9),), (FOUR,)), one((Note(1440, 10, 1, 38, 9),), (three,)))
    assert found[-2:] == ["  - bar    1.750  ch  1  note  36  vel   9  len     10",
                          "  + bar    2.000  ch  1  note  38  vel   9  len     10"]


def test_a_changed_note_and_its_line_take_the_first_files_bar():
    three = Event(0, b"\xff\x58\x04\x03\x02\x18\x08")
    found = lines(one((Note(1440, 10, 1, 36, 9),), (FOUR,)), one((Note(1440, 10, 1, 36, 8),), (three,)))
    assert found[-1] == "  ~ bar    1.750  ch  1  note  36  vel 9 -> 8"


def test_the_map_names_each_notes_stroke_on_every_kind_of_note_line():
    a = one((Note(0, 10, 10, 36, 9), Note(0, 10, 10, 38, 9), Note(0, 10, 10, 0, 9)))
    b = one((Note(0, 10, 10, 36, 8), Note(0, 10, 10, 42, 9), Note(0, 10, 10, 0, 8)))
    assert lines(a, b, "gm")[2:] == [
        "  ~ bar    1.000  ch 10  note   0  vel 9 -> 8  -",
        "  ~ bar    1.000  ch 10  note  36  vel 9 -> 8  Bass Drum 1",
        "  - bar    1.000  ch 10  note  38  vel   9  len     10  Acoustic Snare",
        "  + bar    1.000  ch 10  note  42  vel   9  len     10  Closed Hi Hat"]


def test_the_same_line_names_the_tracks_compared_and_the_bytes_only_for_whole_files():
    assert same_line("a.mid", "b.mid", None, False) == "a.mid and b.mid hold the same notes and events"
    assert same_line("a.mid", "b.mid", None, True) == \
        "a.mid and b.mid hold the same notes and events; the files' bytes differ"
    assert same_line("a.mid", "b.mid", [2], True) == "a.mid and b.mid hold the same notes and events in track 2"
    assert same_line("a.mid", "b.mid", [1, 3], False) == \
        "a.mid and b.mid hold the same notes and events in tracks 1 and 3"


def test_the_record_holds_what_the_lines_hold():
    a = one((Note(0, 120, 1, 36, 100), Note(480, 60, 1, 38, 90, 64)), (TEMPO,), end=1920)
    b = Song(480, 1, (Part(480, (Note(0, 120, 1, 36, 101), Note(960, 60, 1, 40, 80)), (Event(0, b"\xb0\x01\x02"),)),
                      Part(480, ())))
    d = compare(a, b)
    record = difference_record("a.mid", "b.mid", a, b, d, False)
    assert record["first"] == "a.mid" and record["second"] == "b.mid"
    assert record["same"] is False and record["bytes_differ"] is False
    assert (record["format"], record["ppq"], record["track_count"]) == ([0, 1], None, [1, 2])
    assert (record["tracks_only_first"], record["tracks_only_second"]) == ([], [2])
    [track] = record["tracks"]
    assert track["track"] == 1 and track["name"] is None and track["notes"] == 2
    assert track["changed"] == [{"tick": 0, "bar": 1.0, "channel": 1, "pitch": 36, "velocity": 100, "length": 120,
                                 "off_velocity": None, "first": {"velocity": 100}, "second": {"velocity": 101}}]
    assert track["only_first"] == [{"tick": 480, "bar": 1.25, "channel": 1, "pitch": 38, "velocity": 90,
                                    "length": 60, "off_velocity": 64}]
    assert track["only_second"] == [{"tick": 960, "bar": 1.5, "channel": 1, "pitch": 40, "velocity": 80,
                                     "length": 60, "off_velocity": None}]
    assert track["events_only_first"] == [{"tick": 0, "bar": 1.0, "bytes": "ff510307a120", "text": "tempo 120 bpm"}]
    assert track["events_only_second"] == [{"tick": 0, "bar": 1.0, "bytes": "b00102", "text": "ch  1  control 1 = 2"}]
    assert (track["reordered"], track["notes_reordered"], track["end"]) == ([], [], [1920, None])


def test_the_record_of_the_same_song_holds_no_track():
    s = one((Note(0, 1, 1, 1, 1),))
    record = difference_record("a.mid", "b.mid", s, s, compare(s, s), True)
    assert record["same"] is True and record["bytes_differ"] is True and record["tracks"] == []


def test_a_changed_note_whose_key_holds_another_like_it_is_singled_out_in_the_record_and_on_its_line():
    a = one((Note(48, 3, 2, 46, 3, 64), Note(48, 1, 2, 46, 64, 64)), ppq=96)
    b = one((Note(48, 3, 2, 46, 3, 64), Note(48, 1, 2, 46, 64, 0)), ppq=96)
    d = compare(a, b)
    [changed] = difference_record("a.mid", "b.mid", a, b, d, False)["tracks"][0]["changed"]
    assert changed == {"tick": 48, "bar": 1.125, "channel": 2, "pitch": 46, "velocity": 64, "length": 1,
                       "off_velocity": 64, "first": {"off_velocity": 64}, "second": {"off_velocity": 0}}
    assert lines(a, b)[2:] == ["  ~ bar    1.125  ch  2  note  46  off vel 64 -> 0  [tick 48, vel 64, len 1, off vel 64]"]


def test_a_changed_note_no_other_note_of_its_key_could_be_reads_with_no_brackets():
    a = one((Note(48, 3, 2, 46, 3, 63), Note(48, 1, 2, 46, 64, 64)), ppq=96)
    b = one((Note(48, 3, 2, 46, 3, 63), Note(48, 1, 2, 46, 64, 0)), ppq=96)
    assert lines(a, b)[2:] == ["  ~ bar    1.125  ch  2  note  46  off vel 64 -> 0"]


THREE = Event(0, b"\xff\x58\x04\x03\x02\x18\x08")


def test_an_event_comes_before_a_note_of_pitch_0_at_one_position():
    found = lines(one(), one((Note(0, 10, 1, 0, 9),), (Event(0, b"\xb0\x01\x02"),)))
    assert found[2:] == ["  + bar    1.000  ch  1  control 1 = 2", "  + bar    1.000  ch  1  note   0  vel   9  len     10"]


def test_the_order_line_and_the_ends_take_each_files_own_bars():
    bank, fine = Event(1440, b"\xb0\x00\x01"), Event(1440, b"\xb0\x20\x00")
    found = lines(one(events=(FOUR, bank, fine), end=2880), one(events=(THREE, fine, bank), end=4320))
    assert found[-2:] == ["  bar    1.750  other events in another order", "  ends bar    2.500 -> bar    4.000"]


def test_an_end_at_tick_0_is_bar_1():
    assert lines(one(end=0), one(end=1920))[-1] == "  ends bar    1.000 -> bar    2.000"


def test_a_changed_note_is_singled_out_by_the_notes_of_its_own_track():
    alike = (Note(48, 3, 2, 46, 3, 64), Note(48, 1, 2, 46, 64, 64))
    a = Song(96, 1, (Part(96, alike), Part(96, (Note(48, 1, 2, 46, 64, 64),))))
    b = Song(96, 1, (Part(96, (alike[0], Note(48, 1, 2, 46, 64, 0))), Part(96, (Note(48, 1, 2, 46, 64, 0),))))
    found = lines(a, b)
    assert found[2] == "  ~ bar    1.125  ch  2  note  46  off vel 64 -> 0  [tick 48, vel 64, len 1, off vel 64]"
    assert found[4] == "  ~ bar    1.125  ch  2  note  46  off vel 64 -> 0"


def test_tracks_run_by_number_past_9():
    parts = [Part(480, (KICK_NOTE,)) for _ in range(10)]
    changed = Part(480, (Note(0, 120, 1, 36, 1),))
    a, b = Song(480, 1, parts), Song(480, 1, [changed, *parts[1:9], changed])
    assert [line.split(":")[0] for line in lines(a, b) if line.startswith("track")] == ["track 1", "track 10"]
