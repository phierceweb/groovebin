"""The usage page's sentence on the chord after a rest's first note (pinned in ``test_bass_docs.py`` as "the chord
after a rest"), checked over charts built to reach its second branch: a chord after a rest with no note of its own,
then chords that keep its bass note."""

import random
from collections import Counter

import pytest
from bass_cases import after_rests, first_note_wrong

from groovebin.harmony import Span, parse_chord
from groovebin.library.bass_rules import bass_line

MUTE = 15
KEEPERS = range(3000)
SAME_BASS = (("Am", "Am7", "A", "A7"), ("C", "Cmaj7", "C7", "Cm"), ("C/E", "Em", "E7", "E"), ("F", "Fmaj7", "F7", "Fm"))


def keepers(number):
    """At PPQs 90, 96, 100 and 960, a chord after a rest (first in the chart or after a G), one to three chords
    touching it that keep its bass note, and in half the charts a Bb touching the last of them. In four charts of five
    no stroke falls in the chord after the rest, and in none does one fall a 32nd or less before it. The keepers' first
    stroke falls on a keeper's start or a tick after it, or before the Bb by a tick, a 32nd, an eighth, or an eighth
    and a 32nd with a tick either side of that; up to three strokes follow it inside the keepers, and in half the
    charts with a Bb one falls on its start or a tick either side. ``on``, ``root_only``, ``push`` and, without
    ``on``, ``mute`` are drawn; the approach rate stays at its default, which with a rest is 0."""
    rng = random.Random(number)
    ppq = rng.choice((90, 96, 100, 960))
    window = ppq // 8
    names = rng.choice(SAME_BASS)
    spans = [Span(0, ppq, parse_chord("G"))] if rng.random() < 0.5 else []
    start = (spans[-1].end if spans else 0) + rng.choice((window + 1, ppq, 2 * ppq))
    spans.append(Span(start, start + rng.choice((window + 1, 2 * window, ppq // 2, ppq)), parse_chord(names[0])))
    after = len(spans) - 1
    for _ in range(rng.randint(1, 3)):
        end = spans[-1].end
        spans.append(Span(end, end + rng.choice((2 * window, ppq // 2, ppq, 2 * ppq)), parse_chord(rng.choice(names))))
    held = spans[-1].end
    change = rng.random() < 0.5
    if change:
        spans.append(Span(held, held + ppq, parse_chord("Bb")))
    strokes = [0] if spans[0].start == 0 and after else []
    if rng.random() < 0.2:
        strokes.append(rng.randrange(spans[after].start, spans[after].end))
    kept = spans[after + 1:len(spans) - change]
    places = [t for k in kept for t in (k.start, k.start + 1)]
    if change:
        places += [held - d for d in (1, window, ppq // 2, ppq // 2 + window - 1, ppq // 2 + window,
                                      ppq // 2 + window + 1)
                   if held - d >= kept[0].start]
    first = rng.choice(places)
    strokes.append(first)
    strokes += [rng.randrange(first + 1, held) for _ in range(rng.randint(0, 3)) if first + 1 < held]
    if change and rng.random() < 0.5:
        strokes.append(held + rng.choice((-1, 0, 1)))
    on, root_only, push = rng.random() < 0.5, rng.random() < 0.5, rng.random() < 0.5
    options = dict(root_only=root_only, push=push, mute=None if on else rng.choice((None, MUTE)))
    kicks, snares = [], []
    for t in strokes:
        (kicks if not on or rng.random() < 0.6 else snares).append((t, rng.randint(60, 120)))
    if not on:
        snares = [(t, 90) for t in strokes if rng.random() < 0.4]
    return spans, ppq, kicks, snares, on, options


def notes_of(number):
    spans, ppq, kicks, snares, on, options = keepers(number)
    got = bass_line(kicks, [t for t, _v in snares], spans, ppq, seed=number, snare_hits=snares if on else None,
                    **options)
    return spans, ppq, [n for n in got.notes if n.pitch != MUTE], on, options


@pytest.mark.parametrize("block", range(0, len(KEEPERS), 300))
def test_the_first_note_in_a_chord_after_a_rest_or_in_the_chords_that_keep_its_bass_note_is_that_bass_note(block):
    for number in KEEPERS[block:block + 300]:
        spans, _ppq, notes, _on, _options = notes_of(number)
        assert first_note_wrong(spans, notes) == [], number


def test_the_charts_reach_each_branch_and_each_option():
    """The first note in the chord after the rest, and in a keeper with and without each of ``on``, ``root_only`` and
    ``push``, and with ``mute``; in a keeper on a keeper's start and off it; in a keeper with a change touching the
    last, exactly an eighth and a 32nd before it, a tick nearer and a tick farther, under push and without it. Only a
    first note before the last keeper ends is counted: before the change, where the chart has one."""
    reached = Counter()
    for number in KEEPERS:
        spans, ppq, notes, on, options = notes_of(number)
        s = after_rests(spans)[-1]
        later = spans[spans.index(s) + 1:]
        held = next((b.start for b in later if b.chord.lowest != s.chord.lowest), None)
        kept = [b for b in later if held is None or b.start < held]
        first = min((n.tick for n in notes if n.tick >= s.start), default=None)
        if first is None or first >= (kept[-1].end if kept else s.end):
            continue
        if first < s.end:
            reached["in the chord"] += 1
            continue
        reached.update(("in a keeper", name, value) for name, value in [*options.items(), ("on", on)])
        reached["in a keeper", "on its start" if any(b.start == first for b in kept) else "off it"] += 1
        if held is not None:
            edge = held - ppq // 2 - ppq // 8
            reached["before a change", {edge: "at the edge", edge + 1: "a tick nearer", edge - 1: "a tick farther"}.get(
                first, "elsewhere"), "push" if options["push"] else "no push"] += 1
    wanted = ["in the chord", ("in a keeper", "on its start"), ("in a keeper", "off it")]
    wanted += [("in a keeper", name, value) for name, value in (("on", True), ("on", False), ("root_only", True),
                                                                 ("root_only", False), ("push", True), ("push", False),
                                                                 ("mute", MUTE))]
    wanted += [("before a change", where, push) for where in ("at the edge", "a tick nearer", "a tick farther")
               for push in ("push", "no push")]
    assert [w for w in wanted if not reached[w]] == [], reached
