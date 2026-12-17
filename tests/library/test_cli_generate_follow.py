"""`groovebin generate --follow`: a phrase picked to sit with a riff, from a MIDI file or a typed lane."""

import pytest
from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo
from smf_bytes import csv_row, pattern_file, write_csv
from test_drum_picker import library, mask

from groovebin.cli import main
from groovebin.library.groove import rhythm
from groovebin.library.index import build
from groovebin.maps import note_map
from groovebin.midi import read
from groovebin.song import merged, meter_map, tempo_map

PPQ = 480
STEP = PPQ // 4
BAR = 16 * STEP
KEYSWITCH = next(p for p in range(128) if note_map("ezbass").is_keyswitch(p))
LANE = "x---....x-------"                                   # a rest over beat 2
NOTES = [(0, 4), (8, 8), (16, 4), (24, 8)]                  # the same, twice, as (step, steps)
PLAIN = [(mask(0), mask(8)), (mask(0, 10), mask(8))]        # the one pattern that leaves beat 2 empty


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return library(tmp_path_factory.mktemp("cli-generate-follow"))


def track(spans, pitch=40, meta=()):
    """A track of ``(step, steps)`` notes, after ``(tick, message)`` metas."""
    timed = [(tick, 0, message) for tick, message in meta]
    for start, length in spans:
        timed.append((start * STEP, 2, Message("note_on", note=pitch, velocity=90)))
        timed.append(((start + length) * STEP, 1, Message("note_off", note=pitch, velocity=0)))
    out, last = MidiTrack(), 0
    for tick, _, message in sorted(timed, key=lambda t: t[:2]):
        out.append(message.copy(time=tick - last))
        last = tick
    return out


def meter(num, den, tick=0):
    return tick, MetaMessage("time_signature", numerator=num, denominator=den)


def tempo(bpm, tick):
    return tick, MetaMessage("set_tempo", tempo=bpm2tempo(bpm))


def riff(path, *tracks):
    MidiFile(type=1, ticks_per_beat=PPQ, tracks=list(tracks)).save(path)
    return path


@pytest.fixture
def follow(db, tmp_path, capsys):
    """Run `generate --follow VALUE …` on the library, -o beside it: (status, stdout lines, stderr, the song)."""
    def run(value, *options, out="out.mid"):
        rc = main([str(a) for a in ("generate", "--follow", value, "--seed", 3, "--db", db, "-o", tmp_path / out, *options)])
        text, err = capsys.readouterr()
        made = tmp_path / out
        return rc, text.splitlines(), err, read(made.read_bytes()) if rc == 0 else None
    return run


def played(song, bars):
    return [(b.kick, b.snare) for b in rhythm(merged(song).notes, meter_map(song), bars, "addictive-drums-2")]


def test_a_file_is_followed_end_to_end(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4), tempo(100, 0)]))
    rc, lines, err, song = follow(made)
    assert (rc, err) == (0, "")
    assert played(song, 2) == PLAIN
    assert lines[1].startswith("seed 3: 2 bar(s) of 4/4, ")
    assert lines[-4:-1] == [
        "  bar 2   beat " + lines[2].split()[3] + " bar 2 of 2",
        "follows riff.mid: 2 bar(s), 2 with a rest, 3 entries",
        "  0 kick(s) and 0 snare(s) in a rest, 3 of 3 entries met, 0 change(s) of pattern"]
    assert lines[-1] == f"out : {tmp_path / 'out.mid'}"
    assert meter_map(song).changes == ((0, 4, 4),) and round(tempo_map(song).bpm(0)) == 100


def test_a_lane_is_followed_end_to_end_at_the_first_picks_tempo(follow):
    rc, lines, err, song = follow(LANE, "--meter", "4/4", "--bars", 4)
    assert (rc, err) == (0, "")
    assert played(song, 4) == PLAIN * 2
    assert lines[-3:-1] == ["follows the typed lane: 4 bar(s), 4 with a rest, 5 entries",
                            "  0 kick(s) and 0 snare(s) in a rest, 5 of 5 entries met, 0 change(s) of pattern"]
    assert meter_map(song).changes == ((0, 4, 4),) and round(tempo_map(song).bpm(0)) == 120


def test_a_lane_past_the_length_of_a_file_name_is_a_lane(follow):
    rc, _, err, song = follow("|".join([LANE] * 16), "--meter", "4/4")
    assert (rc, err) == (0, "") and played(song, 16) == PLAIN * 8


