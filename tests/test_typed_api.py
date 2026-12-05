"""The calls docs/api.md describes, as a caller writes them: pytest runs them and mypy reads them."""

from groovebin.events import Event, Note
from groovebin.harmony import chart, chart_spans
from groovebin.library.bass_rules import bass_line
from groovebin.song import Part, Song
from groovebin.timing import MeterMap
from groovebin.transforms import Operation, apply, apply_all, retimed, run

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


def test_a_list_band_runs_and_the_types_refuse_it() -> None:
    """Each ``type: ignore`` fails mypy, which warns on an unused one, once a list type-checks as the value."""
    part = Part(PPQ, NOTES)
    paired = apply_all(part, None, [Operation("velocity", "crescendo", (40, 120))])
    assert apply_all(part, None, [Operation("velocity", "crescendo", [40, 120])]) == paired  # type: ignore[arg-type]
    assert apply(part, None, field="velocity", op="crescendo", value=[40, 120]) == paired  # type: ignore[arg-type]


def test_a_bassline_takes_the_spans_of_a_chart_with_rests() -> None:
    spans = chart_spans(chart("| Am - | F |", rests=True), FOUR, 2)
    assert bass_line([(0, 100)], [], spans, PPQ, seed=1).notes


def test_retimed_moves_notes_events_or_both_from_a_list_or_a_tuple() -> None:
    both: list[Note | Event] = [*NOTES, Event(0, b"\xff\x03\x00")]
    moved: list[Note] = retimed(NOTES, lambda tick: tick + 10)
    assert [n.tick for n in moved] == [490, 10]
    assert [item.tick for item in retimed(both, lambda tick: tick + 10)] == [490, 10, 10]
    from_tuple: list[Note] = retimed(tuple(NOTES), lambda tick: tick + 10)
    assert [n.tick for n in from_tuple] == [490, 10]
