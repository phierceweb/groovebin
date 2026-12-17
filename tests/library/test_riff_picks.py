"""Drum bars picked to sit with a riff: the least-cost sequence, its tie-breaks, the fills, and what it counts."""

import random

import pytest
from riff_cases import FOUR, names, picks, pool

from groovebin.library.generate import Pick, generate
from groovebin.library.riff import fit, parse_lane, pick_riff

FULL = "x---------------"          # no rest, an entry on 1 when it opens the riff
HALF = "x-------........"          # a rest over the second half
LATE = "........x-------"          # a rest over the first, an entry on 3


def test_one_pattern_keeps_a_conflict_rather_than_change_twice_for_the_bar_each_riff_bar_would_take_alone():
    """The second riff bar alone would take `other`'s second bar, which has no conflict with it; leaving `steady` for it
    and coming back is two changes, and `steady`'s own second bar is one conflict."""
    drums = pool({"steady": [((0,), (4,)), ((9,), (4,)), ((0,), (4,))],
                  "other": [((1, 12), (5,)), ((0,), (4,)), ((0, 10, 11), (4,))]})
    for seed in range(20):
        got = picks(drums, f"{FULL}|{HALF}|{HALF}", seed=seed)
        assert names(got) == [("steady", 0), ("steady", 1), ("steady", 2)]
        assert [p.distance for p in got] == [0, 1, 0]


def test_a_change_of_pattern_is_taken_rather_than_two_conflicts():
    drums = pool({"steady": [((0,), (4,)), ((0, 9), (4, 12))], "quiet": [((0, 9), (4, 12)), ((0,), (4,))]})
    for seed in range(10):
        got = picks(drums, f"{FULL}|{HALF}|{HALF}", seed=seed)
        assert names(got)[:2] == [("quiet", 0), ("quiet", 1)] and names(got)[2] != ("quiet", 0)
        assert [p.distance for p in got] == [0, 0, 0]


def test_a_roll_with_no_kick_is_not_picked_for_a_riff_with_rests():
    """The snare plays every step: no kick sits in a rest, and every entry is met."""
    roll = [((), tuple(range(16)))] * 4
    drums = pool({"roll": roll, "groove": [((0, 8), (4, 12))] * 4})
    riff = "x-------x---....|x-------........|........x---x---|x---------------"
    for seed in range(20):
        assert {key for key, _ in names(picks(drums, riff, seed=seed))} == {"groove"}


def test_a_pattern_is_entered_at_its_first_bar_where_that_costs_nothing():
    drums = pool({f"p{i}": [((0,), (4,))] * 4 for i in range(5)})
    for seed in range(20):
        assert [index for _, index in names(picks(drums, FULL, 4, seed=seed))] == [0, 1, 2, 3]


def test_a_pattern_is_entered_past_its_first_bar_rather_than_a_conflict_taken():
    drums = pool({"p": [((0, 9), (4,)), ((0,), (4,))]})
    assert names(picks(drums, HALF)) == [("p", 1)]


def test_equal_sequences_go_to_the_seed_and_a_seed_repeats():
    drums = pool({f"p{i}": [((0,), (4,))] * 2 for i in range(6)})
    first = [names(picks(drums, FULL, 4, seed=seed)) for seed in range(30)]
    assert len({g[0] for g in first}) == 6
    assert [names(picks(drums, FULL, 4, seed=seed)) for seed in range(30)] == first


ON_BEATS = "x-x-x-x-x-x-x-x-"


def test_strike_prefers_the_pattern_that_strikes_on_the_riffs_notes():
    drums = pool({"off": [((0, 3, 7), (5, 13))], "on": [((0, 4, 8, 12), (2, 6, 10, 14))], "half": [((0, 8), (4, 12))]})
    for seed in range(10):
        assert names(picks(drums, ON_BEATS, seed=seed, strike=True)) == [("on", 0)]
    assert len({names(picks(drums, ON_BEATS, seed=seed))[0] for seed in range(30)}) == 3


