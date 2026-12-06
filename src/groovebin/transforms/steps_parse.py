"""A transform's steps from ``("op" | "preset", text)`` pairs in the order given, and the orders of steps that cannot
work. Refusals are worded for `groovebin transform`, which takes the pairs from ``--op`` and ``--preset``."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from ..harmony import Scale
from .presets import BY_NAME, THEORY, PresetValue, parse_value
from .select import Operation
from .select_parse import parse_operation
from .theory import Keys


@dataclass(frozen=True)
class OpsStep:
    """Consecutive operations, applied in one pass."""
    operations: tuple[Operation, ...]


@dataclass(frozen=True)
class PresetStep:
    """One preset, its value parsed; its text as given names it in a refusal."""
    name: str
    value: PresetValue
    text: str


Step = OpsStep | PresetStep
_MOVING = ("humanize", "reverse-position", "reverse-pitch", "half-speed", "double-speed", "swing", *THEORY)


def reads_key(step: Step) -> bool:
    """A theory preset that moves notes in the key they are in; scale-quantize with a key of its own reads none."""
    return (isinstance(step, PresetStep) and step.name in THEORY
            and not (step.name == "scale-quantize" and step.value is not None))


def parse_steps(given: Sequence[tuple[str, str]], *, ppq: int) -> list[Step]:
    """Operations (``"op"``, ``OP:FIELD[=VALUE]``) and presets (``"preset"``, ``NAME[=VALUE]``) in order, consecutive
    operations grouped into one step."""
    out: list[Step] = []
    for kind, text in given:
        if kind == "op":
            op, sep, spec = text.partition(":")
            if not sep:
                raise ValueError(f"--op {text!r}: OP:FIELD[=VALUE]")
            operation = parse_operation(op.strip(), spec, ppq=ppq)
            last = out[-1] if out else None
            if isinstance(last, OpsStep):
                out[-1] = OpsStep((*last.operations, operation))
            else:
                out.append(OpsStep((operation,)))
        else:
            name, sep, value = text.partition("=")
            if name.strip() not in BY_NAME:
                raise ValueError(f"--preset {name.strip()!r}: no such preset; --presets lists them")
            preset = BY_NAME[name.strip()]
            try:
                out.append(PresetStep(preset.name, parse_value(preset, value if sep else None, ppq=ppq), text))
            except ValueError as e:
                if preset.name != "follow" or not sep:
                    raise
                raise ValueError(f"{text!r}: {e}") from e
    return out


def refuse_follow_order(steps: Sequence[Step], *, key_given: bool) -> None:
    """Refuse a follow after a step that moved the notes from where and as they were played over their chords, and a
    preset reading the notes' key after a follow moved them onto new chords, unless the key is given."""
    moved: str | None = None
    followed = False
    for step in steps:
        if isinstance(step, OpsStep):
            moved = moved or next((f"{o.op}:{'position' if o.field == 'tick' else o.field}" for o in step.operations
                                   if o.field in ("tick", "pitch")), None)
            continue
        name, value = step.name, step.value
        if name == "follow" and moved:
            raise ValueError(f"follow reads the chords the notes were played over, and {moved} has moved them: put "
                             "follow first, or run it on the copy")
        if followed and not key_given and reads_key(step):
            raise ValueError(f"{name} reads the key the notes were in before follow moved them onto new chords: name "
                             "the key with --key")
        followed = followed or name == "follow"
        if name in _MOVING and not (name == "humanize" and value is not None and cast(Sequence[float], value)[0] == 0):
            moved = moved or name


def refuse_moved_keys(steps: Sequence[Step], keys: Keys | None) -> None:
    """Refuse a preset reading a file's changing keys after a speed change or a change-key has moved the notes off
    them. A change-key after a change-key is not refused: it reads the one key the first changed to."""
    if keys is None or isinstance(keys, Scale) or len({scale for _t, scale in keys}) < 2:
        return
    moved = None
    for step in steps:
        name = step.name if isinstance(step, PresetStep) else None
        if name in ("half-speed", "double-speed"):
            moved = moved if moved == "change-key" else name
        elif moved and reads_key(step) and not moved == name == "change-key":
            raise ValueError(f"{name} reads the file's key signatures at each note, and {moved} has moved the notes "
                             f"off them: put {name} first" + ("" if moved == "change-key" else
                                                               f", or run it on the {moved} copy"))
        if name == "change-key":
            moved = name
