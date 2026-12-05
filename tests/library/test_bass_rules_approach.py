"""A bassline by rules: approach notes into changes, their intervals and sides, the register's edges, and where
none is written."""

from collections import Counter

import pytest
from bass_fixture import BAR, PPQ, kicks, rested, spans

from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_rules import APPROACH_RATE, APPROACHES, bass_line
from groovebin.timing import MeterMap


def test_approach_notes_lead_into_a_change():
    line = bass_line(kicks(0, BAR), [], spans("| Am | F |"), PPQ, seed=3, approach=1)
    before = [n for n in line.notes if BAR - 2 * 240 <= n.tick < BAR]
    assert len(before) == 1 and line.approaches == 1
    assert (before[0].pitch - 5) % 12 in {step % 12 for step in APPROACHES}
    assert bass_line(kicks(0, BAR), [], spans("| Am | F |"), PPQ, seed=3, approach=0).approaches == 0


def test_no_approach_where_the_line_is_already_playing():
    line = bass_line(kicks(0, BAR - 240, BAR), [], spans("| Am | F |"), PPQ, seed=3, approach=1)
    assert line.approaches == 0


def test_an_approach_note_follows_the_note_before_it():
    line = bass_line([(0, 120), (1920, 50)], [], spans("| Am | F |"), PPQ, seed=3, approach=1)
    (lead,) = [n for n in line.notes if BAR - 480 <= n.tick < BAR]
    assert lead.velocity == round(50 * 0.8)


def test_an_approach_note_is_a_step_either_side_of_the_new_bass_note_or_its_fifth_at_the_measured_rates():
    """One change, B5 to G5 over D, over 300 seeds: each written interval from the new bass note is counted, so a step
    on the wrong side or an octave away, a fifth of the old bass note or a moved rate shows. Neither chord holds a note
    an approach lands on, the new chord's root is not its bass note, and the line sits below D2, so the fifth goes a
    fourth below."""
    steps: Counter[int] = Counter()
    for seed in range(300):
        line = bass_line(kicks(0, 960, BAR, BAR + 960), [], spans("| B5 | G5/D |"), PPQ, seed=seed, approach=1)
        (lead,) = [n for n in line.notes if BAR - 480 <= n.tick < BAR]
        (target,) = [n for n in line.notes if n.tick == BAR]
        steps[lead.pitch - target.pitch] += 1
    assert steps == {-1: 63, 1: 58, -2: 31, 2: 59, -5: 89}


def test_a_fifth_approach_takes_the_side_of_the_new_bass_note_nearer_the_note_before_it():
    """E5 to D5 with a chord tone between: E2 there puts the fifth above D2, B1 puts it a fourth below, so the note
    before decides the side, not the old bass note."""
    sides: Counter[tuple[int, int]] = Counter()
    for seed in range(300):
        line = bass_line(kicks(0, 960, BAR, BAR + 960), [], spans("| E5 | D5 |"), PPQ, seed=seed, approach=1)
        (before,) = [n for n in line.notes if n.tick == 960]
        (lead,) = [n for n in line.notes if BAR - 480 <= n.tick < BAR]
        (target,) = [n for n in line.notes if n.tick == BAR]
        if (lead.pitch - target.pitch) % 12 == 7:
            sides[before.pitch, lead.pitch - target.pitch] += 1
    assert set(sides) == {(40, 7), (35, -5)}


def test_a_fifth_whose_nearer_side_is_outside_the_register_is_left_out_not_written_on_the_other():
    """D3 before Ab2: the fifth's nearer side, Eb3, is the top of 28-51 and one past the top of 28-50, where the
    approach is left out rather than written as Eb2, eleven below the note before."""
    args = (kicks(0, 960, 1920, 2880, BAR), [], spans("| D | Ab |"), PPQ)
    edge, past = (bass_line(*args, seed=350, approach=1, register=r) for r in ((28, 51), (28, 50)))
    assert [(n.tick, n.pitch) for n in edge.notes][3:] == [(2880, 50), (3360, 51), (BAR, 44)]
    assert [(n.tick, n.pitch) for n in past.notes][3:] == [(2880, 50), (BAR, 44)] and past.approaches == 0


def test_on_a_tie_the_fifth_takes_the_lower_side_inside_the_register():
    """F1 before E1: B0 and B1 are both six semitones from F1. 21-50 holds both and takes the lower; 28-50 holds only
    B1, which is written rather than dropped."""
    args = (kicks(0), [], spans("| F | E |"), PPQ)
    both, upper = (bass_line(*args, seed=1, approach=1, register=r) for r in ((21, 50), (28, 50)))
    assert [(n.tick, n.pitch) for n in both.notes] == [(0, 29), (3600, 23), (BAR, 28)]
    assert [(n.tick, n.pitch) for n in upper.notes] == [(0, 29), (3600, 35), (BAR, 28)]


def test_an_approach_that_would_leave_the_register_is_left_out():
    """F#5 to E5 puts E1 on the floor of 28-50: a step below it would be under the floor, so that draw writes no
    approach, where 21-50 writes it. Every other draw is written the same in both."""
    kept = left = 0
    for seed in range(300):
        args = (kicks(0, BAR, BAR + 960), [], spans("| F#5 | E5 |"), PPQ)
        wide, floor = (bass_line(*args, seed=seed, approach=1, register=r) for r in ((21, 50), (28, 50)))
        (lead,) = [n for n in wide.notes if BAR - 480 <= n.tick < BAR]
        assert [n.pitch for n in wide.notes if n.tick == BAR] == [n.pitch for n in floor.notes if n.tick == BAR] == [28]
        if lead.pitch < 28:
            left += 1
            assert floor.approaches == 0 and not [n for n in floor.notes if BAR - 480 <= n.tick < BAR], seed
        else:
            kept += 1
            assert floor.approaches == 1 and lead in floor.notes, seed
    assert kept and left


