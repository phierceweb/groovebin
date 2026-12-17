"""The riff rule in the usage page's own words, over generated pools and riffs: each sentence beside what checks it."""

import random
import re
from fractions import Fraction
from itertools import product

from doc_sentences import holds, section
from riff_cases import picks, pool

from groovebin.events import Note
from groovebin.library.riff import fit, parse_lane, riff_bars
from groovebin.timing import MeterMap

A_REST = ("A rest is silence in the riff for an eighth note or longer, counted across bar lines; the time before its first "
          "bar and after its last is silent.")
AN_ENTRY = "An entry is a riff note that starts where a rest ends."
A_CONFLICT = ("A conflict is a kick in a rest, a snare in a rest, or an entry with neither a kick nor a snare on its "
              "sixteenth.")
SILENT = ("A bar the riff is silent all through asks nothing: it has no conflict, and is not counted as a bar with a "
          "rest.")
THE_PHRASE = ("The phrase is the sequence of bars with the fewest conflicts, where a change of pattern, as `--rhythm` "
              "counts one, adds one.")
EQUALS = ("Of equal sequences it is the one that enters the fewest patterns past their first bar, and then the seed's.")
A_STROKE = ("A kick or a snare counts on the sixteenth nearest its start, so one played just ahead of a bar line counts in "
            "the bar after it, not its own; a sidestick counts as a snare.")
A_FILL = ("With `--fills`, every fourth bar is the fill that leaves the phrase the fewest conflicts, and of those the one "
          "nearest the groove bar it replaces; the groove bars are those picked without `--fills`.")
A_MISS = ("A miss is a sixteenth with a kick or a snare where no riff note starts, or a riff note that starts with neither; "
          "a bar where no riff note starts has none.")
A_STRIKE = ("Of the sequences with the fewest conflicts and changes of pattern, added up, `--strike` takes the one with the "
            "fewest misses, before any other tie is broken, and so too of the fills that leave the fewest conflicts.")
A_FILE = ("A file's riff runs from bar 1 to the bar its last note starts in, or to the next bar where that start rounds "
          "onto the bar line, and is refused where the meter changes inside it.")


STEPS = 8
TWO = (2, 4)


def said(*sentences):
    text = section("docs/usage.md", "### groovebin generate")
    return all(holds(text, sentence) for sentence in sentences)



def typed(rng, bars, steps=STEPS):
    """A lane of ``bars`` bars of ``steps``: runs of silence and notes of 1 to 4 steps, with a bar of silence now and
    then in 2/4."""
    cells = ""
    while len(cells) < bars * steps:
        cells += "." * rng.choice((0, 0, 1, 2, 3, 9)) + ("x" + "-" * rng.choice((0, 1, 1, 3)))
    return "|".join(cells[:bars * steps][k:k + steps] for k in range(0, bars * steps, steps))


def truth(lane, bars, steps=STEPS):
    """Per bar of ``steps``, read off the typed cells: its rest steps, its entries and its onsets, as sets."""
    one = lane.split("|")
    cells = "".join(one[k % len(one)] for k in range(bars))
    padded = f"..{cells}.."
    rest = {i - 2 for m in re.finditer(r"\.\.+", padded) for i in range(*m.span())}
    out = []
    for k in range(bars):
        here = range(k * steps, (k + 1) * steps)
        silent = all(cells[i] == "." for i in here)
        out.append((set() if silent else {i % steps for i in here if i in rest},
                    {i % steps for i in here if cells[i] == "x" and i - 1 in rest},
                    {i % steps for i in here if cells[i] == "x"}))
    return out


