"""What a bassline by rules never does, over generated charts with rests in three meters: the rules' promises as
checks that run on every case, not on the few a test names."""

import random
from itertools import pairwise

import pytest
from bass_cases import CASES, PPQ, WINDOW, after_rests, case, line, run_ends, run_start, span_at

from groovebin.harmony import Span, parse_chord
from groovebin.library import bass_rules
from groovebin.library.bass_rules import APPROACH_RATE, bass_line


def rested(spans):
    return bool(after_rests(spans))


@pytest.mark.parametrize("number", CASES)
def test_no_note_starts_or_rings_in_a_rest_or_past_the_last_chord(number):
    """Bass notes and, where the snares are not played, mute keyswitches."""
    rng, spans, kicks, snares = case(number)
    on, root_only, push = rng.random() < 0.5, rng.random() < 0.5, rng.random() < 0.5
    mute = 15 if not on and rng.random() < 0.5 else None
    got = line(spans, kicks, snares, number, on=on, root_only=root_only, push=push, mute=mute)
    for n in got.notes:
        inside = span_at(spans, n.tick)
        assert inside is not None and n.tick >= 0 and n.length >= 1, (number, n)
        end = inside.end
        for s in spans:
            end = s.end if s.start == end else end
        assert n.tick + n.length <= end, (number, n)


@pytest.mark.parametrize("number", CASES)
def test_chords_in_any_order_give_the_line_they_give_in_order(number):
    """The chords shuffled, rests and every option drawn: the same notes, or the same refusal."""
    rng, spans, kicks, snares = case(number)
    on = rng.random() < 0.5
    options = dict(on=on, root_only=rng.random() < 0.5, push=rng.random() < 0.5, approach=rng.choice((None, 0, 1)),
                   mute=None if on else rng.choice((None, 15)))

    def written(chords):
        try:
            return line(chords, kicks, snares, number, **options).notes
        except ValueError as e:
            return str(e)

    assert written(rng.sample(spans, len(spans))) == written(spans), number


@pytest.mark.parametrize("number", CASES)
def test_a_keyswitch_keeps_its_length_unless_the_next_keyswitch_a_rest_or_the_last_chord_comes_first(number):
    """Snares 1, 9, 10 and 11 ticks before each end of a run of chords (a rest or the last chord's end) and 5 before
    each chord's start, so keyswitches land on, inside and past the cut, and 1 to 9 ticks apart; and before each note,
    one exactly a 32nd early, which gets no keyswitch, and one 5 ticks before that, whose keyswitch runs on past it."""
    rng, spans, kicks, snares = case(number)
    options = dict(root_only=rng.random() < 0.5, push=rng.random() < 0.5)
    ends, last = set(), None
    for s in spans:
        if last is not None and s.start != last:
            ends.add(last)
        last = s.end
    ends.add(last)
    notes = line(spans, kicks, snares, number, **options).notes
    extra = [t - d for t in ends for d in (1, 9, 10, 11)] + [s.start - 5 for s in spans]
    extra += [n.tick - WINDOW - d for n in notes for d in (0, 5)]
    got = line(spans, kicks, [*snares, *((t, 90) for t in extra if t >= 0)], number, mute=15, **options)
    keyswitches = [n for n in got.notes if n.pitch == 15]
    for i, n in enumerate(keyswitches):
        cuts = [n.tick + bass_rules.MUTE_LENGTH, min(t for t in ends if t > n.tick)]
        assert n.tick + n.length == min(cuts + [k.tick for k in keyswitches[i + 1:i + 2]]), (number, n)


@pytest.mark.parametrize("number", CASES)
def test_every_note_is_held_until_the_next_note_a_rest_or_the_last_chords_end_two_quarter_notes_at_most(number):
    """Every option drawn, approach notes where the chart takes them; a keyswitch is not a note here."""
    rng, spans, kicks, snares = case(number)
    on, root_only, push = rng.random() < 0.5, rng.random() < 0.5, rng.random() < 0.5
    approach = 1 if not (root_only or push or rested(spans)) and rng.random() < 0.5 else 0
    got = line(spans, kicks, snares, number, on=on, root_only=root_only, push=push, approach=approach,
               mute=None if on else 15)
    notes, ends = [n for n in got.notes if n.pitch != 15], run_ends(spans)
    for n, after in zip(notes, [*notes[1:], None], strict=True):
        until = min([e for e in ends if e > n.tick] + ([] if after is None else [after.tick]))
        assert n.length == min(until - n.tick, 2 * PPQ), (number, n)


