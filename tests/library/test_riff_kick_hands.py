"""`--follow-hands` as a library call: `kick_phrase` with the pick plain `--follow` makes, against the file `--follow` alone
writes, over generated pools and riffs, and what the two sentences that say "can" can do."""

import random
from collections import Counter
from dataclasses import replace
from functools import partial

import pytest
from kick_cases import FOUR as FOUR_FOUR
from kick_cases import beats_of, joined, struck_at
from kick_claims import BACK, STEPS, asked, cymbals, firm, laid, lifted, nearest, strums, word
from riff_claims import UNEDITED, said
from test_riff_kick_properties import FOUR, some_pool, some_riff

from groovebin.events import Note
from groovebin.library.generate import Pick, Pool, phrase, phrase_song
from groovebin.library.riff import parse_lane, pick_riff, riff_bars
from groovebin.library.riff_kick import kick_phrase, riff_strums
from groovebin.maps import drum_map, translate
from groovebin.midi import read, write
from groovebin.song import merged
from groovebin.timing import MeterMap

MAPS = (None, "gm", "addictive-drums-2", "drum-kit-designer")
#: Notes one of those maps has no counterpart for: kept at their pitch, a hi-hat, a crash and a snare in it, or none of its own.
LOST = [drum_map("gm").find(term) for term in ("tambourine", "triangle open", "woodblock low", "clap", "cabasa")]
REACHED = (
    "refused", "the pattern changes", "one pattern", "other bars than without the switch", "the same bars", "a longer phrase",
    "a shorter phrase", "levelled", "in another map", "a note kept at its pitch", "a note dropped", "a kept pitch left out as a cymbal",
    "a cymbal left out", "a cymbal left out where the pattern changes", "a cymbal kept under the line", "every crash kept",
    "one sixteenth short of every crash kept", "the picked bars' own kick", "a kick onto the phrase's end", "a kick raised")


def written(ph):
    """The notes of the file ``ph`` makes, those that are no kick, snare or sidestick apart."""
    notes = merged(read(write(phrase_song(ph)))).notes
    return notes, [n for n in notes if word(n.pitch, ph.map) not in ("kick", "snare", "sidestick")]


def with_lost_notes(rng, pool):
    """``pool`` with a stroke a bar of a drum another map can lack, in half the pools."""
    if rng.random() < 0.5:
        return pool
    lost = rng.choice(LOST)
    return Pool(pool.sig, {key: tuple(replace(b, notes=tuple(sorted((*b.notes, Note(rng.randrange(15) * 240, 30, 10, lost, 90)),
                                                                   key=lambda n: (n.tick, n.pitch)))) for b in bars)
                           for key, bars in pool.patterns.items()}, (), 0)


