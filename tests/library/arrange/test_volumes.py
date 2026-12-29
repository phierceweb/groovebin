"""Volumes: which drums are flat, the take that lends them others, a fill's level, and hands that leap."""

from __future__ import annotations

from dataclasses import replace

import pytest
from arrange_fixture import BAR, MAP, NOTE, library, made, smf

from groovebin.events import Note
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._layout import Fill, Place
from groovebin.library.arrange.sections import Section
from groovebin.library.arrange._volumes import Lender, even_hands, find_lender, flat_drums, lend, level_fills, sameness
from groovebin.library.search import full_rows

KIT = kit(MAP)


def note(tick, name, velocity, length=60):
    return Note(tick, length, 10, NOTE[name], velocity)


def place(drums=(), hands=(), fills=(), start=0, bars=4):
    return Place(Section("verse", bars), start, start + bars * BAR, list(drums), list(hands), list(fills))


@pytest.mark.parametrize(("velocities", "share"), [
    ([100, 100, 100, 90, 80], 0.6), ([100, 100, 90, 80], 0.5), ([64, 64, 63, 63, 63], 1.0), ([63, 1], 0.0), ([], 0.0), ([90], 1.0)])
def test_sameness_is_of_strokes_at_64_or_over(velocities, share):
    assert sameness(velocities) == share


def test_a_drum_is_flat_at_60_percent_over_the_whole_song():
    flat, lively = [100, 100, 100, 90, 80], [100, 100, 90, 80]
    def strokes(name, velocities):
        return [note(i, name, v) for i, v in enumerate(velocities)]
    assert flat_drums([place(strokes("kick", flat) + strokes("snare", lively), strokes("closed", flat))], KIT) == ("kick", "hands")
    assert flat_drums([place(strokes("kick", lively)), place(strokes("kick", [100, 100]))], KIT) == ("kick",)
    assert flat_drums([place(strokes("kick", [64, 64, 64, 90, 80]))], KIT) == ("kick",) and flat_drums([place(strokes("kick", [63] * 9 + [90, 80]))], KIT) == ()
    assert flat_drums([place(strokes("tom1", flat) + strokes("pedal", flat) + strokes("crash", flat))], KIT) == ()
    assert flat_drums([place(fills=[Fill(1, 0, BAR, strokes("snare", flat))])], KIT) == ()


LENDER = Lender("l", 2, {"kick": ((0, 0, 110), (0, 8, 111), (1, 0, 112)), "snare": ((0, 4, 101),), "hands": ()})


def test_a_flat_drum_takes_the_lenders_stroke_at_its_bar_and_sixteenth_else_its_next_in_turn():
    kicks = [note(t, "kick", 100) for t in (0, 1920, 2160, BAR, BAR + 960, 2 * BAR, 3 * BAR - 120, 3 * BAR + 1920, 3 * BAR + 2160)]
    p = place([*kicks, note(960, "snare", 100), note(960, "tom1", 100)], [note(0, "closed", 100)])
    lend([p], made({}), KIT, LENDER, ("kick", "hands"))
    #  bar 1: beats 1 and 3, then turn 1; bar 2 its own, then turn 2; bar 3 is bar 1 again; one ahead of bar 4 is bar 2's; then turns 3 and 1
    assert [n.velocity for n in p.drums if n.pitch == 36] == [98, 99, 98, 100, 99, 98, 100, 100, 98]           # 110 to 112, by 100 / 112
    assert [n.velocity for n in p.drums if n.pitch != 36] == [100, 100] and p.hands[0].velocity == 100     # not flat; none to lend


def test_flat_hands_take_the_lenders_and_a_stroke_counts_on_the_sixteenth_nearest_it():
    lender = Lender("l", 1, {"hands": ((0, 0, 82), (0, 4, 86), (0, 8, 90))})
    p = place([note(0, "kick", 100)], [note(100, "closed", 90), note(860, "ride", 90), note(1920, "a", 64), note(1920, "pedal", 90)], bars=1)
    lend([p], made({}), KIT, lender, ("kick", "hands"))
    assert [n.velocity for n in p.hands] == [82, 86, 90, 90] and p.drums[0].velocity == 100


