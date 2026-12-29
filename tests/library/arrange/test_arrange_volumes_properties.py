"""The volumes of generated arrangements and the listing's counts, each against the usage page's words: the same song
with its volumes left as played is what they are read against."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import replace
from itertools import pairwise

import pytest
from arrange_cases import BELL, case, index
from arrange_oracle import groove, hit_only, parts
from doc_sentences import holds, section

from groovebin._views_arrange import arranged
from groovebin.library.arrange.arrange import arrange, arranged_song
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.bass_toms import tom_fills
from groovebin.library.pattern import pattern
from groovebin.library.search import get
from groovebin.midi import read, write
from groovebin.song import meter_map, tempo_map

NUMBERS = range(400)
PAGE = (
    "**Volumes.** With `--volumes auto`, a kick, a snare or hands with one velocity on 60% or more of their strokes take the velocities of a livelier "
    "take from the index, a stroke at a time: same map and meter, near the tempo, the nearest kick and snare.",
    "They are moved together to the drum's own level, none of them louder than that one velocity.",
    "Ghost notes and other soft strokes, below 64, keep theirs and are not counted in the 60%, nor are fills.",
    "Then quarter-note hats or rides that jump 25 or more from one stroke to the next are evened out.",
    "A fill laid in is always brought to the level of the section's kick and snare, as a whole, so that its accents stay.")


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return index(tmp_path_factory.mktemp("cases"))


def grooves(c, a):
    """What the file holds outside the fills, by drum and section: (tick, note) to velocity."""
    names = {"kick": c.names["kick"], "snare": c.names["snare"], "hands": (*c.names["closed"], *c.names["open"], *c.names["ride"])}
    notes = {(n.tick, n.pitch): n.velocity for n in read(write(arranged_song(a))).tracks[1].notes}
    for p in a.places:
        for f in p.fills:
            for n in f.notes:
                notes.pop((n.tick, n.pitch), None)
    return {d: [{k: v for k, v in notes.items() if k[1] in pitches and p.start - 120 <= k[0] < p.end - 120 * (p is not a.places[-1])} for p in a.places]
            for d, pitches in names.items()}


def flat(velocities):
    loud = [v for v in velocities if v >= 64]
    return bool(loud) and Counter(loud).most_common(1)[0][1] / len(loud) >= 0.6


def middle(velocities):
    loud = [v for v in velocities if v >= 64] or list(velocities)
    return statistics.median(loud) if loud else None


def test_the_page_says_what_is_checked_here():
    text = section("docs/usage.md", "### groovebin arrange")
    assert [s for s in PAGE if not holds(text, s)] == []


def test_volumes_are_lent_evened_and_kept_as_the_page_says(db):
    reached = Counter()
    for number in NUMBERS:
        c = case(number)
        text = re.sub(r" opens=\d+", "", c.text).replace("pre-chorus", "verse")            # an opening moves volumes too
        how = {"seed": c.seed, "db_path": db if number % 4 else None, "categories": c.categories}
        played, auto = (arrange(c.beat, parse_sections(text), volumes=v, **how) for v in ("played", "auto"))
        strokes = [(n.tick, n.pitch) for p in played.places for n in p.drums]
        if len(set(strokes)) < len(strokes):
            continue                                                        # two strokes the file holds as one: how many to count is open
        was, now = grooves(c, played), grooves(c, auto)
        assert played.lender is None and set(auto.flat) == {d for d, each in was.items() if flat([v for p in each for v in p.values()])}, number
        lends = None if auto.lender is None else [n for n in pattern(get(db, auto.lender)).notes if n.velocity >= 64]
        for drum in ("kick", "snare", "hands"):
            loud = [v for p in was[drum] for v in p.values() if v >= 64]
            level = Counter(loud).most_common(1)[0][0] if loud else 0
            for before, after, place in zip(was[drum], now[drum], auto.places, strict=True):
                assert before.keys() == after.keys(), number
                lent = lends is not None and drum in auto.flat
                if drum == "hands" and place.evened:
                    reached["evened"] += 1
                    ordered = [after[k] for k in sorted(after)]
                    assert lent or max(ordered) - min(ordered) <= (max(before.values()) - min(before.values())), number
                    continue
                if lent:
                    pitches = {"hands": (49, 50)}.get(drum, c.names[drum] if drum != "hands" else ())
                    lender = {max(round(n.velocity * level / top), 64) for top in (max(n.velocity for n in lends if n.pitch in pitches),)
                              for n in lends if n.pitch in pitches}
                    assert all(v in lender and v <= level if before[k] >= 64 else v == before[k] for k, v in after.items()), (number, drum)
                    reached[f"lent {drum}"] += len(after)
                else:
                    assert before == after, (number, drum)
                    reached[f"kept {drum}"] += len(after)
        for place in auto.places:
            check_evening(c, place, was["hands"][auto.places.index(place)], lends is not None and "hands" in auto.flat, reached)
            target = middle([n.velocity for n in place.drums if n.pitch in (*c.names["kick"], *c.names["snare"])])
            for f in place.fills:
                if f.size is None or not target:
                    continue
                most, bells = max(n.velocity for n in f.notes), [n for n in f.notes if n.pitch == BELL[c.beat.map]]
                loud = [n.velocity for n in f.notes if n.velocity > 0.7 * most]                       # a paradiddle's, whose quiet strokes are half as loud
                if f.take is not None:
                    pairs = [*zip([n for n in f.notes if n not in bells], f.take.notes, strict=True)]
                    ratio = most / max([*(n.velocity for n in f.take.notes), *(118 for _ in bells)])
                    assert all(abs(n.velocity - was_n.velocity * ratio) <= 1.01 for n, was_n in pairs), number
                    loud = [*(n.velocity for n, was_n in pairs if was_n.velocity >= 64), *(n.velocity for n in bells)]
                assert abs(statistics.median(loud) - target) <= 1 or most == 127 and statistics.median(loud) <= target + 1, number
                reached["levelled" if f.take else "levelled paradiddle"] += 1
    assert min(reached[k] for k in ("evened", "lent kick", "lent snare", "lent hands", "kept hands", "levelled", "levelled paradiddle", "jumps", "steady")) > 20, reached


def check_evening(c, place, before, lent, reached):
    beat, ticks = c.beat.beat, sorted(before)
    if c.beat.sig[1] != 4 or lent or len({t for t, _ in ticks}) < len(ticks) or any(min(t % beat, beat - t % beat) > 25 for t, _ in ticks):
        return                                                        # quarter notes alone, and volumes the played song shows
    jumps = any(abs(before[a] - before[b]) >= 25 for a, b in pairwise(ticks))
    assert place.evened == jumps, c.number
    reached["jumps" if jumps else "steady"] += 1
    if jumps:
        after = [n.velocity for n in sorted(place.hands, key=lambda n: n.tick)]
        assert max(abs(a - b) for a, b in pairwise(after)) <= max(abs(before[a] - before[b]) for a, b in pairwise(ticks)) / 4 + 1, c.number


def test_the_beats_cymbals_reach_the_middle_volume_of_the_hands_they_join():
    assert holds(section("docs/usage.md", "### groovebin arrange"), "With `--volumes played` they still change volume: as a whole they are brought to "
                 "the level of the section's own hi-hat and ride strokes, as far as 1 to 127 allows.")
    reached = Counter()
    for number in NUMBERS:
        c = case(number)
        text = " | ".join(re.sub(r" (opens|crashes|crash-velocity)=\S+", "", one).replace("pre-chorus", "verse") + " crashes=0" for one in c.text.split(" | "))
        a = arrange(c.beat, parse_sections(text), seed=c.seed, volumes="played")
        for part, place in zip(parts(replace(c, text=text), {}), a.places, strict=True):
            strokes = groove(c, part)
            own = [(t, v) for t, p, v in strokes if p in {*c.names["closed"], *c.names["open"], *c.names["ride"], BELL[c.beat.map]}]
            joined = [n.velocity for n in place.hands if n.tick not in {t for t, _ in own}]
            if own and joined and not {1, 127} & set(joined):
                assert abs(statistics.median(joined) - statistics.median(v for _, v in own)) <= 1, number
                reached["joined"] += 1
                reached["one goes"] += len({t for t, p, _ in strokes if p in c.names["cymbal"]}) > len(joined)
    assert min(reached["joined"], reached["one goes"]) > 40, reached


def test_the_listing_counts_what_the_file_holds(db):
    for number in NUMBERS[::2]:
        c = case(number)
        a = arrange(c.beat, parse_sections(c.text), seed=c.seed, db_path=db if number % 4 else None, categories=c.categories, volumes=c.volumes)
        lines, notes, size = arranged(a), read(write(arranged_song(a))).tracks[1].notes, c.beat.bar
        assert f"{a.bars} bar(s) of " in lines[1] and f", {len(notes)} note(s) in {c.beat.map}" in lines[1], number
        for line, place in zip(lines[2:], a.places, strict=False):
            first, last = (int(x) for x in re.match(r"  bars (\d+)-(\d+) ", line).groups())
            assert ((first - 1) * size, last * size) == (place.start, place.end), number
            own = {(n.tick, n.pitch) for f in place.fills for n in f.notes}
            crashes = [n for n in notes if n.pitch in c.names["cymbal"] and place.start - 120 <= n.tick < place.end - 120 and (n.tick, n.pitch) not in own]
            told = re.search(r"; (\d+) of (\d+) crash\(es\);", line)
            assert (told is None) == (place.section.crashes is None) and (told is None or int(told[1]) == len(crashes)), (number, line)
            named = [int(b) for b in re.findall(r"bar (\d+) (?:small|large|the beat's own)", line)]
            assert named == [f.start // size + 1 for f in place.fills] and all(first <= b <= last for b in named), (number, line)
        left = [line for line in lines if "of the beat left out" in line]
        past = sum(n.tick + 120 * (a.bars < c.beat.bars) >= a.bars * size for n in c.beat.notes) if a.straight else sum(
            n.tick >= (c.beat.bars - 1) * size for n in c.beat.notes) * hit_only(c)               # one just ahead of it leads into bar 1
        assert (int(left[0].split()[0]) if left else 0) == past, (number, left)


def test_the_bass_finds_the_large_fills_of_an_arranged_song_but_for_one_with_a_tom_fill_in_the_next_bar_too(db):
    assert holds(section("docs/usage.md", "### groovebin bass"), "Over a song `groovebin arrange` wrote, `--follow-toms large` finds the large fills it "
                 "laid in, but for one with a tom fill in the next bar too.")
    reached = Counter()
    for number in NUMBERS:
        c = case(number)
        a = arrange(c.beat, parse_sections(c.text), seed=c.seed, db_path=db, categories=c.categories)
        out, size = read(write(arranged_song(a))), c.beat.bar
        drums, known = out.tracks[1].notes, {"drum_map": c.beat.map, "meters": meter_map(out), "tempos": tempo_map(out)}
        found = {f.bar for f in tom_fills(drums, **known) if f.large}
        for bar in (f.end // size for p in a.places for f in p.fills if f.size == "large"):
            after = bool(tom_fills([n for n in drums if (n.tick + 120) // size == bar], **known))
            assert (bar in found) != after, (number, bar)
            reached[after] += 1
    assert min(reached[True], reached[False]) > 10, reached
