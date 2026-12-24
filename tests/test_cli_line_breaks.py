"""Text from the command line that holds a character ``str.isprintable`` rejects, and such a name in an index, add no
line to what a command prints and read one way: on stdout and in an error each is shown in quotes as ``repr`` writes
it, as typed or as the file name of a path typed, ``--db``, ``--csv`` and ``index``'s folder as ``pathlib`` writes
them."""

import ast
import importlib
import pkgutil
import re
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from bass_cli_fixture import BAR, METER, TEMPO, drums, run
from doc_sentences import CHANGELOG_0_12_0, holds, section
from pw_foundation.exceptions import InvalidInputError

from groovebin import _files, cli
from groovebin.events import Event, Note
from groovebin.midi import write
from groovebin.song import Part, Song
from groovebin.transforms import PartWording

LINE_BREAKS = "\n\v\f\r\x1c\x1d\x1e\x85\u2028\u2029"   # every character str.splitlines breaks a line at
ZERO_NUMERATOR = Event(0, b"\xff\x58\x04\x00\x02\x18\x08")


def beat(path):
    """Two bars of a beat in gm: kicks on 1 and 3, snares on 2 and 4, hats on 1 and 3."""
    notes = tuple(Note(b * BAR + t, 120, 10, p, 100) for b in range(2) for t, p in
                  ((0, 36), (0, 42), (960, 38), (1920, 36), (1920, 42), (2880, 38)))
    path.write_bytes(write(Song(960, 0, (Part(960, notes, (TEMPO, METER)),))))


def world(root, brk):
    """The files and texts the cases take: each path's name holds ``é`` then ``brk``, the library's pattern sits in a
    category folder whose name, longer than ``search``'s column, holds ``brk`` before the column ends, beside a file
    that does not parse, the texts ``x`` and ``inner`` hold ``brk`` and ``space`` holds it where it is a space, which a
    number can carry; the reference drums skip a time signature, ``csv`` is not a MidiDb.csv, ``empty`` holds no
    note and ``waltz`` is in 3/4."""
    root.mkdir()
    n = SimpleNamespace(**{k: root / f"{k}é{brk}.mid" for k in ("f", "r", "b", "o", "kept", "missing")})
    n.lib, n.db, n.db2, n.x = root / f"libé{brk}", root / f"dbé{brk}.sqlite", root / f"newé{brk}.sqlite", f"x{brk}"
    n.inner, n.space = f"x{brk}y", brk if brk.isspace() else ""
    drums(n.f)
    drums(n.r, meter=ZERO_NUMERATOR)
    notes = tuple(Note(t * 960, 960, 1, p, 90) for t, p in enumerate((33, 36, 40, 43, 45, 40, 36, 33)))
    n.b.write_bytes(write(Song(960, 0, (Part(960, notes),))))
    n.kept.write_bytes(n.b.read_bytes())
    n.csv, n.empty, n.waltz = root / f"Midié{brk}Db.csv", root / f"emptyé{brk}.mid", root / f"waltzé{brk}.mid"
    drums(n.waltz, meter=Event(0, b"\xff\x58\x04\x03\x02\x18\x08"))
    n.csv.write_text("a,b\n1,2\n")
    n.empty.write_bytes(write(Song(960, 0, (Part(960, ()),))))
    (n.lib / f"Rocké{brk} and roll grooves").mkdir(parents=True)
    beat(n.lib / f"Rocké{brk} and roll grooves" / "beat.mid")
    (n.lib / f"Rocké{brk} and roll grooves" / "broken.mid").write_bytes(b"not midi")
    return n


