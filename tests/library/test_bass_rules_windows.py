"""A bassline by rules: the 32nd, the eighth and their sums at PPQs 8 does not divide, where each, rounded down, falls
between two ticks. Each window is checked at its edge and one tick past it."""

import pytest

from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_rules import bass_line
from groovebin.timing import MeterMap

PPQS = [96, 98, 99, 100, 101, 103, 960]


def laid(text, ppq, bars=1):
    return chart_spans(chart(text, rests=True), MeterMap(ppq, ((0, 4, 4),)), bars)


@pytest.mark.parametrize("ppq", PPQS)
def test_kicks_a_32nd_apart_share_a_note_and_a_tick_further_do_not(ppq):
    for gap, notes in ((ppq // 8, 1), (ppq // 8 + 1, 2)):
        line = bass_line([(0, 100), (ppq, 100), (ppq + gap, 100)], [], laid("| C |", ppq), ppq, seed=1, approach=0)
        assert len([n for n in line.notes if n.tick >= ppq]) == notes, (ppq, gap)


@pytest.mark.parametrize("ppq", PPQS)
def test_a_kick_a_32nd_before_a_change_plays_on_it_and_a_tick_further_keeps_its_own_note(ppq):
    change = laid("| C | G |", ppq, 2)[1].start
    for gap, own in ((ppq // 8, False), (ppq // 8 + 1, True)):
        line = bass_line([(0, 100), (change - gap, 90)], [], laid("| C | G |", ppq, 2), ppq, seed=1, approach=0)
        ticks = {n.tick for n in line.notes}
        assert (change - gap in ticks) == own and change in ticks, (ppq, gap)


@pytest.mark.parametrize("ppq", PPQS)
def test_a_kick_a_32nd_before_chords_come_back_after_a_rest_plays_on_them_and_a_tick_further_is_dropped(ppq):
    """``| - C |``: the rest is the first half bar. The C's later kick gives it a note either way."""
    back = laid("| - C |", ppq)[0].start
    for gap, on_return in ((ppq // 8, True), (ppq // 8 + 1, False)):
        line = bass_line([(back - gap, 100), (back + ppq, 100)], [], laid("| - C |", ppq), ppq, seed=1, approach=0)
        ticks = {n.tick for n in line.notes}
        assert (back in ticks) == on_return and back - gap not in ticks, (ppq, gap)


@pytest.mark.parametrize("ppq", PPQS)
def test_a_push_reaches_an_eighth_and_a_32nd_before_a_change_and_no_further(ppq):
    """The window is an eighth and a 32nd, each rounded down: at most a tick under five 32nds of a quarter note rounded
    down, and a tick under at PPQs 101 and 103 of those tested."""
    change = laid("| C | G |", ppq, 2)[1].start
    reach = ppq // 2 + ppq // 8
    assert 5 * ppq // 8 - reach == (1 if ppq in (101, 103) else 0)
    for d, pushed in ((reach, True), (reach + 1, False)):
        line = bass_line([(0, 100), (change - d, 100)], [], laid("| C | G |", ppq, 2), ppq, seed=1, root_only=True,
                         push=True)
        (note,) = [n for n in line.notes if n.tick == change - d]
        assert (note.pitch % 12 == 7) == pushed, (ppq, d)


@pytest.mark.parametrize("ppq", PPQS)
def test_a_snare_a_32nd_from_a_note_gets_no_keyswitch_and_a_tick_further_gets_one(ppq):
    for gap, keyswitch in ((ppq // 8, False), (ppq // 8 + 1, True)):
        line = bass_line([(0, 100), (ppq, 100)], [ppq + gap], laid("| C |", ppq), ppq, seed=1, approach=0, mute=15)
        assert any(n.pitch == 15 and n.tick == ppq + gap for n in line.notes) == keyswitch, (ppq, gap)
