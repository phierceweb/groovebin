"""`groovebin bass`: a bassline written over a drum file's kicks and a chord chart."""

import argparse

import pytest
from bass_cli_fixture import BAR, METER, TEMPO, bass_notes, drums, run

from groovebin._parsers import build_parser
from groovebin.cli import main
from groovebin.events import Event, Note
from groovebin.harmony import note_number
from groovebin.midi import read, write
from groovebin.song import Part, Song


def test_a_line_over_the_kicks_in_the_drums_tempo_and_meter(tmp_path, capsys):
    out = tmp_path / "bass.mid"
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm",
                        "--chords", "| Am | F |", "--seed", 4, "--approach", 0, "-o", out)
    assert (rc, err) == (0, "")
    assert text.splitlines()[0] == "bass over 2 bar(s) of d.mid: 4 note(s), 4 on a kick, 1 chord change(s), 0 approach note(s)"
    assert text.splitlines()[-2:] == ["seed 4", f"out : {out}"]
    notes = bass_notes(out)
    assert [n.tick for n in notes] == [0, 1920, BAR, BAR + 1920]
    assert (notes[0].pitch % 12, notes[2].pitch % 12) == (9, 5)
    song = read(out.read_bytes())
    metas = {e.data[:2] for t in song.tracks for e in t.events}
    assert {b"\xff\x51", b"\xff\x58"} <= metas


def test_the_same_seed_writes_the_same_file(tmp_path, capsys):
    d = drums(tmp_path / "d.mid")
    base = ("bass", "--drums", d, "--drum-map", "gm", "--chords", "| Am F | G C |", "--seed", 7)
    run(capsys, *base, "-o", tmp_path / "a.mid")
    run(capsys, *base, "-o", tmp_path / "b.mid")
    assert (tmp_path / "a.mid").read_bytes() == (tmp_path / "b.mid").read_bytes()


def test_roots_from_another_bassline(tmp_path, capsys):
    line = tmp_path / "line.mid"
    notes = (Note(0, BAR, 1, 40, 90), Note(BAR, BAR, 1, 45, 90))
    line.write_bytes(write(Song(480, 0, (Part(480, tuple(Note(n.tick // 2, n.length // 2, 1, n.pitch, 90) for n in notes),
                                             (METER,)),))))
    rc, text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm",
                         "--roots-from", line, "--approach", 0, "--seed", 1, "-o", tmp_path / "out.mid")
    assert rc == 0 and "chords from line.mid: | E5 | A5 |" in text.splitlines()
    assert [n.pitch % 12 for n in bass_notes(tmp_path / "out.mid") if n.tick in (0, BAR)] == [4, 9]


@pytest.mark.parametrize("tracks", [1, 2])
def test_roots_from_notes_too_short_for_the_drums_ppq_read_the_same_doubled_on_a_second_track(tmp_path, capsys, tracks):
    """Bar 2's eighths are 30 ticks at 1920 PPQ and round to no length at the drums' 24 ticks a quarter note."""
    eighths = tuple(Note(4 * 1920 + 960 * k, 30, 1, 33, 90) for k in range(8))
    parts = [Part(1920, (Note(0, 4 * 1920, 1, 28, 90), *eighths), (METER,))] + [Part(1920, eighths)] * (tracks - 1)
    line = tmp_path / "line.mid"
    line.write_bytes(write(Song(1920, 1, parts)))
    rc, text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=24), "--drum-map", "gm",
                         "--roots-from", line, "--approach", 0, "--seed", 1, "-o", tmp_path / "out.mid")
    assert rc == 0 and "chords from line.mid: | E5 | A5 |" in text.splitlines()


def test_the_register_and_mutes_with_the_ezbass_map(tmp_path, capsys):
    out = tmp_path / "bass.mid"
    rc, text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         "--map", "ezbass", "--mute", "--low", "A2", "--high", "A3", "--seed", 2, "-o", out)
    notes = bass_notes(out)
    played = [n for n in notes if n.pitch != 27]
    assert rc == 0 and played and all(45 <= n.pitch <= 57 for n in played)
    assert sorted(n.tick for n in notes if n.pitch == 27) == [960, 2880, BAR + 960, BAR + 2880]
    assert "4 snare mute(s)" in text.splitlines()[0]


CHART = "| Em | G | A | C |"