CASES = {
    "notes": lambda n: ["notes", n.f],
    "remap": lambda n: ["remap", n.f, "--from", "gm", "--to", "addictive-drums-2", "-o", n.o],
    "feel": lambda n: ["feel", n.f, "--from", n.r, "--map", "gm", "-o", n.o],
    "search": lambda n: ["search", "--like", n.r, "--like-map", "gm", "--db", n.db],
    "search --failed": lambda n: ["search", "--failed", "--db", n.db],
    "index": lambda n: ["index", n.lib, "--map", "gm", "--db", n.db2],
    "generate": lambda n: ["generate", "--db", n.db, "--meter", "4/4", "--bars", "1", "--seed", "1", "-o", n.o],
    "generate --follow": lambda n: ["generate", "--follow", n.r, "--db", n.db, "--seed", "1", "-o", n.o],
    "generate --follow-kick": lambda n: ["generate", "--follow", n.r, "--follow-kick", "--db", n.db, "--seed", "1", "-o", n.o],
    "generate --follow-hands": lambda n: ["generate", "--follow", n.r, "--follow-kick", "--follow-hands", "--db", n.db,
                                          "--seed", "1", "-o", n.o],
    "anchors": lambda n: ["anchors", n.r, "--map", "gm"],
    "tempo": lambda n: ["tempo", n.f],
    "tempo --set": lambda n: ["tempo", n.f, "--set", "100@1", "-o", n.o],
    "key": lambda n: ["key", n.b],
    "key --set": lambda n: ["key", n.b, "--set", "A minor@1", "-o", n.o],
    "roots": lambda n: ["roots", n.b, "-o", n.o],
    "analyze": lambda n: ["analyze", n.b, "--drums", n.r, "--drum-map", "gm"],
    "bass": lambda n: ["bass", "--drums", n.r, "--drum-map", "gm", "--chords", "C", "--seed", "1", "-o", n.o],
    "bass --roots-from": lambda n: ["bass", "--drums", n.r, "--drum-map", "gm", "--roots-from", n.b, "--seed", "1",
                                    "-o", n.o],
    "transform": lambda n: ["transform", n.b, "-o", n.o, "--op", f"add:velocity=1{n.space}", "--preset",
                            f"staccato=50{n.space}"],
    "show": lambda n: ["show", n.id, "--db", n.db],
    "malformed: an argument the command does not take": lambda n: ["notes", n.f, n.x],
    "refused: tempo --set at bar 0": lambda n: ["tempo", n.f, "--set", f"100@0{n.x[1:]}", "-o", n.o],
    "refused: tempo --ramp from bar 0": lambda n: ["tempo", n.f, "--ramp", f"0{n.x[1:]}-2:100-120", "-o", n.o],
    "refused: key --set at bar 0": lambda n: ["key", n.b, "--set", f"A minor@0{n.x[1:]}", "-o", n.o],
    "refused: tempo --set": lambda n: ["tempo", n.f, "--set", n.x, "-o", n.o],
    "refused: tempo --ramp": lambda n: ["tempo", n.f, "--ramp", n.x, "-o", n.o],
    "refused: key --set": lambda n: ["key", n.b, "--set", n.x, "-o", n.o],
    "refused: a missing file": lambda n: ["notes", n.missing],
    "refused: a file that is not MIDI": lambda n: ["notes", n.csv],
    "refused: --like a missing file": lambda n: ["search", "--like", n.missing, "--like-map", "gm", "--db", n.db],
    "refused: -o the input": lambda n: ["remap", n.f, "--from", "gm", "--to", "addictive-drums-2", "-o", n.f],
    "refused: -o exists": lambda n: ["transform", n.b, "-o", n.kept, "--op", "add:velocity=1"],
    "refused: --like with no map": lambda n: ["search", "--like", n.r, "--db", n.db],
    "refused: --op": lambda n: ["transform", n.b, "-o", n.o, "--op", n.x],
    "refused: show": lambda n: ["show", n.inner, "--db", n.db],
    "refused: a track not in the file": lambda n: ["notes", n.f, "--track", "9"],
    "refused: remap --track": lambda n: ["remap", n.f, "--from", "gm", "--to", "addictive-drums-2", "-o", n.o,
                                         "--track", "9"],
    "refused: feel --track": lambda n: ["feel", n.f, "--from", n.r, "--map", "gm", "-o", n.o, "--track", "9"],
    "refused: transform --track": lambda n: ["transform", n.b, "-o", n.o, "--op", "add:velocity=1", "--track", "9"],
    "refused: analyze --drum-track": lambda n: ["analyze", n.b, "--drums", n.r, "--drum-map", "gm", "--drum-track", "9"],
    "refused: analyze --track": lambda n: ["analyze", n.b, "--drums", n.r, "--drum-map", "gm", "--track", "9"],
    "refused: key --track": lambda n: ["key", n.b, "--track", "9"],
    "refused: anchors --track": lambda n: ["anchors", n.r, "--map", "gm", "--track", "9"],
    "refused: roots --track": lambda n: ["roots", n.b, "--track", "9"],
    "refused: bass --drum-track": lambda n: ["bass", "--drums", n.r, "--drum-map", "gm", "--chords", "C", "--drum-track",
                                             "9", "-o", n.o],
    "refused: generate --follow-track": lambda n: ["generate", "--follow", n.r, "--follow-track", "9", "-o", n.o],
    "refused: generate --follow with no notes": lambda n: ["generate", "--follow", n.empty, "-o", n.o],
    "refused: generate --follow a missing file": lambda n: ["generate", "--follow", n.missing, "-o", n.o],
    "refused: generate --follow-kick in 3/4": lambda n: ["generate", "--follow", n.waltz, "--follow-kick", "-o", n.o],
    "refused: generate --follow a lane": lambda n: ["generate", "--follow", n.inner, "--meter", "4/4", "-o", n.o],
    "refused: --roots-from with no notes": lambda n: ["bass", "--drums", n.r, "--drum-map", "gm", "--roots-from",
                                                      n.empty, "-o", n.o],
    "refused: index --csv": lambda n: ["index", "--csv", n.csv, "--map", "gm", "--db", n.db2],
    "refused: index into the folder it reads": lambda n: ["index", n.lib, "--map", "gm", "--db", n.lib / n.db2.name],
    "refused: index over the CSV it reads": lambda n: ["index", "--csv", n.csv, "--map", "gm", "--db", n.csv],
    "refused: index over a file that is not an index": lambda n: ["index", n.lib, "--map", "gm", "--db", n.f],
    "refused: index no folder": lambda n: ["index", n.missing, "--map", "gm", "--db", n.db2],
    "refused: index no CSV": lambda n: ["index", "--csv", n.missing, "--map", "gm", "--db", n.db2],
    "refused: search no index": lambda n: ["search", "--db", n.missing],
    "refused: search a file that is not an index": lambda n: ["search", "--db", n.f],
}
NAMED = {   # a refusal that names a file from the command line by the name stdout shows it by
    "refused: a track not in the file": lambda n: n.f.name, "refused: remap --track": lambda n: n.f.name,
    "refused: feel --track": lambda n: n.f.name, "refused: transform --track": lambda n: n.b.name,
    "refused: analyze --drum-track": lambda n: n.r.name, "refused: --roots-from with no notes": lambda n: n.empty.name,
    "refused: analyze --track": lambda n: n.b.name, "refused: key --track": lambda n: n.b.name,
    "refused: anchors --track": lambda n: n.r.name, "refused: roots --track": lambda n: n.b.name,
    "refused: bass --drum-track": lambda n: n.r.name, "refused: generate --follow-track": lambda n: n.r.name,
    "refused: generate --follow with no notes": lambda n: n.empty.name,
    "refused: generate --follow-kick in 3/4": lambda n: n.waltz.name,
}


