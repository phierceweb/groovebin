import inspect
import shlex
import sqlite3
import typing
from contextlib import closing

import pytest
from doc_sentences import holds, section
from smf_bytes import BARE, EOT, FORMAT_1, TWO_BARS, csv_row, smf, write_csv

from groovebin.library import search as search_module
from groovebin.library.index import build
from groovebin.library.groove_text import parse_rhythm
from groovebin.library.search import (RANGES, Filters, failed, find_group, full_rows, get, parse_range, search,
                                      similar)


@pytest.fixture
def db(tmp_path):
    lines = [csv_row("a.mid", "Alpha 50% Mix", "Verse 01", "Rock", "4/4", "97.999985", True, "0.5", "0.72", TWO_BARS),
             csv_row("b.mid", "Beta", "Fills 02", "jazz", "3/4", "125.0", False, "0.66", "0.4", FORMAT_1),
             csv_row("c.mid", "Gamma", "Chorus", "Rock", "4/4", "140.0", True, "0.5", "0.9", "4D546864"),
             csv_row("d.mid", "Beta Two", "Chorus 1", "jazz", "3/4", "125.0", True, "0.66", "0.4", FORMAT_1)]
    path = tmp_path / "library.sqlite"
    build(path, csv_path=write_csv(tmp_path / "csv" / "MidiDb.csv", lines), map_name="gm")
    return path


def ids(db, **filters):
    return sorted(r["variant"] for r in search(db, **filters))


def test_a_limit_past_what_sqlite_counts_is_refused_before_the_query(db):
    with pytest.raises(ValueError, match="not 0 to"):
        search(db, limit=2**63)
    with pytest.raises(ValueError, match="not 0 to"):
        search(db, limit=-1)


def test_every_filter(db):
    cases = {"category": ("rock", ["Verse 01"]), "meter": ("3/4", ["Chorus 1", "Fills 02"]),
             "tempo": ("100-130", ["Chorus 1", "Fills 02"]), "swing": ("<0.55", ["Verse 01"]),
             "intensity": (">0.7", ["Verse 01"]), "variant": ("fill", ["Fills 02"]), "group": ("%", ["Verse 01"]),
             "library": ("LIB ONE", ["Chorus 1", "Fills 02", "Verse 01"]), "role": ("chorus", ["Chorus 1"])}
    for name, (value, want) in cases.items():
        assert ids(db, **{name: value}) == want, name
    assert (ids(db, fill=True), ids(db, beat=True)) == (["Fills 02"], ["Chorus 1", "Verse 01"])
    assert (ids(db, tempo="98"), ids(db, tempo="97"), ids(db, tempo=">=125")) == (["Verse 01"], [], ["Chorus 1", "Fills 02"])
    assert len(search(db, limit=1)) == 1
    with pytest.raises(ValueError, match="a limit of -1 rows is not 0 to"):
        search(db, limit=-1)
    assert {"role", "map"} <= set(search(db)[0])


def test_a_row_that_did_not_parse_is_left_out(db):
    assert "Chorus" not in ids(db)


def test_a_pattern_with_no_notes_is_left_out_of_every_search(tmp_path):
    """A track that ends two bars in with no note and a track holding only its end, under a drum map: `search` and
    `full_rows` leave them out by their bars, `similar` by their rhythm as well."""
    folder = tmp_path / "lib"
    folder.mkdir()
    for name, data in (("a.mid", BARE), ("silent.mid", smf(0, 480, [(1920, EOT)])), ("ended.mid", smf(0, 480, [(0, EOT)]))):
        (folder / name).write_bytes(data)
    db = tmp_path / "x.sqlite"
    build(db, folder=folder, map_name="gm")
    bars, _voices = parse_rhythm("kick=x...............")
    assert [[r["file"] for r in rows] for rows in (search(db), full_rows(db), similar(db, bars))] == [["a.mid"]] * 3


