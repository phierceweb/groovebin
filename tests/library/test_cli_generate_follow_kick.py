"""`groovebin generate --follow FILE --follow-kick` end to end: the drums written, the listing's counts against the file,
and what is refused, in order."""

import pytest
from follow_cli_fixture import BAR, HAT, KEYSWITCH, KICK, LANE, RIDE, SNARE, bar, bars_file, meter, riff, runner, tempo, track
from smf_bytes import csv_row, write_csv

from groovebin.cli import main
from groovebin.library.index import build
from groovebin.library.search import search
from groovebin.maps import drum_map
from groovebin.song import merged, meter_map, tempo_map

SIDESTICK, STICKS = (drum_map("addictive-drums-2").find(term) for term in ("sidestick", "sticks"))
BACK = {4, 12}
#: Two bars that ask for a kick on 0, 6 and 10 of each: every strum there is on a new note. The one on 2 asks for none.
ASKS = [(0, 2, 40, 90), (2, 2, 40, 80), (6, 2, 43, 90), (10, 4, 45, 90), (16, 2, 40, 90), (22, 2, 43, 90), (26, 4, 45, 90)]
FLAT = [(s, 2) for s in range(0, 32, 2)]      # an eighth-note line on one note at one velocity: no kick asked for
FOUR = [meter(4, 4), tempo(120, 0)]
SNARES = "a snare on 2 and 4"
NO_FIGURE = "no beat has its snare on 2 and 4 alone"


