"""The beat an arrangement is made from: how a file or a pattern is read, and how its bars are cut."""

from __future__ import annotations

import json

import pytest
from arrange_fixture import BAR, FOUR, MAP, NOTE, made, smf, strokes

from groovebin.events import Event, Note
from groovebin.library.arrange.source import cut, file_beat, pattern_beat
from groovebin.library.blobs import pack_notes
from groovebin.midi import read
from groovebin.song import Part, Song


def kick(tick, length=120, velocity=100):
    return Note(tick, length, 10, NOTE["kick"], velocity)


def read_beat(notes, tracks=None, **how):
    return file_beat(read(smf(notes, **how)), MAP, "f.mid", tracks)


@pytest.mark.parametrize(("notes", "end", "bars"), [
    ([kick(0)], None, 1), ([kick(0)], 4 * BAR, 4), ([kick(BAR - 1, 1)], BAR, 1),
    ([kick(0), kick(BAR)], None, 2),                                       # a hit on the last bar line
    ([kick(0, 2 * BAR + 500)], None, 1),                                   # a note that rings past its bar
    ([kick(0, BAR + 100)], BAR + 220, 1), ([kick(0, BAR + 100)], BAR + 221, 2),
    ([kick(0)], BAR + 120, 1), ([kick(0)], BAR + 121, 2)])                 # an end up to a 32nd over the line
def test_a_file_runs_to_its_last_note_or_past_it_to_its_end(notes, end, bars):
    assert read_beat(notes, end=end).bars == bars


def test_only_the_tracks_read_give_the_notes_the_end_and_the_messages():
    volume = Event(5, b"\xb9\x07\x40")
    song = Song(960, 1, (Part(960, [kick(0)], [volume, Event(0, b"\xff\x03\x01x")], end=BAR),
                         Part(960, [kick(9 * BAR)], [volume, volume], end=12 * BAR)))
    one, both = file_beat(song, MAP, "f", [0]), file_beat(song, MAP, "f")
    assert (len(one.notes), one.bars, one.events) == (1, 1, 1) and (len(both.notes), both.bars, both.events) == (2, 12, 3)


def test_a_file_at_another_ppq_is_read_at_960_with_its_tempo_changes():
    song = Song(480, 1, (Part(480, [], [Event(0, b"\xff\x51\x03\x07\xa1\x20"), Event(960, b"\xff\x51\x03\x05\x16\x15")]),
                         Part(480, [kick(480, 60)], end=1920)))
    beat = file_beat(song, MAP, "f")
    assert [(n.tick, n.length) for n in beat.notes] == [(960, 120)] and beat.bars == 1
    assert beat.tempos.points == ((0, 500000), (1920, 333333)) and beat.bpm == 120


def test_a_song_in_memory_with_no_end_runs_to_its_last_note_and_a_tempo_change_rounds_half_up():
    song = Song(1920, 1, (Part(1920, [kick(9000)], [Event(1921, b"\xff\x51\x03\x07\xa1\x20")]),))
    beat = file_beat(song, MAP, "f")
    assert beat.bars == 2 and beat.tempos.points == ((961, 500000),)


def test_a_beat_with_no_tempo_is_read_at_120_and_one_in_six_eight_has_dotted_beats():
    beat = read_beat([kick(0)], bpm=None, sig=(6, 8))
    assert beat.bpm == 120 and beat.tempos.defaulted and (beat.bar, beat.beat) == (2880, 1440)
    assert (made(FOUR).beat, made(FOUR, sig=(7, 8)).beat, made(FOUR, sig=(3, 4)).bar) == (960, 480, 2880)


def test_a_file_refused():
    with pytest.raises(ValueError, match="f.mid has no notes on the tracks read"):
        read_beat([kick(0)], tracks=[0])
    change = Event(BAR, b"\xff\x58\x04\x03\x02\x18\x08")
    with pytest.raises(ValueError, match="f.mid changes meter: an arrangement needs a beat in one meter"):
        read_beat([kick(0), kick(BAR)], events=[change])
    assert read_beat([kick(0)], events=[change], end=BAR).sig == (4, 4)     # a change after its last bar


