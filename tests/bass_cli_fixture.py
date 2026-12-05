"""Helpers for the `groovebin bass` command tests: a drum file at any PPQ, a run that captures its output."""

from groovebin.cli import main
from groovebin.events import Event, Note
from groovebin.midi import read, write
from groovebin.song import Part, Song

BAR = 3840
TEMPO = Event(0, b"\xff\x51\x03" + (600000).to_bytes(3, "big"))
METER = Event(0, bytes([0xFF, 0x58, 4, 4, 2, 24, 8]))


def run(capsys, *argv):
    rc = main([str(a) for a in argv])
    out, err = capsys.readouterr()
    return rc, out, err


def drums(path, bars=2, ppq=960, meter=METER):
    scale = ppq / 960
    notes = tuple(Note(round((b * BAR + t) * scale), round(120 * scale), 10, p, 100)
                  for b in range(bars) for t, p in ((0, 36), (1920, 36), (960, 38), (2880, 38)))
    path.write_bytes(write(Song(ppq, 0, (Part(ppq, notes, (TEMPO, meter)),))))
    return path


def bass_notes(path):
    (track,) = [t for t in read(path.read_bytes()).tracks if t.notes]
    return track.notes
