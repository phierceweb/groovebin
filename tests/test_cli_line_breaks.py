"""Text from the command line that holds a character ``str.isprintable`` rejects adds no line to what a command
prints, whether a path (``index``'s folder and ``--db`` as ``pathlib`` writes them), a file name taken from one or other
text: on stdout it is shown in quotes as ``repr`` writes it, and an error that exits 1 escapes its line breaks."""

import ast
import re
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from bass_cli_fixture import drums, run
from doc_sentences import CHANGELOG_0_11_0, section
from pw_foundation.exceptions import InvalidInputError

from groovebin import _commands_bass, _commands_library, _commands_timing, _commands_transform, _files, cli
from groovebin.events import Event, Note
from groovebin.midi import write
from groovebin.song import Part, Song
from groovebin.transforms import PartWording

LINE_BREAKS = "\n\v\f\r\x1c\x1d\x1e\x85\u2028\u2029"   # every character str.splitlines breaks a line at
ZERO_NUMERATOR = Event(0, b"\xff\x58\x04\x00\x02\x18\x08")


def world(root, brk):
    """The files and texts the cases take: each path's name holds ``é`` then ``brk``, but the library's own pattern,
    and the texts ``x`` and ``inner`` hold ``brk``; the reference drums skip a time signature, ``csv`` is not a
    MidiDb.csv and ``empty`` holds no note."""
    root.mkdir()
    n = SimpleNamespace(**{k: root / f"{k}é{brk}.mid" for k in ("f", "r", "b", "o", "kept", "missing")})
    n.lib, n.db, n.db2, n.x = root / f"libé{brk}", root / f"dbé{brk}.sqlite", root / f"newé{brk}.sqlite", f"x{brk}"
    n.inner = f"x{brk}y"
    drums(n.f)
    drums(n.r, meter=ZERO_NUMERATOR)
    notes = tuple(Note(t * 960, 960, 1, p, 90) for t, p in enumerate((33, 36, 40, 43, 45, 40, 36, 33)))
    n.b.write_bytes(write(Song(960, 0, (Part(960, notes),))))
    n.kept.write_bytes(n.b.read_bytes())
    n.csv, n.empty = root / f"Midié{brk}Db.csv", root / f"emptyé{brk}.mid"
    n.csv.write_text("a,b\n1,2\n")
    n.empty.write_bytes(write(Song(960, 0, (Part(960, ()),))))
    n.lib.mkdir()
    drums(n.lib / "beat.mid")
    return n


CASES = {
    "notes": lambda n: ["notes", n.f],
    "remap": lambda n: ["remap", n.f, "--from", "gm", "--to", "addictive-drums-2", "-o", n.o],
    "feel": lambda n: ["feel", n.f, "--from", n.r, "--map", "gm", "-o", n.o],
    "search": lambda n: ["search", "--like", n.r, "--like-map", "gm", "--db", n.db],
    "index": lambda n: ["index", n.lib, "--map", "gm", "--db", n.db2],
    "generate": lambda n: ["generate", "--db", n.db, "--meter", "4/4", "--bars", "1", "--seed", "1", "-o", n.o],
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
    "transform": lambda n: ["transform", n.b, "-o", n.o, "--op", f"add:velocity=1{n.x[1:]}", "--preset",
                            f"staccato=50{n.x[1:]}"],
    "refused: tempo --set": lambda n: ["tempo", n.f, "--set", n.x, "-o", n.o],
    "refused: tempo --ramp": lambda n: ["tempo", n.f, "--ramp", n.x, "-o", n.o],
    "refused: key --set": lambda n: ["key", n.b, "--set", n.x, "-o", n.o],
    "refused: a missing file": lambda n: ["notes", n.missing],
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
    "refused: --roots-from with no notes": lambda n: ["bass", "--drums", n.r, "--drum-map", "gm", "--roots-from",
                                                      n.empty, "-o", n.o],
    "refused: index --csv": lambda n: ["index", "--csv", n.csv, "--map", "gm", "--db", n.db2],
}
NAMED = {   # a refusal that names a file from the command line by the name stdout shows it by
    "refused: a track not in the file": lambda n: n.f.name, "refused: remap --track": lambda n: n.f.name,
    "refused: feel --track": lambda n: n.f.name, "refused: transform --track": lambda n: n.b.name,
    "refused: analyze --drum-track": lambda n: n.r.name, "refused: --roots-from with no notes": lambda n: n.empty.name,
    "refused: analyze --track": lambda n: n.b.name, "refused: key --track": lambda n: n.b.name,
    "refused: anchors --track": lambda n: n.r.name, "refused: roots --track": lambda n: n.b.name,
    "refused: bass --drum-track": lambda n: n.r.name,
}


def typed(arg):
    """A path as a user might type it, with ``/./`` before its last part, so ``pathlib`` writes it otherwise."""
    return f"{arg.parent}/./{arg.name}" if isinstance(arg, Path) else arg


def outcome(capsys, root, brk, case):
    n = world(root, brk)
    if case in ("search", "generate", "refused: --like with no map", "refused: show"):
        assert run(capsys, "index", typed(n.lib), "--map", "gm", "--db", typed(n.db))[0] == 0
    argv = [typed(a) for a in CASES[case](n)]
    return (*run(capsys, *argv), NAMED[case](n) if case in NAMED else None, argv)