def test_each_bar_with_a_conflict_is_named_and_strike_counts_the_misses(follow):
    """The riff rests on beat 4, where the fill strikes a snare; the fill has nothing on the entry at 1."""
    options = ("--meter", "4/4", "--bars", 5, "--fills")
    plain = follow("x-----------....", *options)[1]
    assert plain[-4:-1] == ["follows the typed lane: 5 bar(s), 5 with a rest, 5 entries",
                            "  0 kick(s) and 1 snare(s) in a rest, 4 of 5 entries met, 0 change(s) of pattern",
                            "  bar 4: 1 snare in a rest, 1 entry not met"]
    assert follow("x-----------....", *options, "--strike", out="s.mid")[1][-3] == (
        "  0 kick(s) and 1 snare(s) in a rest, 4 of 5 entries met, 0 change(s) of pattern, 8 miss(es)")


def test_a_conflict_line_counts_kicks_snares_and_entries(follow):
    """Every bar of the library has a kick or a snare in this riff's rest."""
    lines = follow("...........x....", "--meter", "4/4")[1]
    (said,) = [line for line in lines if line.startswith("  bar 1: ")]
    assert said == "  bar 1: 1 kick and 1 snare in a rest, 1 entry not met"


def test_a_kick_played_just_ahead_of_a_bar_line_is_listed_on_the_downbeat_it_sounds_on(tmp_path, capsys):
    """The library's one pattern: a kick on 1, one 10 ticks ahead of its second bar's line, and one on beat 2 of that
    bar."""
    early = pattern_file(960, [(0, 0x24, 100, 60), (3830, 0x24, 100, 60), (3840 + 960, 0x24, 100, 60)])
    row = csv_row("g/early.mid", "Grooves", "Verse 01", "Rock", "4/4", "120", True, "0.5", "0.7", early)
    db = tmp_path / "lib.sqlite"
    build(db, csv_path=write_csv(tmp_path / "lib" / "MidiDb.csv", [row]), map_name="addictive-drums-2")

    def said(lane):
        argv = ["generate", "--follow", lane, "--meter", "4/4", "--seed", "3", "--db", str(db), "-o", str(tmp_path / "o.mid"), "--force"]
        assert main(argv) == 0
        return capsys.readouterr().out.splitlines()

    assert said("x-------........|....x-----------")[-3:-1] == [
        "  1 kick(s) and 0 snare(s) in a rest, 2 of 2 entries met, 0 change(s) of pattern", "  bar 2: 1 kick in a rest"]
    assert said("x-------........|x-------........")[-2] == (
        "  0 kick(s) and 0 snare(s) in a rest, 2 of 2 entries met, 0 change(s) of pattern")


def test_strike_prefers_the_bar_that_strikes_on_the_riffs_notes(follow):
    """Every bar sits with a riff that never rests; only the second verse bar plays this one."""
    lane = "x---x---x-x-x-x-"
    wanted = (mask(0, 8, 10, 14), mask(4, 12))
    assert all(played(follow(lane, "--meter", "4/4", "--strike", "--seed", seed, "--force")[3], 1) == [wanted] for seed in range(8))
    assert {played(follow(lane, "--meter", "4/4", "--seed", seed, "--force")[3], 1)[0] for seed in range(8)} > {wanted}


def test_bars_repeats_the_riff_or_cuts_it(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4)]))
    assert played(follow(made, "--bars", 5)[3], 5) == (PLAIN * 3)[:5]
    assert played(follow(made, "--bars", 1, out="one.mid")[3], 2) == [PLAIN[0], (0, 0)]


def test_the_files_meter_stands_in_for_meter_and_4_4_for_a_file_with_none(follow, tmp_path):
    waltz = riff(tmp_path / "waltz.mid", track([(0, 12)], meta=[meter(3, 4)]))
    assert "no beat bars in the index for meter 3/4" in follow(waltz)[2]
    bare = riff(tmp_path / "bare.mid", track(NOTES))
    for meters in ((), ("--meter", "4/4")):
        rc, lines, _, _ = follow(bare, *meters, "--force")
        assert rc == 0 and "2 bar(s) of 4/4" in lines[1]


