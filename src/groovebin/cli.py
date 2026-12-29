"""`groovebin` command line: dispatch and the exception boundary."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import cast

from pw_foundation.exceptions import FlowException, InvalidInputError
from pw_foundation.log import get_logger, setup_logging
from pw_foundation.utils.io import atomic_write_bytes

from . import _views
from ._commands_arrange import cmd_arrange
from ._commands_library import cmd_anchors, cmd_generate, cmd_index, cmd_search, cmd_show
from ._commands_bass import cmd_analyze, cmd_bass, cmd_roots
from ._commands_timing import cmd_key, cmd_tempo
from ._commands_transform import cmd_transform
from ._commands_diff import cmd_diff
from ._files import is_file, named, read_song, refuse_overwrite, track_indices
from ._arguments import default_db
from ._parsers import build_parser
from ._given import given
from .library.feel import apply_feel, file_template, pattern_template
from .library.search import get
from .maps import folds, landings, remap
from .midi import write
from .song import Song, meter_map, nested_overlaps, skipped_keys, skipped_meters, skipped_tempos
from .transforms import PartWording


def refuse_mixed_channels(song: Song, indices: list[int], name: str, *, tracks_named: bool) -> None:
    """A remap with no --channel changes every note and aftertouch key on the tracks it covers, so those
    tracks must use one channel between them."""
    notes = {i: {n.channel for n in song.tracks[i].notes} for i in indices}
    touched = {i: notes[i] | {cast(int, e.channel) for e in song.tracks[i].events if e.kind == "polytouch"}
               for i in indices}
    used = sorted(set().union(*touched.values()))
    if len(used) < 2:
        return
    what = "notes" if used == sorted(set().union(*notes.values())) else "notes and aftertouch"
    if tracks_named:
        holding = [i + 1 for i in indices if touched[i]]
        scope = f"track{'s' * (len(holding) > 1)} {_views.joined(holding)} of {name} hold{'s' * (len(holding) == 1)}"
        flags = "--channel"
    else:
        scope = f"{name} holds"
        flags = "--channel or --track" if any(len(c) == 1 for c in touched.values()) else "--channel"
    raise InvalidInputError(f"{scope} {what} on channels {_views.joined(used)}: say which to remap with {flags}")


def cmd_remap(args: argparse.Namespace) -> int:
    refuse_overwrite(args.out, args.input, force=args.force)
    song, name = read_song(args.input), given(Path(args.input).name)
    indices = track_indices(song, args.track, name)
    channels = set(args.channel) if args.channel else None
    if channels is None:
        refuse_mixed_channels(song, indices, name, tracks_named=args.track is not None)
    tracks, count = list(song.tracks), 0
    unmapped: Counter[int] = Counter()
    ambiguous, nested = sum(t.nested_ons for t in song.tracks), 0
    landed: dict[tuple[int, int], set[int]] = {}
    for i in indices:
        new, missing = remap(tracks[i], args.src, args.dst, channels=channels, unmapped=args.unmapped)
        count += sum(1 for n in tracks[i].notes if channels is None or n.channel in channels)
        unmapped += missing
        nested += len(nested_overlaps(new))
        for key, sources in landings(tracks[i], args.src, args.dst, channels=channels,
                                     unmapped=args.unmapped).items():
            landed.setdefault(key, set()).update(sources)
        tracks[i] = new
    atomic_write_bytes(args.out, write(replace(song, tracks=tuple(tracks))))
    orphans = sum(t.orphan_offs for t in song.tracks)
    for line in _views.remap_report(notes=count, unmapped=unmapped, src=args.src, dst=args.dst,
                                    nested=nested, ambiguous=ambiguous, orphans=orphans, rule=args.unmapped,
                                    folded=folds(landed)):
        print(line)
    print(f"out : {given(args.out)}")
    return 0


def cmd_notes(args: argparse.Namespace) -> int:
    song, name = read_song(args.input), given(Path(args.input).name)
    indices = track_indices(song, args.track, name)
    try:
        lines = _views.listing(name, song, indices, args.map)
    except ValueError as e:
        raise ValueError(f"{name}: {e}") from e
    print("\n".join(lines))
    if ambiguous := sum(t.nested_ons for t in song.tracks):
        print(_views.ambiguous_warning(ambiguous))
    if orphans := sum(t.orphan_offs for t in song.tracks):
        print(_views.orphan_warning(orphans))
    if skipped := skipped_tempos(song):
        print(_views.tempo_warning(skipped))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    if skipped := skipped_keys(song):
        print(_views.key_warning(skipped))
    return 0


def cmd_feel(args: argparse.Namespace) -> int:
    source_file = is_file(args.source)
    refuse_overwrite(args.out, args.file, *([args.source] if source_file else []), force=args.force)
    for flag, share in (("--timing", args.timing), ("--velocity", args.velocity)):
        if not 0 <= share <= 100:
            raise InvalidInputError(f"{flag} {share:g}: 0 to 100")
    song, name = read_song(args.file), given(Path(args.file).name)
    indices = track_indices(song, args.track, name)
    if source_file:
        tpl = named(args.source, lambda data: file_template(data, args.map, grid=args.grid))
        label = given(args.source)
    else:
        row = get(args.db or default_db(), args.source)
        tpl, label = pattern_template(row, grid=args.grid), f"pattern {row['id']}"
    meters, tracks = meter_map(song), list(song.tracks)
    totals: Counter[str] = Counter()
    for i in indices:
        felt = apply_feel(tracks[i].notes, meters, tpl, args.map, timing=args.timing / 100, velocity=args.velocity / 100)
        tracks[i] = replace(tracks[i], notes=felt.notes)
        totals.update(notes=len(felt.notes), moved=felt.moved, unmatched=felt.unmatched, held=felt.held)
    atomic_write_bytes(args.out, write(replace(song, tracks=tuple(tracks))))
    print(_views.felt(label, tpl.grid, totals["notes"], totals["moved"], totals["unmatched"], totals["held"]))
    if ambiguous := sum(t.nested_ons for t in song.tracks):
        print(_views.ambiguous_warning(ambiguous))
    if nested := sum(len(nested_overlaps(tracks[i])) for i in indices):
        print(_views.nested_warning(nested))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    if source_file and (skipped := skipped_meters(read_song(args.source))):
        print(_views.meter_warning(skipped, label))
    print(f"out : {given(args.out)}")
    return 0


COMMANDS = {"remap": cmd_remap, "notes": cmd_notes, "diff": cmd_diff, "index": cmd_index, "search": cmd_search,
            "show": cmd_show, "generate": cmd_generate, "transform": cmd_transform, "feel": cmd_feel, "roots": cmd_roots,
            "analyze": cmd_analyze, "bass": cmd_bass, "tempo": cmd_tempo, "key": cmd_key, "anchors": cmd_anchors,
            "arrange": cmd_arrange}
_TROUBLE = {"diff": 2}


def main(argv: list[str] | None = None) -> int:
    """Entry point: pw-foundation logging and the one exception boundary. Runs log at debug; set
    ``LOG_FILE=path`` for a JSON-lines trail."""
    setup_logging(app_logger_name="groovebin")
    log = get_logger("groovebin")
    parser = build_parser()
    args, extras = parser.parse_known_args(argv)
    if extras:
        parser.error(f"unrecognized arguments: {' '.join(given(a) for a in extras)}")
    if args.command is None:
        parser.print_help()
        return 0
    log.debug("invoke", argv=argv if argv is not None else sys.argv[1:])
    try:
        rc = COMMANDS[args.command](args)
        sys.stdout.flush()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return _TROUBLE.get(args.command, 0)
    except PartWording as e:
        log.debug("error", error=str(e), exc_info=True)
        print(f"groovebin: {_views.one_line(_views.spoken(str(e)))}", file=sys.stderr)
        return _TROUBLE.get(args.command, 1)
    except (FlowException, OSError, ValueError, KeyError, ArithmeticError, sqlite3.Error) as e:
        log.debug("error", error=str(e), exc_info=True)
        print(f"groovebin: {_views.one_line(str(e))}", file=sys.stderr)
        return _TROUBLE.get(args.command, 1)
    log.debug("done", rc=rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
