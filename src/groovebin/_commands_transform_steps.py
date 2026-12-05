"""`groovebin transform`'s steps: --op and --preset in the order given, and the orders that cannot work."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from pw_foundation.exceptions import InvalidInputError

from .transforms import BY_NAME, THEORY, Keys, Operation, PresetValue, parse_operation, parse_value


@dataclass(frozen=True)
class OpsStep:
    """Consecutive --op flags, applied in one pass."""
    operations: tuple[Operation, ...]


@dataclass(frozen=True)
class PresetStep:
    """One --preset flag, its value parsed; its text as given names it in a refusal."""
    name: str
    value: PresetValue
    text: str


Step = OpsStep | PresetStep
MOVING = ("humanize", "reverse-position", "reverse-pitch", "half-speed", "double-speed", "swing", *THEORY)


def parse_steps(given: list[tuple[str, str]], ppq: int) -> list[Step]:
    """--op and --preset in order, consecutive --op flags grouped into one step."""
    out: list[Step] = []
    for kind, text in given:
        if kind == "op":
            op, sep, spec = text.partition(":")
            if not sep:
                raise InvalidInputError(f"--op {text!r}: OP:FIELD[=VALUE]")
            operation = parse_operation(op.strip(), spec, ppq=ppq)
            last = out[-1] if out else None
            if isinstance(last, OpsStep):
                out[-1] = OpsStep((*last.operations, operation))
            else:
                out.append(OpsStep((operation,)))
        else:
            name, sep, value = text.partition("=")
            if name.strip() not in BY_NAME:
                raise InvalidInputError(f"--preset {name.strip()!r}: no such preset; --presets lists them")
            preset = BY_NAME[name.strip()]
            try:
                out.append(PresetStep(preset.name, parse_value(preset, value if sep else None, ppq=ppq), text))
            except ValueError as e:
                if preset.name != "follow" or not sep:
                    raise
                raise InvalidInputError(f"{text!r}: {e}") from e
    return out


def refuse_follow_order(steps: list[Step], key_given: bool) -> None:
    """Refuse a follow after a step that moved the notes from where and as they were played over their chords, and a
    preset reading the notes' key after a follow moved them onto new chords."""
    moved: str | None = None
    followed = False
    for step in steps:
        if isinstance(step, OpsStep):
            moved = moved or next((f"{o.op}:{'position' if o.field == 'tick' else o.field}" for o in step.operations
                                   if o.field in ("tick", "pitch")), None)
            continue
        name, value = step.name, step.value
        if name == "follow" and moved:
            raise InvalidInputError(f"follow reads the chords the notes were played over, and {moved} has moved them: "
                                    "put follow first, or run it on the copy")
        if followed and not key_given and name in THEORY and not (name == "scale-quantize" and value is not None):
            raise InvalidInputError(f"{name} reads the key the notes were in before follow moved them onto new chords: "
                                    "name the key with --key")
        followed = followed or name == "follow"
        if name in MOVING and not (name == "humanize" and value is not None and cast(Sequence[float], value)[0] == 0):
            moved = moved or name


def refuse_moved_keys(steps: list[Step], keys: Keys | None) -> None:
    """Refuse a theory preset reading the file's changing keys after a speed change has moved the notes off them."""
    if not isinstance(keys, list) or len({scale for _t, scale in keys}) < 2:
        return
    moved = None
    for step in steps:
        name, value = (step.name, step.value) if isinstance(step, PresetStep) else (None, None)
        if name in ("half-speed", "double-speed"):
            moved = name
        elif moved and name in THEORY and not (name == "scale-quantize" and value is not None):
            raise InvalidInputError(f"{name} reads the file's key signatures at each note, and {moved} has moved the "
                                    f"notes off them: put {name} first, or run it on the {moved} copy")
        if name == "change-key":
            return