@pytest.mark.parametrize("extra", [(), ("--mute",), ("--follow-toms",)], ids=["the rules", "with mutes", "with runs"])
def test_with_no_register_given_the_ezbass_map_writes_the_same_line_an_octave_up(tmp_path, capsys, extra):
    """Bar 2 holds a tom fill from beat 3 and an open snare."""
    toms = tuple(Note(BAR + t, 120, 10, 48, 100) for t in (1920, 2400, 2880, 3360))
    hats = tuple(Note(b * BAR, 120, 10, 42, 80) for b in range(4))
    beat = tuple(Note(b * BAR + t, 120, 10, p, 100) for b in range(4) for t, p in ((0, 36), (960, 38), (1920, 36)))
    (tmp_path / "d.mid").write_bytes(write(Song(960, 0, (Part(960, (*beat, *hats, *toms), (TEMPO, METER)),))))
    lines = {}
    for name, flags in (("plain", ()), ("ezbass", ("--map", "ezbass")), ("typed", ("--map", "ezbass", "--low", "E2", "--high",
                        "G4" if extra == ("--follow-toms",) else "D4"))):
        if name == "plain" and extra == ("--mute",):
            continue
        rc, _text, err = run(capsys, "bass", "--drums", tmp_path / "d.mid", "--drum-map", "gm", "--chords", CHART, *flags, *extra,
                             "--seed", 3, "-o", tmp_path / f"{name}.mid")
        assert (rc, err) == (0, "")
        lines[name] = [(n.tick, n.length, n.pitch, n.velocity) for n in bass_notes(tmp_path / f"{name}.mid") if n.pitch != 27]
    if "plain" in lines:
        assert lines["ezbass"] == [(t, length, p + 12, v) for t, length, p, v in lines["plain"]]
    if extra != ("--follow-toms",):
        assert lines["ezbass"] == lines["typed"]
    assert min(p for *_, p, _v in lines["ezbass"]) >= 40


@pytest.mark.parametrize(("ends", "register"), [(("--low", "A2"), (45, 62)), (("--high", "E3"), (40, 52)), ((), (40, 62))],
                         ids=["the low end alone", "the high end alone", "neither"])
@pytest.mark.parametrize("path", ["by rules", "from the library", "from the library, no --map"])
def test_one_end_given_alone_keeps_the_other_ends_default(tmp_path, capsys, bass_library, path, ends, register):
    capsys.readouterr()
    base = ("bass", "--drums", drums(tmp_path / "d.mid", bars=8), "--drum-map", "gm", "--chords", CHART, "--seed", 5,
            *(() if path == "from the library, no --map" else ("--map", "ezbass")),
            *(() if path == "by rules" else ("--library", bass_library)))
    assert run(capsys, *base, *ends, "-o", tmp_path / "a.mid")[0] == 0
    assert run(capsys, *base, "--low", register[0], "--high", register[1], "-o", tmp_path / "b.mid")[0] == 0
    assert bass_notes(tmp_path / "a.mid") == bass_notes(tmp_path / "b.mid")


@pytest.mark.parametrize(("text", "number"), [("E1", 28), ("C4", 60), ("Bb0", 22), ("c#2", 37), ("40", 40)])
def test_note_numbers(text, number):
    assert note_number(text) == number


def test_the_note_count_leaves_the_mutes_out(tmp_path, capsys):
    rc, text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         "--map", "ezbass", "--mute", "--approach", 0, "--seed", 2, "-o", tmp_path / "m.mid")
    assert text.splitlines()[0].startswith("bass over 2 bar(s) of d.mid: 4 note(s), 4 on a kick")


@pytest.fixture
def bass_library(tmp_path):
    lib = tmp_path / "lib"
    lib.mkdir()
    notes = (Note(0, 900, 1, 45, 100), Note(1920, 900, 1, 40, 90), Note(1000, 5, 1, 16, 100))
    (lib / "beats.mid").write_bytes(write(Song(960, 0, (Part(960, notes, (METER, Event(0, b"\xb0\x43\x5a"))),))))
    (lib / "beats.midchordinfo").write_text("ChordList {\nChord {\nNote 9 9 1\nTime 0 4\nChordParts 6\n}\n}\n")
    db = tmp_path / "bass.sqlite"
    run_quiet = main(["index", str(lib), "--map", "ezbass", "--db", str(db)])
    assert run_quiet == 0
    return db


