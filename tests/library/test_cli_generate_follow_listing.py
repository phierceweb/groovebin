"""`groovebin generate --follow`: the listing of misses, changes and beats, the tempo the rails are read at, and what
they refuse."""

import pytest
from follow_cli_fixture import (BAR, HAT, KICK, LANE, NOTES, SIX, SNARE, TWO, library, meter, missed, played, riff, runner,
                                tempo, track)
from smf_bytes import csv_row, pattern_file, write_csv

from groovebin.cli import main
from groovebin.library.index import build
from groovebin.maps import drum_map
from groovebin.midi import read
from groovebin.song import tempo_map


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return library(tmp_path_factory.mktemp("cli-generate-follow-listing"))


@pytest.fixture
def follow(db, tmp_path, capsys):
    return runner(db, tmp_path, capsys)


def test_the_listing_says_the_misses_the_changes_and_how_many_patterns_are_a_beat(follow, tmp_path):
    """Bar 1 sits with the plain pattern but for one note; bar 2 misses five of its notes there and none after a
    change."""
    notes = [(0, 4), (8, 6), (14, 2), (18, 2), (20, 4), (24, 4), (28, 4)]
    made = riff(tmp_path / "riff.mid", track(notes, meta=[meter(4, 4), tempo(120, 0)]))
    rc, lines, _, song = follow(made)
    assert rc == 0 and lines[-3:-1] == ["follows riff.mid: 2 bar(s), 1 miss(es), 1 change(s) of pattern",
                                        "  4 of 4 pattern(s) are a beat at 120 bpm"]
    assert missed(song, [{0, 8, 14}, {2, 4, 8, 12}]) == 1


def test_a_lane_is_read_at_each_patterns_own_tempo_and_says_so(follow):
    """The one bar that plays every note of this lane is a beat at 120 bpm and not at its own 400."""
    lane = "x---x---x-x-x-x-"
    for seed in range(8):
        rc, lines, _, song = follow(lane, "--meter", "4/4", "--seed", seed, "--force")
        assert rc == 0 and lines[-2] == "  3 of 4 pattern(s) are a beat at their own tempo"
        assert played(song, 1) != [TWO] and round(tempo_map(song).bpm(0)) == 120


def test_the_pick_is_the_bar_whose_kick_and_snare_are_on_the_riffs_notes(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(SIX, meta=[meter(4, 4), tempo(120, 0)]))
    for seed in range(8):
        rc, lines, _, song = follow(made, "--seed", seed, "--force")
        assert rc == 0 and played(song, 1) == [TWO] and "follows riff.mid: 1 bar(s), 0 miss(es), 0 change(s) of pattern" in lines


@pytest.mark.parametrize(("bars", "line"), [(8, "  4 of 4 pattern(s) are a beat at 200 bpm"),
                                            (12, "  2 of 4 pattern(s) are a beat at 400 bpm")])
def test_the_rails_are_read_at_the_riffs_fastest_tempo_up_to_the_phrases_end(follow, tmp_path, bars, line):
    """100 bpm, 200 from bar 3, 400 from bar 9: a phrase of 8 bars ends on the line the 400 starts on."""
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4), tempo(100, 0), tempo(200, 2 * BAR), tempo(400, 8 * BAR)]))
    rc, lines, _, _ = follow(made, "--bars", bars)
    assert rc == 0 and lines[-2] == line


def test_a_pool_with_no_beat_at_the_riffs_tempo_is_refused_and_nothing_is_written(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4), tempo(1000, 0)]))
    rc, lines, err, _ = follow(made)
    assert (rc, lines) == (1, []) and not (tmp_path / "out.mid").exists()
    assert err == ("groovebin: none of the 4 pattern(s) is a beat at 1000 bpm: every bar of a beat has a kick, a snare or "
                   "sidestick on a beat after the first, 2 timekeeping strokes or more and no tom, and plays at most 13.1 "
                   "strokes a second, at most 5.4 of them timekeeping\n")


