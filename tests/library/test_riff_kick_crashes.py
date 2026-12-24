"""Which crashes of the hands' pattern a kick written on a riff leaves in: those on beats 2 and 4 and on the kicks the
riff asks for, or every one where the groove keeps time on them."""

from collections import Counter
from dataclasses import replace

import pytest
from kick_cases import BACK, BAR, STEP, beats_of, flat, joined, lane, made, riff, term

from groovebin.events import Note
from groovebin.library.generate import Pool
from groovebin.library.riff_kick import firmed
from groovebin.maps import drum_map

GM, AD = drum_map("gm"), drum_map("addictive-drums-2")
CRASH, CRASH_2, SPLASH, CHINA = (GM.find(f"cymbal {k}") for k in (1, 2, 3, 4))
BELL = GM.find("ride bell")             # a stroke that keeps time as a crash does, and is none
SPARSE = [(0, 40, 90), (6, 43, 90)]     # asks for a kick on 0 and on 6
LATE = [(2, 40, 90), (6, 43, 90)]       # asks for a kick on 2 and on 6
STEADY = tuple(range(0, 16, 2))         # asks for none
FIGURE = ((0, 10), BACK)                # its kick on 10 is filled in between those of the riff
EARLY = 10                              # ticks ahead of a bar line, still nearest it once the timing has moved it


def crashing(*bars, beat=FIGURE, pitch=CRASH, length=STEP):
    """One pattern of ``beat``, a crash on each step of ``bars``, or each (tick of the bar, note) there."""
    pool = beats_of(p=[beat] * len(bars))

    def struck(at):
        tick, note = at if isinstance(at, tuple) else (at * STEP, pitch)
        return Note(tick, length, 10, note, 100)

    held = tuple(replace(bar, notes=tuple(sorted((*bar.notes, *map(struck, more)), key=lambda n: (n.tick, n.pitch))))
                 for bar, more in zip(pool.patterns["p"], bars, strict=True))
    return Pool(pool.sig, {"p": held}, (), 0)


def twin(pool):
    """``pool`` with a ride bell in each crash's place: its phrase draws the same timing, so it shows every crash's."""
    return Pool(pool.sig, {key: tuple(replace(b, notes=tuple(replace(n, pitch=BELL) if n.pitch == CRASH else n for n in b.notes))
                                      for b in bars) for key, bars in pool.patterns.items()}, (), 0)


