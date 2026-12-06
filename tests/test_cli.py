import pytest

from groovebin import __version__
from groovebin.cli import main
from groovebin.events import Note
from groovebin.midi import write
from groovebin.song import Part, Song


def test_version_names_the_package(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == f"groovebin {__version__}"


def test_no_command_prints_help(capsys):
    assert main([]) == 0
    assert "usage: groovebin" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["notes", "in.mid", "--track", "٣"], ["notes", "in.mid", "--track", "1_0"],
                                  ["feel", "in.mid", "--from", "r.mid", "-o", "o.mid", "--timing", "٥٠"]])
def test_a_number_flag_takes_ascii_digits_only(capsys, argv):
    with pytest.raises(SystemExit) as e:
        main(argv)
    assert e.value.code == 2
    assert "in ASCII digits" in capsys.readouterr().err


def drum_file(tmp_path):
    path = tmp_path / "drums.mid"
    path.write_bytes(write(Song(480, 1, (Part(480, [Note(0, 60, 10, 36, 100), Note(960, 60, 10, 36, 100)]),))))
    return str(path)


READS = {
    "notes": lambda gone, drums: ["notes", gone],
    "remap": lambda gone, drums: ["remap", gone, "--from", "gm", "--to", "addictive-drums-2", "-o", gone + ".out"],
    "feel": lambda gone, drums: ["feel", gone, "--from", drums, "-o", gone + ".out"],
    "feel --from": lambda gone, drums: ["feel", drums, "--from", gone, "-o", gone + ".out"],
    "transform": lambda gone, drums: ["transform", gone, "--op", "add:velocity=5", "-o", gone + ".out"],
    "tempo": lambda gone, drums: ["tempo", gone],
    "key": lambda gone, drums: ["key", gone],
    "roots": lambda gone, drums: ["roots", gone],
    "analyze": lambda gone, drums: ["analyze", gone],
    "bass --drums": lambda gone, drums: ["bass", "--drums", gone, "--drum-map", "gm", "--chords", "| Am |", "-o",
                                         gone + ".out"],
    "bass --roots-from": lambda gone, drums: ["bass", "--drums", drums, "--drum-map", "gm", "--roots-from", gone,
                                              "-o", gone + ".out"],
}


@pytest.mark.parametrize("command", READS)
@pytest.mark.parametrize("kind", ["missing", "a folder", "under a file"])
def test_a_file_a_command_reads_that_is_not_there_is_named_in_the_house_words(tmp_path, capsys, command, kind):
    gone = str(tmp_path / "plain" / "gone.mid" if kind == "under a file" else tmp_path / "gone.mid")
    if kind == "a folder":
        (tmp_path / "gone.mid").mkdir()
    if kind == "under a file":
        (tmp_path / "plain").write_bytes(b"")
    assert main(READS[command](gone, drum_file(tmp_path))) == 1
    assert capsys.readouterr().err == f"groovebin: no file at {gone}\n"


@pytest.mark.parametrize("command", [c for c in READS if c not in ("transform", "feel --from")])
def test_an_empty_path_is_named_as_two_quotes(tmp_path, capsys, monkeypatch, command):
    """`transform` reads an empty IN.mid as none given, and `feel --from` an empty text as a pattern id."""
    monkeypatch.chdir(tmp_path)
    assert main(READS[command]("", drum_file(tmp_path))) == 1
    assert capsys.readouterr().err == "groovebin: no file at ''\n"
