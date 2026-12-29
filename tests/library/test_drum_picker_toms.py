"""library.drum_picker.pick_drums: no groove bar that holds a tom, and which fill a phrase picked to a typed rhythm takes."""

import random
from itertools import product

import pytest
from test_drum_picker import mask, score

from groovebin.events import Note
from groovebin.library.drum_picker import pick_drums
from groovebin.library.generate import Bar, Pool
from groovebin.library.groove import Bar as Lanes

AD, KICK, HAT, TOM = "addictive-drums-2", 36, 49, 71
TYPED = [Lanes(16, mask(0, 8), mask(4, 12), 0)]
AS_TYPED = mask(0, 8) | mask(4, 12) << 16


def made(key, *bars, map_name=AD):
    """A pattern: each bar its onsets and the pitches it holds besides a hat."""
    return tuple(Bar(key, key, i, len(bars), tuple(Note(240 * j, 60, 10, p, 100) for j, p in enumerate((HAT, *pitches))), onsets, 120.0, map_name)
                 for i, (onsets, pitches) in enumerate(bars))


def pool(*patterns, fills=()):
    return Pool((4, 4), {bars[0].key: bars for bars in patterns}, tuple(fills), 0)


def picked(from_pool, bars, seed=1, **how):
    return [(p.bar.key, p.bar.index) for p in pick_drums(from_pool, bars, random.Random(seed), rhythm=TYPED, voices=(0, 1), **how)]


def test_a_bar_that_holds_a_tom_is_not_picked_however_well_it_fits_and_its_patterns_other_bars_are():
    tom_first = made("a", (AS_TYPED, (TOM,)), (AS_TYPED, ()))
    far = made("b", (0, ()))                                           # four steps off
    for seed in range(20):
        assert picked(pool(tom_first, far), 3, seed) == [("a", 1)] * 3
        assert picked(pool(made("a", (AS_TYPED, (TOM,))), far), 3, seed) == [("b", 0)] * 3
        assert picked(pool(made("a", (AS_TYPED, ())), far), 3, seed) == [("a", 0)] * 3


@pytest.mark.parametrize("tick", [0, 1800, 3839])
def test_a_tom_anywhere_in_the_bar_counts(tick):
    """One just ahead of the next bar line is the bar's own note too."""
    (b,) = made("a", (AS_TYPED, ()))
    held = Bar(b.key, b.id, 0, 1, (*b.notes, Note(tick, 60, 10, TOM, 1)), b.onsets, b.tempo, b.map)
    assert picked(pool((held,), made("b", (0, ()))), 1) == [("b", 0)]


def test_a_tom_is_one_by_the_bars_own_map():
    """71 is a tom in Addictive Drums 2's map and none in GM's, where 48 is one; 48 is its hi-hat's pedal."""
    far = made("b", (0, ()))
    assert picked(pool(made("a", (AS_TYPED, (48,))), far), 1) == [("a", 0)] == picked(pool(made("a", (AS_TYPED, (71,)), map_name="gm"), far), 1)
    assert picked(pool(made("a", (AS_TYPED, (48,)), map_name="gm"), far), 1) == [("b", 0)]


def test_a_pool_whose_every_bar_holds_a_tom_is_refused_by_that_and_one_free_bar_is_enough():
    toms = [made("a", (AS_TYPED, (TOM,)), (0, (TOM,))), made("c", (0, (65,)))]
    with pytest.raises(ValueError, match=r"^every bar of the 2 pattern\(s\) holds a tom: a typed rhythm is picked from bars without one$"):
        picked(pool(*toms), 2)
    assert picked(pool(*toms, made("b", (0, ()))), 2) == [("b", 0)] * 2


def test_a_fill_still_holds_its_toms():
    (fill,) = made("f", (AS_TYPED, (TOM, 65)))
    got = pick_drums(pool(made("a", (AS_TYPED, ())), fills=[fill]), 8, random.Random(1), fills=True, rhythm=TYPED, voices=(0, 1))
    assert [p.bar.key for p in got] == ["a", "a", "a", "f"] * 2


def test_the_picks_cost_no_more_than_any_other_sequence_of_bars_without_a_tom():
    barred = 0
    for case in range(200):
        rng = random.Random(case)
        small = pool(*(made(f"p{p}", *((rng.getrandbits(6) | rng.getrandbits(6) << 16, (TOM,) * (rng.random() < 0.4)) for _ in range(rng.randint(1, 3))))
                       for p in range(rng.randint(1, 3))))
        free = [b for b in small.bars if TOM not in {n.pitch for n in b.notes}]
        typed, bars = [Lanes(16, rng.getrandbits(6), rng.getrandbits(6), 0) for _ in range(rng.randint(1, 3))], rng.randint(1, 4)
        if not free:
            continue
        targets, care = [t.kick | t.snare << 16 for t in typed], 0xFFFFFFFF
        costs = {seq: score(small, seq, targets, care) for seq in product(small.bars, repeat=bars)}
        best = min(cost for seq, cost in costs.items() if all(b in free for b in seq))
        got = [p.bar for p in pick_drums(small, bars, random.Random(case), rhythm=typed, voices=(0, 1))]
        assert all(b in free for b in got) and score(small, got, targets, care) == best, case
        barred += best > min(costs.values())
    assert barred > 40, barred


def test_a_fill_is_the_one_nearest_the_bar_it_replaces_not_the_rhythm_typed_nor_an_empty_bar():
    """The bar replaced is two steps off the typed lanes; each other fill is nearest one of the wrong readings."""
    replaced = mask(0, 2, 8) | mask(4) << 16
    near, typed, empty = (made(name, (onsets, ()))[0] for name, onsets in
                          (("near", mask(0, 2, 8, 9) | mask(4) << 16), ("typed", AS_TYPED), ("empty", 0)))
    for seed in range(10):
        got = pick_drums(pool(made("a", (replaced, ())), fills=[typed, empty, near]), 4, random.Random(seed), fills=True, rhythm=TYPED,
                         voices=(0, 1))
        assert (got[3].bar.key, got[3].fill, got[3].replaces.key) == ("near", True, "a")
