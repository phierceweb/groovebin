"""`groovebin index` naming the files that did not parse and counting those with no notes; `search --failed`."""

import argparse
import json
import shlex
import sqlite3
from contextlib import closing

import pytest
from doc_sentences import holds, section
from library_fixture import INTRO
from smf_bytes import EOT, smf

from groovebin import _arguments, _parsers
from groovebin.cli import main

REASON = "no MThd header: not a Standard MIDI File"
SEARCH_ONLY = {"--failed", "--limit", "--json", "--db", "-h", "--help"}


def run(capsys, *argv):
    rc = main([str(a) for a in argv])
    out, err = capsys.readouterr()
    return rc, out, err


def library(tmp_path, broken, *, silent=True):
    """A good pattern, one with no notes, and ``broken`` files that do not parse, numbered in a subfolder."""
    root = tmp_path / "pack"
    (root / "Rock").mkdir(parents=True)
    (root / "Rock" / "good.mid").write_bytes(INTRO)
    if silent:
        (root / "Rock" / "silent.mid").write_bytes(smf(0, 240, [(960, EOT)]))
    for k in range(broken):
        (root / "Rock" / f"x{k:02d}.mid").write_bytes(b"not midi")
    return root


def failure_lines(names):
    return [f"    Rock/{name}: not parsed ({REASON})" for name in names]


@pytest.mark.parametrize(("broken", "listed", "more"), [(0, 0, 0), (1, 1, 0), (5, 5, 0), (6, 5, 1), (8, 5, 3)])
def test_index_names_the_first_five_files_that_did_not_parse_by_file_name_then_how_many_more(
        tmp_path, capsys, broken, listed, more):
    db = tmp_path / "x.sqlite"
    rc, out, _ = run(capsys, "index", library(tmp_path, broken), "--map", "gm", "--db", db)
    tail = [f"    and {more} more; every one is listed by: groovebin search --failed --db {db}"] if more else []
    assert (rc, out.splitlines()[1:]) == (0, [
        f"  2 pattern(s) indexed, 1 of them with no notes, {broken} not parsed, 0 duplicate(s) skipped",
        *failure_lines(f"x{k:02d}.mid" for k in range(listed)), *tail, "", f"out : {db}"])


