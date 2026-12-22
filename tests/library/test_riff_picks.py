"""Drum bars picked to a riff: beats only, whole patterns in their own order, the fewest misses, the tie-breaks, the
fills, and what the fit counts."""

import random

import pytest
from riff_cases import FOUR, drum_bars, names, picks, pool

from groovebin.library.generate import Pick, Pool, generate
from groovebin.library.riff import Fit, fit, parse_lane, pick_riff

ON = "x---x---x---x---"
FULL = "x---------------"
BEAT = ((0, 8), (4, 12))        # kick and snare on the riff ON's notes


def lane_of(*steps):
    return "".join("x" if s in steps else "." for s in range(16))


def joined(*pools):
    return Pool(FOUR, {k: v for p in pools for k, v in p.patterns.items()}, tuple(f for p in pools for f in p.fills), 0)


def drawn(drums, key):
    return [Pick(b, False, None) for b in drums.patterns[key]]


def test_the_pick_is_the_pattern_whose_kick_and_snare_are_on_the_riffs_notes():
    drums = pool({"half": [((0,), (4,))], "on": [BEAT], "off": [((0, 3, 10), (4, 13))]})
    for seed in range(10):
        got = picks(drums, ON, seed=seed)
        assert names(got) == [("on", 0)] and got[0].distance == 0


def test_a_pattern_that_is_no_beat_is_not_picked_however_well_it_meets_the_riff():
    """`tom` strikes every note of the riff and nothing else, with a tom on step 6; `beat` misses six."""
    drums = joined(pool({"tom": [BEAT]}, toms=(6,)), pool({"beat": [((0, 1, 2, 3, 8), (4, 12, 13, 14, 15))]}))
    for seed in range(10):
        got = picks(drums, ON, seed=seed, bpm=120.0)
        assert names(got) == [("beat", 0)] and got[0].distance == 6


@pytest.mark.parametrize(("saved", "taken"), [(5, {True}), (4, {True}), (3, {False}), (2, {False})])
def test_a_change_of_pattern_is_taken_for_four_misses_saved_and_not_for_three(saved, taken):
    """`a` is the riff's first bar and, in its second, the riff's second bar with ``saved`` kicks more; `b` is the
    riff's second bar, six steps off its first. Staying in `a` costs ``saved`` misses, changing to `b` costs 3; equal,
    the phrase entering fewer patterns is taken."""
    second = (0, 2, 6, 10, 12, 14)
    a = [BEAT, ((0, 2, 6, 10, 14, *(1, 3, 5, 7, 9)[:saved]), (12,))]
    drums = pool({"a": a, "b": [((0, 2, 6, 10, 14), (12,))]})
    seen = set()
    for seed in range(30):
        got = names(picks(drums, f"{ON}|{lane_of(*second)}", seed=seed))
        assert got in ([("a", 0), ("a", 1)], [("a", 0), ("b", 0)]), got
        seen.add(got[1] == ("b", 0))
    assert seen == taken


def test_a_pattern_is_entered_at_its_first_bar_though_its_second_would_miss_less():
    drums = pool({"p": [((0, 1, 2, 3, 5, 8), (4, 12)), BEAT], "q": [((0,), (4,))]})
    for seed in range(10):
        got = picks(drums, ON, seed=seed)
        assert names(got) == [("q", 0)] and got[0].distance == 2


def test_a_pattern_plays_in_its_own_order_and_loops():
    drums = pool({f"p{i}": [BEAT] * 3 for i in range(5)})
    for seed in range(10):
        got = names(picks(drums, ON, 7, seed=seed))
        assert [index for _, index in got] == [0, 1, 2, 0, 1, 2, 0] and len({key for key, _ in got}) == 1


def tagged(*tempos):
    return joined(*(pool({f"at {t}": [BEAT]}, tempo=t) for t in tempos))


def keys(drums, bpm, seeds=range(30), bars=1):
    return {p.bar.key for seed in seeds for p in picks(drums, ON, bars, seed=seed, bpm=bpm)}


