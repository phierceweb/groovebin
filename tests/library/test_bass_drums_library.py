"""library.bass_drums.bass_from_library: a line picked from a bass library's bars for each drum bar — the bars
narrowed by role and tempo, every meter the drums change to, and the bass map the bars follow."""

from dataclasses import replace
from pathlib import Path

import pytest
from doc_sentences import holds, section
from smf_bytes import pattern_file

from groovebin.events import Note
from groovebin.harmony import Span, chart, chart_spans, parse_chord
from groovebin.library.bass_drums import bass_from_library
from groovebin.library.bass_picker import lay, load_bass_bars, pick_bass
from groovebin.library.groove import rhythm
from groovebin.library.index import build
from groovebin.maps import note_map
from groovebin.timing import MeterMap

PPQ, BAR = 960, 3840
FOUR = MeterMap(PPQ, ((0, 4, 4),))
EZBASS = note_map("ezbass")


def chord_file(beats):
    return f"ChordList {{\nChord {{\nNote 9 9 1\nTime 0 {beats}\nChordParts \n}}\n}}\n"


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    root = tmp_path_factory.mktemp("basslib")
    lib = root / "lib"
    lib.mkdir()
    grooves = {"Verse 90bpm": ([(0, 45), (1920, 40)], (4, 4), 4),           # onsets on beats 1 and 3, as the kicks
               "Chorus 140bpm": ([(t, 45) for t in range(0, BAR, 960)], (4, 4), 4),
               "Waltz": ([(0, 45), (960, 40), (1920, 43)], (3, 4), 3)}
    for name, (notes, meter, beats) in grooves.items():
        (lib / f"{name}.mid").write_bytes(pattern_file(PPQ, [(t, p, 90, 400) for t, p in notes], meter))
        (lib / f"{name}.midchordinfo").write_text(chord_file(beats))
    path = root / "bass.sqlite"
    build(path, folder=lib, map_name="ezbass")
    return path


def kicks(bars):
    return [Note(b * BAR + t, 120, 10, 36, 100) for b in range(bars) for t in (0, 1920)]


def grooves(got):
    """Each pick's groove, told apart by its notes: two in the verse, four in the chorus, three in the waltz."""
    return [{2: "verse", 4: "chorus", 3: "waltz"}[len(p.bar.notes)] for p in got.picks]


def library_line(db, drums=None, meters=FOUR, **options):
    drums = kicks(2) if drums is None else drums
    spans = chart_spans(chart("| Am |"), meters, meters.bar_of(max(n.tick for n in drums)))
    return bass_from_library(drums, drum_map="gm", meters=meters, spans=spans, db=db, seed=1, **options)


def test_each_drum_bar_takes_the_bar_nearest_its_kicks_laid_over_the_chart(db):
    got = library_line(db)
    pool = load_bass_bars(db, sig=(4, 4))
    picks = pick_bass(pool, rhythm(kicks(2), FOUR, 2, "gm"), seed=1)
    assert got.picks == tuple(picks)
    assert (got.notes, got.events) == lay(picks, chart_spans(chart("| Am |"), FOUR, 2), FOUR, PPQ, (28, 50), "ezbass")
    assert grooves(got) == ["verse"] * 2 and got.keyswitches == 0


def test_a_role_and_a_tempo_narrow_the_bars(db):
    assert grooves(library_line(db, role="chorus")) == ["chorus"] * 2
    assert grooves(library_line(db, tempo="130-150")) == ["chorus"] * 2


def test_drums_that_change_meter_take_bars_in_each(db):
    meters = MeterMap(PPQ, ((0, 4, 4), (BAR, 3, 4)))
    drums = [*kicks(1), Note(BAR, 120, 10, 36, 100)]
    assert grooves(library_line(db, drums, meters)) == ["verse", "waltz"]


def test_bars_in_another_bass_map_than_the_one_given_are_refused(db):
    with pytest.raises(ValueError) as caught:
        library_line(db, bass_map=replace(EZBASS, name="other-bass"))
    assert str(caught.value) == "the library's bars follow ezbass, not --map other-bass"
    assert grooves(library_line(db, bass_map=EZBASS)) == ["verse"] * 2


def test_drums_with_no_notes_are_refused(db):
    with pytest.raises(ValueError) as caught:
        bass_from_library([], drum_map="gm", meters=FOUR, spans=chart_spans(chart("| Am |"), FOUR, 1), db=db, seed=1)
    assert str(caught.value) == "no drum notes to play a bassline over"


