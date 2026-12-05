"""`velocity_band`: a LO..HI velocity pair, read once, checked and given back."""

import pytest

from groovebin.transforms import velocity_band


def test_a_velocity_band_is_given_back_as_a_pair_in_the_order_given():
    assert velocity_band([40, 120]) == (40, 120)
    assert velocity_band((120.0, 40.0)) == (120.0, 40.0)
    assert velocity_band([120.75, 40.25]) == (120.75, 40.25)


def test_a_velocity_band_gives_back_the_values_it_checked():
    """Tuples that answer differently by index, on a second reading, or to `len`: the band is one reading of the
    value, which the checks see, a refusal names and the call gives back. The second reading holds a value out of
    range and one that is not a number, so a re-read in either check is refused."""
    class Reindexed(tuple):
        def __getitem__(self, i):
            return 500

    class Changing(tuple):
        reads = 0

        def __iter__(self):
            type(self).reads += 1
            return iter((500, "x")) if type(self).reads > 1 else super().__iter__()

    class Short(tuple):
        def __len__(self):
            return 2

    assert velocity_band(Reindexed((40, 120))) == (40, 120)
    assert velocity_band(Changing((40, 120))) == (40, 120)
    with pytest.raises(ValueError, match=r"of 0\.\.120 is not inside"):
        velocity_band(Reindexed((0, 120)))
    with pytest.raises(ValueError, match="LO..HI pair"):
        velocity_band(Short((40, 120, 9)))
