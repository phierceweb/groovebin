"""What the arranger reads from each drum map."""

from __future__ import annotations

from dataclasses import replace

import pytest

from groovebin.events import Note
from groovebin.library.arrange import _kit as kits
from groovebin.library.arrange._kit import commonest, kit
from groovebin.maps import NAMES, drum_map


def test_addictive_drums_2_has_four_open_hats_and_every_family_apart():
    k = kit("addictive-drums-2")
    assert k.opens == (54, 55, 56, 57) and (k.closed_note, k.ride_note, k.crashes) == (49, 60, (77, 79))
    assert k.closed == {49, 50, 51, 52, 53} and k.pedal == {48, 59} and k.hats == {49, 50, 51, 52, 53, 54, 55, 56, 57, 58}
    assert k.toms == {65: 4, 66: 4, 67: 3, 68: 3, 69: 2, 70: 2, 71: 1, 72: 1}
    assert k.bells == {61, 85} and k.bell_note == 61 and (k.kick_note, k.snare_note, k.tom_notes) == (36, 38, (71, 69, 67, 65))
    assert k.ride == {45, 60, 61, 62, 84, 85, 86} and k.cymbals == {46, 77, 79, 81, 89, 91, 93}


@pytest.mark.parametrize(("name", "hats", "ride", "crashes"), [
    ("gm", (42, 46), 51, (49, 57)), ("drum-kit-designer", (42, 46), 51, (49, 57)), ("drum-kit-designer-brushes", (42, 46), 51, (49, 57))])
def test_a_kit_with_one_open_hat(name, hats, ride, crashes):
    k = kit(name)
    assert (k.closed_note, *k.opens) == hats and k.ride_note == ride and k.crashes == crashes


@pytest.mark.parametrize(("name", "toms"), [("gm", (50, 48, 45, 41)), ("drum-kit-designer", (48, 45, 41)), ("drum-kit-designer-brushes", (48, 45, 41))])
def test_a_kit_with_three_toms_or_four_and_one_bell(name, toms):
    k = kit(name)
    assert k.tom_notes == toms and (k.bells, k.bell_note) == ({53}, 53) and (k.kick_note, k.snare_note) == (36, 38)


def test_a_map_with_no_ride_bell_arranges_without(monkeypatch):
    gm = drum_map("gm")
    less = replace(gm, name="no bell", notes={n: row for n, row in gm.notes.items() if n != 53})
    monkeypatch.setattr(kits, "drum_map", {"no bell": less}.__getitem__)
    monkeypatch.setattr(kits, "families", lambda name: (frozenset({36}), frozenset({38})))
    assert (kit("no bell").bells, kit("no bell").bell_note) == (frozenset(), None)


def test_the_commonest_is_the_lowest_of_equals_and_none_of_none():
    notes = [Note(i, 60, 10, p, 90) for i, p in enumerate((38, 40, 40, 38, 36, 36, 36))]
    assert commonest(notes, {38, 40}) == 38 and commonest(notes, {36, 38, 40}) == 36 and commonest(notes, {41}) is None and commonest([], {38}) is None


@pytest.mark.parametrize("name", NAMES)
def test_every_map_tells_its_families_apart(name):
    k = kit(name)
    families = [k.kick, k.snare, k.pedal, k.hats, k.ride, k.cymbals, frozenset(k.toms)]
    assert all(families) and sum(map(len, families)) == len(frozenset().union(*families))
    assert k.closed < k.hats and set(k.opens) < k.hats and k.closed.isdisjoint(k.opens)
    assert k.bells < k.ride and k.bell_note in k.bells and len(k.tom_notes) == len(set(k.toms.values())) >= 3
    assert [k.toms[p] for p in k.tom_notes] == sorted(set(k.toms.values())) and k.kick_note in k.kick and k.snare_note in k.snare
    assert all(k.keeps_time(p) for p in k.hats | k.ride | k.cymbals) and not any(k.hand(p) for p in k.pedal | k.cymbals)


@pytest.mark.parametrize("term", ["hihat closed", "hihat open", "ride", "cymbal 1", "cymbal 2"])
def test_a_map_without_a_note_it_needs_is_refused_by_name(monkeypatch, term):
    gm = drum_map("gm")
    less = replace(gm, name="less", notes={n: row for n, row in gm.notes.items() if not (gm.term(n) or "").startswith(term)})
    monkeypatch.setattr(kits, "drum_map", {"less": less}.__getitem__)
    monkeypatch.setattr(kits, "families", lambda name: (frozenset({36}), frozenset({38})))
    with pytest.raises(ValueError, match=f"^less names no {term} to arrange with$"):
        kit("less")
