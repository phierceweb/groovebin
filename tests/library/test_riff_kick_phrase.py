"""A phrase whose kick is written on a riff: the beat its kick figure is from, the pattern under it, how loud its kicks
are, and what is refused."""

import re
from dataclasses import replace

import pytest
from kick_cases import BACK, STEP, beats_of, flat, joined, kicks, lane, made, mask, riff, struck_at, term

from groovebin.events import Note
from groovebin.library.generate import Pool
from groovebin.library.index import MAX_BARS
from groovebin.library.riff_kick import firmed, kick_phrase

STEADY = tuple(range(0, 16, 2))         # a strum on every eighth: on one note at one velocity it asks for no kick
SPARSE = [(0, 40, 90), (6, 43, 90)]     # asks for a kick on 0 and on 6


def test_the_kick_is_the_riffs_and_a_real_beats_and_the_snare_is_on_2_and_4():
    pool = beats_of(p=[((0, 10), BACK)])
    ph, kick = made(pool, riff([*SPARSE, (8, 43, 80), (10, 43, 80)]))
    assert lane(ph, "kick") == [{0, 6, 10}] and lane(ph, "snare") == [{4, 12}]
    assert (kick.strums, kick.asked, kick.filled, kick.beat.key) == (4, 2, 1, "p")
    assert kick.lanes == ((16, mask(0, 6, 10), mask(4, 12), 0),)


def test_the_figure_is_the_kick_of_the_beat_nearest_the_strums():
    """`far` misses two strums and has a kick with none; `near` misses one strum."""
    pool = beats_of(far=[((0, 14), BACK)], near=[((0, 2), BACK)])
    _, kick = made(pool, flat((0, 2, 8)))
    assert kick.beat.key == "near"


@pytest.mark.parametrize("off", [(4,), (4, 8, 12), (12,), (4, 11, 12)])
def test_the_figure_is_from_a_beat_with_its_snare_on_2_and_4_and_nowhere_else(off):
    """`off` has the strums' own kick; the figure is `on`'s, which misses one."""
    pool = beats_of(off=[((0, 2, 8), off)], on=[((0, 2), BACK)])
    assert made(pool, flat((0, 2, 8)))[1].beat.key == "on"


def test_every_bar_of_the_figures_beat_has_its_snare_there():
    pool = beats_of(off=[((0, 2, 8), BACK), ((0, 2, 8), (4, 8, 12))], on=[((0, 2), BACK)])
    assert made(pool, flat((0, 2, 8)))[1].beat.key == "on"


def test_a_sidestick_on_2_or_4_is_the_figures_snare():
    pool = beats_of(side=[((0, 2, 8), (4,), (12,))], on=[((0, 2), BACK)])
    assert made(pool, flat((0, 2, 8)))[1].beat.key == "side"
    pool = beats_of(side=[((0, 2, 8), BACK, (6,))], on=[((0, 2), BACK)])
    assert made(pool, flat((0, 2, 8)))[1].beat.key == "on"


def test_a_snare_the_figures_beat_plays_onto_the_next_bar_line_is_not_counted():
    pool = beats_of(early=[((0, 2, 8), (*BACK, 16))], on=[((0, 2), BACK)])
    assert made(pool, flat((0, 2, 8)))[1].beat.key == "early"


@pytest.mark.parametrize("bars", [1, 2, 3])
def test_a_kick_the_figures_beat_plays_just_ahead_of_a_bar_line_is_filled_in_on_the_next_downbeat(bars):
    """The one ahead of the phrase's end is on no bar of it."""
    ph, kick = made(beats_of(early=[((0, 10, 16), BACK), ((10, 16), BACK)]), flat(*[STEADY] * bars))
    assert lane(ph, "kick") == [{0, 10}] * bars and (kick.asked, kick.filled) == (0, 2 * bars)
    assert [(p.added, p.left_out) for p in ph.played] == [(0, 0)] * bars


