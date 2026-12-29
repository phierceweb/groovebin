"""The song's bars: which bar of the beat plays in each, and what a section's fills do to them."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR, FOUR, MAP, NOTE, OWN_FILL, bar, found, made, steps

from groovebin.events import Note
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._layout import due, lay_out
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.arrange.source import cut

KIT = kit(MAP)
PLAIN = {"kick": "x...x...x...x..."}
TOMS = tuple(Note(t, 60, 10, NOTE["tom2"], 90) for t in (-60, 0, 480, 960))


def laid(beat, text, choose=lambda size: None):
    sections = parse_sections(text)
    return lay_out(beat, cut(beat, sum(s.bars for s in sections)), sections, KIT, choose)


def heard(place, *names, bars):
    return steps([*place.drums, *place.hands, *(n for f in place.fills for n in f.notes)], *names, at=place.start, bars=bars)


@pytest.mark.parametrize(("fills", "sizes"), [
    ("4:small,8:large", "...s...l...s...l"), ("8:large", ".......l.......l"), ("2:large,4:small", ".l.s.l.s.l.s.l.s"),
    ("1:small", "s" * 16), ("3:small,5:large", "..s.ls..sl.s..l."), ("none", "." * 16), ("played", "." * 16)])
def test_the_larger_n_has_a_bar_both_fall_on(fills, sizes):
    (section,) = parse_sections(f"verse 16 fills={fills}")
    assert "".join((due(section, b) or ".")[0] for b in range(1, 17)) == sizes


def test_a_short_beat_starts_again_at_each_section_and_a_long_one_goes_on():
    beat = made({"kick": "x..............."}, {"kick": "....x..........."}, {"kick": "........x......."})
    a, b = laid(beat, "intro 4 | outro 2")
    assert heard(a, "kick", bars=4) == "x...............|....x...........|........x.......|x..............."
    assert heard(b, "kick", bars=2) == "x...............|....x..........." and (b.start, b.end) == (4 * BAR, 6 * BAR)
    a, b = laid(beat, "intro 1 | outro 2")
    assert heard(b, "kick", bars=2) == "....x...........|........x......."


def test_hats_and_rides_are_the_hands_and_the_pedal_and_cymbals_are_not():
    (p,) = laid(made({"closed": "x...", "ride": "..x.", "pedal": "x...", "crash": "x...", "kick": "x..."}), "intro 1")
    assert {n.pitch for n in p.hands} == {49, 60} and {n.pitch for n in p.drums} == {48, 77, 36}


def test_the_beat_plays_on_until_a_fill_laid_in():
    (p,) = laid(made(FOUR), "verse 2 fills=2:small", lambda size: found(1920, TOMS))
    assert heard(p, "closed", bars=2) == "x...x...x...x...|x...x..........."
    assert heard(p, "snare", bars=2) == "....x.......x...|....x..........." and heard(p, "kick", bars=2) == "x.......x.......|x..............."
    (f,) = p.fills
    assert (f.bar, f.start, f.end, f.size, f.kind, f.take) == (2, BAR + 1920, 2 * BAR, "small", "roll", found(0).take)
    assert [n.tick for n in f.notes] == [BAR + 1920 + n.tick for n in TOMS] and p.missing == []


def test_a_stroke_ahead_of_the_fill_goes_with_it_and_one_ahead_of_the_next_bar_stays():
    early = [Note(t, 60, 10, NOTE["kick"], 90) for t in (1920 - 121, 1920 - 120, BAR - 121, BAR - 120)]
    (p,) = laid(made({}, {}, more=early), "verse 2 fills=1:small", lambda size: found(1920))
    assert [n.tick for n in p.drums] == [1799, BAR - 120]


def test_where_no_fill_is_found_the_bar_stays_and_is_named():
    (p,) = laid(made(FOUR, OWN_FILL), "verse 4 fills=1:small,4:large")
    assert p.missing == [(1, "small"), (2, "small"), (3, "small"), (4, "large")]
    assert heard(p, "tom2", bars=4) == "................|........x.x.....|................|........x.x....."


def test_the_beats_own_fill_plays_only_where_fills_are_as_played():
    one, two = PLAIN | {"closed": "x..............."}, PLAIN | {"closed": "..x............."}
    beat = made(OWN_FILL, one, two, OWN_FILL)
    (p,) = laid(beat, "verse 4 fills=none")
    assert heard(p, "closed", bars=4) == "x...............|x...............|..x.............|..x............."   # the first after, the nearest before
    assert p.fills == [] and heard(p, "tom2", "tom4", bars=4).count("x") == 0
    (p,) = laid(beat, "verse 4 fills=played")
    assert [(f.bar, f.start, f.end, f.size, f.kind, f.take) for f in p.fills] == [(1, 960, BAR, *[None] * 3), (4, 3 * BAR + 960, 4 * BAR, *[None] * 3)]
    assert len([n for f in p.fills for n in f.notes]) == 2 * len(bar(OWN_FILL)) - 4 and heard(p, "tom4", bars=1) == "............x.x."


def test_a_stroke_up_to_a_32nd_ahead_of_the_beats_own_fill_is_the_fills():
    early = [Note(960 - ahead, 60, 10, NOTE["kick"], 90) for ahead in (121, 120)]
    (p,) = laid(made(OWN_FILL, more=early), "verse 1 fills=played")
    assert [n.tick for n in p.drums] == [0, 839] and p.fills[0].notes[0].tick == 840


def test_a_fill_laid_over_the_beats_own_stands_on_the_nearest_bar_that_is_not_one():
    (p,) = laid(made(PLAIN | {"closed": "x.x.x.x.x.x.x.x."}, OWN_FILL), "verse 2 fills=2:small", lambda size: found(1920, TOMS))
    assert heard(p, "closed", bars=2) == "x.x.x.x.x.x.x.x.|x.x.x.x........." and len(p.fills) == 1


@pytest.mark.parametrize("extra", [{}, {"pedal": "x...x...x...x..."}])
def test_a_beat_with_no_hat_ride_or_cymbal_plays_every_bar_as_written(extra):
    one, two = {"kick": "x.......x.......", "snare": "....x.......x..."}, {"kick": "x.....x.x.......", "snare": "....x.....x.x.x."}
    (p,) = laid(made(one | extra, two | extra), "verse 4 fills=none")
    assert heard(p, "kick", bars=4) == "|".join([one["kick"], two["kick"]] * 2) and p.fills == []
    (p,) = laid(made(one | extra, two | extra), "verse 2 fills=2:small", lambda size: found(1920, TOMS))
    assert heard(p, "kick", bars=2) == "x.......x.......|x.....x........." and [f.bar for f in p.fills] == [2]


@pytest.mark.parametrize("feet", [
    ("x...x...x...x...", "x...x...x...x...", "x...x..........."), ("x.......x.......",) * 3, ("................", "............x...", "................")])
def test_the_pedal_alone_never_tells_a_fill_from_a_groove(feet):
    lanes = ({"kick": "x.......x.......", "snare": "....x.x.....x.x."}, {"kick": "x.....x.x.......", "tom1": "x.x.x.x.x.x.x.x."},
             {"kick": "x...............", "snare": "....x...xx......", "tom2": "..........xxxxxx"})
    (p,) = laid(made(*(bar | {"pedal": foot} for bar, foot in zip(lanes, feet, strict=True))), "verse 6 fills=none")
    for name in ("kick", "snare", "tom1", "tom2"):
        assert heard(p, name, bars=6) == "|".join([bar.get(name, "." * 16) for bar in lanes] * 2), name
    assert p.fills == [] and heard(p, "pedal", bars=6) == "|".join(feet * 2)


def test_a_cymbal_that_is_only_in_the_hit_a_beat_ends_on_keeps_no_time():
    one, two = {"kick": "x.......x.......", "snare": "....x.x.....x.x."}, {"kick": "x.....x.x.......", "snare": "....x.x.x...x..."}
    beat = made(one, two, {"kick": "x...............", "crash": "x..............."})
    (p,) = laid(beat, "verse 4 fills=none")
    assert heard(p, "kick", bars=4) == "|".join([one["kick"], two["kick"]] * 2) and p.fills == []
    (p,) = laid(beat, "verse 3 fills=none")                                  # nor where it plays
    assert heard(p, "kick", bars=3) == f"{one['kick']}|{two['kick']}|x..............." and heard(p, "crash", bars=3).count("x") == 1 and p.fills == []


def test_a_hat_in_a_bar_past_the_sections_still_tells_the_beats_fills():
    groove, stops = {"kick": "x.......x......."}, {"kick": "x.....x.x.......", "snare": "....x.x.x...x..."}
    (p,) = laid(made(groove, stops, {"closed": "x...x...x...x..."}), "verse 2 fills=none")
    assert heard(p, "kick", bars=2) == "|".join([groove["kick"]] * 2) and heard(p, "snare", bars=2) == "|".join(["." * 16] * 2)


def test_a_pedal_that_plays_on_through_a_fill_does_not_hide_it_where_cymbals_keep_time():
    ridden = {"kick": "x.......x.......", "crash": "x...x...x...x...", "pedal": "x...x...x...x..."}
    (p,) = laid(made(ridden, ridden | {"crash": "x...x...........", "tom2": "........xxxxxxxx"}), "verse 2 fills=none")
    assert heard(p, "crash", bars=2) == "|".join([ridden["crash"]] * 2) and heard(p, "tom2", bars=2) == "|".join(["." * 16] * 2)


def test_one_cymbal_anywhere_in_the_beat_tells_its_fills_from_its_grooves():
    one, two = {"kick": "x...............", "crash": "............x..."}, {"kick": "..x.............", "snare": "....x.....x.x.x."}
    (p,) = laid(made(one, two), "verse 2 fills=none")
    assert heard(p, "kick", bars=2) == "x...............|x..............."


def test_a_beat_that_is_all_fills_is_left_as_it_is():
    (p,) = laid(made(OWN_FILL), "verse 2 fills=none")
    assert heard(p, "tom2", bars=2) == "........x.x.....|........x.x....." and [f.size for f in p.fills] == [None, None]


def test_a_fill_that_opens_the_song_starts_on_its_first_tick_with_what_comes_ahead_of_it():
    first, second = laid(made(PLAIN), "verse 2 fills=1:large", lambda size: found(BAR, TOMS))[0].fills
    assert [n.tick for n in first.notes] == [0, 0, 480, 960] and [n.tick - BAR for n in second.notes] == [-60, 0, 480, 960]
