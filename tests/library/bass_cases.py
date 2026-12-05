"""Generated charts and lines for the bass rules' property tests, and the documentation they pin."""

import random

from doc_sentences import CHANGELOG_0_11_0, holds, section

from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_rules import bass_line
from groovebin.timing import MeterMap

PPQ, WINDOW = 960, 120
NAMES = ("Am", "F", "C", "G", "E5", "D5", "C/G", "A5", "-", "-", "N.C.")


def case(number, names=NAMES):
    """A chart of one to four bars, its spans, and humanised kicks and snares, in 4/4, 3/4 or 6/8."""
    rng = random.Random(number)
    num, den = rng.choice(((4, 4), (4, 4), (3, 4), (6, 8)))
    meters, bar = MeterMap(PPQ, ((0, num, den),)), PPQ * 4 * num // den
    bars = rng.randint(1, 4)
    text = "| " + " | ".join(" ".join(rng.choice(names) for _ in range(rng.choice((1, 1, 2, 2, 4, 8, 16))))
                             for _ in range(bars)) + " |"
    spans = chart_spans(chart(text, rests=True), meters, bars)
    grid = rng.choice((480, 240))
    kicks, snares = ([(max(t + rng.randint(-40, 40), 0), rng.randint(60, 120)) for t in range(0, bars * bar, grid)
                      if rng.random() < share] for share in (0.45, 0.3))
    return rng, spans, kicks, snares


CASES = [n for n in range(500) if case(n)[1]][:400]   # the first 400 whose chart holds a chord


def line(spans, kicks, snares, seed, *, on=False, **options):
    return bass_line(kicks, [t for t, _v in snares], spans, PPQ, seed=seed, snare_hits=snares if on else None, **options)


def span_at(spans, tick):
    return next((s for s in spans if s.start <= tick < s.end), None)


def run_start(spans, tick):
    """Where the unbroken stretch of chords holding ``tick`` begins."""
    start, last = None, None
    for s in spans:
        if s.start != last:
            start = s.start
        last = s.end
        if s.start <= tick < s.end:
            return start
    return None


def after_rests(spans):
    return [s for before, s in zip([None, *spans], spans, strict=False) if (before.end if before else 0) != s.start]


def first_note_wrong(spans, notes):
    """The chords after a rest whose first note, or if they have none the first in the chords straight after them that
    keep their bass note, is not that bass note."""
    wrong = []
    for s in after_rests(spans):
        kept = s.end
        for b in spans[spans.index(s) + 1:]:
            if b.start != kept or b.chord.lowest != s.chord.lowest:
                break
            kept = b.end
        first = min((n for n in notes if s.start <= n.tick < s.end), key=lambda n: n.tick, default=None) or min(
            (n for n in notes if s.end <= n.tick < kept), key=lambda n: n.tick, default=None)
        if first is not None and first.pitch % 12 != s.chord.lowest:
            wrong.append((s.start, first))
    return wrong


SECTIONS = {"docs/usage.md": ("### groovebin bass\n",), "CHANGELOG.md": CHANGELOG_0_11_0[1:], "docs/api.md": ("## Bass\n",)}


def says(where, sentence, beside=None):
    """Whether ``sentence`` is a whole sentence of the ``bass_line`` docstring, of the usage page's ``bass`` section,
    of the CHANGELOG's 0.11.0 section or of the api page's Bass section (``doc_sentences.holds``)."""
    text = (bass_line.__doc__ or "") if where == "bass_line" else section(where, *SECTIONS[where])
    return holds(text, sentence, beside)


def run_ends(spans):
    """Where each run of touching chords ends: where a rest starts, and the last chord's end."""
    ends, last = set(), None
    for s in spans:
        if last is not None and s.start != last:
            ends.add(last)
        last = s.end
    return ends | {last}
