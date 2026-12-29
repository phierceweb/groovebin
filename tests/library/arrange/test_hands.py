"""What a section's hands play, the beat's own crashes among them, and the hat that opens into the next section."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR, FOUR, NOTE, found, made, steps

from groovebin.events import Note
from groovebin.library.arrange._hands import lift_pedal, open_up, opening, set_hands
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._layout import lay_out
from groovebin.library.arrange.arrange import arrange
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.arrange.source import cut

EVERY = {"closed": "x...............", "shaft": "..x.............", "a": "....x...........", "bell": "......x.........",
         "ride": "........x.......", "ride2": "..........x.....", "pedal": "............x..."}
NAMES = {pitch: name for name, pitch in NOTE.items()}


def played(beat, text, choose=lambda size: None):
    places = lay_out(beat, cut(beat, 64), parse_sections(text), kit(beat.map), choose)
    for p in places:
        set_hands(p, beat, kit(beat.map))
        lift_pedal(p, beat, kit(beat.map))
    return places


def hands(place):
    return " ".join(NAMES[n.pitch] for n in place.hands)


@pytest.mark.parametrize(("setting", "found", "pedals"), [
    ("closed", "closed shaft closed closed closed closed", 1), ("slight", "a a a a a a", 0), ("open", "c c c c c c", 0),
    ("ride", "ride ride ride ride ride ride2", 1), ("played", "closed shaft a bell ride ride2", 1)])
def test_every_hat_and_ride_becomes_the_sections(setting, found, pedals):
    (p,) = played(made(EVERY), f"intro 1 hands={setting}")
    assert hands(p) == found and sum(n.pitch == NOTE["pedal"] for n in p.drums) == pedals
    assert [(n.tick, n.velocity) for n in p.hands] == [(480 * i, 100) for i in range(6)]


def test_closed_is_the_beats_commonest_closed_note_and_the_maps_own_where_it_has_none():
    shafts = {"shaft": "x...x...........", "closed": "..x.............", "a": "........x......."}
    assert hands(played(made(shafts), "intro 1 hands=closed")[0]) == "shaft closed shaft shaft"
    assert hands(played(made({"ride": "x...x..........."}), "intro 1 hands=closed")[0]) == "closed closed"
    assert hands(played(made({"closed": "x...", "shaft": "..x."}), "intro 1 hands=closed")[0]) == "closed shaft"


def test_a_kit_with_one_open_hat_plays_it_for_slight_and_open():
    beat = made(more=[Note(0, 60, 10, 42, 90), Note(480, 60, 10, 51, 90)], map_name="gm")
    beat = made({}, more=beat.notes, map_name="gm")
    for setting in ("slight", "open"):
        assert {n.pitch for n in played(beat, f"intro 1 hands={setting}")[0].hands} == {46}


def test_two_strokes_that_become_one_note_on_a_tick_are_the_louder():
    beat = made({"closed": "o...x...", "ride": "X...o...", "a": "..x....."})
    (p,) = played(beat, "intro 1 hands=ride")
    assert [(n.tick, n.velocity) for n in p.hands] == [(0, 120), (480, 100), (960, 100)]
    assert len(played(beat, "intro 1")[0].hands) == 5                       # as played, they are two notes


def test_the_beats_crashes_become_hand_strokes_moved_to_the_hands_middle_velocity():
    beat = made({"closed": "..o.o.o.x.......", "crash": "X...........X...", "china": "..............o."})
    (p,) = played(beat, "verse 1 fills=none")
    assert hands(p) == "closed closed closed closed closed closed closed"      # the crashes' middle, 120, goes to the hands', 70
    assert [n.velocity for n in p.hands] == [70, 70, 70, 70, 100, 70, 20] and not [n for n in p.drums if n.pitch in (77, 81)]


def test_a_crash_with_a_hand_stroke_within_a_32nd_goes():
    def left(*ticks):
        beat = made({"closed": "x...x..........."}, more=[Note(t, 60, 10, 77, 100) for t in ticks])
        return [n.tick for n in played(beat, "verse 1 fills=none")[0].hands]
    assert left(120) == [0, 960] and left(121) == [0, 121, 960] and left(840) == [0, 960] and left(839) == [0, 839, 960]
    assert left(1920, 2040) == [0, 960, 1920] and left(1920, 2041) == [0, 960, 1920, 2041]     # two crashes together
    assert left(100, 200) == [0, 200, 960] and left(1920, 2020, 2120) == [0, 960, 1920, 2120]      # one gone takes no other with it


def test_a_section_of_no_crashes_turns_the_beats_own_into_hand_strokes_within_1_and_127():
    (p,) = played(made({"closed": "s.s.s...........", "crash": "......x...X.....", "china": "............s..."}), "verse 1 crashes=0 fills=none")
    assert [n.velocity for n in p.hands] == [40, 40, 40, 40, 60, 1] and {n.pitch for n in p.hands} == {49} and p.drums == []
    (p,) = played(made({"closed": "X.X.X...........", "crash": "......s...o...X."}), "verse 1 crashes=0 fills=none")
    assert [n.velocity for n in p.hands] == [120, 120, 120, 90, 120, 127]


def test_a_beat_that_keeps_time_on_cymbals_keeps_their_velocities_and_as_played_plays_them_on_the_ride():
    beat = made({"crash": "X...x...o...s..."})
    (p,) = played(beat, "chorus 1 fills=none")
    assert hands(p) == "ride ride ride ride" and [n.velocity for n in p.hands] == [120, 100, 70, 40] and not p.bare
    (p,) = played(beat, "chorus 1 fills=none crashes=played")
    assert p.hands == [] and len(p.drums) == 4
    (p,) = played(beat, "intro 1 crashes=1")                                 # no hat or ride for hands as played to take
    assert hands(p) == "ride ride ride ride" and [n.velocity for n in p.hands] == [120, 100, 70, 40] and p.drums == []
    (p,) = played(made({"crash": "x...", "ride": "..xx", "closed": ".x.."}), "intro 1 crashes=1")
    assert hands(p) == "ride closed ride ride"


def test_two_cymbals_struck_as_one_become_one_hand_stroke_each_time():
    beat = made({"kick": "x.......x.......", "crash": "x.......x......."}, more=[Note(t + 20, 60, 10, NOTE["china"], 100) for t in (0, 1920)])
    (p,) = played(beat, "chorus 1 fills=none")
    assert [n.tick for n in p.hands] == [0, 1920] and len(p.drums) == 2 and not p.bare


def test_of_two_cymbals_struck_as_one_the_louder_is_the_hands_velocity():
    for first, second, heard in ((40, 110, 110), (110, 40, 110), (70, 70, 70)):
        beat = made({}, more=[Note(0, 60, 10, NOTE["crash"], first), Note(120, 60, 10, NOTE["china"], second), Note(960, 60, 10, NOTE["crash"], 50)])
        (p,) = played(beat, "chorus 1 fills=none")
        assert [(n.tick, n.velocity) for n in p.hands] == [(0, heard), (960, 50)], (first, second)
        beat = made({}, more=[Note(0, 60, 10, NOTE["crash"], 50), Note(960, 60, 10, NOTE["crash"], first), Note(1080, 60, 10, NOTE["china"], second)])
        assert [(n.tick, n.velocity) for n in played(beat, "chorus 1 fills=none")[0].hands] == [(0, 50), (960, heard)], (first, second)


def test_the_louder_of_two_cymbals_moves_to_the_hands_level_and_one_under_a_hat_adds_nothing():
    hats = {"closed": "o.......o.......", "snare": "............x..."}
    for first, second in ((60, 100), (100, 60)):                                # the two strokes' middle, 95, goes to the hats', 70
        beat = made(hats, more=[Note(960, 60, 10, NOTE["crash"], first), Note(1060, 60, 10, NOTE["china"], second), Note(3360, 60, 10, NOTE["crash"], 90)])
        (p,) = played(beat, "verse 1 crashes=0 fills=none")
        assert [(n.tick, n.velocity) for n in p.hands] == [(0, 70), (960, 75), (1920, 70), (3360, 65)], (first, second)
    beat = made({"closed": "o..............."}, more=[Note(1180, 60, 10, NOTE["closed"], 70), Note(960, 60, 10, NOTE["crash"], 40), Note(1070, 60, 10, NOTE["china"], 120)])
    assert [(n.tick, n.velocity) for n in played(beat, "verse 1 crashes=0 fills=none")[0].hands] == [(0, 70), (960, 70), (1180, 70)]


def test_a_hat_doubled_by_a_softer_one_counts_once_where_one_is_written():
    soft = [Note(t, 60, 10, kit("addictive-drums-2").opens[0], 20) for t in range(0, 3840, 480)]
    beat = made({"closed": "o.o.o.o.o.o.o.o."}, more=[*soft, Note(720, 60, 10, NOTE["crash"], 110)])
    for hands, heard in (("ride", 70), ("closed", 70), ("played", 45)):         # as played both are heard: between 70 and 20
        (p,) = played(beat, f"verse 1 hands={hands} crashes=0 fills=none")
        assert [n.velocity for n in p.hands if n.tick == 720] == [heard], hands


def test_a_cymbal_that_goes_does_not_move_the_volume_of_those_that_stay():
    hats, alone = {"closed": "o.o.o.o.o.o.o.o."}, [Note(720, 60, 10, NOTE["crash"], 110)]
    for more in ([], [Note(t, 60, 10, NOTE["crash"], 40) for t in (0, 1920)], [Note(1000, 60, 10, NOTE["china"], 127)]):
        (p,) = played(made(hats, more=[*alone, *more]), "verse 1 crashes=0 fills=none")
        assert {n.velocity for n in p.hands} == {70} and len(p.hands) == 9, more


def test_hands_as_played_come_from_the_whole_beat_not_from_the_bars_a_section_plays():
    beat = made({"crash": "x...x..........."}, {"closed": "x...x...x...x..."})
    (p,) = played(beat, "intro 1 crashes=0")
    assert hands(p) == "closed closed"


def test_a_section_with_no_hand_stroke_is_bare_and_kept():
    beat = made({"kick": "x...", "tom1": "..x.", "pedal": "x..."})
    for text in ("verse 1", "chorus 1", "pre-chorus 1", "intro 1 hands=open", "verse 1 opens=1"):
        (p,) = played(beat, text + " fills=none")
        assert p.bare and p.hands == [] and len(p.drums) == 3, text


@pytest.mark.parametrize(("setting", "pedals"), [("slight", 0), ("open", 0), ("closed opens=1", 0), ("closed", 1), ("ride", 1), ("played", 1)])
def test_the_pedal_goes_only_where_an_open_hat_plays(setting, pedals):
    for lanes, crashes, kept in (({"closed": "x..."}, "played", pedals), ({"crash": "x..."}, "0", pedals), ({"crash": "x..."}, "played", 1)):
        (p,) = played(made(lanes | {"pedal": "..x."}), f"intro 1 hands={setting} crashes={crashes}")
        assert sum(n.pitch == NOTE["pedal"] for n in p.drums) == kept, (lanes, crashes)


def pedals(beat, text):
    a = arrange(beat, parse_sections(text), seed=1)
    return steps(a.notes, "pedal", bars=a.bars), a.places


def test_the_pedal_stays_where_the_crashes_leave_no_open_hat():
    foot = {"kick": "x.......x.......", "snare": "....x.......x...", "pedal": "x...x...x...x..."}
    all_of_it = "|".join(["x...x...x...x..."] * 4)
    for hands, once in (("slight", {"crash": "x..............."}), ("open", {"closed": "x..............."}), ("slight opens=2", {"ride": "x..............."})):
        heard, (p,) = pedals(made(foot | once), f"intro 4 hands={hands} crashes=1")
        assert heard == all_of_it and p.hands == [] and len(p.crashes) == 4, hands
        heard, (p,) = pedals(made(foot | once), f"intro 4 hands={hands} crashes=0.5")      # two of the four are left
        assert heard == "|".join(["." * 16] * 4) and len(p.hands) == 2, hands


def test_the_pedal_stays_where_the_crashes_take_the_whole_opening():
    one, two = {"closed": "x...............", "kick": "..x.............", "pedal": "....x...x......."}, {"closed": "x...............", "kick": "x...............", "pedal": "....x...x......."}
    heard, (p,) = pedals(made(one, two), "verse 2 opens=1 crashes=0.5 fills=none")
    assert heard == "....x...x.......|....x...x......." and [n.tick for n in p.hands] == [0] and opening(p, made(one, two)) is None and p.steps == 0
    heard, (p,) = pedals(made(two, one), "verse 2 opens=1 crashes=0.5 fills=none")      # the crash is ahead of the opening
    assert heard == "....x...x.......|................" and [n.tick for n in p.hands] == [BAR] and p.steps == 4


BUSY = {"kick": "x.......x.......", "closed": "x.x.x.x.x.x.x.x."}


def opened(text, beat=None, choose=lambda size: None):
    beat = beat or made(BUSY)
    places = played(beat, text, choose)
    before = [list(p.hands) for p in places]
    for p in places:
        open_up(p, beat, kit(beat.map))
    return places[0], before[0]


@pytest.mark.parametrize(("setting", "letters", "count"), [("slight", "bcd", 3), ("closed", "abcd", 4)])
def test_the_hat_opens_through_the_open_hats_in_equal_shares(setting, letters, count):
    (p, before) = opened(f"pre-chorus 5 hands={setting} opens=3 fills=none")
    assert p.steps == count and opening(p, made(BUSY)) == (2 * BAR, 5 * BAR)
    window = [n for n in p.hands if n.tick >= 2 * BAR]
    assert [NAMES[n.pitch] for n in window] == [c for c in letters for _ in range(24 // count)]
    assert [n for n in p.hands if n.tick < 2 * BAR] == [n for n in before if n.tick < 2 * BAR]
    assert [n.velocity for n in window] == [round(100 + 11 * i / 24) + 12 * (n.pitch == NOTE["d"]) for i, n in enumerate(window)]


def test_the_opening_ends_where_the_last_bars_fill_starts_and_begins_that_much_sooner():
    p, _ = opened("pre-chorus 4 opens=2 fills=4:small", choose=lambda size: found(2880))
    assert opening(p, made(BUSY)) == (4 * BAR - 2880 - 2 * BAR, 4 * BAR - 2880)
    assert steps(p.hands, "b", "c", "d", at=0, bars=4) == "................|....x.x.x.x.x.x.|x.x.x.x.x.x.x.x.|x.x............."
    p, _ = opened("pre-chorus 4 opens=1 fills=2:small", choose=lambda size: found(2880))
    assert opening(p, made(BUSY)) == (3 * BAR - 2880, 3 * BAR + 960)        # its other fills do not move it


def test_an_opening_as_long_as_the_section_starts_with_it_and_one_of_none_changes_nothing():
    p, _ = opened("pre-chorus 2 opens=9 fills=none")
    assert opening(p, made(BUSY)) == (0, 2 * BAR) and p.steps == 3
    p, before = opened("pre-chorus 2 opens=0 fills=none")
    assert p.hands == before and p.steps == 0 and opening(p, made(BUSY)) is None


def test_a_fill_that_is_the_whole_section_leaves_nothing_to_open():
    p, _ = opened("pre-chorus 1 fills=1:large", choose=lambda size: found(BAR))
    assert opening(p, made(BUSY)) is None and p.hands == [] and p.steps == 0


def test_the_pedal_goes_once_a_closed_hat_starts_to_open():
    beat = made(FOUR | {"pedal": "..x...x...x...x."})
    (p, _) = opened("verse 3 opens=1 fills=none", beat)
    assert steps(p.drums, "pedal", bars=3) == "..x...x...x...x.|..x...x...x...x.|................"
    assert steps(p.drums, "kick", bars=3) == "|".join([FOUR["kick"]] * 3)


def test_a_stroke_up_to_a_32nd_ahead_of_the_opening_is_in_it():
    def at(ahead, name):
        beat = made({}, {}, more=[Note(BAR - ahead, 60, 10, NOTE[name], 100), *(Note(t, 60, 10, NOTE["closed"], 100) for t in (0, BAR + 960))])
        p, _ = opened("verse 2 opens=1 fills=none", beat)
        return [NAMES[n.pitch] for n in (*p.hands, *p.drums)]
    alone = made({}, {}, more=[Note(t, 60, 10, NOTE["closed"], 100) for t in (0, BAR - 120)])
    assert [NAMES[n.pitch] for n in opened("verse 2 opens=1 fills=none", alone)[0].hands] == ["closed", "a"]
    assert at(120, "closed") == ["closed", "a", "b"] and at(121, "closed") == ["closed", "closed", "b"]
    assert at(120, "pedal") == ["closed", "b"] and at(121, "pedal") == ["closed", "b", "pedal"]


def test_a_louder_stroke_stops_at_127():
    p, _ = opened("pre-chorus 1 opens=1 fills=none", made({"closed": "X..............X"}))
    assert [n.velocity for n in p.hands] == [120, 127]


@pytest.mark.parametrize(("setting", "count"), [("slight", 0), ("closed", 1)])
def test_a_kit_with_one_open_hat_takes_one_step_or_rises_in_volume_alone(setting, count):
    beat = made({}, more=[Note(480 * i, 60, 10, 42, 100) for i in range(8)], map_name="gm")
    p, _ = opened(f"pre-chorus 1 hands={setting} opens=1 fills=none", beat)
    assert p.steps == count and {n.pitch for n in p.hands} == {46}
    assert [n.velocity for n in p.hands] == [round(100 + 11 * i / 8) for i in range(8)]


def test_a_section_keeps_its_kick_and_snare():
    for setting in ("closed", "slight", "open", "ride"):
        (p, _) = opened(f"verse 1 hands={setting} fills=none", made(FOUR))
        assert steps(p.drums, "kick") == FOUR["kick"] and steps(p.drums, "snare") == FOUR["snare"]
