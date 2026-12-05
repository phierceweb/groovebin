"""The chords a bassline implies: held length decides the root, the note on a change counts three times, a bar
splits in half only when each half has a root of its own, and a third the bass holds names the quality."""

import pytest
from doc_sentences import holds, section

from groovebin.events import Note
from groovebin.harmony import Chord, Span, chart, chart_spans, chart_text, root_notes, roots
from groovebin.timing import MeterMap

PPQ, BAR = 960, 3840
FOUR = MeterMap(PPQ, ((0, 4, 4),))
A, C, CS, E, F, G = 45, 48, 49, 40, 41, 43


def held(*spans):
    return [Note(start, length, 1, pitch, 90) for start, length, pitch in spans]


def test_a_held_root_with_no_third_is_a_power_chord():
    assert roots(held((0, BAR, A)), FOUR, 1) == [Span(0, BAR, Chord(9, "5"))]


def test_a_bar_splits_when_each_half_has_its_own_root():
    assert roots(held((0, 1920, A), (1920, 1920, F)), FOUR, 1) == [Span(0, 1920, Chord(9, "5")),
                                                                  Span(1920, BAR, Chord(5, "5"))]


def test_a_passing_note_does_not_split_the_bar():
    line = held((0, 960, A), (960, 960, A), (1920, 960, A), (2880, 960, G))
    assert roots(line, FOUR, 1) == [Span(0, BAR, Chord(9, "5"))]


def test_a_third_the_bass_holds_names_the_quality():
    assert roots(held((0, 2880, A), (2880, 960, C)), FOUR, 1)[0].chord == Chord(9, "min")
    assert roots(held((0, 2880, A), (2880, 960, CS)), FOUR, 1)[0].chord == Chord(9, "maj")


def test_the_note_on_the_change_counts_three_times():
    line = held((0, 960, E), (1200, 2640, A))
    assert roots(line, FOUR, 1)[0].chord.root == 4


def test_equal_neighbours_merge_and_a_silent_bar_carries_the_chord():
    line = held((0, BAR, A), (2 * BAR, BAR, A), (3 * BAR, BAR, F))
    assert roots(line, FOUR, 4) == [Span(0, 3 * BAR, Chord(9, "5")), Span(3 * BAR, 4 * BAR, Chord(5, "5"))]


def test_a_leading_rest_takes_the_first_chord():
    assert roots(held((BAR, BAR, A)), FOUR, 2) == [Span(0, 2 * BAR, Chord(9, "5"))]


def test_no_notes_no_chords():
    assert roots([], FOUR, 2) == []


def test_the_chart_is_a_bar_at_a_time():
    spans = roots(held((0, BAR, A), (BAR, 1920, F), (BAR + 1920, 1920, G), (2 * BAR, BAR, F), (3 * BAR, BAR, G)),
                  FOUR, 4)
    assert chart_text(spans, FOUR, 4) == "| A5 | F5 G5 | F5 | G5 |"


def test_a_chart_laid_over_bars_loops_and_shares_each_bar():
    spans = chart_spans(chart("| Am | F G |"), FOUR, 3)
    assert spans == [Span(0, BAR, Chord(9, "min")), Span(BAR, BAR + 1920, Chord(5)), Span(BAR + 1920, 2 * BAR, Chord(7)),
                     Span(2 * BAR, 3 * BAR, Chord(9, "min"))]
    waltz = MeterMap(PPQ, ((0, 3, 4),))
    assert [s.end - s.start for s in chart_spans(chart("| C F G |"), waltz, 1)] == [960, 960, 960]


def test_root_notes_put_each_spans_lowest_note_in_the_octave():
    spans = [Span(0, 960, Chord(9, "min")), Span(960, 1920, Chord(0, "maj", 7))]
    assert [(n.tick, n.length, n.pitch, n.velocity, n.channel) for n in root_notes(spans)] == \
        [(0, 960, 45, 100, 1), (960, 960, 43, 100, 1)]
    assert root_notes(spans, octave=-1)[0].pitch == 9
    with pytest.raises(ValueError, match="octave 9 puts A at 129, outside 0-127"):
        root_notes(spans, octave=9)


@pytest.mark.parametrize(("text", "ppq", "refused"), [
    ("| C D E F |", 1, False),         # four chords in a four-tick bar: a tick each
    ("| C D E F G |", 1, True),        # five in four ticks
    ("| C - E F |", 1, False),
    ("| C - E F - |", 1, True),        # a rest counts as a cell
    ("| C D E F G |", 2, False),       # eight ticks
])
def test_a_bar_with_more_chords_and_rests_than_ticks_is_refused(text, ppq, refused):
    meters = MeterMap(ppq, ((0, 4, 4),))
    if refused:
        with pytest.raises(ValueError, match=r"^bar 1 of the chart holds \d chords( and \d rests)? in 4 ticks: each "
                                             r"needs a tick at least$"):
            chart_spans(chart(text, rests=True), meters, 1)
    else:
        assert all(s.end > s.start for s in chart_spans(chart(text, rests=True), meters, 1))


REFUSAL_COPIES = (
    ("docs/usage.md", "### groovebin transform\n", "Both charts are laid from bar 1 and repeat when shorter; a bar with "
                                                   "more chords than ticks is refused."),
    ("docs/usage.md", "### groovebin analyze\n", "A bar of the chart with more chords than ticks is refused."),
    ("docs/api.md", "## Harmony\n", "`chart_spans(chart, meters, bars)` lays a chart over bars as `Span`s, repeating a "
                                    "shorter chart, and refuses a bar with more chords and rests than ticks."),
)


def test_the_refusal_is_given_word_for_word_where_the_docs_describe_it():
    """The bass section's and the CHANGELOG's copies are pinned with the bass sentences."""
    assert all(holds(section(where, start), sentence) for where, start, sentence in REFUSAL_COPIES)
    assert holds(chart_spans.__doc__ or "", "A bar with more chords and rests than ticks is refused.")


@pytest.mark.parametrize(("text", "ppq", "changes", "bars", "message"), [
    ("| C D E F G |", 1, ((0, 4, 4),), 1, "bar 1 of the chart holds 5 chords in 4 ticks"),
    ("| C - E F - |", 1, ((0, 4, 4),), 1, "bar 1 of the chart holds 3 chords and 2 rests in 4 ticks"),
    ("| C | C D E F G |", 1, ((0, 4, 4),), 2, "bar 2 of the chart holds 5 chords in 4 ticks"),
    ("| C D E F G |", 2, ((0, 4, 4), (8, 2, 4)), 2, "bar 1 of the chart, laid at bar 2, holds 5 chords in 4 ticks"),
    ("| C | D E F G A |", 2, ((0, 4, 4), (32, 2, 4)), 6, "bar 2 of the chart, laid at bar 6, holds 5 chords in 4 ticks"),
    ("| C - |", 1, ((0, 1, 4),), 1, "bar 1 of the chart holds 1 chord and 1 rest in 1 tick"),
    ("| - - |", 1, ((0, 1, 4),), 1, "bar 1 of the chart holds 2 rests in 1 tick"),
])
def test_the_refusal_names_the_charts_bar_where_it_is_laid_and_what_the_bar_holds(text, ppq, changes, bars, message):
    """The chart's bar and the bar it is laid at differ where the chart repeats; counts, bars and ticks differ."""
    with pytest.raises(ValueError) as refused:
        chart_spans(chart(text, rests=True), MeterMap(ppq, changes), bars)
    assert str(refused.value) == f"{message}: each needs a tick at least"
