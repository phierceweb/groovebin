"""The riff `generate --follow` names: a MIDI file's notes, meter and tempo, or a lane as typed."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError

from ._files import is_file, read_song, track_indices
from ._given import given
from .library.generate import parse_meter
from .library.index import PPQ
from .library.pattern import meter_text
from .library.riff import LANE_RULE, RiffBar, is_lane, parse_lane, riff_bars
from .library.riff_kick import FOUR_FOUR, Strum, riff_strums
from .maps import note_map
from .song import Song, merged, meter_map, rescale, skipped_meters, tempo_map, with_tempo
from .timing import TempoMap


@dataclass(frozen=True)
class Riff:
    name: str
    sig: tuple[int, int]
    bars: tuple[RiffBar, ...]
    tempos: TempoMap | None = None     # the file's, at `library.index.PPQ`; a lane has none
    skipped_meters: int = 0
    strums: tuple[tuple[Strum, ...], ...] | None = None     # a file's with `--follow-kick`, else None
    tracks: int = 0     # those of the file that hold a riff note


def riff_file(args: argparse.Namespace) -> str | None:
    """The file `--follow` names, or None for a typed lane or no riff; text that is neither is refused, and so are
    `--follow-track`, `--follow-map`, `--follow-kick` and `--follow-hands` without a file, `--follow-kick` with `--fills`,
    and `--follow-hands` without `--follow-kick`."""
    path = args.follow if args.follow is not None and is_file(args.follow) else None
    if path is None and args.follow is not None and not is_lane(args.follow):
        raise FileNotFoundError(f"no file at {given(args.follow)}, and {LANE_RULE}")
    for flag, value in (("--follow-track", args.follow_track), ("--follow-map", args.follow_map),
                        ("--follow-kick", args.follow_kick), ("--follow-hands", args.follow_hands)):
        if not value:
            continue
        if args.follow is None:
            raise InvalidInputError(f"{flag} goes with --follow: give the riff")
        if path is None:
            raise InvalidInputError(f"{flag} reads a --follow file, not a typed lane")
    if args.follow is not None and args.rhythm is not None:
        raise InvalidInputError("pick by one rhythm: --follow or --rhythm")
    if args.follow_kick and args.fills:
        raise InvalidInputError("--follow-kick writes no fill: leave out --fills")
    if args.follow_hands and not args.follow_kick:
        raise InvalidInputError("--follow-hands goes with --follow-kick: without it the picked beats play whole")
    return path


def typed_meter(args: argparse.Namespace) -> tuple[int, int]:
    if args.meter is None:
        raise InvalidInputError("generate needs --meter N/D, which only a --follow file can give in its place")
    return parse_meter(args.meter)


def read_riff(args: argparse.Namespace, path: str | None) -> Riff:
    """`--follow`'s riff, from the file at ``path`` or else the lane typed."""
    if path is None:
        sig = typed_meter(args)
        return Riff("the typed lane", sig, parse_lane(args.follow, sig))
    bass = note_map(args.follow_map) if args.follow_map else None
    if bass is not None and bass.kind != "bass":
        raise InvalidInputError(f"--follow-map {args.follow_map} is a drum map: it names a bass map, whose keyswitches "
                                "are not riff notes")
    typed = None if args.meter is None else typed_meter(args)
    song, name = read_song(path), given(Path(path).name)
    tracks = [[n for n in song.tracks[i].notes if bass is None or not bass.is_keyswitch(n.pitch)]
              for i in track_indices(song, args.follow_track, name)]
    notes = [n for track in tracks for n in track]
    if not notes:
        raise InvalidInputError(f"{name} has no riff note on the tracks read")
    meters = meter_map(song)
    try:
        bars = riff_bars(notes, meters)
    except ValueError as e:
        raise ValueError(f"{name}: {e}") from e
    sig = meters.meter_at(0)
    if args.follow_kick and sig != FOUR_FOUR:
        raise InvalidInputError(f"--follow-kick writes a kick around a snare on beats 2 and 4: {name} is in {meter_text(sig)}")
    if typed not in (None, sig):
        raise InvalidInputError(f"--meter {args.meter}: {name} is in {meter_text(sig)}"
                                f"{', as a file that names no meter is' if meters.defaulted else ''}")
    tempos = tempo_map(Song(PPQ, 1, (rescale(merged(song), PPQ),)))
    return Riff(name, sig, bars, tempos, skipped_meters(song), riff_strums(notes, meters) if args.follow_kick else None,
                sum(map(bool, tracks)))


def riff_bpm(riff: Riff | None, end: int) -> float | None:
    """The fastest tempo of the file ``riff`` came from up to tick ``end``; None for a lane or a file with none."""
    if riff is None or riff.tempos is None or riff.tempos.defaulted:
        return None
    return max(riff.tempos.bpm(tick) for tick in {0, *(t for t, _ in riff.tempos.points if t < end)})


def with_riff_tempo(song: Song, riff: Riff | None, end: int) -> Song:
    """``song``, with the tempo of the file ``riff`` came from up to tick ``end`` in place of its own."""
    if riff is None or riff.tempos is None:
        return song
    return with_tempo(song, TempoMap(tuple(p for p in riff.tempos.points if p[0] < end)))
