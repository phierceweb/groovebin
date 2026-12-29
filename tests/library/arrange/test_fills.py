"""Fills from the library: how long each size is, which are kept, and which comes next."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import replace
from itertools import pairwise
from math import inf

import pytest
from arrange_fixture import BAR, BELL, FOUR, LARGE, MAP, SMALL, fill, made
from doc_sentences import holds, section

from groovebin.events import Note
from groovebin.library.arrange import _fills
from groovebin.library.arrange._fills import Fills, fill_lengths
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._takes import Take
from groovebin.maps import NAMES, translate

KIT = kit(MAP)


def beat_at(bpm, sig=(4, 4), **known):
    return made(FOUR if sig == (4, 4) else {"kick": "x..........."}, bpm=bpm, sig=sig, **known)


@pytest.mark.parametrize(("bpm", "sig", "small", "large"), [
    (300, (4, 4), (3, 2), 4), (190, (4, 4), (3, 2), 4), (134, (4, 4), (3, 2), 4), (133, (4, 4), (2,), 4), (90, (4, 4), (2,), 4), (67, (4, 4), (2,), 4),
    (66, (4, 4), (1,), 4), (40, (4, 4), (1,), 4), (190, (3, 4), (2,), 3), (100, (6, 8), (1,), 2), (120, (7, 8), (4, 3), 7), (120, (1, 4), (), 1),
    (120, (2, 4), (1,), 2), (200, (5, 4), (3, 2), 5)])
def test_a_large_fill_is_the_bar_and_a_small_one_the_beats_that_last_nine_tenths_of_a_second_or_one_fewer(bpm, sig, small, large):
    beat = replace(beat_at(120), sig=sig, tempos=beat_at(bpm).tempos)
    assert ([t / beat.beat for t in fill_lengths("small", beat)], [t / beat.beat for t in fill_lengths("large", beat)]) == (list(small), [large])


ROLL = {"snare": "xxxx............", "tom1": "....xxxx........", "tom3": "........xxxx....", "tom4": "............xxxx"}
DOUBLES = {"snare": "xx......xx......", "tom1": "..xx............", "tom3": "....xx....xx....", "tom4": "......xx....xxxx"}
TRADED = {"snare": "x.......x.......", "tom1": ".x..x...........", "tom3": ".....x...x......", "tom4": "............xx..", "kick": "..xx..xx..xx..xx"}
PLAIN = LARGE


def taken(lanes, name="t", category="Metal", song=None, far=inf, map_name=MAP, ticks=BAR):
    notes = tuple(replace(n, tick=n.tick - BAR + ticks) for n in fill(lanes) if n.tick >= BAR - ticks)
    return Take(name, category, song, map_name, 120.0, ticks, notes, far)


def extra(lanes, i):
    """``lanes`` with a kick on eighth ``i`` too: other strokes, and the same kind."""
    kick = list(lanes.get("kick", "." * 16))
    kick[2 * i] = "x"
    return lanes | {"kick": "".join(kick)}


@pytest.fixture
def ordinary(monkeypatch):
    """Every fill as ordinary as the next, so none is left out."""
    monkeypatch.setattr(_fills.Ordinary, "score", lambda self, row: 0.0)


def dealt(takes, count, *, seed=1, categories=(), size="large", bpm=120, **known):
    fills = Fills(takes, beat_at(bpm, **known), random.Random(seed), categories)
    return [fills.choose(size) for _ in range(count)]


def kinds(*args, **how):
    return [None if f is None else f.kind for f in dealt(*args, **how)]


def names(*args, **how):
    return [None if f is None else f.take.id for f in dealt(*args, **how)]


ONE_OF_EACH = [taken(ROLL, "roll"), taken(DOUBLES, "doubles"), taken(TRADED, "traded"), taken(BELL, "bell")]


def test_the_kinds_are_dealt_like_cards_and_none_comes_twice_running(ordinary):
    count = Counter()
    for seed in range(20):
        each = kinds([*ONE_OF_EACH, taken(PLAIN, "plain")], 60, seed=seed)
        assert all(a != b for a, b in pairwise(each)) and each[0] == "traded"
        assert all(set(each[i:i + 11]) == {"traded", "doubles", "paradiddle", "bell", "roll"} for i in range(50))
        count += Counter(each)
    others = [count[k] for k in ("doubles", "paradiddle", "bell", "roll")]
    assert 1.6 < count["traded"] / (sum(others) / 4) <= 2 and max(others) - min(others) < 40


def test_a_plain_fill_comes_only_before_a_kind_would_come_twice_running(ordinary):
    in_six = {"sig": (6, 8)}
    def six(lanes, name):
        return replace(taken(lanes, name), ticks=2880, notes=tuple(n for n in taken(lanes).notes if n.tick < 2880))
    roll, plain = {"snare": "xxxx........", "tom1": "....xxxx....", "tom4": "........xxxx"}, {"snare": "x.x.........", "tom1": "....x.x.....", "tom4": "........x.x."}
    assert kinds([six(roll, "a"), six(plain, "b")], 5, **in_six) == ["roll", "plain", "roll", "plain", "roll"]
    assert kinds([six(roll, "a")], 3, **in_six) == ["roll"] * 3 and kinds([six(plain, "b")], 3, **in_six) == ["plain"] * 3


def test_a_paradiddle_is_dealt_only_where_a_recorded_fill_of_the_size_suits(ordinary):
    assert kinds([], 2) == [None, None] and kinds([taken(PLAIN)], 4) == ["paradiddle", "plain"] * 2
    assert kinds([taken(PLAIN)], 2, size="small") == [None, None]
    assert kinds([taken(SMALL, ticks=1920)], 4, size="small") == ["paradiddle", "plain"] * 2 and kinds([taken(SMALL, ticks=1920)], 1) == [None]
    assert {f.ticks for f in dealt([taken(SMALL, ticks=1920)], 6, size="small", bpm=190)} == {1920, 2880}             # three beats, or two
    assert {f.source for f in dealt([taken(PLAIN)], 12) if f.take is None} == {"toms and snare 4", "toms, snare and kick 4"}


def test_a_beat_on_triplets_has_no_paradiddle(ordinary):
    shuffle = [Note(960 * b + t, 60, 10, 49, 90) for b in range(4) for t in (0, 640)]
    toms = [(320 * i, p) for i, p in enumerate((38, 71, 71, 71, 69, 69, 69, 67, 67, 65, 65, 65))]
    take = replace(taken(PLAIN), notes=tuple(Note(t, 60, 10, p, 80 + 3 * i) for i, (t, p) in enumerate(toms)))
    fills = Fills([take], made({}, more=shuffle), random.Random(1))
    assert [fills.choose("large").take for _ in range(3)] == [take] * 3 and dealt([take], 1) == [None]


def test_the_least_used_of_a_kind_is_next_and_a_take_counts_with_its_bell_or_without(ordinary):
    rolls = [taken(extra(ROLL, i), f"r{i}") for i in range(4)]
    doubles = [taken(DOUBLES, "d")]
    each = [n.take.id for n in dealt([*rolls, *doubles], 60) if n.kind == "roll"]
    assert len(each) >= 12 and all(sorted(each[i:i + 4]) == ["r0", "r1", "r2", "r3"] for i in range(0, 12, 4))
    six = [taken(BELL, "a"), taken(extra(BELL, 6), "b")]
    for seed in range(8):
        first, second = [f.take.id for f in dealt(six, 4, seed=seed) if f.take][:2]
        assert first != second


def test_the_nearer_half_and_three_at_least_come_first(ordinary):
    def first(count):
        takes = [taken(extra(ROLL, i), f"r{i}", far=i / 10) for i in range(count)]
        return {next(f.take.id for f in dealt(takes, 3, seed=s) if f.take) for s in range(60)}
    assert first(8) == {"r0", "r1", "r2", "r3"} and first(5) == first(4) == {"r0", "r1", "r2"} and first(2) == {"r0", "r1"}
    ties = [taken(extra(ROLL, i), name) for i, name in enumerate("hgfedcba")]
    assert {next(f.take.id for f in dealt(ties, 3, seed=s) if f.take) for s in range(60)} == set("abcd")


def test_a_small_fill_is_nearest_first_across_both_its_lengths(ordinary):
    three = {"snare": "....xx..........", "tom1": "......xxx.......", "tom4": ".........xxxxxxx"}
    two = {"snare": "........xx......", "tom1": "..........xx....", "tom4": "............xxxx"}
    takes = [*(taken(extra(three, 2 + i), f"3{i}", far=i / 10, ticks=2880) for i in range(3)), *(taken(extra(two, 4 + i), f"2{i}", far=i / 10 + 0.05, ticks=1920) for i in range(3))]
    found = {next(f.take.id for f in dealt(takes, 3, seed=s, size="small", bpm=190) if f.take) for s in range(60)}
    assert found == {"30", "20", "31"}


def test_the_beats_own_song_and_like_categories_come_alone_where_they_have_four(ordinary):
    def of(count, theirs="Death Metal", source=None, **known):
        takes = [*(taken(extra(ROLL, i), f"near{i}", theirs, source) for i in range(count)), *(taken(extra(ROLL, 7 - i), f"else{i}", "Jazz") for i in range(8 - count))]
        return {f.take.id[:4] for f in dealt(takes, 40, **known) if f.take}
    assert of(4, category="METAL 2") == of(4, category="metal") == {"near"} and of(3, category="Metal") == {"near", "else"}
    assert of(4, category="Punk") == of(4) == of(4, category=None) == {"near", "else"}
    assert of(4, None, ("L", "One"), category="Punk", song=("L", "One")) == {"near"}
    assert of(4, None, ("L", "Two"), category="Punk", song=("L", "One")) == of(4, None, ("L", "Two"), category="Punk") == {"near", "else"}


def test_the_page_says_which_fills_come_alone():
    assert holds(section("docs/usage.md", "### groovebin arrange"), "Fills from the beat's own group, or from a category with a word in common with "
                 "its own, are taken alone where there are enough of them, and `--category` holds the recorded ones to the ones named.")


def test_like_takes_are_counted_for_each_kind_and_length(ordinary):
    takes = [*(taken(extra(ROLL, i), f"near{i}") for i in range(4)), taken(extra(ROLL, 5), "other", "Jazz"), taken(DOUBLES, "jazzy", "Jazz"), taken(TRADED, "near5")]
    each = {f.take.id for f in dealt(takes, 40, category="Metal") if f.take}
    assert "jazzy" in each and "other" not in each


def test_categories_named_hold_the_recorded_fills_to_them(ordinary):
    takes = [*(taken(extra(ROLL, i), f"m{i}") for i in range(4)), taken(extra(ROLL, 5), "j", " Jazz"), taken(extra(ROLL, 6), "none", None)]
    assert {f.take and f.take.id for f in dealt(takes, 8, categories=["jazz"], category="Metal")} == {"j", None}
    assert {f.take.id for f in dealt(takes, 30, categories=["Metal", "Jazz"], category="Metal") if f.take} == {"m0", "m1", "m2", "m3", "j"}
    assert dealt(takes, 2, categories=["Polka"]) == [None, None] and dealt(takes, 1, categories=["Metals"]) == [None]


def test_the_less_ordinary_half_is_left_out():
    odd = {"snare": "xx.x.x..........", "tom1": "......xx.x......", "tom4": "..........x.xx.x"}
    common = [taken(extra(LARGE, i), f"c{i}") for i in range(5)]
    assert not {"odd"} & {f.take.id for f in dealt([*common, taken(odd, "odd")], 30) if f.take}
    small = {"snare": "........xx......", "tom1": "..........xx....", "tom4": "............xxxx"}
    takes = [*common, taken(odd, "odd"), taken(small, "small", ticks=1920)]                    # the one of its length, and no more ordinary
    assert {f.take.id for f in dealt(takes, 6, size="small") if f.take} == {"small"} and "odd" not in {f.take.id for f in dealt(takes, 30) if f.take}


def test_the_middle_one_is_ordinary_enough_for_its_length(monkeypatch):
    shares = {"a": 3.0, "b": 2.0, "c": 1.0}
    small = [taken(extra(SMALL, 4 + i), name, ticks=1920) for i, name in enumerate("bc")]
    monkeypatch.setattr(_fills.Ordinary, "score", lambda self, row: shares["a" if len(row) == 16 else "b" if row[0].endswith("k") else "c"])
    assert {f.take.id for f in dealt([taken(LARGE, "a"), *small], 8, size="small") if f.take} == {"b"}


def test_takes_with_the_same_strokes_are_one_and_a_take_that_does_not_suit_is_none(ordinary):
    late = taken(ROLL, "copy")
    late = replace(late, notes=tuple(replace(n, tick=n.tick + 20, velocity=n.velocity - 1) for n in late.notes))
    assert {f.take.id for f in dealt([taken(ROLL, "first"), late], 6) if f.take} == {"first"}
    flat = replace(taken(ROLL), notes=tuple(replace(n, velocity=100) for n in taken(ROLL).notes))
    assert dealt([flat], 1) == [None]


def test_a_bell_is_added_on_the_kick_there_or_the_beat(ordinary):
    late = replace(taken(BELL), notes=tuple(replace(n, tick=n.tick + 12) if (n.tick, n.pitch) == (1920, 36) else n for n in taken(BELL).notes))
    bare = {k: v for k, v in BELL.items() if k != "kick"} | {"kick": "......xx.x......"}
    for take, tick in ((taken(BELL), 1920), (late, 1932), (taken(bare), 1920)):
        (found,) = {f.notes: f for f in dealt([take], 8) if f.kind == "bell"}.values()
        (bell,) = [n for n in found.notes if n not in take.notes]
        assert (bell.tick, bell.length, bell.channel, bell.pitch, bell.velocity) == (tick, 480, 10, 61, 118) and found.take is take
        assert list(found.notes) == sorted(found.notes, key=lambda n: n.tick) and len(found.notes) == len(take.notes) + 1


def test_a_map_with_no_ride_bell_has_no_fill_with_one(ordinary, monkeypatch):
    monkeypatch.setattr(_fills, "kit", lambda name: replace(kit(name), bell_note=None))
    assert set(kinds([taken(BELL)], 8)) == {"paradiddle", "plain"}


def test_a_fill_is_written_in_the_beats_map_and_one_with_a_stroke_it_has_no_note_for_is_left_out(ordinary, monkeypatch):
    found = dealt([taken(LARGE)], 2, map_name="gm")
    assert [n.pitch for n in next(f for f in found if f.take).notes] == [38, 38, 50, 50, 48, 48, 41, 41]
    assert next(f for f in dealt([taken(LARGE)], 2) if f.take).notes == taken(LARGE).notes
    monkeypatch.setattr(_fills, "translate", lambda pitch, src, dst: None if pitch == 65 else pitch)
    assert dealt([taken(LARGE)], 1, map_name="gm") == [None]


@pytest.mark.parametrize(("src", "dst"), [(a, b) for a in NAMES for b in NAMES if a != b])
def test_every_map_has_a_note_for_every_stroke_of_a_fill(src, dst):
    k = kit(src)
    assert all(translate(p, src, dst) is not None for p in k.kick | k.snare | set(k.toms))


def test_the_same_seed_gives_the_same_fills(ordinary):
    many = [taken(extra(ROLL, i), f"k{i}") for i in range(8)]
    assert dealt(many, 8, seed=3) == dealt(many, 8, seed=3) != dealt(many, 8, seed=4)
