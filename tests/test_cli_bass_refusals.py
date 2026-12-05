"""`groovebin bass` refusals: each names its rule and writes nothing, in the order a user meets them."""

from pathlib import Path

import pytest
from bass_cli_fixture import BAR, METER, TEMPO, drums, run

from groovebin.events import Note
from groovebin.midi import write
from groovebin.song import Part, Song


def test_a_drum_file_under_8_ticks_a_quarter_note_is_refused_by_name_and_a_roots_file_is_not(tmp_path, capsys):
    """The rules count in the drums' ticks; a bassline read for its chords is rescaled to them."""
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d4.mid", ppq=4), "--drum-map", "gm", "--chords",
                         "Am", "-o", tmp_path / "x.mid")
    assert (rc, err) == (1, "groovebin: d4.mid has 4 ticks a quarter note: bass by rules needs 8 or more, a tick to a "
                            "32nd\n")
    line = tmp_path / "line.mid"
    line.write_bytes(write(Song(4, 0, (Part(4, (Note(0, 16, 1, 40, 90), Note(16, 16, 1, 45, 90)), (METER,)),))))
    rc, _text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--roots-from", line,
                          "--approach", 0, "--seed", 1, "-o", tmp_path / "out.mid")
    assert rc == 0


@pytest.mark.parametrize(("extra", "message"), [
    (("--chords", "Am", "--mute"), "--mute needs --map ezbass"),
    (("--chords", "Am", "--low", "E2", "--high", "G2"), "at least an octave"),
    (("--chords", "Am", "--approach", "150"), "--approach 150: 0 to 100"),
    ((), "--chords or --roots-from"),
    (("--chords", "Am", "--roots-from", "x.mid"), "--chords or --roots-from, not both"),
    (("--chords", ""), "a chart with no chords"),
    (("--chords", "", "--roots-from", "x.mid"), "--chords or --roots-from, not both"),
    (("--chords", "Am", "--map", "gm"), "gm is a drum map"),
    (("--chords", "Am", "--map", "ezbass", "--low", "E0", "--high", "E1"), "ezbass's keyswitches"),
    (("--chords", "Am", "--map", "ezbass", "--mute", "--on", "kick,snare"),
     "groovebin: --mute and --on kick,snare do not go together\n"),
    (("--chords", "| Am | F |", "--push", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am - | F |", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am | F - |", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am | F |", "--root-only", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| " + " ".join(["Am", "F"] * 16) + " |"), "chords at ticks 0 and 120: chords start more than a 32nd"),
])
def test_refusals(tmp_path, capsys, extra, message):
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", *extra,
                         "-o", tmp_path / "x2.mid")
    assert rc == 1 and message in err and not (tmp_path / "x2.mid").exists()


@pytest.mark.parametrize("ppq", [960, 4])
@pytest.mark.parametrize(("extra", "message"), [
    ((), "groovebin: bass needs --chords or --roots-from\n"),
    (("--chords", "Am", "--roots-from", "x.mid"), "groovebin: bass takes --chords or --roots-from, not both\n"),
    (("--chords", "| Xq |"), "groovebin: 'Xq' is not a chord symbol"),
    (("--chords", "| C | |"), "groovebin: bar 2 of the chart is an empty bar\n"),
    (("--chords", "| - | N.C. |"), "groovebin: the chart holds only rests over the 2 bar(s) of drums"),
    (("--chords", "| Am - | F |", "--approach", "50"), "groovebin: approach notes are not written"),
    (("--chords", "Am", "--map", "ezbass", "--low", "E0", "--high", "E1"), "groovebin: a register from note 16 reaches"),
])
def test_the_commands_own_refusals_come_before_the_drum_files_ppq_where_its_ticks_hold_the_chart(tmp_path, capsys, ppq,
                                                                                              extra, message):
    """The rules' own refusals, a register narrower than an octave among them, come after it; where the ticks cannot
    hold a chart bar, the PPQ is refused in the chart's place (below)."""
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=ppq), "--drum-map", "gm", *extra,
                         "-o", tmp_path / "x.mid")
    assert rc == 1 and err.startswith(message)


DENSE = "| " + " ".join(["Am", "F"] * 16) + " |"
COARSE = " a quarter note: bass by rules needs 8 or more, a tick to a 32nd\n"