def test_the_bar_and_the_turn_are_the_songs_and_soft_strokes_and_fills_keep_theirs():
    first = place([note(240, "kick", 100), note(480, "kick", 63), note(720, "kick", 64)], fills=[Fill(1, 1920, BAR, [note(1920, "kick", 100)])], bars=1)
    second = place([note(BAR, "kick", 100), note(BAR + 240, "kick", 100)], start=BAR, bars=1)
    lend([first, second], made({}), KIT, LENDER, ("kick",))
    assert [n.velocity for n in first.drums] == [98, 63, 99] and first.fills[0].notes[0].velocity == 100
    assert [n.velocity for n in second.drums] == [100, 100]
    assert [n.tick for n in (*first.drums, *second.drums)] == [240, 480, 720, BAR, BAR + 240]


def test_each_drum_keeps_its_own_level_the_loudest_lent_being_its_commonest():
    lender = Lender("l", 1, {"kick": ((0, 0, 120), (0, 4, 90), (0, 8, 96)), "snare": ((0, 2, 80), (0, 6, 100))})
    p = place([*(note(t, "kick", v) for t, v in ((0, 100), (960, 100), (1920, 100), (2880, 127))), note(480, "snare", 110), note(1440, "snare", 110)], bars=1)
    lend([p], made({}), KIT, lender, ("kick", "snare", "hands"))
    assert [n.velocity for n in p.drums if n.pitch == 36] == [100, 75, 80, 100] and [n.velocity for n in p.drums if n.pitch == 38] == [88, 110]


def test_no_lent_stroke_goes_under_64_and_soft_ones_do_not_set_the_level():
    lender = Lender("l", 1, {"kick": ((0, 0, 127), (0, 4, 90)), "snare": ((0, 0, 90),)})
    p = place([note(0, "kick", 80), note(960, "kick", 80), *(note(t, "kick", 30) for t in (100, 200, 300)), note(0, "snare", 50)], bars=1)
    lend([p], made({}), KIT, lender, ("kick", "snare"))
    assert [n.velocity for n in p.drums] == [80, 64, 30, 30, 30, 50]


KICKS, SNARES = [100, 104, 108, 112, 101, 105, 109, 113], [102, 106, 110, 114, 103, 107, 111, 115]
HATS = [80, 90, 100, 110]


