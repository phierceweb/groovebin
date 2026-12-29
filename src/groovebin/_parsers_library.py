"""argparse construction for the pattern library's and the bass commands."""

from __future__ import annotations

from pathlib import Path

from ._arguments import add_db, decimal, large_or_every, whole
from .library.groove import SUBDIVISIONS
from .maps import ALL_NAMES, NAMES


def add_library(sub) -> None:
    ix = sub.add_parser("index", help="build the pattern library index from a folder of .mid files or a MidiDb.csv")
    ix.add_argument("folder", nargs="?", type=Path, help="a folder of .mid files, labelled from their paths")
    ix.add_argument("--csv", type=Path, help="a MidiDb.csv instead of a folder: its columns label each pattern")
    ix.add_argument("--map", choices=ALL_NAMES, help="the note map the patterns follow; a drum map records their feel")
    add_db(ix)

    se = sub.add_parser("search", help="patterns matching every filter given")
    se.add_argument("--category", help="whole value, any case")
    se.add_argument("--role", help="intro, verse, pre-chorus, chorus, bridge or outro")
    se.add_argument("--meter", metavar="N/D", help="e.g. 4/4")
    se.add_argument("--tempo", metavar="RANGE",
                    help="100-130, <90, >=140 or 98, each bound to the digits written (98 is 97.5 up to 98.5)")
    kind = se.add_mutually_exclusive_group()
    kind.add_argument("--fill", action="store_true", help="fills only")
    kind.add_argument("--beat", action="store_true", help="beats only")
    se.add_argument("--swing", metavar="RANGE", help="the source's own swing label, 0-1, as --tempo")
    se.add_argument("--intensity", metavar="RANGE", help="0-1, as --tempo")
    se.add_argument("--group", metavar="TEXT", help="a substring of the group")
    se.add_argument("--variant", metavar="TEXT", help="a substring of the variant")
    se.add_argument("--library", metavar="NAME", help="whole value, any case")
    se.add_argument("--subdivision", choices=SUBDIVISIONS, help="what the hi-hat and ride play against the quarter note")
    se.add_argument("--density", metavar="RANGE", help="kick, snare and hand onsets a bar, as --tempo")
    se.add_argument("--syncopation", metavar="RANGE", help="a bar's kick and snare syncopation, 0 on the beat, as --tempo")
    se.add_argument("--swing8", metavar="RANGE", help="where the off-beat eighth sits: 0.5 straight, 0.667 a triplet shuffle")
    se.add_argument("--swing16", metavar="RANGE", help="where the off-beat sixteenth sits in its eighth, as --swing8")
    se.add_argument("--lag", metavar="RANGE", help="the snare behind the beat in ticks at 960 PPQ, below 0 ahead of it")
    se.add_argument("--accent", metavar="RANGE",
                    help="the hands' mean velocity on the beats less their mean off them, 0.4 to 0.72 of the way "
                         "through a beat: above 0 the beat is accented, below 0 the off-beat, as --tempo")
    se.add_argument("--quality", choices=("major", "minor"), help="the first chord a groove was played over")
    se.add_argument("--changes", metavar="RANGE", help="chord changes a bar, 0 for one chord throughout, as --tempo")
    se.add_argument("--like", metavar="ID|FILE", help="rank by rhythm, nearest first, against a pattern or a .mid file")
    se.add_argument("--like-map", choices=NAMES, metavar="MAP", help="the drum map a --like file's notes follow")
    se.add_argument("--rhythm", metavar="LANES",
                    help='rank by rhythm against typed lanes, e.g. "kick=x.......x....... snare=....x.......x..."')
    se.add_argument("--failed", action="store_true",
                    help="the patterns that did not parse, by file name, with why; no filter, --like or --rhythm")
    se.add_argument("--limit", type=whole, metavar="N",
                    help="at most N rows (default 50, every one with --failed; 0 for all)")
    se.add_argument("--json", action="store_true", help="the rows as JSON")
    add_db(se)

    ge = sub.add_parser("generate", help="a drum phrase picked bar by bar from real library bars, as a MIDI file",
                        description="Every bar is a real bar of a matching pattern; with --rhythm, every bar but a fill "
                                    "plays the typed kick and snare, and with --follow-kick every bar plays a snare "
                                    "on beats 2 and 4, with the kick written on the riff where it asks for one. Unless "
                                    "--rhythm or --follow picks them, the first starts a pattern and each next has the "
                                    "kick and snare onsets nearest those of the bar that followed the last pick in its "
                                    "own pattern. Timing moves up to 5 ticks; velocity moves up to 6, or more where "
                                    "--follow-kick raises a soft kick or --follow-hands a soft snare.")
    ge.add_argument("--meter", metavar="N/D", help="e.g. 4/4; patterns with any bar in another meter are left out "
                                                   "(required, but for a --follow file: its own)")
    ge.add_argument("--bars", type=whole, metavar="N", help="the phrase's length in bars (required, but with --follow: "
                                                             "the riff's)")
    ge.add_argument("-o", "--out", required=True, help="the .mid file to write")
    ge.add_argument("--category", help="whole value, any case")
    ge.add_argument("--role", help="intro, verse, pre-chorus, chorus, bridge or outro")
    ge.add_argument("--tempo", metavar="RANGE", help="as `groovebin search` takes it")
    ge.add_argument("--intensity", metavar="RANGE", help="as `groovebin search` takes it")
    ge.add_argument("--rhythm", metavar="LANES", help="play this kick and snare exactly, typed as `search --rhythm` "
                    "reads them, over the real bars without a tom nearest it, staying on one pattern while it fits")
    ge.add_argument("--follow", metavar="FILE|LANE", help="pick beats whose kick and snare land on this riff's notes: "
                    'a .mid file, or a lane such as "x---x-x-....x---"')
    ge.add_argument("--follow-track", type=whole, action="append", metavar="N",
                    help="read only this track of a --follow file, from 1 (repeatable)")
    ge.add_argument("--follow-map", choices=ALL_NAMES, metavar="MAP",
                    help="the bass map a --follow file's notes follow; its keyswitches are not riff notes")
    ge.add_argument("--follow-kick", action="store_true",
                    help="with a --follow file in 4/4, write the kick on the riff's notes, with a snare on 2 and 4, over "
                         "the hands of one beat unless --follow-hands is given")
    ge.add_argument("--follow-hands", action="store_true",
                    help="with --follow-kick, take the hi-hats, cymbals and other drums from the beats --follow alone picks")
    ge.add_argument("--fills", action="store_true", help="every fourth bar from a fill pattern")
    ge.add_argument("--crash", action="store_true",
                    help="a crash on the downbeat after each fill, in place of the hat or ride stroke there")
    ge.add_argument("--level", action="store_true",
                    help="scale each bar's velocities to one kick and snare median")
    ge.add_argument("--seed", type=whole, metavar="N", help="0 or more; the same seed and index give the same phrase (default: a new one, printed)")
    ge.add_argument("--map", choices=NAMES, help="write the notes in this drum map (default: the patterns' own)")
    ge.add_argument("--unmapped", choices=("keep", "drop"), default="keep",
                    help="with --map, a note with no counterpart keeps its pitch (default) or is dropped")
    ge.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    add_db(ge)

    fe = sub.add_parser("feel", help="another part's feel laid on this file's notes: a groove template",
                        description="At each voice's eighth or sixteenth of the bar, the reference's offset from the "
                                    "grid and its accent against the voice's average; a note near a grid line the "
                                    "reference plays moves toward them.")
    fe.add_argument("file", help="the MIDI file to change")
    fe.add_argument("--from", dest="source", required=True, metavar="FILE|ID",
                    help="the reference: a .mid file, or a pattern id from the index")
    fe.add_argument("-o", "--out", required=True, help="the .mid file to write")
    fe.add_argument("--map", choices=NAMES, help="the drum map the notes follow, for a feel per voice; a reference "
                                                 "file follows it too")
    fe.add_argument("--grid", type=whole, choices=(8, 16), help="the template's grid (default: the reference's own)")
    fe.add_argument("--timing", type=decimal, default=100, metavar="PCT", help="how far each note moves, 0-100 (default 100)")
    fe.add_argument("--velocity", type=decimal, default=100, metavar="PCT",
                    help="how far each velocity moves to the reference's accent, 0-100 (default 100)")
    fe.add_argument("--track", type=whole, action="append", metavar="N", help="change only this track (repeatable)")
    fe.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    add_db(fe)

    anc = sub.add_parser("anchors", help="where a drum file's kick, snare and hands strike, a sixteenth grid a bar")
    anc.add_argument("input", help="the .mid file to read")
    anc.add_argument("--map", required=True, choices=NAMES, help="the drum map the notes follow")
    anc.add_argument("--bars", type=whole, metavar="N", help="the first N bars (default: through the last note)")
    anc.add_argument("--track", type=whole, action="append", metavar="N", help="read only this track (repeatable)")
    anc.add_argument("--json", action="store_true", help="a record per bar, as JSON")

    ro = sub.add_parser("roots", help="the chords a bassline implies, as a chart",
                        description="Each bar's root is the pitch class held longest, the note on the bar or half bar "
                                    "counting three times; a bar splits in half when each half has its own root. A "
                                    "chord is major or minor when the bass holds its third, else a power chord.")
    ro.add_argument("input", help="the MIDI file holding the bassline")
    ro.add_argument("--map", choices=ALL_NAMES, help="the bass map its notes follow; its keyswitches are left out")
    ro.add_argument("--track", type=whole, action="append", metavar="N", help="read only this track (repeatable)")
    ro.add_argument("--json", action="store_true", help="each chord with its ticks and bar, as JSON")
    ro.add_argument("-o", "--out", help="also write a .mid file of a note per chord, at its slash bass or else its root")
    ro.add_argument("--octave", type=whole, metavar="N", help="the -o file's octave, C4 being 60 (default 2: notes 36-47)")
    ro.add_argument("--force", action="store_true", help="overwrite an existing --out file")

    an = sub.add_parser("analyze", help="what a bassline does: its rhythm, against drums and against chords")
    an.add_argument("input", help="the MIDI file holding the bassline")
    an.add_argument("--map", choices=ALL_NAMES, help="the bass map its notes follow; keyswitches are counted, not played")
    an.add_argument("--track", type=whole, action="append", metavar="N", help="read only this track (repeatable)")
    an.add_argument("--drums", metavar="FILE", help="a MIDI file holding the drums on the same timeline")
    an.add_argument("--drum-map", choices=NAMES, help="the drum map the --drums notes follow")
    an.add_argument("--drum-track", type=whole, action="append", metavar="N", help="read only this track of --drums")
    an.add_argument("--chords", metavar="CHART", help="the chords under the line, e.g. \"| Am | F G |\"; a shorter "
                                                      "chart repeats")
    an.add_argument("--json", action="store_true", help="the report as JSON")

    ba = sub.add_parser("bass", help="a bassline over a drum file's kicks and a chord chart",
                        description="By default: a note on every kick; the chord's bass note on every change; a chord tone between, "
                                    "about as often as EZbass's own grooves play each; approach notes into changes, but none when the chart "
                                    "holds a rest.")
    ba.add_argument("--drums", required=True, metavar="FILE", help="the MIDI file holding the drums")
    ba.add_argument("--drum-map", required=True, choices=NAMES, help="the drum map the drums follow")
    ba.add_argument("--drum-track", type=whole, action="append", metavar="N", help="read only this track of --drums")
    ba.add_argument("--chords", metavar="CHART", help="the chords, e.g. \"| Am | F G |\"; a shorter chart repeats, and "
                                                      "- or N.C. is a rest the rules leave empty")
    ba.add_argument("--roots-from", metavar="FILE", help="take the chords a bassline implies, as `groovebin roots` does")
    ba.add_argument("-o", "--out", required=True, help="the .mid file to write")
    ba.add_argument("--map", choices=ALL_NAMES, help="the bass map to write in; also read for --roots-from's keyswitches")
    ba.add_argument("--mute", action="store_true", help="the map's loud-mute keyswitch on each snare inside the chords "
                                                         "with no note of the line, keyswitches aside, starting within "
                                                         "a 32nd note of it")
    ba.add_argument("--approach", type=decimal, metavar="PCT", help="how often a change gets an approach note, 0-100 "
                                                                   "(default 58.8; 0 with --push, --root-only or a rest)")
    ba.add_argument("--on", choices=("kick", "kick,snare"), default="kick", help="the drum strokes that get a note (default kick)")
    ba.add_argument("--root-only", action="store_true", help="the chord's bass note in place of the chord tones drawn by rate")
    ba.add_argument("--push", action="store_true", help="a note in the last eighth before a change of bass note plays the new bass note")
    ba.add_argument("--follow-toms", nargs="?", const=1, type=large_or_every, metavar="large|N",
                    help="run down the scale with the drums' tom fills: every one, only those a whole bar long, or every Nth")
    ba.add_argument("--key", help="the scale --follow-toms runs down, e.g. \"E minor\" (default the key of the chart's first chord)")
    ba.add_argument("--library", metavar="DB", help="pick real bars from a bass library index instead of the rules")
    ba.add_argument("--role", help="with --library, only patterns of this role")
    ba.add_argument("--tempo", metavar="RANGE", help="with --library, only patterns in this tempo range")
    ba.add_argument("--low", metavar="NOTE", help="the lowest note (default E1, or E2 in EZbass's map)")
    ba.add_argument("--high", metavar="NOTE", help="the highest note (default D3, and G3 in a run of --follow-toms; "
                                                 "an octave up in EZbass's map)")
    ba.add_argument("--seed", type=whole, metavar="N", help="0 or more; the same seed and files give the same line")
    ba.add_argument("--force", action="store_true", help="overwrite an existing --out file")

    sh = sub.add_parser("show", help="one pattern as text: drum lanes, or a piano roll when it has no drum map")
    sh.add_argument("id", help="the id search prints, or a unique prefix of it")
    sh.add_argument("--map", choices=NAMES, help="name each lane's stroke from this map instead of the pattern's own")
    sh.add_argument("--rhythm", action="store_true", help="print its kick, snare and hands as lanes search --rhythm reads")
    add_db(sh)
