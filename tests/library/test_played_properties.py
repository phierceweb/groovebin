"""`typed_claims`' sentences checked over generated pools, typed lanes, meters and options: a phrase with a typed
rhythm against the same phrase without one, as the file is written."""

import random
import re
from collections import Counter
from functools import partial

import pytest
from typed_claims import SENTENCES, check, counted, drum, heard, unsaid

from groovebin.events import Note
from groovebin.library.drum_picker import pick_drums
from groovebin.library.generate import Bar, Pool, carried, families, onsets, phrase, phrase_song
from groovebin.library.groove import VOICES, sidesticks
from groovebin.library.groove import Bar as Lanes
from groovebin.library.groove_text import parse_rhythm
from groovebin.library.pattern import SIXTEENTH
from groovebin.library.played import Played
from groovebin.maps import drum_map
from groovebin.midi import read, write
from groovebin.song import merged

KIT = "addictive-drums-2"
STEPS = {(4, 4): 16, (3, 4): 12, (6, 8): 12, (2, 4): 8, (5, 4): 20, (7, 8): 14}
KICKS, SNARES, SIDES = (drum_map(KIT).family(w) for w in ("kick", "snare", "sidestick"))
OTHERS = tuple(p for p in drum_map(KIT).notes if drum(KIT, p) is None)
NO_TOMS = tuple(p for p in OTHERS if p not in drum_map(KIT).family("tom"))
REACHED = ("kick left out", "snare left out", "sidestick left out", "a typed kick kept", "a typed snare kept",
           "kick kept", "snare kept", "sidestick kept", "another drum kept", "a fill's stroke",
           "a fill's stroke onto the next downbeat", "a stroke onto a fill's downbeat onto the next downbeat",
           "kick left out onto the next downbeat", "a typed kick kept onto the next downbeat",
           "snare left out past the last bar", "a typed snare kept past the last bar", "a typed kick the fill struck",
           "from the bar's loud strokes", "from the bar's quiet strokes", "from the phrase's loud strokes",
           "from the phrase's quiet strokes", "from the map", "a bar with a tom passed over")


