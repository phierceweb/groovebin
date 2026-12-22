"""What a beat is at a tempo: each rail of a groove bar, a pattern whole, and the fills held to the stroke limit."""

from dataclasses import replace

import pytest
from riff_cases import EARLY, FOUR, drum_bars

from groovebin.events import Note
from groovebin.library.beat import bar_seconds, beats, fits_tempo, heard, is_beat, timekeeping
from groovebin.library.generate import Pool
from groovebin.library.pattern import SIXTEENTH
from groovebin.maps import NAMES, drum_map

OFF = (1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15)     # the snare's steps off the backbeat in 4/4


def bar_of(strokes=None, *, kick=(0,), snare=(4,), side=(), hats=(0, 8), toms=(), steps=16, tempo=120.0,
           map_name="gm", key="p"):
    """One kick, a snare on step 4 and hats on 0 and 8 unless given; with ``strokes``, snares off the backbeat and
    then kicks after the first step, to make that many notes."""
    if strokes is not None:
        extra = strokes - len(kick) - len(snare) - len(side) - len(hats) - len(toms)
        snare = (*snare, *OFF[:extra])
        kick = (*kick, *range(1, 16)[:max(extra - len(OFF), 0)])
    got = drum_bars(key, [(kick, snare, side)], steps, tempo=tempo, hats=hats, toms=toms, map_name=map_name)[0]
    assert strokes is None or len(got.notes) == strokes
    return got


def plus(bar, term, *steps):
    """``bar`` with a note of ``term`` on each of ``steps``; its onsets are left as they are."""
    note = drum_map(bar.map).find(term)
    return replace(bar, notes=(*bar.notes, *(Note(s * SIXTEENTH, 60, 10, note, 80) for s in steps)))


def pattern(key, *bars):
    return tuple(replace(b, key=key, id=key, index=i, count=len(bars)) for i, b in enumerate(bars))


def test_a_bar_at_the_stroke_limit_is_a_beat_and_one_stroke_more_is_not():
    # 4/4 at 120 bpm lasts 2 s: 26 strokes are 13.0 a second, 27 are 13.5
    assert is_beat(bar_of(strokes=26), FOUR, 120.0)
    assert not is_beat(bar_of(strokes=27), FOUR, 120.0)
    # at 215 bpm the bar lasts 240/215 s: 14 strokes pass, 15 do not
    assert is_beat(bar_of(strokes=14), FOUR, 215.0) and not is_beat(bar_of(strokes=15), FOUR, 215.0)
    # exactly on it: 24 strokes at 131 bpm are 13.1 a second
    assert is_beat(bar_of(strokes=24), FOUR, 131.0) and not is_beat(bar_of(strokes=25), FOUR, 131.0)


def test_timekeeping_is_held_to_its_own_limit_and_to_two_at_least():
    # 120 bpm: 10 hat strokes are 5.0 a second, 11 are 5.5; 215 bpm: 6 pass, 7 do not; 162 bpm: 8 are 5.4 exactly
    assert is_beat(bar_of(hats=tuple(range(10))), FOUR, 120.0)
    assert not is_beat(bar_of(hats=tuple(range(11))), FOUR, 120.0)
    assert is_beat(bar_of(hats=tuple(range(6))), FOUR, 215.0) and not is_beat(bar_of(hats=tuple(range(7))), FOUR, 215.0)
    assert is_beat(bar_of(hats=tuple(range(8))), FOUR, 162.0) and not is_beat(bar_of(hats=tuple(range(9))), FOUR, 162.0)
    assert not is_beat(bar_of(hats=(0,)), FOUR, 120.0) and is_beat(bar_of(hats=(0, 8)), FOUR, 120.0)


@pytest.mark.parametrize("term", ["hihat open", "ride", "cymbal"])
def test_the_open_hat_the_ride_and_the_cymbals_are_timekeeping(term):
    assert is_beat(plus(bar_of(hats=()), term, 0, 8), FOUR, 120.0)
    assert not is_beat(plus(bar_of(hats=()), term, *range(11)), FOUR, 120.0)


@pytest.mark.parametrize("map_name", NAMES)
def test_timekeeping_is_the_hats_rides_and_cymbals_with_the_hats_pedal_only_when_asked(map_name):
    m = drum_map(map_name)
    words = {n: (m.term(n) or "").split() for n in m.notes}
    pedal = {n for n, w in words.items() if w[:2] == ["hihat", "pedal"]}
    keeping = {n for n, w in words.items() if w[:1] in (["hihat"], ["ride"], ["cymbal"])} - pedal
    assert pedal and timekeeping(map_name) == keeping and timekeeping(map_name, pedal=True) == keeping | pedal


def test_the_hats_pedal_is_a_stroke_and_not_timekeeping():
    assert not is_beat(plus(bar_of(hats=(0,)), "hihat pedal", 4, 8, 12), FOUR, 120.0)
    assert is_beat(plus(bar_of(hats=tuple(range(10))), "hihat pedal", 2, 6), FOUR, 120.0)
    assert not is_beat(plus(bar_of(strokes=26), "hihat pedal", 2), FOUR, 120.0)