def test_the_files_tempo_is_written_up_to_the_phrases_end(follow, tmp_path):
    """The riff's last tempo is past the phrase; the others are read at 960 ticks a quarter note."""
    tempos = [tempo(100, 0), tempo(150, BAR + 7), tempo(90, 2 * BAR - 1), tempo(60, 2 * BAR)]
    made = riff(tmp_path / "riff.mid", track([], meta=tempos), track(NOTES))
    for options, expected in (((), [(0, 100), (2 * BAR + 14, 150), (4 * BAR - 2, 90)]), (("--bars", 1), [(0, 100)]),
                              (("--bars", 4), [(0, 100), (2 * BAR + 14, 150), (4 * BAR - 2, 90), (4 * BAR, 60)])):
        song = follow(made, "--follow-track", 2, *options, "--force")[3]
        assert [(t, round(60_000_000 / usec)) for t, usec in tempo_map(song).points] == expected
        assert song.ppq == 960


def test_a_file_with_no_tempo_writes_none(follow, tmp_path):
    song = follow(riff(tmp_path / "riff.mid", track(NOTES)))[3]
    assert tempo_map(song).defaulted


@pytest.mark.parametrize("options", [(), ("--follow-track", 1)])
def test_a_tempo_on_a_track_other_than_the_first_is_the_files(follow, tmp_path, options):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4)]), track([], meta=[tempo(100, 0)]))
    assert round(tempo_map(follow(made, *options)[3]).bpm(0)) == 100


def test_follow_track_reads_those_tracks_alone(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track([], meta=[meter(4, 4)]), track(NOTES), track([(4, 4), (40, 8)]))
    assert played(follow(made, "--follow-track", 2)[3], 2) == PLAIN
    assert "follows riff.mid: 2 bar(s), 2 with a rest, 3 entries" in follow(made, "--follow-track", 2, "--force")[1]
    for both in (("--follow-track", 2, "--follow-track", 3), ()):
        assert "follows riff.mid: 3 bar(s), 2 with a rest, 3 entries" in follow(made, *both, "--force")[1]


def test_follow_map_leaves_the_maps_keyswitches_out(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4)]), track([(0, 48)], pitch=KEYSWITCH))
    assert "follows riff.mid: 2 bar(s), 2 with a rest, 3 entries" in follow(made, "--follow-map", "ezbass")[1]
    assert "follows riff.mid: 2 bar(s), 0 with a rest, 1 entry" in follow(made, "--force")[1]


def test_a_skipped_meter_is_said(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES))
    data = made.read_bytes()
    made.write_bytes(data.replace(b"MTrk" + data[18:22], b"MTrk" + (int.from_bytes(data[18:22], "big") + 8).to_bytes(4, "big")
                                  + b"\x00\xff\x58\x04\x00\x02\x18\x08"))
    rc, lines, _, _ = follow(made)
    assert rc == 0 and lines[-2].startswith("riff.mid: 1 time signature(s) were skipped")


def test_fills_crash_level_and_map_work_as_they_do_without_a_riff(follow, db, tmp_path):
    rc, lines, _, song = follow(LANE, "--meter", "4/4", "--bars", 5, "--fills", "--crash", "--level", "--map", "gm")
    assert rc == 0 and lines[1].endswith(" in gm")
    assert "  a crash on the downbeat of bar 5, after the fill" in lines
    assert any(line.startswith("  velocities levelled") for line in lines) and song is not None


def test_the_same_seed_writes_the_same_file(follow, tmp_path):
    for out in ("a.mid", "b.mid"):
        follow(LANE, "--meter", "4/4", "--bars", 8, "--fills", "--strike", out=out)
    assert (tmp_path / "a.mid").read_bytes() == (tmp_path / "b.mid").read_bytes()


@pytest.mark.parametrize(("options", "message"), [
    (("--follow-track", "1"), "--follow-track goes with --follow: give the riff"),
    (("--follow-map", "ezbass"), "--follow-map goes with --follow: give the riff"),
    (("--strike",), "--strike goes with --follow: give the riff"),
    ((), None),
])
def test_the_riffs_flags_are_refused_without_a_riff(db, tmp_path, capsys, options, message):
    out = tmp_path / "x.mid"
    rc = main(["generate", "--meter", "4/4", "--bars", "2", "--db", str(db), "-o", str(out), *options])
    err = capsys.readouterr().err
    assert (rc, err, out.exists()) == ((0, "", True) if message is None else (1, f"groovebin: {message}\n", False))


@pytest.mark.parametrize(("options", "message"), [
    (("--bars", "2"), "generate needs --meter N/D, which only a --follow file can give in its place"),
    (("--meter", "4/4"), "generate needs --bars N, which only --follow can give in its place"),
])
def test_meter_and_bars_are_still_required_without_a_riff(db, tmp_path, capsys, options, message):
    rc = main(["generate", "--db", str(db), "-o", str(tmp_path / "x.mid"), *options])
    assert (rc, capsys.readouterr().err) == (1, f"groovebin: {message}\n") and not (tmp_path / "x.mid").exists()


