"""Drum bars with and without tom fills, for the tests of `library.bass_toms`."""

from arrange_fixture import BAR, NOTE, bar

from groovebin.events import Note
from groovebin.harmony import chart, chart_spans, note_number, parse_key
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_toms import follow_toms
from groovebin.timing import MeterMap, TempoMap

AD, FOUR = "addictive-drums-2", MeterMap(960, ())
BEAT = {"kick": "x.......x.......", "snare": "....x.......x...", "closed": "x...x...x...x..."}
HALF = {"kick": "x...............", "closed": "x...x...........", "snare": "....x...", "tom1": "........x.x.....", "tom4": "............x.x."}
WHOLE = {"tom1": "x.x.x.x.........", "tom4": "........x.x.x.x."}


def drums(*bars, more=()):
    return sorted([*(n for b, lanes in enumerate(bars) for n in bar(lanes, b * BAR)), *more], key=lambda n: (n.tick, n.pitch))


def at(tick, name, velocity=100):
    return Note(tick, 60, 10, NOTE[name], velocity)


def tempo(bpm):
    return TempoMap(((0, round(60_000_000 / bpm)),))


def followed(notes, text="| E5 |", *, bpm=120, meters=FOUR, seed=1, high=None, low=None, which=1, key=None, by_spans=False, **options):
    """The line without the runs, the line with them, and what was followed."""
    given = chart(text, rests=True)
    spans = chart_spans(given, meters, meters.bar_of(max(n.tick for n in notes)))
    how = {"chart": None, "spans": spans} if by_spans else {"chart": given}
    register = (low and note_number(low), high and note_number(high))
    line = bass_by_rules(notes, drum_map=AD, meters=meters, seed=seed, register=register, **how, **{"approach": 0, **options})
    new, runs = follow_toms(line, notes, drum_map=AD, meters=meters, tempos=tempo(bpm), spans=spans, chart=how["chart"], which=which,
                            key=None if key is None else parse_key(key), register=register, snares=options.get("snares", False),
                            bass_map=options.get("bass_map"))
    return line, new, runs


def played(line, first=0, end=10**9):
    return [(n.tick, n.pitch) for n in line.notes if first <= n.tick < end]