def failing(tmp_path):
    """Rows that do not parse whose file order is not their key order, two of one name in a CSV, and a row that
    parses."""
    lines = [csv_row(file, "G", file, "Rock", "4/4", "120", True, "0.5", "0.5", data)
             for file, data in (("b.mid", "4D"), ("a.mid", "4D546865"), ("c.mid", TWO_BARS), ("b.mid", "4D5468"),
                                ("B.mid", "00"))]
    db = tmp_path / "f.sqlite"
    build(db, csv_path=write_csv(tmp_path / "f" / "MidiDb.csv", lines), map_name="gm")
    return db


def test_failed_lists_the_rows_that_did_not_parse_by_file_name_then_key_with_their_labels(tmp_path):
    db = failing(tmp_path)
    got = failed(db)
    with closing(sqlite3.connect(db)) as con:
        keys = dict(con.execute("SELECT id, key FROM beats"))
    assert [r["file"] for r in got] == ["B.mid", "a.mid", "b.mid", "b.mid"]
    assert sorted(got, key=lambda r: keys[r["id"]]) != got                # the key alone would order them otherwise
    assert keys[got[2]["id"]] < keys[got[3]["id"]] and [r["variant"] for r in got[2:]] == ["b.mid", "b.mid"]
    assert all(set(r) == {"id", "file", "library", "category", "group_name", "variant", "error"} for r in got)
    assert all(r["error"] and (r["library"], r["category"], r["group_name"]) == ("Lib One", "Rock", "G") for r in got)
    assert [r["id"] for r in failed(db, limit=3)] == [r["id"] for r in got[:3]] and failed(db, limit=0) == []
    with pytest.raises(ValueError, match="not 0 to"):
        failed(db, limit=-1)


def old_index(where, schema, source, maps, **meta):
    """An index as another groovebin wrote it: ``meta`` with its schema, source kind and the rows ``meta`` gives (a
    ``path``, a ``map``), and rows holding only their map."""
    with closing(sqlite3.connect(where)) as con, con:
        con.execute("CREATE TABLE meta (name TEXT PRIMARY KEY, value TEXT)")
        con.executemany("INSERT INTO meta VALUES (?, ?)", [("schema", schema), ("source", source), *meta.items()])
        if maps is not None:
            con.execute("CREATE TABLE beats (key TEXT PRIMARY KEY, map TEXT)")
            con.executemany("INSERT INTO beats VALUES (?, ?)", [(str(k), m) for k, m in enumerate(maps)])
    return where


STAND_IN = "this command, FOLDER being the folder it indexed: groovebin index FOLDER"


REBUILD = ("An index in a layout this version does not read, such as one written before 0.5.0, is refused with the "
           "`groovebin index` command that builds it again, which ends the message and starts after the first colon "
           "that follows the words \"this command\".",
           "It holds the folder or CSV the index was built from, else `FOLDER` or `CSV` in its place; the `--map` it was "
           "built with, else `--map` where its patterns share a map; and its `--db`.",
           "A path or map name in the command that holds a character that does not print is shown in quotes as `repr` "
           "writes it, which a shell does not read: retype it.")


def test_the_usage_page_says_where_the_rebuild_command_starts_and_what_it_holds():
    assert [holds(section("docs/usage.md", "### groovebin index"), s, REBUILD[0]) for s in REBUILD] == [True] * 3