def test_a_line_from_the_library_re_voiced_onto_the_chart(tmp_path, capsys, bass_library):
    capsys.readouterr()
    out = tmp_path / "lib.mid"
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "| Am | F |",
                        "--library", bass_library, "--seed", 1, "-o", out)
    assert (rc, err) == (0, "")
    lines = text.splitlines()
    assert lines[0] == "bass over 2 bar(s) of d.mid from the library: 4 note(s), 2 keyswitch(es)"
    assert lines[1].startswith("  bar 1  ") and "0 onset step(s) from the kicks" in lines[1]
    played = [(n.tick, n.pitch) for n in bass_notes(out) if n.pitch >= 33]
    assert played == [(0, 45), (1920, 40), (BAR, 41), (BAR + 1920, 48)]
    (track,) = [t for t in read(out.read_bytes()).tracks if t.notes]
    assert [e.tick for e in track.events if e.kind == "control"] == [0, BAR]


def test_the_library_brings_its_own_approaches_and_articulations(tmp_path, capsys, bass_library):
    capsys.readouterr()
    for extra in (("--mute", "--map", "ezbass"), ("--approach", "50")):
        rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                             "--library", bass_library, *extra, "-o", tmp_path / "y.mid")
        assert rc == 1 and "--library" in err


def test_it_never_writes_over_the_library(tmp_path, capsys, bass_library):
    capsys.readouterr()
    before = bass_library.read_bytes()
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         "--library", bass_library, "-o", bass_library, "--force")
    assert rc == 1 and "would overwrite the input" in err and bass_library.read_bytes() == before


def test_a_line_from_the_library_takes_a_drum_file_under_8_ticks_a_quarter_note(tmp_path, capsys, bass_library):
    capsys.readouterr()
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=4), "--drum-map", "gm", "--chords",
                         "| Am | F |", "--library", bass_library, "--seed", 1, "-o", tmp_path / "x.mid")
    assert (rc, err) == (0, "") and bass_notes(tmp_path / "x.mid")


def test_a_library_register_starts_above_its_keyswitches(tmp_path, capsys, bass_library):
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         "--library", bass_library, "--low", "A-1", "--high", "A0", "-o", tmp_path / "x.mid")
    assert rc == 1 and "ezbass's keyswitches" in err and not (tmp_path / "x.mid").exists()


def test_notes_on_kicks_and_snares_at_the_roots(tmp_path, capsys):
    out = tmp_path / "bass.mid"
    rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "| Am | F |",
                        "--seed", 4, "--approach", 0, "--on", "kick,snare", "--root-only", "-o", out)
    assert (rc, err) == (0, "")
    assert text.splitlines()[0] == ("bass over 2 bar(s) of d.mid: 8 note(s), 4 on a kick, 4 on a snare, "
                                    "1 chord change(s), 0 approach note(s)")
    notes = bass_notes(out)
    assert [n.tick for n in notes] == [b * BAR + t for b in (0, 1) for t in (0, 960, 1920, 2880)]
    assert [n.pitch % 12 for n in notes] == [9] * 4 + [5] * 4


def test_a_push_is_counted_and_moves_the_last_eighth(tmp_path, capsys):
    out, flags = tmp_path / "bass.mid", ("--drum-map", "gm", "--chords", "| Am | F |", "--seed", 4, "--approach", 0,
                                         "--root-only", "--push", "--force")
    _rc, text, _err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), *flags, "-o", out)
    assert text.splitlines()[0].endswith("0 approach note(s), 0 push(es)")
    kick = tuple(Note(t, 120, 10, 36, 100) for t in (0, 1920, BAR - 480, BAR, BAR + 1920))
    (tmp_path / "p.mid").write_bytes(write(Song(960, 0, (Part(960, kick, (TEMPO, METER)),))))
    _rc, text, _err = run(capsys, "bass", "--drums", tmp_path / "p.mid", *flags, "-o", out)
    assert text.splitlines()[0].endswith("0 approach note(s), 1 push(es)")
    assert [(n.tick, n.pitch % 12) for n in bass_notes(out)][2:4] == [(BAR - 480, 5), (BAR, 5)]


@pytest.mark.parametrize("flag", [("--on", "kick,snare"), ("--root-only",), ("--push",)])
def test_the_library_takes_none_of_the_rule_options(tmp_path, capsys, bass_library, flag):
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "Am",
                         "--library", bass_library, *flag, "-o", tmp_path / "x.mid")
    assert rc == 1 and "--library picks real bars" in err and flag[0] in err