def test_equal_phrases_go_to_the_pattern_tagged_nearest_the_riffs_tempo_half_and_double_alike():
    assert keys(tagged(60.0, 240.0), 120.0) == {"at 60.0", "at 240.0"}
    assert keys(tagged(60.0, 240.0, 110.0), 120.0) == {"at 110.0"}
    assert keys(tagged(110.0, None, 60.0), 120.0) == {"at None"}
    assert keys(tagged(120.0, None), 120.0) == {"at 120.0", "at None"}      # untagged draws level with an exact tag
    assert keys(tagged(60.0, 240.0, 110.0), 120.0, bars=6) == {"at 110.0"}


def test_with_no_tempo_given_equal_phrases_go_to_the_seed_and_a_seed_repeats():
    drums = tagged(60.0, 110.0, 240.0, None)
    assert keys(drums, None) == {"at 60.0", "at 110.0", "at 240.0", "at None"}
    first = [names(picks(drums, ON, 4, seed=seed)) for seed in range(20)]
    assert [names(picks(drums, ON, 4, seed=seed)) for seed in range(20)] == first


def test_the_tempo_tie_break_never_buys_a_miss_over_4096_bars():
    """The riff has notes in its last bar only. `slow`, tagged 1 bpm, strikes them all; `exact`, at the riff's tempo,
    misses one."""
    drums = joined(pool({"exact": [BEAT]}), pool({"slow": [((0, 8, 14), (4, 12))]}, tempo=1.0))
    riff = "|".join(["." * 16] * 4095 + [lane_of(0, 4, 8, 12, 14)])
    got = picks(drums, riff, 4096, bpm=120.0)
    assert {p.bar.key for p in got} == {"slow"}
    assert fit(drums, got, parse_lane(riff, FOUR), 120.0).misses == 0


def test_a_stroke_played_onto_the_next_bar_line_is_struck_on_that_downbeat():
    """The first bar plays a kick onto the second bar's line, where the riff has a note and the second bar none."""
    drums = pool({"p": [((0, 16), (4,)), ((8,), (4,))]})
    riff = parse_lane(f"{lane_of(0, 4)}|{lane_of(0, 4, 8)}", FOUR)
    assert fit(drums, drawn(drums, "p"), riff).misses == 0
    assert fit(drums, drawn(drums, "p")[:1], riff).misses == 0
    assert fit(drums, drawn(drums, "p")[1:] * 2, riff).misses == 2 + 1


def test_a_bar_is_charged_what_the_bar_played_before_it_plays_onto_its_line():
    """`a`'s second bar is `b`'s, and `a`'s first plays a kick onto its line, on the riff's note."""
    drums = pool({"a": [((0, 16), (4,)), ((8,), (4,))], "b": [((0,), (4,)), ((8,), (4,))]})
    riff = f"{lane_of(0, 4)}|{lane_of(0, 4, 8)}"
    for seed in range(10):
        got = picks(drums, riff, seed=seed)
        assert names(got) == [("a", 0), ("a", 1)] and [p.distance for p in got] == [0, 0]
    assert fit(drums, drawn(drums, "b"), parse_lane(riff, FOUR)).misses == 1


def test_a_sidestick_is_struck_as_a_snare():
    drums = pool({"side": [((0, 8), (), (4, 12))], "none": [((0,), (4,))]})
    for seed in range(10):
        got = picks(drums, ON, seed=seed)
        assert names(got) == [("side", 0)] and got[0].distance == 0
    onto = pool({"p": [((0,), (4,), (16,)), ((8,), (4,))]})
    assert fit(onto, drawn(onto, "p"), parse_lane(f"{lane_of(0, 4)}|{lane_of(0, 4, 8)}", FOUR)).misses == 0


GROOVE = ((8,), (4, 12))      # misses the riff ON's note on 1


def fills_pool(*fills, tempo=120.0, groove=GROOVE):
    return pool({"p": [groove]}, fills=fills, tempo=tempo)


