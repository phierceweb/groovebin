"""What `library.index.build` refuses before it writes: its source, its target, and a folder with nothing to index."""

import os
import sqlite3
from pathlib import Path

import pytest
from doc_sentences import CHANGELOG_0_13_0, holds, section
from smf_bytes import TWO_BARS, csv_row, write_csv

from groovebin.library.index import build
from groovebin.library.search import search


def test_the_index_never_replaces_its_source_or_a_file_that_is_not_an_index(tmp_path):
    source = write_csv(tmp_path / "acct" / "MidiDb.csv",
                       [csv_row("a.mid", "G", "V", "Rock", "4/4", "120", True, "0.5", "0.5", TWO_BARS)])
    folder, text, empty = tmp_path / "pack", tmp_path / "notes.txt", tmp_path / "other.sqlite"
    (folder / "sub").mkdir(parents=True)
    (folder / "a.mid").write_bytes(TWO_BARS)
    text.write_text("keep")
    sqlite3.connect(empty).close()
    cases = [(source, {"csv_path": source}, "is the CSV it reads"),
             (folder / "sub" / "x.sqlite", {"folder": folder}, "inside the folder it reads"),
             (text, {"csv_path": source}, "exists and is not a pattern library index"),
             (empty, {"folder": folder}, "exists and is not a pattern library index")]
    for db, kwargs, message in cases:
        with pytest.raises(ValueError, match=message):
            build(db, map_name="gm", **kwargs)
    assert (text.read_text(), empty.stat().st_size, sorted(p.name for p in folder.rglob("*"))) == ("keep", 0, ["a.mid", "sub"])


def test_build_refusals(tmp_path):
    with pytest.raises(ValueError, match="index one source: a MidiDb.csv or a folder of .mid files"):
        build(tmp_path / "x.sqlite", map_name="gm")
    with pytest.raises(FileNotFoundError, match="no folder at"):
        build(tmp_path / "x.sqlite", folder=tmp_path / "missing", map_name="gm")
    with pytest.raises(ValueError, match="no note map 'sd3'"):
        build(tmp_path / "x.sqlite", folder=tmp_path, map_name="sd3")


@pytest.mark.parametrize(("source", "map_name", "target", "said"), [
    ({}, "sd3", "plain", "index one source"),
    ({"folder": "gone"}, "sd3", "plain", "no note map 'sd3'"),
    ({"folder": "gone"}, "gm", "plain", "no folder at "),
    ({"csv_path": "gone.csv"}, "gm", "plain", "no CSV file at "),
    ({"csv_path": "MidiDb.csv"}, "gm", "MidiDb.csv", "is the CSV it reads"),
    ({"folder": "lib"}, "gm", "lib/plain", "is inside the folder it reads"),
], ids=["no source before a map that does not exist", "the map before a source that is not there",
        "a folder that is not there before a target that is no index", "so a CSV",
        "the CSV as its target before a target that is no index", "a target inside the folder before one that is no index"])
def test_of_two_refusals_one_input_reaches_build_gives_the_earlier(tmp_path, source, map_name, target, said):
    """Each target named is a file that is no index: the last refusal, which each case also reaches."""
    (tmp_path / "lib").mkdir()
    for name in ("plain", "lib/plain", "MidiDb.csv"):
        (tmp_path / name).write_text("keep")
    with pytest.raises((ValueError, OSError)) as caught:
        build(tmp_path / target, map_name=map_name, **{k: tmp_path / v for k, v in source.items()})
    assert said in str(caught.value) and "exists and is not a pattern library index" not in str(caught.value)


@pytest.mark.parametrize(("target", "said"), [
    ("plain/x.db", "the index cannot go at {0}/plain/x.db: {0}/plain is a file, not a folder"),
    ("plain/new/deep/x.db", "the index cannot go at {0}/plain/new/deep/x.db: {0}/plain is a file, not a folder"),
    ("to a file/x.db", "the index cannot go at {0}/to a file/x.db: {0}/to a file is a file, not a folder"),
    ("be\x07ll/x.db", "the index cannot go at '{0}/be\\x07ll/x.db': '{0}/be\\x07ll' is a file, not a folder"),
    ("pipe/x.db", "the index cannot go at {0}/pipe/x.db: {0}/pipe is a file, not a folder"),
], ids=["in a file", "folders to make in a file", "in a link to a file", "in a file whose name does not print",
        "in a pipe, which is no regular file"])