def test_a_kick_just_ahead_of_a_bar_line_counts_for_no_beat_when_one_is_picked():
    """`early` would be the nearer of the two, for its kick and for its hands, if that kick were on the next downbeat."""
    pool = beats_of(early=[((0, 10, 16), BACK), ((10, 16), BACK)], a_late=[((0, 10), BACK), ((10,), BACK)])
    assert made(pool, flat(*[STEADY] * 2))[1].beat.key == "a_late"
    pool = beats_of(early=[((0, 6, 16), BACK), ((6,), BACK)], late=[((0, 6), BACK), ((6,), BACK)])
    asks = riff(*[[(0, 40, 90), (6, 43, 90)]] * 2)
    assert {made(pool, asks, seed=seed)[0].picks[0].bar.key for seed in range(8)} == {"early", "late"}


def test_a_kick_in_the_eighth_2_or_4_starts_counts_two_against_a_figure_and_a_strum_there_nothing():
    """The strums are on every eighth. `two` misses the strum on 14 and has a kick on 4; `one` misses three."""
    pool = beats_of(two=[((0, 2, 4, 6, 8, 10), BACK)], one=[((0, 2, 6), BACK)])
    assert made(pool, flat(STEADY))[1].beat.key == "one"        # 1 + 2 against 3: level, and `one` is first by key
    pool = beats_of(a=[((0, 2, 4, 6, 8, 10), BACK)], b=[((0, 2, 6, 8), BACK)])
    assert made(pool, flat(STEADY))[1].beat.key == "b"          # 3 against 2
    pool = beats_of(a=[((0, 2, 5, 6, 8, 10), BACK)], b=[((0, 2, 6), BACK)])
    assert made(pool, flat(STEADY))[1].beat.key == "a"          # 3 against 3, on that eighth's other sixteenth


def test_level_figures_go_to_the_nearer_tempo_then_the_pattern_key():
    level = {"kick": ((0, 2), BACK)}
    pool = joined(beats_of(a=[level["kick"]], tempo=90.0), beats_of(c=[level["kick"]], tempo=118.0),
                  beats_of(b=[level["kick"]], tempo=118.0))
    assert made(pool, flat((0, 2)), bpm=120.0)[1].beat.key == "b"
    assert made(pool, flat((0, 2)))[1].beat.key == "a"
    assert {made(pool, flat((0, 2)), bpm=120.0, seed=seed)[1].beat.key for seed in range(8)} == {"b"}


def test_a_nearer_tempo_never_buys_a_figure_that_is_farther():
    pool = joined(beats_of(a=[((0, 2), BACK)], tempo=60.0), beats_of(b=[((0,), BACK)], tempo=120.0))
    assert made(pool, flat((0, 2)), bpm=125.0)[1].beat.key == "a"


def test_the_figure_is_laid_from_its_first_bar_and_repeated():
    pool = beats_of(p=[((0, 2), BACK), ((0, 10), BACK)])
    assert kicks(pool, flat(*[STEADY] * 5)) == [{0, 2}, {0, 10}, {0, 2}, {0, 10}, {0, 2}]


def test_a_figures_kick_in_the_eighth_2_or_4_starts_is_not_written():
    assert kicks(beats_of(p=[((0, 3, 4, 5, 12, 13, 14), BACK)]), flat(STEADY)) == [{0, 3, 14}]


def test_a_figures_kick_with_no_strum_in_its_eighth_goes_right_after_a_kick_the_riff_asks_for():
    """The riff's kicks are on 0 and 6: the figure's in the eighths after them go where no strum is, on 2, 3 and 8."""
    pool = beats_of(p=[((0, 2, 3, 8, 10), BACK)])
    assert kicks(pool, riff(SPARSE)) == [{0, 6, 10}]
    assert kicks(pool, riff([*SPARSE, (3, 40, 80), (9, 43, 80)])) == [{0, 2, 3, 6, 8, 10}]


def test_that_is_read_round_the_phrase():
    """The riff's one kick is on the last eighth of the phrase; the figure's on 0 of bar 1 is right after it."""
    pool = beats_of(p=[((0, 10), BACK)])
    assert kicks(pool, flat((), (14,))) == [{10}, {0, 10, 14}]
    assert kicks(pool, flat((), (14,)), 3) == [{0, 10}, {0, 10, 14}, {10}]