def test_a_rest_in_the_chart_keeps_the_bass_out(tmp_path, capsys):
    out = tmp_path / "bass.mid"
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "| Am - | F - |",
                         "--seed", 4, "--approach", 0, "--on", "kick,snare", "--root-only", "-o", out)
    assert (rc, err) == (0, "")
    assert [(n.tick, n.pitch % 12) for n in bass_notes(out)] == [(0, 9), (960, 9), (BAR, 5), (BAR + 960, 5)]
    assert all(n.tick + n.length <= (n.tick // BAR) * BAR + 1920 for n in bass_notes(out))


def test_a_rest_is_for_the_rules_alone(tmp_path, capsys, bass_library):
    rc, _text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", "--chords", "| Am - |",
                         "--library", bass_library, "-o", tmp_path / "x.mid")
    assert rc == 1 and "holds a rest" in err
    rc, _text, err = run(capsys, "analyze", drums(tmp_path / "d.mid"), "--chords", "| Am N.C. |")
    assert rc == 1 and "holds a rest" in err


def test_a_push_or_a_rest_writes_no_approach_notes_unasked(tmp_path, capsys):
    for seed in range(8):
        for extra in (("--chords", "| Am | F |", "--push"), ("--chords", "| Am - | F - |"), ("--chords", "| Am | F - |"),
                      ("--chords", "| Am | F |", "--root-only")):
            rc, text, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid"), "--drum-map", "gm", *extra,
                                "--seed", seed, "--force", "-o", tmp_path / "a.mid")
            assert (rc, err) == (0, "") and " 0 approach note(s)" in text.splitlines()[0]


def test_the_mute_help_says_which_snares_get_a_keyswitch():
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    (mute,) = [a for a in sub.choices["bass"]._actions if "--mute" in a.option_strings]
    assert mute.help == "the map's loud-mute keyswitch on each snare inside the chords with no note of the line, " \
                        "keyswitches aside, starting within a 32nd note of it"


@pytest.mark.parametrize(("ppq", "warned"), [(9, True), (8, False)])
def test_a_time_signature_the_drum_files_ticks_cannot_hold_is_counted(tmp_path, capsys, ppq, warned):
    """3/16 is 6.75 ticks a bar at 9 ticks a quarter note, and 6 at 8."""
    three_sixteen = Event(0, bytes([0xFF, 0x58, 4, 3, 4, 24, 8]))
    rc, out, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", ppq=ppq, meter=three_sixteen),
                       "--drum-map", "gm", "--chords", "Am", "--seed", 1, "-o", tmp_path / "x.mid")
    assert (rc, "1 time signature(s) were skipped" in out) == (0, warned), out + err


@pytest.mark.parametrize("given", ["--chords", "--roots-from", "--library"])
@pytest.mark.parametrize("skipped", [True, False])
def test_on_each_path_the_drum_files_skipped_time_signatures_are_counted_and_a_roots_files_are_not(
        tmp_path, capsys, bass_library, given, skipped):
    """The drum file skips one time signature or none; the roots file two, a count the drum file's cannot be."""
    capsys.readouterr()
    zero_numerator = Event(0, b"\xff\x58\x04\x00\x02\x18\x08")
    line = tmp_path / "line.mid"
    line.write_bytes(write(Song(960, 0, (Part(960, (Note(0, 960, 1, 45, 90), Note(1920, 960, 1, 41, 90)),
                                              (METER, zero_numerator, zero_numerator)),))))
    source = {"--chords": ("--chords", "| Am | F |"), "--roots-from": ("--roots-from", line),
              "--library": ("--chords", "| Am | F |", "--library", bass_library)}[given]
    rc, out, err = run(capsys, "bass", "--drums", drums(tmp_path / "d.mid", meter=zero_numerator if skipped else METER),
                       "--drum-map", "gm", *source, "--seed", 1, "-o", tmp_path / "x.mid")
    said = [text.split(" — ")[0] for text in out.splitlines() if "were skipped" in text]
    assert (rc, err, said) == (0, "", ["1 time signature(s) were skipped"] * skipped)


def test_an_approach_rate_of_100_leads_into_a_change_with_room_for_one_at_every_seed(tmp_path, capsys):
    """C to D keeps every approach inside the register, and the drums' last stroke before the change is a quarter
    note ahead of it; a rate read 1% under 100 misses at some of these seeds."""
    d = drums(tmp_path / "d.mid")
    missed = []
    for seed in range(400):
        rc, text, err = run(capsys, "bass", "--drums", d, "--drum-map", "gm", "--chords", "| C | D |", "--seed", seed,
                            "--approach", 100, "-o", tmp_path / "bass.mid", "--force")
        assert (rc, err) == (0, "")
        if not text.splitlines()[0].endswith(", 1 chord change(s), 1 approach note(s)"):
            missed.append(seed)
    assert missed == []