def test_approach_notes_are_refused_with_a_push_or_a_rest_and_left_out_by_default():
    with pytest.raises(ValueError, match="approach notes are not written"):
        bass_line(kicks(0, BAR), [], spans("| Am | F |"), PPQ, seed=3, approach=0.5, push=True)
    with pytest.raises(ValueError, match="approach notes are not written"):
        bass_line(kicks(0, BAR), [], rested("| Am - | F |"), PPQ, seed=3, approach=1)
    for seed in range(12):
        assert bass_line(kicks(0, BAR), [], spans("| Am | F |"), PPQ, seed=seed, push=True).approaches == 0
        assert bass_line(kicks(0, BAR), [], rested("| Am - | F |"), PPQ, seed=seed).approaches == 0


def test_without_a_push_or_a_rest_the_default_rate_is_the_measured_one():
    args = (kicks(0, BAR, 2 * BAR, 3 * BAR), [], spans("| Am | F | C | G |", 4), PPQ)
    assert any(bass_line(*args, seed=seed).approaches for seed in range(12))
    assert all(bass_line(*args, seed=seed).notes == bass_line(*args, seed=seed, approach=APPROACH_RATE).notes
               for seed in range(12))


def test_roots_only_writes_no_approach_notes():
    with pytest.raises(ValueError, match="approach notes are not written"):
        bass_line(kicks(0), [], spans("| A5 | C |"), PPQ, seed=1, approach=0.5, root_only=True)
    for seed in range(40):
        line = bass_line(kicks(0), [], spans("| A5 | C |"), PPQ, seed=seed, root_only=True)
        assert line.approaches == 0 and [n.pitch % 12 for n in line.notes] == [9, 0]


@pytest.mark.parametrize(("kick", "approach"), [(3350, False), (3240, False), (3239, True)])
def test_an_approach_within_a_32nd_after_the_start_of_the_note_before_it_is_left_out(kick, approach):
    """C to G, seed 0: the approach is drawn two sixteenths before the change, at 3360. A kick's note 10 or 120 ticks
    before that is held until the change instead; 121 ticks before, the approach is written."""
    line = bass_line(kicks(0, kick), [], spans("| C | G |"), PPQ, seed=0)
    after = [(n.tick, n.length) for n in line.notes if n.tick >= kick]
    assert after == ([(kick, 3360 - kick), (3360, 480), (BAR, 1920)] if approach else [(kick, BAR - kick), (BAR, 1920)])


@pytest.mark.parametrize("ppq", [96, 98, 99, 100, 103, 960])
def test_a_sixteenth_is_a_quarter_of_the_ppq_rounded_down(ppq):
    """A kick starting two sixteenths (``ppq // 4`` ticks each) before the change keeps the approach out, and one tick
    further lets it in; where 4 does not divide the PPQ, that is a tick or two less than half a quarter note. With no
    kick near the change, the approaches over 20 seeds sit exactly one and two sixteenths before it."""
    sixteenth, spans_ = ppq // 4, chart_spans(chart("| C | G |"), MeterMap(ppq, ((0, 4, 4),)), 2)
    change = spans_[1].start
    for before, written in ((2 * sixteenth, False), (2 * sixteenth + 1, True)):
        leads = [n for seed in range(20)
                 for n in bass_line([(0, 100), (change - before, 100)], [], spans_, ppq, seed=seed, approach=1).notes
                 if change - 2 * sixteenth <= n.tick < change and n.tick != change - before]
        assert bool(leads) == written and all(change - n.tick in (sixteenth, 2 * sixteenth) for n in leads), ppq
    places = {change - n.tick for seed in range(20)
              for n in bass_line([(0, 100)], [], spans_, ppq, seed=seed, approach=1).notes if 0 < n.tick < change}
    assert places == {sixteenth, 2 * sixteenth}, ppq


@pytest.mark.parametrize("ppq", [96, 98, 99, 100, 103, 960])
def test_the_far_place_is_left_out_a_32nd_or_less_after_the_note_before_it_at_six_ppqs(ppq):
    """The far place is two sixteenths before the change. A kick a 32nd (``ppq // 8`` ticks, rounded down) before it
    keeps it empty over 30 seeds; one tick earlier, some seed writes an approach there. Where 8 does not divide the
    PPQ, a 32nd rounded up would keep that one out too."""
    spans_ = chart_spans(chart("| C | G |"), MeterMap(ppq, ((0, 4, 4),)), 2)
    far = spans_[1].start - 2 * (ppq // 4)
    for gap, written in ((ppq // 8, False), (ppq // 8 + 1, True)):
        there = [n for seed in range(30)
                 for n in bass_line([(0, 100), (far - gap, 100)], [], spans_, ppq, seed=seed, approach=1).notes
                 if n.tick == far]
        assert bool(there) == written, (ppq, gap)


def test_a_snare_note_is_the_note_before_an_approach_too():
    """With the snares played, a snare at 3350 is the note before the approach's place at 3360: the approach is left
    out and the snare's note held until the change."""
    line = bass_line(kicks(0), [3350], spans("| C | G |"), PPQ, seed=0, snare_hits=[(3350, 90)])
    assert [(n.tick, n.length) for n in line.notes] == [(0, 1920), (3350, 490), (BAR, 1920)]