def test_with_no_beat_that_snares_on_2_and_4_alone_the_kick_is_the_riffs_even_in_a_bar_with_none():
    ph, kick = made(beats_of(p=[((0, 8), (4,))]), riff(SPARSE, [], SPARSE))
    assert lane(ph, "kick") == [{0, 6}, set(), {0, 6}] and lane(ph, "snare") == [{4, 12}] * 3
    assert (kick.asked, kick.filled, kick.beat) == (4, 0, None)


@pytest.mark.parametrize("pattern", [((0, 8), (4,)), ((4, 12), BACK)])
def test_with_no_kick_to_write_the_patterns_own_stays_under_the_snare(pattern):
    """A riff that asks for none, over a beat that is no figure, then over one whose kick is on 2 and 4 alone."""
    ph, kick = made(beats_of(p=[pattern]), flat(STEADY, STEADY))
    assert lane(ph, "kick") == [set(pattern[0])] * 2 and lane(ph, "snare") == [{4, 12}] * 2
    assert (kick.asked, kick.filled) == (0, 0) and kick.lanes == ((16, 0, mask(4, 12), 0),) * 2


def test_a_longer_phrase_repeats_the_riffs_kicks_and_a_shorter_one_cuts_them():
    """The riff is read round at its own length: cut to one bar, its first strum still follows the last of bar 2."""
    strums, pool = riff(SPARSE, [(0, 43, 90), (14, 40, 90)]), beats_of(p=[((0, 8), (4,))])
    assert [kicks(pool, strums, bars) for bars in (1, 2, 5)] == [[{6}], [{6}, {0, 14}], [{6}, {0, 14}] * 2 + [{6}]]
    assert made(pool, strums, 5)[1].strums == 10 and made(pool, strums, 1)[1].strums == 2


def test_the_hands_are_one_pattern_from_its_first_bar_in_order():
    pool = beats_of(p=[((0,), BACK), ((8,), BACK), ((10,), BACK)], q=[((0,), BACK), ((0, 14), BACK)])
    ph, _ = made(pool, riff([(0, 40, 90)], [(8, 40, 90)], [(10, 40, 90)]), 7)
    assert [(p.bar.key, p.bar.index) for p in ph.picks] == [("p", i) for i in (0, 1, 2, 0, 1, 2, 0)]
    assert not any(p.fill for p in ph.picks)


def test_the_hands_pattern_is_the_one_nearest_the_riffs_kicks_and_a_snare_on_2_and_4():
    """The riff asks for 0 and 6. `figure` has a kick on each strum; `hands` has the riff's two kicks and one snare too
    many, so it is one step off and `figure` two."""
    pool = beats_of(figure=[((0, 2, 6, 8), BACK)], hands=[((0, 6), (4, 11, 12))])
    ph, kick = made(pool, riff([*SPARSE, (2, 40, 80), (8, 43, 80)]))
    assert kick.beat.key == "figure" and {p.bar.key for p in ph.picks} == {"hands"}
    assert [p.distance for p in ph.picks] == [1] and lane(ph, "snare") == [{4, 12}]


def test_the_hands_pattern_is_the_nearest_over_the_whole_phrase():
    """`a` is exact in bar 1 and four off in bar 2; `b` is one off in each."""
    pool = beats_of(a=[((0, 6), BACK), ((1, 2, 3, 6), BACK)], b=[((0,), BACK), ((0,), BACK)])
    ph, _ = made(pool, riff(SPARSE, SPARSE))
    assert [(p.bar.key, p.distance) for p in ph.picks] == [("b", 1), ("b", 1)]


def test_a_sidestick_is_no_snare_to_the_hands_pick_and_comes_out_a_snare():
    pool = beats_of(side=[((0, 6), (), BACK)], one=[((0, 6), (4,))])
    ph, _ = made(pool, riff(SPARSE))
    assert {p.bar.key for p in ph.picks} == {"one"}
    ph, _ = made(beats_of(side=[((0, 6), (), BACK)]), riff(SPARSE))
    assert lane(ph, "snare") == [{4, 12}] and lane(ph, "sidestick") == [set()] and ph.picks[0].distance == 2


