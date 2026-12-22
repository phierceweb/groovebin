"""`phrase` options for the joins between picked bars: a crash after each fill, velocities levelled."""

import random
import statistics
from itertools import pairwise
from types import SimpleNamespace

import pytest
from doc_sentences import CHANGELOG_0_11_0, holds, section
from smf_bytes import csv_row, pattern_file, write_csv

from groovebin.events import Note
from groovebin.library.generate import load_pool, phrase, phrase_song
from groovebin.library.generate_joins import crashed, levelled
from groovebin.library.index import build
from groovebin.library.pattern import SIXTEENTH, bar_ticks
from groovebin.maps import drum_map
from groovebin.midi import read, write

KICK, SNARE, HAT, RIDE, CRASH, TOM = 36, 38, 49, 60, 77, 71
SPAN = bar_ticks((4, 4))


def groove(velocity, extra=()):
    notes = [(0, KICK, velocity), (1920, KICK, velocity), (960, SNARE, velocity), (2880, SNARE, velocity),
             *((t, HAT, velocity) for t in range(0, SPAN, 480)), *extra]
    return pattern_file(960, [(t, p, v, 120) for t, p, v in notes])


LOUD, SOFT = groove(120), groove(40)
CRASHED = groove(90, [(0, CRASH, 110)])
FILL = pattern_file(960, [(t, TOM, 100, 120) for t in range(0, 1920, 240)] + [(t, SNARE, 110, 120) for t in range(1920, SPAN, 240)])
LATE = pattern_file(960, [(t, p, 60, 120) for t, p in ((480, KICK), (960, SNARE), (2400, KICK), (2880, SNARE))]
                    + [(t, HAT, 60, 120) for t in range(480, SPAN, 480)])


@pytest.fixture(scope="module")
def pool(tmp_path_factory):
    root = tmp_path_factory.mktemp("joins")
    lines = [csv_row(f"{name}.mid", "Kit", name, "Rock", "4/4", "100", beat, "0.5", "0.5", data)
             for name, data, beat in (("loud", LOUD, True), ("soft", SOFT, True), ("crashed", CRASHED, True),
                                      ("fill", FILL, False))]
    db = root / "library.sqlite"
    build(db, csv_path=write_csv(root / "csv" / "MidiDb.csv", lines), map_name="addictive-drums-2")
    return load_pool(db, sig=(4, 4), fills=True)


@pytest.fixture(scope="module")
def late_pool(tmp_path_factory):
    """One groove with nothing in its first 32nd note, and the fill: every crash takes the fill bar's loudest note."""
    root = tmp_path_factory.mktemp("late")
    lines = [csv_row(f"{name}.mid", "Kit", name, "Rock", "4/4", "100", beat, "0.5", "0.5", data)
             for name, data, beat in (("late", LATE, True), ("fill", FILL, False))]
    db = root / "library.sqlite"
    build(db, csv_path=write_csv(root / "csv" / "MidiDb.csv", lines), map_name="addictive-drums-2")
    return load_pool(db, sig=(4, 4), fills=True)


def bars_of(ph):
    return [[n for n in ph.notes if k * SPAN <= n.tick < (k + 1) * SPAN] for k in range(len(ph.picks))]


def level(bar):
    return statistics.median(n.velocity for n in bar if n.pitch in (KICK, SNARE))


def test_without_levelling_the_bars_keep_their_own_velocities(pool):
    jumps = [abs(level(b) - level(bars_of(ph)[0])) for seed in range(20)
             for ph in [phrase(pool, bars=8, seed=seed)] for b in bars_of(ph)]
    assert max(jumps) > 60


def test_levelling_brings_every_bar_to_the_first_bars_kick_and_snare_median(pool):
    for seed in range(20):
        ph = phrase(pool, bars=8, seed=seed, fills=True, level=True)
        assert ph.level == level(ph.picks[0].bar.notes)
        # humanising moves a velocity by up to 6 after the levelling, and rounding by half
        assert all(abs(level(b) - ph.level) <= 6.5 for b in bars_of(ph)), seed


def test_levelling_keeps_the_picks_and_the_timing(pool):
    plain, levelled = phrase(pool, bars=8, seed=3, fills=True), phrase(pool, bars=8, seed=3, fills=True, level=True)
    assert plain.picks == levelled.picks
    assert [n.tick for n in plain.notes] == [n.tick for n in levelled.notes]
    assert levelled.level == level([n for n in plain.picks[0].bar.notes])


