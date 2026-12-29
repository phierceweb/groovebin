"""The library's fills as takes: what each plays, and how near its song's beat is to the one arranged."""

from __future__ import annotations

from dataclasses import replace
from math import inf

import pytest
from arrange_fixture import BAR, FOUR, LARGE, MAP, NOTE, OTHER, SMALL, bar, fill, library, made, smf

from groovebin.events import Event, Note
from groovebin.library.arrange._takes import grid_of, load_takes, on_lines, onsets, row_take, same, words
from groovebin.library.search import full_rows


def test_a_flam_is_one_hit():
    assert onsets([0, 59], 125) == [0] and onsets([0, 60], 125) == [0, 60]           # 29.5 ms, then 30
    assert onsets([0, 57, 58, 300], 120) == [0, 58, 300] and onsets([58, 0], 120) == [0, 58] and onsets([], 120) == []

def test_a_stroke_is_on_a_line_within_25_ms_of_it_either_side():
    assert on_lines(240, [0, 50, 190, 240, 290, 430], 125) == 6 and on_lines(240, [51, 189, 291, 120], 125) == 0       # 25 ms, then 25.5
    assert on_lines(320, [320, 640, 960], 125) == 3 and on_lines(240, [320, 640], 125) == 0 and on_lines(240, [], 125) == 0


@pytest.mark.parametrize(("lanes", "ticks"), [(SMALL, 1920), (LARGE, BAR)])
def test_a_take_is_what_its_drums_play_after_its_last_hat(tmp_path, lanes, ticks):
    db = library(tmp_path, {"Metal/One/Fill 1.mid": smf(fill(lanes), bpm=150, end=BAR)})
    (row,) = full_rows(db, fill=True)
    take = row_take(row)
    assert (take.id, take.category, take.song, take.map, take.ticks) == (row["id"], "Metal", (row["library"], "One"), MAP, ticks)
    assert take.tempo == pytest.approx(150) and take.far == float("inf")
    assert take.notes == tuple(replace(n, tick=n.tick - BAR + ticks) for n in fill(lanes) if n.tick >= BAR - ticks)
    for gone in ({"map": None}, {"map": "ezbass"}, {"tempo": None}, {"tempo": 0}):
        assert row_take(row | gone) is None


def test_a_take_with_no_fill_or_two_meters_is_none(tmp_path):
    change = Event(BAR, b"\xff\x58\x04\x03\x02\x18\x08")
    db = library(tmp_path, {"Metal/One/Fill 1.mid": smf(bar(FOUR), end=BAR), "Metal/One/Fill 2.mid": smf(bar({"closed": "x..............."}), end=BAR),
                            "Metal/One/Fill 3.mid": smf([*fill(LARGE), Note(BAR, 60, 10, 36, 90)], events=[change], end=BAR + 2880)})
    assert [row_take(r) for r in full_rows(db, fill=True)] == [None] * 3


def test_a_take_of_two_bars_is_its_last_bars_drums_from_a_32nd_ahead_of_it_to_a_32nd_ahead_of_the_next(tmp_path):
    more = [Note(BAR + t, 60, 10, NOTE[name], 90) for t, name in
            ((-121, "kick"), (-120, "kick"), (500, "pedal"), (2 * 960, "kick"), (BAR - 121, "kick"), (BAR - 120, "kick"))]
    notes = [*bar(FOUR), *(replace(n, tick=n.tick + BAR) for n in fill(LARGE)), *more]
    (row,) = full_rows(library(tmp_path, {"Metal/One/Fill 1.mid": smf(notes, end=2 * BAR)}), fill=True)
    take = row_take(row)
    assert take.ticks == BAR and [n.tick for n in take.notes if n.pitch == 36] == [0, 1920, BAR - 121]     # held at its start
    assert {n.pitch for n in take.notes} == {36, *(n.pitch for n in fill(LARGE))}


def test_a_take_with_a_ride_bell_in_its_fill_starts_after_it(tmp_path):
    notes = [*fill({"snare": "x.x.............", "tom1": "....x...........", "tom2": "..........x.x.", "tom4": "..............x."}), Note(1920, 60, 10, 61, 118)]
    (row,) = full_rows(library(tmp_path, {"Metal/One/Fill 1.mid": smf(notes, end=BAR)}), fill=True)
    take = row_take(row)
    assert take.ticks == 960 and [n.pitch for n in take.notes] == [69, 65]