def crashes(ph, *pitches):
    """The sixteenths, bar by bar and past the end, of the phrase's strokes of ``pitches``."""
    return sorted((n.tick + STEP // 2) // STEP for n in ph.notes if n.pitch in (pitches or (CRASH,)))


@pytest.mark.parametrize("step", range(16))
def test_a_crash_stays_on_beats_2_and_4_and_on_a_kick_the_riff_asks_for_alone(step):
    """The kicks are on 0 and 6, asked for, and on 10, filled in; the strum on 8 asks for none."""
    ph, kick = made(crashing([step]), riff([*SPARSE, (8, 43, 80)]))
    assert lane(ph, "kick") == [{0, 6, 10}] and (kick.asked, kick.filled) == (2, 1) and lane(ph, "snare") == [{4, 12}]
    assert crashes(ph) == ([step] if step in (0, 4, 6, 12) else [])
    assert kick.cymbals_left_out == (step not in (0, 4, 6, 12))


def test_each_bar_is_read_against_the_kicks_the_riff_asks_for_in_it():
    pool = crashing([0], [0], [6], [2])
    ph, kick = made(pool, riff(SPARSE, LATE), 4)
    assert crashes(ph) == [0, 32 + 6, 48 + 2] and kick.cymbals_left_out == 1


def test_a_snare_of_the_patterns_own_off_beats_2_and_4_keeps_no_crash():
    ph, kick = made(crashing([11], beat=((0, 6), (4, 11, 12))), riff(SPARSE))
    assert crashes(ph) == [] and kick.cymbals_left_out == 1


@pytest.mark.parametrize(("step", "stays"), [(0, False), (8, False), (4, True), (12, True)])
def test_with_no_kick_asked_for_only_the_crashes_on_2_and_4_stay(step, stays):
    """Over the pattern's own kick on 0 and 8, its snare on 4 alone: it is no figure."""
    ph, kick = made(crashing([step], beat=((0, 8), (4,))), flat(STEADY))
    assert lane(ph, "kick") == [{0, 8}] and (kick.asked, kick.filled) == (0, 0)
    assert crashes(ph) == [step] * stays and kick.cymbals_left_out == (not stays)


@pytest.mark.parametrize(("bars", "left", "out"), [
    (([2, 3, 5], []), [], 3),
    (([2, 3, 5, 7], []), [2, 3, 5, 7], 0),                  # all in one bar: two a bar over the phrase
    (([2, 3], [2, 5]), [2, 3, 18, 21], 0),
    (([2], [2]), [], 2),
    (([0, 2, 4], []), [0, 4], 1),
    (([0, 2, 4], [2]), [0, 2, 4, 18], 0),                   # counted before any is left out
    (([2, 3, (2 * STEP, CRASH_2)], [2]), [], 4),            # two struck together are on one sixteenth
    (([2, 3, 5, (2 * STEP, CRASH_2)], [2]), [2, 2, 3, 5, 18], 0),
])
def test_crashes_on_two_sixteenths_a_bar_or_more_over_the_phrase_all_stay(bars, left, out):
    ph, kick = made(crashing(*bars), riff(SPARSE, SPARSE))
    assert crashes(ph, CRASH, CRASH_2) == left and kick.cymbals_left_out == out


def test_the_line_is_the_phrases_not_its_patterns():
    """The pattern has three in two bars; the phrase's one bar holds all three, then its three bars six."""
    pool = crashing([2, 3, 5], [])
    assert crashes(made(pool, riff(SPARSE))[0]) == [2, 3, 5]
    assert crashes(made(pool, riff(SPARSE), 3)[0]) == [2, 3, 5, 34, 35, 37]
    assert crashes(made(pool, riff(SPARSE), 4)[0]) == []


def test_a_crash_just_ahead_of_a_bar_line_is_on_the_next_downbeat_and_ahead_of_the_phrases_end_on_bar_1s():
    ahead = (BAR - EARLY, CRASH)
    for bars, strums, left, out in ((([ahead], []), (LATE, SPARSE), [16], 0), (([ahead], []), (SPARSE, LATE), [], 1),
                                    (([], [ahead]), (SPARSE, LATE), [32], 0), (([], [ahead]), (LATE, SPARSE), [], 1)):
        ph, kick = made(crashing(*bars), riff(*strums))
        assert crashes(ph) == left and kick.cymbals_left_out == out


def test_a_crash_ahead_of_the_phrases_end_and_one_on_bar_1s_downbeat_are_on_one_sixteenth():
    ph, kick = made(crashing([0, (BAR - EARLY, CRASH)]), riff(LATE))
    assert crashes(ph) == [] and kick.cymbals_left_out == 2
    ph, kick = made(crashing([0, 1, (BAR - EARLY, CRASH)]), riff(LATE))
    assert crashes(ph) == [0, 1, 16] and kick.cymbals_left_out == 0


def test_a_crash_counts_where_the_timing_has_moved_it():
    """A crash midway between 5 and 6, where the riff asks for a kick, over the seeds: its twin shows where it is."""
    pool, seen = crashing([(5 * STEP + STEP // 2, CRASH)]), Counter()
    for seed in range(60):
        (ph, kick), (shown, _) = (made(p, riff(SPARSE), seed=seed) for p in (pool, twin(pool)))
        there = crashes(shown, BELL)
        assert there in ([5], [6]) and crashes(ph) == [s for s in there if s == 6]
        assert kick.cymbals_left_out == (there == [5])
        seen[there[0]] += 1
    assert min(seen[5], seen[6]) > 10


@pytest.mark.parametrize("pitch", [CRASH, CRASH_2, SPLASH, CHINA])
def test_a_china_and_a_splash_are_left_out_as_a_crash_is(pitch):
    ph, kick = made(crashing([2], pitch=pitch), riff(SPARSE))
    assert crashes(ph, pitch) == [] and kick.cymbals_left_out == 1


@pytest.mark.parametrize("word", ["ride", "ride bell", "hihat open", "hihat pedal", "cowbell", "tambourine"])
def test_a_ride_a_hi_hat_and_percussion_stay(word):
    pitch = GM.find(word)
    ph, kick = made(crashing([3], pitch=pitch), riff(SPARSE))
    assert crashes(ph, pitch) == [3] and kick.cymbals_left_out == 0


def in_the_other_map(*bars):
    """`crashing` with every note of the pattern moved to the other map's note of its term."""
    pool = crashing(*bars)
    names = {GM.find(t): AD.find(t) for t in ("kick", "snare", "hihat closed", "cymbal 1")}
    return Pool(pool.sig, {"p": tuple(replace(b, map="addictive-drums-2", notes=tuple(replace(n, pitch=names.get(n.pitch, n.pitch))
                                                                                       for n in b.notes))
                                      for b in pool.patterns["p"])}, (), 0)


def test_a_choke_stays_and_the_crash_it_stops_goes():
    choke, crash = AD.find("choke cymbal 1"), AD.find("cymbal 1")
    ph, kick = made(in_the_other_map([2, (3 * STEP, choke)]), riff(SPARSE))
    assert crashes(ph, choke) == [3] and crashes(ph, crash) == [] and kick.cymbals_left_out == 1


def test_a_crash_is_read_in_the_map_the_phrase_is_written_in():
    crash = AD.find("cymbal 1")
    assert crash not in GM.family("cymbal")
    ph, kick = made(crashing([2, 6], []), riff(SPARSE), 2, map_name="addictive-drums-2")
    assert crashes(ph, crash) == [6] and kick.cymbals_left_out == 1


def test_nothing_else_moves_and_a_crash_cut_short_by_one_left_out_stays_that_long():
    """The crash on 6 sounds for a bar and ends where the one on 9 began. The twin holds the same draws."""
    pool = crashing([0, 6, 9], [2, (3 * STEP, GM.find("ride"))], [], length=BAR)
    (ph, kick), (whole, beside) = (made(p, riff(SPARSE, [], SPARSE), seed=4) for p in (pool, twin(pool)))
    named = [replace(n, pitch=CRASH) if n.pitch == BELL else n for n in whole.notes]
    gone = [n for n in named if n.pitch == CRASH and (n.tick + STEP // 2) // STEP in (9, 18)]
    assert len(gone) == kick.cymbals_left_out == 2 and beside.cymbals_left_out == 0
    assert list(ph.notes) == [n for n in named if n not in gone]
    cut = next(n for n in ph.notes if n.pitch == CRASH and n.tick > 5 * STEP)
    assert cut.end == gone[0].tick
    assert ph.played == whole.played and replace(ph, notes=(), picks=()) == replace(whole, notes=(), picks=())
    assert firmed(ph) == ph and replace(kick, cymbals_left_out=0, beat=None) == replace(beside, beat=None)


def test_the_hands_are_picked_with_their_crashes_counted_as_they_were():
    """`p` is the nearer, and loses its crash; `q`, a step farther, has none to lose."""
    pool = joined(crashing([2], beat=((0, 6), BACK)), beats_of(q=[((0,), BACK)]))
    ph, kick = made(pool, riff(SPARSE))
    assert ph.picks[0].bar.key == "p" and kick.cymbals_left_out == 1 and "cymbal" not in {term(n.pitch) for n in ph.notes}