def fits(tick, span):
    """More than 5 ticks from midway between two sixteenths (the timing then never sets a note exactly midway, where
    the sentence leaves its sixteenth open) and more than 10 before the bar line (a note's bar is then its tick plus 5
    over the bar's length)."""
    return 0 <= tick < span - 10 and abs(tick % SIXTEENTH - SIXTEENTH // 2) > 5


def tick_near(rng, step, span):
    while not fits(tick := step * SIXTEENTH + rng.choice((0, 0, rng.randint(-100, 100))), span):
        pass
    return tick


def some_bar(rng, steps, *, quiet, kicks, snares, fill=False, others=OTHERS):
    """A bar's notes: kicks, snares and sidesticks, flams, hands and other drums, and strokes just ahead of the next
    bar line; ``quiet`` holds the kicks and snares under 64."""
    span = steps * SIXTEENTH

    def velocity():
        return rng.randint(1, 63) if quiet else rng.choice((rng.randint(1, 63), rng.randint(64, 127), 63, 64))

    picked = []
    for s in range(steps):
        for pitches, there, chance in ((KICKS, kicks, 0.3), (SNARES, snares, 0.25 + 0.3 * fill), (SIDES, True, 0.08),
                                       (others, True, 0.5)):
            if there and rng.random() < chance:
                tick = tick_near(rng, s, span)
                picked.append(Note(tick, rng.choice((30, 300)), rng.choice((10, 10, 1)), rng.choice(pitches), velocity()))
                if pitches is not others and rng.random() < 0.1 and fits(tick + 7, span):
                    picked.append(Note(tick + 7, 30, 10, rng.choice(pitches), velocity()))
    for _ in range(rng.choice((1, 2) if fill else (0, 0, 1, 2))):
        pitches = rng.choice((KICKS, SNARES, SIDES) if kicks and snares else (SIDES, others))
        picked.append(Note(span - rng.randint(11, 114), 30, 10, rng.choice(pitches), velocity()))
    return sorted(picked, key=lambda n: (n.tick, n.pitch))


def built(key, index, count, notes, steps):
    kick_snare, side = families(KIT), sidesticks(KIT)
    held = tuple(notes)
    return Bar(key, key, index, count, held, onsets(held, steps, kick_snare), 120.0, KIT,
               carried(held, steps, (kick_snare[0], kick_snare[1] | side)), onsets(held, steps, (side, frozenset())))


def some_pool(rng, sig):
    steps = STEPS[sig]
    quiet, kicks, snares = rng.random() < 0.15, rng.random() < 0.9, rng.random() < 0.8

    def bar(fill=False, first=False):          # a bar can lack a drum the phrase has, and the pool's first has no tom
        return some_bar(rng, steps, quiet=quiet, kicks=kicks and rng.random() < 0.8,
                        snares=snares and rng.random() < 0.8, fill=fill,
                        others=NO_TOMS if first or not fill and rng.random() < 0.6 else OTHERS)

    patterns = {}
    for p in range(rng.randint(1, 3)):
        count = rng.randint(1, 3)
        patterns[f"p{p}"] = tuple(built(f"p{p}", i, count, bar(first=p == i == 0), steps) for i in range(count))
    return Pool(sig, patterns, tuple(built(f"f{j}", 0, 1, bar(fill=True), steps) for j in range(2)), 0)


def some_rhythm(rng, steps):
    voices = rng.choice(((0,), (1,), (0, 1), (0, 1)))
    lanes = [Lanes(steps, *(sum(1 << s for s in range(steps) if rng.random() < (chance if s else 0.5))
                            for chance in (0.25, 0.2)), 0) for _ in range(rng.randint(1, 3))]
    return tuple(lanes), voices


def test_a_phrase_refuses_a_typed_rhythm_of_another_meter_whatever_picks_its_bars():
    rhythm, voices = parse_rhythm("kick=x...")
    with pytest.raises(ValueError, match=f"^{re.escape('bar 1 of the rhythm has 4 step(s): a bar of 4/4 has 16')}$"):
        phrase(some_pool(random.Random(0), (4, 4)), bars=2, seed=0, rhythm=rhythm, voices=voices)


@pytest.mark.parametrize("rhythm", [(), []])
def test_a_phrase_refuses_a_typed_rhythm_with_no_bars(rhythm):
    with pytest.raises(ValueError, match="^a typed rhythm gives a kick lane, a snare lane or both$"):
        phrase(some_pool(random.Random(0), (4, 4)), bars=2, seed=0, rhythm=rhythm, voices=(0,))


def test_a_stroke_counts_on_the_sixteenth_nearest_where_the_timing_writes_it():
    """A kick 3 ticks short of midway between the first two sixteenths, under a lane that types the first: the timing
    writes it on either side of midway, and wherever it lands the bar's one kick is on the first sixteenth."""
    kit = drum_map(KIT)
    notes = (Note(117, 60, 10, kit.find("kick"), 100), Note(960, 60, 10, kit.find("snare"), 100))
    pool = Pool((4, 4), {"p": (built("p", 0, 1, notes, 16),)}, (), 0)
    rhythm, voices = parse_rhythm("kick=x...............")
    sides = Counter()
    for seed in range(60):
        where = next(n.tick for n in phrase(pool, bars=1, seed=seed).notes if drum(KIT, n.pitch) == "kick")
        if where == SIXTEENTH // 2:     # exactly midway: the sentence leaves its sixteenth open
            continue
        sides["after midway" if where > SIXTEENTH // 2 else "before midway"] += 1
        played = phrase(pool, bars=1, seed=seed, rhythm=rhythm, voices=voices)
        assert [counted(n, 16) for n in played.notes if drum(KIT, n.pitch) == "kick"] == [(0, 0)], (seed, where)
        assert played.played == ((Played(1, 1) if where > SIXTEENTH // 2 else Played(0, 0)),), (seed, where)
    assert sides["after midway"] > 0 and sides["before midway"] > 0, sides


def test_a_voice_given_twice_plays_its_lane_as_given_once():
    pool = some_pool(random.Random(4), (4, 4))
    rhythm, voices = parse_rhythm("kick=x...x...x...x... snare=....x.......x...")
    once = phrase(pool, bars=4, seed=1, rhythm=rhythm, voices=voices)
    twice = phrase(pool, bars=4, seed=1, rhythm=rhythm, voices=(1, 0, 0, 1))
    assert sum(p.added for p in once.played) > 0 and (twice.notes, twice.played) == (once.notes, once.played)


def test_every_sentence_is_on_the_usage_page():
    assert unsaid() == [] and len(SENTENCES) == 11


def test_the_sentences_hold_over_generated_phrases_options_and_meters():
    reached, moved = Counter(), Counter()
    for case in range(700):
        rng = random.Random(case)
        sig = rng.choice(list(STEPS))
        pool, (rhythm, voices) = some_pool(rng, sig), some_rhythm(rng, STEPS[sig])
        options = {"bars": rng.randint(1, 9), "seed": case, "fills": case % 2 == 1, "crash": case % 4 == 1,
                   "level": case % 8 == 3, "map_name": rng.choice((None, None, "gm")),
                   "unmapped": rng.choice(("keep", "drop"))}
        pick = partial(pick_drums, rhythm=rhythm, voices=voices) if case % 3 else None
        old = phrase(pool, pick=pick, **options)
        new = phrase(pool, pick=pick, rhythm=rhythm, voices=voices, **options)
        assert new.picks == old.picks
        if pick:
            assert not any(n.pitch in drum_map(KIT).family("tom") for p in new.picks if not p.fill for n in p.bar.notes)
            reached["a bar with a tom passed over"] += any(n.pitch in drum_map(KIT).family("tom") for b in pool.bars for n in b.notes)
        span = STEPS[sig] * SIXTEENTH
        added, left = check(old.notes, [(n.tick + 5) // span for n in old.notes], new.notes,
                            fills=[p.fill for p in new.picks], rhythm=rhythm, voices=[VOICES[v] for v in voices],
                            map_name=new.map, steps=STEPS[sig], reached=reached)
        assert new.played == tuple(Played(a, lo) for a, lo in zip(added, left, strict=True))
        if case % 10 == 0:
            written = merged(read(write(phrase_song(new)))).notes
            assert Counter((n.length, *heard(n)) for n in written) == Counter((n.length, *heard(n)) for n in new.notes)
        for tick, *_rest in Counter(map(heard, new.notes)) - Counter(map(heard, old.notes)):
            moved["off its sixteenth"] += tick % SIXTEENTH != 0
    assert [part for part in REACHED if reached[part] < 5] == [], reached
    assert moved["off its sixteenth"] > 100
