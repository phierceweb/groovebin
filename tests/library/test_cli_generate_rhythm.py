"""`groovebin generate --rhythm`: a phrase picked to a typed kick and snare, which its groove bars then play exactly."""

from collections import Counter
from functools import partial

import pytest
from smf_bytes import csv_row, write_csv
from test_drum_picker import RIDE, TOM, TYPED, bar, bars_file, library
from typed_claims import check

from groovebin.cli import main
from groovebin.library.drum_picker import pick_drums
from groovebin.library.generate import load_pool, phrase
from groovebin.library.groove import VOICES, rhythm
from groovebin.library.groove_text import parse_rhythm
from groovebin.library.index import build
from groovebin.library.pattern import bar_ticks
from groovebin.midi import read
from groovebin.song import merged, meter_map


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return library(tmp_path_factory.mktemp("cli-generate-rhythm"))


def run(capsys, *argv):
    rc = main([str(a) for a in argv])
    out, err = capsys.readouterr()
    return rc, out, err


def counts(db, out, lanes, *, bars, seed, fills=False, map_name=None, crash=False, level=False):
    """Each bar's strokes added and left out, read from the written file against the bars as picked, which hold no
    note within 10 ticks before a bar line: a picked note's bar is then its tick, plus the 5 its timing may take off,
    over a bar's length."""
    typed, voices = parse_rhythm(lanes)
    pool = load_pool(db, sig=(4, 4), fills=fills)
    picked = phrase(pool, bars=bars, seed=seed, fills=fills, map_name=map_name, crash=crash, level=level,
                    pick=partial(pick_drums, rhythm=typed, voices=voices))
    span = bar_ticks((4, 4))
    return check(picked.notes, [(n.tick + 5) // span for n in picked.notes], merged(read(out.read_bytes())).notes,
                 fills=[p.fill for p in picked.picks], rhythm=typed, voices=[VOICES[v] for v in voices],
                 map_name=picked.map, steps=span // 240, reached=Counter())


def listed(lines, added, left, fills):
    """The bar lines' endings the listing gives for each bar's strokes added and left out."""
    return [line.endswith(f", {a} added, {lo} left out") if a or lo else not line.endswith("left out")
            for line, a, lo in zip(lines, added, left, strict=True)] == [True] * len(fills)


def test_the_groove_bars_play_the_typed_kick_and_snare_and_the_listing_counts_from_the_file(db, tmp_path, capsys):
    out = tmp_path / "verse.mid"
    rc, text, err = run(capsys, "generate", "--meter", "4/4", "--bars", 4, "--rhythm", TYPED, "--seed", 3, "--db", db, "-o", out)
    assert (rc, err) == (0, "")
    lines = text.splitlines()
    added, left = counts(db, out, TYPED, bars=4, seed=3)
    assert lines[2] == (f"  typed rhythm: the kick and snare as typed in 4 groove bar(s), {sum(added)} stroke(s) added "
                        f"and {sum(left)} left out, 0 change(s) of pattern")
    assert listed(lines[3:7], added, left, [False] * 4)
    song = read(out.read_bytes())
    grid = rhythm(merged(song).notes, meter_map(song), 4, "addictive-drums-2")
    assert [(b.kick, b.snare) for b in grid] == [(0b100000100, 0b1000000010000), (0b100010100000001, 0b1000000010000)] * 2
    assert run(capsys, "generate", "--meter", "4/4", "--bars", 4, "--rhythm", TYPED, "--seed", 3, "--db", db, "-o", out,
               "--force")[1] == text


@pytest.mark.parametrize("options", [(), ("--crash", "--level"), ("--map", "gm", "--crash")])
def test_a_bar_that_is_off_takes_and_loses_strokes_and_a_fill_none(db, tmp_path, capsys, options):
    out, lanes = tmp_path / "x.mid", "kick=x.......x....... snare=....x.......x..."
    rc, text, _err = run(capsys, "generate", "--meter", "4/4", "--bars", 8, "--fills", "--seed", 3, "--db", db,
                         "--rhythm", lanes, "-o", out, *options)
    lines = text.splitlines()
    added, left = counts(db, out, lanes, bars=8, seed=3, fills=True, map_name="gm" if "gm" in options else None,
                         crash="--crash" in options, level="--level" in options)
    assert rc == 0 and sum(left) > 0
    assert lines[2] == (f"  typed rhythm: the kick and snare as typed in 6 groove bar(s), {sum(added)} stroke(s) added "
                        f"and {sum(left)} left out, 0 change(s) of pattern")
    assert listed(lines[3:11], added, left, [False, False, False, True] * 2)
    assert "replaces" in lines[6] and added[3] == left[3] == 0


def test_a_bar_line_gives_its_own_bars_counts_and_none_where_it_took_and_lost_none(db, tmp_path, capsys):
    """The typed bars are one the library plays and one it does not, so the phrase's exact bars and the others
    alternate, and each line can only be right by reading its own bar."""
    out, lanes = tmp_path / "a.mid", "kick=..x.....x.......|x.......x....... snare=....x.......x..."
    rc, text, _err = run(capsys, "generate", "--meter", "4/4", "--bars", 4, "--seed", 0, "--db", db, "--rhythm", lanes,
                         "-o", out)
    added, left = counts(db, out, lanes, bars=4, seed=0)
    assert rc == 0 and [bool(a or lo) for a, lo in zip(added, left, strict=True)] == [False, True] * 2
    assert listed(text.splitlines()[3:7], added, left, [False] * 4)


def test_a_kick_lane_alone_leaves_the_snare_as_the_bars_play_it(db, tmp_path, capsys):
    out, lanes = tmp_path / "k.mid", "kick=x...x...x...x..."
    rc, text, _err = run(capsys, "generate", "--meter", "4/4", "--bars", 2, "--seed", 1, "--db", db, "--rhythm", lanes,
                         "-o", out)
    added, left = counts(db, out, lanes, bars=2, seed=1)
    assert rc == 0 and text.splitlines()[2] == (f"  typed rhythm: the kick as typed in 2 groove bar(s), {sum(added)} "
                                                f"stroke(s) added and {sum(left)} left out, 0 change(s) of pattern")
    assert sum(added) > 0


@pytest.mark.parametrize(("lanes", "message"), [
    ("kick=x...x...x...", "12 step"),
    ("hands=x.x.x.x.x.x.x.x.", "kick and snare"),
    ("kick=x..y", "only x and ."),
    ("", "no lanes: type them as kick=x.......x....... snare=....x.......x..."),
])
def test_refusals(db, tmp_path, capsys, lanes, message):
    rc, _text, err = run(capsys, "generate", "--meter", "4/4", "--bars", 4, "--rhythm", lanes, "--db", db, "-o", tmp_path / "x.mid")
    assert rc == 1 and message in err and not (tmp_path / "x.mid").exists()


def test_the_groove_bars_come_from_bars_without_a_tom_and_an_index_with_none_is_refused(tmp_path, capsys):
    toms = bars_file([*bar([2, 8], [4, 12]), (960, TOM, 100)])
    rows = [csv_row(f"g/{name}.mid", "Grooves", f"Verse {name}", category, "4/4", "120", True, "0.5", "0.7", data)
            for name, category, data in (("01", "Rock", toms), ("02", "Metal", toms), ("03", "Metal", bars_file(bar([1], [9], RIDE))))]
    db, out = tmp_path / "toms.sqlite", tmp_path / "x.mid"
    build(db, csv_path=write_csv(tmp_path / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    argv = ("generate", "--meter", "4/4", "--bars", 2, "--rhythm", "kick=..x.....x....... snare=....x.......x...", "--seed", 1, "--db", db, "-o", out)
    assert run(capsys, *argv, "--category", "Rock") == (
        1, "", "groovebin: every bar of the 1 pattern(s) holds a tom: a typed rhythm is picked from bars without one\n") and not out.exists()
    assert run(capsys, *argv)[0] == 0
    assert {n.pitch for n in merged(read(out.read_bytes())).notes} == {RIDE, 0x24, 0x26}