@pytest.mark.parametrize("number", CASES)
def test_a_keyswitch_lands_on_every_snare_inside_the_chords_with_no_note_of_the_line_within_a_32nd(number):
    """Snares 120 and 121 ticks either side of every note, so the 32nd's edge is reached, and snares in rests."""
    rng, spans, kicks, snares = case(number)
    options = dict(root_only=rng.random() < 0.5, push=rng.random() < 0.5)
    plain = line(spans, kicks, snares, number, **options).notes
    near = [(n.tick + d, 90) for n in plain for d in (-121, -120, 120, 121) if n.tick + d >= 0]
    got = line(spans, kicks, [*snares, *near], number, mute=15, **options)
    notes = [n for n in got.notes if n.pitch != 15]
    want = sorted({t for t, _v in [*snares, *near] if any(s.start <= t < s.end for s in spans)
                   and not any(abs(n.tick - t) <= WINDOW for n in notes)})
    assert [n.tick for n in got.notes if n.pitch == 15] == want, number


@pytest.mark.parametrize("number", CASES)
def test_with_roots_only_every_note_is_its_chords_bass_note(number):
    rng, spans, kicks, snares = case(number)
    got = line(spans, kicks, snares, number, on=rng.random() < 0.5, root_only=True)
    assert all(n.pitch % 12 == span_at(spans, n.tick).chord.lowest for n in got.notes), number


@pytest.mark.parametrize("number", CASES)
def test_the_first_note_after_a_rest_is_its_chords_bass_note_on_a_stroke(number):
    rng, spans, kicks, snares = case(number)
    on = rng.random() < 0.5
    got = line(spans, kicks, snares, number, on=on, root_only=rng.random() < 0.5, push=rng.random() < 0.5)
    played = [*kicks, *(snares if on else [])]
    for s in after_rests(spans):
        first = min((n for n in got.notes if n.tick >= s.start and run_start(spans, n.tick) == s.start),
                    key=lambda n: n.tick, default=None)
        if first is None:
            continue
        here = span_at(spans, first.tick)
        if here.chord.lowest == s.chord.lowest and all(b.chord.lowest == s.chord.lowest for b in spans
                                                        if s.start <= b.start <= here.start):
            assert first.pitch % 12 == s.chord.lowest, (number, first)
            assert any(abs(first.tick - t) <= WINDOW for t, _v in played), (number, first)


@pytest.mark.parametrize("number", CASES)
def test_a_push_changes_pitches_and_drops_only_a_changes_own_note(number):
    rng, spans, kicks, snares = case(number)
    options = dict(on=rng.random() < 0.5, root_only=rng.random() < 0.5, approach=0)
    plain = line(spans, kicks, snares, number, **options).notes
    pushed = line(spans, kicks, snares, number, push=True, **options).notes
    assert {n.tick for n in pushed} <= {n.tick for n in plain}, number
    assert {n.tick for n in plain} - {n.tick for n in pushed} <= {s.start for s in spans}, number
    assert {(n.tick, n.velocity) for n in pushed} <= {(n.tick, n.velocity) for n in plain}, number


@pytest.mark.parametrize("number", CASES)
def test_a_pushed_note_plays_the_next_change_of_its_own_stretch_of_chords(number):
    rng, spans, kicks, snares = case(number)
    got = line(spans, kicks, snares, number, on=rng.random() < 0.5, root_only=True, push=True)
    for n in got.notes:
        own = span_at(spans, n.tick)
        if n.pitch % 12 != own.chord.lowest:
            change = next(s for s in spans if s.start > n.tick and s.chord.lowest != own.chord.lowest)
            assert change.chord.lowest == n.pitch % 12, (number, n)
            assert run_start(spans, change.start) == run_start(spans, n.tick), (number, n)
            assert change.start - n.tick <= PPQ // 2 + WINDOW, (number, n)