@pytest.mark.parametrize(("schema", "source", "maps", "meta", "command"), [
    ("4", "folder", ["gm", "gm"], {}, STAND_IN + " --map gm --db {db}"),
    ("2", "csv", ["addictive-drums-2"], {},
     "this command, CSV being the MidiDb.csv it indexed: groovebin index --csv CSV --map addictive-drums-2 --db {db}"),
    ("3", "folder", [None, None], {}, STAND_IN + " --db {db}"),
    ("4", "folder", [], {}, STAND_IN + " --db {db}"),
    ("4", "folder", None, {}, STAND_IN + " --db {db}"),
    ("4", "folder", ["gm", "ezbass"], {}, STAND_IN + " --db {db}"),
    ("6", "folder", ["ezbass"], {"path": "/grooves/my lib"},
     "this command: groovebin index '/grooves/my lib' --map ezbass --db {db}"),
    ("6", "csv", ["gm"], {"path": "/grooves/MidiDb.csv"},
     "this command: groovebin index --csv /grooves/MidiDb.csv --map gm --db {db}"),
    ("6", "folder", ["gm"], {"path": "/grooves/a\x1bb"}, "this command: groovebin index '/grooves/a\\x1bb' --map gm --db {db}"),
    ("6", "folder", ["gm"], {"path": "/grooves/a`b $x"}, "this command: groovebin index '/grooves/a`b $x' --map gm --db {db}"),
    ("7", "folder", [], {"path": "/grooves/empty", "map": "gm"},
     "this command: groovebin index /grooves/empty --map gm --db {db}"),
    ("7", "folder", ["gm"], {"path": "/grooves/lib", "map": ""}, "this command: groovebin index /grooves/lib --db {db}"),
    ("7", "folder", ["gm", "gm"], {"map": "ezbass"}, STAND_IN + " --map ezbass --db {db}"),
])
def test_an_index_of_another_schema_is_refused_with_the_command_that_rebuilds_it(tmp_path, schema, source, maps, meta,
                                                                                  command):
    """The command ends the message, after the first colon that follows "this command": with the path it kept, or
    ``FOLDER`` or ``CSV`` and which to give; the map it kept, ``''`` for none, else the map its rows share, or no
    ``--map`` where they hold none, two, or no rows or table at all; each word quoted for a shell, or as `repr` writes
    it where it does not print."""
    db = old_index(tmp_path / "old index.sqlite", schema, source, maps, **meta)
    with pytest.raises(ValueError) as e:
        search(db)
    assert str(e.value) == ("the index is in a layout this version does not read: rebuild it with "
                            + command.format(db=f"'{db}'"))


def where_the_usage_page_says_the_command_starts(said):
    """After the first colon that follows the words "this command"."""
    return said[said.index("this command") + len("this command"):].split(": ", 1)[1]


@pytest.mark.parametrize("name", ["this command: old.sqlite", "rebuild it with this command: x.sqlite", "a: b.sqlite"])
@pytest.mark.parametrize("path", [{"path": "/grooves/this command: lib"}, {}], ids=["kept", "FOLDER"])
def test_the_rebuild_command_starts_where_the_usage_page_says_whatever_the_paths_hold(tmp_path, name, path):
    """The index's path and the folder's hold the words and the colon the rule looks for."""
    db = old_index(tmp_path / name, "6", "folder", ["gm"], **path)
    with pytest.raises(ValueError) as e:
        search(db)
    folder = "'/grooves/this command: lib'" if path else "FOLDER"
    assert where_the_usage_page_says_the_command_starts(str(e.value)) == (
        f"groovebin index {folder} --map gm --db {shlex.quote(str(db))}")


def test_a_file_that_is_no_index_is_refused_without_a_command(tmp_path):
    sqlite3.connect(tmp_path / "other.sqlite").close()
    (tmp_path / "text.sqlite").write_text("no index")
    for name in ("other.sqlite", "text.sqlite"):
        with pytest.raises(ValueError) as e:
            search(tmp_path / name)
        assert str(e.value) == (f"{tmp_path / name} is not a pattern library index this version reads: rebuild it "
                                "with `groovebin index`")


