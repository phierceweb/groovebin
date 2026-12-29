"""EZbass's own grooves hold its keyswitches 21 to 32 while notes play. Every command that reads a line with `--map ezbass`
reads it as if they were not there."""

import pytest
from bass_cli_fixture import BAR, METER, TEMPO, bass_notes, drums, run

from groovebin.events import Note
from groovebin.midi import write
from groovebin.song import Part, Song

LINE = tuple(Note(b * BAR + t, 900, 1, p + up, 90) for b, p in enumerate((40, 45, 41, 43)) for t, up in ((0, 0), (1920, 7)))
HELD = tuple(Note(b * BAR + 10, BAR - 20 if k % 12 in (1, 3, 6, 8, 10) else 100, 1, k, 100) for b in range(4) for k in range(21, 33))
CHART = "| E5 | A5 | F5 | G5 |"


@pytest.fixture
def lines(tmp_path):
    """The line alone, and with each keyswitch from 21 to 32 in every bar, those a sharp's number held through it."""
    files = {"alone": LINE, "held": (*LINE, *HELD)}
    for name, notes in files.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "line.mid").write_bytes(write(Song(960, 0, (Part(960, notes, (TEMPO, METER)),))))
    return [tmp_path / name / "line.mid" for name in files]


@pytest.mark.parametrize("command", [
    lambda line, d: ("roots", line, "--map", "ezbass"),
    lambda line, d: ("key", line, "--map", "ezbass"),
    lambda line, d: ("bass", "--drums", d, "--drum-map", "gm", "--roots-from", line, "--map", "ezbass", "--seed", 1, "--force",
                     "-o", line.parent / "out.mid"),
], ids=["roots", "key", "bass --roots-from"])
def test_a_command_that_reads_a_line_prints_the_same_with_the_keyswitches_held(tmp_path, capsys, lines, command):
    d = drums(tmp_path / "d.mid", bars=4)
    alone, held = [run(capsys, *command(line, d)) for line in lines]
    assert alone[0] == 0 and (held[0], held[1].replace("/held/", "/alone/").replace(", 48 keyswitch(es) left out", ""), held[2]) == alone
    without_map = run(capsys, *[a for a in command(lines[1], d) if a not in ("--map", "ezbass")])
    assert without_map[1] != held[1]


def test_analyze_counts_the_held_keyswitches_apart_from_the_notes(capsys, lines):
    alone, held = [run(capsys, "analyze", line, "--map", "ezbass", "--chords", CHART)[1].splitlines() for line in lines]
    assert held[:-1] == alone and held[-1].startswith("keyswitches  ") and held[-1].count(" x4") == 12


def test_a_groove_from_a_library_keeps_its_held_keys_where_they_are_and_moves_its_notes(tmp_path, capsys, lines):
    chords = "ChordList {\nChord {\nNote 4 4 1\nTime 0 16\nChordParts 6\n}\n}\n"
    written = []
    for line in lines:
        line.with_suffix(".midchordinfo").write_text(chords)
        db = tmp_path / f"{line.parent.name}.sqlite"
        assert run(capsys, "index", line.parent, "--map", "ezbass", "--db", db)[0] == 0
        rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", bars=4), "--drum-map", "gm", "--chords", "| G5 |",
                             "--library", db, "--seed", 1, "-o", line.parent / "out.mid")
        assert (rc, err) == (0, "")
        written.append([(n.tick, n.length, n.pitch) for n in bass_notes(line.parent / "out.mid")])
    alone, held = written
    assert alone and [n for n in held if n[2] > 32] == alone
    assert sorted(n for n in held if n[2] <= 32) == sorted((n.tick, n.length, n.pitch) for n in HELD)
