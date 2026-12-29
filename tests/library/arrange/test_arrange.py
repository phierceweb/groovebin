"""The whole arrangement, read back from the file it writes."""

from __future__ import annotations

from dataclasses import replace

import pytest
from arrange_fixture import BAR, FOUR, LARGE, OTHER, OWN_FILL, SMALL, bar, fill, library, made, smf, steps

from groovebin.events import Note
from groovebin.library.arrange.arrange import arrange, arranged_song
from groovebin.library.arrange.sections import parse_sections
from groovebin.midi import read, write
from groovebin.song import meter_map, tempo_map
from groovebin.timing import TempoMap

SONG = "verse 8 | pre-chorus 8 | chorus 8"
QUARTERS = "x...x...x...x..."


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    lively = [Note(b * BAR + q * 960, 60, 10, p, 100 + (7 * b + 3 * q) % 20)
              for b in range(4) for q in range(4) for p in (36 if q % 2 == 0 else 38, 49)]
    return library(tmp_path_factory.mktemp("arrange"), {
        "Metal/One/Beat.mid": smf(lively, end=4 * BAR), "Metal/One/Fill 1.mid": smf(fill(LARGE), end=BAR),
        "Metal/One/Fill 2.mid": smf(fill(SMALL), end=BAR), "Rock/Two/Fill 3.mid": smf(fill(OTHER), end=BAR)})


def song(beat, text, **how):
    how.setdefault("seed", 1)
    a = arrange(beat, parse_sections(text), **how)
    out = read(write(arranged_song(a)))
    return a, list(out.tracks[1].notes), out


def lane(notes, *names, first, bars=8):
    return steps(notes, *names, at=(first - 1) * BAR, bars=bars)


def test_a_verse_a_pre_chorus_and_a_chorus(db):
    a, notes, out = song(made(FOUR, id="b"), SONG, db_path=db)
    first, half, none = "....x...x...x...", "x...x...........", "." * 16
    assert lane(notes, "closed", first=1) == "|".join([first, QUARTERS, QUARTERS, half, QUARTERS, QUARTERS, QUARTERS, none])
    assert lane(notes, "a", first=9) == "|".join([first, QUARTERS, QUARTERS, half, first, none, none, none])
    assert [lane(notes, x, first=14, bars=2) for x in "bcd"] == [
        "x...x...x.......|................", "............x...|x...x...........", "................|........x...x..."]
    assert lane(notes, "ride", first=17) == "|".join([first, first, first, half, first, first, first, none])
    assert lane(notes, "crash", "crash2", first=1, bars=24) == "|".join(
        "x" + "." * 15 if b in (1, 9, 13, 17, 18, 19, 21, 22, 23) else none for b in range(1, 25))
    assert [n.pitch for n in notes if n.pitch in (77, 79)] == [77, 79, 77, 79, 77, 79, 77, 79, 77]
    assert [(f.bar, f.size) for p in a.places for f in p.fills] == [(4, "small"), (8, "large")] * 3
    assert out.tracks[1].end == 24 * BAR and tempo_map(out).bpm(0) == 120 and meter_map(out).meter_at(0) == (4, 4)
    assert (a.straight, a.left_out, a.bars) == (False, 0, 24) and a.lender is not None and a.flat == ("kick", "snare", "hands")


def test_the_same_beat_index_and_seed_write_the_same_file(db):
    beat = made(FOUR, id="b")
    files = [write(arranged_song(arrange(beat, parse_sections(SONG), seed=s, db_path=db))) for s in (3, 3, *range(12))]
    assert files[0] == files[1] and len(set(files)) > 1


def test_a_file_long_enough_keeps_its_own_fills_and_volumes_and_a_pattern_does_not(db):
    part = made(FOUR, FOUR, FOUR, OWN_FILL)
    a, notes, _ = song(part, "verse 4", db_path=db)
    assert a.volumes == "played" and [n.velocity for n in notes if n.pitch != 77] == [100] * len([n for n in notes if n.pitch != 77])
    assert lane(notes, "tom2", first=4, bars=1) == OWN_FILL["tom2"] and lane(notes, "tom4", first=4, bars=1) == OWN_FILL["tom4"]
    a, notes, _ = song(replace(part, id="b"), "verse 4", db_path=db)
    assert a.volumes == "auto" and a.places[0].fills[0].size == "small" and len({n.velocity for n in notes if n.pitch == 36}) > 1
    a, notes, _ = song(part, "verse 4 fills=4:large", db_path=db, volumes="auto")
    assert a.places[0].fills[0].size == "large" and a.lender is not None
    a, _, _ = song(part, "verse 2 | chorus 2 fills=2:large", db_path=db)
    assert [[f.size for f in p.fills] for p in a.places] == [[], ["large"]]             # typed in one section, set in that one
    a, _, _ = song(part, "verse 5", db_path=db)
    assert a.volumes == "auto" and a.places[0].section.fills == ((4, "small"), (8, "large"))    # too short, so it repeats