def test_range_syntax():
    cases = {"100-130": ("{col} >= ? AND {col} < ?", [99.5, 130.5]), "<0.55": ("ROUND({col}, 3) < ?", [0.55]),
             "0.7": ("{col} >= ? AND {col} < ?", [0.65, 0.75]), ">2": ("ROUND({col}, 3) > ?", [2.0]),
             "<=2.5": ("ROUND({col}, 3) <= ?", [2.5]), ">=.5": ("ROUND({col}, 3) >= ?", [0.5])}
    for text, (want, bounds) in cases.items():
        condition, got = parse_range(text)
        assert (condition, [round(b, 9) for b in got]) == (want, bounds), text
    with pytest.raises(ValueError, match=r"bad range '130-100': 130 is above 100"):
        parse_range("130-100")
    for bad in ("fast", "<", "1-2-3", "=5", "١٠٠-١٣٠", "<٢", "٩٨", "1.٥"):
        with pytest.raises(ValueError, match="bad number filter"):
            parse_range(bad)


def test_every_bound_compares_the_value_rounded_to_the_digits_written(tmp_path):
    db = tmp_path / "edge.sqlite"
    lines = [csv_row(f"{t}.mid", "G", t, "Rock", "4/4", t, True, "0.5", "0.5", TWO_BARS) for t in ("55.99998", "97.999985", "140.000137")]
    build(db, csv_path=write_csv(tmp_path / "edge" / "MidiDb.csv", lines), map_name="gm")
    cases = {"98-120": [98], "120-140": [140], "<=97": [56], ">=98": [98, 140], "<56": [], "<=56": [56],
             ">140": [], "56": [56], ">97.99": [98, 140], "97.99": [], "98.0": [98]}
    for text, want in cases.items():
        assert sorted(round(r["tempo"]) for r in search(db, tempo=text)) == want, text


def test_get_by_id_or_prefix_and_its_refusals(db, tmp_path):
    a = search(db, variant="Verse")[0]["id"]
    assert get(db, a[:6])["variant"] == "Verse 01"
    with pytest.raises(ValueError, match="no pattern ffffffff in the index"):
        get(db, "ffffffff")
    with pytest.raises(ValueError, match="bad pattern id 'zz': the hex id `groovebin search` prints"):
        get(db, "zz")
    with pytest.raises(FileNotFoundError, match="no pattern library index at .*: build it with `groovebin index`"):
        search(tmp_path / "none.sqlite")
    sqlite3.connect(tmp_path / "other.sqlite").close()
    with pytest.raises(ValueError, match="rebuild it with `groovebin index`"):
        search(tmp_path / "other.sqlite")


def test_find_group_takes_a_whole_name_or_one_substring(db):
    assert find_group(db, "alpha 50% mix") == ("Lib One", "Alpha 50% Mix")
    assert find_group(db, "beta") == ("Lib One", "Beta")
    assert find_group(db, "Two") == ("Lib One", "Beta Two")
    with pytest.raises(ValueError, match="no group in the index matches 'delta'"):
        find_group(db, "delta")
    with pytest.raises(ValueError, match=r"2 groups match 'et' \('Beta', 'Beta Two'\): give more of the name"):
        find_group(db, "et")


def test_the_filters_type_names_every_filter_a_search_takes_its_type_and_none_as_required(db):
    hints = typing.get_type_hints(search_module._where)
    named = [name for name, p in inspect.signature(search_module._where).parameters.items() if p.kind is p.KEYWORD_ONLY]
    taken = {name: hints[name] for name in named} | dict.fromkeys(RANGES, hints["ranges"])
    # with its qualifiers: under postponed annotations a Required[...] key shows nowhere else at run time
    assert typing.get_type_hints(Filters, include_extras=True) == taken
    assert Filters.__required_keys__ == frozenset() and Filters.__optional_keys__ == frozenset(taken)
    assert len(search(db, **dict.fromkeys(Filters.__annotations__))) == 3     # every name is taken; none set filters


@pytest.mark.parametrize("function", [search, similar, full_rows])
def test_each_search_takes_its_filters_as_the_filters_type(function):
    filters = inspect.signature(function).parameters["filters"]
    assert filters.kind is filters.VAR_KEYWORD
    assert typing.get_type_hints(function)["filters"] == typing.Unpack[Filters]
