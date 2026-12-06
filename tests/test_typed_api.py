"""The calls docs/api.md describes, as a caller writes them: pytest runs them and mypy reads them."""

import inspect

from groovebin.events import Event, Note
from groovebin.harmony import chart, chart_spans, parse_key
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_rules import bass_line
from groovebin import transforms
from groovebin.song import Part, Song
from groovebin.timing import MeterMap
from groovebin.transforms import (Operation, apply, apply_all, apply_steps, parse_steps, refuse_follow_order, retimed,
                                  run, transform_song)

PPQ = 480
FOUR = MeterMap(PPQ, ((0, 4, 4),))
NOTES = [Note(480, 240, 1, 40, 90), Note(0, 240, 1, 45, 100)]


def test_a_part_and_a_song_are_built_from_lists() -> None:
    part = Part(PPQ, NOTES, [])
    assert [n.tick for n in part.notes] == [0, 480]
    assert Song(PPQ, 1, [part]).tracks == (part,)


def test_a_chart_without_rests_holds_chords_only_and_lays_spans() -> None:
    bars = chart("| Am | F G |")
    assert [c.root for cell in bars for c in cell] == [9, 5, 7]
    assert len(chart_spans(bars, FOUR, 2)) == 3


def test_operations_and_presets_take_their_values() -> None:
    part = Part(PPQ, NOTES)
    assert {n.velocity for n in apply_all(part, None, [Operation("velocity", "set", 64)]).notes} == {64}
    assert [n.velocity for n in run(part, None, "crescendo", (40, 120)).notes] == [40, 120]


def test_a_crescendo_operation_and_apply_take_a_pair() -> None:
    part = Part(PPQ, NOTES)
    assert [n.velocity for n in apply_all(part, None, [Operation("velocity", "crescendo", (40, 120))]).notes] == [40, 120]
    assert [n.velocity for n in apply(part, None, field="velocity", op="crescendo", value=(120, 40)).notes] == [120, 40]


def test_a_crescendo_operation_and_apply_take_a_list_of_two_as_the_pair() -> None:
    part = Part(PPQ, NOTES)
    paired = apply_all(part, None, [Operation("velocity", "crescendo", (40, 120))])
    assert apply_all(part, None, [Operation("velocity", "crescendo", [40, 120])]) == paired
    assert apply(part, None, field="velocity", op="crescendo", value=[40, 120]) == paired


def test_a_bassline_takes_the_spans_of_a_chart_with_rests() -> None:
    spans = chart_spans(chart("| Am - | F |", rests=True), FOUR, 2)
    assert bass_line([(0, 100)], [], spans, PPQ, seed=1).notes
    drums = [Note(0, 60, 10, 36, 100), Note(960, 60, 10, 38, 90)]
    by_rules = bass_by_rules(drums, drum_map="gm", meters=FOUR, chart=chart("| Am - | F |", rests=True), seed=1,
                             snares=True)
    assert by_rules.notes and by_rules.approaches == 0


def test_retimed_moves_notes_events_or_both_from_a_list_or_a_tuple() -> None:
    both: list[Note | Event] = [*NOTES, Event(0, b"\xff\x03\x00")]
    moved: list[Note] = retimed(NOTES, lambda tick: tick + 10)
    assert [n.tick for n in moved] == [490, 10]
    assert [item.tick for item in retimed(both, lambda tick: tick + 10)] == [490, 10, 10]
    from_tuple: list[Note] = retimed(tuple(NOTES), lambda tick: tick + 10)
    assert [n.tick for n in from_tuple] == [490, 10]


def test_a_transforms_steps_run_over_a_part_or_a_songs_tracks() -> None:
    steps = parse_steps([("op", "add:velocity=5"), ("preset", "change-key=D major")], ppq=PPQ)
    refuse_follow_order(steps, key_given=True)
    stepped = apply_steps(Part(PPQ, NOTES), steps, meters=FOUR, keys=parse_key("A minor"), start=1920)
    assert [n.velocity for n in stepped.part.notes] == [105, 95]
    done = transform_song(Song(PPQ, 1, [Part(PPQ, NOTES)]), steps, tracks=[0], key="A minor", seed=3)
    assert (done.tracks, done.key_from) == (((0, 2),), "given")


def test_a_function_in_transforms_given_no_seed_uses_0() -> None:
    """Read from the signatures of every name `transforms` exports, so a new one that takes a seed is held too."""
    seeds = {}
    for name in transforms.__all__:
        try:
            parameters = inspect.signature(getattr(transforms, name)).parameters
        except (TypeError, ValueError):
            continue
        if "seed" in parameters:
            seeds[name] = parameters["seed"].default
    assert seeds == dict.fromkeys(["run", "apply", "apply_all", "humanize", "apply_steps", "transform_song"], 0)
