"""Logic's Transform window presets, and a few of ours, by name: what a preset's value means, the
operations it expands to (`operations`) and `run` to apply one. Half and double speed, and swing,
take the whole part; the rest take a selection."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from ..harmony import Chord, Scale, Span, chart, parse_key
from ..song import Part
from ..timing import MeterMap
from .edits import Mask, PartWording, grid_ticks, masked, note_lengths, note_value, stretch, swing
from .follow import follow, laid
from .select import Operation, apply_all, humanize, velocity_band
from .select_parse import number, tick_value, whole_number
from .theory import Hold, Keys, change_key, diatonic, scale_quantize

PresetValue = float | Sequence[float] | Keys | Sequence[Sequence[Chord | None]] | None


@dataclass(frozen=True)
class Preset:
    name: str
    takes: str                   # none | int | int? | float | ticks | lo..hi | percent | swing | humanize | key? | steps | key | chart
    default: int | float | tuple[int | float, ...] | None   # the value when none is given; None with a value kind means required
    about: str


PRESETS = (
    Preset("humanize", "humanize", (10, 8, 5), "each note's position, velocity and length moved at random"),
    Preset("fixed-velocity", "int", None, "every selected note at one velocity"),
    Preset("velocity-limit", "lo..hi", (20, 110), "velocities held inside LO..HI"),
    Preset("random-velocity", "int", 20, "each velocity moved by up to ±N"),
    Preset("crescendo", "lo..hi", (40, 120), "velocities ramped from LO at the first selected note to HI at the last"),
    Preset("reverse-position", "none", None, "the selected notes' positions mirrored, first for last"),
    Preset("reverse-pitch", "int?", None, "pitches mirrored around a pivot note; without one, around the selection's lowest and highest"),
    Preset("exp-velocity", "float", 1.5, "velocities through a power curve; above 1 softens the middle, below 1 lifts it"),
    Preset("fixed-length", "ticks", None, "every selected note one length, in ticks or a note value"),
    Preset("max-length", "ticks", None, "notes longer than the length cut to it"),
    Preset("min-length", "ticks", None, "notes shorter than the length stretched to it"),
    Preset("half-speed", "none", None, "every position and length doubled — the whole track, events too"),
    Preset("double-speed", "none", None, "every position and length halved — the whole track, events too"),
    Preset("legato", "percent", 100.0, "each note lasts PERCENT of the way to the next note's start (100 touches it)"),
    Preset("staccato", "percent", 50.0, "each note's length times PERCENT"),
    Preset("swing", "swing", (0.58, 16), "notes on the grid, every second line late: PERCENT[:1/N] (50% is straight, 1/16 the default grid)"),
    Preset("scale-quantize", "key?", None, "notes outside the key moved to the nearer scale note, down on a tie; "
           "KEY such as A minor, else the notes' own key"),
    Preset("diatonic", "steps", None, "notes moved N steps along the key's scale; a note outside it keeps its offset"),
    Preset("change-key", "key", None, "every note to its degree in KEY, the shorter way — the whole track, key "
           "signatures too"),
    Preset("follow", "chart", None, "notes moved onto CHART's chords, each by its place in the chord it was played "
           "over: --chords, else the chords read from the notes"),
)
BY_NAME = {p.name: p for p in PRESETS}
WHOLE_PART = ("half-speed", "double-speed", "swing", "change-key")
THEORY = ("scale-quantize", "diatonic", "change-key")
STRAIGHT_SWING = "swing takes a straight grid such as 1/16, not a triplet or dotted one"
HUMANIZE_KEYS = ("pos", "vel", "len")


def _percent(text: str) -> float:
    value = number(text.strip().removesuffix("%"))
    if value < 0:
        raise ValueError(f"{text.strip()!r} is not a percentage of 0 or more")
    return value


def _humanize(text: str, ppq: int, default: tuple[int, int, int]) -> tuple[int, int, int]:
    got = dict(zip(HUMANIZE_KEYS, default, strict=True))
    for item in text.split(","):
        key, sep, value = item.partition("=")
        key = key.strip()
        if not sep or key not in HUMANIZE_KEYS:
            raise ValueError(f"humanize takes pos=TICKS,vel=N,len=TICKS, not {item.strip()!r}")
        got[key] = whole_number(value) if key == "vel" else tick_value(value, ppq)
    return got["pos"], got["vel"], got["len"]


def parse_value(preset: Preset, text: str | None, *, ppq: int) -> PresetValue:
    """The preset's value from the command line, or its default; one that needs a value and gets none is refused."""
    if preset.takes == "none":
        if text is not None:
            raise ValueError(f"{preset.name} takes no value")
        return None
    if text is None:
        if preset.default is None and preset.takes not in ("int?", "key?"):
            raise ValueError(f"{preset.name} needs a value: {preset.name}=VALUE")
        return preset.default
    if preset.takes in ("key", "key?"):
        return parse_key(text)
    if preset.takes == "steps":
        return whole_number(text)
    if preset.takes == "chart":
        return chart(text)
    if preset.takes in ("int", "int?"):
        return whole_number(text)
    if preset.takes == "float":
        return number(text)
    if preset.takes == "ticks":
        return tick_value(text, ppq)
    if preset.takes == "lo..hi":
        lo, dots, hi = text.partition("..")
        if not dots:
            raise ValueError(f"{preset.name} takes LO..HI")
        return velocity_band((whole_number(lo), whole_number(hi)))
    if preset.takes == "percent":
        return _percent(text)
    if preset.takes == "swing":
        amount, _, grid = text.partition(":")
        value = _percent(amount) / 100
        if not grid:
            return value, cast(tuple[float, int], preset.default)[1]
        den, triplet, dotted = note_value(grid if grid.strip().startswith("1/") else f"1/{grid.strip()}")
        if triplet or dotted:
            raise ValueError(STRAIGHT_SWING)
        grid_ticks(den, ppq)
        return value, den
    return _humanize(text, ppq, cast(tuple[int, int, int], preset.default))


