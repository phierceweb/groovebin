"""`kick_claims`' sentences checked over generated pools and riffs, on the notes the phrase writes to a file."""

import random
from collections import Counter
from dataclasses import replace
from math import log2

from kick_claims import (BACK, BACK_EIGHTHS, SENTENCES, STEPS, a_figure, asked, between, cost, cymbals, firm, laid, nearest, off, own,
                         strums, unsaid, word)
from riff_claims import MOST, at_most, is_whole_beat

from groovebin.events import Note
from groovebin.library.generate import Bar, Pool, carried, families, onsets, phrase_song
from groovebin.library.groove import sidesticks
from groovebin.library.riff_kick import kick_phrase, riff_strums
from groovebin.maps import drum_map
from groovebin.midi import read, write
from groovebin.song import merged
from groovebin.timing import MeterMap

FOUR, STEP, SPAN = (4, 4), 240, 3840
KIT = drum_map("gm")
KICK, SNARE, SIDESTICK, TOM = (KIT.find(w) for w in ("kick", "snare", "sidestick", "tom"))
CYMBALS = [KIT.find(f"cymbal {k}") for k in (1, 2, 3, 4)]
HANDS = [KIT.find(w) for w in ("hihat closed", "hihat open", "ride", "cymbal")]
EARLY = 20       # ticks ahead of a bar line: rounds onto it, and still does moved by the phrase's timing
REACHED = (
    "asked for: another note", "asked for: none before", "asked for: louder", "asked for: another note and none before",
    "asked for: another note and louder", "asked for: none before and louder",
    "asked for: another note and none before and louder", "a reason in the eighth of 2 or 4", "louder but for the next",
    "another note, read round", "refused", "a figure", "no figure", "the hands' own kick", "nothing asked for, filled",
    "a figure's kick left out after one asked for", "a figure's kick left out, read round", "figures level, the tempo apart",
    "level after the tempo", "hands level, the tempo apart", "hands level after the tempo", "hands from another beat",
    "a kick onto the phrase's end", "a kick raised", "every kick under 64", "over 13.1 strokes", "a longer phrase",
    "a shorter phrase", "a riff off the grid", "every crash kept", "every crash kept, just",
    "one sixteenth short of every crash kept", "short of it with as many strokes", "a crash stays on 2 or 4",
    "a crash stays on a kick asked for", "a crash goes from a kick filled in", "a crash goes from the hands' own kick",
    "a crash goes from no kick", "a crash onto the phrase's end stays", "a crash onto the phrase's end goes",
    "a crash goes onto a line inside the phrase", "a figure's kick ahead of a line", "hands with a kick ahead of a line",
    "hands with a snare ahead of a line")