def test_a_beat_has_a_kick_and_one_played_onto_its_line_by_the_bar_before_counts():
    bare = bar_of(kick=())
    assert not is_beat(bare, FOUR, 120.0)
    assert is_beat(bare, FOUR, 120.0, onto=1)
    assert not is_beat(bare, FOUR, 120.0, onto=2)
    assert not is_beat(bar_of(kick=(16,)), FOUR, 120.0)       # played onto the next bar's line, not its own


def test_a_beat_has_a_snare_or_sidestick_on_a_beat_after_the_first():
    for step in (4, 8, 12):
        assert is_beat(bar_of(snare=(step,)), FOUR, 120.0)
        assert is_beat(bar_of(snare=(), side=(step,)), FOUR, 120.0)
    for snare in ((0,), (2,), (16,), ()):
        assert not is_beat(bar_of(snare=snare), FOUR, 120.0), snare
    assert not is_beat(bar_of(snare=()), FOUR, 120.0, onto=2)


def test_a_bar_with_a_tom_is_not_a_beat():
    assert not is_beat(bar_of(toms=(6,)), FOUR, 120.0)
    assert not is_beat(bar_of(toms=(6,)), FOUR, None)


def test_in_6_8_the_backbeat_is_the_second_dotted_quarter_and_the_bar_lasts_three_quarters():
    six = (6, 8)
    assert bar_seconds(six, 120.0) == 1.5
    assert is_beat(bar_of(snare=(6,), hats=(0, 6), steps=12), six, 120.0)
    for step in (3, 4, 9):
        assert not is_beat(bar_of(snare=(step,), hats=(0, 6), steps=12), six, 120.0), step
    # 1.5 s at 120 bpm: 19 strokes are 12.7 a second, 20 are 13.3
    assert is_beat(bar_of(snare=(6, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11), kick=(0, 1, 2, 3, 5, 7), hats=(0, 6), steps=12),
                   six, 120.0)
    assert not is_beat(bar_of(snare=(6, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11), kick=(0, 1, 2, 3, 5, 7, 8), hats=(0, 6),
                              steps=12), six, 120.0)


TWO = (2, 4)