def operations(name: str, value: PresetValue = None) -> list[Operation]:
    """The operations a preset expands to; one that is not built from operations (`WHOLE_PART`, legato,
    staccato) is refused."""
    number = cast("float | None", value)   # by the preset's kind; `apply_all` refuses a value of another
    if name == "humanize":
        if not (isinstance(value, (tuple, list)) and len(value) == 3):
            raise ValueError(f"humanize takes (position, velocity, length) ticks, not {value!r}")
        pos, vel, length = cast(Sequence[float], value)
        return [Operation(f, "random", v) for f, v in (("tick", pos), ("velocity", vel), ("length", length)) if v]
    if name == "fixed-velocity":
        return [Operation("velocity", "set", number)]
    if name == "velocity-limit":
        band = velocity_band(value)
        if band[1] < band[0]:
            raise ValueError(f"a velocity band of {band[0]}..{band[1]} runs backwards")
        return [Operation("velocity", "min", band[0]), Operation("velocity", "max", band[1])]
    if name == "random-velocity":
        return [Operation("velocity", "random", number)]
    if name == "crescendo":
        return [Operation("velocity", "crescendo", velocity_band(value))]
    if name == "reverse-position":
        return [Operation("tick", "reverse")]
    if name == "reverse-pitch":
        if number is not None and not 0 <= number <= 127:
            raise ValueError(f"a reverse-pitch pivot of {number} is not a note number 0-127")
        return [Operation("pitch", "reverse")] if number is None else [Operation("pitch", "flip", number)]
    if name == "exp-velocity":
        return [Operation("velocity", "exp", number)]
    if name in ("fixed-length", "max-length", "min-length"):
        return [Operation("length", {"fixed-length": "set", "max-length": "max", "min-length": "min"}[name], number)]
    if name in BY_NAME:
        raise ValueError(f"{name} is not built from operations")
    raise ValueError(f"no preset {name!r}: {', '.join(BY_NAME)}")


