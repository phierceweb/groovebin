"""library.bass_drums.bass_by_rules over generated charts with rests, in three meters: a line with no notes, mutes
aside, is refused, and only where no stroke that gets a note falls inside a chord; a rest anywhere writes no approach
note. The usage page's and the CHANGELOG's sentences are pinned beside the checks."""

import random
from collections import Counter
from dataclasses import replace

import pytest

from doc_sentences import CHANGELOG_0_12_0, holds, section

from groovebin.events import Note
from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_rules import NO_APPROACH
from groovebin.maps import note_map
from groovebin.timing import MeterMap

PPQ = 960
EZBASS = note_map("ezbass")
CELLS = ("-", "-", "N.C.", "Am", "F", "C/E", "E5")
USAGE = ("A chart under which the line would have no note, keyswitches aside, is refused too, which can happen only "
         "where no kick, or snare with `--on kick,snare`, falls inside its chords.")
CHANGELOG = "`bass` by rules refuses a chart under which the line would have no note, keyswitches aside."
DOCSTRING = ("Refused, among others: a chart that leaves the drums with no chord, a register reaching ``bass_map``'s "
             "keyswitches, a PPQ under 8 (`TooFewTicks`), and a chart under which the line would have no note, "
             "keyswitches aside.")
NO_APPROACH_NOTE = ("A rest anywhere in the chart, even past the drums, or a tick of the drums' bars that ``spans`` leave "
                    "without a chord, writes no approach note: ``approach`` (0 to 1) is then 0 unless given, and a rate "
                    "above 0 is refused.")


def generated(number):
    """A chart of one to three bars, half of them opening on a rest, and sparse kicks and snares on an eighth or
    sixteenth grid, a tick early or late at times; a hi-hat in the last bar makes the drums as long as the chart."""
    rng = random.Random(number)
    num, den = rng.choice(((4, 4), (3, 4), (6, 8)))
    meters, bar = MeterMap(PPQ, ((0, num, den),)), PPQ * 4 * num // den
    bars = rng.randint(1, 3)
    text = "| " + " | ".join(" ".join(rng.choice(CELLS) for _ in range(rng.choice((1, 2, 2, 4)))) for _ in range(bars))
    text = ("| - " + text[2:] if rng.random() < 0.5 else text) + " |"
    grid = rng.choice((480, 240))
    strokes = [Note(max(t + rng.choice((-1, 0, 0, 0, 1)), 0), 60, 10, rng.choice((36, 38)), rng.randint(60, 120))
               for t in range(0, bars * bar, grid) if rng.random() < 0.2]
    snares = rng.random() < 0.4
    return meters, bars, chart(text, rests=True), [*strokes, Note((bars - 1) * bar, 60, 10, 42, 80)], snares


def after_a_rest(spans):
    return [s for before, s in zip([None, *spans[:-1]], spans, strict=True)
            if (s.start > 0 if before is None else before.end < s.start)]


def test_a_line_with_no_notes_is_refused_and_only_where_no_stroke_that_gets_a_note_falls_inside_a_chord():
    refused = written = on_an_end = just_inside = just_before = 0
    for number in range(1500):
        meters, bars, given, drums, snares = generated(number)
        mute = not snares and number % 2 == 0
        try:
            line = bass_by_rules(drums, drum_map="gm", meters=meters, chart=given, seed=number,
                                 bass_map=EZBASS if mute else None, mute=mute, snares=snares)
        except ValueError as e:
            if "would have no notes" not in str(e):
                continue
            refused += 1
            spans, played = chart_spans(given, meters, bars), (36, 38) if snares else (36,)
            assert not any(s.start <= d.tick < s.end for d in drums if d.pitch in played for s in spans), number
            # the usage page: a chord's bass note on the first beat and on every change (a new bass note), stroke or not
            for before, s in zip([None, *spans[:-1]], spans, strict=True):
                changes = s.start == 0 if before is None else (
                    before.end == s.start and before.chord.lowest != s.chord.lowest)
                assert not changes, number
            # the rests paragraph: a stroke in a rest a 32nd or less before the chord after it can give that chord a note
            assert not any(s.start - PPQ // 8 <= d.tick < s.start for d in drums if d.pitch in played
                           for s in after_a_rest(spans)), number
            on_an_end += any(d.tick == s.end for d in drums if d.pitch in played for s in spans)
            continue
        written += 1
        assert len(line.notes) > line.mutes, number
        spans, played = chart_spans(given, meters, bars), (36, 38) if snares else (36,)
        just_inside += any(d.tick in (s.start, s.end - 1) for d in drums if d.pitch in played for s in spans)
        just_before += any(d.tick == s.start - 1 for d in drums if d.pitch in played for s in after_a_rest(spans))
        if any(c is None for cell in given for c in cell):
            assert line.approaches == 0, number
    counts = refused, written, on_an_end, just_inside, just_before
    assert refused >= 150 and written >= 1000 and on_an_end >= 3 and just_inside >= 100 and just_before >= 20, counts


