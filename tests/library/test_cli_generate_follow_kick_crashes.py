"""What `generate --follow FILE --follow-kick` lists of the cymbals it leaves out, against the file it wrote."""

import re

import pytest
from follow_cli_fixture import RIDE, bar, meter, riff, runner, tempo, track
from smf_bytes import csv_row, write_csv
from test_drum_picker import bars_file

from groovebin.library.index import build
from groovebin.maps import drum_map
from groovebin.song import merged

CRASH = drum_map("addictive-drums-2").find("cymbal 1")
FOUR = [meter(4, 4), tempo(120, 0)]
#: Two bars that ask for a kick on 0 and 6 of each, the note of the last strum on a sixteenth that asks for none.
ASKS = [(s + k, 2, note, 90) for k in (0, 16) for s, note in ((0, 40), (6, 43), (8, 43))]


@pytest.fixture
def follow(tmp_path, capsys):
    """Run the command on a library of one two-bar beat: ``kicks`` and a snare on 2 and 4 under each bar's crashes."""
    def run(first, second, *options, kicks=(0, 6, 8)):
        bars = [[*bar(kicks, [4, 12], RIDE), *((s * 240, CRASH, 110) for s in on)] for on in (first, second)]
        rows = [csv_row("g/only.mid", "Grooves", "Verse 01", "Rock", "4/4", "120", True, "0.5", "0.7", bars_file(*bars))]
        build(tmp_path / "lib.sqlite", csv_path=write_csv(tmp_path / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
        made = riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR))
        rc, lines, err, song = runner(tmp_path / "lib.sqlite", tmp_path, capsys)(made, "--follow-kick", *options)
        assert (rc, err) == (0, "")
        return lines, merged(song).notes
    return run


def crashes(notes):
    return sorted(round(n.tick / 240) for n in notes if n.pitch == CRASH)


@pytest.mark.parametrize(("first", "second", "left", "said"), [
    ([0], [6], [0, 22], ""),                                    # each on a kick the riff asks for
    ([0, 8], [], [0], "; 1 cymbal(s) left out"),                # the kick on 8 is filled in
    ([0, 8], [2], [0], "; 2 cymbal(s) left out"),
    ([8], [], [], "; 1 cymbal(s) left out"),
    ([0, 8], [2, 10], [0, 8, 18, 26], ""),                      # two a bar: all stay
    ([], [], [], ""),
])
def test_the_kick_line_ends_with_the_cymbals_left_out_of_the_file_where_there_are_any(follow, first, second, left, said):
    lines, notes = follow(first, second)
    line = next(line for line in lines if line.startswith("  kick: "))
    gone = len(first) + len(second) - len(crashes(notes))
    assert crashes(notes) == left and re.search(r"a snare on 2 and 4; 0 stroke\(s\) added, 0 left out(.*)", line)[1] == said
    assert said == (f"; {gone} cymbal(s) left out" if gone else "")
    assert f" {len(notes)} note(s) in " in lines[1]


def test_a_bar_that_loses_a_kick_and_a_crash_lists_the_kick_alone(follow):
    """The beat's kick on 5 of each bar is in beat 2's eighth, so it goes, and bar 1's crash is on it."""
    lines, notes = follow([5], [], kicks=(0, 5, 6))
    assert crashes(notes) == [] and sorted(round(n.tick / 240) for n in notes if n.pitch == 0x24) == [0, 6, 16, 22]
    assert [line.split(", ", 1)[1:] for line in lines if line.startswith("  bar ")] == [["0 added, 1 left out"]] * 2
    assert any(line.endswith("; 0 stroke(s) added, 2 left out; 1 cymbal(s) left out") for line in lines)


def test_a_longer_phrase_counts_every_bars_and_plain_follow_leaves_none_out(follow, tmp_path, capsys):
    lines, notes = follow([0, 8], [], "--bars", 8)
    assert crashes(notes) == [0, 32, 64, 96] and any(line.endswith("; 4 cymbal(s) left out") for line in lines)
    rc, lines, _, song = runner(tmp_path / "lib.sqlite", tmp_path, capsys)(tmp_path / "riff.mid", "--force")
    assert rc == 0 and crashes(merged(song).notes) == [0, 8] and not any("cymbal" in line for line in lines)