def heard(seq, played):
    """Per bar, the kick and the snare steps heard: each bar's strokes laid from its own line, as ``played`` gives them
    for the bar's key and index (kick, snare, sidestick, the last heard as a snare), one at step `STEPS` falling on the
    next bar's first step and past the last bar nowhere."""
    out = [(set(), set()) for _ in seq]
    for k, bar in enumerate(seq):
        for voice, lane in enumerate(played[bar.key, bar.index]):
            for at in (k * STEPS + s for s in lane):
                if at < len(seq) * STEPS:
                    out[at // STEPS][min(voice, 1)].add(at % STEPS)
    return out


def counts(seq, wanted, played):
    """Each bar's (conflicts, misses)."""
    return [(len(kick & rests) + len(snare & rests) + len(entries - kick - snare), len((kick | snare) ^ onsets) if onsets else 0)
            for (kick, snare), (rests, entries, onsets) in zip(heard(seq, played), wanted, strict=True)]


def score(seq, wanted, played):
    """(conflicts and changes of pattern, misses, patterns entered past their first bar)."""
    cost, missed = (sum(each) for each in zip(*counts(seq, wanted, played), strict=True))
    late = 0
    for k, bar in enumerate(seq):
        before = seq[k - 1] if k else None
        follows = before is not None and before.key == bar.key and bar.index == (before.index + 1) % bar.count
        cost += k > 0 and not follows
        late += not follows and bar.index != 0
    return cost, missed, late


def some_bar(rng, sparse, onto, side):
    """Kick steps, snare steps and, in one bar in three with ``side``, sidestick steps; with ``onto``, any may also be
    played onto the next bar's line."""
    return tuple(tuple(s for s in range(STEPS) if rng.random() < sparse) + (STEPS,) * (rng.random() < onto)
                 for _ in range(3 if side and rng.random() < 1 / 3 else 2))


def cases(count):
    """Half the pools have no bar that plays onto the next line, and half no sidestick."""
    for case in range(count):
        rng = random.Random(case)
        sparse, onto, side = rng.choice((0.15, 0.35)), rng.choice((0, 0.4)), rng.random() < 0.5
        patterns = {f"p{p}": [some_bar(rng, sparse, onto, side) for _ in range(rng.randint(1, 3))] for p in range(rng.randint(1, 3))}
        fills = [some_bar(rng, sparse, onto, side) for _ in range(rng.randint(1, 4))]
        played = {(key, i): bar for key, bars in patterns.items() for i, bar in enumerate(bars)}
        played |= {(f"fill {i}", 0): bar for i, bar in enumerate(fills)}
        length = rng.randint(1, 4)
        yield case, pool(patterns, fills, TWO), typed(rng, rng.randint(1, length + 1)), length, played


def blind(played):
    """``played`` with no stroke onto a next line."""
    return {key: tuple(tuple(s for s in lane if s < STEPS) for lane in bar) for key, bar in played.items()}


def no_sidestick(played):
    return {key: bar[:2] for key, bar in played.items()}


def test_no_sequence_of_the_pools_bars_costs_less_than_the_picks():
    """With --strike too, whose misses are compared only where the cost is equal."""
    assert said(A_REST, AN_ENTRY, A_CONFLICT, SILENT, THE_PHRASE, EQUALS, A_MISS, A_STRIKE)
    strike_mattered = changed = conflicted = onto_counted = onto_avoided = side_counted = side_avoided = 0
    for case, drums, lane, bars, played in cases(800):
        if "x" not in lane:
            continue
        wanted = truth(lane, bars)
        every = [score(seq, wanted, played) for seq in product(drums.bars, repeat=bars)]
        plain, strike = ([p.bar for p in picks(drums, lane, bars, case, strike=on)] for on in (False, True))
        assert score(plain, wanted, played)[::2] == min((cost, late) for cost, _, late in every), case
        assert score(strike, wanted, played) == min(every), case
        assert score(strike, wanted, played)[0] == score(plain, wanted, played)[0], case
        strike_mattered += score(strike, wanted, played)[1] < score(plain, wanted, played)[1]
        changed += any(a.key != b.key for a, b in zip(plain, plain[1:], strict=False))
        conflicted += score(plain, wanted, played)[0] > 0
        unseen = min(product(drums.bars, repeat=bars), key=lambda seq: score(seq, wanted, blind(played)))
        onto_counted += score(unseen, wanted, played)[0] != score(unseen, wanted, blind(played))[0]
        onto_avoided += score(unseen, wanted, played)[0] > score(plain, wanted, played)[0]
        unheard = min(product(drums.bars, repeat=bars), key=lambda seq: score(seq, wanted, no_sidestick(played)))
        side_counted += score(unheard, wanted, played)[0] != score(unheard, wanted, no_sidestick(played))[0]
        side_avoided += score(unheard, wanted, played)[0] > score(plain, wanted, played)[0]
    assert min(strike_mattered, changed, conflicted, onto_counted, onto_avoided, side_counted, side_avoided) >= 20


def fill_rank(fill, k, got, wanted, played, strike):
    """With ``fill`` as bar ``k`` of the phrase: the phrase's conflicts, its misses with ``strike``, and the fill's
    steps inside its bar from the bar it replaces."""
    written = [fill if at == k else p.bar for at, p in enumerate(got)]
    cost, missed = (sum(each) for each in zip(*counts(written, wanted, played), strict=True))
    (kick, snare), (its_kick, its_snare) = (blind(played)[b.key, b.index][:2] for b in (fill, got[k].replaces))
    return cost, missed if strike else 0, len(set(kick) ^ set(its_kick)) + len(set(snare) ^ set(its_snare))


def test_each_fill_has_the_fewest_conflicts_and_the_groove_is_the_one_picked_without_fills():
    assert said(A_FILL, A_STRIKE)
    chosen_by = {"conflicts": 0, "misses": 0, "nearness": 0, "the next bar's conflicts": 0}
    for case, drums, lane, _, played in cases(150):
        if "x" not in lane:
            continue
        for strike in (False, True):
            got = picks(drums, lane, 8, case, fills=True, strike=strike)
            wanted = truth(lane, 8)
            assert [p.replaces or p.bar for p in got] == [p.bar for p in picks(drums, lane, 8, case, strike=strike)], case
            for k in (3, 7):
                ranks = sorted(fill_rank(f, k, got, wanted, played, strike) for f in drums.fills)
                assert fill_rank(got[k].bar, k, got, wanted, played, strike) == ranks[0], case
                unseen = sorted(fill_rank(f, k, got, wanted, blind(played), strike) for f in drums.fills)
                chosen_by["the next bar's conflicts"] += (ranks[0][0] - ranks[-1][0]) != (unseen[0][0] - unseen[-1][0])
                if len(ranks) > 1:
                    chosen_by["conflicts"] += ranks[0][0] < ranks[1][0]
                    chosen_by["misses"] += ranks[0][0] == ranks[1][0] and ranks[0][1] < ranks[1][1]
                    chosen_by["nearness"] += ranks[0][:2] == ranks[1][:2] and ranks[0][2] < ranks[1][2]
    assert min(chosen_by.values()) >= 10, chosen_by


def test_the_same_pool_riff_seed_and_options_give_the_same_picks_and_the_counts_are_the_rules():
    for case, drums, lane, bars, played in cases(300):
        if "x" not in lane:
            continue
        bars += 4 * (case // 2 % 2)
        options = {"fills": case % 2 == 0, "strike": case % 3 == 0}
        got = picks(drums, lane, bars, case, **options)
        assert got == picks(drums, lane, bars, case, **options)
        wanted, counted = truth(lane, bars), fit(drums, got, parse_lane(lane, TWO))
        each = counts([p.bar for p in got], wanted, played)
        assert [b.total for b in counted.bars] == [conflicts for conflicts, _ in each], case
        assert counted.misses == sum(missed for _, missed in each), case
        assert (counted.rests, counted.entries) == (sum(bool(w[0]) for w in wanted), sum(len(w[1]) for w in wanted)), case
        assert [p.distance for p in got if not p.fill] == [c for (c, _), p in zip(each, got, strict=True) if not p.fill], case


def test_a_files_riff_ends_in_the_bar_its_last_note_starts_in_or_the_next_where_the_start_rounds_onto_the_line():
    """Last notes a tick either side of half a sixteenth before a bar line, and on it, at PPQs a sixteenth divides and
    one it does not; the last to start is not the last given, nor the last to end."""
    rng, seen = random.Random(5), {True: 0, False: 0}
    for ppq, (num, den), bar in product((96, 480, 50), ((4, 4), (3, 4), (6, 8)), (1, 2, 3)):
        line = Fraction(bar * num * 4 * ppq, den)
        for back in (0, 1, ppq // 8 - 1, ppq // 8, ppq // 8 + 1, ppq // 4, ppq):
            last = int(line) - back
            rounds = line - last <= Fraction(ppq, 8)
            notes = [Note(last, 1, 1, 40, 90), Note(rng.randrange(last), 20 * ppq, 1, 40, 90)]
            assert len(riff_bars(notes, MeterMap(ppq, ((0, num, den),)))) == bar + rounds, (ppq, num, den, bar, back)
            seen[rounds] += 1
    assert min(seen.values()) > 50 and said(A_FILE), seen
