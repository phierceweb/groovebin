"""library.arrange over generated beats and sections: each promise of the usage page's section on `arrange`, read from
its words, on the song as it reads back from the file."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

import pytest
from arrange_cases import BELL, NOTES, case, index
from arrange_oracle import due, groove, near, own_fills, parts
from doc_sentences import holds, section

from groovebin.library.arrange.arrange import arrange, arranged_song
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.pattern import pattern
from groovebin.library.search import get
from groovebin.maps import translate
from groovebin.midi import read, write
from groovebin.song import meter_map, tempo_map

NUMBERS = range(600)
WHOLE = {p for name in ("kick", "snare", "tom") for p in NOTES["addictive-drums-2"][name]}
PAGE = (
    "Outside the fills the kick, the snare and the toms stay where the beat plays them.",
    "A shorter one starts again at bar 1 of each section and repeats inside it; a last bar that holds only a hit on its downbeat is then not repeated.",
    "A stroke up to a 32nd note ahead of a bar line belongs to the bar it leads into.",
    "**Hands.** Each hi-hat stroke, but not the pedal's, and each ride stroke becomes the section's: `closed` a closed hat, `slight` a slightly open "
    "one, `open` a wider one, `ride` the ride.",
    "A stroke already on a closed hat stays under `closed`, and one on a ride under `ride`.", "No stroke is added or moved.",
    "Under `slight` and `open` the pedal is left out of the section, and under `closed` out of its opening, fills aside, unless no other hi-hat stroke "
    "is left there once the crashes are in.", "A kit whose map has one open hat plays it for both `slight` and `open`.",
    "**Opening.** Over the section's last `opens` bars the hi-hat goes through the open hats wider than its own in equal shares, from the least "
    "open to the widest, and gets louder.",
    "Where the section ends in a fill, the opening ends where the fill starts and begins that much sooner.",
    "**Crashes.** A section gets its rate times its bars, a half rounded up: `crashes=0.25` over 8 bars is 2.",
    "They fall on its downbeats first, bar 1 and the bar after each fill before the others, then on its other beats, and only within 20 milliseconds "
    "of a kick or a snare outside its fills, so a section can get fewer than it asks for; the listing gives both numbers.",
    "A crash takes the place of the hi-hat or ride stroke there, on the kit's two crash cymbals by turns.",
    "The beat's own crashes, chinas and splashes outside its fills become strokes of the section's hands: under `hands=played`, of the hi-hat or ride "
    "note the beat plays most, or of the ride where it plays neither.",
    "**Fills.** `4:small` ends every fourth bar of the section in a small fill, and where two fall on one bar the larger number has it.",
    "A large fill is the whole bar.",
    "A small one is the beats that last 0.9 seconds, rounded up, and at least a beat shorter than the bar, or a beat under that where two are left.",
    "The beat plays on until a 32nd note before the fill starts.",
    "The fills are the kick, snare and toms of recorded ones from the index, in the beat's meter and from within 15% of its tempo, and among them are "
    "paradiddles round the toms that `arrange` writes itself.",
    "Where no recorded fill fits, the bar stays as it is, and the listing names it.",
    "In a section that sets its fills, a bar of the beat that ends in a fill of its own plays the last bar before it that does not, or where "
    "there is none the first one after it.",
    "Such a fill is where the hi-hat, ride and cymbals stop for the last beat or more of a bar and the snare or toms go on, so a beat with no hi-hat, "
    "ride or cymbal has no fill of its own.",
    "For this the hi-hat's pedal is not one of them, nor is a stroke on the downbeat of a last bar that holds nothing else.",
    "It ends with the last section, or with a note that rings past it.")

TOMS = {"addictive-drums-2": {65, 67, 69, 71}, "gm": {41, 43, 45, 47, 48, 50}}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return index(tmp_path_factory.mktemp("cases"))


def run(c, db, text=None, volumes=None):
    a = arrange(c.beat, parse_sections(text or c.text), seed=c.seed, db_path=None if c.number % 5 == 0 else db,
                categories=c.categories, volumes=volumes or c.volumes)
    return a, read(write(arranged_song(a)))


def song(a, out):
    """The written notes as (tick, note) to velocity, and those of the fills laid in."""
    notes = {(n.tick, n.pitch): n.velocity for n in out.tracks[1].notes}
    laid = [f for p in a.places for f in p.fills if f.size is not None]
    return notes, {(max(n.tick, 0), n.pitch) for f in laid for n in f.notes}, {f.start // a.beat.bar: (f.end - f.start) // a.beat.beat for f in laid}


def test_the_page_says_what_is_checked_here():
    text = section("docs/usage.md", "### groovebin arrange")
    assert [s for s in PAGE if not holds(text, s)] == []


def test_every_stroke_is_where_the_page_says(db):
    reached = Counter()
    for number in NUMBERS:
        check(case(number), db, reached)
    assert reached["cymbals played on the ride"] > 20 and min(reached[k] for k in (
        "no time kept", "no pedal either", "pedal with no hat to open", "pedal where crashes took every open hat", "the pedal alone, every bar as written")) > 5, reached


def own_time(c):
    return {n.pitch for n in c.beat.notes} & {BELL[c.beat.map], *(p for name in ("closed", "open", "ride", "cymbal") for p in c.names[name])}


def check(c, db, reached):
    number = c.number
    a, out = run(c, db)
    notes, filled, laid = song(a, out)
    family = {p: name for name, pitches in c.names.items() for p in pitches} | {BELL[c.beat.map]: "ride"}
    everything, turns = set(filled), []
    for part in parts(c, laid):
        played, own = groove(c, part), own_fills(c, part)
        where = f"case {number}: {c.text}"
        inside = {k: v for k, v in notes.items() if k not in filled}
        drums = {(t, p) for t, p, _ in played if family[p] in ("kick", "snare", "tom")} | {(t, p) for t, p, _ in own}
        assert drums <= set(notes), where
        hands = {(t, p) for t, p, _ in played if family[p] in ("closed", "open", "ride")}
        cymbals = {(t, p) for t, p, _ in played if family[p] == "cymbal"}
        pedal = {(t, p) for t, p, _ in played if family[p] == "pedal"}
        last = part.bars[-1]
        end = last.fill if last.fill is not None else part.end
        start = max(end - part.opens * c.beat.bar, part.start) if part.opens else end
        # crashes
        crashes = {}
        if part.crashes is None:
            assert cymbals <= set(notes), where
            drums |= cymbals
        else:
            crashes = {k: v for k, v in inside.items() if family[k[1]] == "cymbal" and part.start - 120 <= k[0] < part.end - 120 and k not in drums}
            check_crashes(c, part, crashes, played, notes, where, reached)
            drums |= set(crashes)
            turns += [p for _, p in sorted(crashes)]
        # hands
        struck = {t for t, _ in crashes}
        sources = {t for t, _ in hands} | ({t for t, _ in cymbals} if part.crashes is not None else set())
        mine = {k: v for k, v in inside.items() if family[k[1]] in ("closed", "open", "ride") and k[0] in sources}
        for t in {t for t, _ in hands}:
            assert near(struck, t) or any(k[0] == t for k in mine), where
        for t in sources:                                # one hit with a hand stroke, where that is within a 32nd
            assert near(struck, t) or near([k[0] for k in mine], t) or near([h for h, _ in hands if near(struck, h)], t), where
        assert not any(near(struck, t) for t, _ in mine), (where, [(k, [s for s in struck if abs(s - k[0]) <= 120]) for k in mine if near(struck, k[0])])
        check_hands(c, part, mine, hands, (start, end), where, reached)
        # the pedal
        opened = part.hands != "played" and any(p in c.names["open"] for _, p in mine)      # read from the file
        under_open = {(t, p) for t, p in pedal if opened and t >= (part.start if part.hands in ("slight", "open") else start) - 120}
        kept = pedal - under_open
        assert kept <= set(notes) and not (under_open - {(t, p) for t, p, _ in own}) & set(notes), where
        everything |= drums | set(mine) | kept
        reached["own fill"] += bool(own)
        reached["pedal with no hat to open"] += bool(pedal) and not sources and part.hands in ("slight", "open")
        reached["pedal where crashes took every open hat"] += bool(pedal) and bool(sources) and not opened and part.hands in ("slight", "open")
        reached["no pedal either"] += bool(drums) and not own_time(c) and not any(n.pitch in c.names["pedal"] for n in c.beat.notes)
        reached["the pedal alone, every bar as written"] += bool(pedal) and not own_time(c)
        reached["no time kept"] += not hands and not cymbals and bool(drums)
        reached["laid"] += sum(b.size is not None for b in part.bars)
        reached["another bar"] += sum(b.plays in c.own for b in part.bars)
    assert set(notes) == everything, f"case {number}: {c.text}: {sorted(set(notes) ^ everything)[:6]}"
    assert turns == [c.names["cymbal"][i % 2] for i in range(len(turns))], f"case {number}: {c.text}"


def check_crashes(c, part, crashes, played, notes, where, reached):
    solid = [(t, p) for t, p, _ in played if p in c.names["kick"] or p in c.names["snare"]]
    within = 0.020 * c.beat.bpm / 60 * 960 + 1e-6
    bars = [b.line for b in part.bars]
    first = {part.start} | {b.line + c.beat.bar for b in part.bars if b.fill is not None}
    classes = {}
    for line in bars:
        for k in range(c.beat.bar // c.beat.beat):
            tick = line + k * c.beat.beat
            if near([t for t, _ in solid], tick, within):
                classes[tick] = 2 if k else 0 if tick in first else 1
    asked = math.floor(round(part.crashes * len(bars), 6) + 0.5)
    lines = [next((t for t in classes if abs(t - tick) <= within), None) for tick, _ in crashes]
    assert None not in lines, (where, part.start, sorted(crashes), sorted(classes))
    assert len(set(lines)) == len(lines) == min(asked, len(classes)), (where, part.start, classes, sorted(crashes))
    left = [classes[t] for t in classes if t not in lines]
    assert not lines or not left or max(classes[t] for t in lines) <= min(left), (where, part.start, classes, sorted(crashes))
    for (tick, _), velocity in crashes.items():
        under = [notes[t, p] for t, p in solid if abs(t - tick) <= within]
        assert velocity == part.velocity if part.velocity else velocity in {max(v, 108) for v in under}, where
    reached["crash"] += len(lines)
    reached["fewer crashes"] += len(lines) < asked


def check_hands(c, part, mine, hands, window, where, reached):
    opens, (start, end) = c.names["open"], window
    steps = opens[1:] if part.hands == "slight" else opens
    own = {n.pitch for n in c.beat.notes} & {p for name in ("closed", "open", "ride") for p in c.names[name]}
    was = defaultdict(set)
    for t, p in hands:
        was[t].add(p)
    for t, p in mine:
        if part.opens and start < end and t >= start:
            assert p == (steps[int((t - start) / (end - start) * len(steps))] if steps else opens[0]), where
            reached["opening"] += 1
        elif part.opens and start < end and t >= start - 120:
            assert p in ((steps or opens)[0], *(c.names["closed"] if part.hands == "closed" else opens[:1])), where
        elif part.hands == "played":
            assert p in (was[t] or own or c.names["ride"]), where
            reached["cymbals played on the ride"] += not own
        else:
            family = {"closed": c.names["closed"], "ride": c.names["ride"], "slight": opens[:1], "open": opens[min(2, len(opens) - 1):][:1]}[part.hands]
            assert p in family, where
            assert not (was[t] & set(family)) or p in was[t] or len(was[t]) > 1, where
        reached[part.hands] += 1


def test_the_file_is_one_drum_track_in_the_beats_meter_and_tempo_to_the_end_of_its_sections_or_of_its_last_note(db):
    for number in NUMBERS[::3]:
        c = case(number)
        a, out = run(c, db)
        notes = out.tracks[1].notes
        assert len(out.tracks) == 2 and out.ppq == 960 and not out.tracks[0].notes
        assert out.tracks[1].end == max([a.bars * c.beat.bar, *(n.end for n in notes)])
        assert meter_map(out).meter_at(0) == c.beat.sig and tempo_map(out).points == c.beat.tempos.points
        assert len(notes) == len(a.notes) == len({(n.tick, n.pitch) for n in notes}) and {n.channel for n in notes} <= {10}
        assert write(arranged_song(run(c, db)[0])) == write(arranged_song(a))


def test_an_opening_hat_gets_louder_to_its_end_and_nothing_before_it_changes(db):
    reached = Counter()
    for number in NUMBERS:
        c = case(number)
        a, _ = run(c, db, volumes="played")
        if not any(p.steps for p in a.places):
            continue
        shut, _ = run(c, db, text=unopened(c.text), volumes="played")
        for part, place, plain in zip(parts(c, song(a, read(write(arranged_song(a))))[2]), a.places, shut.places, strict=True):
            end = part.bars[-1].fill if part.bars[-1].fill is not None else part.end
            start = max(end - part.opens * c.beat.bar, part.start) if part.opens else end
            was = [(n.tick, n.velocity) for n in plain.hands]
            now = [(n.tick, n.velocity) for n in place.hands]
            assert [t for t, _ in was] == [t for t, _ in now], number
            assert [x for x in was if x[0] < start - 120] == [x for x in now if x[0] < start - 120], number
            rise = [b - v for (t, v), (_, b) in zip(was, now, strict=True) if t >= start and b < 127]
            assert rise == sorted(rise) and all(r >= 0 for r in rise), (number, rise)
            reached["louder"] += bool(rise) and rise[-1] > 5
    assert reached["louder"] > 40, reached


def unopened(text):
    """``text`` with no hat opening in any section."""
    return " | ".join(re.sub(r" opens=\d+", "", one) + (" opens=0" if re.match(r"pre-chorus (?!.*hands=(open|ride|played))", one) else "") for one in text.split(" | "))


def test_a_bar_asked_for_a_fill_has_one_or_is_named_as_missing(db):
    for number in NUMBERS:
        c = case(number)
        a, out = run(c, db)
        for part, place in zip(parts(c, song(a, out)[2]), a.places, strict=True):
            asked = {i + 1: size for i in range(len(part.bars)) if (size := due(part.fills, i + 1))}
            laid = {f.bar: f.size for f in place.fills if f.size is not None}
            assert laid | dict(place.missing) == asked and not set(laid) & {b for b, _ in place.missing}, number


def test_a_fill_laid_in_is_a_recorded_one_whole_or_a_paradiddle(db):
    reached, kept = Counter(), {}
    for number in NUMBERS:
        c = case(number)
        if number % 5 == 0:
            continue
        for f in (f for p in run(c, db)[0].places for f in p.fills if f.size is not None):
            reached[f.kind] += 1
            bells = [n for n in f.notes if n.pitch == BELL[c.beat.map]]
            assert len(bells) == (f.kind == "bell"), number
            played = [(n.tick - f.start, n.pitch) for n in f.notes if n not in bells]
            if f.take is None:
                assert f.kind == "paradiddle" and {p for _, p in played} <= {*c.names["kick"], *c.names["snare"], *TOMS[c.beat.map]}, number
                assert len({p for _, p in played} & TOMS[c.beat.map]) >= 2, number
                continue
            row = kept.setdefault(f.take.id, get(db, f.take.id))
            whole = pattern(row)
            drums = [n for n in whole.notes if n.pitch in WHOLE and n.tick >= len(whole.bars) * c.beat.bar - (f.end - f.start) - 120]
            assert played == [(n.tick - len(whole.bars) * c.beat.bar + f.end - f.start, translate(n.pitch, row["map"], c.beat.map)) for n in drums], number
            assert whole.meter == c.beat.sig and 0.85 - 1e-4 <= row["tempo"] / c.beat.bpm <= 1.15 + 1e-4, number
            assert not c.categories or row["category"].casefold() in c.categories, number
    assert min(reached[k] for k in ("bell", "paradiddle", "doubles", "traded", "roll", "plain")) > 10, reached
