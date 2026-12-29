"""Paradiddles written round the kit: loud toms over a quiet snare, and toms and snare with the feet on the doubles."""

from __future__ import annotations

import random

from ...events import Note
from ._kit import Kit, commonest
from .source import Beat
from ._takes import SIXTEENTHS

LOUD, SOFT, KICK, SECOND_KICK = 122, 55, 116, 108
AHEAD, UNEVEN, UNEVEN_KICK = 10, 4, 3
LENGTH = 120
# Hands, then feet, a sixteenth each: 2 to 4 a tom and S the snare, loud; g the snare, quiet; k and X a kick.
WRITTEN = {
    "toms and snare": {
        2: ("2ggg 4ggg", "X... ...."),
        3: ("2ggg 3ggg 4ggg", "X... .... X..."),
        4: ("Sggg 2ggg 3ggg 4ggg", "X... .... X... ....")},
    "toms, snare and kick": {
        2: ("2Skk S4kk", ""),
        3: ("2Skk S3kk 4Skk", ""),
        4: ("2Skk S2kk 3Skk S4kk", "")}}


def paradiddle(where: str, beats: int, beat: Beat, kit: Kit, rng: random.Random) -> tuple[Note, ...]:
    """The one ``WRITTEN`` for ``where`` and ``beats``, on the beat's own snare and kick and the kit's three lowest
    toms, its strokes a little uneven by ``rng``."""
    hands, feet = (text.replace(" ", "") for text in WRITTEN[where][beats])
    snare, kick = commonest(beat.notes, kit.snare) or kit.snare_note, commonest(beat.notes, kit.kick) or kit.kick_note
    drums = {"S": snare, "g": snare, "k": kick, **dict(zip("234", kit.tom_notes[-3:], strict=True))}
    notes = []
    for i, stroke in enumerate(hands):
        level = {"g": SOFT, "k": SECOND_KICK if hands[i - 1] == "k" else KICK}.get(stroke, LOUD)
        notes.append(Note(max(i * SIXTEENTHS + rng.randint(-AHEAD, AHEAD), 0), LENGTH, 10, drums[stroke],
                          level + rng.randint(-UNEVEN, UNEVEN)))
    notes += [Note(i * SIXTEENTHS, LENGTH, 10, kick, KICK + rng.randint(-UNEVEN_KICK, UNEVEN_KICK))
              for i, foot in enumerate(feet) if foot == "X"]
    return tuple(sorted(notes, key=lambda n: n.tick))