@pytest.mark.parametrize("number", CASES)
def test_approach_notes_never_meet_a_push_or_a_rest(number):
    rng, spans, kicks, snares = case(number)
    options = dict(push=rng.random() < 0.4, root_only=rng.random() < 0.4)
    if options["push"] or options["root_only"] or rested(spans):
        assert line(spans, kicks, snares, number, **options).approaches == 0, number
        with pytest.raises(ValueError, match="approach notes are not written"):
            line(spans, kicks, snares, number, approach=rng.choice((0.588, 1)), **options)
    else:
        assert line(spans, kicks, snares, number).notes == line(spans, kicks, snares, number, approach=APPROACH_RATE).notes


@pytest.mark.parametrize("number", CASES)
def test_pushes_counts_the_notes_a_push_re_pitched(number):
    rng, spans, kicks, snares = case(number)
    options = dict(on=rng.random() < 0.5, root_only=rng.random() < 0.5, approach=0)
    plain = {n.tick: n.pitch % 12 for n in line(spans, kicks, snares, number, **options).notes}
    pushed = line(spans, kicks, snares, number, push=True, **options)
    assert pushed.pushes == sum(1 for n in pushed.notes if plain[n.tick] != n.pitch % 12), number


def tight(number):
    """Two to six chords laid by hand, each lasting a tick, a 32nd less a tick, a 32nd, a 32nd and a tick or longer,
    some with a rest after, at PPQs where a 32nd is a whole number of ticks (96, 960) and where it is not (100); with
    repeated chords and slash chords, so a neighbour can keep the bass note or change it."""
    rng = random.Random(number)
    ppq = rng.choice((96, 100, 960))
    window = ppq // 8
    spans, tick = [], rng.choice((0, 0, 0, window))
    for _ in range(rng.randint(2, 6)):
        length = rng.choice((1, window - 1, window, window + 1, 2 * window, ppq // 2, ppq))
        spans.append(Span(tick, tick + length, parse_chord(rng.choice(("Am", "Am7", "F", "C", "C/E", "G")))))
        tick += length + (rng.choice((1, window, ppq)) if rng.random() < 0.2 else 0)
    return spans, ppq, [(rng.randrange(tick), rng.randint(60, 120)) for _ in range(rng.randint(0, 6))]


@pytest.mark.parametrize("number", range(400))
def test_chords_starting_a_32nd_or_less_apart_are_refused_and_other_charts_get_their_notes(number):
    """Refused exactly where two chords start a 32nd note or less apart, naming the first two. Any other chart starts
    no note outside its chords and lets none ring into a rest, and has the chord's bass note on the first beat and on
    every change that does not follow a rest, at the highest approach rate the chart allows."""
    spans, ppq, kicks = tight(number)
    rests = spans[0].start != 0 or any(a.end != b.start for a, b in pairwise(spans))
    close = [(a.start, b.start) for a, b in pairwise(spans) if b.start - a.start <= ppq / 8]
    if close:
        with pytest.raises(ValueError, match=rf"^chords at ticks {close[0][0]} and {close[0][1]}: chords start more "
                                             r"than a 32nd note apart$"):
            bass_line(kicks, [], spans, ppq, seed=number, approach=0 if rests else 1)
        return
    line = bass_line(kicks, [], spans, ppq, seed=number, approach=0 if rests else 1)
    for n in line.notes:
        end = next((s.end for s in spans if s.start <= n.tick < s.end), None)
        assert end is not None, (number, n)
        for s in spans:
            end = s.end if s.start == end else end
        assert n.tick + n.length <= end, (number, n)
    for before, s in zip([None, *spans], spans, strict=False):
        if (s.start == 0) if before is None else (before.end == s.start and before.chord.lowest != s.chord.lowest):
            assert any(n.tick == s.start and n.pitch % 12 == s.chord.lowest for n in line.notes), (number, s)
