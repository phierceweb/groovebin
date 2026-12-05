"""`groovebin transform`: select notes, change them by operations and presets, write the file back."""

from __future__ import annotations

import argparse
import random
import secrets
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import cast

from pw_foundation.exceptions import InvalidInputError
from pw_foundation.utils.io import atomic_write_bytes

from . import _views
from ._commands_transform_steps import OpsStep, PresetStep, parse_steps, refuse_follow_order, refuse_moved_keys
from ._files import read_song, refuse_overwrite, track_indices
from .harmony import (MODES, Chord, Scale, Span, chart, chart_text, from_signature, parse_key, roots, scale_name,
                      scale_of)
from .maps import note_map
from .midi import write
from .song import (KEY_SIGNATURE, Part, Song, key_map, key_signature, meter_map, nested_overlaps, skipped_keys,
                   skipped_meters, skipped_tempos, tempo_map)
from .transforms import (PRESETS, THEORY, WHOLE_PART, Keys, apply_all, follow, key_at, laid, parse_select,
                         position_ticks, run, select, time_ticks)


def _never(pitch: int) -> bool:
    return False


def _source(song: Song, indices: list[int], given: str | None, hold, meters) -> tuple[Keys, str, int | None]:
    """The key the notes are in, the report line naming it, and the estimated major tonic when it was estimated."""
    if given is not None:
        key = parse_key(given)
        return key, f"key  {key} (given)", None
    if (keys := key_map(song)).points:
        points = list(dict.fromkeys((t, from_signature(s, m)) for t, s, m in keys.points))
        named = ", ".join(f"{scale} from bar {meters.bar(t):g}" for t, scale in points)
        return points, f"key  {named} (the file's key signatures)", None
    major = scale_of(n for i in indices for n in song.tracks[i].notes if not hold(n.pitch))
    if major is None:
        raise InvalidInputError("no key to move notes in: the file has no key signature and too few pitch classes "
                                "to estimate one; give --key")
    return Scale(major), f"key  {scale_name(major)} (estimated)", major


def _chords(song: Song, indices: list[int], given: str | None, hold, meters, end: int) -> tuple[list[Span], str]:
    """The chords the notes were played over, and the report line naming them."""
    if given is not None:
        try:
            bars = chart(given)
            spans = laid(bars, meters, end)
        except ValueError as e:
            raise InvalidInputError(f"--chords: {e}") from e
        return spans, f"chords  {_views.cells(bars)} (given)"
    count = meters.bar_of(max(end - 1, 0))
    spans = roots((n for i in indices for n in song.tracks[i].notes if not hold(n.pitch)), meters, count)
    if not spans:
        raise InvalidInputError("no chords to read from the notes: give --chords")
    return spans, f"chords  {chart_text(spans, meters, count)} (read from the notes)"


def _in_mode(major: int, target: Scale) -> Scale:
    """An estimated key in ``target``'s mode: notes alone cannot tell C major from A minor."""
    if target.kind not in MODES:
        raise InvalidInputError(f"change-key to {target} needs the key the notes are in: give --key")
    return Scale((major + MODES[target.kind]) % 12, target.kind)


def _selected(part: Part, wanted: set[int] | None) -> frozenset[int] | None:
    """--select is read once, off the file; a step can reorder the notes, so a tag carries the selection into the
    next step where an index would not."""
    return None if wanted is None else frozenset(k for k, n in enumerate(part.notes) if n.tag in wanted)


def _unheld(part: Part, mask: frozenset[int] | None, hold) -> frozenset[int]:
    return frozenset(k for k in (range(len(part.notes)) if mask is None else mask) if not hold(part.notes[k].pitch))