def test_the_grid_is_triplets_only_where_more_strokes_lie_on_them_and_the_beat_divides_in_three_of_them():
    shuffle = [Note(960 * b + t, 60, 10, 49, 90) for b in range(4) for t in (0, 640)]
    assert grid_of(made({}, more=shuffle)) == 320 and grid_of(made(FOUR)) == 240 and grid_of(made({"kick": "x..............."})) == 240
    assert grid_of(made({}, more=shuffle[:4], sig=(6, 8))) == 240                        # a dotted quarter is six sixteenths


def test_categories_are_the_same_in_any_case_and_none_is_like_no_other():
    assert same("Metal ", "metal") and not same("Metal", "Death Metal") and not same(None, None) and not same("Metal", None) and not same(None, "Metal")
    assert words("Death Metal_2, METAL") == {"death", "metal"} and words(None) == words("4/4 120") == set()


FILES = {
    "Metal/One/Fill 1.mid": smf(fill(LARGE), bpm=120, end=BAR), "Metal/One/Beat.mid": smf(bar(FOUR), bpm=120, end=BAR),
    "Metal/One/Verse.mid": smf(bar({"kick": "x.x.x.x.x.x.x.x."}), bpm=120, end=BAR), "Metal/One/Slow.mid": smf(bar(FOUR), bpm=80, end=BAR),
    "Rock/Two/Fill 1.mid": smf(fill(OTHER), bpm=130, end=BAR), "Rock/Two/Fill half.mid": smf(fill(LARGE), bpm=60, end=BAR),
    "Rock/Two/Fill fast.mid": smf(fill(LARGE), bpm=139, end=BAR), "Rock/Two/Fill none.mid": smf(fill(LARGE), bpm=None, end=BAR),
    "Rock/Two/Beat.mid": smf(bar({"kick": "x.......x.....x.", "snare": "....x.......x..."}), bpm=130, end=BAR), "Rock/Three/Fill 1.mid": smf(fill(SMALL), bpm=120, end=BAR),
    "Rock/Two/Fill waltz.mid": smf([n for n in fill(LARGE) if n.tick < 2880], bpm=120, sig=(3, 4), end=2880)}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return library(tmp_path_factory.mktemp("takes"), FILES)


def at(bpm, sig=(4, 4)):
    return made(FOUR, bpm=bpm, sig=sig)


def test_the_takes_are_the_fills_in_the_meter_near_the_tempo(db):
    assert sorted(round(t.tempo) for t in load_takes(db, at(120))) == [120, 120, 130]
    assert sorted(round(t.tempo) for t in load_takes(db, at(150))) == [130, 139]
    assert [round(t.tempo) for t in load_takes(db, at(120, (3, 4)))] == [120] and load_takes(db, at(300)) == []


@pytest.mark.parametrize(("bpm", "count"), [(102, 1), (101.9, 0), (138, 1), (138.1, 0)])
def test_a_take_at_the_edge_of_the_tempo_is_found(tmp_path, bpm, count):
    db = library(tmp_path, {"Metal/One/Fill 1.mid": smf(fill(LARGE), bpm=bpm, end=BAR)})
    assert len(load_takes(db, at(120))) == count


def test_a_take_is_as_far_as_the_nearest_beat_of_its_song_near_the_tempo(db):
    far = {t.song[1]: t.far for t in load_takes(db, at(120))}
    assert far["One"] == 0 < far["Two"] < inf and far["Three"] == inf             # its beat as it is, one kick more, and no beat
    assert {t.song[1]: t.far for t in load_takes(db, at(141))}["Two"] == far["Two"]


def test_how_far_is_told_by_the_snare_as_well_and_not_by_the_hats(tmp_path):
    beats = {"One": FOUR | {"closed": "xxxxxxxxxxxxxxxx"}, "Two": FOUR | {"snare": "....x.......x.x."}}
    db = library(tmp_path, {f"Metal/{name}/{file}": smf(notes, end=BAR) for name, lanes in beats.items() for file, notes in (("Fill 1.mid", fill(LARGE)), ("Beat.mid", bar(lanes)))})
    far = {t.song[1]: t.far for t in load_takes(db, at(120))}
    assert far["One"] == 0 < far["Two"]


def test_how_far_is_told_in_the_beats_own_meter(tmp_path):
    waltz = {"kick": "x...........", "snare": "....x...x..."}
    db = library(tmp_path, {"Metal/One/Fill 1.mid": smf([n for n in fill(LARGE) if n.tick < 2880], sig=(3, 4), end=2880), "Metal/One/Beat.mid": smf(bar(waltz), sig=(3, 4), end=2880)})
    assert [t.far for t in load_takes(db, made(waltz, waltz, sig=(3, 4)))] == [0]
