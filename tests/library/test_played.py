"""A typed kick and snare played exactly in a phrase's groove bars, on notes built by hand: each clause at its edge."""

import re

import pytest

from groovebin.events import Note
from groovebin.library.groove_text import parse_rhythm
from groovebin.library.played import Played, check, play
from groovebin.maps import drum_map

STEP, BAR = 240, 3840
KIT, GM = "addictive-drums-2", "gm"


def find(term, map_name=KIT):
    return drum_map(map_name).find(term)


KICK, SNARE, SIDE, HAT, PEDAL, RIDE, TOM = (find(t) for t in ("kick", "snare", "sidestick", "hihat closed", "hihat pedal",
                                                                "ride", "tom"))


def at(tick, pitch, velocity=100, *, channel=10, length=60):
    return Note(tick, length, channel, pitch, velocity)


def run(notes, lanes, *, sources=None, fills=(False,), map_name=KIT):
    rhythm, voices = parse_rhythm(lanes)
    return play(notes, sources or [0] * len(notes), list(fills), rhythm=rhythm, voices=voices, map_name=map_name,
                sig=(4, 4))


def test_a_typed_stroke_stays_as_the_bar_plays_it_flam_and_all_and_the_drums_other_strokes_are_left_out():
    hats = [at(s * 2 * STEP, HAT, 70) for s in range(8)]
    flam = [at(0, KICK, 100), at(10, KICK, 90)]
    notes = [*flam, at(6 * STEP, KICK, 80), at(4 * STEP, SNARE, 110), at(10 * STEP, SNARE, 40),
             at(12 * STEP + 7, SNARE, 105), *hats]
    kept, strokes, played = run(notes, "kick=x.......x....... snare=....x.......x...")
    assert kept == [*flam, notes[3], notes[5], *hats]
    assert strokes == [Note(8 * STEP, 60, 10, KICK, 90)]           # the bar's kicks' median, the first one's shape
    assert played == (Played(1, 2),)


@pytest.mark.parametrize(("tick", "step"), [(119, 0), (121, 1), (3 * STEP + 119, 3), (3 * STEP + 121, 4)])
def test_a_stroke_counts_on_the_sixteenth_nearest_its_start(tick, step):
    kept, strokes, _played = run([at(tick, KICK)], "kick=x...x...........")
    assert (kept != []) == (step in (0, 4))
    assert sorted(n.tick for n in strokes) == [s * STEP for s in (0, 4) if s != step]


def test_one_played_just_ahead_of_a_bar_line_counts_on_the_downbeat_after_it():
    notes = [at(BAR - 121, KICK), at(BAR - 119, KICK)]           # bar 1's step 15, then bar 2's downbeat
    kept, strokes, played = run(notes, "kick=x...............|x...............", fills=(False, False))
    assert kept == [notes[1]] and [n.tick for n in strokes] == [0]
    assert played == (Played(1, 1), Played(0, 0))
    kept, _strokes, played = run(notes, "kick=x...............|.x..............", fills=(False, False))
    assert kept == [] and played == (Played(1, 1), Played(1, 1))


@pytest.mark.parametrize(("lanes", "stays"), [("kick=x...............", True),
                                              ("kick=x...............|................", False)])
def test_one_just_ahead_of_the_phrases_end_counts_on_the_typed_rhythms_next_bar_where_nothing_is_added(lanes, stays):
    notes = [at(0, KICK), at(BAR - 100, KICK)]
    kept, strokes, played = run(notes, lanes)
    assert kept == notes[: 1 + stays] and strokes == []
    assert played == (Played(0, int(not stays)),)


