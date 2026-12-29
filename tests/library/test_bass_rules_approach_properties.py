"""Approach notes over generated charts with no rest in five registers: the usage page's sentences on them as
checks that run on every case."""

from itertools import pairwise

import pytest
from bass_cases import CASES, PPQ, WINDOW, case, line, run_ends, says, span_at

from groovebin.library import bass_rules
from groovebin.library.bass_rules import APPROACHES

UNRESTED = ("Am", "F", "C", "G", "E5", "D5", "C/G", "A5", "Bb", "Eb", "F#m", "G5/D", "D/F#", "Db")
REGISTERS = ((28, 50), (24, 45), (33, 52), (40, 64), (21, 33))


def fifth_by_the_rule(target, before, register):
    """The fifth's side the usage page gives: the one nearer the note before; when both are as near, the lower of
    those inside the register; None when that is outside the register."""
    below, above = target - 5, target + 7
    inside = [p for p in (below, above) if register[0] <= p <= register[1]]
    if abs(below - before) == abs(above - before):
        return inside[0] if inside else None
    nearer = below if abs(below - before) < abs(above - before) else above
    return nearer if nearer in inside else None


def approached(number, *, on=False):
    """A chart with no rest in a drawn register: the line with an approach before every change that can take one,
    beside the line with none; with ``on`` the snares are played too."""
    rng, spans, kicks, snares = case(number, UNRESTED)
    register = rng.choice(REGISTERS)
    led, plain = (line(spans, kicks, snares, number, on=on, approach=rate, register=register) for rate in (1, 0))
    return spans, register, led, plain


@pytest.mark.parametrize("number", CASES)
def test_an_approach_note_is_a_step_from_the_new_bass_note_or_its_fifth_on_the_side_nearer_the_note_before(number):
    spans, register, led, plain = approached(number)
    ticks = {n.tick for n in plain.notes}
    leads = [i for i, n in enumerate(led.notes) if n.tick not in ticks]
    assert led.approaches == len(leads), number
    for i in leads:
        before, lead, target = led.notes[i - 1], led.notes[i], led.notes[i + 1]
        change = span_at(spans, target.tick)
        assert i > 0 and change.start == target.tick and target.pitch % 12 == change.chord.lowest, (number, lead)
        assert register[0] <= lead.pitch <= register[1], (number, lead)
        assert lead.pitch - target.pitch in (-2, -1, 1, 2) or \
            lead.pitch == fifth_by_the_rule(target.pitch, before.pitch, register), (number, before, lead, target)