def typed(arg):
    """A path as a user might type it, with ``/./`` before its last part, so ``pathlib`` writes it otherwise."""
    return f"{arg.parent}/./{arg.name}" if isinstance(arg, Path) else arg


NAME_COLUMNS = ("library", "category", "group_name", "variant", "file")


def outcome(capsys, root, brk, case):
    """The case's exit status, stdout and stderr, the file name ``NAMED`` gives, its arguments as typed, every name the
    index it reads holds, and the positions of the arguments that are paths."""
    n, names = world(root, brk), set()
    if case.startswith(("index", "search", "show", "generate", "refused: --like", "refused: show")):
        assert run(capsys, "index", typed(n.lib), "--map", "gm", "--db", typed(n.db))[0] == 0
        with sqlite3.connect(n.db) as con:
            n.id = con.execute("SELECT id FROM beats WHERE error IS NULL").fetchone()[0]
            names = {v for row in con.execute(f"SELECT {', '.join(NAME_COLUMNS)} FROM beats") for v in row if v}
    listed = CASES[case](n)
    argv, paths = [typed(a) for a in listed], {k for k, a in enumerate(listed) if isinstance(a, Path)}
    try:
        status = run(capsys, *argv)
    except SystemExit as e:
        status = (e.code, *capsys.readouterr())
    return (*status, NAMED[case](n) if case in NAMED else None, argv, names, paths)