def test_in_2_4_a_snare_or_sidestick_on_any_eighth_after_the_first_is_the_backbeat():
    for step in (2, 4, 6):
        assert is_beat(bar_of(snare=(step,), hats=(0, 4), steps=8), TWO, 120.0), step
        assert is_beat(bar_of(snare=(), side=(step,), hats=(0, 4), steps=8), TWO, 120.0), step
    for snare in ((0,), (1,), (3,), (5,), (7,), (8,), ()):     # the downbeat, each sixteenth between, the next line
        assert not is_beat(bar_of(snare=snare, hats=(0, 4), steps=8), TWO, 120.0), snare
    assert not is_beat(bar_of(snare=(2,)), FOUR, 120.0) and not is_beat(bar_of(snare=(6,)), FOUR, 120.0)
    for sig, steps in (((3, 4), 12), ((6, 8), 12), ((2, 2), 16)):        # an eighth that is no beat there
        assert not is_beat(bar_of(snare=(2,), hats=(0, 6), steps=steps), sig, 120.0), sig
        assert is_beat(bar_of(snare=(steps // 2 if sig == (2, 2) else 6 if sig == (6, 8) else 4,), hats=(0, 6),
                              steps=steps), sig, 120.0), sig


def test_in_2_4_the_hats_pedal_is_timekeeping_toward_both_limits():
    """2/4 at 120 bpm lasts a second: 5 timekeeping strokes are 5.0 a second, 6 are 6.0."""
    for pedal in ("hihat pedal", "hihat pedal open"):
        kit = "addictive-drums-2"
        assert not is_beat(bar_of(hats=(0,), steps=8, map_name=kit), TWO, 120.0)
        assert is_beat(plus(bar_of(hats=(0,), steps=8, map_name=kit), pedal, 2), TWO, 120.0), pedal
        assert is_beat(plus(bar_of(hats=(), steps=8, map_name=kit), pedal, 2, 6), TWO, 120.0), pedal
        assert not is_beat(plus(bar_of(hats=(), steps=8, map_name=kit), pedal, 2), TWO, 120.0), pedal
        assert is_beat(bar_of(hats=(0, 1, 2, 3, 5), steps=8, map_name=kit), TWO, 120.0)
        assert not is_beat(plus(bar_of(hats=(0, 1, 2, 3, 5), steps=8, map_name=kit), pedal, 6), TWO, 120.0), pedal
        # 4/4 at 120 bpm lasts 2 s: the pedal is not the 2nd timekeeping stroke, nor the 11th, which would be 5.5 a second
        assert not is_beat(plus(bar_of(hats=(0,), map_name=kit), pedal, 4), FOUR, 120.0), pedal
        assert is_beat(plus(bar_of(hats=tuple(range(10)), map_name=kit), pedal, 11), FOUR, 120.0), pedal


def test_bar_seconds_is_quarter_notes_a_minute_in_every_meter():
    assert bar_seconds(FOUR, 120.0) == 2.0
    assert bar_seconds((3, 4), 60.0) == 3.0
    assert bar_seconds((12, 8), 90.0) == 4.0
    assert bar_seconds((2, 2), 120.0) == 2.0


def test_without_a_tempo_given_a_bar_is_read_at_its_own_and_with_neither_the_rate_rails_hold():
    assert not is_beat(bar_of(strokes=15, tempo=215.0), FOUR, None)
    assert is_beat(bar_of(strokes=14, tempo=215.0), FOUR, None)
    assert is_beat(bar_of(strokes=15, tempo=120.0), FOUR, None)
    assert is_beat(bar_of(strokes=31, hats=tuple(range(16)), tempo=None), FOUR, None)
    assert fits_tempo(bar_of(strokes=31, hats=tuple(range(16)), tempo=None), FOUR, None)


def test_with_a_tempo_given_a_bars_own_tag_is_not_read():
    assert not is_beat(bar_of(strokes=15, tempo=None), FOUR, 215.0)
    assert not is_beat(bar_of(strokes=15, tempo=60.0), FOUR, 215.0)
    assert is_beat(bar_of(strokes=26, tempo=240.0), FOUR, 120.0)
    assert not fits_tempo(bar_of(strokes=15, tempo=60.0), FOUR, 215.0)


def test_each_bar_is_asked_of_its_own_map():
    """Addictive Drums 2 plays a tom on 65, which General MIDI calls a timbale, and a hi-hat on 49, General MIDI's
    crash."""
    pool = Pool(FOUR, {"gm": (bar_of(key="gm"),),
                       "kit": (bar_of(key="kit", map_name="addictive-drums-2"),),
                       "kit tom": (bar_of(key="kit tom", toms=(6,), map_name="addictive-drums-2"),),
                       "gm tom": (bar_of(key="gm tom", toms=(6,)),)}, (), 0)
    assert set(beats(pool, 120.0).patterns) == {"gm", "kit"}


def test_a_pattern_with_one_bar_that_is_no_beat_is_left_out_whole():
    pool = Pool(FOUR, {"p": pattern("p", bar_of(), bar_of(toms=(6,)), bar_of()), "q": pattern("q", bar_of())}, (), 3)
    got = beats(pool, 120.0)
    assert set(got.patterns) == {"q"} and got.patterns["q"] == pool.patterns["q"]
    assert (got.sig, got.left_out) == (FOUR, 3)


def test_a_patterns_bar_is_a_beat_on_its_own_kick_not_one_the_bar_before_plays_onto_its_line():
    """A phrase enters a pattern at its first bar after nothing or after another pattern, and a fill can stand in for
    any bar: `p`'s first bar and `q`'s second have a kick only from the bar before them in their own pattern."""
    pool = Pool(FOUR, {"p": pattern("p", bar_of(kick=()), bar_of(kick=(0, 16))),
                       "q": pattern("q", bar_of(kick=(0, 16)), bar_of(kick=())),
                       "r": pattern("r", bar_of(kick=(16,))),
                       "s": pattern("s", bar_of(kick=(0, 16)), bar_of(kick=(8,)))}, (), 0)
    assert set(beats(pool, 120.0).patterns) == {"s"}


def test_fills_are_held_to_the_stroke_limit_alone():
    toms = bar_of(key="fill 0", kick=(), snare=(), hats=(), toms=(0, 4, 8))
    slow = bar_of(key="fill 1", strokes=27, tempo=60.0)
    fast = bar_of(key="fill 2", strokes=15, tempo=215.0)
    pool = Pool(FOUR, {"p": (bar_of(),)}, (toms, slow, fast), 0)
    assert beats(pool, 120.0).fills == (toms, fast)
    assert beats(pool, None).fills == (toms, slow)
    assert fits_tempo(toms, FOUR, 120.0) and not fits_tempo(slow, FOUR, 120.0)


def test_no_beat_leaves_an_empty_pool_and_raises_nothing():
    pool = Pool(FOUR, {"p": (bar_of(toms=(6,)),)}, (bar_of(strokes=27),), 1)
    got = beats(pool, 120.0)
    assert (got.patterns, got.fills, got.sig, got.left_out) == ({}, (), FOUR, 1)


def test_what_a_bar_is_heard_to_strike():
    bar = bar_of(kick=(0, 6, 16), snare=(4, 16), side=(12,))
    assert heard(bar, 16) == (1 << 0 | 1 << 6, 1 << 4 | 1 << 12)
    assert heard(bar, 16, onto=3) == (1 << 0 | 1 << 6, 1 << 0 | 1 << 4 | 1 << 12)
    assert heard(bar_of(kick=(), snare=()), 16, onto=1) == (1, 0)
    assert EARLY < SIXTEENTH // 2
