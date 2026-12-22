"""`groovebin index`, `search` and `show` on a library the test builds."""

import json

import pytest
from doc_sentences import CHANGELOG_0_12_0, holds, section
from library_fixture import INTRO, KICK, VERSE_1
from smf_bytes import pattern_file

from groovebin._arguments import default_db
from groovebin.cli import main


def run(capsys, *argv):
    rc = main([str(a) for a in argv])
    out, err = capsys.readouterr()
    return rc, out, err


def folder(tmp_path):
    root = tmp_path / "pack"
    (root / "Rock" / "Verse").mkdir(parents=True)
    (root / "Rock" / "Verse" / "Kit_V_Verse 01_C_Rock.mid").write_bytes(VERSE_1)
    (root / "Rock" / "Intro 02.mid").write_bytes(INTRO)
    return root


def test_index_then_search_then_show(tmp_path, capsys):
    db = tmp_path / "library.sqlite"
    rc, out, _ = run(capsys, "index", folder(tmp_path), "--map", "addictive-drums-2", "--db", db)
    assert rc == 0
    assert out.splitlines() == [f"indexing the .mid files under {tmp_path / 'pack'}",
                                "  2 pattern(s) indexed, 0 not parsed, 0 duplicate(s) skipped", "", f"out : {db}"]
    rc, out, _ = run(capsys, "search", "--role", "verse", "--db", db)
    lines = out.splitlines()
    assert (rc, lines[0], len(lines)) == (0, "1 pattern(s)", 2)
    pattern_id = lines[1].split()[0]
    assert "verse" in lines[1] and "Verse 01" in lines[1]
    rc, out, _ = run(capsys, "search", "--json", "--db", db)
    assert sorted(r["variant"] for r in json.loads(out)) == ["Intro 02", "Verse 01"]
    rc, out, _ = run(capsys, "show", pattern_id, "--db", db)
    assert rc == 0 and out.splitlines()[1].startswith("feel  density ")
    lanes = [line for line in out.splitlines()[1:] if not line.startswith(("feel ", "accent "))]
    assert lanes[0] == " 49 HiHat Closed 1 Tip |x...........o...|"
    rc, out, _ = run(capsys, "show", pattern_id, "--map", "gm", "--db", db)
    lanes = [line for line in out.splitlines()[1:] if not line.startswith(("feel ", "accent "))]
    assert lanes[0].startswith(" 49 Crash Cymbal 1 ")


def test_index_takes_a_csv_instead_of_a_folder(tmp_path, capsys):
    from smf_bytes import csv_row, write_csv
    source = write_csv(tmp_path / "csv" / "MidiDb.csv", [csv_row("a.mid", "G", "V", "Rock", "4/4", "120", True, "0.5", "0.5", INTRO)])
    rc, out, _ = run(capsys, "index", "--csv", source, "--map", "gm", "--db", tmp_path / "x.sqlite")
    assert rc == 0 and out.splitlines()[0] == "indexing the MIDI index MidiDb.csv"


def test_library_refusals_are_one_line(tmp_path, capsys):
    db = tmp_path / "library.sqlite"
    run(capsys, "index", folder(tmp_path), "--db", db)
    assert run(capsys, "search", "--swing", "lots", "--db", db) == \
           (1, "", "groovebin: bad number filter 'lots': use 100-130, <0.55, >0.7, <=, >= or a bare number\n")
    assert run(capsys, "show", "abcdef", "--db", db) == (1, "", "groovebin: no pattern abcdef in the index\n")
    rc, _, err = run(capsys, "index", "--db", db)
    assert rc == 1 and err == "groovebin: index one source: a folder or --csv\n"
    rc, _, err = run(capsys, "search", "--db", tmp_path / "none.sqlite")
    assert rc == 1 and "build it with `groovebin index`" in err