def test_with_a_snare_lane_the_sidesticks_are_left_out_and_the_typed_snare_is_a_snare():
    notes = [at(0, HAT, 70, channel=3), at(4 * STEP, SIDE, 90), at(12 * STEP, SIDE, 95), at(8 * STEP, KICK)]
    kept, strokes, played = run(notes, "snare=....x.......x...")
    assert kept == [notes[0], notes[3]]
    assert strokes == [Note(4 * STEP, STEP // 2, 3, SNARE, 100), Note(12 * STEP, STEP // 2, 3, SNARE, 100)]
    assert played == (Played(2, 2),)
    assert run(notes, "kick=........x.......")[:2] == (notes, [])


def test_a_lane_not_typed_and_every_other_drum_play_as_the_bar_does():
    notes = [at(0, KICK), at(3 * STEP, SNARE, 30), at(4 * STEP, SIDE), at(5 * STEP, TOM), at(6 * STEP, PEDAL),
             at(7 * STEP, RIDE), at(9 * STEP, find("cymbal 1")), at(11 * STEP, SNARE, 120)]
    kept, strokes, played = run(notes, "kick=x...............")
    assert kept == notes and strokes == [] and played == (Played(0, 0),)


def test_a_fill_plays_as_it_is_and_so_do_strokes_played_onto_its_downbeat_or_from_it_onto_the_next():
    into = at(BAR - 100, KICK)                                    # groove bar 1, onto the fill's downbeat
    fill = [at(BAR + 3 * STEP, KICK), at(BAR + 5 * STEP, SIDE), at(BAR + 9 * STEP, SNARE, 50)]
    onto = at(2 * BAR - 100, KICK)                                # the fill's, onto bar 3's downbeat
    notes = [at(0, KICK), into, *fill, onto]
    sources = [0, 0, 1, 1, 1, 1]
    kept, strokes, played = run(notes, "kick=x............... snare=................", sources=sources,
                                fills=(False, True, False))
    assert kept == notes and strokes == [] and played == (Played(0, 0),) * 3
    kept, strokes, played = run(notes, "kick=..x............. snare=................", sources=sources,
                                fills=(False, True, False))
    assert kept == [into, *fill, onto]
    assert [n.tick for n in strokes] == [2 * STEP, 2 * BAR + 2 * STEP]
    assert played == (Played(1, 1), Played(0, 0), Played(1, 0))


def test_a_stroke_from_a_groove_bar_is_that_bars_wherever_its_timing_puts_it():
    late = at(2 * BAR + 2, KICK)                                   # the fill's, moved past bar 3's line
    early = at(2 * BAR - 3, KICK)                                  # bar 3's own downbeat, moved ahead of its line
    kept, _strokes, _played = run([late, early], "kick=.x..............", sources=[1, 2],
                                  fills=(False, True, False))
    assert kept == [late]


def test_a_stroke_added_takes_the_commonest_note_and_median_velocity_of_the_bars_strokes_at_64_or_more():
    kicks = [at(0, 36, 100, channel=3, length=77), at(2 * STEP, 36, 90), at(6 * STEP, 35, 64), at(8 * STEP, 35, 63),
             at(10 * STEP, 35, 50)]
    kept, strokes, played = run(kicks, "kick=...x............", map_name=GM)
    assert kept == [] and played == (Played(1, 5),)
    assert strokes == [Note(3 * STEP, 77, 3, 36, 90)]


def test_only_quiet_strokes_count_where_the_bar_has_no_loud_one():
    kicks = [at(0, 36, 60), at(2 * STEP, 35, 50, channel=4), at(6 * STEP, 35, 40)]
    _kept, strokes, _played = run(kicks, "kick=...x............", map_name=GM)
    assert strokes == [Note(3 * STEP, 60, 4, 35, 50)]


def test_a_bar_with_none_of_the_drum_takes_the_phrases_strokes_and_a_phrase_with_none_the_maps_note_at_100():
    notes = [at(0, 35, 80, channel=5), at(STEP, 36, 40), at(BAR + STEP, find("hihat closed", GM), 70)]
    _kept, strokes, _played = run(notes, "kick=.x..............|x...............", sources=[0, 0, 1], map_name=GM,
                                  fills=(False, False))
    assert strokes == [Note(BAR, 60, 5, 35, 80)]
    _kept, strokes, _played = run(notes[2:], "snare=x...............", sources=[1], map_name=GM,
                                  fills=(False, False))
    assert strokes == [Note(0, STEP // 2, 10, 38, 100), Note(BAR, STEP // 2, 10, 38, 100)]
    assert run([], "kick=x...............")[1] == [Note(0, STEP // 2, 10, KICK, 100)]


@pytest.mark.parametrize(("lanes", "sig", "message"), [
    ("kick=x...", (4, 4), "bar 1 of the rhythm has 4 step(s): a bar of 4/4 has 16"),
    ("kick=x.......|x...", (2, 4), "bar 2 of the rhythm has 4 step(s): a bar of 2/4 has 8"),
    ("hands=x...............", (4, 4), "a typed rhythm gives a kick lane, a snare lane or both"),
])
def test_check_refuses_a_rhythm_that_is_not_a_kick_and_snare_of_the_meters_bars(lanes, sig, message):
    rhythm, voices = parse_rhythm(lanes)
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        check(rhythm, voices, sig)
    for empty in (((), (0,)), (rhythm, ())):
        with pytest.raises(ValueError, match="^a typed rhythm gives a kick lane, a snare lane or both$"):
            check(*empty, (4, 4))
