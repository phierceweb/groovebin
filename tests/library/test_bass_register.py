"""The register a bassline is written in under a bass map: the default moved over the map's keyswitches, one end given
alone, and a register that reaches the keyswitches refused, by rules, in the runs on tom fills and from a library."""

from dataclasses import replace

import pytest
from arrange_fixture import BAR
from tom_fixture import AD, BEAT, FOUR, HALF, WHOLE, drums, tempo

from groovebin.events import Note
from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_drums import bass_by_rules, bass_register, refuse_keyswitch_register
from groovebin.library.bass_toms import follow_toms
from groovebin.maps import note_map

EZBASS = note_map("ezbass")


def kicks_on(bars, ticks=(0, 1920)):
    return [Note(b * BAR + t, 120, 10, 36, 100) for b in range(bars) for t in ticks]


def by_rules(notes, given, **options):
    return bass_by_rules(notes, drum_map="gm", meters=FOUR, chart=chart(given), seed=4, **options)


def refusal(call):
    with pytest.raises(ValueError) as caught:
        call()
    return str(caught.value)


def test_a_register_reaching_the_bass_maps_keyswitches_is_refused():
    said = "a register from note 32 reaches ezbass's keyswitches (15-32): start it above them"
    assert refusal(lambda: refuse_keyswitch_register((32, 52), EZBASS)) == said
    refuse_keyswitch_register((33, 52), EZBASS)
    refuse_keyswitch_register((0, 40), note_map("gm"))
    assert refusal(lambda: by_rules(kicks_on(1), "| Am |", register=(32, 52), bass_map=EZBASS)) == said


LOW_SWITCHES, TOP_SWITCH = (replace(EZBASS, notes={n: EZBASS.notes[21]}) for n in (27, 28))


@pytest.mark.parametrize(("bass_map", "octave"), [(None, 0), (note_map("gm"), 0), (LOW_SWITCHES, 0), (TOP_SWITCH, 12),
                                                  (EZBASS, 12)], ids=["no map", "no keyswitches", "all below E1", "one on E1", "ezbass"])
def test_an_end_of_the_register_not_given_is_e1_or_d3_or_the_first_octave_of_it_over_the_maps_keyswitches(bass_map, octave):
    low, high, top = 28 + octave, 50 + octave, 55 + octave
    assert bass_register((None, None), bass_map) == (low, high)
    assert bass_register((None, None), bass_map, top=55) == (low, top)
    assert bass_register((35, None), bass_map) == (35, high)
    assert bass_register((None, 70), bass_map) == (low, 70)
    assert bass_register((0, 9), bass_map, top=55) == (0, 9) and bass_register((0, 0), bass_map) == (0, 0)


def test_a_line_with_no_register_given_is_the_one_written_in_the_maps_own_default():
    drums = kicks_on(8, (0, 480, 1920))
    lines = {m and m.name: by_rules(drums, "| Am | F | C | G |", bass_map=m) for m in (None, EZBASS)}
    assert lines[None] == by_rules(drums, "| Am | F | C | G |", register=(28, 50))
    assert lines["ezbass"] == by_rules(drums, "| Am | F | C | G |", register=(40, 62), bass_map=EZBASS)
    assert [n.pitch for n in lines["ezbass"].notes] == [n.pitch + 12 for n in lines[None].notes]


CHORDS = "| E5 | A5 | B5 | B5 |"       # bar 2's run starts over D3 and lands on 47
FILLS = drums(BEAT, HALF, BEAT, WHOLE)


def runs_on(line, bass_map, **options):
    return follow_toms(line, FILLS, drum_map=AD, meters=FOUR, tempos=tempo(120), spans=chart_spans(chart(CHORDS), FOUR, 4),
                       chart=chart(CHORDS), bass_map=bass_map, **options)


def line_in(bass_map):
    return bass_by_rules(FILLS, drum_map=AD, meters=FOUR, chart=chart(CHORDS), seed=4, bass_map=bass_map)


def test_a_run_with_no_register_given_goes_up_with_the_line_as_far_as_g3_or_g4_over_ezbass_keyswitches():
    plain, switched = (runs_on(line_in(m), m) for m in (None, EZBASS))
    assert [n.pitch for n in switched[0].notes] == [n.pitch + 12 for n in plain[0].notes] and plain[1].runs == switched[1].runs
    assert plain[0] == runs_on(line_in(None), None, register=(28, 55))[0]
    assert switched[0] == runs_on(line_in(EZBASS), EZBASS, register=(40, 67))[0]
    assert max(n.pitch for n in plain[0].notes) > 50


def test_a_run_whose_register_reaches_the_keyswitches_is_refused_before_one_too_narrow():
    said = "a register from note 28 reaches ezbass's keyswitches (15-32): start it above them"
    for register in ((28, None), (28, 55), (28, 30)):
        assert refusal(lambda register=register: runs_on(line_in(EZBASS), EZBASS, register=register)) == said
    assert refusal(lambda: runs_on(line_in(EZBASS), EZBASS, register=(41, 45))) == (
        "a register of 41-45: a register holds 12 notes or more")
