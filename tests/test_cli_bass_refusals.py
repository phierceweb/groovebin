"""`groovebin bass` refusals: each names its rule and writes nothing, in the order a user meets them."""

from pathlib import Path

import pytest
from bass_cli_fixture import METER, chords_index, drums, run
from doc_sentences import CHANGELOG_0_12_0, CHANGELOG_0_13_0, holds, section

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
    (("--chords", "Am", "--low", "E2", "--high", "G2"), "a register holds 12 notes or more"),
    (("--chords", "Am", "--approach", "150"), "--approach 150: 0 to 100"),
    ((), "--chords or --roots-from"),
    (("--chords", "Am", "--roots-from", "x.mid"), "--chords or --roots-from, not both"),
    (("--chords", ""), "a chart with no chords"),
    (("--chords", "", "--roots-from", "x.mid"), "--chords or --roots-from, not both"),
    (("--chords", "Am", "--map", "gm"), "gm is a drum map"),
    (("--chords", "Am", "--map", "ezbass", "--low", "E0", "--high", "E1"), "ezbass's keyswitches"),
    (("--chords", "Am", "--map", "ezbass", "--low", "E1"), "a register from note 28 reaches ezbass's keyswitches (15-32)"),
    (("--chords", "Am", "--map", "ezbass", "--mute", "--on", "kick,snare"),
     "groovebin: --mute and --on kick,snare do not go together\n"),
    (("--chords", "| Am | F |", "--push", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am - | F |", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am | F - |", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| Am | F |", "--root-only", "--approach", "50"), "approach notes are not written"),
    (("--chords", "| " + " ".join(["Am", "F"] * 16) + " |"),
     "groovebin: a chord in bar 1 starts a 32nd note or less before the next: chords start more than a 32nd note apart\n"),
    (("--chords", "| Am | " + " ".join(["Am", "F"] * 16) + " |"), "groovebin: a chord in bar 2 starts a 32nd note"),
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
    """The rules' own refusals, a register of fewer than 12 notes among them, come after it; where the ticks cannot
    hold a chart bar, the PPQ is refused in the chart's place (below)."""
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=ppq), "--drum-map", "gm", *extra,
                         "-o", tmp_path / "x.mid")
    assert rc == 1 and err.startswith(message)


DENSE = "| " + " ".join(["Am", "F"] * 16) + " |"
COARSE = " a quarter note: bass by rules needs 8 or more, a tick to a 32nd\n"


@pytest.mark.parametrize(("ppq", "extra", "message"), [
    (4, ("--chords", "Am", "--low", "E2", "--high", "G2"), "groovebin: d.mid has 4 ticks" + COARSE),
    (960, ("--chords", "Am", "--low", "E2", "--high", "G2"),
     "groovebin: a register of 40-43: a register holds 12 notes or more\n"),
    (1, ("--chords", DENSE), "groovebin: d.mid has 1 tick" + COARSE),
    (2, ("--chords", DENSE), "groovebin: d.mid has 2 ticks" + COARSE),
    (4, ("--chords", DENSE), "groovebin: d.mid has 4 ticks" + COARSE),
    (7, ("--chords", DENSE), "groovebin: d.mid has 7 ticks" + COARSE),
    (8, ("--chords", DENSE.replace(" |", " Am |")),
     "groovebin: bar 1 of the chart holds 33 chords in 32 ticks: each needs a tick at least\n"),
    (960, ("--chords", DENSE),
     "groovebin: a chord in bar 1 starts a 32nd note or less before the next: chords start more than a 32nd note apart\n"),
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


REGISTER_ROW = ("| `--low NOTE`, `--high NOTE` | the register, 12 notes or more, as note names with C4 = 60 (default E1 "
                "to D3, and E1 to G3 in a run of `--follow-toms`; an octave up in EZbass's map); with a bass map it starts "
                "above the map's keyswitches |")
REGISTER_CHANGE = ("`bass`, `library.bass_rules.bass_line` and `library.bass_picker.lay` refuse a register of fewer "
                   "than 12 notes, or upside down, saying \"a register holds 12 notes or more\", in place of \"a "
                   "register spans at least an octave\".")


@pytest.mark.parametrize("library", [False, True], ids=["by rules", "from a library"])
@pytest.mark.parametrize(("register", "said"), [
    (("--low", "E2", "--high", "D#3"), None),
    (("--low", "E2", "--high", "D3"), "a register of 40-50: a register holds 12 notes or more"),
    (("--low", "E3", "--high", "E2"), "a register of 52-40 is upside down: its low note is above its high note"),
    (("--high", "E2", "--low", "E3"), "a register of 52-40 is upside down: its low note is above its high note"),
    (("--low", ""), "'' is not a note: a name with its octave, such as E1, or a number"),
    (("--low", "E4"), "a register of 64-{high} is upside down: its low note is above its high note"),
    (("--high", "C1"), "a register of {low}-24 is upside down: its low note is above its high note"),
], ids=["12 notes", "11 notes", "upside down", "upside down, the high note first", "an empty low note", "a low note above the default high",
        "a high note below the default low"])
def test_a_register_of_fewer_than_12_notes_or_upside_down_is_refused_on_both_paths(tmp_path, capsys, library, register,
                                                                                   said):
    """The library's map is EZbass's, whose default register is E2 to D4."""
    index = chords_index(tmp_path) if library else None
    said = said and said.format(low=40 if library else 28, high=62 if library else 50)
    capsys.readouterr()
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         *register, *(("--library", index) if index else ()),
                         "--seed", 1, "-o", tmp_path / "bass.mid")
    assert (rc, err) == ((0, "") if said is None else (1, f"groovebin: {said}\n"))


def test_the_usage_page_and_the_changelog_say_a_register_holds_12_notes_or_more():
    assert REGISTER_ROW in section("docs/usage.md", "### groovebin bass\n")
    assert holds(section(*CHANGELOG_0_12_0), REGISTER_CHANGE)


def test_the_changelog_says_what_an_upside_down_register_is_told_as_the_test_above_checks():
    assert holds(section(*CHANGELOG_0_13_0), (
        "`bass`, and `harmony.refuse_narrow` wherever the library calls it, refuse a register whose low note is above "
        'its high note saying "a register of 64-50 is upside down: its low note is above its high note", in place of '
        '"a register of 64-50: a register holds 12 notes or more".'))


def test_the_changelog_says_the_rules_refuse_a_chart_of_rests_first_as_the_test_above_checks():
    text = " ".join((Path(__file__).parents[1] / "CHANGELOG.md").read_text().split())
    assert ("`bass --chords` by rules, with only rests over the drums and `--approach` above 0, is refused as a chart "
            "of rests, not for its approach rate.") in text
