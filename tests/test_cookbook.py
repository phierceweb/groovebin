"""`docs/cookbook.md`, run: every command in its ``console`` blocks, in page order in one folder holding the page's
made-up material, prints what the page shows under it."""

import re
import shlex
from pathlib import Path

from groovebin.cli import main
from groovebin.events import Event, Note
from groovebin.midi import write
from groovebin.song import Part, Song

PAGE = Path(__file__).resolve().parents[1] / "docs" / "cookbook.md"
RECIPES = ["Move a groove to your kit", "Find grooves like this one", "Drums to a rhythm", "Bass to the drums",
           "Hear it"]
PPQ = 480
KICK, SNARE, HAT, OPEN = 36, 38, 42, 46
EIGHTHS, SIXTEENTHS = range(0, 16, 2), range(16)


def drums(kicks, snares, hats, *, bars=1, opens=()):
    """A General MIDI drum file at 100 bpm in 4/4 on channel 10, its strokes given as sixteenths of the bar."""
    step, notes = PPQ // 4, []
    for at in range(0, bars * 16 * step, 16 * step):
        notes += [Note(at + s * step, step, 10, KICK, 110) for s in kicks]
        notes += [Note(at + s * step, step, 10, SNARE, 100 if s % 4 == 0 else 45) for s in snares]
        notes += [Note(at + s * step, step, 10, HAT, 90 if s % 4 == 0 else 65) for s in hats]
        notes += [Note(at + s * step, step, 10, OPEN, 80) for s in opens]
    meta = (Event(0, b"\xff\x51\x03" + (600_000).to_bytes(3, "big")), Event(0, b"\xff\x58\x04\x04\x02\x18\x08"))
    return write(Song(PPQ, 0, (Part(PPQ, notes, meta),)))


LIBRARY = {
    "Rock/Straight/verse 1.mid": drums((0, 8), (4, 12), EIGHTHS, bars=2),
    "Rock/Straight/verse 2.mid": drums((0, 6, 8), (4, 12), EIGHTHS, bars=2),
    "Rock/Straight/chorus.mid": drums((0, 8, 10), (4, 12), range(0, 14, 2), opens=(14,), bars=2),
    "Rock/Straight/fill.mid": drums((0,), (8, 10, 12, 13, 14, 15), (0, 2, 4, 6)),
    "Funk/Tight/verse.mid": drums((0, 3, 10), (4, 7, 12, 15), SIXTEENTHS, bars=2),
    "Funk/Tight/chorus.mid": drums((0, 3, 6, 10), (4, 12, 15), SIXTEENTHS, bars=2),
}


def material(root: Path) -> None:
    """The library the page indexes, ``grooves``, and the groove of one's own it starts from, ``groove.mid``."""
    for name, data in LIBRARY.items():
        (root / "grooves" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "grooves" / name).write_bytes(data)
    (root / "groove.mid").write_bytes(drums((0, 6, 8, 11), (4, 12), EIGHTHS, bars=2))


def runs(page: str) -> list[tuple[str, list[str]]]:
    """Each command of each ``console`` block, after its ``$ ``, with the lines shown under it."""
    found: list[tuple[str, list[str]]] = []
    for body in re.findall(r"^```console\n(.*?)^```$", page, re.MULTILINE | re.DOTALL):
        for line in body.rstrip("\n").split("\n"):
            if line.startswith("$ "):
                found.append((line[2:], []))
            else:
                found[-1][1].append(line)
    return found


def test_the_page_holds_the_five_jobs_in_order_and_its_contents_link_each_section():
    page = PAGE.read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", page, re.MULTILINE)
    contents = re.findall(r"^- \[(.+)\]\(#(.+)\)$", page.split("## Table of Contents", 1)[1].split("\n## ", 1)[0],
                          re.MULTILINE)
    assert headings == ["Table of Contents", *RECIPES, "Adding a recipe"]
    assert contents == [(h, h.lower().replace(" ", "-")) for h in headings[1:]]


def test_every_command_on_the_page_prints_what_the_page_shows(tmp_path, monkeypatch, capsys):
    """The default index sits under ``$HOME``, which the page writes as ``~``; a line's trailing spaces do not
    count."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    material(tmp_path)
    commands = runs(PAGE.read_text(encoding="utf-8"))
    assert [c.split()[1] for c, _shown in commands] == ["remap", "index", "search", "generate", "bass"]
    for command, shown in commands:
        argv = shlex.split(command)
        rc = main(argv[1:])
        out, err = capsys.readouterr()
        printed = [line.rstrip() for line in out.replace(str(tmp_path), "~").rstrip("\n").split("\n")]
        assert (argv[0], rc, err, printed) == ("groovebin", 0, "", shown), command