def shown_forms(argv):
    """Each text of ``argv`` as ``repr`` writes it: as typed, but ``index``'s folder and ``--db`` as ``pathlib`` writes
    them, and the file name taken from each."""
    pathlib_form = {k for k, a in enumerate(argv) if (k and argv[k - 1] == "--db") or (k == 1 and argv[0] == "index")}
    return {repr(f) for k, a in enumerate(argv) for f in (str(Path(a)) if k in pathlib_form else a, Path(a).name)}


QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
SENTENCE = ("On stdout, text from the command line that holds a character Python does not count as printable "
            "(`str.isprintable`), a tab or a line break among them, is shown in quotes as `repr` writes it, whether a "
            "path (`index`'s folder and `--db` as `pathlib` writes them), a file name taken from one or other text; in "
            "an error that exits 1, each character `str.splitlines` breaks a line at is written as `repr` escapes it.")
CHANGELOG = ("- On stdout, text from the command line that holds a character Python does not count as printable is "
             "shown in quotes as `repr` writes it, whether a path (`index`'s folder and `--db` as `pathlib` writes "
             "them), a file name taken from one or other text; in an error that exits 1 each line break is written as "
             "`repr` escapes it, so neither adds a line.")


@pytest.mark.parametrize("brk", [*LINE_BREAKS, "\t", "\xa0"])
@pytest.mark.parametrize("case", CASES)
def test_a_character_that_does_not_print_typed_in_a_path_or_text_adds_no_line(tmp_path, capsys, case, brk):
    """Each case, every path it gives holding the character and typed with ``/./``, and the texts ``x`` and ``inner``
    where it gives them: as many lines out and on stderr as with the same names without it, and the run ends the same
    way. On stdout the character is escaped, inside quotes, and each quoted text that holds it is one of
    ``shown_forms``; an error holds a line break escaped, and a refusal in ``NAMED`` the file's name as ``repr`` writes
    it."""
    rc, out, err, *_ = outcome(capsys, tmp_path / "plain", "", case)
    rc2, out2, err2, name, argv = outcome(capsys, tmp_path / "broken", brk, case)
    assert (rc2, len(out2.splitlines()), len(err2.splitlines())) == (rc, len(out.splitlines()), len(err.splitlines())), (
        out2 + err2)
    assert rc == (1 if case.startswith("refused") else 0), out + err
    escaped = repr(brk)[1:-1]
    outside = [QUOTED.sub("", line) for line in out2.splitlines()]
    assert (all(line.isprintable() for line in out2.splitlines()), any(escaped in s for s in outside),
            escaped in out2 or rc2 == 1) == (True, False, True), out2
    assert {s for s in QUOTED.findall(out2) if escaped in s} <= shown_forms(argv), out2
    if rc2 and brk in LINE_BREAKS:
        assert escaped in err2, err2
    if name is not None:
        assert repr(name) in err2, err2


def test_the_sentence_is_on_the_usage_page_and_in_the_changelog():
    root = Path(__file__).parents[1]
    usage = " ".join((root / "docs" / "usage.md").read_text().split())
    changelog = " ".join(section(*CHANGELOG_0_11_0).split())
    assert (SENTENCE in usage, CHANGELOG in changelog) == (True, True)


@pytest.mark.parametrize("brk", LINE_BREAKS)
@pytest.mark.parametrize("error", [PartWording, InvalidInputError, OSError, ValueError, ArithmeticError, sqlite3.Error])
def test_an_error_of_each_kind_the_boundary_reports_escapes_its_line_breaks(monkeypatch, capsys, error, brk):
    def refuse(args):
        raise error(f"the part's{brk}x")
    monkeypatch.setitem(cli.COMMANDS, "notes", refuse)
    word = "track's" if error is PartWording else "part's"
    assert (cli.main(["notes", "x.mid"]), capsys.readouterr().err) == (1, f"groovebin: the {word}{repr(brk)[1:-1]}x\n")


def test_each_call_that_refuses_a_track_is_reached_by_a_named_case(tmp_path, capsys, monkeypatch):
    """Every ``track_indices`` call in the package, found in its source, is the one that refuses in a case of
    ``NAMED``."""
    package = Path(cli.__file__).parent
    calls = {(p.name, node.lineno) for p in package.rglob("*.py") for node in ast.walk(ast.parse(p.read_text()))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "track_indices"}
    real, refused = _files.track_indices, set()

    def spy(*args):
        try:
            return real(*args)
        except InvalidInputError:
            caller = sys._getframe(1)
            refused.add((Path(caller.f_code.co_filename).name, caller.f_lineno))
            raise
    for module in (cli, _commands_bass, _commands_library, _commands_timing, _commands_transform):
        monkeypatch.setattr(module, "track_indices", spy)
    for k, case in enumerate(NAMED):
        assert outcome(capsys, tmp_path / str(k), "\t", case)[0] == 1, case
    assert calls and refused == calls, (calls, refused)