def test_a_2_4_riff_gets_a_two_beat_whose_snare_and_hat_pedal_are_on_the_ands(tmp_path, capsys):
    """Kick on both beats, the snare and the hi-hat pedal on the "and"s and no other hand: a beat in 2/4 by its eighths
    and its pedal both; too busy at 1,000 bpm, where the refusal says 2/4's rule."""
    pedal = drum_map("addictive-drums-2").find("hihat pedal")
    two = [(0, KICK), (480, KICK), (240, SNARE), (720, SNARE), (240, pedal), (720, pedal)]
    rows = [csv_row("g/two.mid", "Grooves", "Verse 01", "Country", "2/4", "120", True, "0.5", "0.7",
                    pattern_file(480, [(tick, pitch, 90, 60) for tick, pitch in two], meter=(2, 4)))]
    db = tmp_path / "lib.sqlite"
    build(db, csv_path=write_csv(tmp_path / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    run = runner(db, tmp_path, capsys)
    lane = [(0, 2), (2, 2), (4, 2), (6, 2)]
    rc, lines, err, song = run(riff(tmp_path / "riff.mid", track(lane, meta=[meter(2, 4), tempo(120, 0)])))
    assert (rc, err) == (0, "") and lines[-3:-1] == ["follows riff.mid: 1 bar(s), 0 miss(es), 0 change(s) of pattern",
                                                     "  1 of 1 pattern(s) are a beat at 120 bpm"]
    sixteenth = song.ppq // 4
    assert sorted((round(n.tick / sixteenth), n.pitch) for n in song.tracks[1].notes) == sorted(
        (tick // 120, pitch) for tick, pitch in two)
    rc, lines, err, _ = run(riff(tmp_path / "fast.mid", track(lane, meta=[meter(2, 4), tempo(1000, 0)])), "--force")
    assert (rc, lines) == (1, [])
    assert err == ("groovebin: none of the 1 pattern(s) is a beat at 1000 bpm: every bar of a beat has a kick, a snare or "
                   "sidestick on an eighth after the first, 2 timekeeping strokes or more and no tom, and plays at most 13.1 "
                   "strokes a second, at most 5.4 of them timekeeping; in 2/4 the hi-hat's pedal is a timekeeping stroke\n")


def test_fills_with_no_fill_under_the_limit_are_refused_and_nothing_is_written(follow, tmp_path):
    made = riff(tmp_path / "riff.mid", track(NOTES, meta=[meter(4, 4), tempo(300, 0)]))
    rc, lines, err, _ = follow(made, "--bars", 4, "--fills")
    assert (rc, lines, err) == (1, [], "groovebin: none of the 1 fill bar(s) plays at most 13.1 strokes a second at 300 bpm\n")
    assert not (tmp_path / "out.mid").exists()
    assert follow(made, "--bars", 4)[0] == 0


def test_strike_is_not_an_option(db, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        main(["generate", "--follow", LANE, "--meter", "4/4", "--strike", "--db", str(db), "-o", str(tmp_path / "x.mid")])
    assert e.value.code == 2 and "unrecognized arguments: --strike" in capsys.readouterr().err
    assert not (tmp_path / "x.mid").exists()


def test_s_stands_for_seed(db, tmp_path, capsys):
    for flag, out in (("--s", "s.mid"), ("--seed", "seed.mid")):
        assert main(["generate", "--follow", LANE, "--meter", "4/4", flag, "5", "--db", str(db), "-o", str(tmp_path / out)]) == 0
        assert capsys.readouterr().out.splitlines()[1].startswith("seed 5: ")
    assert (tmp_path / "s.mid").read_bytes() == (tmp_path / "seed.mid").read_bytes()


def test_a_kick_played_just_ahead_of_a_bar_line_is_listed_on_the_downbeat_it_sounds_on(tmp_path, capsys):
    """The library's one pattern: a kick on 1 and a snare on 2; a kick 10 ticks ahead of its second bar's line, then
    a kick on 2 and a snare on 4. Each bar has its own kick, so it is a beat whatever is played onto its line."""
    early = pattern_file(960, [(0, KICK, 100, 60), (960, SNARE, 100, 60), (3830, KICK, 100, 60), (3840 + 960, KICK, 100, 60),
                               (3840 + 2880, SNARE, 100, 60), *((t, HAT, 70, 60) for t in (0, 1920, 3840, 5760))])
    row = csv_row("g/early.mid", "Grooves", "Verse 01", "Rock", "4/4", "120", True, "0.5", "0.7", early)
    db = tmp_path / "lib.sqlite"
    build(db, csv_path=write_csv(tmp_path / "lib" / "MidiDb.csv", [row]), map_name="addictive-drums-2")

    def said(lane):
        out = tmp_path / "o.mid"
        argv = ["generate", "--follow", lane, "--meter", "4/4", "--seed", "3", "--db", str(db), "-o", str(out), "--force"]
        assert main(argv) == 0
        return capsys.readouterr().out.splitlines()[-3], read(out.read_bytes())

    line, song = said("x---x-----------|x---x-------x---")
    assert line == "follows the typed lane: 2 bar(s), 0 miss(es), 0 change(s) of pattern"
    assert missed(song, [{0, 4}, {0, 4, 12}]) == 0
    line, song = said("x---x-----------|....x-------x---")
    assert line == "follows the typed lane: 2 bar(s), 1 miss(es), 0 change(s) of pattern"
    assert missed(song, [{0, 4}, {4, 12}]) == 1

