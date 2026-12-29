"""What each section's hands play: its hi-hat or ride, and a hat that opens into the section after it."""

from __future__ import annotations

import statistics
from collections.abc import Iterable
from dataclasses import replace

from ...events import Note
from ._kit import Kit, commonest
from ._layout import Place
from .source import Beat
from ._stretch import EARLY, near

WIDE = 2            # of the four open hats, the one a section's open hat plays
RISE, WIDEST = 11, 12


def _single(notes: Iterable[Note]) -> list[Note]:
    """``notes`` in order, the louder of two on one tick at one pitch."""
    loudest: dict[tuple[int, int], Note] = {}
    for n in notes:
        same = loudest.get((n.tick, n.pitch))
        if same is None or n.velocity > same.velocity:
            loudest[n.tick, n.pitch] = n
    return [loudest[key] for key in sorted(loudest)]


def hand_note(hands: str, beat: Beat, kit: Kit) -> int:
    """The note a stroke becomes in a section whose hands are ``hands``: where they are as played, the beat's commonest
    hi-hat or ride, or the kit's ride when it has none."""
    return {"played": commonest(beat.notes, kit.hats | kit.ride) or kit.ride_note,
            "closed": commonest(beat.notes, kit.closed) or kit.closed_note, "slight": kit.opens[0],
            "open": kit.opens[min(WIDE, len(kit.opens) - 1)], "ride": kit.ride_note}[hands]


def opening(place: Place, beat: Beat) -> tuple[int, int] | None:
    """The ticks the section's hat opens over: its last ``opens`` bars of hat time, which end where a fill in its last
    bar starts. None where no hand stroke is left in them."""
    if not place.section.opens:
        return None
    end = next((f.start for f in place.fills if f.end == place.end), place.end)
    start = max(end - place.section.opens * beat.bar, place.start)
    return (start, end) if any(n.tick >= start - EARLY for n in place.hands) else None


def set_hands(place: Place, beat: Beat, kit: Kit) -> None:
    """Turn the section's hats and rides into its hand, a closed stroke under a closed hat and a ride stroke under a
    ride kept as they are. Where the section sets its crashes, the beat's own cymbals become hand strokes too, moved to
    the hands' middle velocity, and go where a hand stroke is within a 32nd."""
    hands, note = place.section.hands, hand_note(place.section.hands, beat, kit)
    kept = {"closed": kit.closed, "ride": kit.ride, "played": kit.hats | kit.ride}.get(hands, frozenset())
    own = place.hands
    place.bare = not own and not any(n.pitch in kit.cymbals for n in place.drums)
    place.hands = _single(n if n.pitch in kept else replace(n, pitch=note) for n in own)
    if place.section.crashes is not None:
        struck, added = [n.tick for n in place.hands], list[Note]()
        for n in place.drums:
            if n.pitch not in kit.cymbals or near(struck, n.tick, EARLY):
                continue
            if added and n.tick - added[-1].tick <= EARLY:
                added[-1] = replace(added[-1], velocity=max(added[-1].velocity, n.velocity))
            else:
                added.append(replace(n, pitch=note))
        shift = round(statistics.median(n.velocity for n in place.hands) - statistics.median(n.velocity for n in added)) if own and added else 0
        place.drums = [n for n in place.drums if n.pitch not in kit.cymbals]
        place.hands = _single((*place.hands, *(replace(n, velocity=min(max(n.velocity + shift, 1), 127)) for n in added)))


def lift_pedal(place: Place, beat: Beat, kit: Kit) -> None:
    """Leave out the pedal of a section whose hat is open, from where a closed one starts to open. It stays where the
    crashes have left no hand stroke to play open."""
    window = opening(place, beat)
    if place.section.hands in ("slight", "open") and place.hands:
        place.drums = [n for n in place.drums if n.pitch not in kit.pedal]
    elif window:
        place.drums = [n for n in place.drums if n.pitch not in kit.pedal or n.tick < window[0] - EARLY]


def open_up(place: Place, beat: Beat, kit: Kit) -> None:
    """Open the section's hat over `opening`'s ticks: through the open hats past its own in equal shares, its volume
    rising by 11 to the end and the widest of four by 12 more."""
    window = opening(place, beat)
    if window is None:
        return
    start, end = window
    steps = kit.opens[1:] if place.section.hands == "slight" else kit.opens
    hands = []
    for n in place.hands:
        if n.tick >= start - EARLY:
            through = max(n.tick - start, 0) / (end - start)
            pitch = steps[int(through * len(steps))] if steps else n.pitch
            wide = WIDEST if len(kit.opens) > 1 and pitch == kit.opens[-1] else 0
            n = replace(n, pitch=pitch, velocity=min(round(n.velocity + RISE * through) + wide, 127))
        hands.append(n)
    place.hands, place.steps = hands, len(steps)
