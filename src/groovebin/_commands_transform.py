"""`groovebin transform`: select notes, change them by operations and presets, write the file back."""

from __future__ import annotations

import argparse
import secrets
from pathlib import Path
from typing import cast

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_bytes

from . import _views
from ._files import read_song, refuse_overwrite, track_indices
from ._given import given
from .harmony import Scale, chart_text, scale_name
from .maps import note_map
from .midi import write
from .song import meter_map, skipped_keys, skipped_meters, skipped_tempos
from .timing import MeterMap
from .transforms import (PRESETS, THEORY, WHOLE_PART, PresetStep, Transformed, parse_select, parse_steps, reads_key,
                         refuse_follow_order, transform_song)


def _sources(result: Transformed, meters: MeterMap) -> list[str]:
    """The lines naming the key and the chords the steps read."""
    lines = []
    if result.key_from == "given":
        lines.append(f"key  {result.keys} (given)")
    elif result.key_from == "signatures":
        points = cast("list[tuple[int, Scale]]", result.keys)
        lines.append(f"key  {', '.join(f'{scale} from bar {meters.bar(t):g}' for t, scale in points)} "
                     "(the file's key signatures)")
    elif result.key_from == "estimated":
        lines.append(f"key  {scale_name(cast(Scale, result.keys).tonic)} (estimated)")
    if result.chart is not None:
        lines.append(f"chords  {_views.cells(result.chart)} (given)")
    elif result.chords is not None:
        lines.append(f"chords  {chart_text(result.chords, meters, result.bars)} (read from the notes)")
    return lines


def _signature_notes(result: Transformed) -> list[str]:
    """What a change-key left of the file's key signatures."""
    landed, lines = result.landed, list[str]()
    if landed is None:
        return lines
    if landed.kind not in ("major", "minor"):
        lines.append(f"key signatures left as they were: a file's key signature cannot say {landed.kind}")
    elif result.left:
        lines.append(f"{result.left} key signature(s) in other keys were left as they were: a change of mode does not "
                     "say where they go")
    if result.others and landed.kind in ("major", "minor"):
        lines.append(f"key signatures on track(s) {_views.joined([k + 1 for k in result.others])} were not changed: "
                     "transform those tracks too, or set them with `groovebin key --set`")
    return lines


def cmd_transform(args: argparse.Namespace) -> int:
    if args.presets:
        if (args.input or args.out or args.steps or args.select or args.track or args.force or args.seed != "0"
                or args.key or args.map or args.chords is not None or args.upper):
            raise InvalidInputError("--presets lists the presets and takes nothing else")
        print("\n".join(_views.presets(PRESETS)))
        return 0
    if not args.input or not args.out:
        raise InvalidInputError("transform takes IN.mid and -o OUT.mid (--presets alone lists the presets)")
    refuse_overwrite(args.out, args.input, force=args.force)
    song, name = read_song(args.input), given(Path(args.input).name)
    indices = track_indices(song, args.track, name)
    steps = parse_steps(args.steps or [], ppq=song.ppq)
    if not steps:
        raise InvalidInputError("transform needs at least one --op or --preset")
    ranges = parse_select(args.select, ppq=song.ppq, times=True) if args.select else {}
    presets = [s for s in steps if isinstance(s, PresetStep)]
    whole = [s.name for s in presets if s.name in WHOLE_PART]
    if ranges and whole:
        raise InvalidInputError(f"{whole[0]} takes the whole track; drop --select")
    theory = [s.name for s in presets if s.name in THEORY]
    sourced = [s.name for s in presets if reads_key(s)]
    kit = note_map(args.map) if args.map else None
    if kit is not None and kit.kind == "drums" and theory:
        raise InvalidInputError(f"{theory[0]} moves notes in a key, and {args.map} is a drum map: its notes name pieces")
    follows = [s.name for s in presets if s.name == "follow"]
    if kit is not None and kit.kind == "drums" and follows:
        raise InvalidInputError(f"follow moves notes onto chords, and {args.map} is a drum map: its notes name pieces")
    if args.upper and not follows:
        raise InvalidInputError("--upper is for follow: give --preset follow=CHART")
    if args.upper and follows and args.chords is None:
        raise InvalidInputError("--upper needs --chords: the chords cannot be read from notes above the bass")
    if args.upper and kit is not None and kit.kind == "bass":
        raise InvalidInputError(f"--upper says the notes are not the bass, and {args.map} is a bass map")
    if args.chords is not None and not follows:
        raise InvalidInputError("--chords is the chart follow reads: give --preset follow=CHART")
    refuse_follow_order(steps, key_given=args.key is not None)
    if args.key is not None and not sourced:
        raise InvalidInputError("--key goes unread: scale-quantize=KEY names its own key" if theory else
                                "--key is the key scale-quantize, diatonic and change-key read: give one of them")
    if args.seed == "random":
        seed = secrets.randbelow(2**32)
    elif not (args.seed.isascii() and args.seed.isdecimal()):
        raise InvalidInputError(f"--seed {args.seed!r}: 0 or more, or random")
    else:
        seed = int(args.seed)
    result = transform_song(song, steps, tracks=indices, select=ranges, key=args.key, chords=args.chords, bass_map=kit,
                            bass=not args.upper, seed=seed)
    lines = _sources(result, meter_map(song))
    for i, selected in result.tracks:
        part = result.song.tracks[i]
        lines.append(_views.transform_report(i + 1, part.name, selected, len(part.notes),
                                             [given(text) for _k, text in args.steps]))
    atomic_write_bytes(args.out, write(result.song))
    print("\n".join(lines))
    for line in _views.follow_lines(*result.kept, args.map):
        print(line)
    if ambiguous := sum(t.nested_ons for t in song.tracks):
        print(_views.ambiguous_warning(ambiguous))
    if result.nested:
        print(_views.nested_warning(result.nested))
    if orphans := sum(t.orphan_offs for t in song.tracks):
        print(_views.orphan_warning(orphans))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    if "time" in ranges and (skipped := skipped_tempos(song)):
        print(_views.tempo_warning(skipped))
    if result.key_from in ("signatures", "estimated") and (skipped := skipped_keys(song)):
        print(_views.key_warning(skipped))
    for line in _signature_notes(result):
        print(line)
    if args.seed == "random":
        print(f"seed {seed}")
    print(f"out : {given(args.out)}")
    return 0
