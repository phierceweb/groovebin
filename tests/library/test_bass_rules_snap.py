"""The usage page's sentences on where the rules play a stroke near the first chord's start, a change and where the
chords come back after a rest, on the chord after a rest's first note, and on a stroke in the rest just before the
chord after it, and the CHANGELOG's line on a stroke in the rest after a chord a 32nd long, checked over generated
charts and strokes (pinned in ``test_bass_docs.py``: "the 32nd snap", "the chord after a rest", "a stroke just before
the chord after a rest" and "a stroke in the rest after a chord a 32nd long")."""

import math
import random
from collections import Counter
from itertools import pairwise

import pytest
from bass_cases import CASES, WINDOW, after_rests, case, first_note_wrong, line, span_at

from groovebin.harmony import Span, parse_chord
from groovebin.library.bass_rules import bass_line

MUTE = 15
NUMBERS = range(1000)
LONE = range(4000)


def anchors(spans):
    """The first chord's start, each change (a chord touching the one before with a new bass note) and where the
    chords come back after a rest, by kind."""
    found = {spans[0].start: "first"}
    found |= {s.start: "change" for b, s in pairwise(spans) if b.end == s.start and b.chord.lowest != s.chord.lowest}
    return found | {s.start: "after a rest" for s in after_rests(spans)}


def counted(spans, tick, window):
    """A stroke in the chords, or in a rest a 32nd note or less before the chord after it."""
    return span_at(spans, tick) is not None or any(0 < s.start - tick <= window for s in after_rests(spans))


def broken(spans, strokes, notes, window):
    """What the sentences forbid: a note outside the chords; a note within a 32nd of one of these and off it; a stroke
    in the chords within a 32nd of one, with no other stroke in the chords or in a rest just before the chord after it
    within two 32nds to share a note with (the page lets strokes about a 32nd apart share), and no note on any of these
    within a 32nd of it; a note on where the chords come back after a rest with no stroke within a 32nd of it in the
    chords, or in the rest a 32nd or less before it."""
    marks, ticks = anchors(spans), {n.tick for n in notes}
    played = sorted({t for t in strokes if counted(spans, t, window)})
    wrong = [("outside", n) for n in notes if span_at(spans, n.tick) is None]
    wrong += [("off", n) for n in notes if any(0 < abs(n.tick - a) <= window for a in marks)]
    for t in played:
        near = {a for a in marks if abs(t - a) <= window}
        alone = not any(u != t and abs(u - t) <= 2 * window for u in played)
        if span_at(spans, t) is not None and near and alone and not near & ticks:
            wrong.append(("not played there", t))
    return wrong + [("a note of its own", a) for a, kind in marks.items() if kind == "after a rest" and a in ticks
                    and not any(abs(t - a) <= window and (span_at(spans, t) is not None or t < a) for t in played)]


def lone_in_the_rest_after(spans, ticks, window):
    """Each chord a 32nd note long or less with a rest after it, the last chord's running on with no end, with each
    stroke in that rest (by its place in ``ticks``) that has no other stroke within a 32nd note of it."""
    rests = [(s, after.start) for s, after in pairwise(spans) if after.start > s.end] + [(spans[-1], math.inf)]
    return [(s, i) for s, until in rests if s.end - s.start <= window
            for i, t in enumerate(ticks) if s.end <= t < until
            and not any(j != i and abs(u - t) <= window for j, u in enumerate(ticks))]


def on_chord(number, s, dropped=None):
    """The notes of chord ``s``, keyswitches aside, in the line of ``tight(number)`` with the stroke ``dropped``
    (``("kick", i)`` or ``("snare", i)``) left out."""
    spans, ppq, kicks, snares, on, options = tight(number)
    kept = [x for k, x in enumerate(kicks) if dropped != ("kick", k)]
    hits = [x for k, x in enumerate(snares) if dropped != ("snare", k)]
    got = bass_line(kept, [t for t, _v in hits], spans, ppq, seed=number, snare_hits=hits if on else None, **options)
    return [n for n in got.notes if s.start <= n.tick < s.end and n.pitch != MUTE]


def outside(spans, notes):
    """A ``--mute`` keyswitch outside the chords: the page puts one only on a snare inside them."""
    return [n.tick for n in notes if n.pitch == MUTE and span_at(spans, n.tick) is None]


