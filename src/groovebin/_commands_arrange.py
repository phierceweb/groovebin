"""The arrange command: a drum beat read from a file or the index, written section by section."""

from __future__ import annotations

import argparse
import secrets
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_bytes

from . import _views, _views_arrange
from ._arguments import default_db
from ._files import is_file, read_song, refuse_overwrite, track_indices
from ._given import given
from .library.arrange.arrange import arrange, arranged_song
from .library.arrange.sections import parse_sections
from .library.arrange.source import file_beat, pattern_beat
from .library.search import get
from .midi import write
from .song import skipped_meters, skipped_tempos


def cmd_arrange(args: argparse.Namespace) -> int:
    source_file = is_file(args.beat)
    refuse_overwrite(args.out, *([args.beat] if source_file else []), force=args.force)
    sections, warnings = parse_sections(args.sections), []
    db = args.db or default_db()
    if source_file:
        if args.map is None:
            raise InvalidInputError("arrange needs --map with a file: the drum map its notes follow")
        song, name = read_song(args.beat), given(Path(args.beat).name)
        tracks = track_indices(song, args.track, name)
        beat = file_beat(song, args.map, name, tracks)
        if ambiguous := sum(song.tracks[i].nested_ons for i in tracks):
            warnings.append(_views.ambiguous_warning(ambiguous))
        if orphans := sum(song.tracks[i].orphan_offs for i in tracks):
            warnings.append(_views.orphan_warning(orphans))
        if skipped := skipped_meters(song):
            warnings.append(_views.meter_warning(skipped))
        if skipped := skipped_tempos(song):
            warnings.append(_views.tempo_warning(skipped))
    else:
        for flag, value in (("--map", args.map), ("--track", args.track)):
            if value is not None:
                raise InvalidInputError(f"{flag} is for a file: pattern {given(args.beat)} has its own")
        beat = pattern_beat(get(db, args.beat))
    needed = args.db is not None or args.category is not None or not source_file
    a = arrange(beat, sections, seed=args.seed if args.seed is not None else secrets.randbelow(2**32),
                db_path=db if needed or db.exists() else None, categories=args.category or (), volumes=args.volumes)
    atomic_write_bytes(args.out, write(arranged_song(a)))
    print("\n".join([*_views_arrange.arranged(a), *warnings]))
    print(f"out : {given(args.out)}")
    return 0
