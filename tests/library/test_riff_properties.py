"""`riff_claims`' sentences checked over generated pools, riffs, tempos and meters, on the notes the phrase writes."""

import random
from collections import Counter
from fractions import Fraction
from functools import partial
from itertools import product

from doc_sentences import holds, section
from riff_claims import (A_BEAT, A_FILE, A_MISS, BY_MISSES, CHANGE, IN_ORDER, THE_PHRASE, TWO_FOUR, TWO_FOUR_CHANGE, TWO_FOUR_DOC, WHOLE, KIT, MOST, MOST_KEEPING, STEPS, a_beat, at_most, backbeat,
                         in_order, is_whole_beat, keeps_time, riff_onsets, said, score, struck)

from groovebin.events import Note
from groovebin.library.generate import TIMING, Bar, Pool, carried, families, onsets, phrase, phrase_song
from groovebin.library.groove import sidesticks
from groovebin.library.pattern import SIXTEENTH
from groovebin.library.beat import is_beat
from groovebin.library.riff import fit, parse_lane, pick_riff, riff_bars
from groovebin.maps import drum_map
from groovebin.midi import read, write
from groovebin.timing import MeterMap

TAGS = (None, 60.0, 90.0, 120.0, 180.0, 240.0)
BPMS = (None, 80.0, 120.0, 215.0)
EARLY = 20       # ticks ahead of a bar line: rounds onto it, and still does moved by the phrase's timing
EDGES = ("strokes at the limit", "strokes over", "timekeeping at the limit", "timekeeping over", "two timekeeping",
         "one timekeeping", "no kick", "a kick only onto the next line", "no backbeat", "a tom")


def built(key, index, count, notes, sig, tempo):
    kick_snare, side = families(KIT), sidesticks(KIT)
    held = tuple(sorted((Note(t, 30, 10, p, 90) for t, p in notes), key=lambda n: (n.tick, n.pitch)))
    steps = STEPS[sig]
    return Bar(key, key, index, count, held, onsets(held, steps, kick_snare), tempo, KIT,
               carried(held, steps, (kick_snare[0], kick_snare[1] | side)), onsets(held, steps, (side, frozenset())))


def find(name):
    return drum_map(KIT).find(name)


def most(limit, sig, tempo, otherwise):
    return max(n for n in range(200) if at_most(n, limit, sig, tempo)) if tempo else otherwise