def test_level_hands_go_to_the_nearer_tempo_then_to_the_seed():
    bar = ((0, 6), BACK)
    pool = joined(beats_of(far=[bar], tempo=90.0), beats_of(a=[bar], b=[bar], tempo=118.0))
    assert {made(pool, riff(SPARSE), bpm=120.0, seed=seed)[0].picks[0].bar.key for seed in range(12)} == {"a", "b"}
    assert {made(pool, riff(SPARSE), seed=seed)[0].picks[0].bar.key for seed in range(20)} == {"a", "b", "far"}


def test_the_hands_are_the_patterns_own_and_its_other_kicks_and_snares_go():
    ph, _ = made(beats_of(p=[((0, 8), (4, 11, 12))]), riff(SPARSE))
    assert lane(ph, "hihat") == [{0, 4, 8, 12}] and lane(ph, "kick") == [{0, 6}] and lane(ph, "snare") == [{4, 12}]
    assert [tuple(p) for p in ph.played] == [(1, 2)]


def given_kicks(velocities):
    """A phrase of one bar whose kicks are at exactly ``velocities``, over snares and hi-hats at 20."""
    ph, _ = made(beats_of(p=[((0, 6), BACK)]), riff(SPARSE))
    others = tuple(replace(n, velocity=20) for n in ph.notes if term(n.pitch) != "kick")
    return replace(ph, notes=(*others, *(Note(s * STEP, 60, 10, 36, v) for s, v in enumerate(velocities))))


@pytest.mark.parametrize(("velocities", "floor"), [
    ((110, 70, 90), 90), ((120, 70, 80, 100), 100), ((30, 110, 40, 70, 90), 90), ((63, 64), 64), ((64, 90, 100), 90),
    ((63, 90, 100), 100), ((127,), 127)])
def test_no_kick_is_softer_than_the_middle_one_at_64_or_more_the_higher_of_two(velocities, floor):
    before = given_kicks(velocities)
    after = firmed(before)
    assert [n.velocity for n in after.notes if term(n.pitch) == "kick"] == [max(v, floor) for v in velocities]
    assert [replace(n, velocity=1) for n in after.notes] == [replace(n, velocity=1) for n in before.notes]
    assert {n.velocity for n in after.notes if term(n.pitch) != "kick"} == {20}


def test_the_kicks_firmed_are_those_of_the_phrases_own_map():
    """Note 35 is a kick in one map and not in the other."""
    ph = replace(given_kicks(()), notes=(Note(0, 60, 10, 35, 20), Note(STEP, 60, 10, 36, 100)))
    assert [n.velocity for n in firmed(ph).notes] == [100, 100]
    assert [n.velocity for n in firmed(replace(ph, map="addictive-drums-2")).notes] == [20, 100]


def test_kicks_that_are_all_under_64_and_a_phrase_with_none_are_left_as_they_are():
    for velocities in ((20, 63, 50), ()):
        assert firmed(given_kicks(velocities)) == given_kicks(velocities)


def test_the_phrases_kicks_are_firmed_after_their_velocities_are_moved():
    pool = struck_at(beats_of(p=[((0, 6, 8), BACK)]), "p", (20, 100, 100))
    for seed in range(20):
        ph, _ = made(pool, riff([*SPARSE, (8, 40, 90)]), seed=seed)
        assert firmed(ph) == ph and lane(ph, "kick") == [{0, 6, 8}]
        assert len({n.velocity for n in ph.notes if term(n.pitch) == "kick"}) == 1


def test_a_snare_and_a_hi_hat_keep_their_velocities():
    pool = struck_at(struck_at(beats_of(p=[((0, 6), BACK)]), "p", (30, 40), "snare"), "p", (20, 20, 20, 20), "hihat")
    ph, _ = made(pool, riff(SPARSE))
    for word, velocity in (("snare", (30, 40)), ("hihat", (20,) * 4)):
        heard = [n.velocity for n in sorted(ph.notes, key=lambda n: n.tick) if term(n.pitch) == word]
        assert all(abs(h - v) <= 6 for h, v in zip(heard, velocity, strict=True))


