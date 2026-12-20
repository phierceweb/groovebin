"""Drum bars picked to a typed kick and snare: the nearest real bars, one pattern kept in its own order."""

import random
from dataclasses import replace
from functools import partial
from itertools import product

import pytest
from smf_bytes import csv_row, pattern_file, write_csv

from groovebin.library.drum_picker import least_cost, pick_drums
from groovebin.library.generate import Bar, Pool, generate, load_pool
from groovebin.library.groove import Bar as Lanes
from groovebin.library.groove_text import parse_rhythm
from groovebin.library.index import build

BAR, STEP = 3840, 240
KICK, SNARE, HAT, RIDE, TOM = 0x24, 0x26, 0x31, 60, 0x47


def bar(kicks, snares, hand=HAT):
    return [(s * STEP, KICK, 100) for s in kicks] + [(s * STEP, SNARE, 96) for s in snares] + [(0, hand, 70)]


def bars_file(*bars):
    return pattern_file(960, [(k * BAR + t, p, v, 120) for k, b in enumerate(bars) for t, p, v in b])


PLAIN = bars_file(bar([0], [8]), bar([0, 10], [8]))
VERSE = bars_file(bar([2, 8], [4, 12]), bar([0, 8, 10, 14], [4, 12]))
ONE = bars_file(bar([2, 8], [4, 12], RIDE))
TWO = bars_file(bar([0, 8, 10, 14], [4, 12], RIDE))
FILL = bars_file([(0, TOM, 90), (960, TOM, 100), (1920, SNARE, 120), (2880, SNARE, 127)])
TYPED = "kick=..x.....x.......|x.......x.x...x. snare=....x.......x..."


