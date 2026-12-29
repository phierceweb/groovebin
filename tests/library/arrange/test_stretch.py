"""Where a bar's fill starts, and when a bar is one."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR, FOUR, MAP, NOTE, OWN_FILL, bar

from groovebin.events import Note
from groovebin.library.arrange._kit import kit
from groovebin.library.arrange._stretch import fill_start, is_fill, near

KIT = kit(MAP)


def start(lanes, *more, ticks=BAR, beat=960):
    return fill_start([*bar(lanes), *more], KIT, ticks, beat)


def at(tick, name="closed"):
    return Note(tick, 60, 10, NOTE[name], 90)


@pytest.mark.parametrize("name", ["closed", "a", "bell", "ride", "ride2", "crash", "china"])
def test_a_fill_starts_on_the_beat_after_the_last_hat_ride_or_cymbal(name):
    assert start({name: "x...x..........."}) == 1920 and start({name: "......x........."}) == 1920
    assert start({name: "x..............."}) == 960 and start(FOUR | {name: "x...x...x...x.x."}) == BAR


def test_a_bar_with_none_is_a_fill_from_its_line_and_the_pedal_is_not_one():
    assert start({"snare": "x..............."}) == 0 and start({"pedal": "x...x...x...x..."}) == 0


@pytest.mark.parametrize(("tick", "begins"), [(960, 1920), (841, 1920), (840, 1920), (839, 960), (-120, 960), (-121, 0), (BAR - 120, BAR)])
def test_a_stroke_up_to_a_32nd_ahead_of_a_beat_counts_on_it(tick, begins):
    assert start({}, at(tick)) == begins


RIDE_BELL, SECOND_BELL = 61, 85


def with_bell(bells, *hats, pitch=RIDE_BELL, **how):
    """The start of a bar's fill with a ride's bell on each of ``bells`` and hats at ``hats``."""
    return start({}, *(Note(t, 60, 10, pitch, 118) for t in bells), *(at(t) for t in hats), **how)


@pytest.mark.parametrize("pitch", [RIDE_BELL, SECOND_BELL])
def test_a_last_stroke_on_a_rides_bell_with_the_beat_before_it_free_is_in_the_fill(pitch):
    def of(*args):
        return with_bell(*args, pitch=pitch)
    assert of([1920], 0) == 960 and of([1920], 0, 480) == 960 and of([1920], 0, 839) == 960 and of([1920], 0, 840) == 2880        # 840 counts on beat 2
    assert of([2400], 960) == 3840 - 960 and of([2400], 839) == 960 and of([1800], 0) == 960 and of([1799], 0) == 1920
    assert of([1920], 1920) == 2880 and of([1920], 1900) == 2880                             # another in its own beat


def test_a_rides_bell_with_nothing_before_it_is_in_a_fill_of_the_whole_bar_but_on_the_first_beat():
    assert with_bell([960]) == 0 and with_bell([840]) == 0 and with_bell([839]) == 960 and with_bell([0]) == 960
    assert with_bell([1440], ticks=2880, beat=1440) == 0 and with_bell([1319], ticks=2880, beat=1440) == 1440


def test_only_the_last_bell_is_in_the_fill_and_no_other_stroke_after_a_free_beat_is():
    assert with_bell([960, 2880]) == 1920 and with_bell([0, 960, 1920]) == 2880
    assert start({}, at(0), at(1920, "ride")) == start({}, at(0), at(1920, "bell")) == start({}, at(0), at(1920, "crash")) == 2880


def test_a_beat_in_six_eight_is_a_dotted_quarter():
    assert start({}, at(0), ticks=2880, beat=1440) == 1440


def test_a_fill_is_a_beat_or_more_of_three_snares_or_toms():
    def fills(lanes, *more):
        return is_fill([*bar(lanes), *more], KIT, BAR, 960)
    hats = {"closed": "x...x...x......."}
    assert fills(hats | {"tom1": "............xxx."}) and fills(hats | {"snare": "............x...", "tom4": ".............xx."})
    assert not fills(hats | {"tom1": "............xx.."}) and not fills(hats | {"kick": "............xxxx"})
    assert not fills({"closed": "x...x...x...x...", "tom1": "............xxx."})     # its hat plays to the end
    assert not fills({"closed": "x...x...x......x", "tom1": "............xxx."})
    assert fills(OWN_FILL) and not fills(FOUR) and not fills({}) and fills({"tom1": "x...x...x......."})
    ahead = [at(2880 - 120, "tom1"), at(3000, "tom1"), at(3240, "tom1")]              # one leads into the fill's beat
    assert fills(hats, *ahead) and not fills(hats, at(2880 - 121, "tom1"), *ahead[1:])


def test_near_is_within_and_including():
    assert near([100, 500], 380, 120) and near([100, 500], 220, 120) and near([5], 5, 0)
    assert not near([100, 500], 379, 120) and not near([100, 500], 221, 120) and not near([], 0, 120)
