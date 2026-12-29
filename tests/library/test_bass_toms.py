"""A bass run on a drum part's tom fills: which bars are fills, what the run plays, where it lands, and what stays."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR
from tom_fixture import AD, BEAT, FOUR, HALF, WHOLE, at, drums, followed, played, tempo

from groovebin.harmony import chart, chart_spans, parse_key
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_toms import chart_key, follow_toms
from groovebin.maps import note_map
from groovebin.song import Part, rescale
from groovebin.timing import MeterMap, TempoMap


def test_the_run_goes_down_the_scale_onto_the_next_bars_bass_note_on_each_tom_and_kick():
    notes = drums(BEAT, HALF, BEAT, more=[at(BAR + 2160, "kick"), at(BAR + 3120, "snare"), at(BAR + 2400 + 9, "kick")])
    line, new, runs = followed(notes)
    #  E minor from the note five steps over the line's E: C B A G F#, then E
    assert played(new, BAR + 1, 2 * BAR + 1) == [(BAR + 1920, 48), (BAR + 2160, 47), (BAR + 2400, 45), (BAR + 2880, 43), (BAR + 3360, 42), (2 * BAR, 40)]
    assert str(runs.key) == "E minor" and (runs.fills, runs.asked, runs.runs, runs.left) == (1, 1, ((2, 5),), ())
    assert (2 * BAR, 40) in played(line)


def test_a_run_with_snares_plays_them_too():
    notes = drums(BEAT, HALF, BEAT, more=[at(BAR + 2160, "snare")])
    assert [t for t, _ in played(followed(notes, snares=True)[1], BAR + 1920, 2 * BAR)] == [BAR + t for t in (1920, 2160, 2400, 2880, 3360)]
    assert [t for t, _ in played(followed(notes)[1], BAR + 1920, 2 * BAR)] == [BAR + t for t in (1920, 2400, 2880, 3360)]


def test_the_velocities_are_the_strokes_less_14_within_88_and_112_and_a_flams_is_its_louders():
    strokes = [(1920, 127), (2160, 126), (2400, 125), (2640, 103), (2880, 102), (3120, 101), (3360, 60), (3380, 120)]
    notes = drums(BEAT, {"closed": "x..............."}, BEAT, more=[at(BAR + t, "tom1", v) for t, v in strokes])
    run = [n for n in followed(notes)[1].notes if BAR + 1920 <= n.tick < 2 * BAR]
    assert [n.velocity for n in run] == [112, 112, 111, 89, 88, 88, 106] and {n.channel for n in run} == {1}


def test_each_note_is_held_to_the_next_and_the_one_ringing_into_the_run_ends_there():
    line, new, _ = followed(drums(BEAT, HALF, BEAT, more=[at(BAR + 960, "kick")]))
    assert [(n.tick - BAR, n.length) for n in new.notes if BAR + 960 <= n.tick <= 2 * BAR] == [
        (960, 960), (1920, 480), (2400, 480), (2880, 480), (3360, 480), (BAR, 1920)]
    assert [(n.tick - BAR, n.length) for n in line.notes if n.tick >= BAR + 960][0] == (960, 1920)
    _, new, _ = followed([*drums(BEAT), *drums({}, more=[at(BAR + 100, "tom1"), at(BAR + 2400, "tom1")]), *drums({}, {}, BEAT)])
    assert [(n.tick - BAR, n.length) for n in new.notes if BAR <= n.tick < 2 * BAR] == [(100, 1920), (2400, 1440)]


def test_everything_outside_the_run_and_its_landing_is_the_line_as_it_was():
    line, new, _ = followed(drums(BEAT, HALF, BEAT, BEAT, WHOLE, BEAT), "| Em | C G | D |", approach=0.6, seed=3)
    regions = [(BAR + 1920, 2 * BAR), (4 * BAR, 5 * BAR)]
    def outside(of):
        return [n for n in of.notes if not any(a - 120 <= n.tick <= b + 120 for a, b in regions)]
    assert [(n.tick, n.pitch, n.velocity) for n in outside(line)] == [(n.tick, n.pitch, n.velocity) for n in outside(new)]
    assert line.notes != new.notes and new.on_changes == line.on_changes


def test_the_landing_is_the_lines_own_note_on_the_bass_note_or_one_added():
    tail = {"closed": "x...x...x...x...", "kick": "........x......."}
    line, new, _ = followed(drums(BEAT, HALF, tail, BEAT))
    assert not [n for n in line.notes if n.tick == 2 * BAR]
    (added,) = [n for n in new.notes if n.tick == 2 * BAR]
    assert (added.pitch, added.length, added.velocity) == (40, 1920, [n for n in new.notes if n.tick < 2 * BAR][-1].velocity)
    for ahead, late in ((120, 0), (30, 0), (0, 120)):                        # the kick by the bar line is the landing
        kick = 2 * BAR - ahead + late
        _, new, _ = followed(drums(BEAT, HALF, tail, BEAT, more=[at(kick, "kick", 77)]))
        near = [n for n in new.notes if 2 * BAR - 480 < n.tick < 2 * BAR + 480]
        assert [(n.tick, n.pitch, n.velocity) for n in near] == [(kick, 40, 77)]
        assert [n.end for n in new.notes if n.tick < kick][-1] == kick
    _, new, _ = followed(drums(BEAT, HALF, tail, BEAT, more=[at(2 * BAR + 121, "kick", 77)]))
    assert [n.tick - 2 * BAR for n in new.notes if 0 <= n.tick - 2 * BAR < 480] == [0, 121]


def test_a_landing_whose_note_was_another_chord_tone_becomes_the_bass_note_nearest_it():
    notes = drums(BEAT, HALF, BEAT)
    seeds = [s for s in range(60) if dict(played(followed(notes, "| Am |", seed=s)[0]))[2 * BAR] % 12 != 9]
    assert seeds
    for s in seeds:
        line, new, _ = followed(notes, "| Am |", seed=s)
        was, now = dict(played(line))[2 * BAR], dict(played(new))[2 * BAR]
        assert now % 12 == 9 and abs(now - was) <= 6


def test_a_run_with_more_notes_than_steps_under_the_top_repeats_them_evenly():
    beat = BEAT | {"kick": "x..............."}
    high = drums(beat, WHOLE, beat)
    #  nothing under the low D: eight steps over D2 pass the top typed, and stay under G3
    _, new, _ = followed(high, "| D5 |", low="D2", high="C#3")
    assert played(new, BAR, 2 * BAR + 1) == [(BAR + 480 * i, p) for i, p in enumerate([48, 48, 46, 45, 43, 43, 41, 40, 38])]    # six steps for eight
    _, new, _ = followed(high, "| D5 |", low="D2")
    assert [p for _, p in played(new, BAR, 2 * BAR + 1)] == [52, 50, 48, 46, 45, 43, 41, 40, 38]


def test_the_landing_goes_an_octave_down_where_the_steps_pass_the_top_and_low_allows():
    beat = BEAT | {"kick": "x..............."}
    notes = drums(beat, WHOLE, beat)
    for s in range(20):
        line, new, _ = followed(notes, "| G5 | D5 |", low="D1", high="D3", seed=s)
        was, now = dict(played(line))[2 * BAR], dict(played(new))[2 * BAR]
        steps = [p for p in range(was + 1, 51) if p % 12 in parse_key("G major").pitch_classes]
        assert now == (was if len(steps) >= 8 or was - 12 < 26 else was - 12)


def test_the_line_after_the_landing_stays_in_its_octave():
    beat = BEAT | {"kick": "x...x...x...x..."}
    line, new, _ = followed(drums(beat, WHOLE, beat), "| A5 |", low="A1", high="G#3", seed=2)
    assert played(line, 2 * BAR + 1) == played(new, 2 * BAR + 1)


def test_a_chord_change_in_the_run_is_landed_on_and_the_run_goes_on_from_it():
    beat = {"kick": "x...............", "closed": "x...x...x...x..."}
    _, new, _ = followed(drums(beat, WHOLE, beat), "| E5 | E5 G5 | E5 |")
    run = played(new, BAR, 2 * BAR + 1)
    assert run[4] == (BAR + 1920, 43) and [p for _, p in run[:4]] == [50, 48, 47, 45] and [p for _, p in run[5:]] == [43, 42, 42, 40]
    _, new, _ = followed(drums(beat, WHOLE, beat), "| E5 | E5 D5 | E5 |")                  # up to an E above
    pitches = [p for _, p in played(new, BAR, 2 * BAR + 1)]
    assert pitches[4] % 12 == 2 and pitches[4] < pitches[8] and set(pitches[4:8]) == {pitches[4]}
    _, new, _ = followed(drums(beat, WHOLE, beat), "| E5 | C5 E5 E5 E5 | E5 |")            # the run's first note is on a change
    pitches = [p for _, p in played(new, BAR, 2 * BAR + 1)]
    assert (pitches[0] % 12, pitches[2] % 12) == (0, 4)


def test_a_stroke_up_to_a_32nd_ahead_of_a_change_lands_on_it():
    beat = {"kick": "x...............", "closed": "x...x...x...x..."}
    def landing(ahead):
        toms = [at(BAR + t, "tom1") for t in (0, 480, 960, 1440, 1920 - ahead, 2400, 2880, 3360)]
        return dict(played(followed(drums(beat, {}, beat, more=toms), "| E5 | E5 G5 | E5 |")[1]))
    assert landing(120)[BAR + 1800] % 12 == 7 and landing(121)[BAR + 1799] % 12 != 7 and landing(121)[BAR + 2400] % 12 == 7


@pytest.mark.parametrize(("text", "key"), [
    ("| E5 |", "E minor"), ("| E5 D5 |", "E minor"), ("| A5 | D5 E5 |", "A minor"), ("| Am | F G | C | E |", "A minor"),
    ("| C | G | Am | F |", "C major"), ("| C/E |", "C major"), ("| E |", "E major"), ("| Em | E E E |", "E minor"), ("| - | F#m |", "F# minor"),
    ("| E | Em |", "E minor"), ("| E | E Em |", "E major"), ("| E5 | G C |", "E minor")])
def test_the_key_is_the_first_chords_minor_unless_its_major_holds_more(text, key):
    given = chart(text, rests=True)
    assert str(chart_key(chart_spans(given, FOUR, len(given)))) == key


def test_the_scale_is_the_charts_or_the_one_given():
    notes = drums(BEAT, HALF, BEAT)
    def run(**how):
        _, new, runs = followed(notes, "| E5 | G5 | D5 |", **how)
        return str(runs.key), [p % 12 for _, p in played(new, BAR + 1920, 2 * BAR)]
    assert run() == ("E minor", [9, 7, 6, 4]) and run(key="D minor") == ("D minor", [9, 7, 5, 4]) and run(key="E blues") == ("E blues", [10, 9, 7, 4])
    assert followed(drums(BEAT, HALF, BEAT), "| C | G | Am | F |")[2].key == parse_key("C major")      # the whole chart's, though 3 bars play


@pytest.mark.parametrize(("which", "bars", "asked"), [(1, [2, 4, 6, 8, 10], 5), (2, [4, 8], 2), (3, [6], 1), (6, [], 0), ("large", [4, 8], 2)])
def test_which_fills_are_followed(which, bars, asked):
    notes = drums(*[BEAT, HALF, BEAT, WHOLE] * 2, BEAT, HALF, BEAT)
    line, new, runs = followed(notes, which=which)
    assert [b for b, _ in runs.runs] == bars and (runs.fills, runs.asked, runs.left) == (5, asked, ())
    assert (new.notes == line.notes) == (not bars)


@pytest.mark.parametrize("which", [0, -1])
def test_a_which_under_1_is_refused(which):
    with pytest.raises(ValueError, match=f"every {which} fills: a whole number of 1 or more, or large"):
        followed(drums(BEAT, HALF, BEAT), which=which)


def test_a_rest_in_the_fill_or_on_the_downbeat_after_it_leaves_it_alone():
    notes = drums(BEAT, HALF, BEAT, BEAT)
    for text, left in (("| E5 | E5 - | E5 | E5 |", True), ("| E5 | E5 | - E5 | E5 |", True), ("| E5 | - E5 | E5 | E5 |", False),
                       ("| E5 | E5 | E5 - | E5 |", False), ("| E5 | E5 E5 E5 - | E5 | E5 |", True)):
        line, new, runs = followed(notes, text)
        assert runs.left == (((2, None),) if left else ()) and (new.notes == line.notes) == left


def test_a_stroke_in_a_rest_just_ahead_of_the_fill_is_played_at_the_chords_start():
    toms = [at(BAR + t, "tom1", 110) for t in (-60, 480, 960, 1920)]
    def ticks(text, more=()):
        _, new, runs = followed(drums(BEAT, {}, BEAT, more=[*toms, *more]), text)
        return [n.tick - BAR for n in new.notes if BAR - 480 < n.tick < 2 * BAR], runs.left
    assert ticks("| - | E5 | E5 |") == ([0, 480, 960, 1920], ()) and ticks("| E5 |") == ([-60, 480, 960, 1920], ())
    assert ticks("| - | E5 | E5 |", [at(BAR + 100, "kick")])[1] == ((2, 52),) and ticks("| E5 |", [at(BAR + 100, "kick")])[1] == ()


def test_a_run_in_the_last_bar_heads_for_the_chord_that_comes_next_and_adds_no_landing():
    notes = drums(BEAT, HALF)
    _, new, runs = followed(notes, "| A5 | G5 |")
    assert [p % 12 for _, p in played(new, BAR + 1920)] == [4, 2, 0, 11] and runs.runs == ((2, 4),)      # A comes round again
    assert new.notes[-1].end == 2 * BAR and new.notes[-1].tick == BAR + 3360
    _, new, _ = followed(notes, "| A5 | G5 |", by_spans=True)                 # with no chart, the last chord
    assert [p % 12 for _, p in played(new, BAR + 1920)] == [2, 0, 11, 9]
    assert followed(notes, "| - A5 | G5 |")[2].left == ((2, None),)


def test_approach_notes_pushes_and_mutes_give_way_and_are_not_counted():
    beat = {"kick": "x...............", "closed": "x...x...x...x..."}
    last = {"kick": "x...............", "closed": "x...x...", "tom1": "............x.x."}
    for s in range(12):
        line, new, _ = followed(drums(beat, last, beat), "| E5 | E5 | A5 |", approach=1, seed=s)
        assert (line.approaches, new.approaches) == (1, 0) and new.on_changes == 1
    kicks = last | {"kick": "x.............x."}
    line, new, _ = followed(drums(beat, kicks, beat), "| E5 | E5 | A5 |", push=True)
    assert (line.pushes, new.pushes) == (1, 0) and dict(played(new))[2 * BAR] % 12 == 9
    muted = HALF | {"snare": "....x......x.x.."}
    line, new, _ = followed(drums(BEAT, muted, BEAT), mute=True, bass_map=note_map("ezbass"))
    mute = note_map("ezbass").find("keyswitch repeat loud mute")
    assert [t for t, p in played(line, BAR, 2 * BAR) if p == mute] == [BAR + t for t in (960, 2640, 3120)]
    assert [t for t, p in played(new, BAR, 2 * BAR) if p == mute] == [BAR + 960] and new.mutes == line.mutes - 2


def test_a_mute_on_a_snare_the_landing_falls_on_goes():
    tail = {"closed": "x...x...x...x...", "snare": "x...x..."}
    line, new, _ = followed(drums(BEAT, HALF, tail, BEAT), mute=True, bass_map=note_map("ezbass"))
    mute = note_map("ezbass").find("keyswitch repeat loud mute")
    assert (2 * BAR, mute) in played(line) and (2 * BAR, mute) not in played(new) and (2 * BAR + 960, mute) in played(new)


def test_a_line_note_up_to_a_32nd_ahead_of_the_first_tom_shares_its_note():
    def ticks(ahead):
        notes = drums(BEAT, {"closed": "x..............."}, BEAT, more=[at(BAR + 1920 - ahead, "kick"), at(BAR + 1920, "tom1"), at(BAR + 2880, "tom1")])
        return [t - BAR for t, _ in played(followed(notes)[1], BAR + 1, 2 * BAR)]
    assert ticks(120) == [1920, 2880] and ticks(121) == [1799, 1920, 2880]


@pytest.mark.parametrize("ppq", [8, 96, 100, 480, 1920])
def test_another_ppq_writes_the_same_run(ppq):
    notes = drums(BEAT, HALF, BEAT, WHOLE, BEAT)
    _, there, runs = followed(notes)
    scaled = rescale(Part(960, tuple(notes)), ppq).notes
    _, here, found = followed(scaled, meters=MeterMap(ppq, ()))
    assert found.runs == runs.runs and [n.pitch for n in here.notes] == [n.pitch for n in there.notes]
    assert [n.tick for n in here.notes] == [n.tick for n in rescale(Part(960, there.notes), ppq).notes]


def test_no_tempo_is_120_and_a_tempo_change_is_heeded():
    notes = drums(BEAT, {"closed": "x..............."}, BEAT, more=[*(at(BAR + 1920 + 110 * i, "tom1") for i in range(4)), at(BAR + 3000, "snare")])
    given = {"drum_map": AD, "meters": FOUR, "spans": chart_spans(chart("| E5 |"), FOUR, 3)}
    line = bass_by_rules(notes, drum_map=AD, meters=FOUR, chart=chart("| E5 |"), seed=1)
    assert follow_toms(line, notes, tempos=TempoMap(()), **given)[1].left == ((2, 57),)
    assert follow_toms(line, notes, tempos=TempoMap(((0, 300000), (BAR, 700000))), **given)[1].runs == ((2, 4),)      # no snare unasked


def test_the_spans_are_taken_in_any_order():
    notes = drums(BEAT, HALF, BEAT)
    spans = chart_spans(chart("| E5 | A5 | D5 |"), FOUR, 3)
    line = bass_by_rules(notes, drum_map=AD, meters=FOUR, spans=spans, seed=1)
    given = {"drum_map": AD, "meters": FOUR, "tempos": tempo(120)}
    assert follow_toms(line, notes, spans=spans[::-1], **given) == follow_toms(line, notes, spans=spans, **given)


def test_drums_with_no_fill_leave_the_line_alone():
    line, new, runs = followed(drums(BEAT, BEAT))
    assert new == line and (runs.fills, runs.asked, runs.runs, runs.left) == (0, 0, (), ())