def tight(number):
    """Two to six chords at PPQs where a 32nd is a whole number of ticks (96, 960) and where it is not (90, 100), each
    lasting a tick, a 32nd less a tick, a 32nd and a tick or longer; in two charts of three, a rest after some, and
    after each that would leave the next start a 32nd or less away, and a rest before the first in some; slash and
    repeated chords, so a neighbour keeps the bass note or changes it. A stroke on each chord's start or off it by a
    tick, a 32nd, or a 32nd and a tick, early or late; before about half the chords after a rest, a tick or a 32nd
    early, a second a tick, half a 32nd or a 32nd before that; a few anywhere, and every option drawn."""
    rng = random.Random(number)
    ppq = rng.choice((90, 96, 100, 960))
    window = ppq // 8
    rests = rng.random() < 2 / 3
    spans, tick = [], rng.choice((0, 0, window, window + 1, ppq)) if rests else 0
    for _ in range(rng.randint(2, 6)):
        length = rng.choice((1, window - 1, window, window + 1, 2 * window, ppq // 2, ppq) if rests
                            else (window + 1, 2 * window, ppq // 2, ppq))
        spans.append(Span(tick, tick + length, parse_chord(rng.choice(("Am", "Am7", "F", "C", "C/E", "G")))))
        tick += max(length + (rng.choice((0, 0, 0, 1, window, window + 1, ppq)) if rests else 0), window + 1)
    strokes = [s.start + rng.choice((-window - 1, -window, -1, 0, 1, window, window + 1)) for s in spans]
    for s in after_rests(spans):
        if rng.random() < 0.5:
            early = s.start - rng.choice((1, window))
            strokes += [early, early - rng.choice((1, window // 2, window))]
    strokes = [t for t in strokes + [rng.randrange(tick + window) for _ in range(rng.randint(0, 4))] if t >= 0]
    on, root_only, push = rng.random() < 0.5, rng.random() < 0.5, rng.random() < 0.5
    alone = not (after_rests(spans) or root_only or push)
    options = dict(root_only=root_only, push=push, approach=rng.choice((None, 0, 1)) if alone else None,
                   mute=None if on else rng.choice((None, MUTE)))
    kicks, snares = [], []
    for t in strokes:
        (kicks if not on or rng.random() < 0.6 else snares).append((t, rng.randint(60, 120)))
    if not on:
        snares = [(t, 90) for t in strokes if rng.random() < 0.4]
    return spans, ppq, kicks, snares, on, options


@pytest.mark.parametrize("number", NUMBERS)
def test_a_stroke_near_the_first_chords_start_a_change_or_a_chord_after_a_rest_is_played_on_it(number):
    spans, ppq, kicks, snares, on, options = tight(number)
    got = bass_line(kicks, [t for t, _v in snares], spans, ppq, seed=number, snare_hits=snares if on else None,
                    **options)
    strokes = [t for t, _v in kicks + (snares if on else [])]
    assert broken(spans, strokes, [n for n in got.notes if n.pitch != MUTE], ppq // 8) == [], number
    assert outside(spans, got.notes) == [], number


@pytest.mark.parametrize("number", NUMBERS)
def test_the_first_note_in_a_chord_after_a_rest_or_in_the_chords_that_keep_its_bass_note_is_that_bass_note(number):
    spans, ppq, kicks, snares, on, options = tight(number)
    got = bass_line(kicks, [t for t, _v in snares], spans, ppq, seed=number, snare_hits=snares if on else None,
                    **options)
    assert first_note_wrong(spans, [n for n in got.notes if n.pitch != MUTE]) == [], number


@pytest.mark.parametrize("block", range(0, len(LONE), 200))
def test_a_lone_stroke_in_the_rest_after_a_chord_a_32nd_long_is_not_played_on_that_chord(block):
    """That chord's notes, keyswitches aside, are the same with the stroke and without it."""
    for number in LONE[block:block + 200]:
        spans, ppq, kicks, snares, on, _options = tight(number)
        played = [("kick", k) for k in range(len(kicks))] + [("snare", k) for k in range(len(snares)) if on]
        ticks = [(kicks if source == "kick" else snares)[k][0] for source, k in played]
        for s, i in lone_in_the_rest_after(spans, ticks, ppq // 8):
            assert on_chord(number, s, played[i]) == on_chord(number, s), (number, s.start, ticks[i])


def test_the_lone_strokes_reach_each_kind_each_edge_and_each_option():
    """After a chord a 32nd long or less, first, on a change, after a rest or none of these, a stroke in the rest after
    it alone within a 32nd, a 32nd or less from that chord's start and farther, at its end, under each option; the
    chord a 32nd long and shorter, and the last; and in that rest, the nearest other stroke a 32nd and a 32nd and a
    tick away."""
    reached = Counter()
    for number in LONE:
        spans, ppq, kicks, snares, on, options = tight(number)
        window, marks = ppq // 8, anchors(spans)
        ticks = [t for t, _v in kicks + (snares if on else [])]
        for s, i in lone_in_the_rest_after(spans, ticks, window):
            near = ticks[i] - s.start <= window
            reached[marks.get(s.start, "none"), "near" if near else "farther"] += 1
            reached["after the last chord"] += s is spans[-1]
            reached["at its end"] += ticks[i] == s.end
            reached["a 32nd long" if s.end - s.start == window else "shorter"] += 1
            reached.update(("near", name, value) for name, value in [*options.items(), ("on", on)] if near)
        for s, after in pairwise(spans):
            if s.end - s.start <= window and after.start > s.end:
                rest = [i for i, t in enumerate(ticks) if s.end <= t < after.start]
                nearest = {min((abs(u - ticks[i]) for j, u in enumerate(ticks) if j != i), default=0) for i in rest}
                reached["nearest other", "a 32nd"] += window in nearest
                reached["nearest other", "a 32nd and a tick"] += window + 1 in nearest
    wanted = [(kind, side) for kind in ("first", "change", "after a rest", "none") for side in ("near", "farther")]
    wanted += ["at its end", "a 32nd long", "shorter", "after the last chord", ("nearest other", "a 32nd"),
               ("nearest other", "a 32nd and a tick")]
    wanted += [("near", name, value) for name, value in (("on", True), ("on", False), ("root_only", True),
                                                          ("root_only", False), ("push", True), ("push", False),
                                                          ("mute", MUTE))]
    assert [w for w in wanted if not reached[w]] == [], reached


@pytest.mark.parametrize("number", CASES)
def test_the_same_over_charts_in_three_meters(number):
    """The bass cases' charts and humanised strokes, a stroke added off each chord's start, every option drawn."""
    rng, spans, kicks, snares = case(number)
    on, root_only, push = rng.random() < 0.5, rng.random() < 0.5, rng.random() < 0.5
    kicks = kicks + [(t, 90) for s in spans if (t := s.start + rng.choice((-WINDOW - 1, -WINDOW, -1, 1, WINDOW, WINDOW + 1))) >= 0]
    got = line(spans, kicks, snares, number, on=on, root_only=root_only, push=push,
               mute=None if on else rng.choice((None, MUTE)))
    strokes = [t for t, _v in kicks + (snares if on else [])]
    assert broken(spans, strokes, [n for n in got.notes if n.pitch != MUTE], WINDOW) == [], number
    assert outside(spans, got.notes) == [], number


def test_the_cases_reach_each_kind_each_edge_and_each_option():
    """A stroke in the chords alone within two 32nds, exactly a 32nd from each kind, early and late, under each
    option, and exactly a 32nd before the chord after a rest in the rest before it; one a 32nd and a tick from each
    kind; the chord after a rest with a stroke a 32nd or less after its start that falls in the rest after it; a
    snare under ``mute`` a 32nd or less before the chord after a rest, in the rest before it; a stroke in that rest
    with another a 32nd or less from it in the chord before; and a stroke in a chord a 32nd long or less, first, on a
    change or after a rest, a 32nd or less from one in the rest after it."""
    reached = Counter()
    for number in NUMBERS:
        spans, ppq, kicks, snares, on, options = tight(number)
        window, marks = ppq // 8, anchors(spans)
        played = sorted({t for t, _v in kicks + (snares if on else []) if counted(spans, t, window)})
        for t in played:
            if any(u != t and abs(u - t) <= 2 * window for u in played):
                continue
            for a, kind in marks.items():
                if abs(t - a) == window:
                    reached[kind, "early" if t < a else "late"] += 1
                    reached["in the rest before"] += t < a and span_at(spans, t) is None
                    reached.update((name, value) for name, value in [*options.items(), ("on", on)])
                reached[kind, "past"] += abs(t - a) == window + 1
        reached["in the rest after"] += sum(
            1 for a, kind in marks.items() if kind == "after a rest" for t, _v in kicks
            if 0 < t - a <= window and not counted(spans, t, window))
        reached["a muted snare just before"] += options["mute"] == MUTE and any(
            span_at(spans, t) is None and 0 < s.start - t <= window for t, _v in snares for s in after_rests(spans))
        reached["a pair across a rest's start"] += any(
            span_at(spans, t) is None and 0 < s.start - t <= window and span_at(spans, u) is not None
            and abs(u - t) <= window for s in after_rests(spans) for t in played for u in played)
        reached.update(("a pair across a short chord's end", marks.get(s.start, "none")) for s, after in pairwise(spans)
                       if s.end - s.start <= window and after.start > s.end and any(
                           s.start <= u < s.end <= t < after.start and t - u <= window for u in played for t in played))
    wanted = [("first", "late"), ("first", "past")]
    wanted += [(kind, side) for kind in ("change", "after a rest") for side in ("early", "late", "past")]
    wanted += [("on", True), ("on", False), ("root_only", True), ("root_only", False), ("push", True),
               ("push", False), ("approach", 1), ("approach", 0), ("approach", None), ("mute", MUTE), "in the rest before",
               "in the rest after", "a muted snare just before", "a pair across a rest's start"]
    wanted += [("a pair across a short chord's end", kind) for kind in ("first", "change", "after a rest")]
    assert [w for w in wanted if not reached[w]] == [], reached


@pytest.mark.parametrize("ppq", [960, 100])
@pytest.mark.parametrize("stroke", ["kick", "snare with notes", "muted snare"])
@pytest.mark.parametrize(("chord", "bass"), [("F", 5), ("C/E", 4)])
def test_a_kick_or_a_snare_with_notes_in_the_rest_just_before_the_chord_after_it_can_give_it_its_bass_note(
        ppq, stroke, chord, bass):
    """A tick or exactly a 32nd before the chord after a rest, in the rest: a kick or a snare given notes gives that
    chord its bass note at that chord's start, E for C/E and not its root, and one a 32nd and a tick before gives none;
    a muted snare gives neither a note nor a keyswitch. At PPQ 100 a 32nd is 12 ticks: an eighth of 100, rounded
    down."""
    window = ppq // 8
    spans = [Span(0, 2 * ppq, parse_chord("Am")), Span(4 * ppq, 8 * ppq, parse_chord(chord))]
    for before, gives in ((1, True), (window, True), (window + 1, False)):
        tick = spans[1].start - before
        kicks = [(0, 100), (tick, 90)] if stroke == "kick" else [(0, 100)]
        got = bass_line(kicks, [tick] if stroke == "muted snare" else [], spans, ppq, seed=1, approach=0,
                        snare_hits=[(tick, 90)] if stroke == "snare with notes" else None,
                        mute=MUTE if stroke == "muted snare" else None)
        given = {(n.tick, n.pitch % 12) for n in got.notes} & {(spans[1].start, bass)}
        assert (bool(given), outside(spans, got.notes)) == (gives and stroke != "muted snare", []), before


@pytest.mark.parametrize("ppq", [960, 100])
@pytest.mark.parametrize("stroke", ["kick", "snare with notes"])
@pytest.mark.parametrize("kind", ["after a rest", "first", "a change"])
def test_a_stroke_in_the_rest_after_a_chord_a_32nd_long_gives_the_chord_after_that_rest_its_note(ppq, stroke, kind):
    """Am lasts a 32nd, after a rest, first or on a change from C, and F comes back after a 32nd of rest: a stroke at
    Am's end, at velocity 111, is in that rest, a 32nd from both starts. It is not played on Am, which after a rest
    gets no note, and first or on a change its bass note at a velocity of its own; it gives F its bass note at F's
    start, at its own velocity."""
    window = ppq // 8
    am = {"after a rest": window, "first": 0, "a change": 4 * window}[kind]
    spans = [Span(0, am, parse_chord("C"))] if kind == "a change" else []
    spans += [Span(am, am + window, parse_chord("Am")), Span(am + 2 * window, am + 3 * window, parse_chord("F")),
              Span(am + 8 * window, am + 12 * window, parse_chord("C"))]
    stroke_at = [(am + window, 111)]
    got = bass_line(stroke_at if stroke == "kick" else [], [], spans, ppq, seed=1, approach=0,
                    snare_hits=stroke_at if stroke == "snare with notes" else None)
    before = ([(0, 0)] if kind == "a change" else []) + ([] if kind == "after a rest" else [(am, 9)])
    assert [(n.tick, n.pitch % 12) for n in got.notes] == [*before, (am + 2 * window, 5)]
    assert [n.velocity == 111 for n in got.notes] == [False] * len(before) + [True]
