"""The calls docs/api.md describes, as a caller writes them: pytest runs them and mypy reads them."""

import inspect
from functools import partial

from groovebin.events import Event, Note
from groovebin.harmony import chart, chart_spans, parse_key
from groovebin.library.arrange.arrange import arrange, arranged_song
from groovebin.library.arrange.sections import parse_sections
from groovebin.library.arrange.source import file_beat
from groovebin.library.bass_drums import bass_by_rules, bass_register
from groovebin.library.bass_rules import bass_line
from groovebin.library.bass_toms import follow_toms, tom_fills
from groovebin.library.beat import beats, fits_tempo, is_beat
from groovebin.library.generate import Bar, Phrase, Pool, phrase
from groovebin.library.riff import Fit, beats_or_refuse, fit, laid, parse_lane, pick_riff, riff_bars, sixteenth, tempo_tie
from groovebin.library.riff_kick import RiffKick, Strum, firmed, kick_phrase, riff_kicks, riff_strums
from groovebin.maps import note_map
from groovebin import transforms
from groovebin.compare import Changed, Difference, TrackDifference, compare
from groovebin.song import Part, Song
from groovebin.timing import MeterMap, TempoMap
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


def test_a_run_is_laid_over_a_line_with_the_spans_and_the_chart_it_was_written_for() -> None:
    drums = [Note(0, 60, 10, 36, 100), *(Note(s * 120, 60, 10, p, 100) for s, p in ((8, 48), (10, 48), (12, 45), (14, 41))), Note(1920, 60, 10, 36, 100)]
    bars, tempos = chart("| Am | F |"), TempoMap(((0, 500000),))
    spans = chart_spans(bars, FOUR, 2)
    line = bass_by_rules(drums, drum_map="gm", meters=FOUR, chart=bars, seed=1, approach=0)
    new, runs = follow_toms(line, drums, drum_map="gm", meters=FOUR, tempos=tempos, spans=spans, chart=bars)
    assert (runs.runs, runs.left, str(runs.key)) == (((1, 4),), (), "A minor") and len(new.notes) == len(line.notes) + 4
    assert [f.bar for f in tom_fills(drums, drum_map="gm", meters=FOUR, tempos=tempos)] == [1]
    for which in (1, "large"):
        assert follow_toms(line, drums, drum_map="gm", meters=FOUR, tempos=tempos, spans=spans, which=which, key=parse_key("A minor"))[1].fills == 1


def test_a_line_and_its_runs_take_a_bass_map_and_a_register_with_either_end_left_out() -> None:
    drums, bars, ezbass = [Note(0, 60, 10, 36, 100)], chart("| Am |"), note_map("ezbass")
    spans = chart_spans(bars, FOUR, 1)
    for register in ((None, None), (45, None), (None, 60), bass_register((None, None), ezbass)):
        line = bass_by_rules(drums, drum_map="gm", meters=FOUR, chart=bars, seed=1, register=register, bass_map=ezbass)
        assert follow_toms(line, drums, drum_map="gm", meters=FOUR, tempos=TempoMap(()), spans=spans, register=register,
                           bass_map=ezbass)[0].notes == line.notes


def test_a_song_is_arranged_from_a_file_s_part_with_no_index() -> None:
    drums = [Note(s * 120, 60, 10, p, 100) for s, p in ((0, 36), (0, 42), (4, 38), (4, 42), (8, 36), (8, 42), (12, 38), (12, 42))]
    found = arrange(file_beat(Song(PPQ, 0, [Part(PPQ, drums)]), "gm", "beat"), parse_sections("verse 2 | chorus 2"), seed=1)
    assert [p.section.name for p in found.places] == ["verse", "chorus"] and arranged_song(found).tracks[1].notes


def pattern(key: str, kicks: tuple[int, ...], snares: tuple[int, ...]) -> tuple[Bar, ...]:
    """A bar of 4/4 tagged 120 bpm, its kicks and snares on those sixteenths, with hi-hats on 1 and 3."""
    notes = tuple(sorted([Note(s * 240, 120, 10, 36, 100) for s in kicks] + [Note(s * 240, 120, 10, 38, 100) for s in snares]
                         + [Note(s * 240, 120, 10, 42, 80) for s in (0, 8)], key=lambda n: (n.tick, n.pitch)))
    return (Bar(key, key, 0, 1, notes, sum(1 << s for s in kicks) | sum(1 << s for s in snares) << 16, 120.0, "gm"),)


