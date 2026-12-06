"""`groovebin bass --roots-from`: a file that gives no chord over the drums' bars refused by name, in the order a user meets
the refusals."""

import pytest
from bass_cli_fixture import BAR, METER, TEMPO, chords_index, drums, run
from doc_sentences import CHANGELOG_0_12_0, holds, section

from groovebin.cli import main
from groovebin.events import Note
from groovebin.midi import write
from groovebin.song import Part, Song

ROOTS_REFUSED = ("`--roots-from` takes the chords from another bassline instead, as `groovebin roots` reads them, and "
                 "prints the chart it used; a file that gives no chord over the drum file's bars, such as one with no "
                 "note in them other than the keyswitches of the map `--map` names, is refused.")
ROOTS_ORDER = ("`bass --roots-from` by rules, over drums of 8 ticks a quarter note or more, refuses a file that gives "
               "no chord over the drums' bars naming the file, where it said \"no chords given\" or met a later "
               "refusal, among them a `--low` or `--high` that is not a note name and a register reaching `--map`'s "
               "keyswitches.")
ROOTS_FIXED = ("`bass --library --roots-from` refuses a file that gives no chord over the drums' bars naming the file, "
               "where it stopped with a traceback or met a later refusal, among them a `--low` or `--high` that is not "
               "a note name, a register of fewer than 12 notes, upside down or reaching the keyswitches, a seed under "
               "0, and `--library`'s options and index.")
NO_CHORD = "gives no chord over the 2 bar(s) of drums"


def roots_file(path, ppq, notes):
    path.write_bytes(write(Song(ppq, 0, (Part(ppq, tuple(Note(t, n, 1, p, 100) for t, n, p in notes), (TEMPO, METER)),))))
    return path


@pytest.mark.parametrize("library", [False, True], ids=["by rules", "from a library"])
@pytest.mark.parametrize(("ppq", "notes", "said"), [
    (960, ((2 * BAR, 480, 33),), NO_CHORD),
    (960, ((2 * BAR, 480, 33), (0, 480, 16)), NO_CHORD),
    (1920, ((4 * BAR - 1, 1, 33),), NO_CHORD),
    (960, ((0, 0, 33),), NO_CHORD),
    (960, ((0, 480, 16),), "has no notes to take chords from"),
    (960, (), "has no notes to take chords from"),
], ids=["after the drums", "after the drums but a keyswitch", "on the last tick at a finer PPQ", "with no length",
        "keyswitches alone", "no notes"])
def test_a_roots_file_that_gives_no_chord_over_the_drums_bars_is_refused_naming_it(tmp_path, capsys, ppq, notes, said,
                                                                                 library):
    """Not as a chart of rests, nor as no chords given: the drums end in bar 2, and 16 is an EZbass keyswitch. A note on
    bar 2's last tick at 1920 ticks a quarter note rounds to bar 3 at the drums' 960. The file's name holds a tab,
    which a refusal quotes; the library path names no index that exists, which is checked later."""
    late = roots_file(tmp_path / "late\té.mid", ppq, notes)
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--map", "ezbass",
                        "--roots-from", late, *(("--library", tmp_path / "none.sqlite") if library else ()),
                        "-o", tmp_path / "bass.mid")
    assert (rc, text, err) == (1, "", f"groovebin: {late.name!r} {said}\n")
    assert not (tmp_path / "bass.mid").exists()


def test_without_map_a_roots_file_of_ezbass_keyswitches_gives_its_chords(tmp_path, capsys):
    """No map names 16 a keyswitch, so it is an E like any other note."""
    switches = roots_file(tmp_path / "ks.mid", 960, ((0, 480, 16),))
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--roots-from", switches,
                        "--seed", 1, "-o", tmp_path / "bass.mid")
    assert (rc, err, text.splitlines()[1:2]) == (0, "", ["chords from ks.mid: | E5 | E5 |"])


def test_a_roots_file_with_a_note_on_the_drums_last_tick_gives_both_bars_its_chord(tmp_path, capsys):
    edge = roots_file(tmp_path / "edge.mid", 960, ((2 * BAR - 1, 1, 33),))
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--roots-from", edge,
                        "-o", tmp_path / "bass.mid")
    assert (rc, err, text.splitlines()[1]) == (0, "", "chords from edge.mid: | A5 | A5 |")


def no_bars_index(tmp_path):
    """An EZbass index whose one groove has no chord file, so it holds no bar for any meter."""
    lib = tmp_path / "lib"
    lib.mkdir()
    lib.joinpath("g.mid").write_bytes(write(Song(960, 0, (Part(960, (Note(0, 480, 1, 45, 100),), (METER,)),))))
    assert main(["index", str(lib), "--map", "ezbass", "--db", str(tmp_path / "bars.sqlite")]) == 0
    return tmp_path / "bars.sqlite"


@pytest.mark.parametrize(("later", "alone"), [
    (("--map", "ezbass", "--low", "C0"), "groovebin: a register from note 12 reaches ezbass's keyswitches"),
    (("--library", "LIBRARY", "--map", "ezbass", "--low", "C0"),
     "groovebin: a register from note 12 reaches ezbass's keyswitches"),
    (("--library", "LIBRARY"), "groovebin: no pattern library index at "),
    (("--library", "NO_BARS"), "groovebin: no bass bars with chords in the index for 4/4"),
    (("--library", "LIBRARY", "--approach", "5"), "groovebin: --library picks real bars"),
    (("--library", "LIBRARY", "--push"), "groovebin: --library picks real bars"),
    (("--low", "H2"), "groovebin: 'H2' is not a note"),
    (("--library", "LIBRARY", "--low", "H2"), "groovebin: 'H2' is not a note"),
    (("--library", "CHORDS", "--low", "E2", "--high", "D3"), "groovebin: a register of 40-50: a register holds 12"),
    (("--library", "CHORDS", "--low", "G9", "--high", "C-1"), "groovebin: a register of 127-0: a register holds 12"),
    (("--library", "CHORDS", "--seed", "-1"), "groovebin: seed -1: a seed is 0 or more"),
], ids=["the keyswitch register", "the keyswitch register from a library", "a missing index",
        "an index with no bars for the meter", "--library with --approach", "--library with --push",
        "a note name", "a note name from a library", "a register of 11 notes from a library",
        "a register upside down from a library", "a seed under 0 from a library"])