def test_volumes_played_leaves_every_stroke_but_the_fills_crashes_and_opening(db):
    beat = made({"kick": "x.......x.......", "closed": "X...s...X...s..."}, id="b")
    a, notes, _ = song(beat, "verse 4", db_path=db, volumes="played")
    assert a.lender is None and a.flat == () and not a.places[0].evened
    assert {n.velocity for n in notes if n.pitch == 49} == {40, 120}
    assert {n.velocity for n in notes if n.pitch == 36 and n.tick < a.places[0].fills[0].start} == {100}
    a, notes, _ = song(beat, "verse 4", db_path=db)
    hats = [n.velocity for n in notes if n.pitch == 49]
    assert a.places[0].evened and max(hats) - min(hats) <= 20


def test_with_no_index_the_fills_asked_for_are_named_and_volumes_stay():
    a, notes, _ = song(made(FOUR, id="b"), "verse 8")
    assert a.places[0].missing == [(4, "small"), (8, "large")] and a.lender is None and not a.indexed and a.flat == ("kick", "snare", "hands")
    assert {n.velocity for n in notes if n.pitch in (36, 38, 49)} == {100}


def test_a_stroke_ahead_of_the_song_is_held_at_its_start_and_the_louder_of_two_is_kept():
    early = [Note(4 * BAR - 60, 40, 10, 36, 127), Note(4 * BAR - 30, 20, 10, 38, 90)]
    beat = made(*[{"kick": "x...............", "closed": "x..............."}] * 4, more=early, id="b")
    _, notes, _ = song(beat, "verse 8 fills=none crashes=0", volumes="played")
    assert [(n.tick, n.velocity) for n in notes if n.pitch == 36][:2] == [(0, 127), (BAR, 100)]
    assert [n.tick for n in notes if n.pitch == 38] == [0, 4 * BAR - 30]
    assert [n.tick for n in notes if n.pitch == 36 and n.tick % BAR] == [4 * BAR - 60]


@pytest.mark.parametrize(("ahead", "first"), [(90, 100), (110, 110)])
def test_of_two_strokes_of_a_drum_held_at_the_songs_start_the_louder_is_kept(ahead, first):
    beat = made({"kick": "x..............."}, more=[Note(BAR - 60, 40, 10, 36, ahead)], id="b")
    assert [n.velocity for n in song(beat, "intro 2")[1] if n.pitch == 36] == [first, ahead, 100]


def test_no_note_starts_at_or_after_the_end_and_each_ends_by_the_next_of_its_pitch():
    ring = [Note(q * 960, 5000, 10, 36, 90) for q in range(8)]
    _, notes, out = song(made({}, {}, more=ring), "intro 3")
    kicks = [n for n in notes if n.pitch == 36]
    assert len(kicks) == 12 and all(a.end <= b.tick for a, b in zip(kicks, kicks[1:], strict=False)) and out.tracks[1].last_tick <= 3 * BAR + 5000


def test_a_fill_is_on_the_beats_commonest_channel(db):
    beat = made(FOUR, more=[Note(60, 60, 3, 36, 90)], id="b")
    beat = replace(beat, notes=tuple(replace(n, channel=5) if n.channel == 10 else n for n in beat.notes))
    a, notes, _ = song(beat, "verse 4", db_path=db)
    assert {n.channel for n in notes if n.tick >= a.places[0].fills[0].start} == {5}


def test_a_part_played_through_keeps_its_tempo_changes_and_one_that_repeats_with_them_is_refused():
    beat = replace(made(FOUR, FOUR), tempos=TempoMap(((0, 500000), (BAR, 400000), (2 * BAR, 300000))))
    _, _, out = song(beat, "verse 2")
    assert tempo_map(out).points == ((0, 500000), (BAR, 400000)) and [e.data for e in out.tracks[0].events if e.meta_type == 0x58] == [b"\xff\x58\x04\x04\x02\x18\x08"]
    with pytest.raises(ValueError, match="beat changes tempo and is 2 bars against 3 of sections: a beat that repeats needs one tempo"):
        song(beat, "verse 3")
    late = replace(beat, tempos=TempoMap(((480, 400000), (BAR, 400000))))
    assert tempo_map(song(late, "verse 3")[2]).points == ((0, 400000),)
    assert song(replace(beat, tempos=TempoMap(())), "verse 3")[2].tracks[0].events[0].meta_type == 0x58


def test_what_is_past_the_sections_is_left_out_and_counted():
    a, notes, _ = song(made(FOUR, FOUR, FOUR), "intro 2")
    assert max(n.tick for n in notes) < 2 * BAR
    assert a.straight and a.left_out == len(bar(FOUR)) and len(notes) == 2 * len(bar(FOUR))


@pytest.mark.parametrize(("how", "words"), [({"volumes": "loud"}, "volumes 'loud': auto or played"), ({"seed": -1}, "seed -1")])
def test_refused(how, words):
    with pytest.raises(ValueError, match=words):
        song(made(FOUR), "verse 1", **how)
    with pytest.raises(ValueError, match="no sections"):
        arrange(made(FOUR), (), seed=1)


def test_every_map_arranges(db):
    for name, note in (("gm", 42), ("drum-kit-designer", 42), ("drum-kit-designer-brushes", 42)):
        beat = made({}, more=[Note(q * 960, 60, 10, p, 90) for q in range(4) for p in (36 if q % 2 == 0 else 38, note)], map_name=name, id="b")
        a, notes, _ = song(beat, SONG, db_path=db)
        assert all(p.fills for p in a.places) and {51, 46, 49, 57} <= {n.pitch for n in notes}
