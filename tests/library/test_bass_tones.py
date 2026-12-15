"""Which pitch a bass note takes: a chord tone by the measured degree rates, an approach note's pitch, the nearest
octave."""

import random
from collections import Counter

import pytest

from groovebin.harmony import parse_chord
from groovebin.library.bass_tones import DEGREES, approach, degree, nearest

REGISTER = (28, 50)


def test_a_degree_the_chord_lacks_plays_its_root():
    e5 = parse_chord("E5")
    assert {degree(e5, random.Random(k)) for k in range(300)} == {e5.root, e5.fifth}


def test_each_degree_is_drawn_at_its_measured_share():
    am7, rng, draws = parse_chord("Am7"), random.Random(1), 20000
    counts, total = Counter(degree(am7, rng) for _ in range(draws)), sum(DEGREES.values())
    shares = {kind: counts[getattr(am7, kind)] / draws for kind in DEGREES}
    assert all(abs(shares[kind] - DEGREES[kind] / total) < 0.015 for kind in DEGREES), shares


@pytest.mark.parametrize(("target", "step", "previous", "want"), [
    (40, -1, 45, 39), (40, 2, 30, 42),
    (40, 7, 38, 35),       # a fourth below, nearer the note before
    (40, 7, 46, 47),       # a fifth above, nearer
    (40, 7, 41, 35),       # both sides 6 away: the lower
    (30, 7, 31, 37),       # both 6 away, the lower outside the register: the one inside
    (49, 2, 45, None),     # outside the register
    (31, 7, 26, None),     # the nearer side is outside: no approach, not the farther side
])
def test_an_approach_sits_at_its_step_on_the_side_nearer_the_note_before_and_none_outside_the_register(
        target, step, previous, want):
    assert approach(target, step, previous, REGISTER) == want


@pytest.mark.parametrize(("pc", "previous", "want"), [
    (9, None, 33),         # a third of the way up the register is 35
    (5, None, 29),         # 29 and 41 both 6 away from 35: the lower; halfway up, 39, would take 41
    (9, 44, 45),
    (4, 34, 28),           # 28 and 40 both 6 away: the lower
])
def test_a_pitch_class_takes_the_octave_nearest_the_note_before(pc, previous, want):
    assert nearest(pc, previous, REGISTER) == want


@pytest.mark.parametrize(("register", "said"), [
    ((40, 50), "a register of 40-50: a register holds 12 notes or more"),
    ((40, 40), "a register of 40-40: a register holds 12 notes or more"),
    ((50, 40), "a register of 50-40 is upside down: its low note is above its high note"),
])
def test_nearest_refuses_a_register_of_fewer_than_12_notes_or_upside_down(register, said):
    with pytest.raises(ValueError) as caught:
        nearest(0, None, register)
    assert str(caught.value) == said


def test_nearest_finds_every_pitch_class_in_a_register_of_an_octave():
    assert [nearest(pc, None, (40, 51)) for pc in range(12)] == [48, 49, 50, 51, 40, 41, 42, 43, 44, 45, 46, 47]