@pytest.fixture(scope="module")
def cut_db(tmp_path_factory):
    """The verse in 4/4, onsets on beats 1 and 3, and a 2/2 bar of as many sixteenths with onsets on beats 1 and 4."""
    root = tmp_path_factory.mktemp("cutlib")
    lib = root / "lib"
    lib.mkdir()
    for name, notes, meter in (("Verse 90bpm", [(0, 45), (1920, 40)], (4, 4)), ("Cut", [(0, 45), (2880, 40)], (2, 2))):
        (lib / f"{name}.mid").write_bytes(pattern_file(PPQ, [(t, p, 90, 400) for t, p in notes], meter))
        (lib / f"{name}.midchordinfo").write_text(chord_file(4))
    path = root / "bass.sqlite"
    build(path, folder=lib, map_name="ezbass")
    return path


def test_a_meter_starting_on_the_bar_line_after_the_drums_brings_no_bars_and_no_refusal(cut_db, db):
    """The drums end in bar 1 and the meter changes on bar 2's line. A 2/2 bar would meet these kicks, on beats 1 and
    4, exactly; the index has no 6/8 bar at all."""
    drums = [Note(t, 120, 10, 36, 100) for t in (0, 2880)]
    got = library_line(cut_db, drums, MeterMap(PPQ, ((0, 4, 4), (BAR, 2, 2))))
    assert [[n.tick for n in p.bar.notes] for p in got.picks] == [[0, 1920]]
    assert grooves(library_line(db, kicks(1), MeterMap(PPQ, ((0, 4, 4), (BAR, 6, 8))))) == ["verse"]


WALTZ = MeterMap(PPQ, ((0, 3, 4),))
GAPS = {   # spans over two bars of kicks that leave a tick without a chord, and the first bar holding one
    "after the last chord": (FOUR, [(0, 960, "Am"), (960, 1920, "C")], 1),
    "one tick short of the drums' end": (FOUR, [(0, BAR, "Am"), (BAR, 2 * BAR - 1, "C")], 2),
    "one tick into the first bar": (FOUR, [(1, BAR, "Am"), (BAR, 2 * BAR, "C")], 1),
    "between two chords": (FOUR, [(0, BAR, "Am"), (BAR + 1, 2 * BAR, "C")], 2),
    "none": (FOUR, [], 1),
    "one tick short in 3/4": (WALTZ, [(0, 5759, "Am")], 2),
}


def spans_of(given):
    return [Span(start, end, parse_chord(name)) for start, end, name in given]


def over(db, meters, given, **options):
    bar = PPQ * 4 * meters.meter_at(0)[0] // meters.meter_at(0)[1]
    drums = [Note(b * bar + t, 120, 10, 36, 100) for b in range(2) for t in (0, 960)]
    return bass_from_library(drums, drum_map="gm", meters=meters, spans=spans_of(given), db=db, seed=1, **options)


FROM_LIBRARY = ("`bass_from_library(drums, drum_map=, meters=, spans=, db=, seed=)` picks a library bar for each drum "
                "bar and lays it, as `--library` does, into a `FromLibrary` (notes, events, picks, keyswitches); it "
                "refuses spans that leave a tick of the drums' bars without a chord, as `--library` refuses a rest, and "
                "names another bass map as the command's `--map`.")


def test_the_api_page_says_what_bass_from_library_refuses():
    assert holds(section("docs/api.md", "## Bass"), FROM_LIBRARY)


@pytest.mark.parametrize("gap", GAPS)
def test_spans_that_leave_a_tick_of_the_drums_without_a_chord_are_refused_naming_its_bar(db, gap):
    meters, given, bar = GAPS[gap]
    with pytest.raises(ValueError) as caught:
        over(db, meters, given)
    assert str(caught.value) == (f"bar {bar} has a tick with no chord: a line from a bass library takes a chord over "
                                 "every tick of the drums' bars")


def test_spans_that_cover_every_tick_of_the_drums_are_laid_in_any_order_one_inside_another_too(db):
    whole = [(0, BAR, "Am"), (BAR, 2 * BAR, "C")]
    assert over(db, FOUR, whole) == over(db, FOUR, whole[::-1])
    assert over(db, WALTZ, [(0, 5760, "Am")]).notes and over(db, FOUR, [(0, 2 * BAR, "Am"), (960, 1920, "C")]).notes


def test_a_tick_without_a_chord_is_refused_before_another_bass_map():
    """The bass map's refusal reads the library, which this one never opens."""
    with pytest.raises(ValueError) as caught:
        over(Path("no index"), FOUR, [(0, 960, "Am")], bass_map=replace(EZBASS, name="other-bass"))
    assert str(caught.value).startswith("bar 1 has a tick with no chord:")
