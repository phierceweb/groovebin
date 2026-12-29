"""`groovebin arrange`: a file or a pattern in, a song out, what it prints and what it refuses."""

from __future__ import annotations

import re

import pytest
from arrange_fixture import BAR, BELL, FOUR, LARGE, OTHER, OWN_FILL, SMALL, fill, library, smf, strokes

from groovebin import cli
from groovebin._views_arrange import _fill
from groovebin.events import Event, Note
from groovebin.library.arrange._layout import Fill
from groovebin.library.arrange._takes import Take
from groovebin.midi import read, write
from groovebin.song import Part, Song, tempo_map

MAP = "addictive-drums-2"
SONG = "verse 8 | pre-chorus 8 | chorus 8"


@pytest.fixture
def at(tmp_path, monkeypatch):
    """A folder with a beat, a part with its own fill and an index, no index being at the default path."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.chdir(tmp_path)
    lively = [Note(b * BAR + q * 960, 60, 10, p, 100 + (7 * b + 3 * q) % 20)
              for b in range(4) for q in range(4) for p in (36 if q % 2 == 0 else 38, 49)]
    library(tmp_path, {"Metal/One/Beat.mid": smf(lively, end=4 * BAR), "Metal/One/Plain.mid": smf(strokes(FOUR), end=BAR),
                       "Metal/One/Fill 1.mid": smf(fill(LARGE), end=BAR), "Metal/One/Fill 2.mid": smf(fill(SMALL), end=BAR),
                       "Rock/Two/Fill 3.mid": smf(fill(OTHER), end=BAR)})
    (tmp_path / "beat.mid").write_bytes(smf(strokes(FOUR), end=BAR))
    (tmp_path / "part.mid").write_bytes(smf(strokes(FOUR, FOUR, FOUR, OWN_FILL), end=4 * BAR))
    return tmp_path


def run(capsys, *argv):
    status = cli.main(["arrange", *map(str, argv)])
    got = capsys.readouterr()
    return status, got.out.splitlines(), got.err


def pattern_id(capsys, variant):
    assert cli.main(["search", "--db", "index.sqlite", "--variant", variant]) == 0
    return re.search(r"^  ([0-9a-f]{10})", capsys.readouterr().out, re.M).group(1)


def test_a_file_becomes_a_song_and_the_listing_says_what_each_section_got(at, capsys):
    status, out, err = run(capsys, "beat.mid", "--map", MAP, "--sections", SONG, "--db", "index.sqlite", "--seed", 7, "-o", "song.mid")
    ids = {v: pattern_id(capsys, v) for v in ("Fill 1", "Fill 2", "Fill 3", "Beat")}
    assert (status, err) == (0, "") and out[0] == "beat.mid: 1 bar(s), 120 bpm, started again at each section"
    notes = len(read((at / "song.mid").read_bytes()).tracks[1].notes)
    assert out[1] == f"seed 7: 24 bar(s) of 4/4, {notes} note(s) in {MAP}"
    fill = r"(?:paradiddle|([0-9a-f]{{10}}) \((?:Metal|Rock)\)(?: with a ride bell)?)"
    fills = f"fills: bar {{}} small {fill}, bar {{}} large {fill}$"
    found = [re.match(head + fills.format(*bars), line) for line, head, bars in zip(out[2:5], (
        r"  bars 1-8 verse: hands closed; 1 of 1 crash\(es\); ",
        r"  bars 9-16 pre-chorus: hands slight, opening over the last 2 bar\(s\) through 3 open hat\(s\); 2 of 2 crash\(es\); ",
        r"  bars 17-24 chorus: hands ride; 6 of 6 crash\(es\); "), ((4, 8), (12, 16), (20, 24)), strict=True)]
    assert all(found) and {i for m in found for i in m.groups() if i} <= {ids["Fill 1"], ids["Fill 2"], ids["Fill 3"]}
    assert out[5:] == [f"  volumes: kick, snare and hands flat, and lent those of pattern {ids['Beat']}", "out : song.mid"]


def test_a_category_holds_the_fills_to_it_and_a_bar_none_fits_is_named(at, capsys):
    argv = ("beat.mid", "--map", MAP, "--db", "index.sqlite", "--seed", 1, "--force", "-o", "song.mid")
    _, out, _ = run(capsys, *argv, "--sections", "verse 8 fills=1:large", "--category", "rock")
    assert out[2].count("(Rock)") == out[2].count(" large paradiddle") == 4 and "Metal" not in out[2]
    _, out, _ = run(capsys, *argv, "--sections", "verse 1 fills=1:large", "--category", "polka")
    assert out[2].endswith("fills: none; none fits bar 1 (large)") and len(out) == 5 and out[4] == "out : song.mid"


def test_the_listing_tells_a_paradiddle_and_a_bell_from_a_fill_as_it_is(at, capsys):
    library(at / "bells", {"Punk/One/Fill 1.mid": smf(fill(BELL), end=BAR), "Fill 2.mid": smf(fill(BELL | {"snare": "x.x...x........."}), end=BAR)})
    argv = ("beat.mid", "--map", MAP, "--db", "bells/index.sqlite", "--seed", 1, "--sections", "verse 12 fills=1:large", "-o", "song.mid")
    _, out, _ = run(capsys, *argv)
    each = out[2].split("; fills: ")[1].split(", ")
    kinds = {re.sub(r"[0-9a-f]{10}", "ID", re.sub(r"^bar \d+ ", "", one)) for one in each}
    assert len(each) == 12 and kinds == {"large paradiddle", "large ID (Punk) with a ride bell", "large ID with a ride bell"}
    written, bells = read((at / "song.mid").read_bytes()).tracks[1].notes, [i for i, one in enumerate(each) if one.endswith("ride bell")]
    assert [n.tick // BAR for n in written if n.pitch == 61] == bells


@pytest.mark.parametrize(("size", "category", "kind", "words"), [
    ("small", "Metal", "roll", "bar 12 small ab (Metal)"), ("large", "Metal", "bell", "bar 12 large ab (Metal) with a ride bell"), ("large", None, "bell", "bar 12 large ab with a ride bell"),
    ("small", None, "plain", "bar 12 small ab"), ("small", "a\tb", "roll", "bar 12 small ab ('a\\tb')"), (None, "Metal", None, "bar 12 the beat's own"), ("large", "", "paradiddle", "bar 12 large paradiddle")])
def test_each_kind_of_fill_in_the_listing(size, category, kind, words):
    take = None if kind in (None, "paradiddle") else Take("ab", category, None, MAP, 120, BAR, ())
    assert _fill(Fill(4, 0, BAR, [], size, take, kind), 9) == words


def test_a_pattern_brings_its_own_map(at, capsys):
    status, out, _ = run(capsys, pattern_id(capsys, "Plain"), "--sections", "verse 2", "--db", "index.sqlite", "-o", "song.mid")
    assert status == 0 and re.match(r"pattern [0-9a-f]{10}: 1 bar\(s\), 120 bpm, started again", out[0]) and re.match(r"seed \d+: 2 bar", out[1])


def test_a_part_as_long_as_the_sections_keeps_its_fills_and_volumes(at, capsys):
    status, out, _ = run(capsys, "part.mid", "--map", MAP, "--sections", "verse 4 crashes=played", "--seed", 1, "-o", "song.mid")
    assert status == 0 and out[0] == "part.mid: 4 bar(s), 120 bpm, played straight through"
    assert out[2:] == ["  bars 1-4 verse: hands closed; crashes as played; fills: bar 4 the beat's own", "  volumes as played", "out : song.mid"]
    status, out, _ = run(capsys, "part.mid", "--map", MAP, "--sections", "verse 2", "--seed", 1, "-o", "song2.mid")
    assert out[-2] == "  16 note(s) of the beat left out: past bar 2"


def test_with_no_index_a_file_is_arranged_and_the_listing_says_what_was_not(at, capsys):
    status, out, err = run(capsys, "beat.mid", "--map", MAP, "--sections", "verse 8", "--seed", 1, "-o", "song.mid")
    assert (status, err) == (0, "") and out[2:] == [
        "  bars 1-8 verse: hands closed; 1 of 1 crash(es); fills: none; none fits bar 4 (small) and bar 8 (large)",
        "  volumes: kick, snare and hands flat, and no take to lend others without an index",
        "  no pattern library index, so no fills: `groovebin index` builds one", "out : song.mid"]
    status, out, _ = run(capsys, "beat.mid", "--map", MAP, "--sections", "verse 8 fills=none", "--volumes", "played", "--seed", 1, "-o", "two.mid")
    assert status == 0 and out[2:] == ["  bars 1-8 verse: hands closed; 1 of 1 crash(es); fills: none", "  volumes as played", "out : two.mid"]


@pytest.mark.parametrize("index", [("--db", "none.sqlite"), ("--category", "Metal")])
def test_an_index_asked_for_and_not_there_is_refused(at, capsys, index):
    status, _, err = run(capsys, "beat.mid", "--map", MAP, "--sections", "verse 8", *index, "-o", "song.mid")
    assert status == 1 and err.startswith("groovebin: no pattern library index at ") and not (at / "song.mid").exists()


def test_the_default_index_is_read_where_there_is_one(at, capsys):
    (at / "cache" / "groovebin").mkdir(parents=True)
    from groovebin._arguments import default_db
    default_db().parent.mkdir(parents=True, exist_ok=True)
    (at / "index.sqlite").rename(default_db())
    status, out, _ = run(capsys, "beat.mid", "--map", MAP, "--sections", "verse 8", "--seed", 1, "-o", "song.mid")
    assert status == 0 and out[2].count("(Rock)") + out[2].count("(Metal)") + out[2].count("paradiddle") == 2 and "none fits" not in out[2]


@pytest.mark.parametrize(("argv", "words"), [
    (["beat.mid", "--sections", "verse 8"], "arrange needs --map with a file"),
    (["beat.mid", "--map", MAP, "--sections", "verse 8 | breakdown 4"], "section 'breakdown': one of intro, verse"),
    (["beat.mid", "--map", MAP, "--track", "9", "--sections", "verse 8"], "track 9 is not in beat.mid"),
    (["beat.mid", "--map", MAP, "--seed", "-1", "--sections", "verse 8"], "seed -1: a seed is 0 or more"),
    (["gone.mid", "--map", MAP, "--sections", "verse 8"], "no file at gone.mid"),
    (["zz", "--sections", "verse 8", "--db", "index.sqlite"], "bad pattern id 'zz'"),
    (["abcdefabcd", "--map", MAP, "--sections", "verse 8", "--db", "index.sqlite"], "--map is for a file: pattern abcdefabcd has its own"),
    (["abcdefabcd", "--track", "1", "--sections", "verse 8", "--db", "index.sqlite"], "--track is for a file")])
def test_refused(at, capsys, argv, words):
    status, out, err = run(capsys, *argv, "-o", "song.mid")
    assert status == 1 and out == [] and err.startswith(f"groovebin: {words}") and not (at / "song.mid").exists()


def test_it_never_writes_over_its_beat_nor_another_file_without_force(at, capsys):
    before = (at / "beat.mid").read_bytes()
    argv = ("beat.mid", "--map", MAP, "--sections", "verse 2", "-o")
    assert run(capsys, *argv, "beat.mid", "--force")[2].startswith("groovebin: -o beat.mid would overwrite the input")
    assert run(capsys, *argv, "part.mid")[2] == "groovebin: part.mid already exists; pass --force to overwrite it\n"
    assert run(capsys, *argv, "part.mid", "--force")[0] == 0 and (at / "beat.mid").read_bytes() == before


def test_what_is_not_carried_over_and_what_could_not_be_read_is_said(at, capsys):
    head = Part(960, (), [Event(0, b"\xff\x51\x03\x00\x00\x00"), Event(0, b"\xff\x58\x04\x00\x02\x18\x08")])
    drums = Part(960, strokes(FOUR), [Event(0, b"\xb9\x04\x40"), Event(0, b"\xff\x03\x01d")], end=BAR)
    (at / "odd.mid").write_bytes(write(Song(960, 1, (head, drums))))
    status, out, _ = run(capsys, "odd.mid", "--map", MAP, "--sections", "intro 1", "--seed", 1, "-o", "song.mid")
    assert status == 0 and out[0] == "odd.mid: 1 bar(s), no tempo, read at 120 bpm, played straight through"
    assert out[4] == "  1 controller or other message(s) of the beat not carried over"
    assert [line.split(" were")[0] for line in out[5:7]] == ["1 time signature(s)", "1 tempo event(s)"] and out[7] == "out : song.mid"
    assert tempo_map(read((at / "song.mid").read_bytes())).defaulted


def test_a_section_with_nothing_to_set_and_a_kit_with_one_open_hat_say_so(at, capsys):
    (at / "gm.mid").write_bytes(smf([Note(q * 960, 60, 10, 42, 90) for q in range(4)], end=BAR))
    (at / "kick.mid").write_bytes(smf([Note(0, 60, 10, 36, 90)], end=BAR))
    _, out, _ = run(capsys, "gm.mid", "--map", "gm", "--sections", "verse 1 opens=1 | pre-chorus 2", "--seed", 1, "-o", "a.mid")
    assert out[2].startswith("  bars 1-1 verse: hands closed, opening over its 1 bar(s) through 1 open hat(s): gm has one;")
    assert out[3].startswith("  bars 2-3 pre-chorus: hands slight, opening over its 2 bar(s), in volume alone: gm has one; 0 of 1 crash(es);")
    _, out, _ = run(capsys, "kick.mid", "--map", "gm", "--sections", "chorus 1 fills=none", "--seed", 1, "-o", "b.mid")
    assert out[2] == "  bars 1-1 chorus: no hi-hat, ride or cymbal stroke to set; 1 of 1 crash(es); fills: none"
    (at / "once.mid").write_bytes(smf([Note(b * BAR, 60, 10, p, 90) for b in range(2) for p in (36, 42)], end=2 * BAR))
    _, out, _ = run(capsys, "once.mid", "--map", "gm", "--sections", "pre-chorus 2 crashes=1 | pre-chorus 2 crashes=0", "--seed", 1, "-o", "c.mid")
    assert out[2].startswith("  bars 1-2 pre-chorus: hands slight; 2 of 2 crash(es);")            # no hat is left to open
    assert out[3].startswith("  bars 3-4 pre-chorus: hands slight, opening over its 2 bar(s)")