def as_pathlib(argv):
    """The positions in ``argv`` of ``--db``'s and ``--csv``'s values and ``index``'s folder."""
    return {k for k in range(1, len(argv)) if argv[k - 1] in ("--db", "--csv") or (k == 1 and argv[0] == "index")}


def shown_forms(argv, paths, names=()):
    """Each text of ``argv`` as ``repr`` writes it: as typed, but ``--db``, ``--csv`` and ``index``'s folder as
    ``pathlib`` writes them, and the file name taken from each at ``paths``; and each of ``names``."""
    as_typed = {str(Path(a)) if k in as_pathlib(argv) else a for k, a in enumerate(argv)}
    return {repr(f) for f in as_typed | {Path(argv[k]).name for k in paths} | set(names)}


def a_part_typed(quoted, argv):
    """Whether ``quoted`` is ``repr`` of a part of a text typed, which a refusal can name."""
    return any(ast.literal_eval(quoted) in a for k, a in enumerate(argv) if k not in as_pathlib(argv))


QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
SENTENCES = ("Text from the command line that holds a character Python does not count as printable (`str.isprintable`), "
             "a tab or a line break among them, is shown in quotes as `repr` writes it, on stdout and in an error: as "
             "typed, or the part of it a refusal names, or as the file name of a path typed, but `--db`, `--csv` and "
             "`index`'s folder as `pathlib` writes them.",
             "Python's usage error for an abbreviated flag that could match several flags shows it as typed, with any "
             "value after its `=`.",
             "The names `index`, `search` and `show` print from an index are shown the same way as text from the command "
             "line.",
             "In an error that exits 1, any other character `str.splitlines` breaks a line at is written as `repr` "
             "escapes it.")
CHANGELOG = ("Text from the command line that holds a character that does not print is shown in quotes as `repr` writes "
             "it in an error as well as on stdout, an argument the command does not take included but not an "
             "abbreviated flag that could match several, and so is such a name `index`, `search` or `show` prints from "
             "an index.")


@pytest.mark.parametrize("brk", [*LINE_BREAKS, "\t", "\xa0", "\x1b"])
@pytest.mark.parametrize("case", CASES)
def test_a_character_that_does_not_print_typed_in_a_path_or_text_or_named_in_an_index_adds_no_line(tmp_path, capsys,
                                                                                                    case, brk):
    """Each case, every path it gives holding the character and typed with ``/./``, the texts ``x`` and ``inner``
    where it gives them, and an index whose category holds it where it reads one: as many lines out and on stderr as
    with the same names without it, and the run ends the same way. On stdout and stderr the character is escaped,
    inside quotes, and each quoted text that holds it is one of ``shown_forms``, or in an error a part of a text typed;
    the stream the case writes the text to shows it, and a refusal in ``NAMED`` holds the file's name as ``repr`` writes
    it."""
    rc, out, err, *_ = outcome(capsys, tmp_path / "plain", "", case)
    rc2, out2, err2, name, argv, names, paths = outcome(capsys, tmp_path / "broken", brk, case)
    assert (rc2, len(out2.splitlines()), len(err2.splitlines())) == (rc, len(out.splitlines()), len(err.splitlines())), (
        out2 + err2)
    assert rc == (1 if case.startswith("refused") else 2 if case.startswith("malformed") else 0), out + err
    escaped = repr(brk)[1:-1]
    for stream in (out2, err2):
        outside = [QUOTED.sub("", line) for line in stream.splitlines()]
        assert (all(line.isprintable() for line in stream.splitlines()), any(escaped in s for s in outside)) == (
            True, False), stream
        assert all(q in shown_forms(argv, paths, names) or (stream is err2 and a_part_typed(q, argv))
                   for q in QUOTED.findall(stream) if escaped in q), stream
    assert escaped in (err2 if rc2 else out2), out2 + err2
    if name is not None:
        assert repr(name) in err2, err2