@pytest.mark.parametrize("source", [{"folder": "lib"}, {"csv_path": "MidiDb.csv"}], ids=["a folder", "a CSV"])
def test_an_index_path_that_goes_through_a_file_is_refused_naming_the_file(tmp_path, source, target, said):
    (tmp_path / "lib").mkdir()
    for name in ("plain", "be\x07ll", "lib/a.mid", "MidiDb.csv"):
        (tmp_path / name).write_text("keep")
    (tmp_path / "to a file").symlink_to(tmp_path / "plain")
    os.mkfifo(tmp_path / "pipe")
    with pytest.raises(ValueError) as caught:
        build(tmp_path / target, map_name="gm", **{k: tmp_path / v for k, v in source.items()})
    assert str(caught.value) == said.format(tmp_path)
    assert (tmp_path / "plain").read_text() == "keep"


@pytest.mark.parametrize("target", ["new/deep/x.db", "to a folder/new/x.db"], ids=["folders to make", "in a link to a folder"])
def test_an_index_path_through_folders_is_built_and_the_missing_ones_are_made(tmp_path, target):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "a.mid").write_bytes(TWO_BARS)
    (tmp_path / "there").mkdir()
    (tmp_path / "to a folder").symlink_to(tmp_path / "there")
    assert build(tmp_path / target, folder=tmp_path / "lib", map_name="gm")["parsed"] == 1
    assert len(search(tmp_path / target, limit=None)) == 1


@pytest.mark.parametrize(("source", "map_name", "target", "said"), [
    ({"folder": "lib"}, "sd3", "plain/x.db", "no note map 'sd3'"),
    ({"folder": "gone"}, "gm", "plain/x.db", "no folder at "),
    ({"folder": "lib"}, "gm", "lib/plain/x.db", "is inside the folder it reads"),
], ids=["a map that does not exist", "a source that is not there", "a target inside the folder"])
def test_an_index_path_through_a_file_is_refused_after_the_refusals_before_it(tmp_path, source, map_name, target, said):
    """Each target also goes through a file."""
    (tmp_path / "lib").mkdir()
    for name in ("plain", "lib/plain"):
        (tmp_path / name).write_text("keep")
    with pytest.raises((ValueError, OSError)) as caught:
        build(tmp_path / target, map_name=map_name, **{k: tmp_path / v for k, v in source.items()})
    assert said in str(caught.value) and "cannot go at" not in str(caught.value)


@pytest.mark.parametrize("held", [(), ("sub/notes.txt", "a.mid.txt", "mid", "midi"), ("folder.mid/notes.txt",),
                                  ("link.mid",)],
                         ids=["nothing", "files of other kinds", "a folder named as a MIDI file", "a link to no file"])
def test_a_folder_with_no_midi_file_under_it_is_refused_and_an_index_already_there_is_left_as_it_was(tmp_path, held):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "a.mid").write_bytes(TWO_BARS)
    db = tmp_path / "cache" / "library.sqlite"
    build(db, folder=tmp_path / "lib", map_name="gm")
    before = db.read_bytes()
    (tmp_path / "none").mkdir()
    for name in held:
        (tmp_path / "none" / name).parent.mkdir(exist_ok=True)
        if name == "link.mid":
            (tmp_path / "none" / name).symlink_to("nowhere")
        else:
            (tmp_path / "none" / name).write_bytes(TWO_BARS)
    for target in (db, tmp_path / "new" / "x.db"):
        with pytest.raises(ValueError) as caught:
            build(target, folder=tmp_path / "none", map_name="gm")
        assert str(caught.value) == f"no .mid or .midi file under {tmp_path / 'none'}: nothing to index"
    assert db.read_bytes() == before and [p.name for p in db.parent.iterdir()] == ["library.sqlite"]
    assert not (tmp_path / "new").exists()


