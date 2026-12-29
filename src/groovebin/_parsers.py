"""argparse construction for the `groovebin` command line."""

from __future__ import annotations

import argparse

from . import __version__
from ._arguments import Step, whole
from ._parsers_arrange import add_arrange
from ._parsers_library import add_library
from .maps import ALL_NAMES, NAMES


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="groovebin",
                                 description="MIDI files, note maps and a pattern library, with no DAW or plug-in involved.")
    ap.add_argument("--version", action="version", version=f"groovebin {__version__}")
    sub = ap.add_subparsers(dest="command")

    remap = sub.add_parser("remap", help="translate a MIDI file's notes from one note map to another")
    remap.add_argument("input", help="the .mid file to read")
    remap.add_argument("--from", dest="src", required=True, choices=NAMES, help="the drum map the notes follow now")
    remap.add_argument("--to", dest="dst", required=True, choices=NAMES, help="the drum map to translate them to")
    remap.add_argument("-o", "--out", required=True, help="the .mid file to write")
    remap.add_argument("--channel", type=whole, action="append",
                       help="remap only notes on this channel, 1-16 (repeatable)")
    remap.add_argument("--track", type=whole, action="append", help="remap only this track, from 1 (repeatable)")
    remap.add_argument("--unmapped", choices=("keep", "drop"), default="keep",
                       help="a note with no counterpart keeps its pitch (default) or is dropped")
    remap.add_argument("--force", action="store_true", help="overwrite an existing --out file")

    notes = sub.add_parser("notes", help="list a MIDI file's tracks and notes")
    notes.add_argument("input", help="the .mid file to read")
    notes.add_argument("--map", choices=ALL_NAMES, help="name each note's stroke, or keyswitch, from this map")
    notes.add_argument("--track", type=whole, action="append", help="list only this track, from 1 (repeatable)")

    diff = sub.add_parser("diff", help="say exactly where two MIDI files differ",
                          description="Exits 0 when it finds no difference, 1 when it finds one, and 2 when it could "
                                      "not compare them.")
    diff.add_argument("first", help="the first .mid file")
    diff.add_argument("second", help="the second .mid file")
    diff.add_argument("--map", choices=ALL_NAMES, help="name each note's stroke, or keyswitch, from this map")
    diff.add_argument("--track", type=whole, action="append", help="compare only this track, from 1 (repeatable)")
    diff.add_argument("--json", action="store_true", help="the differences as JSON")

    _transform(sub)
    _timing(sub)
    add_library(sub)
    add_arrange(sub)
    return ap


def _transform(sub) -> None:
    tr = sub.add_parser("transform", help="select notes by their fields and change them, as Logic's Transform window does",
                        description="Each --op changes one field of every selected note; a --preset is a named set of "
                                    "operations. Consecutive --op flags apply in one pass, reading each note as it was "
                                    "(with a bass map, their pitch operations first, in a pass of their own); each "
                                    "--preset is its own pass. Notes outside the selection and every other event "
                                    "are written back unchanged.")
    tr.add_argument("input", nargs="?", help="the .mid file to read")
    tr.add_argument("-o", "--out", help="the .mid file to write")
    tr.add_argument("--track", type=whole, action="append", help="transform only this track, from 1 (repeatable)")
    tr.add_argument("--select", metavar="COND[,COND…]",
                    help="which notes: FIELD=VALUE, FIELD=LO-HI, or FIELD<, <=, >, >=, != VALUE, over position (bars, "
                         "where a whole number is the whole bar, or a time: 1:05.5 or 65.5s), pitch, velocity, length "
                         "(ticks, 240t, 1/16, 1/8t or 1/8.) and channel; default every note")
    tr.add_argument("--op", dest="steps", action=Step, metavar="OP:FIELD[=VALUE]",
                    help="set, add, mul, min, max, random, flip, quantize, crescendo (LO..HI), exp, reverse (no value) "
                         "on position, pitch, velocity, length or channel; exp is velocity only, and crescendo "
                         "and reverse do not take channel (repeatable)")
    tr.add_argument("--preset", dest="steps", action=Step, metavar="NAME[=VALUE]", help="a preset by name (repeatable); --presets lists them")
    tr.add_argument("--presets", action="store_true", help="list the presets and exit")
    tr.add_argument("--seed", default="0", metavar="N|random", help="the seed for random and humanize (default 0, so a run repeats)")
    tr.add_argument("--key", metavar="KEY",
                    help='the key the notes are in, e.g. "A minor" or "F# dorian", for scale-quantize, diatonic and the '
                         "key change-key moves from (default: the file's key signatures, else one estimated)")
    tr.add_argument("--chords", metavar="CHART",
                    help='the chords the notes were played over, for follow, e.g. "| C | G |" (default: read from the '
                         "notes, as groovebin roots reads a bassline)")
    tr.add_argument("--upper", action="store_true",
                    help="for follow: the notes are not the bass, so a slash chord reads as its chord and its bass note "
                         "is left to the bass part")
    tr.add_argument("--map", choices=ALL_NAMES,
                    help="the note map the notes follow: a bass map's keyswitches never change pitch; a drum map "
                         "refuses the theory presets and follow")
    tr.add_argument("--force", action="store_true", help="overwrite an existing --out file")


def _timing(sub) -> None:
    te = sub.add_parser("tempo", help="a file's tempo points and ramps, or a copy with tempo changes written in")
    te.add_argument("input", help="the .mid file to read")
    te.add_argument("--set", dest="edits", action=Step, metavar="BPM@BAR",
                    help="this tempo from this bar line until the next tempo point (repeatable)")
    te.add_argument("--ramp", dest="edits", action=Step, metavar="BAR-BAR:BPM-BPM[/STEP]",
                    help="a ramp from the first bar line to the second, a point each STEP: a note value or ticks "
                         "(default 1/16) (repeatable)")
    te.add_argument("-o", "--out", help="the .mid file to write; needed with --set or --ramp")
    te.add_argument("--force", action="store_true", help="overwrite an existing --out file")

    ke = sub.add_parser("key", help="a file's key signatures and the scale its notes hold, or a copy with signatures set")
    ke.add_argument("input", help="the .mid file to read")
    ke.add_argument("--set", dest="keys", action="append", metavar="KEY@BAR",
                    help='a major or minor key from that bar line, e.g. "A minor@1" or "Bb@9" (repeatable)')
    ke.add_argument("--map", choices=ALL_NAMES, help="the bass map the notes follow; its keyswitches stay out of the scale")
    ke.add_argument("--track", type=whole, action="append", metavar="N", help="find the scale in this track only (repeatable)")
    ke.add_argument("-o", "--out", help="the .mid file to write; needed with --set")
    ke.add_argument("--force", action="store_true", help="overwrite an existing --out file")
