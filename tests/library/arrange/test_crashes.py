"""How many crashes a section gets, on which beats, on which cymbal and how loud."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR, FOUR, MAP, NOTE, found, made

from groovebin.events import Note
from groovebin.library.arrange._crashes import place_crashes, voice_crashes
from groovebin.library.arrange._hands import set_hands
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._layout import lay_out
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.arrange.source import cut

KIT = kit(MAP)
EVERY = {"kick": "x...x...x...x...", "closed": "x...x...x...x..."}


def crashed(beat, text, choose=lambda size: None):
    sections = parse_sections(text)
    places = lay_out(beat, cut(beat, sum(s.bars for s in sections)), sections, KIT, choose)
    for p in places:
        set_hands(p, beat, KIT)
        place_crashes(p, beat, KIT)
    voice_crashes(places, beat, KIT)
    return places


def where(beat, text, **how):
    (p,) = crashed(beat, text, **how)
    return [(c.tick // beat.bar + 1, c.tick % beat.bar // beat.beat + 1) for c in p.crashes]


@pytest.mark.parametrize(("rate", "bars", "count"), [
    ("0", 8, 0), ("0.125", 8, 1), ("0.125", 4, 1), ("0.125", 3, 0), ("0.25", 8, 2), ("0.75", 8, 6), ("0.75", 6, 5), ("0.1", 5, 1),
    ("0.7", 45, 32), ("1", 8, 8), ("4", 3, 12)])
def test_a_section_asks_for_its_rate_times_its_bars_a_half_rounded_up(rate, bars, count):
    (p,) = crashed(made(EVERY), f"verse {bars} crashes={rate} fills=none")
    assert p.asked == len(p.crashes) == count


def test_the_downbeats_are_first_spread_over_every_eight_bars_then_beats_3_4_and_2():
    beat, order = made(EVERY), []
    for n in range(1, 65):
        now = where(beat, f"verse 16 crashes={n / 16} fills=none")
        order += [w for w in now if w not in order]
        assert sorted(order) == now
    spread = [1, 9, 5, 13, 3, 11, 7, 15, 2, 10, 6, 14, 4, 12, 8, 16]
    assert order == [(b, q) for q in (1, 3, 4, 2) for b in spread]


def test_the_beats_from_the_middle_one_come_first_in_other_meters():
    waltz = made({"kick": "x...x...x..."}, sig=(3, 4))
    assert where(waltz, "verse 1 crashes=2 fills=none") == [(1, 1), (1, 2)]
    five = made({"kick": "x...x...x...x...x..."}, sig=(5, 4))
    assert [where(five, f"verse 1 crashes={n} fills=none")[-1] for n in (1, 2, 3)] == [(1, 1), (1, 3), (1, 4)]
    six = made({"kick": "x.....x....."}, sig=(6, 8))
    assert where(six, "verse 1 crashes=2 fills=none") == [(1, 1), (1, 2)]


def test_the_downbeat_after_a_fill_comes_before_the_spread_and_none_is_in_a_fill():
    def choose(size):
        return found(BAR // 2, (Note(0, 60, 10, 38, 100), Note(960, 60, 10, 36, 100)))
    assert where(made(EVERY), "verse 8 crashes=0.25 fills=3:small", choose=choose) == [(1, 1), (4, 1)]
    assert where(made(EVERY), "verse 8 crashes=0.375 fills=3:small", choose=choose) == [(1, 1), (4, 1), (7, 1)]
    a, b = crashed(made(EVERY), "verse 5 crashes=0 fills=none | verse 8 crashes=0.25 fills=3:small", choose)
    assert [c.tick // BAR + 1 for c in b.crashes] == [6, 9] and a.crashes == []
    (p,) = crashed(made(EVERY), "verse 1 crashes=4 fills=1:small", choose)
    assert [c.tick for c in p.crashes] == [0, 960] and p.asked == 4         # two beats left of the groove


@pytest.mark.parametrize(("bpm", "late", "count"), [(120, 38, 1), (120, 39, 0), (60, 19, 1), (60, 20, 0), (None, 38, 1), (None, 39, 0), (125, 40, 1), (125, 41, 0)])
def test_a_crash_lands_on_a_kick_or_snare_within_20_ms_of_the_beat(bpm, late, count):
    for drum in ("kick", "snare"):
        for tick in (BAR + late, BAR - late):
            (p,) = crashed(made({}, {}, bpm=bpm, more=[Note(tick, 60, 10, NOTE[drum], 90)]), "verse 2 crashes=4 fills=none")
            assert [c.tick for c in p.crashes] == [tick] * count
    assert where(made({"tom1": "x...", "pedal": "x..."}), "verse 1 crashes=1 fills=none") == []


def test_the_nearer_of_two_strokes_has_the_crash():
    beat = made({}, more=[Note(960 - 30, 60, 10, 36, 90), Note(960 + 10, 60, 9, 38, 90)])
    (p,) = crashed(beat, "verse 1 crashes=1 fills=none")
    assert [(c.tick, c.length, c.channel) for c in p.crashes] == [(970, 240, 9)]


def test_a_crash_takes_the_place_of_the_hand_strokes_within_a_32nd():
    beat = made({"kick": "x..............."}, more=[Note(t, 60, 10, 49, 90) for t in (0, 120, 121, 960)])
    (p,) = crashed(beat, "verse 1 crashes=1 fills=none")
    assert [n.tick for n in p.hands] == [121, 960]


def test_the_two_cymbals_take_turns_through_the_song():
    places = crashed(made(EVERY), "verse 3 crashes=1 fills=none | intro 1 | chorus 2 crashes=1 fills=none")
    assert [[c.pitch for c in p.crashes] for p in places] == [[77, 79, 77], [], [79, 77]]


@pytest.mark.parametrize(("strokes", "text", "loud"), [
    ([(0, 36, 90)], "", 108), ([(0, 36, 108)], "", 108), ([(0, 36, 121)], "", 121), ([(0, 36, 90), (30, 38, 125)], "", 125),
    ([(0, 36, 90), (39, 38, 125)], "", 108), ([(0, 36, 121)], " crash-velocity=60", 60), ([(0, 36, 90)], " crash-velocity=127", 127)])
def test_a_crash_is_as_loud_as_what_it_lands_on_and_108_or_more_or_as_typed(strokes, text, loud):
    beat = made({}, more=[Note(t, 60, 10, p, v) for t, p, v in strokes])
    (p,) = crashed(beat, f"verse 1 crashes=1 fills=none{text}")
    assert [c.velocity for c in p.crashes] == [loud]


def test_crashes_as_played_are_the_beats_own():
    (p,) = crashed(made(FOUR | {"crash": "x.......x......."}), "intro 2")
    assert p.crashes == [] and p.asked == 0 and [n.tick for n in p.drums if n.pitch == 77] == [0, 1920, BAR, BAR + 1920]


def test_four_thousand_bars_take_a_moment():
    (p,) = crashed(made(EVERY), "verse 4096 crashes=4 fills=none")
    assert len(p.crashes) == 16384 and p.hands == []