def test_the_pages_say_what_index_refuses_as_the_tests_here_check():
    usage = section("docs/usage.md", "### groovebin index\n")
    assert holds(usage, "A folder with no `.mid` or `.midi` file under it, and no subfolder that cannot be listed, is "
                        "refused, and an index already there is left as it was.")
    assert holds(usage, "An index path that goes through a file is refused, naming the file.")
    assert holds(section("docs/api.md", "`library.index.build("), (
        "A folder with no `.mid` or `.midi` file under it, and no subfolder that cannot be listed, is refused, and an "
        "index already at `db` is left as it was."))
    changes = section(*CHANGELOG_0_13_0)
    assert holds(changes, '`index` refuses an index path that goes through a file, naming the file, before its '
                          '"indexing" line, in place of "File exists" or "Not a directory" after it.')
    assert holds(changes, "`index` refuses a folder with no `.mid` or `.midi` file under it and leaves an index "
                          "already there as it was, where it replaced that index with an empty one.")


@pytest.mark.parametrize(("name", "data", "parsed"), [("a.mid", TWO_BARS, 1), ("sub/deep/A.MIDI", TWO_BARS, 1),
                                                      ("a.midi", b"not MIDI", 0)],
                         ids=["a .mid file", "a .MIDI file two folders down", "a file that does not parse"])
def test_a_folder_with_one_midi_file_under_it_is_indexed_whether_or_not_it_parses(tmp_path, name, data, parsed):
    path = tmp_path / "lib" / name
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    counts = build(tmp_path / "x.db", folder=tmp_path / "lib", map_name="gm")
    assert (counts["rows"], counts["parsed"], counts["failed"]) == (1, parsed, 1 - parsed)


def test_a_folder_with_no_midi_file_is_named_as_a_line_shows_it(tmp_path):
    (tmp_path / "be\x07ll").mkdir()
    with pytest.raises(ValueError) as caught:
        build(tmp_path / "x.db", folder=tmp_path / "be\x07ll", map_name="gm")
    assert str(caught.value) == f"no .mid or .midi file under '{tmp_path}/be\\x07ll': nothing to index"


@pytest.mark.parametrize(("target", "said"), [("plain", "exists and is not a pattern library index"),
                                              ("plain/x.db", "cannot go at")])
def test_a_target_is_refused_before_a_folder_with_no_midi_file(tmp_path, target, said):
    (tmp_path / "none").mkdir()
    (tmp_path / "plain").write_text("keep")
    with pytest.raises(ValueError) as caught:
        build(tmp_path / target, folder=tmp_path / "none", map_name="gm")
    assert said in str(caught.value)


@pytest.mark.skipif(os.geteuid() == 0, reason="root lists a folder whatever its permissions")
def test_a_folder_whose_one_subfolder_cannot_be_listed_is_not_taken_for_one_with_no_midi_file(tmp_path):
    locked = tmp_path / "pack" / "locked"
    locked.mkdir(parents=True)
    try:
        locked.chmod(0)
        counts = build(tmp_path / "x.sqlite", folder=tmp_path / "pack", map_name="gm")
    finally:
        locked.chmod(0o755)
    assert (counts["rows"], counts["failed"]) == (1, 1)


@pytest.mark.skipif(os.geteuid() == 0, reason="root searches a folder whatever its permissions")
def test_a_relative_index_path_from_a_working_folder_that_cannot_be_searched_is_an_os_error(tmp_path, monkeypatch):
    """Where the system still names such a folder, as ``os.getcwd`` is made to here, Python 3.14's ``exists()`` says no
    for the path and every parent, so the check finds no parent; earlier Pythons raise from that ``exists()``."""
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "a.mid").write_bytes(TWO_BARS)
    work = (tmp_path / "work").resolve()
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setattr(os, "getcwd", lambda: str(work))
    try:
        work.chmod(0o600)
        with pytest.raises(OSError):
            build(Path("deep/x.db"), folder=tmp_path / "lib", map_name="gm")
    finally:
        work.chmod(0o700)
