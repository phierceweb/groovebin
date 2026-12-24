"""The pattern library's commands: index, search, show, generate and anchors."""

from __future__ import annotations

import argparse
import json
import secrets
from collections.abc import Callable
from functools import partial
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_bytes

from . import _views, _views_library
from ._files import is_file, named, read_song, refuse_overwrite, track_indices
from ._follow import read_riff, riff_bpm, riff_file, typed_meter, with_riff_tempo
from ._arguments import default_db
from ._given import given
from .library.drum_picker import pick_drums
from .library.generate import Pick, load_pool, phrase, phrase_song
from .library.groove import VOICES, file_rhythm, landing_bar, rhythm
from .library.groove import Bar as Lanes
from .library.groove_text import lane, parse_rhythm, rhythm_text
from .library.index import build, refuse_source
from .library.pattern import bar_ticks
from .library.riff import fit, pick_riff
from .library.riff_kick import kick_phrase
from .library.search import failed, get, pattern_rhythm, query_bars, search, similar
from .library.show import show
from .maps import NAMES, stroke
from .midi import write
from .song import meter_map, skipped_meters


def cmd_index(args: argparse.Namespace) -> int:
    if (args.folder is None) == (args.csv is None):
        raise InvalidInputError("index one source: a folder or --csv")
    db = args.db or default_db()
    refuse_source(db, csv_path=args.csv, folder=args.folder, map_name=args.map)
    print(f"indexing the MIDI index {given(args.csv.name)}" if args.csv
          else f"indexing the .mid files under {given(args.folder)}")
    counts = build(db, csv_path=args.csv, folder=args.folder, map_name=args.map)
    first = failed(db, limit=_views_library.FIRST_FAILED) if counts["failed"] else []
    print(_views_library.indexed(counts, first, db=args.db))
    print(f"\nout : {given(db)}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    db = args.db or default_db()
    filters = {"category": args.category, "role": args.role, "meter": args.meter, "tempo": args.tempo,
               "fill": args.fill or None, "beat": args.beat or None, "swing": args.swing, "intensity": args.intensity,
               "group": args.group, "variant": args.variant, "library": args.library, "subdivision": args.subdivision,
               "density": args.density, "syncopation": args.syncopation, "swing8": args.swing8,
               "swing16": args.swing16, "lag": args.lag, "accent": args.accent, "quality": args.quality,
               "changes": args.changes}
    if args.failed:
        return _failed(args, db, [*filters.values(), args.like, args.like_map, args.rhythm])
    limit = 50 if args.limit is None else args.limit
    like, like_file = args.like, args.like is not None and is_file(args.like)
    if like is not None and args.rhythm is not None:
        raise InvalidInputError("rank by one query: --like or --rhythm")
    if args.like_map and not like_file:
        raise InvalidInputError("--like-map names the drum map of a --like file")
    voices = None
    if args.rhythm is not None:
        key, (query, voices) = None, parse_rhythm(args.rhythm)
    elif like is not None:
        if like_file and not args.like_map:
            raise InvalidInputError(f"--like {given(like)}: name the drum map its notes follow with --like-map")
        key, query = ((None, named(like, lambda data: file_rhythm(data, args.like_map))) if like_file
                      else pattern_rhythm(db, like))
    if like is None and args.rhythm is None:
        rows, distinct = search(db, limit=limit or None, **filters), 0
    else:
        rows = similar(db, query, exclude=key, voices=voices, limit=limit or None, **filters)
        distinct = query_bars(query)[1]
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        print("\n".join(_views_library.found(rows, limit, distinct=distinct)))
        if like_file and (skipped := skipped_meters(read_song(like))):
            print(_views.meter_warning(skipped, given(like)))
    return 0


def _failed(args: argparse.Namespace, db: Path, given_filters: list) -> int:
    if any(v is not None for v in given_filters):
        raise InvalidInputError("--failed lists the patterns that did not parse: it takes no filter, --like or --rhythm")
    rows = failed(db, limit=args.limit or None)
    print(json.dumps(rows, indent=1) if args.json else "\n".join(_views_library.failed(rows, args.limit)))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    if args.rhythm:
        if args.map:
            raise InvalidInputError("--rhythm prints kick, snare and hands lanes, not a lane per note: leave out --map")
        print(rhythm_text(pattern_rhythm(args.db or default_db(), args.id)[1]))
        return 0
    row = get(args.db or default_db(), args.id)
    map_name = args.map or row.get("map")
    print(show(row, (lambda pitch: stroke(map_name, pitch)) if map_name in NAMES else None))
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    path = riff_file(args)
    refuse_overwrite(args.out, *([] if path is None else [path]), force=args.force)
    riff = None if args.follow is None else read_riff(args, path)
    sig = typed_meter(args) if riff is None else riff.sig
    if args.bars is not None:
        bars = args.bars
    elif riff is not None:
        bars = len(riff.bars)
    else:
        raise InvalidInputError("generate needs --bars N, which only --follow can give in its place")
    pool = load_pool(args.db or default_db(), sig=sig, category=args.category, role=args.role, tempo=args.tempo,
                     intensity=args.intensity, fills=args.fills)
    seed = args.seed if args.seed is not None else secrets.randbelow(2**32)
    bpm = riff_bpm(riff, bars * bar_ticks(sig))
    pick: Callable[..., list[Pick]] | None = None if riff is None else partial(pick_riff, riff=riff.bars, bpm=bpm)
    if riff is not None and riff.strums is not None:     # no --crash: one follows a fill, and there is none
        ph, kick = kick_phrase(pool, riff.strums, bars=bars, seed=seed, bpm=bpm, map_name=args.map,
                               unmapped=args.unmapped, level=args.level, pick=pick if args.follow_hands else None)
        listing = [*_views_library.picked(pool, ph),
                   *_views_library.kicked(riff.name, riff.tracks, ph, kick, beats=args.follow_hands)]
    else:
        rhythm: tuple[Lanes, ...] | None = None
        voices: tuple[int, ...] = ()
        if args.rhythm is not None:
            rhythm, voices = parse_rhythm(args.rhythm)
            if VOICES.index("hands") in voices:
                raise InvalidInputError("generate picks by kick and snare: leave the hands lane out of --rhythm")
            pick = partial(pick_drums, rhythm=rhythm, voices=voices)
        ph = phrase(pool, bars=bars, seed=seed, fills=args.fills, map_name=args.map, unmapped=args.unmapped,
                    crash=args.crash, level=args.level, pick=pick, rhythm=rhythm, voices=voices)
        listing = _views_library.picked(pool, ph, typed=voices)
        if riff is not None:
            listing += _views_library.followed(riff.name, fit(pool, ph.picks, riff.bars, bpm))
    atomic_write_bytes(args.out, write(with_riff_tempo(phrase_song(ph), riff, ph.ticks)))
    print("\n".join(listing))
    if riff is not None and riff.skipped_meters:
        print(_views.meter_warning(riff.skipped_meters, riff.name))
    print(f"out : {given(args.out)}")
    return 0


def cmd_anchors(args: argparse.Namespace) -> int:
    song, name = read_song(args.input), given(Path(args.input).name)
    notes = [n for i in track_indices(song, args.track, name) for n in song.tracks[i].notes]
    if not notes:
        raise InvalidInputError(f"{name} has no notes on the tracks read")
    if args.bars is not None and args.bars < 1:
        raise InvalidInputError(f"--bars {args.bars}: 1 or more")
    meters = meter_map(song)
    last = landing_bar(max(n.tick for n in notes), meters)
    bars = rhythm(notes, meters, min(args.bars or last, last), args.map)
    if args.json:
        print(json.dumps([{"bar": k, "steps": b.steps, **{voice: lane(b, v) for v, voice in enumerate(VOICES)}}
                          for k, b in enumerate(bars, 1)], indent=1))
        return 0
    print("\n".join(_views_library.anchored(name, bars, meters)))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    return 0