def test_strike_never_buys_a_conflict():
    """`on` is the riff itself but for a kick in its rest; `clean` misses three notes."""
    drums = pool({"on": [((0, 2, 4, 12), (6,))], "clean": [((0,), ())]})
    assert names(picks(drums, "x-x-x-x-........", strike=True)) == [("clean", 0)]


def test_strike_never_buys_a_change_of_pattern():
    """The second bar of `steady` misses every note of the riff but one; `on`, struck on all of them, is a change."""
    drums = pool({"steady": [((0, 4, 8, 12), (2, 6, 10, 14)), ((0,), ())], "on": [((), (1,)), ((0, 4, 8, 12), (2, 6, 10, 14))]})
    assert names(picks(drums, f"{ON_BEATS}|{ON_BEATS}", strike=True)) == [("steady", 0), ("steady", 1)]


def test_strike_never_buys_a_conflict_or_a_change_however_many_misses_it_saves():
    """`busy` misses 47 of the riff's 64 steps with no conflict. `on` misses 3, and whichever of its bars is the last
    has a kick in the rest there; leaving it for `busy`'s last bar is a change."""
    held, every, off = "x---------------", tuple(range(16)), tuple(range(1, 16))
    drums = pool({"busy": [(every, ()), (off, ()), (off, ()), ((), ())], "on": [((0, 8), ())] * 4})
    for seed in range(5):
        got = picks(drums, f"{held}|{held}|{held}|--------........", seed=seed, strike=True)
        assert names(got) == [("busy", k) for k in range(4)]


RESTS_ON_ONE = "....x-----------"       # a rest over the downbeat of every bar after the first, and before it
ENTERS_ON_ONE = "x-------........"


def drawn(drums, key):
    return [Pick(b, False, None) for b in drums.patterns[key]]


def test_a_stroke_played_onto_the_next_bar_line_is_counted_on_that_downbeat():
    """The first bar plays a kick onto the second bar's line and the second a snare onto the third's."""
    drums = pool({"p": [((4, 16), ()), ((4,), (16,)), ((4,), ())]})
    assert fit(drums, drawn(drums, "p"), parse_lane(RESTS_ON_ONE, FOUR)).bars == ((0, 0, 0), (1, 0, 0), (0, 1, 0))


@pytest.mark.parametrize("lane", [((16,), ()), ((), (16,))])
def test_a_stroke_played_onto_the_next_bar_line_meets_an_entry_there_and_none_in_its_own_bar(lane):
    drums = pool({"p": [lane, ((), ())]})
    assert fit(drums, drawn(drums, "p"), parse_lane(ENTERS_ON_ONE, FOUR)).bars == ((0, 0, 1), (0, 0, 0))


def test_nothing_is_played_onto_the_first_bars_line_and_the_last_bars_stroke_onto_the_next_is_not_counted():
    """A pattern of one bar, which is the bar before itself."""
    drums = pool({"p": [((4, 16), ())]})
    one = drawn(drums, "p")
    assert fit(drums, one, parse_lane(RESTS_ON_ONE, FOUR)).bars == ((0, 0, 0),)
    assert fit(drums, one * 2, parse_lane(RESTS_ON_ONE, FOUR)).bars == ((0, 0, 0), (1, 0, 0))
    assert names(picks(drums, RESTS_ON_ONE, 1)) == [("p", 0)] and picks(drums, RESTS_ON_ONE, 1)[0].distance == 0
    assert [p.distance for p in picks(drums, RESTS_ON_ONE, 2)] == [0, 1]


def test_a_pattern_that_plays_onto_a_bar_line_in_a_rest_is_not_picked():
    """`early` is `late` but for a kick played onto its second bar's line, where the riff rests."""
    drums = pool({"early": [((0, 16), ()), ((4,), ())], "late": [((0,), ()), ((4,), ())]})
    for seed in range(10):
        assert names(picks(drums, f"x-----------....|{RESTS_ON_ONE}", seed=seed)) == [("late", 0), ("late", 1)]


