"""The rule `generate --follow` picks by, in the sentences the usage page states it in, each beside its predicate.
Every predicate is written from its sentence, not from the code."""

from doc_sentences import holds, section

from groovebin.library.pattern import SIXTEENTH
from groovebin.maps import drum_map

A_BEAT = ("A picked groove bar plays at most 13.1 strokes a second, at most 5.4 of them timekeeping (the hi-hat but not its "
          "pedal, the ride and the cymbals), and has a kick, a snare or sidestick on a beat after the first, two "
          "timekeeping strokes or more and no tom.")
TWO_FOUR = ("In 2/4 the snare or sidestick may fall on any eighth after the first, and the hi-hat's pedal is a "
            "timekeeping stroke too.")
TWO_FOUR_DOC = "In 2/4 the snare or sidestick may be on any eighth after the first, and the hi-hat's pedal is a timekeeping note too."
TWO_FOUR_CHANGE = ("`generate --follow` picks beats in 2/4: there a snare or sidestick on any eighth after the first is a "
                   "backbeat, and the hi-hat's pedal is a timekeeping stroke.")
WHOLE = "A pattern is picked only if every bar of it is a beat."
IN_ORDER = "A phrase enters a pattern at its first bar and plays its bars in order, the last followed by the first."
A_MISS = ("A miss is a sixteenth with a kick or a snare where no riff note starts, or a riff note that starts with "
          "neither; a bar where no riff note starts has none.")
BY_MISSES = "`--follow` picks by misses unless `--follow-kick` is given without `--follow-hands`."
UNEDITED = ("Without `--follow-kick` no bar is edited to fit: the listing gives the misses, the changes of pattern and how many of "
            "the pool's patterns are a beat at the riff's tempo, or at their own.")
THE_PHRASE = "The phrase is then the sequence of beats with the fewest misses, a change of pattern counting as 3."
A_STROKE = ("A kick or a snare counts on the sixteenth nearest its start, so one played just ahead of a bar line counts in "
            "the bar after it, not its own; a sidestick counts as a snare.")
A_FILE = ("A file's riff runs from bar 1 to the bar its last note starts in, or to the next bar where that start rounds "
          "onto the bar line, and is refused where the meter changes inside it.")

MOST, MOST_KEEPING, LEAST_KEEPING, CHANGE = 13.1, 5.4, 2, 3
STEPS = {(2, 4): 8, (4, 4): 16, (6, 8): 12}
A_BEAT_STEPS = {(2, 4): 4, (4, 4): 4, (6, 8): 6}       # a beat is a quarter, a dotted quarter in 6/8
QUARTERS = {(2, 4): 2, (4, 4): 4, (6, 8): 3}
KIT = "gm"


def said(*sentences):
    text = section("docs/usage.md", "### groovebin generate")
    return all(holds(text, sentence) for sentence in sentences)


def term(pitch):
    return drum_map(KIT).term(pitch) or ""


def first_word(pitch):
    return term(pitch).split()[:1]


def keeps_time(pitch, sig):
    """`A_BEAT`'s timekeeping: the hi-hat but not its pedal, the ride and the cymbals; `TWO_FOUR`'s pedal in 2/4."""
    pedal = term(pitch).startswith("hihat pedal")
    return first_word(pitch) in (["hihat"], ["ride"], ["cymbal"]) and (not pedal or sig == (2, 4))


def backbeat(step, sig):
    """`A_BEAT`'s "a beat after the first", or `TWO_FOUR`'s "any eighth after the first" in 2/4: two sixteenths."""
    beat = 2 if sig == (2, 4) else A_BEAT_STEPS[sig]
    return step > 0 and step % beat == 0


def seconds(sig, tempo):
    return QUARTERS[sig] * 60 / tempo


def at_most(count, limit, sig, tempo):
    return tempo is None or count / seconds(sig, tempo) <= limit


def struck(notes, sig, before=()):
    """The kick and the snare steps of a bar's ``notes``, each on the sixteenth nearest its start, with what ``before``
    plays onto its line on the first; a sidestick is a snare."""
    steps, kick, snare = STEPS[sig], set(), set()
    for bar, which in ((before, "before"), (notes, "own")):
        for n in bar:
            step = (n.tick + SIXTEENTH // 2) // SIXTEENTH
            here = step < steps if which == "own" else step >= steps
            if here and first_word(n.pitch) == ["kick"]:
                kick.add(step % steps)
            elif here and first_word(n.pitch) in (["snare"], ["sidestick"]):
                snare.add(step % steps)
    return kick, snare


def a_beat(notes, sig, tempo, before=()):
    """`A_BEAT`, and `TWO_FOUR` in 2/4, of a bar's ``notes`` at ``tempo`` (none: the rates hold), with ``before`` the
    notes of the bar before."""
    kick, snare = struck(notes, sig, before)
    keeping = sum(keeps_time(n.pitch, sig) for n in notes)
    return (at_most(len(notes), MOST, sig, tempo) and at_most(keeping, MOST_KEEPING, sig, tempo)
            and bool(kick) and any(backbeat(s, sig) for s in snare) and keeping >= LEAST_KEEPING
            and not any(first_word(n.pitch) == ["tom"] for n in notes))


def is_whole_beat(bars, sig, bpm):
    """`WHOLE`: every bar of the pattern a beat at the riff's tempo, else at the pattern's own, whatever comes before
    it (`IN_ORDER` enters a first bar after another pattern, and a fill can stand in for the bar before any)."""
    return all(a_beat(b.notes, sig, bpm if bpm is not None else b.tempo) for b in bars)


def misses(kick, snare, onsets_):
    """`A_MISS`."""
    return len((kick | snare) ^ onsets_) if onsets_ else 0


def riff_onsets(lane, bars):
    one = lane.split("|")
    return [{s for s, c in enumerate(one[k % len(one)]) if c == "x"} for k in range(bars)]


def score(seq, sig, wanted):
    """`THE_PHRASE`: misses, each bar heard with what the bar before it in the phrase plays onto its line, and 3 for
    each bar that is not the one after the bar before it in its own pattern."""
    total = 0
    for k, bar in enumerate(seq):
        before = seq[k - 1] if k else None
        total += misses(*struck(bar.notes, sig, before.notes if before else ()), wanted[k])
        total += CHANGE * (k > 0 and not (before.key == bar.key and bar.index == (before.index + 1) % bar.count))
    return total


def in_order(pool, bars):
    """Every sequence `IN_ORDER` allows: a pattern entered at its first bar, then its next bar or another first bar."""
    firsts = [b[0] for b in pool.patterns.values()]

    def grow(seq):
        if len(seq) == bars:
            yield seq
            return
        last = seq[-1]
        nexts = {id(b): b for b in (pool.patterns[last.key][(last.index + 1) % last.count], *firsts)}
        for b in nexts.values():
            yield from grow([*seq, b])
    for first in firsts:
        yield from grow([first])

