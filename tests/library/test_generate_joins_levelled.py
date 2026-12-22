"""`levelled` called on bars the test builds: what a bar's level is read from, and the range a velocity is scaled into."""

from groovebin.events import Note
from groovebin.library.generate_joins import levelled

KICK, SNARE, HAT = 36, 38, 42      # in gm


def bar(*strokes):
    return [Note(240 * k, 60, 10, pitch, velocity) for k, (pitch, velocity) in enumerate(strokes)]


def velocities(bars):
    return [[n.velocity for n in b] for b in bars]


def test_a_bars_level_is_the_median_of_its_kicks_and_snares_together():
    """The first bar's kicks and snares together have a median of 80, its kicks alone 100 and its snares alone 60."""
    first = bar((KICK, 100), (KICK, 100), (SNARE, 40), (SNARE, 60), (SNARE, 80), (HAT, 50))
    got, target = levelled([first, bar((KICK, 40), (HAT, 30))], ["gm", "gm"])
    assert target == 80 and velocities(got) == [[100, 100, 40, 60, 80, 50], [80, 60]]


def test_a_levelled_velocity_is_held_between_1_and_127():
    """Scaled by a tenth, a velocity of 4 rounds to 0; scaled by ten, one of 20 is 200."""
    got, target = levelled([bar((KICK, 10), (SNARE, 10)), bar((KICK, 100), (HAT, 4)), bar((KICK, 1), (HAT, 20))],
                           ["gm"] * 3)
    assert target == 10 and velocities(got) == [[10, 10], [10, 1], [10, 127]]
