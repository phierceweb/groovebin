"""What `docs/api.md` says the steps' functions refuse: a flag one of their refusals names is `transform`'s, and
`transform_song` takes the flag combinations the command refuses before calling it."""

import argparse
import ast
import re
from pathlib import Path

import pytest
from doc_sentences import holds, section

from groovebin._parsers import build_parser
from groovebin.cli import main
from groovebin.events import Note
from groovebin.maps import note_map
from groovebin.midi import write
from groovebin.song import Part, Song
from groovebin.transforms import parse_steps, transform_song

PPQ = 480
TRANSFORMS = Path(__file__).resolve().parents[2] / "src" / "groovebin" / "transforms"
SENTENCES = ("Where a refusal of these functions names a flag, it is one of the command's (`give --key`, `--chords:`).",
             "`transform_song` does not check how the command's flags combine, which the command does before calling "
             "it: among the inputs it takes that the command refuses are a key or chords no step reads, left unread, "
             "`bass=False` with no chords, which reads the chords from the notes, and a drum map with `follow` or a "
             "theory preset, which it reads as no map.")
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z-]*")


def flags_named(root: Path) -> set[str]:
    """Every ``--flag`` in a string literal of the modules under ``root``, f-strings' text included."""
    return {flag for path in root.rglob("*.py") for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.Constant) and isinstance(node.value, str) for flag in FLAG.findall(node.value)}


def transform_flags() -> set[str]:
    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)).choices["transform"]
    return {s for a in sub._actions for s in a.option_strings}


def test_the_sentences_are_in_the_api_page():
    page = section("docs/api.md", "## Transforms")
    assert [holds(page, s, SENTENCES[0]) for s in SENTENCES] == [True, True]


def test_every_flag_a_string_in_transforms_names_is_one_transform_takes():
    assert flags_named(TRANSFORMS) and flags_named(TRANSFORMS) <= transform_flags()


def test_the_flag_check_finds_one_transform_does_not_take(tmp_path):
    (tmp_path / "m.py").write_text('def f(n):\n    raise ValueError(f"{n} needs --nope, not --key")\n')
    assert flags_named(tmp_path) - transform_flags() == {"--nope"}


def lone(*notes):
    return Song(PPQ, 1, (Part(PPQ, tuple(notes)),))


LINE = tuple(Note(k * PPQ, PPQ, 1, p, 80) for k, p in enumerate((45, 48, 52, 57)))
TAKEN = {   # each input the sentence names: the steps, transform_song's options, and the command's flags for them
    "a key no step reads": ([("op", "add:pitch=1")], {"key": "A minor"}, ["--key", "A minor"]),
    "chords no step reads": ([("op", "add:pitch=1")], {"chords": "| C |"}, ["--chords", "| C |"]),
    "bass=False with no chords": ([("preset", "follow=| F |")], {"bass": False}, ["--upper"]),
    "a drum map with follow": ([("preset", "follow=| F |")], {"bass_map": "gm"}, ["--map", "gm"]),
    **{f"a drum map with {name}": ([("preset", f"{name}={value}")], {"bass_map": "gm"}, ["--map", "gm"])
       for name, value in (("scale-quantize", "A minor"), ("diatonic", "1"), ("change-key", "C major"))},
}


@pytest.mark.parametrize("case", TAKEN)
def test_transform_song_takes_each_input_the_sentence_names_and_the_command_refuses_it(tmp_path, capsys, case):
    steps, options, flags = TAKEN[case]
    options = options | ({"bass_map": note_map(options["bass_map"])} if "bass_map" in options else {})
    transform_song(lone(*LINE), parse_steps(steps, ppq=PPQ), tracks=[0], **options)
    source = tmp_path / "in.mid"
    source.write_bytes(write(lone(*LINE)))
    argv = [f"--{kind}" if kind == "op" else "--preset" for kind, _text in steps]
    rc = main(["transform", str(source), *(a for (_kind, text), flag in zip(steps, argv, strict=True)
                                             for a in (flag, text)), *flags, "-o", str(tmp_path / "out.mid")])
    assert (rc, capsys.readouterr().out, (tmp_path / "out.mid").exists()) == (1, "", False)


@pytest.mark.parametrize("preset", ["follow=| F |", "scale-quantize=A minor", "diatonic=1", "change-key=C major",
                                    "diatonic=-2"])
def test_a_drum_map_with_follow_or_a_theory_preset_is_read_as_no_map(preset):
    """16 is an EZbass keyswitch, which a bass map would hold; the line is in A minor over Am but for an A sharp."""
    song = lone(*LINE, Note(4 * PPQ, PPQ, 1, 16, 80), Note(5 * PPQ, PPQ, 1, 46, 80))
    runs = {name: transform_song(song, parse_steps([("preset", preset)], ppq=PPQ), tracks=[0], key="A minor",
                                 bass_map=note_map(name) if name else None)
            for name in ("", "gm", "addictive-drums-2")}
    assert runs[""].song != song and runs["gm"] == runs[""] == runs["addictive-drums-2"]


def test_a_key_or_chords_no_step_reads_are_left_unread():
    s = lone(*(Note(k * PPQ, PPQ, 1, p, 80) for k, p in enumerate((45, 48, 52))))
    bare = transform_song(s, parse_steps([("op", "add:pitch=1")], ppq=PPQ), tracks=[0])
    given = transform_song(s, parse_steps([("op", "add:pitch=1")], ppq=PPQ), tracks=[0], key="A minor",
                           chords="| C |")
    assert (given, bare.key_from, bare.chords) == (bare, None, None)


def test_bass_false_with_no_chords_reads_the_chords_from_the_notes():
    s = lone(*(Note(k * PPQ, PPQ, 1, p, 80) for k, p in enumerate((57, 60, 64, 57))))
    got = transform_song(s, parse_steps([("preset", "follow=| F |")], ppq=PPQ), tracks=[0], bass=False)
    assert (got.chart, [str(c.chord) for c in got.chords]) == (None, ["Am"])


def test_a_drum_map_holds_no_pitch():
    """12 is an EZbass keyswitch, which the bass map holds."""
    s = lone(Note(0, PPQ, 10, 12, 80), Note(PPQ, PPQ, 10, 36, 80))
    moved = {name: [n.pitch for n in transform_song(s, parse_steps([("op", "add:pitch=1")], ppq=PPQ), tracks=[0],
                                                    bass_map=note_map(name)).song.tracks[0].notes]
             for name in ("gm", "ezbass")}
    assert moved == {"gm": [13, 37], "ezbass": [12, 37]}