def test_every_fourth_bar_is_the_fill_leaving_the_fewest_misses_in_its_bar_and_the_next():
    """`fill 0` is the groove, a miss on 1, with a kick played onto the next bar's line, where it meets the riff;
    `fill 1` meets the note on 1 and leaves the next bar its miss; `fill 2` does both, a step farther off."""
    near, own, both = ((8, 16), (4, 12)), ((0, 8), (4, 12)), ((0, 8, 16), (4, 12))
    for seed in range(10):
        assert picks(fills_pool(near, own, both), ON, 5, seed=seed, fills=True)[3].bar.key == "fill 2"
    got = picks(fills_pool(near, own), ON, 8, fills=True)
    assert [p.fill for p in got] == [False, False, False, True] * 2
    assert [p.bar.key for p in got if p.fill] == ["fill 0", "fill 1"]
    assert [p.replaces.key for p in got if p.fill] == ["p", "p"]


def test_fills_with_equal_misses_go_to_the_one_nearest_the_bar_replaced_then_the_seed():
    drums = fills_pool(((0, 1, 2), (4,)), ((0, 1), (4,)), ((0,), (4, 5)), ((0,), (6, 7, 8, 9)), groove=((0,), (4,)))
    got = {picks(drums, FULL, 4, seed=seed, fills=True)[3].bar.key for seed in range(30)}
    assert got == {"fill 1", "fill 2"}
    assert {picks(drums, FULL, 4, seed=seed, fills=True)[3].distance for seed in range(5)} == {1}


def test_a_fill_over_the_stroke_limit_at_the_riffs_tempo_is_not_picked():
    """`fill 0` strikes every note of the riff in 27 strokes, 6.75 a second at its own 60 bpm and 13.5 at 120."""
    every = "x" * 16
    busy = drum_bars("fill 0", [(tuple(range(16)), (4, 8, 12))], tempo=60.0, hats=tuple(range(0, 16, 2)))[0]
    plain = drum_bars("fill 1", [((0,), (4,))])[0]
    drums = Pool(FOUR, pool({"p": [((0,), (4,))]}).patterns, (busy, plain), 0)
    assert len(busy.notes) == 27
    assert picks(drums, every, 4, fills=True)[3].bar.key == "fill 0"
    assert picks(drums, every, 4, fills=True, bpm=120.0)[3].bar.key == "fill 1"


def test_the_fit_counts_misses_changes_and_how_many_patterns_are_a_beat():
    """Two of three patterns are a beat at 120 bpm, `busy` not at 215; the phrase holds `p` and a fill."""
    drums = joined(pool({"p": [BEAT, ((0,), (4,)), BEAT, BEAT], "busy": [((0, 1, 2, 3, 5, 6, 7, 8, 9), (4, 12))]},
                        fills=[((0, 6), (4, 12))]),
                   pool({"tom": [BEAT]}, toms=(6,)))
    bars = drums.patterns["p"]
    phrase = [*(Pick(b, False, None) for b in bars[:3]), Pick(drums.fills[0], True, 1, bars[3])]
    riff = parse_lane(ON, FOUR)
    assert fit(drums, phrase, riff, 120.0) == Fit(4, 0 + 2 + 0 + 2, 0, 2, 3, 120.0)
    assert fit(drums, phrase, riff, 215.0) == Fit(4, 4, 0, 1, 3, 215.0)
    assert fit(drums, phrase, riff) == Fit(4, 4, 0, 2, 3, None)


def test_a_change_is_a_bar_that_is_not_the_one_after_the_pick_before_it():
    drums = pool({"p": [BEAT] * 3, "q": [BEAT] * 3})
    p, q = drums.patterns["p"], drums.patterns["q"]
    phrase = [Pick(b, False, 0) for b in (p[0], p[1], p[2], p[0], p[2], q[0], q[1], q[1])]
    assert fit(drums, phrase, parse_lane(FULL, FOUR)).changes == 3


def test_a_change_is_counted_on_the_groove_under_a_fill():
    drums = pool({"p": [BEAT]}, fills=[BEAT])
    assert fit(drums, picks(drums, FULL, 5, fills=True), parse_lane(FULL, FOUR)).changes == 0


AT_215 = ("every bar of a beat has a kick, a snare or sidestick on a beat after the first, 2 timekeeping strokes or more and no tom, "
          "and plays at most 13.1 strokes a second, at most 5.4 of them timekeeping")