def index(folder, **patterns):
    """A library of one-bar beats tagged 120 bpm, each (kicks, snares, hand[, sidesticks[, sticks]]), and its patterns' ids."""
    rows = [csv_row(f"g/{name}.mid", "Grooves", f"Verse 0{i}", "Rock", "4/4", "120", True, "0.5", "0.7",
                    bars_file(bar(kicks, snares, hand)
                              + [(s * 240, pitch, 90) for pitch, on in zip((SIDESTICK, STICKS), more, strict=False) for s in on]))
            for i, (name, (kicks, snares, hand, *more)) in enumerate(patterns.items())]
    db = folder / "lib.sqlite"
    build(db, csv_path=write_csv(folder / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    return db, {row["file"].split("/")[-1].removesuffix(".mid"): row["id"] for row in search(db)}


@pytest.fixture(scope="module")
def drums(tmp_path_factory):
    """`hands` has the riff's kicks and a snare on 14 too many, so its kick is no figure; `figure` has a kick on 2,
    where bar 1 of the riff has a strum and bar 2 none."""
    return index(tmp_path_factory.mktemp("cli-generate-follow-kick"),
                 hands=([0, 6, 10], [4, 12, 14], RIDE), figure=([0, 2, 8], [4, 12], HAT))


def kicking(db, tmp_path, capsys):
    run = runner(db, tmp_path, capsys)
    return lambda value, *options, **out: run(value, "--follow-kick", *options, **out)


@pytest.fixture
def follow(drums, tmp_path, capsys):
    return kicking(drums[0], tmp_path, capsys)


def steps(song, pitch, bars=2):
    """The sixteenths, bar by bar, nearest the strokes of ``pitch`` in the file."""
    found = [set() for _ in range(bars)]
    for n in merged(song).notes:
        k, step = divmod(round(n.tick / (song.ppq // 4)), 16)
        if n.pitch == pitch and k < bars:
            found[k].add(step)
    return found


def test_a_files_riff_gets_a_kick_under_a_real_beats_hands_end_to_end(follow, drums, tmp_path):
    rc, lines, err, song = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR)))
    ids = drums[1]
    assert (rc, err) == (0, "")
    assert steps(song, KICK) == [{0, 2, 6, 10}, {0, 6, 10}] and steps(song, SNARE) == [BACK, BACK]
    assert steps(song, RIDE) == [{0, 8}, {0, 8}] and steps(song, HAT) == [set(), set()]
    assert len(merged(song).notes) == 15
    assert lines == ["pool: 2 beat bar(s) from 2 pattern(s)",
                     "seed 3: 2 bar(s) of 4/4, 15 note(s) in addictive-drums-2",
                     f"  bar 1   beat {ids['hands']} bar 1 of 1, 1 added, 1 left out",
                     f"  bar 2   beat {ids['hands']} bar 1 of 1, 0 added, 1 left out",
                     "follows riff.mid: 2 bar(s), 7 strum(s) on 1 track(s)",
                     f"  kick: 6 from the riff, 1 from the kick of {ids['figure']}; {SNARES}; 1 stroke(s) added, 2 left out",
                     "  2 of 2 pattern(s) are a beat at 120 bpm", f"out : {tmp_path / 'out.mid'}"]
    assert meter_map(song).changes == ((0, 4, 4),) and round(tempo_map(song).bpm(0)) == 120


@pytest.mark.parametrize(("pattern", "notes", "kicks", "line"), [
    (([0, 6, 9], [4, 12, 14], HAT), ASKS, {0, 6, 10}, f"6 from the riff, {NO_FIGURE}; {SNARES}; 2 stroke(s) added, 4 left out"),
    (([0, 6, 9], [4, 12, 14], HAT), FLAT, {0, 6, 9},
     f"the picked beat's own, the riff asks for none and {NO_FIGURE}; {SNARES}; 0 stroke(s) added, 2 left out"),
    (([4, 12], [4, 12], HAT), FLAT, {4, 12},
     f"the picked beat's own, the riff asks for none; {SNARES}; 0 stroke(s) added, 0 left out"),
])
def test_the_listing_says_where_the_kick_is_from_with_no_figure_and_with_none_asked_for(tmp_path, capsys, pattern, notes,
                                                                                        kicks, line):
    follow = kicking(index(tmp_path, only=pattern)[0], tmp_path, capsys)
    rc, lines, _, song = follow(riff(tmp_path / "riff.mid", track(notes, meta=FOUR)))
    assert rc == 0 and lines[-3] == f"  kick: {line}"
    assert steps(song, KICK) == [kicks] * 2 and steps(song, SNARE) == [BACK] * 2


def test_a_riff_that_asks_for_none_still_gets_the_figures_kick(tmp_path, capsys):
    db, ids = index(tmp_path, only=([0, 10], [4, 12], HAT))
    _, lines, _, song = kicking(db, tmp_path, capsys)(riff(tmp_path / "riff.mid", track(FLAT, meta=FOUR)))
    assert lines[-3] == f"  kick: 0 from the riff, 4 from the kick of {ids['only']}; {SNARES}; 0 stroke(s) added, 0 left out"
    assert steps(song, KICK) == [{0, 10}] * 2


def test_a_sidestick_backbeat_comes_out_a_snare(tmp_path, capsys):
    db, ids = index(tmp_path, only=([0, 6], [], HAT, [4, 12]))
    _, lines, _, song = kicking(db, tmp_path, capsys)(riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR)))
    assert steps(song, SNARE) == [BACK] * 2 and steps(song, SIDESTICK) == [set()] * 2
    assert lines[-3] == f"  kick: 6 from the riff, 0 from the kick of {ids['only']}; {SNARES}; 6 stroke(s) added, 4 left out"


@pytest.mark.parametrize(("bars", "strums"), [(1, 4), (3, 11), (5, 18)])
def test_bars_repeats_the_riffs_kick_or_cuts_it_and_the_strums_are_the_phrases(follow, tmp_path, bars, strums):
    _, lines, _, song = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR)), "--bars", bars)
    assert f"follows riff.mid: {bars} bar(s), {strums} strum(s) on 1 track(s)" in lines
    assert steps(song, KICK, bars) == ([{0, 2, 6, 10}, {0, 6, 10}] * 3)[:bars]


def test_every_track_and_keyswitch_is_a_strum_unless_named_and_the_listing_counts_the_tracks_with_one(follow, tmp_path):
    """A track of the meter alone, the riff, a note on 14 of bar 1 and a keyswitch on 14 of bar 2, each another note
    than the strums beside it."""
    made = riff(tmp_path / "riff.mid", track([], meta=FOUR), track(ASKS), track([(14, 1, 30, 90)]),
                track([(30, 1, KEYSWITCH, 90)]))
    for options, strums, tracks, extra in (((), 9, 3, [{14}, {14}]), (("--follow-map", "ezbass"), 8, 2, [{14}, set()]),
                                           (("--follow-track", 2), 7, 1, [set(), set()]),
                                           (("--follow-track", 2, "--follow-track", 4), 8, 2, [set(), {14}])):
        _, lines, _, song = follow(made, *options, "--force")
        assert f"follows riff.mid: 2 bar(s), {strums} strum(s) on {tracks} track(s)" in lines
        assert [k & {14} for k in steps(song, KICK)] == extra