def _landed(before: dict[object, int], part: Part, hold, map_name: str | None) -> None:
    """Refuse a step that moved a played note onto one of the bass map's keyswitches."""
    for n in part.notes:
        if not hold(before[n.tag]) and hold(n.pitch):
            raise InvalidInputError(f"note {before[n.tag]} would move to {n.pitch}, an {map_name} keyswitch: it would "
                                    "play an articulation, not a note")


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
    song, name = read_song(args.input), _views.given(Path(args.input).name)
    indices = track_indices(song, args.track, name)
    steps = parse_steps(args.steps or [], song.ppq)
    if not steps:
        raise InvalidInputError("transform needs at least one --op or --preset")
    ranges = parse_select(args.select, ppq=song.ppq, times=True) if args.select else {}
    presets = [s for s in steps if isinstance(s, PresetStep)]
    whole = [s.name for s in presets if s.name in WHOLE_PART]
    if ranges and whole:
        raise InvalidInputError(f"{whole[0]} takes the whole track; drop --select")
    theory = [s.name for s in presets if s.name in THEORY]
    sourced = [s.name for s in presets
               if s.name in THEORY and not (s.name == "scale-quantize" and s.value is not None)]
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
    refuse_follow_order(steps, args.key is not None)
    if args.key is not None and not sourced:
        raise InvalidInputError("--key goes unread: scale-quantize=KEY names its own key" if theory else
                                "--key is the key scale-quantize, diatonic and change-key read: give one of them")
    hold = kit.is_keyswitch if kit is not None and kit.kind == "bass" else _never
    if args.seed == "random":
        seed = secrets.randbelow(2**32)
    elif not (args.seed.isascii() and args.seed.isdecimal()):
        raise InvalidInputError(f"--seed {args.seed!r}: 0 or more, or random")
    else:
        seed = int(args.seed)
    rng, meters, tracks, lines = random.Random(seed), meter_map(song), list(song.tracks), []
    conditions = {f: r for f, r in ranges.items() if f not in ("tick", "time")}
    if "tick" in ranges:
        conditions["tick"] = position_ticks(ranges["tick"], meters)
    if "time" in ranges:
        conditions["tick"] = time_ticks(ranges["time"], tempo_map(song), ppq=song.ppq)
    ambiguous, nested = sum(t.nested_ons for t in song.tracks), 0
    keys, said, major = _source(song, indices, args.key, hold, meters) if sourced else (None, "", None)
    if sourced:
        lines.append(said)
        refuse_moved_keys(steps, keys)
    end = max((n.end for t in song.tracks for n in t.notes), default=0)
    chords, said = _chords(song, indices, args.chords, hold, meters, end) if follows else (None, "")
    if follows:
        lines.append(said)
    kept = [0, 0, 0, 0]
    register = kit.range if kit is not None and kit.kind == "bass" else None
    first = min((n.tick for i in indices for n in song.tracks[i].notes if not hold(n.pitch)), default=0)
    changed: list[Scale] = []
    for i in indices:
        part = replace(tracks[i], notes=tuple(replace(n, tag=k) for k, n in enumerate(tracks[i].notes)))
        wanted = set(select(part, **conditions)) if ranges else None
        selected = len(part.notes) if wanted is None else len(wanted)
        track_keys, track_major, track_chords = keys, major, chords
        for step in steps:
            before = {n.tag: n.pitch for n in part.notes}
            if isinstance(step, OpsStep):
                pitched = [o for o in step.operations if o.field == "pitch"] if hold is not _never else []
                if pitched:
                    part = apply_all(part, _unheld(part, _selected(part, wanted), hold), pitched, seed=rng, meters=meters)
                rest = [o for o in step.operations if o not in pitched]
                if rest:
                    part = apply_all(part, _selected(part, wanted), rest, seed=rng, meters=meters)
                _landed(before, part, hold, args.map)
                continue
            preset, value = step.name, step.value
            mask = _selected(part, wanted)
            if hold is not _never and preset == "reverse-pitch":
                mask = _unheld(part, mask, hold)
            if preset == "change-key":
                key = cast(Scale, value)
                source = _in_mode(track_major, key) if track_major is not None else key_at(cast(Keys, track_keys), first)
                part = run(part, mask, preset, key, seed=rng, meters=meters, keys=source, hold=hold, at=first)
                track_keys, track_major = key, None
                changed.append(key)
            elif preset == "follow":
                given = cast(Sequence[Sequence[Chord | None]], value)
                try:
                    target = laid(given, meters, end)
                except ValueError as e:
                    raise InvalidInputError(f"{step.text!r}: {e}") from e
                got = follow(part, mask, cast("list[Span]", track_chords), target, hold=hold, register=register,
                             bass=not args.upper)
                part, track_chords = got.part, target
                kept = [a + b for a, b in zip(kept, (got.anticipated, got.ringing, got.doubled, got.folded), strict=True)]
            else:
                part = run(part, mask, preset, value, seed=rng, meters=meters, keys=track_keys, hold=hold)
            _landed(before, part, hold, args.map)
        nested += len(nested_overlaps(part))
        tracks[i] = part
        lines.append(_views.transform_report(i + 1, part.name, selected, len(part.notes),
                                             [_views.given(text) for _k, text in args.steps]))
    atomic_write_bytes(args.out, write(replace(song, tracks=tuple(tracks))))
    print("\n".join(lines))
    for line in _views.follow_lines(kept[0], kept[1], kept[2], kept[3], args.map):
        print(line)
    if ambiguous:
        print(_views.ambiguous_warning(ambiguous))
    if nested:
        print(_views.nested_warning(nested))
    if orphans := sum(t.orphan_offs for t in song.tracks):
        print(_views.orphan_warning(orphans))
    if skipped := skipped_meters(song):
        print(_views.meter_warning(skipped))
    if "time" in ranges and (skipped := skipped_tempos(song)):
        print(_views.tempo_warning(skipped))
    if sourced and args.key is None and (skipped := skipped_keys(song)):
        print(_views.key_warning(skipped))
    if changed:
        landed, signed = changed[-1], key_map(song)
        base = signed.at(first) or (signed.points[0][1:] if signed.points else None)
        others = [k + 1 for k, t in enumerate(song.tracks)
                  if k not in indices and any(e.meta_type == KEY_SIGNATURE for e in t.events)]
        mode_change = base is not None and base[1] != (landed.kind == "minor")
        left: int = mode_change and sum(1 for i in indices for e in tracks[i].events if (found := key_signature(e))
                                        and e in song.tracks[i].events and from_signature(*found) != landed)
        if landed.kind not in ("major", "minor"):
            print(f"key signatures left as they were: a file's key signature cannot say {landed.kind}")
        elif left:
            print(f"{left} key signature(s) in other keys were left as they were: a change of mode does not say where "
                  "they go")
        if others and landed.kind in ("major", "minor"):
            print(f"key signatures on track(s) {_views.joined(others)} were not changed: transform those tracks too, "
                  "or set them with `groovebin key --set`")
    if args.seed == "random":
        print(f"seed {seed}")
    print(f"out : {_views.given(args.out)}")
    return 0