@pytest.mark.parametrize("brk", ["\t", "\x1b", "\n"])
def test_an_abbreviated_flag_that_could_match_several_is_shown_as_typed_and_any_other_text_is_not(capsys, brk):
    """``--li`` could be ``--library``, ``--like``, ``--like-map`` or ``--limit``; ``--zz`` is no flag's start."""
    with pytest.raises(SystemExit):
        cli.main(["search", "--li=a" + brk + "b"])
    ambiguous = capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["search", "--zz=a" + brk + "b"])
    unknown = capsys.readouterr().err
    assert (f"ambiguous option: --li=a{brk}b could match" in ambiguous, repr(f"--zz=a{brk}b") in unknown) == (True, True)


def test_the_sentences_are_on_the_usage_page_and_in_the_changelog():
    root = Path(__file__).parents[1]
    usage = (root / "docs" / "usage.md").read_text()
    changelog = section(*CHANGELOG_0_12_0)
    assert [holds(usage, sentence, SENTENCES[0]) for sentence in SENTENCES] + [holds(changelog, CHANGELOG)] == (
        [True] * (len(SENTENCES) + 1))


@pytest.mark.parametrize("brk", LINE_BREAKS)
@pytest.mark.parametrize("error", [PartWording, InvalidInputError, OSError, ValueError, ArithmeticError, sqlite3.Error])
def test_an_error_of_each_kind_the_boundary_reports_escapes_its_line_breaks(monkeypatch, capsys, error, brk):
    def refuse(args):
        raise error(f"the part's{brk}x")
    monkeypatch.setitem(cli.COMMANDS, "notes", refuse)
    word = "track's" if error is PartWording else "part's"
    assert (cli.main(["notes", "x.mid"]), capsys.readouterr().err) == (1, f"groovebin: the {word}{repr(brk)[1:-1]}x\n")


def track_calls(folder):
    """Every call of ``track_indices`` in the ``.py`` files under ``folder``, as (file name, line): by its name, by a
    name an import binds it to, or as an attribute."""
    calls = set()
    for p in folder.rglob("*.py"):
        tree = ast.parse(p.read_text())
        names = {"track_indices"} | {a.asname for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                                     for a in node.names if a.name == "track_indices" and a.asname}
        calls |= {(p.name, node.lineno) for node in ast.walk(tree) if isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Name) and node.func.id in names)
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "track_indices"))}
    return calls


def test_the_call_finder_finds_a_call_by_name_alias_or_attribute_and_nothing_else(tmp_path):
    (tmp_path / "a.py").write_text("from ._files import track_indices, track_indices as pick\nfrom . import _files\n"
                                   "track_indices(1)\npick(2)\n_files.track_indices(3)\ntrack(4)\nother.pick(5)\n")
    assert track_calls(tmp_path) == {("a.py", 3), ("a.py", 4), ("a.py", 5)}


def test_each_call_that_refuses_a_track_is_reached_by_a_named_case(tmp_path, capsys, monkeypatch):
    """Every ``track_indices`` call in the package, found in its source, is the one that refuses in a case of
    ``NAMED``; every module name bound to the function is spied on."""
    package = Path(cli.__file__).parent
    calls = track_calls(package)
    real, refused = _files.track_indices, set()

    def spy(*args):
        try:
            return real(*args)
        except InvalidInputError:
            caller = sys._getframe(1)
            refused.add((Path(caller.f_code.co_filename).name, caller.f_lineno))
            raise
    modules = [importlib.import_module(m.name) for m in pkgutil.walk_packages([str(package)], "groovebin.")]
    for module in modules:
        for name, value in list(vars(module).items()):
            if value is real:
                monkeypatch.setattr(module, name, spy)
    for k, case in enumerate(NAMED):
        assert outcome(capsys, tmp_path / str(k), "\t", case)[0] == 1, case
    assert calls and refused == calls, (calls, refused)