def test_with_bars_the_strums_counted_are_the_phrases_and_the_tracks_the_whole_riffs(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR), track([(30, 1, 45, 90)]))
    for bars, strums in ((1, 4), (2, 8), (4, 16)):
        lines = follow(made, "--bars", bars, "--force")[1]
        assert f"follows riff.mid: {bars} bar(s), {strums} strum(s) on 2 track(s)" in lines


def test_the_kick_is_on_the_sixteenth_nearest_a_strum_played_off_the_grid(follow, tmp_path):
    """Every note a 40th of a quarter late: the kick is on the grid, but for the timing's 5 ticks of 960."""
    made = riff(tmp_path / "riff.mid", track([(s + 0.1, n, p, v) for s, n, p, v in ASKS], meta=FOUR))
    song = follow(made)[3]
    assert steps(song, KICK) == [{0, 2, 6, 10}, {0, 6, 10}]
    assert all(abs(n.tick - round(n.tick / 240) * 240) <= 5 for n in merged(song).notes if n.pitch == KICK)


def test_level_and_map_reach_the_phrase_and_crash_adds_nothing_without_a_fill(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR))
    rc, lines, _, song = follow(made, "--level", "--crash", "--map", "gm", "--bars", 8)
    gm = drum_map("gm")
    assert rc == 0 and lines[1].endswith(" in gm") and any(line.startswith("  velocities levelled") for line in lines)
    assert not any("crash" in line for line in lines) and {n.pitch for n in merged(song).notes} == {
        gm.find("kick"), gm.find("snare"), gm.find(drum_map("addictive-drums-2").term(RIDE))}


def test_unmapped_reaches_the_phrase(tmp_path, capsys):
    """The only beat clicks the sticks on 2 and 10 of its bar, which drum-kit-designer has no note for."""
    db, _ = index(tmp_path, only=([0, 6], [4, 12], HAT, [], [2, 10]))
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR))
    for how, said, strokes in (("keep", "pitch kept", 4), ("drop", "dropped", 0)):
        _, lines, _, song = kicking(db, tmp_path, capsys)(made, "--map", "drum-kit-designer", "--unmapped", how, "--force")
        assert any(line.startswith(f"  no drum-kit-designer counterpart, {said}: ") for line in lines)
        assert sum(n.pitch == STICKS for n in merged(song).notes) == strokes


def test_the_files_tempo_is_written_and_the_beats_read_at_its_fastest(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=[meter(4, 4), tempo(100, 0), tempo(150, BAR)]))
    _, lines, _, song = follow(made)
    assert lines[-2] == "  2 of 2 pattern(s) are a beat at 150 bpm"
    assert [(t, round(60_000_000 / usec)) for t, usec in tempo_map(song).points] == [(0, 100), (2 * BAR, 150)]
    _, lines, _, song = follow(riff(tmp_path / "bare.mid", track(ASKS)), "--force")
    assert lines[-2] == "  2 of 2 pattern(s) are a beat at their own tempo" and tempo_map(song).defaulted


def test_the_same_seed_writes_the_same_file(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR))
    for out in ("a.mid", "b.mid"):
        follow(made, "--bars", 8, out=out)
    assert (tmp_path / "a.mid").read_bytes() == (tmp_path / "b.mid").read_bytes()


def test_a_skipped_meter_is_said(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS))
    data = made.read_bytes()
    made.write_bytes(data.replace(b"MTrk" + data[18:22], b"MTrk" + (int.from_bytes(data[18:22], "big") + 8).to_bytes(4, "big")
                                  + b"\x00\xff\x58\x04\x00\x02\x18\x08"))
    rc, lines, _, _ = follow(made)
    assert rc == 0 and lines[-2].startswith("riff.mid: 1 time signature(s) were skipped")