def test_the_default_index_is_in_the_user_cache(monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", "/cache-root")
    assert str(default_db()) == "/cache-root/groovebin/library.sqlite"
    monkeypatch.delenv("XDG_CACHE_HOME")
    assert str(default_db()).endswith("/.cache/groovebin/library.sqlite")


def test_an_empty_cache_variable_reads_as_unset(monkeypatch):
    from groovebin.library import default_db as library_default
    monkeypatch.setenv("XDG_CACHE_HOME", "")
    assert str(default_db()).endswith("/.cache/groovebin/library.sqlite")
    assert library_default("") == default_db()
    assert str(library_default("/cache-root")) == "/cache-root/groovebin/library.sqlite"


def indexed(tmp_path, capsys, count):
    """``count`` patterns, each one kick at its own velocity so none is a duplicate of another."""
    root, db = tmp_path / "pack" / "Rock", tmp_path / "x.sqlite"
    root.mkdir(parents=True)
    for k in range(count):
        (root / f"p{k:02d}.mid").write_bytes(pattern_file(240, [(0, KICK, 40 + k, 120)]))
    assert run(capsys, "index", root.parent, "--map", "gm", "--db", db)[1].splitlines()[1] == (
        f"  {count} pattern(s) indexed, 0 not parsed, 0 duplicate(s) skipped")
    return db


def test_search_lists_at_most_50_rows_by_default(tmp_path, capsys):
    """51 patterns, one past the default."""
    rc, out, _ = run(capsys, "search", "--db", indexed(tmp_path, capsys, 51))
    lines = out.splitlines()
    assert (rc, lines[0], len(lines)) == (0, "50 pattern(s) (limit reached)", 51)


def test_search_limit_n_lists_at_most_n_rows_and_0_lists_every_one(tmp_path, capsys):
    """51 patterns, one past the default, so a 0 read as the default would list 50."""
    db = indexed(tmp_path, capsys, 51)
    out = run(capsys, "search", "--limit", 1, "--db", db)[1].splitlines()
    assert (out[0], len(out)) == ("1 pattern(s) (limit reached)", 2)
    out = run(capsys, "search", "--limit", 0, "--db", db)[1].splitlines()
    assert (out[0], len(out)) == ("51 pattern(s)", 52)


@pytest.mark.parametrize(("given", "head", "listed"), [((), "50 pattern(s) (limit reached)", 50),
                                                       (("--limit", 1), "1 pattern(s) (limit reached)", 1),
                                                       (("--limit", 0), "51 pattern(s)", 51)])
def test_search_like_takes_the_limit_as_search_does(tmp_path, capsys, given, head, listed):
    """52 patterns: the 51 others ranked against one of them, one past the default."""
    db = indexed(tmp_path, capsys, 52)
    query = json.loads(run(capsys, "search", "--limit", 1, "--json", "--db", db)[1])[0]["id"]
    out = run(capsys, "search", "--like", query, *given, "--db", db)[1].splitlines()
    assert (out[0], len(out) - 1) == (head, listed)


@pytest.mark.parametrize("case", ["no CSV", "a CSV that is a folder", "no folder", "a folder that is a file",
                                  "the target is the CSV", "the target is inside the folder",
                                  "the target is a file but no index", "the target is in a file"])
def test_an_index_refused_prints_nothing_before_its_refusal(tmp_path, capsys, monkeypatch, case):
    (tmp_path / "lib").mkdir()
    (tmp_path / "plain").write_text("keep")
    (tmp_path / "MidiDb.csv").write_text("FileName\n")
    source, db, said = {
        "no CSV": (["--csv", "gone.csv"], "x.db", "no CSV file at gone.csv"),
        "a CSV that is a folder": (["--csv", "lib"], "x.db", "no CSV file at lib"),
        "no folder": (["gone"], "x.db", "no folder at gone"),
        "a folder that is a file": (["plain"], "x.db", "no folder at plain"),
        "the target is the CSV": (["--csv", "MidiDb.csv"], "MidiDb.csv",
                                  f"{tmp_path / 'MidiDb.csv'} is the CSV it reads: give the index another path"),
        "the target is inside the folder": (["lib"], "lib/x.db", f"{tmp_path / 'lib' / 'x.db'} is inside the folder it "
                                            f"reads: give the index a path outside {tmp_path / 'lib'}"),
        "the target is a file but no index": (["lib"], "plain",
                                              "plain exists and is not a pattern library index: move it or give "
                                              "another path"),
        "the target is in a file": (["lib"], "plain/new/x.db",
                                    "the index cannot go at plain/new/x.db: plain is a file, not a folder"),
    }[case]
    monkeypatch.chdir(tmp_path)
    assert main(["index", *source, "--db", db]) == 1
    assert capsys.readouterr() == ("", f"groovebin: {said}\n")


def test_index_on_a_folder_with_no_midi_file_fails_and_the_index_already_there_still_answers(tmp_path, capsys):
    db = tmp_path / "library.sqlite"
    assert run(capsys, "index", folder(tmp_path), "--map", "addictive-drums-2", "--db", db)[0] == 0
    found = run(capsys, "search", "--db", db)
    assert found[0] == 0 and found[1].startswith("2 pattern(s)\n")
    (tmp_path / "none").mkdir()
    assert run(capsys, "index", tmp_path / "none", "--db", db) == (
        1, f"indexing the .mid files under {tmp_path / 'none'}\n",
        f"groovebin: no .mid or .midi file under {tmp_path / 'none'}: nothing to index\n")
    assert run(capsys, "search", "--db", db) == found


def test_the_changelog_says_an_index_refused_prints_nothing_first_as_the_test_above_checks():
    assert holds(section(*CHANGELOG_0_12_0), (
        "`index` prints nothing before it refuses a source that is not there, or a target that is the CSV, is inside "
        "the folder, or is a file but no index, where it printed its \"indexing\" line first."))
