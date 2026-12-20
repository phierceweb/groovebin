"""`groovebin diff`: the command on files the test writes."""

import json
import struct
import subprocess
import sys

from groovebin import cli
from groovebin.cli import main
from groovebin.events import Event, Note
from groovebin.midi import write
from groovebin.song import Part, Song

KICK = Note(0, 120, 1, 36, 100)
SAME = "a.mid and b.mid hold the same notes and events"


def one(*notes, ppq=480):
    return Song(ppq, 0, (Part(ppq, notes),))


def two(first, second):
    return Song(480, 1, (Part(480, first), Part(480, second)))


def files(tmp_path, a, b, names=("a.mid", "b.mid")):
    paths = []
    for name, song in zip(names, (a, b), strict=True):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(song if isinstance(song, bytes) else write(song))
        paths.append(str(path))
    return paths


def track_file(*messages, ppq=480):
    """A format 0 file of one track holding ``messages`` as (delta, bytes), then its end."""
    body = b"".join(bytes([delta]) + data for delta, data in messages) + b"\x00\xff\x2f\x00"
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, ppq) + b"MTrk" + struct.pack(">I", len(body)) + body


def test_two_files_of_the_same_song_exit_0_with_one_line(tmp_path, capsys):
    assert main(["diff", *files(tmp_path, one(KICK), one(KICK))]) == 0
    assert capsys.readouterr() == (SAME + "\n", "")


def test_two_different_files_exit_1_and_list_the_difference(tmp_path, capsys):
    assert main(["diff", *files(tmp_path, one(KICK), one(Note(0, 120, 1, 36, 90)))]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "a.mid -> b.mid: 1 note(s) changed, 0 only in the first, 0 only in the second, 0 other event(s) differ",
        "track 1: 1 of 1 note(s) changed (1 velocity)",
        "  ~ bar    1.000  ch  1  note  36  vel 100 -> 90"]


def test_the_same_path_twice_is_the_same_and_says_nothing_of_bytes(tmp_path, capsys):
    path = files(tmp_path, one(KICK), one(KICK))[0]
    assert main(["diff", path, path]) == 0
    assert capsys.readouterr().out == "a.mid and a.mid hold the same notes and events\n"


def test_the_same_song_in_other_bytes_exits_0_and_says_the_bytes_differ(tmp_path, capsys):
    plain = track_file((0, b"\x90\x24\x64"), (120, b"\x80\x24\x00"))
    orphan = track_file((0, b"\x90\x24\x64"), (120, b"\x80\x24\x00"), (0, b"\x80\x3c\x00"))
    assert main(["diff", *files(tmp_path, plain, orphan)]) == 0
    assert capsys.readouterr().out == SAME + "; the files' bytes differ\n"


def test_two_files_of_one_name_are_the_first_and_the_second(tmp_path, capsys):
    last = Note(960, 10, 1, 36, 9)
    paths = files(tmp_path, one(KICK, Note(480, 10, 1, 38, 9), last), one(KICK, last), names=("old/out.mid", "new/out.mid"))
    assert main(["diff", *paths]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "out.mid -> out.mid: 0 note(s) changed, 1 only in the first, 0 only in the second, 0 other event(s) differ",
        "track 1: 1 only in the first",
        "  - bar    1.250  ch  1  note  38  vel   9  len     10"]


def test_track_compares_only_that_track_and_the_line_says_so(tmp_path, capsys):
    a, b = files(tmp_path, two((KICK,), (KICK,)), two((Note(0, 120, 1, 36, 1),), (KICK,)))
    assert main(["diff", a, b, "--track", "2"]) == 0
    assert capsys.readouterr().out == SAME + " in track 2\n"
    assert main(["diff", a, b, "--track", "2", "--track", "1"]) == 1
    assert capsys.readouterr().out.splitlines()[1] == "track 1: 1 of 1 note(s) changed (1 velocity)"