@pytest.mark.parametrize("interval", sorted(APPROACHES))
@pytest.mark.parametrize("number", range(200))
def test_a_drawn_approach_is_written_at_its_interval_or_left_out_where_that_is_outside_the_register(
        number, interval, monkeypatch):
    """Every change with no other note starting in the two sixteenths before it draws ``interval``: its approach is
    that far from the new bass note, the fifth on the side nearer the note before (on a tie, the lower of those inside
    the register), and is left out where that pitch is outside the register or its place within a 32nd after the
    start of the note before; where only one of its two places is, the drawn one decides. The five registers put the
    new bass note near both edges, so the pitch lands inside, on an edge and past one, and ties fall with both sides
    inside and with one."""
    monkeypatch.setattr(bass_rules, "APPROACHES", {interval: 1.0})
    spans, register, led, plain = approached(number)
    ticks = {n.tick for n in plain.notes}
    leads = [n for n in led.notes if n.tick not in ticks]
    assert led.approaches == len(leads), number
    changes = [s.start for a, s in pairwise(spans) if s.chord.lowest != a.chord.lowest]
    owners = [min(c for c in changes if c > n.tick) for n in leads]
    assert all(c - n.tick in (PPQ // 4, PPQ // 2) for n, c in zip(leads, owners, strict=True)), (number, leads)
    for change in changes:
        here = [n.pitch for n, c in zip(leads, owners, strict=True) if c == change]
        if any(change - PPQ // 2 <= n.tick < change for n in plain.notes):
            assert not here, (number, change, here)
            continue
        target = next(n for n in plain.notes if n.tick == change)
        before = max((n for n in plain.notes if n.tick < change), key=lambda n: n.tick)
        if interval == 7:
            pitch = fifth_by_the_rule(target.pitch, before.pitch, register)
        else:
            pitch = target.pitch + interval if register[0] <= target.pitch + interval <= register[1] else None
        clear = [p for p in (change - PPQ // 4, change - PPQ // 2) if p - before.tick > WINDOW]
        if pitch is None or not clear:
            assert here == [], (number, before, here, target)
        else:
            assert here in ([[pitch]] if len(clear) == 2 else [[pitch], []]), (number, before, here, target)


@pytest.mark.parametrize("number", CASES)
def test_every_note_but_an_approach_note_sits_in_the_octave_nearest_the_note_before_it(number):
    """Read with "the note just before", approach or not, this fails: a new bass note after a fifth above it
    would go up an octave."""
    _spans, register, led, plain = approached(number)
    ticks = {n.tick for n in plain.notes}
    kept = [n for n in led.notes if n.tick in ticks]
    for before, n in pairwise(kept):
        octaves = [p for p in range(register[0], register[1] + 1) if p % 12 == n.pitch % 12]
        assert abs(n.pitch - before.pitch) == min(abs(p - before.pitch) for p in octaves), (number, before, n)


@pytest.mark.parametrize("number", CASES)
def test_a_mute_keyswitch_is_never_the_note_before_and_moves_no_other_note(number):
    """Approach notes on, in every register: the line with keyswitches, keyswitches aside, is the line without them,
    so neither an approach's side nor a note's octave is taken from a keyswitch."""
    rng, spans, kicks, snares = case(number, UNRESTED)
    register = rng.choice(REGISTERS)
    plain = line(spans, kicks, snares, number, approach=1, register=register)
    muted = line(spans, kicks, snares, number, approach=1, register=register, mute=15)
    assert [n for n in muted.notes if n.pitch != 15] == list(plain.notes), number


@pytest.mark.parametrize("on", [False, True])
@pytest.mark.parametrize("number", CASES)
def test_no_approach_starts_within_a_32nd_after_the_start_of_the_note_before_it(number, on):
    """Kicks, and with ``on`` snares, are humanised up to 40 ticks around sixteenths and eighths, so a stroke just over two
    sixteenths before a change, a few ticks ahead of where an approach would go, comes up: a kick's note and a snare's
    are each the note before."""
    _spans, _register, led, plain = approached(number, on=on)
    ticks = {n.tick for n in plain.notes}
    for before, n in pairwise(led.notes):
        assert n.tick in ticks or n.tick - before.tick > WINDOW, (number, before, n)


@pytest.mark.parametrize("number", CASES)
def test_with_approach_notes_every_note_is_held_until_the_next_note_or_the_last_chords_end(number):
    """Charts with no rest and an approach before every change that takes one: a note before an approach is held until
    it, and the approach until its change, two quarter notes at most."""
    spans, _register, led, _plain = approached(number)
    ends = run_ends(spans)
    for n, after in zip(led.notes, [*led.notes[1:], None], strict=True):
        until = min([e for e in ends if e > n.tick] + ([] if after is None else [after.tick]))
        assert n.length == min(until - n.tick, 2 * PPQ), (number, n)


@pytest.mark.parametrize("number", CASES)
def test_approach_notes_leave_every_other_note_where_the_line_without_them_puts_it(number):
    _spans, _register, led, plain = approached(number)
    ticks = {n.tick for n in plain.notes}
    assert [(n.tick, n.pitch, n.velocity) for n in led.notes if n.tick in ticks] == \
        [(n.tick, n.pitch, n.velocity) for n in plain.notes], number


U, C, D = "docs/usage.md", "CHANGELOG.md", "bass_line"
FIFTH = ("The fifth goes a fourth below or a fifth above the new bass note, whichever is nearer the note before the "
         "approach, and when both are as near, the lower of those inside ")
LEFT_OUT = "An approach that would fall outside "
APPROACH_USAGE = ("with `--approach` percent likelihood (default 58.8, about the share of their changes led into this way), an "
                  "approach note one or two sixteenths before a change with no other note starting in the two "
                  "sixteenths before it.")
APPROACH_CHANGELOG = "`bass` by rules writes each approach note at its drawn interval from the new bass note."
APPROACH_SENTENCES = {   # the sentence, where it is, and a sentence it must share its list item with
    "the approach, usage": (APPROACH_USAGE, (U,)),
    "the approach, docstring": ("With probability ``approach`` (the measured rate by default) a change with no other "
                                "note starting in the two sixteenths before it gets an approach note, its interval from the new "
                                "bass note drawn at the measured rates (``APPROACHES``): a half or whole step below or "
                                "above, or the fifth.", (D,)),
    "the approach, CHANGELOG": (APPROACH_CHANGELOG, (C,)),
    "the rates": (f"Its interval from the new bass note is drawn in about the proportions they play them: a half step below "
                  f"{APPROACHES[-1]:g}, a whole step above {APPROACHES[2]:g}, a half step above {APPROACHES[1]:g}, a "
                  f"whole step below {APPROACHES[-2]:g}, the fifth {APPROACHES[7]:g}.", (U,), APPROACH_USAGE),
    "the fifth's side": (FIFTH + "`--low` to `--high`.", (U,), APPROACH_USAGE),
    "the fifth's side, CHANGELOG": (FIFTH + "`--low` to `--high`.", (C,), APPROACH_CHANGELOG),
    "the fifth's side, its docstring": (FIFTH + "``register``.", (D,)),
    "left out, usage": (LEFT_OUT + "`--low` to `--high`, or within a 32nd note after the start of the note before "
                        "it, is left out", (U,), APPROACH_USAGE),
    "left out, CHANGELOG": (LEFT_OUT + "`--low` to `--high`, or within a 32nd note after the start of the note "
                            "before it, is left out.", (C,), APPROACH_CHANGELOG),
    "left out, its docstring": (LEFT_OUT + "``register``, or within a 32nd after the start of the note before it, is "
                                "left out.", (D,)),
    "the octave after one": ("The new bass note takes the octave it would with no approach, so a line can sit an "
                             "octave or more from 0.10.0's after one.", (C,), APPROACH_CHANGELOG),
    "every note but an approach note": ("every note but an approach note in the octave nearest the note before it (an approach "
                         "note does not count as that note), inside `--low` to `--high`, and held until the next "
                         "note, a rest or the end of the last chord, two quarter notes at most", (U,)),
    "every note but an approach note, its docstring": ("Every note but an approach note takes the octave nearest the note before it "
                                        "(an approach note does not count as that note), inside ``register``, and "
                                        "lasts until the next note, a rest or the end of the last chord, two quarter "
                                        "notes at most.", (D,)),
}


@pytest.mark.parametrize(("sentence", "where"),
                         [(k, w) for k, (_t, places, *_b) in APPROACH_SENTENCES.items() for w in places])
def test_the_sentences_these_tests_check_are_the_ones_the_docs_give(sentence, where):
    text, _places, *beside = APPROACH_SENTENCES[sentence]
    assert says(where, text, *beside)
