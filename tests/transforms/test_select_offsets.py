"""Positions that do not count from tick 0: a crescendo ramped between the first and last selected notes, and whole
bars and a quantize grid counted from the bar lines of a part that starts later in the song (``start``, as a caller
holding a region passes it)."""

from groovebin.events import Note
from groovebin.song import Part
from groovebin.timing import MeterMap
from groovebin.transforms import Range, apply, position_ticks

BAR = 3840
FOUR_FOUR = MeterMap(960, ())


def part(*ticks):
    return Part(960, [Note(t, 240, 1, 60, 80) for t in ticks])


def test_a_crescendo_ramps_between_the_first_and_last_selected_notes_wherever_they_sit():
    """The first part's middle note is a quarter of the way along, and no note starts at a velocity the ramp writes.
    The second part's selection leaves out a note before and a note after it: the part's span is not the ramp's."""
    ramped = apply(part(960, 1440, 2880), None, field="velocity", op="crescendo", value=(30, 110))
    assert [n.velocity for n in ramped.notes] == [30, 50, 110]
    inner = apply(part(960, 1920, 2880, 3840), frozenset({1, 2}), field="velocity", op="crescendo", value=(30, 110))
    assert [n.velocity for n in inner.notes] == [80, 30, 110, 80]


def test_whole_bars_count_from_the_start_of_a_part_that_starts_a_bar_in():
    assert position_ticks(Range(9, 12), FOUR_FOUR, start=BAR) == Range(7 * BAR, 11 * BAR, False, True)
    assert position_ticks(Range(9, None, lo_open=True), FOUR_FOUR, start=BAR) == Range(8 * BAR, None, False, False)


def test_a_position_quantize_snaps_to_the_bar_lines_of_a_part_that_starts_off_one():
    """The part starts on bar 1's fourth beat, so its tick 1500 is the song's 4380, nearest bar 2's line on a
    half-note grid: the part's tick 960."""
    quantized = apply(part(1500), None, field="tick", op="quantize", value=1920, meters=FOUR_FOUR, start=2880)
    assert [n.tick for n in quantized.notes] == [960]