def row(notes, meters=((0, 4, 4),), **values):
    return {"id": "ab12", "notes": pack_notes(notes), "bars": 2, "meters": json.dumps(meters), "map": MAP, "tempo": 100.0,
            "category": "Metal", "library": "Lib", "group_name": "One", "is_fill": 0, "events": None, **values}


def test_a_pattern_is_its_notes_and_where_it_is_from():
    beat = pattern_beat(row([kick(0), kick(BAR)]))
    assert (beat.name, beat.id, beat.bars, beat.sig, beat.map, beat.category, beat.song) == (
        "pattern ab12", "ab12", 2, (4, 4), MAP, "Metal", ("Lib", "One"))
    assert beat.bpm == pytest.approx(100, abs=0.001) and pattern_beat(row([kick(0)], tempo=None)).tempos.defaulted
    assert pattern_beat(row([kick(0)], tempo=2.0)).tempos.defaulted         # slower than a file can hold


@pytest.mark.parametrize(("values", "words"), [
    ({"map": None}, "pattern ab12 has no drum map"), ({"meters": [[0, 4, 4], [BAR, 3, 4]]}, "pattern ab12 changes meter")])
def test_a_pattern_refused(values, words):
    with pytest.raises(ValueError, match=words):
        pattern_beat(row([kick(0)], **values))


@pytest.mark.parametrize(("last", "landing"), [
    ([kick(BAR)], True), ([kick(BAR + 119)], True), ([kick(BAR + 120)], False), ([kick(BAR), kick(BAR + 960)], False), ([], False)])
def test_a_landing_is_a_last_bar_with_strokes_on_its_first_32nd_alone(last, landing):
    assert made(FOUR, {}, more=last).landing is landing
    assert made({}, more=[kick(0)]).landing is False                        # its only bar


def bars_of(beat, total):
    c = cut(beat, total)
    return [[n.tick for n in b] for b in c.bars], c.straight, c.left_out


def test_a_beat_as_long_as_the_sections_plays_through_and_a_shorter_one_repeats():
    beat = made({}, {}, more=[kick(0), kick(BAR + 960)])
    assert bars_of(beat, 2) == ([[0], [960]], True, 0) and bars_of(beat, 1) == ([[0]], True, 1)
    assert bars_of(beat, 3) == ([[0], [960]], False, 0)
    assert [cut(beat, 2).source(i, 1) for i in (0, 1)] == [0, 1]
    assert [cut(beat, 9).source(i, 4) for i in range(4, 9)] == [0, 1, 0, 1, 0]


@pytest.mark.parametrize(("ahead", "bars"), [(120, [[], [-120]]), (1, [[], [-1]]), (121, [[BAR - 121], []])])
def test_a_stroke_up_to_a_32nd_ahead_of_a_bar_goes_with_it(ahead, bars):
    assert bars_of(made({}, {}, more=[kick(BAR - ahead)]), 2)[0] == bars


def test_a_stroke_that_leads_out_of_the_last_bar():
    beat = made({}, {}, more=[kick(2 * BAR - 50)])
    assert bars_of(beat, 5) == ([[-50], []], False, 0)                      # leads into the first when it repeats
    assert bars_of(beat, 2) == ([[], [BAR - 50]], True, 0)                  # and stays at the end of a part played once
    assert bars_of(made({}, {}, more=[kick(BAR - 50)]), 1) == ([[]], True, 1)


def test_a_beat_that_repeats_does_so_without_its_landing():
    beat = made({}, {}, more=[kick(960), kick(BAR - 30), kick(BAR)])
    assert beat.landing and bars_of(beat, 4) == ([[-30, 960]], False, 1)
    assert bars_of(beat, 2) == ([[960], [-30, 0]], True, 0)


def test_every_note_of_a_long_part_is_in_one_bar_or_counted():
    beat = made(*[FOUR] * 6)
    for total in range(1, 9):
        c = cut(beat, total)
        assert sum(map(len, c.bars)) + c.left_out == len(beat.notes) == len(strokes(*[FOUR] * 6))
        assert c.left_out == max(6 - total, 0) * len(strokes(FOUR)) and len(c.bars) == min(total, 6)