def test_a_pattern_that_plays_onto_a_bar_line_is_picked_for_the_entry_there():
    drums = pool({"early": [((0,), (16,)), ((), ())], "late": [((0,), ()), ((), ())]})
    for seed in range(10):
        assert names(picks(drums, f"{ENTERS_ON_ONE}|{ENTERS_ON_ONE}", seed=seed)) == [("early", 0), ("early", 1)]


def test_a_bar_is_charged_what_the_bar_played_before_it_plays_onto_its_line_not_what_its_own_pattern_would():
    """`a` plays a kick and a snare onto its second bar's line, in the riff's rest; `b`'s second bar strikes in the rest
    three times. `b`'s first bar then `a`'s second is one change and no conflict."""
    drums = pool({"a": [((0, 16), (16,)), ((4,), ())], "b": [((0,), ()), ((0, 1, 4), (2,))]})
    got = picks(drums, f"x-----------....|{RESTS_ON_ONE}")
    assert names(got) == [("b", 0), ("a", 1)] and [p.distance for p in got] == [0, 0]


def test_a_fill_is_charged_for_what_it_plays_onto_the_next_bars_line_unless_it_is_the_last_bar():
    """`fill 0` is the groove bar with a kick played onto the next line, where the riff rests; `fill 1` is a snare
    farther from the groove and has no conflict."""
    drums = pool({"p": [((4,), ())]}, fills=[((4, 16), ()), ((4,), (9,))])
    riff = parse_lane(RESTS_ON_ONE, FOUR)
    nine, eight = (picks(drums, RESTS_ON_ONE, bars, fills=True) for bars in (9, 8))
    assert [p.bar.key for p in nine if p.fill] == ["fill 1", "fill 1"] and fit(drums, nine, riff).kicks == 0
    assert [p.bar.key for p in eight if p.fill] == ["fill 1", "fill 0"]


def test_a_fill_is_met_on_its_downbeat_by_what_the_bar_before_plays_onto_its_line():
    """The third bar plays a kick onto the fill's line, where the riff enters: the empty fill, the nearer to the empty
    bar it replaces, has no conflict there."""
    drums = pool({"p": [((0,), ()), ((0,), ()), ((0, 16), ()), ((), ())]}, fills=[((0,), ()), ((), ())])
    got = picks(drums, ENTERS_ON_ONE, 4, fills=True)
    assert names(got) == [("p", 0), ("p", 1), ("p", 2), ("fill 1", 0)]
    assert fit(drums, got, parse_lane(ENTERS_ON_ONE, FOUR)).met == 4


def test_strike_counts_a_stroke_played_onto_a_bar_line_as_struck_on_that_downbeat():
    """Both patterns have no conflict; `early` strikes the second bar's first note from the bar before."""
    lane = "x-x-x-x-x-x-x-x-"
    drums = pool({"early": [((0,), (16,)), ((4,), ())], "late": [((0,), ()), ((4,), ())]})
    for seed in range(10):
        got = picks(drums, f"{lane}|{lane}", seed=seed, strike=True)
        assert names(got) == [("early", 0), ("early", 1)]
    assert fit(drums, got, parse_lane(lane, FOUR)).misses == 7 + 6


def test_a_sidestick_is_a_snare_in_a_rest_on_an_entry_and_played_onto_the_next_bar_line():
    def counted(bars, lane):
        drums = pool({"p": bars})
        return fit(drums, drawn(drums, "p"), parse_lane(lane, FOUR)).bars

    assert counted([((4,), (), (2,))], RESTS_ON_ONE) == ((0, 1, 0),)
    assert counted([((), (), (0,))], ENTERS_ON_ONE) == ((0, 0, 0),)
    assert counted([((0,), (), (16,)), ((4,), ())], f"x-----------....|{RESTS_ON_ONE}") == ((0, 0, 0), (0, 1, 0))