def some_bar(rng, snares):
    """A bar near a beat: each stroke on its sixteenth or up to 100 ticks off it, never within 5 of midway."""
    kicks = {s for s in range(STEPS) if rng.random() < 0.2} | {rng.choice((0, 0, 8, 10))}
    soft = rng.random() < 0.2
    notes = [(s, KICK) for s in kicks] + [(s, rng.choice((SNARE, SNARE, SNARE, SIDESTICK))) for s in snares]
    notes += [(j * STEPS // 5, rng.choice(HANDS)) for j in range(rng.choice((2, 4, 5)))]
    if rng.random() < 0.05:
        notes.append((rng.randrange(STEPS), TOM))
    crashing = rng.choice((0, 0, 0.06, 0.15))
    notes += [(s, p) for s in range(STEPS) if rng.random() < crashing for p in rng.sample(CYMBALS, rng.choice((1, 1, 1, 2)))]
    notes = list(dict.fromkeys(notes))
    struck = [(max(s * STEP + rng.choice((0, 0, rng.randint(-100, 100))), 0), p) for s, p in notes]
    struck += [(SPAN - EARLY, p) for p in (KICK, SNARE, CYMBALS[0]) if rng.random() < 0.12]
    return [Note(t, 30, 10, p, rng.randint(1, 57) if soft and p == KICK else rng.choice((40, 64, 80, 100, 120)))
            for t, p in struck if t < SPAN - EARLY + 1]


def some_pool(rng):
    patterns = {}
    for p in range(rng.randint(1, 6)):
        snares = rng.choice((BACK, BACK, BACK, BACK | {rng.randrange(STEPS)}, {4}))
        count, tempo = rng.choice((1, 1, 2, 3)), rng.choice((None, 60.0, 90.0, 118.0, 118.0, 240.0))
        bars = [some_bar(rng, snares) for _ in range(count)]
        patterns[f"p{p}"] = tuple(built(f"p{p}", i, count, bar, tempo) for i, bar in enumerate(bars))
        if rng.random() < 0.3:       # the same pattern again, so choices come out level
            tempo = rng.choice((tempo, 100.0))
            patterns[f"q{p}"] = tuple(built(f"q{p}", i, count, bar, tempo) for i, bar in enumerate(bars))
    keys = list(patterns)
    rng.shuffle(keys)
    return Pool(FOUR, {key: patterns[key] for key in keys}, (), 0)


def built(key, index, count, notes, tempo):
    kick_snare, side = families("gm"), sidesticks("gm")
    held = tuple(sorted(notes, key=lambda n: (n.tick, n.pitch)))
    return Bar(key, f"id {key}", index, count, held, onsets(held, STEPS, kick_snare), tempo, "gm",
               carried(held, STEPS, (kick_snare[0], kick_snare[1] | side)), onsets(held, STEPS, (side, frozenset())))


def some_riff(rng):
    """The notes of a riff, its PPQ and its bars: one to three voices, on the grid or off it."""
    ppq, bars, loose = rng.choice((50, 96, 480, 960)), rng.randint(1, 3), rng.random() < 0.3
    chance, pitches = rng.choice((0.1, 0.35, 0.6)), rng.choice(((40,), (40, 52), (40, 43, 45, 52)))
    velocities = rng.choice(((90,), (70, 90), (60, 70, 80, 90, 100)))
    notes = []
    for s in range(bars * STEPS):
        for _ in range(rng.choice((1, 1, 2, 3)) if rng.random() < chance else 0):
            tick = s * ppq // 4 + (rng.randint(-ppq // 9, ppq // 9) if loose else 0)
            notes.append(Note(max(tick, 0), 10, 1, rng.choice(pitches), rng.choice(velocities)))
    notes = notes or [Note(0, 10, 1, 40, 90)]
    rng.shuffle(notes)
    return notes, ppq, loose


def tie(pattern, bpm):
    """`LEVEL`'s "nearest the riff's tempo by ratio", half and double alike, no tag as the riff's own."""
    tempo = pattern[0].tempo
    return 0 if bpm is None or tempo is None else round(1000 * abs(log2(tempo / bpm)))


def nearest_beats(beats, scores, bpm):
    """The keys of the ``beats`` with the least of ``scores``, and of those the ones tagged nearest ``bpm``."""
    near = [key for key in beats if scores[key] == min(scores.values())]
    closest = min(tie(beats[key], bpm) for key in near)
    return near, [key for key in near if tie(beats[key], bpm) == closest]


def played_whole(pattern, bars):
    """Every stroke of ``pattern`` over the phrase that is no kick, snare or sidestick, by note and then in time."""
    return sorted((Note(k * SPAN + n.tick, 30, 10, n.pitch, n.velocity) for k in range(bars) for n in pattern[k % len(pattern)].notes
                   if word(n.pitch) not in ("kick", "snare", "sidestick")), key=lambda n: (n.pitch, n.tick))


def ahead(pattern, drum, bars):
    """The downbeats inside the phrase ``pattern`` strikes ``drum`` just ahead of, and not on the line too."""
    early = {(k + 1) * STEPS for k in range(bars - 1) for n in pattern[k % len(pattern)].notes
             if word(n.pitch) == drum and nearest(n.tick, 960) == STEPS}
    return early - {k * STEPS for k in range(bars) for n in pattern[k % len(pattern)].notes
                    if word(n.pitch) == drum and nearest(n.tick, 960) == 0}


def where_crashes_went(whole, picked, wanted, filled, kicks, bars, reached):
    """Counts the cases of `CRASHES` a phrase under `KEEPS_ALL`'s line holds."""
    crashes = [n for n in whole if n.pitch in CYMBALS]
    on = {nearest(n.tick, 960) % (bars * STEPS) for n in crashes}
    if len(on) >= 2 * bars:
        return
    for n in crashes:
        at, stays = nearest(n.tick, 960), n in picked
        step, how = at % (bars * STEPS), "stays" if stays else "goes"
        reached["a crash stays on 2 or 4"] += stays and step % STEPS in BACK
        reached["a crash stays on a kick asked for"] += stays and step in wanted
        reached["a crash goes from a kick filled in"] += not stays and step in filled
        reached["a crash goes from the hands' own kick"] += not stays and not wanted | filled and step in kicks
        reached["a crash goes from no kick"] += not stays and step not in kicks
        reached[f"a crash onto the phrase's end {how}"] += at == bars * STEPS
        reached["a crash goes onto a line inside the phrase"] += not stays and 0 < at < bars * STEPS and at % STEPS == 0 and (
            n.tick % SPAN > SPAN // 2)


def test_every_sentence_is_on_the_usage_page_and_in_the_changelog():
    assert unsaid() == [] and len(SENTENCES) == 25


def test_the_sentences_hold_over_generated_riffs_pools_tempos_and_lengths():
    reached = Counter()
    for case in range(900):
        rng = random.Random(case)
        pool, (notes, ppq, loose), bpm = some_pool(rng), some_riff(rng), rng.choice((None, 90.0, 120.0, 215.0))
        read_in = riff_strums(notes, MeterMap(ppq, ()))
        length = len(read_in)
        struck = strums(notes, ppq)
        assert {k * 8 + s.step // 2: (k * STEPS + s.step, s.note, s.velocity) for k, bar in enumerate(read_in)
                for s in bar} == struck, case
        bars = rng.choice((length, length, 1, length + 1, 5))
        beats = {key: b for key, b in pool.patterns.items() if is_whole_beat(b, FOUR, bpm)}
        try:
            ph, kick = kick_phrase(pool, read_in, bars=bars, seed=case, bpm=bpm)
        except ValueError as refused:
            assert not beats and "is a beat" in str(refused), case
            reached["refused"] += 1
            continue
        reached["a longer phrase"] += bars > length
        reached["a shorter phrase"] += bars < length
        reached["a riff off the grid"] += loose
        wanted = laid(asked(struck, length, reached), length, bars)
        places = laid({at for at, _note, _velocity in struck.values()}, length, bars)

        figures = {key: b for key, b in beats.items() if a_figure(b)}
        filled = set()
        if figures:
            near, closest = nearest_beats(figures, {key: cost(b, places, bars) for key, b in figures.items()}, bpm)
            assert kick.beat.key == min(closest), case
            kicks = own(pool.patterns[kick.beat.key], ("kick",), bars, ahead=True)
            filled = between(kicks, places, wanted, bars)
            gone = {s for s in kicks - filled if s % STEPS not in BACK_EIGHTHS}
            reached["a figure's kick left out after one asked for"] += bool(gone - wanted)
            reached["a figure's kick left out, read round"] += any(s < 2 for s in gone - wanted)
            reached["figures level, the tempo apart"] += len(near) > len(closest)
            reached["a figure's kick ahead of a line"] += bool((filled - wanted) & ahead(pool.patterns[kick.beat.key], "kick", bars))
            reached["level after the tempo"] += len(closest) > 1
        else:
            assert kick.beat is None, case
        reached["a figure" if figures else "no figure"] += 1

        hands = ph.picks[0].bar.key
        near, closest = nearest_beats(beats, {key: off(b, wanted, bars) for key, b in beats.items()}, bpm)
        assert hands in closest, case
        reached["hands level, the tempo apart"] += len(near) > len(closest)
        reached["hands level after the tempo"] += len(closest) > 1
        reached["hands from another beat"] += kick.beat is not None and kick.beat.key != hands
        pattern = pool.patterns[hands]
        for drum in ("kick", "snare"):
            reached[f"hands with a {drum} ahead of a line"] += bool(ahead(pattern, drum, bars))
        assert [p.bar for p in ph.picks] == [pattern[k % len(pattern)] for k in range(bars)], case
        assert not any(p.fill for p in ph.picks) and sum(p.distance for p in ph.picks) == off(pattern, wanted, bars)

        written = merged(read(write(phrase_song(ph)))).notes
        at = {w: Counter(nearest(n.tick, 960) for n in written if word(n.pitch) == w) for w in ("kick", "snare", "sidestick")}
        end = bars * STEPS
        assert set(at["snare"]) == {k * STEPS + s for k in range(bars) for s in BACK} and not at["sidestick"], case
        onto_the_end = any(word(n.pitch) == "kick" and n.tick == SPAN - EARLY for n in pattern[(bars - 1) % len(pattern)].notes)
        if wanted | filled:
            assert set(at["kick"]) == wanted | filled | ({end} if onto_the_end and 0 in wanted | filled else set()), case
            reached["nothing asked for, filled"] += not wanted
        else:
            lines = {(k + 1) * STEPS for k in range(bars)
                     if any(word(n.pitch) == "kick" and nearest(n.tick, 960) == STEPS for n in pattern[k % len(pattern)].notes)}
            assert set(at["kick"]) == own(pattern, ("kick",), bars) | lines, case
            reached["the hands' own kick"] += 1
        reached["a kick onto the phrase's end"] += end in at["kick"]

        velocities = [n.velocity for n in written if word(n.pitch) == "kick"]
        assert firm(velocities), case
        reached["a kick raised"] += velocities.count(min(velocities)) > 1 and min(velocities) >= 64
        reached["every kick under 64"] += max(velocities) < 64

        others = sorted((n for n in written if word(n.pitch) not in at), key=lambda n: (n.pitch, n.tick))
        whole = played_whole(pattern, bars)
        picked = cymbals(whole, wanted, bars, reached)
        for a, b in zip(others, picked, strict=True):
            assert a.pitch == b.pitch and abs(a.tick - b.tick) <= 5 and abs(a.velocity - b.velocity) <= 6, case
        assert kick.cymbals_left_out == len(whole) - len(others), case
        where_crashes_went(whole, picked, wanted, filled, at["kick"], bars, reached)

        assert (kick.strums, kick.asked, kick.filled) == (len(places), len(wanted), len(filled - wanted)), case
        assert (kick.beats, kick.patterns, kick.bpm) == (len(beats), len(pool.patterns), bpm), case
        tempo = bpm if bpm is not None else pattern[0].tempo
        per_bar = Counter(min(n.tick // SPAN, bars - 1) for n in written)
        reached["over 13.1 strokes"] += any(not at_most(n, MOST, FOUR, tempo) for n in per_bar.values())

        again, same = kick_phrase(pool, read_in, bars=bars, seed=case + 1, bpm=bpm)
        other = played_whole(pool.patterns[again.picks[0].bar.key], bars)
        assert same.cymbals_left_out == len(other) - len(cymbals(other, wanted, bars, Counter())), case
        assert replace(same, cymbals_left_out=0) == replace(kick, cymbals_left_out=0), case
        assert again.picks[0].bar.key in closest, case
    print(sorted(reached.items()))
    assert [part for part in REACHED if reached[part] < 5] == [], reached


def test_the_seed_reaches_every_level_pattern():
    for case in range(60):
        rng = random.Random(case)
        bar = some_bar(rng, BACK)
        pool = Pool(FOUR, {key: (built(key, 0, 1, bar, 100.0),) for key in "abc"}, (), 0)
        if not is_whole_beat(pool.patterns["a"], FOUR, 100.0):
            continue
        strummed = riff_strums(some_riff(rng)[0], MeterMap(960, ()))
        made = [kick_phrase(pool, strummed, bars=2, seed=seed, bpm=100.0) for seed in range(30)]
        assert {ph.picks[0].bar.key for ph, _ in made} == {"a", "b", "c"} and {kick.beat.key for _, kick in made} == {"a"}


def test_level_works_on_the_bars_before_the_kick_is_played():
    """Two bars, the second twice as loud: levelled to the first bar's kick and snare, its hands come out at half."""
    def bar(index, velocity, hands):
        notes = [Note(0, 30, 10, KICK, velocity), *(Note(s * STEP, 30, 10, SNARE, velocity) for s in BACK),
                 *(Note(s * STEP, 30, 10, HANDS[0], hands) for s in (0, 8))]
        return built("p", index, 2, notes, 120.0)

    pool = Pool(FOUR, {"p": (bar(0, 60, 40), bar(1, 120, 80))}, (), 0)
    strummed = riff_strums([Note(0, 10, 1, 40, 90), Note(6 * STEP, 10, 1, 43, 90)], MeterMap(960, ()))
    for level, low, high in ((True, 34, 46), (False, 74, 86)):
        ph, _ = kick_phrase(pool, strummed, bars=2, seed=1, level=level)
        assert ph.level == (60 if level else None)
        second = [n.velocity for n in ph.notes if n.pitch == HANDS[0] and n.tick >= SPAN - 5]
        assert len(second) == 2 and all(low <= v <= high for v in second)
