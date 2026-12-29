"""library.bass_toms.tom_fills: which bars of a drum part end in toms, and where."""

from arrange_fixture import BAR
from tom_fixture import AD, BEAT, FOUR, HALF, WHOLE, at, drums, tempo

from groovebin.library.bass_toms import tom_fills
from groovebin.timing import MeterMap


def fills(notes, bpm=120, meters=FOUR):
    return [(f.bar, f.start, f.first, f.end, f.large) for f in tom_fills(notes, drum_map=AD, meters=meters, tempos=tempo(bpm))]


def test_a_fill_is_two_toms_after_the_last_hat_ride_or_cymbal():
    assert fills(drums(BEAT, HALF, BEAT)) == [(2, BAR + 1920, BAR + 1920, 2 * BAR, False)]
    assert fills(drums(WHOLE, BEAT)) == [(1, 0, 0, BAR, True)]
    assert fills(drums(BEAT | {"tom1": "x.x.x.x.x.x.x.x."})) == []                      # its hat plays on
    assert fills(drums({"closed": "x...............", "tom1": "x.x.x..........."})) == []      # one tom from beat 2
    assert fills(drums({"closed": "x...............", "tom1": "x.x...x...x....."})) == [(1, 960, 1440, BAR, False)]
    assert fills(drums({"ride": "x...x...", "pedal": "............x...", "tom1": "............x.x."})) == [(1, 1920, 2880, BAR, False)]


def test_a_flam_is_one_tom():
    def of(gap, bpm):
        return len(fills([at(0, "closed"), at(1920, "tom1", 60), at(1920 + gap, "tom1")], bpm))
    assert of(57, 120) == 0 and of(58, 120) == 1 and of(59, 125) == 0 and of(60, 125) == 1


def test_a_bar_with_a_fill_after_it_is_not_one_so_a_beat_on_the_toms_is_one_fill():
    assert [f[0] for f in fills(drums(WHOLE, WHOLE, WHOLE, BEAT, HALF, BEAT, WHOLE, HALF))] == [3, 5, 8]


def test_a_stroke_up_to_a_32nd_ahead_of_a_beat_or_a_bar_counts_on_it():
    toms = [at(1920 - 120, "tom1"), at(2400, "tom2")]
    assert fills([at(960, "closed"), *toms]) == [(1, 1920, 1800, BAR, False)]
    assert fills([at(960, "closed"), at(1799, "tom1"), toms[1]]) == []
    assert fills([at(960, "closed"), at(2400, "tom1"), at(BAR - 121, "tom1")]) == [(1, 1920, 2400, BAR, False)]
    assert fills([at(960, "closed"), at(2400, "tom1"), at(BAR - 120, "tom1")]) == []
    assert fills([at(840, "closed"), at(960, "tom1"), at(1920, "tom1"), at(2400, "tom1")]) == [(1, 1920, 1920, BAR, False)]


def test_the_beat_and_the_bar_are_the_meters():
    six = MeterMap(960, ((0, 6, 8), (2880, 3, 4)))
    notes = [at(0, "closed"), at(960, "tom1"), at(1440, "tom1"), at(1920, "tom1"), at(2880, "closed"), at(2880 + 960, "tom1"), at(2880 + 1920, "tom1")]
    assert fills(notes[:4], meters=six) == [(1, 1440, 1440, 2880, False)]
    assert fills(notes[4:], meters=six) == [(2, 3840, 3840, 5760, False)]
