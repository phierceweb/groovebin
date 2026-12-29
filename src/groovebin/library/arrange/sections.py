"""A song's sections as typed text: each a name, a length in bars, and what its hands, crashes and fills do."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..index import MAX_BARS

NAMES = ("intro", "verse", "pre-chorus", "chorus", "bridge", "outro")
HANDS = ("closed", "slight", "open", "ride", "played")
OPENING = ("closed", "slight")
SIZES = ("small", "large")
KEYS = ("hands", "opens", "crashes", "crash-velocity", "fills")
MAX_CRASHES = 4
FILLS = ((4, "small"), (8, "large"))
_DEFAULTS: dict[str, tuple[str, int, float | None, tuple[tuple[int, str], ...] | None]] = {
    "verse": ("closed", 0, 0.125, FILLS), "pre-chorus": ("slight", 2, 0.25, FILLS), "chorus": ("ride", 0, 0.75, FILLS),
    "intro": ("played", 0, None, None), "bridge": ("played", 0, None, None), "outro": ("played", 0, None, None)}


@dataclass(frozen=True, slots=True)
class Section:
    """``crashes`` is how many a bar and None as played; ``fills`` is (every Nth bar, size) by N, empty for no fill at
    all and None as played; ``crash_velocity`` None takes the kick's or snare's under the crash. ``typed`` names the
    settings given in the text."""
    name: str
    bars: int
    hands: str = "played"
    opens: int = 0
    crashes: float | None = None
    crash_velocity: int | None = None
    fills: tuple[tuple[int, str], ...] | None = None
    typed: frozenset[str] = frozenset()


def _whole(text: str, what: str, low: int, high: int) -> int:
    if not re.fullmatch(r"\d{1,9}", text, re.ASCII) or not low <= int(text) <= high:
        raise ValueError(f"{what} {text!r}: a whole number, {low} to {high}")
    return int(text)


def _one_of(text: str, what: str, values: tuple[str, ...]) -> str:
    if text.lower() not in values:
        raise ValueError(f"{what} {text!r}: one of {', '.join(values)}")
    return text.lower()


def _crashes(text: str, where: str) -> float | None:
    if text.lower() == "played":
        return None
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", text, re.ASCII) or float(text) > MAX_CRASHES:
        raise ValueError(f"{where}: crashes {text!r}: how many a bar, 0 to {MAX_CRASHES}, or played")
    return float(text)


def _fills(text: str, where: str) -> tuple[tuple[int, str], ...] | None:
    if text.lower() in ("none", "played"):
        return () if text.lower() == "none" else None
    found: dict[int, str] = {}
    for item in text.split(","):
        every, colon, size = item.partition(":")
        if not colon or size.lower() not in SIZES or not re.fullmatch(r"\d{1,9}", every, re.ASCII) or not int(every):
            raise ValueError(f"{where}: fills {text!r}: N:small or N:large with a comma between, none or played")
        if int(every) in found:
            raise ValueError(f"{where}: fills {text!r} gives bar {int(every)} twice")
        found[int(every)] = size.lower()
    return tuple(sorted(found.items()))


def _section(text: str) -> Section:
    words = text.split()
    if not words:
        raise ValueError("an empty section: each is a name and its bars, such as verse 8, with | between them")
    name = _one_of(words[0], "section", NAMES)
    if len(words) < 2:
        raise ValueError(f"{name} has no length: give its bars, such as {name} 8")
    bars = _whole(words[1], f"{name}: bars", 1, MAX_BARS)
    given: dict[str, str] = {}
    for word in words[2:]:
        key, equals, value = word.partition("=")
        if not equals or key.lower() not in KEYS:
            raise ValueError(f"{name}: {word!r} is not a setting: {', '.join(f'{k}=' for k in KEYS)}")
        if key.lower() in given:
            raise ValueError(f"{name}: {key.lower()} is given twice")
        given[key.lower()] = value
    hands, opens, crashes, fills = _DEFAULTS[name]
    if "hands" in given:
        hands = _one_of(given["hands"], f"{name}: hands", HANDS)
    if "opens" in given:
        opens = _whole(given["opens"], f"{name}: opens", 0, MAX_BARS)
    if hands not in OPENING:
        if opens and "opens" in given:
            raise ValueError(f"{name}: opens={opens} opens a closed or slightly open hat: its hands are {hands}")
        opens = 0
    if "crashes" in given:
        crashes = _crashes(given["crashes"], name)
    velocity = None
    if "crash-velocity" in given:
        velocity = _whole(given["crash-velocity"], f"{name}: crash-velocity", 1, 127)
        if not crashes:
            raise ValueError(f"{name}: crash-velocity sets the crashes that crashes= writes, and here it writes none")
    if "fills" in given:
        fills = _fills(given["fills"], name)
    return Section(name, bars, hands, min(opens, bars), crashes, velocity, fills, frozenset(given))


def parse_sections(text: str) -> tuple[Section, ...]:
    """The sections ``text`` lays out, ``|`` between them: ``verse 8 | pre-chorus 8 opens=4 | chorus 16 crashes=1.5``.
    Any case; what a section does not set takes its name's default."""
    sections = tuple(_section(part) for part in text.split("|"))
    if (total := sum(s.bars for s in sections)) > MAX_BARS:
        raise ValueError(f"{total} bars of sections: {MAX_BARS} at most")
    return sections
