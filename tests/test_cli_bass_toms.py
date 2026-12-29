"""`groovebin bass --follow-toms`: what it writes, what it prints about the file, and what it refuses."""

from __future__ import annotations

import pytest
from arrange_fixture import BAR, NOTE, bar, smf
from bass_cli_fixture import bass_notes, chords_index, run

from groovebin.cli import main
from groovebin.events import Note

AD = "addictive-drums-2"
BEAT = {"kick": "x.......x.......", "snare": "....x.......x...", "closed": "x...x...x...x..."}
HALF = {"kick": "x...............", "closed": "x...x...........", "tom1": "........x.x.....", "tom4": "............x.x."}
WHOLE = {"tom1": "x.x.x.x.........", "tom4": "........x.x.x.x."}
BUSY = {"closed": "x...x...........", "tom1": "........xxxxxxxx"}


@pytest.fixture
def song(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bars = [BEAT, HALF, BEAT, WHOLE, BEAT, {"closed": "x...x..........."}, BEAT, HALF, BEAT]
    close = [Note(5 * BAR + 1820 + t, 60, 10, NOTE["tom1"], 100) for t in (0, 200)]
    (tmp_path / "d.mid").write_bytes(smf([*(n for b, lanes in enumerate(bars) for n in bar(lanes, b * BAR)), *close], bpm=210, end=9 * BAR))
    return tmp_path


KICKS = {b * BAR + t for b, ticks in enumerate([(0, 1920), (0,), (0, 1920), (), (0, 1920), (), (0, 1920), (0,), (0, 1920)]) for t in ticks}


def bass(capsys, *argv, chords="| E5 | E5 | C5 |"):
    return run(capsys, "bass", "--drums", "d.mid", "--drum-map", AD, "--chords", chords, "--seed", 3, "--approach", 0, "-o", "b.mid", "--force", *argv)


def runs_in(path, bars):
    """The notes of the file in ``bars``, whose toms start at beat 3 but in bar 4."""
    return [n for n in bass_notes(path) for b in bars if (b - 1) * BAR + (0 if b == 4 else 1920) <= n.tick < b * BAR]


@pytest.mark.parametrize(("given", "asked", "bars", "left"), [
    ((), 4, (2, 4, 8), True), (("large",), 1, (4,), False), (("LARGE",), 1, (4,), False), (("2",), 2, (4, 8), False), (("3",), 1, (), True), (("9",), 0, (), False)])
def test_the_fills_followed_are_the_ones_the_file_holds_and_the_listing_says_which(song, capsys, given, asked, bars, left):
    """Bar 6 has two tom strokes, 59 ms apart and both on one eighth."""
    bass(capsys)
    plain = bass_notes(song / "b.mid")
    rc, out, err = bass(capsys, "--follow-toms", *given)
    lines, notes = out.splitlines(), bass_notes(song / "b.mid")
    assert (rc, err) == (0, "") and lines[0].startswith(f"bass over 9 bar(s) of d.mid: {len(notes)} note(s), ")
    each = ", ".join(f"bar {b} ({len(runs_in(song / 'b.mid', [b]))} notes)" for b in bars)
    assert lines[1] == f"tom fills: 4 in the drums, {asked} asked for, {len(bars)} followed down E minor" + (f": {each}" if bars else "")
    assert lines[2:-2] == (["  bar 6 left alone: two of its notes would be 59 ms apart, under 75"] if left else [])
    runs = runs_in(song / "b.mid", bars)
    kicks = [n for n in notes if n.tick in KICKS and n not in runs]
    assert f" note(s), {len(kicks)} on a kick, " in lines[0]
    assert (notes == plain) == (not bars)


def test_a_quick_fill_is_followed_on_its_eighths(song, capsys):
    (song / "d.mid").write_bytes(smf([*bar(BEAT), *bar(BUSY, BAR), *bar(BEAT, 2 * BAR)], bpm=210, end=3 * BAR))
    out = bass(capsys, "--follow-toms")[1].splitlines()
    assert out[1] == "tom fills: 1 in the drums, 1 asked for, 1 followed down E minor: bar 2 (4 notes)"
    assert [n.tick - BAR for n in runs_in(song / "b.mid", [2])] == [1920, 2400, 2880, 3360]


def test_without_it_nothing_is_said_of_fills(song, capsys):
    assert "tom fill" not in bass(capsys)[1]


def test_drums_with_no_tom_fill_say_so(song, capsys):
    (song / "d.mid").write_bytes(smf(bar(BEAT), end=BAR))
    assert bass(capsys, "--follow-toms")[1].splitlines()[1] == "tom fills: none in the drums"


def test_a_rest_and_the_key_are_said(song, capsys):
    rc, out, _ = bass(capsys, "--follow-toms", "1", "--key", "E dorian", chords="| E5 | E5 - | C5 | E5 |")
    assert out.splitlines()[1].startswith("tom fills: 4 in the drums, 4 asked for, 2 followed down E dorian: bar 4 (8 notes), bar 8 (")
    assert out.splitlines()[2] == "  bar 2 left alone: a rest in the chart there or on the downbeat after it"
    assert {n.pitch % 12 for n in runs_in(song / "b.mid", [4])} <= {4, 6, 7, 9, 11, 1, 2}


@pytest.mark.parametrize(("high", "first"), [((), 54), (("--high", "C4"), 54), (("--high", "E3"), 52), (("--high", "D3"), 50)])
def test_the_top_of_a_run_is_g3_and_high_where_it_is_given(song, capsys, high, first):
    """Eight steps over the line's E are the F# under G3; the line keeps under D3 where --high is not given."""
    bass(capsys, "--follow-toms", "large", "--low", "D2", *high, chords="| E5 |")
    run_notes = runs_in(song / "b.mid", [4])
    assert [n.pitch for n in run_notes][0] == max(n.pitch for n in bass_notes(song / "b.mid")) == first
    assert all(n.pitch <= 50 for n in bass_notes(song / "b.mid") if n not in run_notes)
    if not high:                                    # G# is in the scale, and one step over the top
        bass(capsys, "--follow-toms", "large", "--low", "D2", chords="| B |")
        assert [n.pitch for n in runs_in(song / "b.mid", [4])][0] == 54


def test_snares_and_chords_from_a_bassline(song, capsys):
    snare = [Note(BAR + 2160, 60, 10, NOTE["snare"], 100)]
    (song / "d.mid").write_bytes(smf([*bar(BEAT), *bar(HALF, BAR), *bar(BEAT, 2 * BAR), *snare], bpm=120, end=3 * BAR))
    bass(capsys, "--follow-toms", "--on", "kick,snare")
    assert [n.tick - BAR for n in runs_in(song / "b.mid", [2])] == [1920, 2160, 2400, 2880, 3360]
    (song / "line.mid").write_bytes(smf([Note(b * BAR, BAR, 1, 40, 90) for b in range(3)], end=3 * BAR))
    rc, out, err = run(capsys, "bass", "--drums", "d.mid", "--drum-map", AD, "--roots-from", "line.mid", "--follow-toms", "-o", "c.mid")
    assert (rc, err) == (0, "") and "1 followed down E minor: bar 2 (4 notes)" in out


def test_the_large_fills_of_an_arranged_song_are_found(tmp_path, capsys, monkeypatch):
    from arrange_fixture import FOUR, LARGE, SMALL, fill, library, strokes
    monkeypatch.chdir(tmp_path)
    library(tmp_path, {"Metal/One/Fill 1.mid": smf(fill(LARGE), end=BAR), "Metal/One/Fill 2.mid": smf(fill(SMALL), end=BAR)})
    (tmp_path / "beat.mid").write_bytes(smf(strokes(FOUR), end=BAR))
    assert main(["arrange", "beat.mid", "--map", AD, "--sections", "verse 8 | chorus 8", "--db", "index.sqlite", "-o", "d.mid"]) == 0
    capsys.readouterr()
    lines = bass(capsys, "--follow-toms", "large")[1].splitlines()
    assert lines[1].startswith("tom fills: 4 in the drums, 2 asked for, 2 followed down E minor: bar 8 (") and ", bar 16 (" in lines[1]


@pytest.mark.parametrize(("argv", "status", "words"), [
    (("--key", "E minor"), 1, "groovebin: --key is the scale --follow-toms runs down: give --follow-toms too"),
    (("--follow-toms", "--key", "H"), 1, "groovebin: 'H' is not a note name"), (("--key", ""), 1, "--key is the scale"),
    (("--follow-toms", "--key", ""), 1, "groovebin: '' is not a key"), (("--follow-toms", "--high", ""), 1, "groovebin: '' is not a note"),
    (("--follow-toms", "0"), 2, "'0' is neither large nor a whole number, 1 or more"),
    (("--follow-toms", "small"), 2, "'small' is neither large nor"), (("--follow-toms", "-1"), 2, "-1"), (("--follow-toms", "1.5"), 2, "'1.5' is neither"),
    (("--follow-toms", "\\t"), 2, "is neither large nor")])
def test_refused(song, capsys, argv, status, words):
    try:
        rc, out, err = bass(capsys, *argv)
    except SystemExit as e:
        rc, (out, err) = e.code, capsys.readouterr()
    assert rc == status and out == "" and words in err and not (song / "b.mid").exists()


def test_a_bass_library_does_not_take_it(song, capsys):
    db = chords_index(song)
    capsys.readouterr()
    rc, _, err = run(capsys, "bass", "--drums", "d.mid", "--drum-map", AD, "--chords", "Am", "--library", db, "--follow-toms", "-o", "b.mid")
    assert rc == 1 and err.endswith("drop --mute, --approach, --on, --root-only, --push and --follow-toms\n") and not (song / "b.mid").exists()