def test_a_phrase_is_picked_to_a_riff_of_notes_or_a_typed_lane_and_its_fit_counted() -> None:
    """Both patterns are a beat at 120 bpm: a kick on 1, a snare on 3, hi-hats on 1 and 3; `halves` adds a kick on 3,
    `fours` snares on 2 and 4. The riff's notes are on 1 and 3."""
    pool = Pool((4, 4), {"halves": pattern("halves", (0, 8), (8,)), "fours": pattern("fours", (0,), (4, 8, 12))}, (), 0)
    from_notes = riff_bars([Note(0, PPQ, 1, 40, 90), Note(2 * PPQ, PPQ, 1, 40, 90)], FOUR)
    assert from_notes == parse_lane("x---....x---....", (4, 4))
    ph = phrase(pool, bars=3, seed=1, pick=partial(pick_riff, riff=from_notes, bpm=120.0))
    assert [p.bar.key for p in ph.picks] == ["halves"] * 3 and len(ph.notes) == 15
    found: Fit = fit(pool, ph.picks, from_notes, 120.0)
    assert (found.bars, found.misses, found.changes, found.beats, found.patterns, found.bpm) == (3, 0, 0, 2, 2, 120.0)
    assert laid(from_notes, 2) == from_notes * 2 and is_beat(pool.patterns["fours"][0], (4, 4), 215.0)
    assert len(beats(pool, None).patterns) == 2 and fits_tempo(pool.patterns["halves"][0], (4, 4), None)


def test_a_kick_is_written_on_a_riffs_strums() -> None:
    """The riff's note changes on the third sixteenth of beat 3, where the kick it asks for is; the one on beat 1 is the
    beat's own, as is the snare on 2 and 4."""
    strums = riff_strums([Note(0, PPQ, 1, 40, 90), Note(10 * PPQ // 4, PPQ, 1, 43, 90)], FOUR)
    assert strums == ((Strum(0, 4, 90), Strum(10, 7, 90)),) and riff_kicks(strums) == (1 | 1 << 10,)
    pool = Pool((4, 4), {"beat": pattern("beat", (0, 8), (4, 12))}, (), 0)
    found: tuple[Phrase, RiffKick] = kick_phrase(pool, strums, bars=2, seed=1, bpm=120.0)
    ph, kick = found
    assert (kick.strums, kick.asked, kick.filled, kick.beats, kick.patterns, kick.bpm) == (4, 4, 2, 1, 1, 120.0)
    crashes: int = kick.cymbals_left_out
    assert crashes == 0
    followed: tuple[Phrase, RiffKick] = kick_phrase(pool, strums, bars=2, seed=1, bpm=120.0,
                                                    pick=partial(pick_riff, riff=parse_lane("x---------x-----", (4, 4)), bpm=120.0))
    assert [p.bar for p in followed[0].picks] == [p.bar for p in ph.picks] and followed[1] == kick
    assert [p.distance for p in followed[0].picks] == [4, 4] and [p.distance for p in ph.picks] == [2, 2]
    assert kick.beat == pool.patterns["beat"][0] and [lanes.kick for lanes in kick.lanes] == [1 | 1 << 8 | 1 << 10] * 2
    assert firmed(ph) == ph and sorted(sixteenth(n.tick, 960) for n in ph.notes if n.pitch == 36) == [0, 8, 10, 16, 24, 26]
    assert beats_or_refuse(pool, 120.0).patterns == pool.patterns
    assert tempo_tie(pool.patterns["beat"][0], 240.0) == 1000 and sixteenth(PPQ // 8, PPQ) == 1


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


def test_two_songs_compared_say_which_note_changed() -> None:
    louder = [Note(480, 240, 1, 40, 110), NOTES[1]]
    diff: Difference = compare(Song(PPQ, 1, [Part(PPQ, NOTES)]), Song(PPQ, 1, [Part(PPQ, louder)]), tracks=[1])
    track: TrackDifference = diff.tracks[0]
    changed: Changed = track.changed[0]
    assert (diff.same, track.number, changed.fields) == (False, 1, ("velocity",))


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