def test_with_no_register_given_a_bass_map_writes_the_line_written_without_one_over_its_keyswitches():
    """An octave up under `ezbass`, whose low E is key 40, with every option that changes a line."""
    reached = Counter()
    for number in range(3000):
        meters, bars, given, drums, snares = generated(number)
        rng = random.Random(-number)
        options = dict(drum_map="gm", meters=meters, chart=given, seed=number, snares=snares, push=rng.random() < 0.2,
                       root_only=rng.random() < 0.2)
        mute = not snares and rng.random() < 0.5
        try:
            plain = bass_by_rules(drums, **options)
        except ValueError as e:
            with pytest.raises(ValueError) as caught:
                bass_by_rules(drums, bass_map=EZBASS, mute=mute, **options)
            assert str(caught.value) == str(e), number
            continue
        over = bass_by_rules(drums, bass_map=EZBASS, mute=mute, **options)
        assert [n for n in over.notes if n.pitch != 27] == [replace(n, pitch=n.pitch + 12) for n in plain.notes], number
        assert sum(n.pitch == 27 for n in over.notes) == over.mutes and all(40 <= n.pitch <= 62 or n.pitch == 27 for n in over.notes)
        reached.update({"mutes": over.mutes > 0, "snares": snares, "low": min(n.pitch for n in plain.notes) <= 32, "lines": 1})
    assert min(reached[k] for k in ("mutes", "snares", "low")) >= 200 and reached["lines"] >= 2000, reached


def uncovered(spans, meters, bars):
    """Where the first tick of bars 1 to ``bars`` in no span lies, None where there is none: it is tick 0 or a span's
    end."""
    end, ends = meters.bar_line(bars + 1), [s.end for s in spans]
    first = min((p for p in {0, *ends} if p < end and not any(s.start <= p < s.end for s in spans)), default=None)
    return None if first is None else "before" if first == 0 else "after" if first == max(ends) else "between"


def test_spans_that_leave_a_tick_of_the_drums_without_a_chord_write_no_approach_note_and_refuse_a_rate():
    """A generated chart's own spans, its rests gaps in them, and in a third of the charts the last span cut a tick
    or half its length short; a push or roots only at times."""
    reached = Counter()
    for number in range(1500):
        meters, bars, given, drums, snares = generated(number)
        rng, spans = random.Random(-number), chart_spans(given, meters, bars)
        if spans and rng.random() < 1 / 3:
            last = spans[-1]
            spans[-1] = replace(last, end=last.end - rng.choice((1, (last.end - last.start) // 2)))
        where = uncovered(spans, meters, bars) if spans else None
        if where is None:
            continue
        options = dict(drum_map="gm", meters=meters, spans=spans, seed=number, snares=snares,
                       push=rng.random() < 0.2, root_only=rng.random() < 0.2)
        try:
            line = bass_by_rules(drums, **options)
        except ValueError as e:
            assert "would have no notes" in str(e), number
            continue
        assert line.approaches == 0, number
        try:
            bass_by_rules(drums, approach=0.5, **options)
        except ValueError as e:
            assert str(e) == NO_APPROACH, number
        else:
            raise AssertionError(number)
        reached[where] += 1
    assert min(reached[w] for w in ("before", "between", "after")) >= 100, reached


def test_the_usage_page_the_changelog_and_the_docstring_say_it_as_checked():
    assert holds(section("docs/usage.md", "### groovebin bass\n"), USAGE)
    assert holds(section(*CHANGELOG_0_12_0), CHANGELOG)
    assert holds(bass_by_rules.__doc__ or "", DOCSTRING)
    assert holds(bass_by_rules.__doc__ or "", NO_APPROACH_NOTE)
