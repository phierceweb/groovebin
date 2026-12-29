"""The bass commands: roots, analyze and bass."""

from __future__ import annotations

import argparse
import json
import secrets
from dataclasses import asdict
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_bytes

from . import _views, _views_bass
from ._files import read_song, refuse_overwrite, track_indices
from ._given import given
from .harmony import chart, chart_spans, chart_text, note_number, parse_key, root_notes, roots, scale_name, scale_of
from .library.bass_drums import bass_by_rules, bass_from_library, bass_register, refuse_keyswitch_register
from .library.bass_rules import MIN_PPQ, TooFewTicks
from .library.bass_toms import follow_toms
from .library.bassline import analyze
from .maps import note_map
from .events import Event
from .midi import write
from .song import KEY_SIGNATURE, Part, Song, meter_map, rescale, skipped_meters, tempo_map

CONDUCTOR = (0x51, 0x58)
ROOT_TITLE = b"Roots"


def _write_roots(path: str, song: Song, spans, octave: int | None, bass, map_name: str | None) -> None:
    notes = root_notes(spans, 2 if octave is None else octave)
    if bass is not None and (held := list(dict.fromkeys(n.pitch for n in notes if bass.is_keyswitch(n.pitch)))):
        raise InvalidInputError(f"--octave {octave} puts roots on {map_name} keyswitches: {_views.joined(held)}; "
                                "give a higher octave")
    conductor = tuple(e for t in song.tracks for e in t.events if e.meta_type in (*CONDUCTOR, KEY_SIGNATURE))
    title = Event(0, bytes([0xFF, 0x03, len(ROOT_TITLE)]) + ROOT_TITLE)
    part = Part(song.ppq, notes, (title,), end=spans[-1].end)
    atomic_write_bytes(path, write(Song(song.ppq, 1, (Part(song.ppq, (), conductor), part))))


def cmd_roots(args: argparse.Namespace) -> int:
    if args.out:
        refuse_overwrite(args.out, args.input, force=args.force)
    elif args.octave is not None or args.force:
        raise InvalidInputError("--octave and --force go with -o: give -o OUT.mid")
    song, name = read_song(args.input), given(Path(args.input).name)
    bass = note_map(args.map) if args.map else None
    if bass is not None and bass.kind == "drums":
        raise InvalidInputError(f"{args.map} is a drum map: roots reads a bassline")
    notes = [n for i in track_indices(song, args.track, name) for n in song.tracks[i].notes]
    played = [n for n in notes if bass is None or not bass.is_keyswitch(n.pitch)]
    if not played:
        raise InvalidInputError(f"{name} has no notes to find chords in on the tracks read")
    meters = meter_map(song)
    bars = meters.bar_of(max(n.tick for n in played))
    spans = roots(played, meters, bars)
    if not spans:
        raise InvalidInputError(f"{name}: no note is held long enough to name a root")
    if args.out:
        _write_roots(args.out, song, spans, args.octave, bass, args.map)
    if args.json:
        print(json.dumps([{"start": s.start, "end": s.end, "bar": meters.bar_of(s.start), "chord": str(s.chord)}
                          for s in spans], indent=1))
        return 0
    print(_views_bass.rooted(name, bars, len(played), len(notes) - len(played)))
    print(chart_text(spans, meters, bars))
    if (major := scale_of(played)) is not None:
        print(f"scale  {scale_name(major)}")
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    if args.out:
        print(f"out : {given(args.out)}")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    song, name = read_song(args.input), given(Path(args.input).name)
    notes = [n for i in track_indices(song, args.track, name) for n in song.tracks[i].notes]
    kit = note_map(args.map) if args.map else None
    played = [n for n in notes if kit is None or not kit.is_keyswitch(n.pitch)]
    if not played:
        raise InvalidInputError(f"{name} has no notes to analyze on the tracks read")
    drums = None
    if args.drums:
        if not args.drum_map:
            raise InvalidInputError("--drums needs --drum-map to find the kick and snare")
        drum_song = read_song(args.drums)
        picked = [n for i in track_indices(drum_song, args.drum_track, given(Path(args.drums).name))
                  for n in drum_song.tracks[i].notes]
        drums = rescale(Part(drum_song.ppq, tuple(picked)), song.ppq).notes
    meters = meter_map(song)
    bars = meters.bar_of(max(n.tick for n in played))
    spans = chart_spans(chart(args.chords), meters, bars) if args.chords else None
    report = analyze(notes, meters, bars, bass_map=args.map, drums=drums, drum_map=args.drum_map, spans=spans)
    if args.json:
        print(json.dumps(asdict(report), indent=1))
        return 0
    print("\n".join(_views_bass.analyzed(name, report)))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    return 0


def _coarse(name: str, ppq: int) -> InvalidInputError:
    return InvalidInputError(f"{name} has {ppq} tick{'s' * (ppq != 1)} a quarter note: bass by rules needs {MIN_PPQ} "
                             "or more, a tick to a 32nd")