def test_a_roots_file_that_gives_no_chord_is_refused_before_the_later_refusals_one_input_reaches(tmp_path, capsys,
                                                                                                later, alone):
    """Each later refusal alone is reached with a roots file that gives a chord; with one that gives none, the roots
    file is refused."""
    beat = drums(tmp_path / "d.mid")
    index = {"LIBRARY": str(tmp_path / "none.sqlite"), "NO_BARS": str(no_bars_index(tmp_path)) if "NO_BARS" in later
             else "", "CHORDS": str(chords_index(tmp_path)) if "CHORDS" in later else ""}
    options = [index.get(a, a) for a in later]
    capsys.readouterr()
    said = {}
    for name, notes in (("good", ((0, 480, 33),)), ("late", ((2 * BAR, 480, 33),))):
        rc, text, err = run(capsys, "bass", "--drums", beat, "--drum-map", "gm", "--roots-from",
                            roots_file(tmp_path / f"{name}.mid", 960, notes), *options, "-o", tmp_path / "bass.mid")
        assert (rc, text) == (1, "")
        said[name] = err
    assert said["good"].startswith(alone)
    assert said["late"] == f"groovebin: late.mid {NO_CHORD}\n"


EDGE = ((7560, 120, 33),)   # bar 2's last 32nd at 960, which rounds to bar 3's line at 4 ticks a quarter note


@pytest.mark.parametrize(("ppq", "notes", "later", "said"), [
    (4, EDGE, (), "groovebin: d.mid has 4 ticks a quarter note"),
    (7, ((2 * BAR, 480, 33),), (), "groovebin: d.mid has 7 ticks a quarter note"),
    (1, ((0, 0, 33),), (), "groovebin: d.mid has 1 tick a quarter note"),
    (4, ((2 * BAR, 480, 33),), ("--map", "ezbass", "--low", "C0"),
     "groovebin: a register from note 12 reaches ezbass's keyswitches"),
    (8, ((2 * BAR, 480, 33),), (), f"groovebin: late.mid {NO_CHORD}"),
    (4, ((2 * BAR, 480, 33),), ("--library", "LIBRARY"), f"groovebin: late.mid {NO_CHORD}"),
    (4, (), (), "groovebin: late.mid has no notes to take chords from\n"),
    (4, ((0, 480, 16),), ("--map", "ezbass"), "groovebin: late.mid has no notes to take chords from\n"),
    (4, (), ("--map", "ezbass", "--low", "C0"), "groovebin: late.mid has no notes to take chords from\n"),
    (4, ((2 * BAR, 480, 33),), ("--low", "H2"), "groovebin: 'H2' is not a note"),
    (4, ((2 * BAR, 480, 33),), ("--low", "E2", "--high", "D3"), "groovebin: d.mid has 4 ticks a quarter note"),
], ids=["a note rounded past the drums at 4", "after the drums at 7", "no length at 1", "with the register at 4",
        "after the drums at 8", "from a library at 4", "no notes at 4", "keyswitches alone at 4",
        "no notes with the register at 4", "with a note name at 4", "with a register of 11 notes at 4"])
def test_the_refusal_a_roots_file_that_gives_no_chord_meets_by_the_drums_ppq_and_the_path(
        tmp_path, capsys, ppq, notes, later, said):
    """By rules, drums under 8 ticks a quarter note are refused for their PPQ where the roots file's notes give no
    chord: after a note name and a register reaching `--map`'s keyswitches, before a register of fewer than 12 notes.
    A file with no notes, `--map`'s keyswitches aside, is refused as that first. At 8 and from a library, which take
    any PPQ, the roots file is refused. At 8 ticks the edge note stays in bar 2, at 4 it rounds out."""
    beat = drums(tmp_path / "d.mid", ppq=ppq)
    options = [str(tmp_path / "none.sqlite") if a == "LIBRARY" else a for a in later]
    rc, text, err = run(capsys, "bass", "--drums", beat, "--drum-map", "gm", "--roots-from",
                        roots_file(tmp_path / "late.mid", 960, notes), *options, "-o", tmp_path / "bass.mid")
    assert (rc, text) == (1, "")
    assert err.startswith(said)
    assert not (tmp_path / "bass.mid").exists()


def test_the_edge_note_gives_bar_2_its_chord_at_8_ticks_a_quarter_note(tmp_path, capsys):
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=8), "--drum-map", "gm",
                        "--roots-from", roots_file(tmp_path / "edge.mid", 960, EDGE), "--seed", 1,
                        "-o", tmp_path / "bass.mid")
    assert (rc, err, text.splitlines()[1]) == (0, "", "chords from edge.mid: | A5 | A5 |")


def test_the_changelog_says_where_the_roots_refusal_comes():
    unreleased = section(*CHANGELOG_0_12_0)
    assert holds(unreleased, ROOTS_ORDER)
    assert holds(unreleased, ROOTS_FIXED)


def test_the_usage_page_says_a_roots_file_that_gives_no_chord_over_the_drums_bars_is_refused():
    assert holds(section("docs/usage.md", "### groovebin bass\n"), ROOTS_REFUSED)