def test_the_other_drums_are_the_ones_follow_alone_writes_note_for_note_less_only_the_cymbals_left_out():
    reached = Counter()
    for case in range(900):
        rng = random.Random(case)
        pool, (notes, ppq, _), bpm = with_lost_notes(rng, some_pool(rng)), some_riff(rng), rng.choice((None, 90.0, 120.0, 215.0))
        meters = MeterMap(ppq, ())
        riff, length = riff_strums(notes, meters), len(riff_strums(notes, meters))
        bars, how = rng.choice((length, length, 1, length + 1, 8, 12)), rng.choice(("keep", "drop"))
        options = {"bars": bars, "seed": case, "map_name": rng.choice(MAPS), "unmapped": how, "level": rng.random() < 0.5}
        pick = partial(pick_riff, riff=riff_bars(notes, meters), bpm=bpm)
        try:
            alone = phrase(pool, pick=pick, **options)
        except ValueError as no_beat:
            with pytest.raises(ValueError) as refused:
                kick_phrase(pool, riff, bpm=bpm, pick=pick, **options)
            assert str(refused.value) == str(no_beat) and "is a beat" in str(no_beat), case
            reached["refused"] += 1
            continue
        ph, kick = kick_phrase(pool, riff, bpm=bpm, pick=pick, **options)
        without, same = kick_phrase(pool, riff, bpm=bpm, **options)
        (whole, theirs), (played, ours), kit = written(alone), written(ph), ph.map
        wanted = laid(asked(strums(notes, ppq), length, Counter()), length, bars)

        stay = cymbals(theirs, wanted, bars, reached, kit)
        assert Counter(ours) == Counter(stay), case
        assert ph.picks == alone.picks and ph.unmapped == alone.unmapped and ph.level == alone.level, case
        assert kick.cymbals_left_out == len(theirs) - len(ours), case
        assert replace(kick, cymbals_left_out=0) == replace(same, cymbals_left_out=0), case

        end = bars * STEPS
        at = {drum: {nearest(n.tick, 960) for n in played if word(n.pitch, kit) == drum} for drum in ("kick", "snare", "sidestick")}
        own = {nearest(n.tick, 960) for n in whole if word(n.pitch, kit) == "kick"}
        lane = {k * STEPS + s for k, lanes in enumerate(kick.lanes) for s in range(STEPS) if lanes.kick >> s & 1}
        assert at["snare"] == {k * STEPS + s for k in range(bars) for s in BACK} and not at["sidestick"], case
        assert at["kick"] == (lane | ({end} & own if 0 in lane else set()) if lane else own), case
        assert firm([n.velocity for n in played if word(n.pitch, kit) == "kick"]), case

        keys, gone = {p.bar.key for p in ph.picks}, len(theirs) - len(ours)
        kept = [n for n in ours if word(n.pitch, kit) == "cymbal"]
        lost = [p for p in alone.unmapped if how == "keep" and word(p, kit) == "cymbal"]
        reached["the pattern changes" if len(keys) > 1 else "one pattern"] += 1
        reached["the same bars" if ph.picks[0].bar == without.picks[0].bar and len(keys) == 1 else "other bars than without the switch"] += 1
        reached["a longer phrase"] += bars > length
        reached["a shorter phrase"] += bars < length
        reached["levelled"] += ph.level is not None and len(ph.picks) > 1
        reached["in another map"] += kit != "gm"
        reached["a note kept at its pitch" if how == "keep" else "a note dropped"] += bool(alone.unmapped)
        reached["a kept pitch left out as a cymbal"] += any(n.pitch in lost for n in (Counter(theirs) - Counter(ours)))
        reached["a cymbal left out"] += gone > 0
        reached["a cymbal left out where the pattern changes"] += gone > 0 and len(keys) > 1
        reached["a cymbal kept under the line"] += gone > 0 and bool(kept)
        reached["the picked bars' own kick"] += not lane
        reached["a kick onto the phrase's end"] += bool(lane) and end in at["kick"]
        reached["a kick raised"] += min((n.velocity for n in played if word(n.pitch, kit) == "kick"), default=0) >= 64

        if kit == "gm" and ph.level is None:       # `UNEDITED`: each bar of the plain phrase is its picked bar, but for the timing
            laid_out = [replace(n, tick=n.tick + k * 3840) for k, p in enumerate(alone.picks) for n in p.bar.notes]
            for a, b in zip(sorted(whole, key=lambda n: (n.pitch, n.tick)), sorted(laid_out, key=lambda n: (n.pitch, n.tick)), strict=True):
                assert a.pitch == b.pitch and abs(a.tick - b.tick) <= 5 and abs(a.velocity - b.velocity) <= 6, case
    print(sorted(reached.items()))
    assert [part for part in REACHED if reached[part] < 5] == [], reached
    assert said(UNEDITED)


QUIET = ("lifted on beat 2", "lifted on beat 4", "a softer stroke beside it stays", "level strokes", "two middles apart",
         "the loudest at 63", "the loudest at 64", "a quiet stroke beside a loud one stays", "no snare at 64",
         "lifted beside a snare of the other map alone")
SNARE = drum_map("gm").find("snare")


def with_quiet_snares(rng, pool):
    """``pool`` with some snares quiet, all of them in a fifth of the pools, and a second stroke on the sixteenth of some."""
    velocities = (20, 40, 50) if rng.random() < 0.2 else (30, 50, 64, 64, 90, 110)

    def strokes(n):
        if n.pitch != SNARE:
            return [n]
        n, grid = replace(n, velocity=rng.choice(velocities)), nearest(n.tick, 960) * 240
        if grid >= 3840 or rng.random() < 0.3:
            return [n]
        return [n, replace(n, tick=grid + 40 if n.tick == grid else grid, velocity=rng.choice((n.velocity, *velocities)))]

    return Pool(pool.sig, {key: tuple(replace(b, notes=tuple(sorted((s for n in b.notes for s in strokes(n)),
                                                                   key=lambda n: (n.tick, n.pitch)))) for b in bars)
                           for key, bars in pool.patterns.items()}, (), 0)