def downbeat(ph, k):
    return [n.pitch for n in ph.notes if abs(n.tick - k * SPAN) < SIXTEENTH // 2]


def test_a_crash_lands_on_the_downbeat_after_each_fill_in_place_of_the_hat(pool):
    for seed in range(20):
        ph = phrase(pool, bars=9, seed=seed, fills=True, crash=True)
        added = tuple(k for k in (4, 8) if ph.picks[k].bar.id != _crashed_id(pool))
        assert ph.crashes == added, seed
        for k in (4, 8):
            assert downbeat(ph, k).count(CRASH) == 1, (seed, k)
            assert (HAT in downbeat(ph, k)) == (k not in added), (seed, k)


def _crashed_id(pool):
    return next(b.id for b in pool.bars if any(n.pitch == CRASH for n in b.notes))


def test_no_crash_after_a_fill_that_ends_the_phrase(pool):
    ph = phrase(pool, bars=8, seed=1, fills=True, crash=True)
    assert ph.picks[-1].fill and 7 not in ph.crashes and all(k < 8 for k in ph.crashes)


def test_the_crash_is_written_in_the_phrases_map(pool):
    ph = phrase(pool, bars=5, seed=2, fills=True, crash=True, map_name="gm")
    assert 49 in downbeat(ph, 4)


@pytest.mark.parametrize("level", [False, True])
@pytest.mark.parametrize("pool_name", ["pool", "late_pool"])
def test_the_phrase_holds_the_crashes_crashed_puts_on_its_bars_moved_only_by_humanising(request, monkeypatch, level,
                                                                                       pool_name):
    """Over 40 seeds of 9 bars with fills, with notes on each crash's downbeat and with none: with humanising off,
    each crash in the phrase is the one `crashed` puts on the bars as picked, levelled first with ``level``; with it
    on, it is within 5 ticks and 6 velocity of that, and some crashes have moved in each."""
    pool = request.getfixturevalue(pool_name)
    flat = {}
    with monkeypatch.context() as patched:
        patched.setattr("groovebin.library.generate.humanise", lambda notes, rng, end: list(notes))
        for seed in range(40):
            flat[seed] = phrase(pool, bars=9, seed=seed, fills=True, crash=True, level=level)
    checked = moved = louder_or_softer = 0
    for seed in range(40):
        ph = phrase(pool, bars=9, seed=seed, fills=True, crash=True, level=level)
        maps = [p.bar.map for p in ph.picks]
        bars = [list(p.bar.notes) for p in ph.picks]
        bars = levelled(bars, maps)[0] if level else bars
        got, added = crashed(ph.picks, bars, maps)
        assert added == ph.crashes == flat[seed].crashes, seed
        for k in added:
            (want,) = [n for n in got[k] if n not in bars[k]]
            (exact,) = [n for n in flat[seed].notes if n.pitch == CRASH and n.tick == k * SPAN]
            assert (exact.velocity, exact.channel) == (want.velocity, want.channel), (seed, k)
            near = [n for n in ph.notes if n.pitch == CRASH and abs(n.tick - k * SPAN) <= 5]
            assert len(near) == 1 and abs(near[0].velocity - want.velocity) <= 6, (seed, k)
            checked, moved = checked + 1, moved + (near[0].tick != k * SPAN)
            louder_or_softer += near[0].velocity != want.velocity
    assert checked > 20 and moved and louder_or_softer


def test_without_the_options_nothing_is_added(pool):
    ph = phrase(pool, bars=8, seed=5, fills=True)
    assert (ph.crashes, ph.level) == ((), None)


def test_a_crash_is_on_the_channel_of_the_bar_it_lands_in_when_its_downbeat_is_empty():
    fill = [Note(t, 120, 1, 45, 100) for t in range(0, SPAN, 480)]
    after = [Note(t, 120, 1, 42, 80) for t in range(480, SPAN, 480)]
    bars, added = crashed([SimpleNamespace(fill=True), SimpleNamespace(fill=False)], [fill, after], ["gm", "gm"])
    assert added == (1,) and {n.channel for n in bars[1]} == {1}


def test_a_crash_with_no_note_on_either_side_of_the_join_is_on_channel_10_at_velocity_100():
    bars, added = crashed([SimpleNamespace(fill=True), SimpleNamespace(fill=False)], [[], []], ["gm", "gm"])
    assert added == (1,) and bars[1] == [Note(0, SIXTEENTH, 10, drum_map("gm").find("cymbal 1"), 100)]


def test_a_crash_on_an_empty_downbeat_is_as_loud_as_the_fills_loudest_note_on_the_bars_channel_else_the_fills():
    """Nothing on the downbeat after the fill, whose loudest note is a tom, neither its first nor its last, nor its
    highest or lowest, and not its snare: a later note in the bar, louder than the fill, gives the crash its channel
    and not its velocity."""
    fill = [Note(960, 100, 6, 47, 50), Note(1920, 100, 6, 45, 90), Note(2880, 100, 6, 38, 70), Note(3360, 100, 6, 50, 60)]
    picks, crash = [SimpleNamespace(fill=f) for f in (False, True, False)], drum_map("gm").find("cymbal 1")
    assert crashed(picks, [[], fill, []], ["gm"] * 3)[0][2] == [Note(0, SIXTEENTH, 6, crash, 90)]
    later = Note(720, 100, 12, 38, 110)
    assert crashed(picks, [[], fill, [later]], ["gm"] * 3)[0][2] == [later, Note(0, SIXTEENTH, 12, crash, 90)]


def test_a_crash_on_a_downbeat_with_notes_is_as_loud_as_the_loudest_there_and_replaces_only_the_downbeat_hat():
    """Less than a 32nd (120 ticks) from the downbeat counts as on it. In the first case the loudest note there is a
    tom at 110 ticks, one of two toms, neither first nor last there, and the hat the crash replaces is quieter and past
    a 64th; a louder snare and another hat sit just past the 32nd. In the second the loudest note there is the hat it
    replaces, at 119 ticks; a louder hat at 120 is kept and does not count. The fill is quieter and on another
    channel."""
    fill = [Note(480, 100, 6, 45, 50), Note(960, 100, 6, 47, 95)]
    picks, crash = [SimpleNamespace(fill=f) for f in (False, True, False)], drum_map("gm").find("cymbal 1")
    bar = [Note(10, 100, 11, 36, 60), Note(90, 100, 11, 42, 75), Note(110, 100, 11, 47, 105), Note(115, 100, 11, 45, 70),
           Note(125, 100, 11, 42, 66), Note(130, 100, 11, 38, 120), Note(720, 100, 11, 42, 65)]
    assert crashed(picks, [[], fill, bar], ["gm"] * 3)[0][2] == [bar[0], *bar[2:], Note(0, SIXTEENTH, 11, crash, 105)]
    hat_loudest = [Note(10, 100, 11, 36, 60), Note(70, 100, 11, 38, 75), Note(119, 100, 11, 42, 112),
                   Note(120, 100, 11, 42, 116)]
    assert crashed(picks, [[], fill, hat_loudest], ["gm"] * 3)[0][2] == \
        [hat_loudest[0], hat_loudest[1], hat_loudest[3], Note(0, SIXTEENTH, 11, crash, 112)]


CRASH_USAGE = (
    "`--crash` works on the bars before timing and velocity are humanised.",
    "It puts a crash — the map's `cymbal 1` — on the downbeat after each fill, in place of the hands (the hi-hat but "
    "not its pedal, and the ride) on that downbeat.",
    "The downbeat is the bar's first 32nd note: a note that starts in it is on the downbeat.",
    "The crash is as loud as the loudest note on the downbeat, else the loudest note in the fill bar, a crash it "
    "took itself included, else velocity 100.",
    "A bar with a `cymbal` note (a term starting `cymbal`, which the ride's is not) on its downbeat already is left "
    "alone, and a fill that ends the phrase gets none.")
CRASH_DOCSTRING = (
    "A crash — the bar's map's ``cymbal 1`` — on the downbeat of each bar after a fill, in place of the hands (the "
    "hi-hat but not its pedal, and the ride) on that downbeat, and the bars (0-based) that took one.",
    "The downbeat is the bar's first 32nd note: a note that starts in it is on the downbeat.",
    "The crash is as loud as the loudest note on the downbeat, else the loudest note in the fill bar, a crash it "
    "took itself included, else velocity 100, on the channel of the bar's first note on the downbeat, in the order "
    "the bar holds them, else of the bar's first note, else of the fill bar's first, else 10.",
    "A bar with a ``cymbal`` note (a term starting ``cymbal``, which the ride's is not) on its downbeat already is left "
    "alone.")
GM = drum_map("gm")
JOIN_PITCHES = (36, 38, 42, 44, 46, 51, 53, 49, 57, 52, 45, 47)
JOIN_TICKS = (0, 1, 60, 119, 120, 121, 240, 960)


def joins(number):
    """Two to four bars of gm notes on three channels, starting on the bar line, inside its first 32nd note, on its
    edge or just past it, or later; some bars empty, fills drawn."""
    rng = random.Random(number)
    count = rng.randint(2, 4)
    picks = [SimpleNamespace(fill=rng.random() < 0.6) for _ in range(count)]
    bars = [[Note(rng.choice(JOIN_TICKS), 100, rng.choice((6, 10, 12)), rng.choice(JOIN_PITCHES), rng.randint(1, 127))
             for _ in range(rng.choice((0, 0, 1, 3, 6)))] for _ in range(count)]
    return picks, bars


def rows(notes):
    return sorted((n.tick, n.length, n.channel, n.pitch, n.velocity) for n in notes)


def word(note):
    return (GM.term(note.pitch) or "").split()[:1]


def hands(note):
    """The page's hands: the hi-hat but not its pedal, and the ride."""
    return word(note) == ["ride"] or (word(note) == ["hihat"] and not GM.term(note.pitch).startswith("hihat pedal"))


def test_the_crash_sentences_hold_over_generated_joins():
    """The usage page's and the docstring's sentences as a predicate; each case they tell apart is reached."""
    first = SPAN // 4 // 8
    reached = dict.fromkeys(("crash on notes", "crash after a fill's notes", "crash at 100", "edge counted",
                             "past the edge left", "pedal kept", "ride replaced", "hat replaced", "cymbal left alone",
                             "cymbal past the edge", "after a groove bar", "fill's own crash counted",
                             "two channels on the downbeat", "the bar's first note off the downbeat on another channel",
                             "two channels in the bar, none on the downbeat", "two channels in the fill, none after"), 0)
    for number in range(3000):
        picks, bars = joins(number)
        got, added = crashed(picks, bars, ["gm"] * len(bars))
        assert got[0] == bars[0] and len(got) == len(bars), number
        for k in range(1, len(bars)):
            down = [n for n in bars[k] if n.tick < first]
            if not picks[k - 1].fill or any(word(n) == ["cymbal"] for n in down):
                assert got[k] == bars[k] and k not in added, number
                reached["after a groove bar" if not picks[k - 1].fill else "cymbal left alone"] += 1
                continue
            fill = got[k - 1]
            loud = [n.velocity for n in down] or [n.velocity for n in fill] or [100]
            (crash,) = [n for n in got[k] if n not in bars[k]]
            assert (crash.tick, crash.pitch, crash.velocity, k in added) == (0, GM.find("cymbal 1"), max(loud), True)
            assert crash.channel == (down[0].channel if down else bars[k][0].channel if bars[k] else
                                     fill[0].channel if fill else 10), number
            reached["two channels on the downbeat"] += len({n.channel for n in down}) > 1
            reached["the bar's first note off the downbeat on another channel"] += bool(
                down and bars[k][0] not in down and bars[k][0].channel != down[0].channel)
            reached["two channels in the bar, none on the downbeat"] += not down and len({n.channel for n in bars[k]}) > 1
            reached["two channels in the fill, none after"] += not bars[k] and len({n.channel for n in fill}) > 1
            reached["fill's own crash counted"] += not down and fill != bars[k - 1]
            assert rows(n for n in got[k] if n is not crash) == rows(n for n in bars[k] if n not in down or not hands(n))
            reached["crash on notes" if down else "crash after a fill's notes" if fill else "crash at 100"] += 1
            reached["edge counted"] += any(n.tick == first - 1 and n.velocity == max(loud) for n in down)
            reached["past the edge left"] += any(n.tick == first and n.velocity > max(loud) for n in bars[k])
            reached["pedal kept"] += any(GM.term(n.pitch).startswith("hihat pedal") for n in down)
            reached["ride replaced"] += any(word(n) == ["ride"] for n in down)
            reached["hat replaced"] += any(hands(n) and word(n) == ["hihat"] for n in down)
            reached["cymbal past the edge"] += any(word(n) == ["cymbal"] and n.tick == first for n in bars[k])
    assert all(reached.values()), reached
    usage = section("docs/usage.md", "### groovebin generate\n")
    assert all(holds(usage, sentence) for sentence in CRASH_USAGE)
    assert all(holds(crashed.__doc__ or "", sentence) for sentence in CRASH_DOCSTRING)
    assert holds(section(*CHANGELOG_0_11_0), "The usage page says that `generate --crash` works before timing and velocity "
                                       "are humanised, that the downbeat is the bar's first 32nd note, that the hi-hat "
                                       "pedal keeps its stroke, and how loud a crash is with nothing on the downbeat: "
                                       "the fill bar's loudest note, its own crash included, else velocity 100.")


def test_a_note_ends_where_the_next_of_its_pitch_starts(tmp_path):
    """Hats held over the next hat: the phrase keeps every stroke where it falls, and a reader pairs each."""
    held_hats = pattern_file(960, [(t, HAT, 90, 300) for t in range(0, SPAN, 240)] + [(0, KICK, 100, 120)])
    lines = [csv_row("held.mid", "Kit", "held", "Rock", "4/4", "100", True, "0.5", "0.5", held_hats)]
    db = tmp_path / "library.sqlite"
    build(db, csv_path=write_csv(tmp_path / "csv" / "MidiDb.csv", lines), map_name="addictive-drums-2")
    ph = phrase(load_pool(db, sig=(4, 4)), bars=4, seed=3)
    hats = sorted((n.tick, n.end) for n in ph.notes if n.pitch == HAT)
    assert len(hats) == 4 * 16 and all(end <= after for (_t, end), (after, _e) in pairwise(hats))
    assert [t.nested_ons for t in read(write(phrase_song(ph))).tracks] == [0, 0]