@pytest.mark.parametrize(("ppq", "extra", "message"), [
    (4, ("--chords", "Am", "--low", "E2", "--high", "G2"), "groovebin: d.mid has 4 ticks" + COARSE),
    (960, ("--chords", "Am", "--low", "E2", "--high", "G2"),
     "groovebin: a register of 40-43: a register spans at least an octave\n"),
    (1, ("--chords", DENSE), "groovebin: d.mid has 1 tick" + COARSE),
    (2, ("--chords", DENSE), "groovebin: d.mid has 2 ticks" + COARSE),
    (4, ("--chords", DENSE), "groovebin: d.mid has 4 ticks" + COARSE),
    (7, ("--chords", DENSE), "groovebin: d.mid has 7 ticks" + COARSE),
    (8, ("--chords", DENSE.replace(" |", " Am |")),
     "groovebin: bar 1 of the chart holds 33 chords in 32 ticks: each needs a tick at least\n"),
    (960, ("--chords", DENSE), "groovebin: chords at ticks 0 and 120: chords start more than a 32nd note apart\n"),
    (4, ("--chords", DENSE, "--library", "none.sqlite"),
     "groovebin: bar 1 of the chart holds 32 chords in 16 ticks: each needs a tick at least\n"),
])
def test_a_chart_bar_the_ticks_cannot_hold_is_refused_as_the_files_ppq_under_8_and_the_rules_refusals_after_it(
        tmp_path, capsys, ppq, extra, message):
    """Under 8 ticks a quarter note a chart bar the ticks cannot hold is refused as the file's PPQ: by rules no chart
    gets a bassline from that file. The chart's other refusals come before the PPQ's (above), the rules' own after it.
    With 8 or more, or with `--library`, which needs no tick to a 32nd, the chart's own refusal stands."""
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=ppq), "--drum-map", "gm", *extra,
                         "-o", tmp_path / "x.mid")
    assert (rc, err) == (1, message)


@pytest.mark.parametrize(("ppq", "written"), [(7, False), (8, True)])
def test_bass_by_rules_takes_a_drum_file_of_8_ticks_a_quarter_note_and_refuses_7(tmp_path, capsys, ppq, written):
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=ppq), "--drum-map", "gm", "--chords",
                         "| Am | F |", "--approach", 0, "--seed", 1, "-o", tmp_path / "x.mid")
    assert (rc, (tmp_path / "x.mid").exists()) == (0 if written else 1, written)
    assert written or err == (f"groovebin: d.mid has {ppq} ticks a quarter note: bass by rules needs 8 or more, a tick "
                              "to a 32nd\n")


@pytest.mark.parametrize("asked", [(), ("--approach", "30"), ("--root-only", "--approach", "50")])
@pytest.mark.parametrize("chords", ["| - |", "N.C.", "| - N.C. | - |", "| - | - | Am |"])
def test_a_chart_with_no_chord_over_the_drums_is_refused_by_name(tmp_path, capsys, chords, asked):
    """Before an approach rate the rests would refuse: the chart is what is wrong."""
    out = tmp_path / "bass.mid"
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm",
                        "--chords", chords, *asked, "-o", out)
    assert (rc, text) == (1, "") and not out.exists()
    assert err == "groovebin: the chart holds only rests over the 2 bar(s) of drums: a bassline needs a chord\n"


def test_the_changelog_says_the_rules_refuse_a_chart_of_rests_first_as_the_test_above_checks():
    text = " ".join((Path(__file__).parents[1] / "CHANGELOG.md").read_text().split())
    assert ("`bass --chords` by rules, with only rests over the drums and `--approach` above 0, is refused as a chart "
            "of rests, not for its approach rate.") in text


def test_a_roots_file_with_no_note_over_the_drums_is_not_called_a_chart_of_rests(tmp_path, capsys):
    late = tmp_path / "late.mid"
    late.write_bytes(write(Song(960, 0, (Part(960, (Note(4 * BAR, 480, 1, 33, 100),), (TEMPO, METER)),))))
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm",
                        "--roots-from", late, "-o", tmp_path / "bass.mid")
    assert (rc, text, err) == (1, "", "groovebin: a bassline needs chords: no chords given\n")