def run(part: Part, mask: Mask | None, name: str, value: PresetValue = None, *, seed: int | random.Random = 0,
        meters: MeterMap | None = None, start: int = 0, keys: Keys | None = None, hold: Hold | None = None,
        at: int | None = None, chords: Sequence[Span] | None = None) -> Part:
    """Preset ``name`` on the selected notes (every note when ``mask`` is None); a `WHOLE_PART` preset
    takes the whole part and refuses a mask; swing needs ``meters`` and the part's ``start`` on them; the theory
    presets read the notes' key from ``keys`` — key points on the song's timeline, from ``start`` — or scale-quantize
    from its own value, never move a ``hold`` pitch, and change-key reads its source at part tick ``at``; follow moves
    the notes from ``chords``, spans on the song's timeline, onto its chart laid over ``meters``."""
    if name not in BY_NAME:
        raise ValueError(f"no preset {name!r}: {', '.join(BY_NAME)}")
    if name in WHOLE_PART and mask is not None:
        raise PartWording(f"{name} takes the whole part; it has no selection")
    if name in THEORY:
        if start and keys is not None and not isinstance(keys, Scale):
            keys = [(t - start, scale) for t, scale in keys]
        return _theory(part, mask, name, value, keys, hold or (lambda pitch: False), at)
    if name == "follow":
        if value is None:
            raise ValueError("follow needs a value: follow=VALUE")
        if meters is None or chords is None:
            raise ValueError("follow needs a meter map and the chords the notes were played over")
        end = start + max((n.end for n in part.notes), default=0)
        source, target = ([Span(s.start - start, s.end - start, s.chord) for s in spans]
                          for spans in (chords, laid(cast(Sequence[Sequence[Chord | None]], value), meters, end)))
        return follow(part, mask, source, target, hold=hold or (lambda pitch: False)).part
    if name == "half-speed":
        return stretch(part, 2.0)
    if name == "double-speed":
        return stretch(part, 0.5)
    if name == "swing":
        if meters is None:
            raise ValueError("swing needs a meter map")
        amount, den, *triplet = cast("tuple[float, int, *tuple[bool, ...]]",
                                     value if value is not None else BY_NAME[name].default)
        if triplet and triplet[0]:
            raise ValueError(STRAIGHT_SWING)
        return swing(part, grid_ticks(den, part.ppq), amount, meters, start=start)
    if name == "legato":
        return note_lengths(part, mask, legato=(100.0 if value is None else cast(float, value)) / 100)
    if name == "staccato":
        return note_lengths(part, mask, percent=50.0 if value is None else cast(float, value))
    if name == "humanize":
        pos, vel, length = cast("tuple[int, int, int]", value if value is not None else BY_NAME[name].default)
        return humanize(part, mask, position=pos, velocity=vel, length=length, seed=seed)
    chosen = frozenset(masked(part, mask))
    return apply_all(part, chosen, operations(name, BY_NAME[name].default if value is None else value), seed=seed,
                     meters=meters, start=start)


def _theory(part: Part, mask: Mask | None, name: str, value: PresetValue, keys: Keys | None, hold: Hold,
            at: int | None) -> Part:
    def known() -> Keys:
        if keys is None:
            raise ValueError(f"{name} needs the key the notes are in")
        return keys

    if name == "scale-quantize":
        return scale_quantize(part, mask, cast(Keys, value) if value is not None else known(), hold=hold)
    if value is None:
        raise ValueError(f"{name} needs a value: {name}=VALUE")
    if name == "diatonic":
        return diatonic(part, mask, cast(int, value), known(), hold=hold)
    return change_key(part, known(), cast(Scale, value), hold=hold, at=at)
