"""argparse construction for the arrange command."""

from __future__ import annotations

from ._arguments import add_db, whole
from .library.arrange.arrange import VOLUMES
from .maps import NAMES


def add_arrange(sub) -> None:
    ar = sub.add_parser("arrange", help="one drum beat written as a song's sections: hats, ride, crashes, fills, volumes",
                        description="Each section sets what its hands play, how often it crashes and where its fills go; "
                                    "the kick and snare stay the beat's. A beat as long as the sections together plays "
                                    "straight through; a shorter one starts again at each section.")
    ar.add_argument("beat", metavar="FILE|ID", help="the beat: a .mid file, or a pattern id from the index")
    ar.add_argument("--sections", required=True, metavar="TEXT",
                    help='sections with | between them, each a name, its bars and any settings, e.g. "verse 8 | pre-chorus '
                         '8 opens=4 | chorus 16 crashes=1.5 fills=8:large"; the settings are hands=closed, slight, open, '
                         "ride or played; opens=BARS; crashes=N a bar, or played; crash-velocity=1 to 127; and "
                         "fills=N:small,N:large, none or played")
    ar.add_argument("-o", "--out", required=True, help="the .mid file to write")
    ar.add_argument("--map", choices=NAMES, help="the drum map a file's notes follow; a pattern has its own")
    ar.add_argument("--track", type=whole, action="append", metavar="N", help="read only this track of a file (repeatable)")
    ar.add_argument("--category", action="append", metavar="NAME",
                    help="take recorded fills from this category only: whole value, any case (repeatable)")
    ar.add_argument("--volumes", choices=VOLUMES,
                    help="auto gives a drum played at one velocity those of a livelier take, and evens out quarter-note "
                         "hats that jump in volume; played leaves them (default: auto, but for a file that plays "
                         "straight through)")
    ar.add_argument("--seed", type=whole, metavar="N",
                    help="0 or more; the same seed, beat and index write the same file (default: a new one, printed)")
    ar.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    add_db(ar)