def test_a_pattern_with_a_sidestick_in_the_riffs_rest_is_not_picked_and_one_with_it_on_the_entry_is():
    rested = pool({"side": [((0,), (), (13,))], "none": [((0,), ())]})
    entered = pool({"side": [((), (), (0,))], "none": [((), ())]})
    for seed in range(10):
        assert names(picks(rested, "x-----------....", seed=seed)) == [("none", 0)]
        assert names(picks(entered, ENTERS_ON_ONE, seed=seed)) == [("side", 0)]


def test_a_fills_snare_played_onto_a_downbeat_the_next_bars_sidestick_is_on_adds_no_conflict():
    """Every bar of the groove has a sidestick on 1, in the riff's rest. `fill 0`, the nearer, plays a snare onto the
    next bar's line: one snare there with it or without."""
    drums = pool({"p": [((4,), (), (0,))]}, fills=[((4,), (16,)), ((4,), (9,))])
    got = picks(drums, RESTS_ON_ONE, 5, fills=True)
    assert got[3].bar.key == "fill 0" and fit(drums, got, parse_lane(RESTS_ON_ONE, FOUR)).bars[4] == (0, 1, 0)


def test_strike_takes_each_fill_that_leaves_the_bar_after_it_the_fewest_misses():
    """No rest in the riff, so no fill has a conflict, and each misses three of its own bar's four notes. `fill 1`
    plays a kick onto the next bar's line, where the riff has a note: one miss fewer there. Without `--strike` the
    two are equal and the nearer, `fill 0`, is taken."""
    drums = pool({"p": [((4,), ())]}, fills=[((4,), ()), ((8, 16), ())])
    lane = "x---x---x---x---"
    struck, plain = (picks(drums, lane, 9, fills=True, strike=strike) for strike in (True, False))
    assert [[p.bar.key for p in got if p.fill] for got in (struck, plain)] == [["fill 1"] * 2, ["fill 0"] * 2]
    assert [fit(drums, got, parse_lane(lane, FOUR)).misses for got in (struck, plain)] == [25, 27]


@pytest.mark.parametrize(("groove", "nearer"), [((4,), "fill 1"), ((8, 12), "fill 0")])
def test_strike_adds_a_fills_own_misses_to_the_next_bars(groove, nearer):
    """`fill 0` misses one fewer in its own bar and `fill 1` one fewer in the next: equal, so the nearer is taken."""
    drums = pool({"p": [(groove, ())]}, fills=[((8, 12), ()), ((4, 16), ())])
    assert picks(drums, "x---x---x---x---", 5, fills=True, strike=True)[3].bar.key == nearer


def test_strike_counts_a_sidestick_as_struck():
    lane = "x-x-x-x-x-x-x-x-"
    drums = pool({"side": [((0,), (), (4, 12))], "none": [((0,), ())]})
    for seed in range(10):
        got = picks(drums, lane, seed=seed, strike=True)
        assert names(got) == [("side", 0)]
    assert fit(drums, got, parse_lane(lane, FOUR)).misses == 5


def test_every_fourth_bar_is_the_fill_with_the_fewest_conflicts_and_the_groove_carries_on():
    groove = [((0,), (4,)), ((0, 2), (4,)), ((0,), (4, 5)), ((0, 6), (4,))]
    drums = pool({"p": groove}, fills=[((0, 6, 9), (4,)), ((0, 1, 2), (5, 7)), ((0,), (12,))])
    riff = f"{FULL}|{FULL}|{FULL}|{HALF}"
    got = picks(drums, riff, 8, fills=True)
    assert [p.fill for p in got] == [False, False, False, True] * 2
    assert {got[3].bar.key, got[7].bar.key} == {"fill 1"}       # nearer the bar it replaces, fill 0 kicks in the rest
    assert [p.replaces.index if p.fill else p.bar.index for p in got] == [0, 1, 2, 3] * 2