def _chord_spans(args: argparse.Namespace, meters, bars: int, ppq: int, name: str):
    """The chords as spans, the chart text read from `--roots-from`, and the chart as parsed."""
    if (args.chords is None) == (args.roots_from is None):
        raise InvalidInputError("bass takes --chords or --roots-from, not both" if args.chords is not None
                                else "bass needs --chords or --roots-from")
    if args.chords is not None:
        chart_bars = chart(args.chords, rests=not args.library)
        try:
            return chart_spans(chart_bars, meters, bars), None, chart_bars
        except ValueError as e:
            if args.library or ppq >= MIN_PPQ:
                raise
            raise _coarse(name, ppq) from e   # by rules no chart gets a bassline from this file
    song = read_song(args.roots_from)
    kit = note_map(args.map) if args.map else None
    notes = [n for t in song.tracks for n in t.notes if kit is None or not kit.is_keyswitch(n.pitch)]
    if not notes:
        raise InvalidInputError(f"{given(Path(args.roots_from).name)} has no notes to take chords from")
    spans = roots(rescale(Part(song.ppq, tuple(notes)), ppq).notes, meters, bars)
    if not spans and (args.library or ppq >= MIN_PPQ):   # by rules, coarse drums get a later refusal
        raise InvalidInputError(f"{given(Path(args.roots_from).name)} gives no chord over the {bars} bar(s) of drums")
    return spans, chart_text(spans, meters, bars), None


def cmd_bass(args: argparse.Namespace) -> int:
    refuse_overwrite(args.out, args.drums, *(p for p in (args.roots_from, args.library) if p), force=args.force)
    if args.approach is not None and not 0 <= args.approach <= 100:
        raise InvalidInputError(f"--approach {args.approach:g}: 0 to 100")
    kit = note_map(args.map) if args.map else None
    if kit is not None and kit.kind != "bass":
        raise InvalidInputError(f"{args.map} is a drum map: bass writes a line in a bass map")
    if args.mute and args.on != "kick":
        raise InvalidInputError("--mute and --on kick,snare do not go together")
    if args.mute and not args.library and (kit is None or kit.find("keyswitch repeat loud mute") is None):
        raise InvalidInputError("--mute needs --map ezbass: the mute is its keyswitch")
    if args.key is not None and args.follow_toms is None:
        raise InvalidInputError("--key is the scale --follow-toms runs down: give --follow-toms too")
    key = None if args.key is None else parse_key(args.key)
    drum_song, name = read_song(args.drums), given(Path(args.drums).name)
    drum_notes = [n for i in track_indices(drum_song, args.drum_track, name) for n in drum_song.tracks[i].notes]
    if not drum_notes:
        raise InvalidInputError(f"{name} has no drum notes on the tracks read")
    meters = meter_map(drum_song)
    bars = meters.bar_of(max(n.tick for n in drum_notes))
    spans, found, chart_bars = _chord_spans(args, meters, bars, drum_song.ppq, name)
    seed = args.seed if args.seed is not None else secrets.randbelow(2**32)
    register = (None if args.low is None else note_number(args.low), None if args.high is None else note_number(args.high))
    if kit is not None:
        refuse_keyswitch_register(bass_register(register, kit), kit)
    if args.library:
        if (args.mute or args.approach is not None or args.on != "kick" or args.root_only or args.push
                or args.follow_toms is not None):
            raise InvalidInputError("--library picks real bars, which bring their own approaches and articulations: "
                                    "drop --mute, --approach, --on, --root-only, --push and --follow-toms")
        got = bass_from_library(drum_notes, drum_map=args.drum_map, meters=meters, spans=spans, db=args.library,
                                seed=seed, register=register, role=args.role, tempo=args.tempo, bass_map=kit)
        notes, events = got.notes, got.events
        head = [_views_bass.from_library(name, bars, len(notes) - got.keyswitches, got.keyswitches),
                *_views_bass.picked(got.picks)]
    else:
        try:
            line = bass_by_rules(drum_notes, drum_map=args.drum_map, meters=meters, chart=chart_bars,
                                 spans=None if chart_bars is not None else spans, seed=seed,
                                 approach=None if args.approach is None else args.approach / 100, register=register,
                                 bass_map=kit, mute=args.mute, snares=args.on == "kick,snare",
                                 root_only=args.root_only, push=args.push)
        except TooFewTicks as e:
            raise _coarse(name, drum_song.ppq) from e
        followed = []
        if args.follow_toms is not None:
            line, runs = follow_toms(line, drum_notes, drum_map=args.drum_map, meters=meters, tempos=tempo_map(drum_song),
                                     spans=spans, chart=chart_bars, which=args.follow_toms, key=key,
                                     register=register, snares=args.on == "kick,snare", bass_map=kit)
            followed = _views_bass.followed(runs)
        notes, events, head = line.notes, (), [_views_bass.written(name, bars, line), *followed]
    conductor = tuple(e for t in drum_song.tracks for e in t.events if e.meta_type in CONDUCTOR)
    title = b"Bass"
    bass = Part(drum_song.ppq, notes, (Event(0, bytes([0xFF, 0x03, len(title)]) + title), *events), end=spans[-1].end)
    atomic_write_bytes(args.out, write(Song(drum_song.ppq, 1, (Part(drum_song.ppq, (), conductor), bass))))
    print("\n".join(head))
    if found:
        print(f"chords from {given(Path(args.roots_from).name)}: {found}")
    if skipped := skipped_meters(drum_song):
        print(_views.meter_warning(skipped))
    print(f"seed {seed}")
    print(f"out : {given(args.out)}")
    return 0