IN_2_4 = ("every bar of a beat has a kick, a snare or sidestick on an eighth after the first, 2 timekeeping strokes or more and no "
          "tom, and plays at most 13.1 strokes a second, at most 5.4 of them timekeeping; in 2/4 the hi-hat's pedal is a "
          "timekeeping stroke")


def test_in_2_4_a_two_beat_with_its_snare_on_the_ands_is_picked_and_a_pool_with_none_says_the_2_4_rule():
    two = pool({"t": [((0, 4), (2, 6))]}, sig=(2, 4), hats=(0, 4))
    assert names(picks(two, "x.x.x.x.", bpm=120.0)) == [("t", 0)]
    toms = pool({"t": [((0, 4), (2, 6))]}, sig=(2, 4), hats=(0, 4), toms=(5,))
    with pytest.raises(ValueError) as refused:
        picks(toms, "x.x.x.x.", bpm=120.0)
    assert str(refused.value) == f"none of the 1 pattern(s) is a beat at 120 bpm: {IN_2_4}"


def test_refusals():
    drums = pool({"p": [BEAT]})
    with pytest.raises(ValueError, match="^bar 1 of the riff has 12 step\\(s\\): a bar of 4/4 has 16$"):
        pick_riff(drums, 1, random.Random(1), riff=parse_lane("x...........", (3, 4)))
    with pytest.raises(ValueError, match="^the riff has no bar$"):
        pick_riff(drums, 1, random.Random(1), riff=())
    for bars in (0, 4097):
        with pytest.raises(ValueError, match=f"^a phrase of {bars} bar\\(s\\): 1 to 4096$"):
            pick_riff(drums, bars, random.Random(1), riff=parse_lane(FULL, FOUR))
    toms = pool({"t": [BEAT]}, toms=(6,))
    with pytest.raises(ValueError) as refused:
        picks(toms, ON, bpm=215.0)
    assert str(refused.value) == f"none of the 1 pattern(s) is a beat at 215 bpm: {AT_215}"
    with pytest.raises(ValueError) as refused:
        picks(toms, ON)
    assert str(refused.value) == f"none of the 1 pattern(s) is a beat at its own tempo: {AT_215}"
    busy = Pool(FOUR, drums.patterns, drum_bars("fill 0", [(tuple(range(16)), tuple(range(16)))], hats=tuple(range(8))), 0)
    assert len(busy.fills[0].notes) == 40
    with pytest.raises(ValueError) as refused:
        picks(busy, ON, fills=True, bpm=215.0)
    assert str(refused.value) == "none of the 1 fill bar(s) plays at most 13.1 strokes a second at 215 bpm"
    assert names(picks(busy, ON, bpm=215.0)) == [("p", 0)]


def test_refusals_come_in_order_the_riff_then_the_beats_then_the_fills():
    both = Pool(FOUR, pool({"t": [BEAT]}, toms=(6,)).patterns,
                drum_bars("fill 0", [(tuple(range(16)), tuple(range(16)))], hats=tuple(range(8))), 0)
    with pytest.raises(ValueError, match="^none of the 1 pattern"):
        picks(both, ON, fills=True, bpm=215.0)
    with pytest.raises(ValueError, match="^a phrase of 0 bar"):
        pick_riff(both, 0, random.Random(1), riff=parse_lane(ON, FOUR), fills=True, bpm=215.0)
    with pytest.raises(ValueError, match="^bar 1 of the riff has 12"):
        pick_riff(both, 1, random.Random(1), riff=parse_lane("x...........", (3, 4)), fills=True, bpm=215.0)


def test_a_riff_changes_nothing_in_what_generate_picks_without_one():
    drums = pool({"a": [BEAT, ((0, 3), (4,))], "b": [((0, 8), (4, 12))]}, fills=[((0,), (5,))])
    before = generate(drums, 12, random.Random(5), fills=True)
    picks(drums, FULL, 12, seed=5, fills=True)
    assert generate(drums, 12, random.Random(5), fills=True) == before


def test_a_phrase_may_be_4096_bars():
    drums = pool({"p": [BEAT]})
    assert len(picks(drums, FULL, 4096)) == 4096