def test_the_loudest_snare_on_a_2_or_a_4_is_brought_up_where_it_is_quiet():
    """Against the phrase the same picks play from the same lanes, before anything is brought up."""
    reached = Counter()
    for case in range(900):
        rng = random.Random(case)
        pool, (notes, ppq, _) = with_lost_notes(rng, with_quiet_snares(rng, some_pool(rng))), some_riff(rng)
        meters = MeterMap(ppq, ())
        options = {"bars": rng.choice((1, 2, 5)), "seed": case, "map_name": rng.choice(MAPS), "level": rng.random() < 0.3}
        pick = partial(pick_riff, riff=riff_bars(notes, meters), bpm=120.0)
        try:
            ph, kick = kick_phrase(pool, riff_strums(notes, meters), bpm=120.0, pick=pick, **options)
        except ValueError:
            continue
        played = phrase(pool, pick=pick, rhythm=kick.lanes, voices=(0, 1) if any(b.kick for b in kick.lanes) else (1,), **options)
        before, after = ([n for n in written(p)[0] if word(n.pitch, ph.map) == "snare"] for p in (played, ph))
        assert lifted(before, after, reached), case
        reached["lifted beside a snare of the other map alone"] += before != after and any(n.pitch != SNARE for n in before)
    print(sorted(reached.items()))
    assert [part for part in QUIET if reached[part] < 5] == [], reached


def test_a_quiet_snare_is_brought_up_with_a_pick_alone():
    pool = struck_at(beats_of(one=[((0, 6), (4, 12))]), "one", [40, 100], word="snare")
    strummed = riff_strums([Note(0, 60, 1, 40, 90)], FOUR_FOUR)
    pick = partial(pick_riff, riff=parse_lane("x---------------", FOUR), bpm=120.0)
    left, brought = ([n.velocity for n in sorted(kick_phrase(pool, strummed, bars=1, seed=1, bpm=120.0, pick=p)[0].notes,
                                                 key=lambda n: n.tick) if n.pitch == SNARE] for p in (None, pick))
    assert abs(left[0] - 40) <= 6 and abs(left[1] - 100) <= 6
    assert brought[0] == brought[1] and abs(brought[1] - 100) <= 6


RIFF = "x-----x-x-------"        # what `like_a` strikes on every note of
OTHER = "x--x----x--x----"       # and what `like_b` does
#: Of the pool's beats, `like_a` and `like_b` strike on every note of one riff bar each and miss three of the other's;
#: `backbeat` misses more of both and is nearest a kick on the riff with a snare on 2 and 4.
POOL = joined(beats_of(like_a=[((0, 6), (8,))]), beats_of(like_b=[((0, 3, 11), (8,))]), beats_of(backbeat=[((0, 6), (4, 12))]))


def hands_of(lanes, bars, pool=POOL, **options):
    """The patterns of `kick_phrase`'s bars over a riff typed as ``lanes``, one note throughout, picked as `--follow` does."""
    notes = [Note((k * 16 + s) * 240, 60, 1, 40, 90) for k, lane in enumerate(lanes) for s, step in enumerate(lane) if step == "x"]
    pick = partial(pick_riff, riff=parse_lane("|".join(lanes), FOUR), bpm=120.0)
    ph, _ = kick_phrase(pool, riff_strums(notes, FOUR_FOUR), bars=bars, seed=1, bpm=120.0, pick=pick, **options)
    return [p.bar.key for p in ph.picks]


def test_the_pattern_can_change_inside_the_phrase():
    assert hands_of([RIFF, RIFF, OTHER, OTHER], 4) == ["like_a", "like_a", "like_b", "like_b"]


def test_a_phrase_longer_than_the_riff_can_pick_another_beat_for_its_first_bars():
    """Each beat misses two of the other's bar: over the riff's two bars they are level and the tempo decides, and the third,
    the riff's first again, tips it."""
    pool = joined(beats_of(tempo=100.0, first=[((0, 6), (8,))]), beats_of(second=[((0, 10), (8,))]))
    riff = ["x-----x-x-------", "x-------x-x-----"]
    assert hands_of(riff, 2, pool) == ["second"] * 2 and hands_of(riff, 3, pool) == ["first"] * 3


def test_a_pick_of_the_callers_own_is_called_as_phrase_calls_one_and_its_distances_are_kept():
    """A pick that enters the pattern at its second bar and gives 7 as each distance."""
    called = []
    pool = struck_at(beats_of(two=[((0,), (4, 12)), ((0, 6), (4, 12))]), "two", [100, 90, 110])

    def pick(given, bars, rng, *, fills=False):
        called.append((given, bars, fills, isinstance(rng, random.Random)))
        return [Pick(given.patterns["two"][1], False, 7)] * bars

    notes = [Note(0, 60, 1, 40, 90)]
    ph, _ = kick_phrase(pool, riff_strums(notes, FOUR_FOUR), bars=2, seed=1, bpm=120.0, pick=pick)
    assert called == [(pool, 2, False, True)] and [(p.bar.index, p.distance) for p in ph.picks] == [(1, 7)] * 2


def test_the_maps_the_cases_write_in_lack_a_counterpart_for_each_note_named_so():
    for pitch in LOST:
        assert any(translate(pitch, "gm", name) is None for name in MAPS[2:])
