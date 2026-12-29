"""Terminal output for the arrange command."""

from __future__ import annotations

from ._given import given
from ._views import joined
from .library.arrange.arrange import Arranged
from .library.arrange._hands import opening
from .library.arrange._kit import kit
from .library.arrange._layout import Fill, Place
from .library.pattern import meter_text


def _fill(fill: Fill, first: int) -> str:
    where = f"bar {first + fill.bar - 1}"
    if fill.size is None:
        return f"{where} the beat's own"
    if fill.take is None:
        return f"{where} {fill.size} {fill.kind}"
    category = f" ({given(fill.take.category)})" if fill.take.category else ""
    return f"{where} {fill.size} {fill.take.id}{category}" + (" with a ride bell" if fill.kind == "bell" else "")


def _hands(place: Place, a: Arranged) -> str:
    section, k = place.section, kit(a.beat.map)
    if place.bare:
        return "no hi-hat, ride or cymbal stroke to set"
    words = f"hands {section.hands}"
    if opening(place, a.beat):
        words += f", opening over {'its' if section.opens == section.bars else 'the last'} {section.opens} bar(s)"
        words += f" through {place.steps} open hat(s)" if place.steps else ", in volume alone"
        if len(k.opens) == 1:
            words += f": {a.beat.map} has one"
    return words + (", volumes evened out" if place.evened else "")


def _section(place: Place, a: Arranged) -> str:
    first = place.start // a.beat.bar + 1
    crashes = "crashes as played" if place.section.crashes is None else f"{len(place.crashes)} of {place.asked} crash(es)"
    fills = ", ".join(_fill(f, first) for f in place.fills) or "none"
    line = f"  bars {first}-{first + place.section.bars - 1} {place.section.name}: {_hands(place, a)}; {crashes}; fills: {fills}"
    if place.missing:
        line += f"; none fits {joined(f'bar {first + bar - 1} ({size})' for bar, size in place.missing)}"
    return line


def _volumes(a: Arranged) -> str:
    if a.volumes == "played":
        return "volumes as played"
    if not a.flat:
        return "volumes: no drum is flat, so none is changed"
    drums = joined(a.flat)
    if a.lender is None:
        return f"volumes: {drums} flat, and no take to lend others" + ("" if a.indexed else " without an index")
    return f"volumes: {drums} flat, and lent those of pattern {a.lender}"


def arranged(a: Arranged) -> list[str]:
    """The beat and how it was laid, the seed, a line a section, the volumes, and what was left out."""
    tempo = "no tempo, read at 120 bpm" if a.beat.tempos.defaulted else f"{a.beat.bpm:g} bpm"
    laid = "played straight through" if a.straight else "started again at each section"
    lines = [f"{a.beat.name}: {a.beat.bars} bar(s), {tempo}, {laid}",
             f"seed {a.seed}: {a.bars} bar(s) of {meter_text(a.beat.sig)}, {len(a.notes)} note(s) in {a.beat.map}",
             *(_section(p, a) for p in a.places), f"  {_volumes(a)}"]
    if not a.indexed and any(p.missing for p in a.places):
        lines.append("  no pattern library index, so no fills: `groovebin index` builds one")
    if a.left_out:
        lines.append(f"  {a.left_out} note(s) of the beat left out: "
                     + (f"past bar {a.bars}" if a.straight else "the hit it ends on"))
    if a.beat.events:
        lines.append(f"  {a.beat.events} controller or other message(s) of the beat not carried over")
    return lines