GIVE = "--follow-kick goes with --follow: give the riff"
A_FILE = "--follow-kick reads a --follow file, not a typed lane"
NO_FILL = "--follow-kick writes no fill: leave out --fills"
IN_3_4 = "--follow-kick writes a kick around a snare on beats 2 and 4: riff.mid is in 3/4"
THREE = [meter(3, 4), tempo(120, 0)]


@pytest.mark.parametrize("options", [(), ("--fills",), ("--rhythm", "kick=x...............")])
def test_the_flag_is_refused_without_a_riff(drums, tmp_path, capsys, options):
    out = tmp_path / "x.mid"
    rc = main(["generate", "--meter", "4/4", "--bars", "2", "--follow-kick", "--db", str(drums[0]), "-o", str(out), *options])
    assert (rc, capsys.readouterr(), out.exists()) == (1, ("", f"groovebin: {GIVE}\n"), False)


@pytest.mark.parametrize(("lane", "options", "message"), [
    (LANE, (), A_FILE), (LANE, ("--fills",), A_FILE), (LANE, ("--rhythm", "kick=x"), A_FILE),
    (LANE, ("--follow-track", "1"), "--follow-track reads a --follow file, not a typed lane"),
    ("riff", (), "no file at riff, and a riff lane holds only x, - and . steps, with | between bars"),
    ("gone.mid", ("--fills",), "no file at gone.mid"),
])
def test_a_typed_lane_and_a_missing_file_are_refused(follow, tmp_path, lane, options, message):
    rc, lines, err, _ = follow(lane, "--meter", "4/4", *options)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


@pytest.mark.parametrize(("meta", "options", "message"), [
    (FOUR, ("--fills",), NO_FILL),
    (FOUR, ("--fills", "--rhythm", "kick=x"), "pick by one rhythm: --follow or --rhythm"),
    (THREE, ("--fills",), NO_FILL), (THREE, (), IN_3_4), (THREE, ("--meter", "4/4"), IN_3_4), (THREE, ("--meter", "3/4"), IN_3_4),
    (THREE, ("--bars", 0), IN_3_4),
    (THREE, ("--meter", ""), "bad meter '': N/D with D a power of two and a bar of at least a sixteenth note"),
    (THREE, ("--follow-map", "gm"),
     "--follow-map gm is a drum map: it names a bass map, whose keyswitches are not riff notes"),
    ([meter(2, 2)], (), IN_3_4.replace("3/4", "2/2")),
    ([meter(2, 2)], ("--meter", "4/4"), IN_3_4.replace("3/4", "2/2")),
    ([meter(4, 4), meter(3, 4, BAR)], (), "riff.mid: the riff changes meter at bar 2, from 4/4 to 3/4: it is followed in one meter"),
    (FOUR, ("--meter", "3/4"), "--meter 3/4: riff.mid is in 4/4"),
    (FOUR, ("--role", "chorus"), "no beat bars in the index for meter 4/4, role 'chorus'"),
    (FOUR, ("--bars", 0), "a phrase of 0 bar(s): 1 to 4096"),
    ([meter(4, 4), tempo(1000, 0)], (), "none of the 2 pattern(s) is a beat at 1000 bpm: every bar of a beat has a kick, a snare or "
     "sidestick on a beat after the first, 2 timekeeping strokes or more and no tom, and plays at most 13.1 strokes a second, "
     "at most 5.4 of them timekeeping"),
])
def test_a_file_is_refused_and_nothing_is_written(follow, tmp_path, meta, options, message):
    rc, lines, err, _ = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=meta)), *options)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


@pytest.mark.parametrize(("meta", "options", "said"), [(FOUR, ("--fills",), NO_FILL), (THREE, (), "already exists"),
                                                       (FOUR, (), "already exists")])
def test_an_output_that_is_there_is_refused_after_fills_and_before_the_riffs_meter(follow, tmp_path, meta, options, said):
    (tmp_path / "out.mid").write_bytes(b"kept")
    rc, _, err, _ = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=meta)), *options)
    assert rc == 1 and said in err and (tmp_path / "out.mid").read_bytes() == b"kept"


def test_the_riff_file_is_never_written_over(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR))
    before = made.read_bytes()
    rc, _, err, _ = follow(made, "--force", out="riff.mid")
    assert rc == 1 and "would overwrite the input" in err and made.read_bytes() == before