def test_the_phrase_is_written_in_the_map_asked_for_and_its_kicks_read_there():
    pool = struck_at(beats_of(p=[((0, 6, 8), BACK)]), "p", (20, 100, 110))
    ph, _ = made(pool, riff([*SPARSE, (8, 40, 90)]), map_name="addictive-drums-2")
    assert ph.map == "addictive-drums-2" and lane(ph, "kick") == [{0, 6, 8}]
    assert min(n.velocity for n in ph.notes if term(n.pitch, ph.map) == "kick") >= 104


def test_level_and_unmapped_reach_the_phrase():
    pool = beats_of(p=[((0, 6), BACK)])
    assert made(pool, riff(SPARSE), level=True)[0].level == 100 and made(pool, riff(SPARSE))[0].level is None
    assert made(pool, riff(SPARSE), unmapped="drop")[0].unmapped_rule == "drop"


def test_how_many_patterns_are_a_beat_is_counted_at_the_riffs_tempo():
    pool = joined(beats_of(slow=[((0, 6), BACK)]), beats_of(none=[((0,), (8,), ())], more=[((0,), (2,))]))
    _, kick = made(pool, riff(SPARSE), bpm=121.0)
    assert (kick.beats, kick.patterns, kick.bpm) == (2, 3, 121.0)


def test_the_same_seed_gives_the_same_phrase():
    pool = beats_of(**{k: [((0, 6), BACK)] for k in "abcdef"})
    assert made(pool, riff(SPARSE), 4, seed=3) == made(pool, riff(SPARSE), 4, seed=3)
    assert len({made(pool, riff(SPARSE), 4, seed=seed)[0].notes for seed in range(6)}) == 6


def test_a_kick_played_onto_the_phrases_end_is_judged_on_the_first_bars_downbeat():
    """The last bar plays a kick 10 ticks ahead of the phrase's end: it stays where bar 1 has a kick on 1. Its snares
    make it no figure, so the kick is the riff's alone."""
    pool = beats_of(p=[((0, 6, 16), (4,))])
    for strums, over in ((riff(SPARSE), 1), (riff([(2, 40, 90), (6, 43, 90)]), 0)):
        ph, _ = made(pool, strums)
        assert sum(term(n.pitch) == "kick" and n.tick >= 16 * STEP - STEP // 2 for n in ph.notes) == over


@pytest.mark.parametrize(("bars", "message"), [
    (0, "a phrase of 0 bar(s): 1 to 4096"), (MAX_BARS + 1, "a phrase of 4097 bar(s): 1 to 4096")])
def test_a_phrase_of_no_bars_or_too_many_is_refused(bars, message):
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        kick_phrase(beats_of(p=[((0,), BACK)]), flat((0,)), bars=bars, seed=1)


def test_a_riff_with_no_bar_is_refused():
    with pytest.raises(ValueError, match="^the riff has no bar$"):
        made(beats_of(p=[((0,), BACK)]), (), 2)


def test_a_pool_in_another_meter_is_refused():
    with pytest.raises(ValueError, match="^a kick is written on a riff in 4/4 alone: the pool is in 3/4$"):
        made(beats_of(sig=(3, 4), p=[((0,), (4,))]), flat((0,)))


def test_a_pool_with_no_beat_at_the_tempo_is_refused_as_for_a_riff_followed():
    with pytest.raises(ValueError, match=r"^none of the 1 pattern\(s\) is a beat at 1000 bpm: every bar of a beat has a "):
        made(beats_of(p=[((0,), BACK)]), flat((0,)), bpm=1000.0)
    toms = beats_of(p=[((0,), BACK)])
    toms = Pool(toms.sig, {"p": tuple(replace(b, notes=(*b.notes, replace(b.notes[0], pitch=45))) for b in toms.patterns["p"])},
                (), 0)
    with pytest.raises(ValueError, match=r"^none of the 1 pattern\(s\) is a beat at its own tempo: "):
        made(toms, flat((0,)))