def some_bar(rng, sig, tempo, edge):
    """A bar of notes near a beat, or with ``edge`` at or one past one rail. Strokes onto the next line sit `EARLY`
    ahead of it, every other note at least 25 ticks from a bar line but those on the first step."""
    steps = STEPS[sig]
    span, notes = steps * SIXTEENTH, []
    kicks = set() if edge in ("no kick", "a kick only onto the next line") else {0} | {s for s in range(steps) if rng.random() < 0.15}
    backbeats = [s for s in range(steps) if backbeat(s, sig)]
    if edge == "no backbeat":
        snares = {s for s in range(steps) if s not in backbeats and rng.random() < 0.2}
    else:
        snares = {rng.choice(backbeats)} | {s for s in range(steps) if rng.random() < 0.1}
    side = rng.random() < 0.25
    notes += [(s * SIXTEENTH, find("kick")) for s in kicks]
    notes += [(s * SIXTEENTH, find("sidestick" if side and s in backbeats else "snare")) for s in snares]
    if edge == "a kick only onto the next line" or rng.random() < 0.15:
        notes.append((span - EARLY, find("kick")))
    if rng.random() < 0.15:
        notes.append((span - EARLY, find(rng.choice(("snare", "sidestick")))))
    keep_most = most(MOST_KEEPING, sig, tempo, 8)
    keeping = {"timekeeping at the limit": keep_most, "timekeeping over": keep_most + 1, "two timekeeping": 2,
               "one timekeeping": 1}.get(edge, rng.randint(2, max(2, min(keep_most, 6))))
    kinds = ("hihat closed", "hihat closed", "hihat open", "ride", "cymbal") + ("hihat pedal",) * 2 * (sig == (2, 4))
    hands = [find(rng.choice(kinds)) for _ in range(keeping)]
    notes += [(j * span // keeping, pitch) for j, pitch in enumerate(hands)]
    if sig != (2, 4):      # a pedal keeps time in 2/4 only, so elsewhere it is a stroke the edges do not count
        notes += [(60 + 480 * j, find("hihat pedal")) for j in range(rng.choice((0, 0, 1, 2)))]
    if edge == "a tom":
        notes.append((rng.randrange(steps) * SIXTEENTH, find("tom")))
    target = {"strokes at the limit": most(MOST, sig, tempo, 30), "strokes over": most(MOST, sig, tempo, 30) + 1}.get(edge)
    if target is not None:
        notes += [(30 + 60 * j, find("tambourine")) for j in range(max(target - len(notes), 0))]
    return notes


def typed(rng, bars, steps):
    """A lane of ``bars`` bars of ``steps``: runs of silence and notes of 1 to 4 steps."""
    cells = ""
    while len(cells) < bars * steps:
        cells += "." * rng.choice((0, 0, 1, 2, 3, 9)) + ("x" + "-" * rng.choice((0, 1, 1, 3)))
    return "|".join(cells[:bars * steps][k:k + steps] for k in range(0, bars * steps, steps))


def drawn_lane(rng, patterns, sig, bars):
    """A riff whose bars are the kicks and snares of bars of the pool, a first bar of a pattern or the bar after the
    one before, each drawn at random."""
    bar, out = None, []
    for _ in range(bars):
        if bar is None or rng.random() < 0.5:
            bar = rng.choice(list(patterns.values()))[0]
        else:
            bar = patterns[bar.key][(bar.index + 1) % bar.count]
        kick, snare = struck(bar.notes, sig)
        out.append("".join("x" if s in kick | snare else "." for s in range(STEPS[sig])))
    return "|".join(out)


def cases(count, *, most_bars=4):
    """Pools of 1 to 6 patterns of 1 to 4 bars in 2/4, 4/4 and 6/8, half their bars at or one past a rail, each
    pattern tagged or not; a riff typed at random, a tempo or none, fills, and a seed."""
    for case in range(count):
        rng = random.Random(case)
        sig, bpm = rng.choice(list(STEPS)), rng.choice(BPMS)
        patterns = {}
        for p in range(rng.randint(1, 6)):
            tag, length = rng.choice(TAGS), rng.randint(1, 4)
            edges = [rng.choice(EDGES) if rng.random() < 0.5 else None for _ in range(length)]
            read_at = bpm if bpm is not None else tag
            patterns[f"p{p}"] = tuple(built(f"p{p}", i, length, some_bar(rng, sig, read_at, e), sig, tag)
                                      for i, e in enumerate(edges))
        fills = []
        for f in range(rng.randint(1, 3)):
            tag = rng.choice(TAGS)
            read_at = bpm if bpm is not None else tag
            edge = rng.choice(("strokes at the limit", "strokes over", "a tom", None))
            fills.append(built(f"fill {f}", 0, 1, some_bar(rng, sig, read_at, edge), sig, tag))
        bars, lane = rng.randint(1, most_bars), ""
        while "x" not in lane:
            lane = (typed(rng, rng.randint(1, bars + 1), STEPS[sig]) if rng.random() < 0.5
                    else drawn_lane(rng, patterns, sig, rng.randint(1, bars)))
        yield case, Pool(sig, patterns, tuple(fills), 0), lane, bars, bpm, rng


def write_phrase(drums, lane, bars, bpm, seed, fills):
    riff = parse_lane(lane, drums.sig)
    ph = phrase(drums, bars=bars, seed=seed, fills=fills, pick=partial(pick_riff, riff=riff, bpm=bpm))
    return ph, read(write(phrase_song(ph))).tracks[1].notes


def cut(notes, sig, bars):
    """The notes read back, a bar each: a note belongs to the bar its start falls in, give or take the phrase's
    timing."""
    span = STEPS[sig] * SIXTEENTH
    out = [[] for _ in range(bars)]
    for n in notes:
        out[min((n.tick + TIMING) // span, bars - 1)].append(Note(n.tick - (n.tick + TIMING) // span * span, n.length,
                                                                   n.channel, n.pitch, n.velocity))
    return out


def refused(drums, bpm, fills):
    groove_ok = any(is_whole_beat(bars, drums.sig, bpm) for bars in drums.patterns.values())
    fill_ok = any(at_most(len(f.notes), MOST, drums.sig, bpm if bpm is not None else f.tempo) for f in drums.fills)
    return not groove_ok or fills and not fill_ok


def test_every_groove_bar_written_is_a_beat():
    reached = Counter()
    for case, drums, lane, bars, bpm, rng in cases(500):
        fills = rng.random() < 0.5
        bars += 4 * fills
        try:
            ph, back = write_phrase(drums, lane, bars, bpm, case % 4, fills)
        except ValueError:
            assert refused(drums, bpm, fills), case
            reached["refused"] += 1
            continue
        written = cut(back, drums.sig, bars)
        for k, (p, notes) in enumerate(zip(ph.picks, written, strict=True)):
            tempo = bpm if bpm is not None else p.bar.tempo
            if p.fill:
                assert at_most(len(notes), MOST, drums.sig, tempo), (case, k)
                reached["a fill"] += 1
                continue
            assert a_beat(notes, drums.sig, tempo, written[k - 1] if k else ()), (case, k)
            assert a_beat(notes, drums.sig, tempo), (case, k)    # its own kick, nothing played onto its line
            reached[f"{drums.sig} at {bpm}"] += 1
            if drums.sig == (2, 4):
                _, snare = struck(notes, drums.sig)
                reached["2/4 with no snare on beat 2"] += 4 not in snare
                reached["2/4 short of two without its pedal"] += sum(keeps_time(n.pitch, (4, 4)) for n in notes) < 2
        assert not refused(drums, bpm, fills), case
        for bars_ in drums.patterns.values():
            for b in bars_:
                tempo = bpm if bpm is not None else b.tempo
                if tempo is None:
                    continue
                strokes, keeping = len(b.notes), sum(keeps_time(n.pitch, drums.sig) for n in b.notes)
                reached["strokes at the limit"] += strokes == most(MOST, drums.sig, tempo, 0)
                reached["strokes over"] += strokes == most(MOST, drums.sig, tempo, 0) + 1
                reached["timekeeping at the limit"] += keeping == most(MOST_KEEPING, drums.sig, tempo, 0)
                reached["timekeeping over"] += keeping == most(MOST_KEEPING, drums.sig, tempo, 0) + 1
    print(sorted(reached.items()))
    assert min(reached.values()) >= 10, reached
    assert len(reached) == 4 + len(STEPS) * len(BPMS) + 2 + 2, reached
    assert said(A_BEAT, TWO_FOUR) and holds(is_beat.__doc__ or "", TWO_FOUR_DOC)
    assert holds(section("CHANGELOG.md", "## [0.16.0]", r"\n## \["), TWO_FOUR_CHANGE)


def test_every_pattern_picked_is_a_beat_in_every_bar_and_is_entered_at_its_first_bar_and_played_in_order():
    seen = Counter()
    for case, drums, lane, bars, bpm, rng in cases(500, most_bars=8):
        fills = rng.random() < 0.5
        if refused(drums, bpm, fills):
            continue
        got = pick_riff(drums, bars, random.Random(case), fills=fills, riff=parse_lane(lane, drums.sig), bpm=bpm)
        grooves = [p.replaces or p.bar for p in got]
        for b in grooves:
            assert is_whole_beat(drums.patterns[b.key], drums.sig, bpm), case
        assert grooves[0].index == 0, case
        for a, b in zip(grooves, grooves[1:], strict=False):
            assert b.index == 0 or (b.key == a.key and b.index == a.index + 1), case
            seen["looped"] += b.key == a.key and b.index == 0 and a.index == a.count - 1 and a.count > 1
            seen["changed"] += b.key != a.key
        seen["left out"] += any(not is_whole_beat(bars_, drums.sig, bpm) for bars_ in drums.patterns.values())
    assert min(seen.values()) >= 20, seen
    assert said(WHOLE, IN_ORDER)


def test_no_sequence_of_beats_costs_less_than_the_picks():
    seen = Counter()
    for case, drums, lane, bars, bpm, _ in cases(1000):
        if refused(drums, bpm, False):
            continue
        beats = Pool(drums.sig, {k: v for k, v in drums.patterns.items() if is_whole_beat(v, drums.sig, bpm)}, (), 0)
        wanted = riff_onsets(lane, bars)
        best = min(score(seq, drums.sig, wanted) for seq in in_order(beats, bars))
        picked = pick_riff(drums, bars, random.Random(case), riff=parse_lane(lane, drums.sig), bpm=bpm)
        got = [p.bar for p in picked]
        assert score(got, drums.sig, wanted) == best, case
        counted = fit(drums, picked, parse_lane(lane, drums.sig), bpm)
        assert counted.misses + CHANGE * counted.changes == best, case
        seen["a change"] += any(a.key != b.key for a, b in zip(got, got[1:], strict=False))
        seen["a miss"] += best > 0
        seen["a stroke onto a line"] += any(b.carried for b in got)
        seen["no miss"] += best == 0
    assert min(seen.values()) >= 20, seen
    assert said(BY_MISSES, A_MISS, THE_PHRASE)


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