def test_fills_with_equal_conflicts_go_to_the_one_nearest_the_bar_replaced_then_the_seed():
    drums = pool({"p": [((0,), (4,))] * 4}, fills=[((0, 1, 2), (4,)), ((0, 1), (4,)), ((0,), (4, 5)), ((0,), (6, 7, 8, 9))])
    got = {picks(drums, FULL, 4, seed=seed, fills=True)[3].bar.key for seed in range(30)}
    assert got == {"fill 1", "fill 2"}
    assert {picks(drums, FULL, 4, seed=seed, fills=True)[3].distance for seed in range(5)} == {1}


def test_strike_takes_the_fill_with_the_fewest_misses_before_the_nearest():
    drums = pool({"p": [((0,), (4,))] * 4}, fills=[((0,), (4,)), ((0, 4, 8, 12), (2, 6, 10, 14)), ((0, 9, 10), ())])
    riff = f"{FULL}|{FULL}|{FULL}|{ON_BEATS}"
    assert picks(drums, riff, fills=True)[3].bar.key == "fill 0"
    assert picks(drums, riff, fills=True, strike=True)[3].bar.key == "fill 1"


def test_the_fit_counts_what_the_phrase_holds_fills_included():
    drums = pool({"p": [((0,), (4,)), ((0, 9), (4, 10, 11)), ((3,), (5,)), ((0,), (4,))]}, fills=[((1,), (9,))])
    bars = drums.patterns["p"]
    phrase = [*(Pick(b, False, None) for b in bars[:3]), Pick(drums.fills[0], True, 4, bars[3])]
    got = fit(drums, phrase, parse_lane(f"{FULL}|{HALF}|x---..x---------|{HALF}", FOUR))
    assert got.bars == ((0, 0, 0), (1, 2, 0), (0, 1, 2), (0, 1, 0))
    assert (got.rests, got.entries, got.changes) == (3, 3, 0)
    assert (got.kicks, got.snares, got.met) == (1, 4, 1)
    assert got.misses == 1 + 4 + 4 + 3


def test_a_change_is_a_bar_that_is_not_the_one_after_the_pick_before_it():
    drums = pool({"p": [((0,), (4,))] * 3, "q": [((0,), (4,))] * 3})
    p, q = drums.patterns["p"], drums.patterns["q"]
    phrase = [Pick(b, False, 0) for b in (p[0], p[1], p[2], p[0], p[2], q[0], q[1], q[1])]
    assert fit(drums, phrase, parse_lane(FULL, FOUR)).changes == 3


def test_a_change_is_counted_on_the_groove_under_a_fill():
    drums = pool({"p": [((0,), (4,))]}, fills=[((0,), (4,))])
    assert fit(drums, picks(drums, FULL, 5, fills=True), parse_lane(FULL, FOUR)).changes == 0


def test_refusals():
    drums = pool({"p": [((0,), (4,))]})
    with pytest.raises(ValueError, match="^bar 1 of the riff has 12 step\\(s\\): a bar of 4/4 has 16$"):
        pick_riff(drums, 1, random.Random(1), riff=parse_lane("x...........", (3, 4)))
    with pytest.raises(ValueError, match="^the riff has no bar$"):
        pick_riff(drums, 1, random.Random(1), riff=())
    for bars in (0, 4097):
        with pytest.raises(ValueError, match=f"^a phrase of {bars} bar\\(s\\): 1 to 4096$"):
            pick_riff(drums, bars, random.Random(1), riff=parse_lane(FULL, FOUR))


def test_a_riff_changes_nothing_in_what_generate_picks_without_one():
    drums = pool({"a": [((0,), (4,)), ((0, 3), (4,))], "b": [((0, 8), (4, 12))]}, fills=[((0,), (5,))])
    before = generate(drums, 12, random.Random(5), fills=True)
    picks(drums, HALF, 12, seed=5, fills=True)
    assert generate(drums, 12, random.Random(5), fills=True) == before


def test_a_phrase_may_be_4096_bars():
    drums = pool({"p": [((0,), (4,))]})
    assert len(picks(drums, FULL, 4096)) == 4096