def test_index_says_nothing_of_no_notes_when_every_pattern_has_some_and_names_no_db_it_was_not_given(
        tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    rc, out, _ = run(capsys, "index", library(tmp_path, 6, silent=False), "--map", "gm")
    assert (rc, out.splitlines()[1:]) == (0, [
        "  1 pattern(s) indexed, 6 not parsed, 0 duplicate(s) skipped", *failure_lines(f"x{k:02d}.mid" for k in range(5)),
        "    and 1 more; every one is listed by: groovebin search --failed", "",
        f"out : {_arguments.default_db()}"])


def test_search_failed_lists_every_one_as_show_prints_it_unless_a_limit_is_given(tmp_path, capsys):
    db = tmp_path / "x.sqlite"
    run(capsys, "index", library(tmp_path, 51), "--map", "gm", "--db", db)
    rc, out, _ = run(capsys, "search", "--failed", "--db", db)
    lines = out.splitlines()
    assert (rc, lines[0], len(lines)) == (0, "51 pattern(s) not parsed", 52)
    assert [line.split("  ", 2)[2] for line in lines[1:]] == [f"Rock/x{k:02d}.mid: not parsed ({REASON})"
                                                              for k in range(51)]
    for line in lines[1:3]:
        assert line == "  " + run(capsys, "show", line.split()[0], "--db", db)[1].rstrip("\n")
    assert run(capsys, "search", "--failed", "--limit", "2", "--db", db)[1].splitlines() == [
        "2 pattern(s) not parsed (limit reached)", *lines[1:3]]
    assert run(capsys, "search", "--failed", "--limit", "0", "--db", db)[1].splitlines() == lines
    rows = json.loads(run(capsys, "search", "--failed", "--json", "--db", db)[1])
    assert [(r["id"], r["file"], r["error"], r["category"]) for r in rows] == [
        (line.split()[0], f"Rock/x{k:02d}.mid", REASON, "Rock") for k, line in enumerate(lines[1:])]


def test_search_failed_with_nothing_failed_lists_none(tmp_path, capsys):
    db = tmp_path / "x.sqlite"
    run(capsys, "index", library(tmp_path, 0), "--map", "gm", "--db", db)
    assert run(capsys, "search", "--failed", "--db", db) == (0, "0 pattern(s) not parsed\n", "")



def test_search_failed_says_the_limit_was_reached_when_the_rows_reach_it_and_never_with_limit_0(tmp_path, capsys):
    """One file did not parse: a limit of 2 is above it, a limit of 1 is reached by it; and over no failure at
    all, a limit of 0 is no limit, so nothing reaches it."""
    db = tmp_path / "x.sqlite"
    run(capsys, "index", library(tmp_path, 1), "--map", "gm", "--db", db)
    heads = [run(capsys, "search", "--failed", "--limit", n, "--db", db)[1].splitlines()[0] for n in (2, 1, 0)]
    assert heads == ["1 pattern(s) not parsed", "1 pattern(s) not parsed (limit reached)", "1 pattern(s) not parsed"]
    clean = tmp_path / "clean.sqlite"
    run(capsys, "index", library(tmp_path / "other", 0), "--map", "gm", "--db", clean)
    assert run(capsys, "search", "--failed", "--limit", 0, "--db", clean)[1] == "0 pattern(s) not parsed\n"


def test_search_failed_json_is_laid_out_as_search_json_is(tmp_path, capsys):
    """Both print their rows with an indent of one space, so a diff of the two reads alike."""
    db = tmp_path / "x.sqlite"
    run(capsys, "index", library(tmp_path, 1), "--map", "gm", "--db", db)
    for argv in (["--failed", "--json"], ["--json"]):
        out = run(capsys, "search", *argv, "--db", db)[1]
        assert json.loads(out) and out == json.dumps(json.loads(out), indent=1) + "\n"

def search_flags():
    """Every flag `search` takes but those `--failed` keeps, each with a value it accepts."""
    (sub,) = [a for a in _parsers.build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    for action in sub.choices["search"]._actions:
        flag = action.option_strings[-1] if action.option_strings else None
        if flag and flag not in SEARCH_ONLY:
            yield [flag] if action.nargs == 0 else [flag, action.choices[0] if action.choices else "1"]


def test_search_failed_takes_no_filter_like_or_rhythm_and_says_so_before_any_other_refusal(tmp_path, capsys):
    db = tmp_path / "x.sqlite"
    run(capsys, "index", library(tmp_path, 1), "--map", "gm", "--db", db)
    refusal = "groovebin: --failed lists the patterns that did not parse: it takes no filter, --like or --rhythm\n"
    flags = list(search_flags())
    assert {"--role", "--fill", "--beat", "--like", "--like-map", "--rhythm", "--changes"} <= {f[0] for f in flags}
    for flag in flags:
        assert run(capsys, "search", "--failed", *flag, "--db", db) == (1, "", refusal), flag
    assert run(capsys, "search", "--failed", "--like", "a", "--rhythm", "b", "--db", db) == (1, "", refusal)


def ran(capsys, command):
    """``command`` read as a shell reads it, run: its exit code and what it printed."""
    argv = shlex.split(command)
    assert argv[0] == "groovebin"
    try:
        return run(capsys, *argv[1:])
    except SystemExit as e:
        return e.code, *capsys.readouterr()


HINT = ("The report names the first five such rows by file name, each with why; past five, the line after them gives, "
        "after its first colon, the command that lists every one: `search --failed`, with `--db` where the index was "
        "given one.",
        "A path in it that holds a character that does not print is shown in quotes as `repr` writes it, which a shell "
        "does not read: retype it.")


def test_the_usage_page_says_where_the_hints_command_starts():
    assert [holds(section("docs/usage.md", "### groovebin index"), s, HINT[0]) for s in HINT] == [True, True]


def after_first_colon(line, *, following=""):
    """The text after the first ``": "`` that follows ``following``."""
    return line[line.index(following) + len(following):].split(": ", 1)[1]


def test_the_commands_index_and_a_refused_index_give_run_as_a_shell_reads_them(tmp_path, capsys, monkeypatch):
    """A folder whose name holds a colon and a space, quotes, a backtick and a ``$``, and an index whose name starts
    with ``-`` and holds a colon and a space, and once refused, the words "this command": the hint after six failures
    and the rebuild command, each where the usage page says it starts, run."""
    monkeypatch.chdir(tmp_path)
    root = library(tmp_path, 6).rename(tmp_path / "lib: 'q\" `x` $HOME")
    rc, out, _ = run(capsys, "index", root, "--map", "gm", "--db=-da: sh.db")
    lines = out.splitlines()
    hint = lines[next(k for k, line in enumerate(lines) if "pattern(s) indexed" in line) + 6]
    assert hint == "    and 1 more; every one is listed by: groovebin search --failed --db './-da: sh.db'"
    rc, out, err = ran(capsys, after_first_colon(hint))
    assert (rc, out.splitlines()[0], err) == (0, "6 pattern(s) not parsed", "")
    with closing(sqlite3.connect(tmp_path / "-da: sh.db")) as con, con:
        con.execute("UPDATE meta SET value = '4' WHERE name = 'schema'")
    (tmp_path / "-da: sh.db").rename(tmp_path / "-this command: sh.db")
    rc, _, err = run(capsys, "search", "--db=-this command: sh.db")
    command = after_first_colon(err.rstrip("\n"), following="this command")
    assert (rc, command) == (1, f"groovebin index {shlex.quote(str(root.resolve()))} --map gm "
                                "--db './-this command: sh.db'")
    rc, _, err = ran(capsys, command)
    assert (rc, err) == (0, "")
    assert run(capsys, "search", "--db=-this command: sh.db")[0] == 0