def library(folder):
    rows = [csv_row(f"g/{name}.mid", "Grooves", variant, "Rock", "4/4", "120", beat, "0.5", "0.7", data)
            for name, variant, beat, data in (("plain", "Verse 01", True, PLAIN), ("verse", "Verse 02", True, VERSE),
                                              ("one", "Verse 03", True, ONE), ("two", "Verse 04", True, TWO),
                                              ("fill", "Fills 01", False, FILL))]
    db = folder / "lib.sqlite"
    build(db, csv_path=write_csv(folder / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    return db


@pytest.fixture(scope="module")
def pool(tmp_path_factory):
    return load_pool(library(tmp_path_factory.mktemp("drum-picker")), sig=(4, 4), fills=True)


def picks(pool, text, bars, seed=1, fills=False):
    rhythm, voices = parse_rhythm(text)
    return pick_drums(pool, bars, random.Random(seed), fills=fills, rhythm=rhythm, voices=voices)


def lanes(pick):
    return pick.bar.onsets & 0xFFFF, pick.bar.onsets >> 16


def mask(*steps):
    return sum(1 << s for s in steps)


def test_a_typed_rhythm_takes_the_pattern_that_plays_it_in_its_own_order(pool):
    for seed in range(10):
        got = picks(pool, TYPED, 4, seed)
        assert [p.bar.index for p in got] == [0, 1, 0, 1] and len({p.bar.key for p in got}) == 1
        assert [p.distance for p in got] == [0, 0, 0, 0] and not any(p.fill for p in got)
        assert lanes(got[1]) == (mask(0, 8, 10, 14), mask(4, 12))


def test_a_change_of_pattern_is_taken_when_it_saves_more_than_it_costs(pool):
    got = picks(pool, "kick=..x.....x.......|x.........x..... snare=....x.......x...|........x.......", 2)
    assert lanes(got[0]) == (mask(2, 8), mask(4, 12)) and lanes(got[1]) == (mask(0, 10), mask(8))
    assert got[0].bar.key != got[1].bar.key and [p.distance for p in got] == [0, 0]


def test_only_the_lanes_typed_count(pool):
    got = picks(pool, "kick=x...............", 2)
    assert got[0].distance == 0 and lanes(got[0]) == (mask(0), mask(8))


def test_equal_bars_go_to_the_seed_and_a_seed_repeats(pool):
    text = "kick=..x.....x....... snare=....x.......x..."
    keys = {picks(pool, text, 1, seed)[0].bar.key for seed in range(20)}
    assert len(keys) == 2
    assert picks(pool, TYPED, 8, 7) == picks(pool, TYPED, 8, 7)


def test_every_fourth_bar_is_a_fill_and_the_groove_carries_on(pool):
    got = picks(pool, TYPED, 8, fills=True)
    assert [p.fill for p in got] == [False, False, False, True] * 2
    assert got[3].replaces.index == 1 and got[4].bar.index == 0 and got[4].bar.key == got[2].bar.key


def test_refusals(pool):
    with pytest.raises(ValueError, match="12 step"):
        picks(pool, "kick=x...x...x...", 2)
    with pytest.raises(ValueError, match="1 to"):
        picks(pool, TYPED, 0)


def score(pool, seq, targets, care):
    """Steps off plus changes of pattern, then the patterns entered past their first bar."""
    off = sum(((b.onsets ^ targets[k % len(targets)]) & care).bit_count() for k, b in enumerate(seq))
    changed = [b for a, b in zip(seq, seq[1:], strict=False) if pool.following(a) is not b]
    return off + len(changed), sum(b.index != 0 for b in (seq[0], *changed))


def test_the_picks_cost_no_more_than_any_other_sequence():
    """Against every sequence of a small generated pool. Which of several equal sequences is picked is the seed's."""
    for case in range(150):
        rng = random.Random(case)
        patterns = {}
        for p in range(rng.randint(1, 3)):
            count = rng.randint(1, 3)
            patterns[f"p{p}"] = tuple(Bar(f"p{p}", f"p{p}", i, count, (), rng.getrandbits(8) | rng.getrandbits(8) << 16,
                                          120.0, "gm") for i in range(count))
        small = Pool((4, 4), patterns, (), 0)
        rhythm = [Lanes(16, rng.getrandbits(8), rng.getrandbits(8), 0) for _ in range(rng.randint(1, 3))]
        voices = rng.choice([(0,), (1,), (0, 1)])
        bars = rng.randint(1, 4)
        care = (0xFFFF if 0 in voices else 0) | (0xFFFF0000 if 1 in voices else 0)
        targets = [(r.kick | r.snare << 16) & care for r in rhythm]
        best = min(score(small, seq, targets, care) for seq in product(small.bars, repeat=bars))
        got = pick_drums(small, bars, random.Random(case), rhythm=rhythm, voices=voices)
        assert score(small, [p.bar for p in got], targets, care) == best, case
        assert [p.distance for p in got] == [((p.bar.onsets ^ targets[k % len(targets)]) & care).bit_count()
                                             for k, p in enumerate(got)]


def without(pool, field):
    """``pool`` with ``field`` at 0 in every bar and every fill."""
    return replace(pool, patterns={key: tuple(replace(b, **{field: 0}) for b in bars) for key, bars in pool.patterns.items()},
                   fills=tuple(replace(f, **{field: 0}) for f in pool.fills))


def read_without(got, field):
    return [replace(p, bar=replace(p.bar, **{field: 0}), replaces=p.replaces and replace(p.replaces, **{field: 0})) for p in got]


@pytest.mark.parametrize("field", ["carried", "sidestick"])
def test_what_a_bar_plays_onto_the_next_line_and_its_sidestick_change_no_pick_made_without_a_riff(field):
    """The same pool with ``field`` and without: the bars, the fills, the distances and the bars replaced, by a typed
    rhythm on each choice of lanes and by `generate`."""
    for case in range(300):
        rng = random.Random(case)

        def drawn(key, count, rng=rng):
            return tuple(Bar(key, key, i, count, (), rng.getrandbits(4), 120.0, "gm", rng.getrandbits(2), rng.getrandbits(2))
                         for i in range(count))

        full = Pool((1, 8), {f"p{p}": drawn(f"p{p}", rng.randint(1, 3)) for p in range(4)},
                    tuple(drawn(f"fill {i}", 1)[0] for i in range(4)), 0)
        rhythm, voices = [Lanes(2, rng.getrandbits(2), rng.getrandbits(2), 0)], ((0,), (1,), (0, 1))[case % 3]
        for fills in (False, True):
            for pick in (partial(pick_drums, rhythm=rhythm, voices=voices), generate):
                got, plain = (pick(pool, 9, random.Random(case), fills=fills) for pool in (full, without(full, field)))
                assert read_without(got, field) == plain, (case, fills, pick)


class Unshuffled(random.Random):
    """Bars favoured in the order the pool holds them."""

    def shuffle(self, x):
        pass


def test_two_sequences_equal_in_every_part_are_chosen_between_alike_whatever_their_bars_play_onto_the_next_line():
    """`first`, `second`, `last` costs two changes; `pair`'s two bars, the second a step off, then `last` costs a step
    and a change. Neither enters a pattern past its first bar, and the places of the bars entered add up alike in the
    order favoured: 1 + 2 + 0 and 3 + 0."""
    def bars(key, *kicks):
        return tuple(Bar(key, key, i, len(kicks), (), mask(*k), 120.0, "gm") for i, k in enumerate(kicks))

    typed = [Lanes(16, mask(*steps), 0, 0) for steps in ((0, 4, 8), (1, 5, 9), (2, 6, 10))]
    plain = Pool((4, 4), {"last": bars("last", (2, 6, 10)), "first": bars("first", (0, 4, 8)), "second": bars("second", (1, 5, 9)),
                          "pair": bars("pair", (0, 4, 8), (1, 5, 9, 13))}, (), 0)
    got = set()
    for second, pair in product(range(4), repeat=2):
        carries = {("second", 0): second, ("pair", 1): pair}
        pool = replace(plain, patterns={key: tuple(replace(b, carried=carries.get((key, b.index), 0)) for b in own)
                                        for key, own in plain.patterns.items()})
        picked = pick_drums(pool, 3, Unshuffled(), rhythm=typed, voices=(0, 1))
        got.add(tuple((p.bar.key, p.bar.index) for p in picked))
    assert len(got) == 1 and got < {(("first", 0), ("second", 0), ("last", 0)), (("pair", 0), ("pair", 1), ("last", 0))}


def pooled(**counts):
    return Pool((4, 4), {key: tuple(Bar(key, key, i, n, (), 0, 120.0, "gm") for i in range(n)) for key, n in counts.items()},
                (), 0)


def named(got):
    return [(b.key, b.index) for b in got]


def test_with_first_only_a_pattern_is_never_entered_past_its_first_bar_whatever_that_costs():
    """Pool order a0, a1, b0. At the start `a`'s second bar costs nothing; after `a` alone, `b`'s second does."""
    one = pooled(a=2, b=1)
    assert named(least_cost(one, [[5, 0, 4]], random.Random(1), change=1)) == [("a", 1)]
    assert named(least_cost(one, [[5, 0, 4]], random.Random(1), change=1, first_only=True)) == [("b", 0)]
    two = pooled(a=1, b=2)
    costs = [[0, 9, 9], [9, 9, 0]]
    for seed in range(10):
        assert named(least_cost(two, costs, random.Random(seed), change=1)) == [("a", 0), ("b", 1)]
        got = named(least_cost(two, costs, random.Random(seed), change=1, first_only=True))
        assert got in ([("a", 0), ("a", 0)], [("b", 0), ("b", 1)]), seed


def test_with_first_only_a_pattern_plays_in_order_and_loops_to_its_first_bar():
    got = least_cost(pooled(p=3), [[0, 0, 0]] * 7, random.Random(1), change=1, first_only=True)
    assert [b.index for b in got] == [0, 1, 2, 0, 1, 2, 0]


def entered_first(pool, seq, costs, change):
    """What ``seq`` costs, a change of pattern ``change``; None where it enters a pattern past its first bar."""
    at = {id(b): i for i, b in enumerate(pool.bars)}
    entered = [seq[0], *(b for a, b in zip(seq, seq[1:], strict=False) if pool.following(a) is not b)]
    if any(b.index for b in entered):
        return None
    return sum(costs[k][at[id(b)]] for k, b in enumerate(seq)) + change * (len(entered) - 1)


def test_with_first_only_the_picks_cost_no_more_than_any_sequence_entering_patterns_at_their_first_bar():
    for case in range(150):
        rng = random.Random(case)
        small = pooled(**{f"p{p}": rng.randint(1, 3) for p in range(rng.randint(1, 3))})
        bars, change = rng.randint(1, 4), rng.randint(0, 3)
        costs = [[rng.randint(0, 4) for _ in small.bars] for _ in range(bars)]
        best = min(t for seq in product(small.bars, repeat=bars) if (t := entered_first(small, seq, costs, change)) is not None)
        got = least_cost(small, costs, random.Random(case), change=change, first_only=True)
        assert entered_first(small, got, costs, change) == best, case


def test_without_first_only_the_picks_cost_no_more_than_any_sequence_wherever_it_enters_a_pattern():
    """Against every sequence, with the flag left out and given as False. In some cases the cheapest enters a pattern
    past its first bar, which ``first_only`` would bar."""
    past_first = 0
    for case in range(150):
        rng = random.Random(case)
        small = pooled(**{f"p{p}": rng.randint(1, 3) for p in range(rng.randint(1, 3))})
        bars, change = rng.randint(1, 4), rng.randint(0, 3)
        costs = [[rng.randint(0, 4) for _ in small.bars] for _ in range(bars)]
        at = {id(b): i for i, b in enumerate(small.bars)}

        def total(seq, small=small, costs=costs, change=change, at=at):
            changes = sum(small.following(a) is not b for a, b in zip(seq, seq[1:], strict=False))
            return sum(costs[k][at[id(b)]] for k, b in enumerate(seq)) + change * changes

        every = list(product(small.bars, repeat=bars))
        best = min(total(seq) for seq in every)
        for options in ({}, {"first_only": False}):
            assert total(least_cost(small, costs, random.Random(case), change=change, **options)) == best, (case, options)
        past_first += best < min(t for seq in every if (t := entered_first(small, seq, costs, change)) is not None)
    assert past_first >= 20, past_first