def test_a_track_only_one_file_holds_is_a_difference_and_one_neither_holds_is_refused(tmp_path, capsys):
    a, b = files(tmp_path, one(KICK), two((KICK,), (KICK,)))
    assert main(["diff", a, b, "--track", "2"]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "track 2: only in the second, 1 note(s), 0 other event(s)"
    assert main(["diff", a, b, "--track", "3"]) == 2
    assert capsys.readouterr() == ("", "groovebin: track 3 is in neither file: a.mid holds 1 track(s) and b.mid 2\n")


def test_a_missing_file_a_folder_and_a_file_that_is_no_midi_file_exit_2_with_one_line(tmp_path, capsys):
    good = files(tmp_path, one(KICK), one(KICK))[0]
    (tmp_path / "text.mid").write_bytes(b"not a MIDI file")
    for first, second in ((good, str(tmp_path / "gone.mid")), (str(tmp_path), good), (good, str(tmp_path / "text.mid"))):
        assert main(["diff", first, second]) == 2
        out, err = capsys.readouterr()
        assert out == "" and err.startswith("groovebin: ") and err.count("\n") == 1
    assert main(["diff", good, str(tmp_path / "text.mid")]) == 2
    assert capsys.readouterr().err.startswith("groovebin: text.mid: ")


def test_json_holds_the_differences_and_the_exit_is_the_same(tmp_path, capsys):
    paths = files(tmp_path, one(KICK), one(Note(0, 120, 1, 36, 90)))
    assert main(["diff", *paths, "--json"]) == 1
    record = json.loads(capsys.readouterr().out)
    assert record["same"] is False and record["first"] == "a.mid"
    assert record["tracks"][0]["changed"][0]["second"] == {"velocity": 90}
    assert main(["diff", paths[0], paths[0], "--json"]) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["same"] is True and record["bytes_differ"] is False and record["tracks"] == []


def test_map_names_each_notes_stroke(tmp_path, capsys):
    paths = files(tmp_path, one(Note(0, 120, 10, 36, 100)), one(Note(0, 120, 10, 36, 90)))
    assert main(["diff", *paths, "--map", "gm"]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "  ~ bar    1.000  ch 10  note  36  vel 100 -> 90  Bass Drum 1"


def test_a_file_whose_note_offs_found_two_notes_open_says_so_after_the_lines(tmp_path, capsys):
    nested = track_file((0, b"\x90\x24\x64"), (10, b"\x90\x24\x50"), (10, b"\x80\x24\x00"), (10, b"\x80\x24\x00"))
    assert main(["diff", *files(tmp_path, nested, nested)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        SAME, "2 note-off(s) in the input found more than one note of their pitch open: a reader pairs them first in, "
              "first out, so those lengths are one reading of the file"]
    assert main(["diff", *files(tmp_path, nested, nested), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["same"] is True


def test_an_event_difference_reads_by_kind(tmp_path, capsys):
    a = Song(480, 0, (Part(480, (KICK,), (Event(0, b"\xff\x51\x03\x07\xa1\x20"),)),))
    assert main(["diff", *files(tmp_path, a, one(KICK))]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "  - bar    1.000  tempo 120 bpm"


def test_a_pipe_closed_on_its_output_never_reads_as_the_same(tmp_path):
    """Two files of 3,000 notes that differ in every velocity: more output than a pipe holds. `notes` keeps exit 0."""
    paths = [tmp_path / name for name in ("a.mid", "b.mid")]
    for path, velocity in zip(paths, (100, 101), strict=True):
        notes = tuple(Note(i * 120, 60, 1, 36 + i % 12, velocity) for i in range(3000))
        path.write_bytes(write(Song(480, 1, (Part(480, notes, (), 3000 * 120 + 480),))))
    for argv, status in ((["diff", *map(str, paths)], 2), (["notes", str(paths[0])], 0)):
        run = subprocess.Popen([sys.executable, "-m", "groovebin.cli", *argv], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert run.stdout.read(10)
        run.stdout.close()
        assert (run.wait(), run.stderr.read()) == (status, b""), argv
        run.stderr.close()


def test_every_other_commands_errors_still_exit_1(tmp_path, capsys):
    assert cli._TROUBLE == {"diff": 2}
    path = files(tmp_path, one(KICK), one(KICK))[0]
    assert main(["notes", str(tmp_path / "gone.mid")]) == 1
    assert main(["remap", path, "--from", "gm", "--to", "addictive-drums-2", "-o", path]) == 1
    capsys.readouterr()