def groove(kicks=KICKS, snares=SNARES, hats=HATS, bars=4, shift=0):
    """Kick on 1 and 3, snare on 2 and 4 and a hat a beat, their velocities in turn."""
    out = []
    for b in range(bars):
        for q in range(4):
            drum, each = (("kick", kicks) if q % 2 == 0 else ("snare", snares))
            out.append(note(b * BAR + q * 960 + (shift if q == 2 else 0), drum, each[(2 * b + q // 2) % len(each)]))
            if hats:
                out.append(note(b * BAR + q * 960, "closed", hats[(4 * b + q) % len(hats)]))
    return out


FLAT = made(*[{"kick": "x.......x.......", "snare": "....x.......x...", "closed": "x...x...x...x..."}] * 4, id="me", category="Metal")


def lenders(tmp_path, files, flat=("kick",), categories=(), beat=FLAT):
    data = {name: smf(notes, **{"bpm": 120, "end": BAR * how.pop("bars", 4), **how}) for name, (notes, how) in
            ((n, (v, {}) if isinstance(v, list) else (v[0], dict(v[1]))) for n, v in files.items())}
    db = library(tmp_path, data)
    found = find_lender(db, beat, flat, categories)
    names = {r["id"]: f"{r['category']}/{r['variant']}" for r in full_rows(db)}
    return None if found is None else names[found.id], found


@pytest.mark.parametrize(("notes", "how", "lends"), [
    (groove(), {}, True), (groove(bars=3), {"bars": 3}, False), (groove(bars=16), {"bars": 16}, True), (groove(bars=17), {"bars": 17}, False),
    (groove(), {"bpm": 138}, True), (groove(), {"bpm": 138.2}, False), (groove(), {"bpm": 102}, True), (groove(), {"bpm": 101.8}, False), (groove(), {"bpm": None}, False),
    (groove(kicks=[100, 100, 104, 108, 100, 112, 116, 120]), {}, False),       # 3 of 8 at one velocity
    (groove(kicks=[100, 100, 104, 104, 108, 108, 112, 112]), {}, True),
    (groove(kicks=[100] * 4 + [*range(104, 112)], bars=6), {"bars": 6}, True),                  # a third
    (groove(snares=[100, 100, 104, 108, 100, 112, 116, 120]), {}, False),
    (groove(kicks=[96, 97, 98, 99, 100, 101, 102, 103]), {}, False),           # their middle is under 100
    (groove(kicks=[96, 97, 98, 99, 101, 102, 103, 104]), {}, True),
    (groove(snares=[96, 97, 98, 99, 100, 101, 102, 103]), {}, False),
    (groove(kicks=[63, *KICKS[1:]]), {}, False),                               # seven loud kicks
    (groove(snares=[40, 41, *SNARES[2:]]), {}, True), (groove(snares=[40, 41, 42, *SNARES[3:]]), {}, False)])      # six loud snares, then five
def test_what_can_lend(tmp_path, notes, how, lends):
    assert (lenders(tmp_path, {"Rock/One/Beat.mid": (notes, how)})[0] is not None) == lends


def test_a_fill_the_beat_itself_and_a_copy_of_it_do_not_lend(tmp_path):
    assert lenders(tmp_path / "a", {"Rock/One/Fill.mid": groove()})[0] is None
    copy = made({}, {}, {}, {}, more=groove())
    assert lenders(tmp_path / "b", {"Rock/One/Beat.mid": groove()}, beat=copy)[0] is None
    assert lenders(tmp_path / "c", {"Rock/One/Beat.mid": groove(kicks=[*KICKS[1:], 99])}, beat=copy)[0] == "Rock/Beat"


@pytest.mark.parametrize(("hats", "lends"), [([90] * 4, False), ([90, 90, 91, 92], True), ([], False), ([90, 90, 90, 91, 92], False)])
def test_where_the_hands_are_flat_the_lenders_are_not(tmp_path, hats, lends):
    files = {"Rock/One/Beat.mid": groove(hats=hats, bars=5 if len(hats) == 5 else 4)}
    assert (lenders(tmp_path, files | {}, flat=("kick", "hands"))[0] is not None) == lends
    assert lenders(tmp_path / "x", files)[0] == "Rock/Beat"


def test_a_take_in_another_map_does_not_lend(tmp_path):
    files = {"Rock/One/Beat.mid": groove()}
    other = made({}, more=[replace(n, velocity=100) for n in groove(hats=[])], map_name="gm")
    assert lenders(tmp_path, files, beat=other)[0] is None


def test_the_rhythm_is_the_kick_and_snares_alone_and_the_tempo_the_nearest_either_way(tmp_path):
    hats = [note(b * BAR + 240 + 480 * i, "closed", 90 + i) for b in range(4) for i in range(8)]
    snare = [note(b * BAR + 480, "snare", 107 + b) for b in range(4)]
    assert lenders(tmp_path / "1", {"Rock/One/Hats.mid": [*groove(), *hats], "Rock/One/Snare.mid": [*groove(), *snare]})[0] == "Rock/Hats"
    assert lenders(tmp_path / "2", {"Rock/One/A.mid": (groove(), {"bpm": 110}), "Rock/One/B.mid": (groove(), {"bpm": 121})})[0] == "Rock/B"


def test_the_nearest_rhythm_lends_then_the_category_then_the_tempo(tmp_path):
    near, far = groove(), [*groove(), *(note(b * BAR + 480, "kick", 107 + b) for b in range(4))]
    assert lenders(tmp_path / "1", {"Metal/One/Far.mid": far, "Rock/One/Near.mid": (near, {"bpm": 135})})[0] == "Rock/Near"
    same = {"Metal/One/A.mid": (near, {"bpm": 135}), "Rock/One/B.mid": (near, {"bpm": 121}), "Jazz/One/C.mid": (near, {"bpm": 122})}
    assert lenders(tmp_path / "2", same)[0] == "Metal/A" and lenders(tmp_path / "3", same, categories=["jazz"])[0] == "Jazz/C"
    assert lenders(tmp_path / "4", same, beat=replace(FLAT, category=None))[0] == "Rock/B"


def test_a_lender_lends_its_loud_strokes_but_those_over_20_under_their_middle(tmp_path):
    kicks = [100, 104, 108, 112, 86, 85, 109, 113]                           # their middle is 106
    _, found = lenders(tmp_path, {"Rock/One/B.mid": groove(kicks=kicks)})
    assert found.bars == 4 and found.strokes["kick"] == ((0, 0, 100), (0, 8, 104), (1, 0, 108), (1, 8, 112), (2, 0, 86), (3, 0, 109), (3, 8, 113))
    hats = [70, 75, 80, 63, 85, 60, 78, 64]                                  # their middle is 76.5, and two are not loud
    early = groove(hats=hats, bars=4)
    _, soft = lenders(tmp_path / "2", {"Rock/One/B.mid": [replace(n, tick=n.tick - 100) if n.tick % BAR == 960 else n for n in early]}, flat=("hands",))
    assert {v for *_, v in soft.strokes["hands"]} == {70, 75, 80, 85, 78, 64} and {s for _, s, _ in soft.strokes["hands"]} == {0, 4, 8, 12}
    assert [v for *_, v in found.strokes["snare"]] == SNARES and {s for _, s, _ in found.strokes["snare"]} == {4, 12}


def test_a_fill_is_levelled_to_the_middle_of_its_sections_kick_and_snare():
    drums = [note(0, "kick", 120), note(960, "snare", 110), note(1920, "kick", 100), note(480, "snare", 40), note(0, "tom1", 64)]
    laid, own = [note(3000, "tom1", 80), note(3200, "tom1", 100), note(3400, "tom2", 60), note(3500, "tom2", 110)], [note(3000, "tom1", 80)]
    p = place(drums, fills=[Fill(1, 2880, BAR, laid, "small"), Fill(2, 2880, BAR, own)])
    level_fills(p, KIT)
    assert [n.velocity for n in p.fills[0].notes] == [88, 110, 66, 121] and p.fills[1].notes == own      # 100 to 110
    bare = place([note(0, "tom1", 100)], fills=[Fill(1, 2880, BAR, laid, "small")])
    level_fills(bare, KIT)
    assert bare.fills[0].notes == laid


def test_the_level_is_of_both_drums_and_of_soft_strokes_where_there_are_no_others():
    def levelled(drums, *velocities):
        p = place(drums, fills=[Fill(1, 2880, BAR, [note(3000 + i, "tom1", v) for i, v in enumerate(velocities)], "small")])
        level_fills(p, KIT)
        return [n.velocity for n in p.fills[0].notes]
    assert levelled([note(0, "kick", 80), note(960, "snare", 120)], 90) == [100]
    assert levelled([note(0, "kick", 64), note(960, "snare", 30)], 100, 1) == [64, 1]
    assert levelled([note(0, "kick", 40), note(960, "snare", 60)], 100) == [50] and levelled([note(0, "kick", 100)], 50, 40, 30) == [125, 100, 75]
    assert levelled([note(0, "kick", 120)], 80, 100, 120, 100, 50) == [85, 106, 127, 106, 53]                  # 120 by six fifths would pass 127, so all go up less
    assert levelled([note(0, "kick", 10)], 100, 4) == [10, 1]


def evened(strokes, sig=(4, 4)):
    p = place(hands=[note(t, "closed", v) for t, v in strokes])
    even_hands(p, made({}, sig=sig))
    return p.evened, [n.velocity for n in p.hands]


def test_quarter_note_hats_that_leap_keep_a_quarter_of_their_distance_from_the_middle():
    assert evened([(0, 100), (960, 75), (1920, 100), (2880, 104)]) == (True, [100, 94, 100, 101])
    assert evened([(0, 100), (960, 76), (1920, 100), (2880, 104)]) == (False, [100, 76, 100, 104])


def test_loud_and_soft_strokes_at_two_places_in_the_beat_are_left_and_each_place_has_its_own_middle():
    assert evened([(480 * i, 100 if i % 2 == 0 else 60) for i in range(8)]) == (False, [100, 60] * 4)
    assert evened([(0, 100), (480, 56), (960, 100), (1920, 70), (2400, 64)]) == (True, [100, 59, 100, 92, 61])
    assert evened([(0, 100), (960 - 100, 70)])[0] and not evened([(0, 100), (960 - 121, 70)])[0]
    assert evened([(0, 100), (1440, 70)], sig=(6, 8))[0] and not evened([(0, 100), (960, 70)], sig=(6, 8))[0]
