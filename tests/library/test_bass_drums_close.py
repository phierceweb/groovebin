"""library.bass_drums.bass_by_rules over dense charts: chords that start a 32nd note or less apart are refused naming
the bar where the first of them starts, a chart or spans."""

import copy
import pickle
import random
import re

import pytest
from doc_sentences import CHANGELOG_0_12_0, holds, section

from groovebin.events import Note
from groovebin.harmony import Span, chart, chart_spans, parse_chord
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_rules import CloseChords, bass_line
from groovebin.timing import MeterMap

CELLS = ("-", "Am", "F", "C/E", "Am")
NAMED = re.compile(r"^a chord in bar (\d+) starts a 32nd note or less before the next: chords start more than a 32nd "
                   r"note apart$")
USAGE = "That refusal names the bar where the first of two such chords starts."
CHANGELOG = ("`bass` by rules names the bar where a chord starts a 32nd note or less before the next, in place of two "
             "ticks.")


def generated(number):
    """One to three chart bars, some dense and some of those rests but a last chord, laid over drums up to twice as
    long, at PPQs a 32nd does and does not divide, in simple, compound and odd meters."""
    rng = random.Random(number)
    ppq = rng.choice((8, 12, 20, 96, 100, 960))
    num, den = rng.choice(((4, 4), (3, 4), (6, 8), (7, 8)))
    meters, size = MeterMap(ppq, ((0, num, den),)), ppq * 4 * num // den
    bars = rng.randint(1, 3)
    cells = [rng.choice((1, 2, 3, 4, rng.randint(5, min(48, size)))) for _ in range(bars)]
    words = [["-"] * (k - 1) + ["F"] if k > 4 and rng.random() < 0.3 else [rng.choice(CELLS) for _ in range(k)]
             for k in cells]
    text = "| " + " | ".join(" ".join(w) for w in words) + " |"
    laid = bars * rng.choice((1, 1, 2))
    drums = [Note(t, 1, 10, 36, 100) for t in range(0, laid * size, max(ppq // 2, 1))]
    return meters, chart(text, rests=True), drums, laid, ppq


def test_close_chords_are_refused_naming_the_bar_where_the_first_starts():
    reached = dict.fromkeys(("refused", "written", "a repeated chart", "across a bar line",
                             "across into a bar where no such pair starts", "a 32nd apart exactly",
                             "one tick past a 32nd", "ppq 8 does not divide"), 0)
    for number in range(2500):
        meters, given, drums, laid, ppq = generated(number)
        spans = chart_spans(given, meters, laid)
        if not spans:
            continue
        pairs = [(a, b) for a, b in zip(spans, spans[1:], strict=False) if b.start - a.start <= ppq // 8]
        try:
            bass_by_rules(drums, drum_map="gm", meters=meters, chart=given, seed=number)
        except ValueError as e:
            found = NAMED.match(str(e))
            if found is None:
                assert "would have no notes" in str(e) and not pairs, (number, str(e))
                continue
            assert any(meters.bar_of(a.start) == int(found[1]) for a, _b in pairs), (number, str(e))
            reached["refused"] += 1
            reached["a repeated chart"] += laid > len(given)
            reached["across a bar line"] += any(meters.bar_of(a.start) != meters.bar_of(b.start) for a, b in pairs)
            firsts = {meters.bar_of(a.start) for a, _b in pairs}
            reached["across into a bar where no such pair starts"] += meters.bar_of(pairs[0][1].start) not in firsts
            reached["a 32nd apart exactly"] += any(b.start - a.start == ppq // 8 for a, b in pairs)
            reached["ppq 8 does not divide"] += ppq % 8 != 0
            continue
        assert not pairs, number
        reached["written"] += 1
        reached["one tick past a 32nd"] += any(b.start - a.start == ppq // 8 + 1 for a, b in zip(spans, spans[1:],
                                                                                                strict=False))
    assert all(v >= 5 for v in reached.values()), reached
    usage = section("docs/usage.md", "### groovebin bass\n")
    assert (holds(usage, USAGE), holds(section(*CHANGELOG_0_12_0), CHANGELOG)) == (True, True)


def test_with_spans_the_refusal_names_the_bar_alone_and_bass_line_keeps_ticks():
    am, f = parse_chord("Am"), parse_chord("F")
    spans = [Span(0, 3840, am), Span(3840, 3900, am), Span(3900, 7680, f)]
    meters, drums = MeterMap(960, ((0, 4, 4),)), [Note(t, 1, 10, 36, 100) for t in range(0, 7680, 480)]
    with pytest.raises(ValueError, match=r"^a chord in bar 2 starts a 32nd note or less before the next: ") as e:
        bass_by_rules(drums, drum_map="gm", meters=meters, spans=spans, seed=1)
    assert not isinstance(e.value, CloseChords)
    with pytest.raises(CloseChords, match=r"^chords at ticks 3840 and 3900: ") as raw:
        bass_line([(0, 100)], [], spans, 960, seed=1)
    assert (raw.value.first, raw.value.second) == (3840, 3900)


def test_the_refusal_of_close_chords_survives_a_pickle_and_a_copy_with_its_ticks_and_message():
    """As a refusal raised in a worker process reaches its parent."""
    made = CloseChords(3840, 3900)
    for back in (pickle.loads(pickle.dumps(made)), copy.copy(made)):
        assert (type(back), back.first, back.second, str(back)) == (CloseChords, 3840, 3900, str(made))