@pytest.mark.parametrize(("lane", "options", "message"), [
    (LANE, (), "generate needs --meter N/D, which only a --follow file can give in its place"),
    (LANE, ("--meter", "4/4", "--follow-track", "1"), "--follow-track reads a --follow file, not a typed lane"),
    (LANE, ("--meter", "4/4", "--follow-map", "ezbass"), "--follow-map reads a --follow file, not a typed lane"),
    (LANE, ("--meter", "4/4", "--rhythm", "kick=x"), "pick by one rhythm: --follow or --rhythm"),
    (LANE, ("--meter", "3/4"), "bar 1 of the riff has 16 step(s): a bar of 3/4 has 12"),
    (LANE, ("--meter", "4/4", "--bars", "0"), "a phrase of 0 bar(s): 1 to 4096"),
    ("x---o...x-------", ("--meter", "4/4"), "x---o...x-------: a riff lane holds only x, - and . steps, with | between bars"),
    ("................", ("--meter", "4/4"), "the riff has no note"),
    ("", ("--meter", "4/4"), "bar 1 of the riff has 0 step(s): a bar of 4/4 has 16"),
    ("", ("--meter", "4/4", "--strike"), "bar 1 of the riff has 0 step(s): a bar of 4/4 has 16"),
    ("", ("--meter", "4/4", "--rhythm", "kick=x"), "pick by one rhythm: --follow or --rhythm"),
    (LANE, ("--meter", "4/4", "--rhythm", ""), "pick by one rhythm: --follow or --rhythm"),
    (LANE, ("--meter", ""), "bad meter '': N/D with D a power of two and a bar of at least a sixteenth note"),
    ("gone.mid", ("--meter", "4/4"), "no file at gone.mid"),
    ("riffs/gone", ("--meter", "4/4"), "no file at riffs/gone"),
])
def test_a_lane_or_a_missing_file_is_refused(follow, tmp_path, lane, options, message):
    rc, lines, err, _ = follow(lane, *options)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


@pytest.mark.parametrize(("tracks", "options", "message"), [
    ([track(NOTES)], ("--follow-map", "gm"), "--follow-map gm is a drum map: it names a bass map, whose keyswitches are not riff notes"),
    ([track([], meta=[meter(4, 4)]), track(NOTES)], ("--follow-track", "1"), "riff.mid has no riff note on the tracks read"),
    ([track(NOTES, pitch=KEYSWITCH)], ("--follow-map", "ezbass"), "riff.mid has no riff note on the tracks read"),
    ([track(NOTES)], ("--follow-track", "2"), "track 2 is not in riff.mid, which holds 1 track(s)"),
    ([track(NOTES, meta=[meter(4, 4), meter(3, 4, BAR)])], (),
     "riff.mid: the riff changes meter at bar 2, from 4/4 to 3/4: it is followed in one meter"),
    ([track(NOTES, meta=[meter(5, 32)])], (), "riff.mid: a bar of 5/32 holds no whole number of sixteenths: no riff is read in it"),
    ([track(NOTES, meta=[meter(4, 4)])], ("--meter", "3/4"), "--meter 3/4: riff.mid is in 4/4"),
    ([track(NOTES)], ("--meter", "3/4"), "--meter 3/4: riff.mid is in 4/4, as a file that names no meter is"),
    ([track(NOTES)], ("--meter", ""), "bad meter '': N/D with D a power of two and a bar of at least a sixteenth note"),
    ([track(NOTES)], ("--meter", "4/5"), "bad meter '4/5': N/D with D a power of two and a bar of at least a sixteenth note"),
])
def test_a_file_is_refused(follow, tmp_path, tracks, options, message):
    rc, lines, err, _ = follow(riff(tmp_path / "riff.mid", *tracks), *options)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


def test_a_meter_change_after_the_riffs_last_bar_is_no_refusal(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4), meter(3, 4, 2 * BAR)]))
    rc, _, _, song = follow(made, "--bars", 4)
    assert rc == 0 and meter_map(song).changes == ((0, 4, 4),)


def test_the_riff_file_is_never_written_over(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES))
    before = made.read_bytes()
    rc, _, err, _ = follow(made, "--force", out="riff.mid")
    assert rc == 1 and "would overwrite the input" in err and made.read_bytes() == before
