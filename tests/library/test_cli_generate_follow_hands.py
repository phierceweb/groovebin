"""`groovebin generate --follow FILE --follow-kick --follow-hands` end to end: the drums written against the file the same
command writes without the two flags, the listing, and what is refused, in order."""

from collections import Counter

import pytest
from follow_cli_fixture import HAT, KICK, LANE, RIDE, SNARE, meter, riff, runner, tempo, track
from kick_claims import cymbals, word
from smf_bytes import csv_row, write_csv
from test_cli_generate_follow_kick import ASKS, FLAT, NO_FIGURE, SNARES, index
from test_drum_picker import bars_file

from groovebin.cli import main
from groovebin.library.index import build
from groovebin.library.search import search
from groovebin.maps import drum_map
from groovebin.song import merged, tempo_map

KIT = "addictive-drums-2"
CRASH, OPEN, STICKS = (drum_map(KIT).find(term) for term in ("cymbal 1", "hihat open b", "sticks"))
FOUR, THREE = [meter(4, 4), tempo(120, 0)], [meter(3, 4), tempo(120, 0)]
#: Two bars of strums on 0, 6 and 8, then two on 0, 3, 8 and 11; the one on 8 of the first two asks for no kick.
STRUMS = [(k * 16 + s, 2, note, 90) for k in range(4)
          for s, note in (((0, 40), (6, 43), (8, 43)) if k < 2 else ((0, 40), (3, 43), (8, 45), (11, 47)))]
WANTED = [{0, 6}, {0, 6}, {0, 3, 8, 11}, {0, 3, 8, 11}]


def beat(kicks, snares, hand, *, crashes=(), sticks=(), loud=100):
    strokes = ((kicks, KICK, loud), (snares, SNARE, loud), ((0, 8), hand, loud - 20), (crashes, CRASH, loud), (sticks, STICKS, loud))
    return [(s * 240, pitch, velocity) for steps, pitch, velocity in strokes for s in steps]


@pytest.fixture(scope="module")
def drums(tmp_path_factory):
    """`first` and `last` strike on every strum of the riff's first two bars and of its last two, a crash of `first` on a
    sixteenth with no kick; `far` is `first` at another tempo; `steady` is nearest the kick with a snare on 2 and 4."""
    folder = tmp_path_factory.mktemp("cli-generate-follow-hands")
    beats = {"first": ("120", beat((0, 6), (8,), RIDE, crashes=(0, 2), sticks=(10,), loud=60)),
             "far": ("240", beat((0, 6), (8,), OPEN)),
             "last": ("120", beat((0, 3, 11), (8,), HAT, crashes=(3,))), "steady": ("120", beat((0, 6), (4, 12), OPEN))}
    rows = [csv_row(f"g/{name}.mid", "Grooves", f"Verse 0{i}", "Rock", "4/4", bpm, True, "0.5", "0.7", bars_file(bar))
            for i, (name, (bpm, bar)) in enumerate(beats.items())]
    build(folder / "lib.sqlite", csv_path=write_csv(folder / "lib" / "MidiDb.csv", rows), map_name=KIT)
    ids = {row["file"].split("/")[-1].removesuffix(".mid"): row["id"] for row in search(folder / "lib.sqlite")}
    return folder / "lib.sqlite", ids


@pytest.fixture
def follow(drums, tmp_path, capsys):
    return runner(drums[0], tmp_path, capsys)


BOTH = ("--follow-kick", "--follow-hands")


def steps(notes, pitch, bars=4):
    at = {round(n.tick / 240) for n in notes if n.pitch == pitch}
    return [{s - k * 16 for s in at if k * 16 <= s < k * 16 + 16} for k in range(bars)]


def others(song, kit):
    return [n for n in merged(song).notes if word(n.pitch, kit) not in ("kick", "snare", "sidestick")]


def test_the_kick_is_written_under_the_beats_follow_picks_end_to_end(follow, drums, tmp_path):
    rc, lines, err, song = follow(riff(tmp_path / "riff.mid", track(STRUMS, meta=FOUR)), *BOTH)
    ids, notes = drums[1], merged(song).notes
    assert (rc, err) == (0, "")
    assert steps(notes, RIDE) == [{0, 8}, {0, 8}, set(), set()] and steps(notes, HAT) == [set(), set(), {0, 8}, {0, 8}]
    assert steps(notes, CRASH) == [{0}, {0}, {3}, {3}] and steps(notes, SNARE) == [{4, 12}] * 4
    assert steps(notes, KICK) == [{0, 6}, {0, 6}, {0, 3, 6, 8, 11}, {0, 3, 6, 8, 11}]
    assert lines == ["pool: 4 beat bar(s) from 4 pattern(s)",
                     f"seed 3: 4 bar(s) of 4/4, {len(notes)} note(s) in {KIT}",
                     f"  bar 1   beat {ids['first']} bar 1 of 1, 2 added, 1 left out",
                     f"  bar 2   beat {ids['first']} bar 1 of 1, 2 added, 1 left out",
                     f"  bar 3   beat {ids['last']} bar 1 of 1, 4 added, 1 left out",
                     f"  bar 4   beat {ids['last']} bar 1 of 1, 4 added, 1 left out",
                     "follows riff.mid: 4 bar(s), 14 strum(s) on 1 track(s)",
                     f"  kick: 12 from the riff, 2 from the kick of {ids['steady']}; {SNARES}; 12 stroke(s) added, 4 left out; "
                     "2 cymbal(s) left out",
                     "  4 of 4 pattern(s) are a beat at 120 bpm", f"out : {tmp_path / 'out.mid'}"]


def test_without_the_switch_one_beats_hands_are_played(follow, tmp_path):
    song = follow(riff(tmp_path / "riff.mid", track(STRUMS, meta=FOUR)), "--follow-kick")[3]
    assert steps(merged(song).notes, OPEN) == [{0, 8}] * 4


@pytest.mark.parametrize("meta", [FOUR, [meter(4, 4)], [meter(4, 4), tempo(240, 0)]], ids=["120 bpm", "no tempo", "240 bpm"])
@pytest.mark.parametrize("options", [
    (), ("--bars", 1), ("--bars", 7), ("--level",), ("--map", "gm"), ("--map", "drum-kit-designer"),
    ("--map", "drum-kit-designer", "--unmapped", "drop"), ("--crash",), ("--tempo", "200-300"), ("--role", "verse", "--meter", "4/4"),
    ("--follow-map", "ezbass", "--follow-track", 1), ("--seed", 8)], ids=lambda flags: " ".join(map(str, flags)) or "alone")
def test_the_other_drums_and_the_tempo_are_the_same_commands_without_the_flags(follow, tmp_path, meta, options):
    made = riff(tmp_path / "riff.mid", track(STRUMS, meta=meta))
    alone, both = follow(made, *options, out="alone.mid"), follow(made, *options, *BOTH, out="both.mid")
    kit = alone[1][1].rsplit(" in ", 1)[1]
    bars = int(alone[1][1].split()[2])
    wanted = {k * 16 + s for k in range(bars) for s in WANTED[k % 4]}
    theirs, ours = others(alone[3], kit), others(both[3], kit)
    stay = cymbals(theirs, wanted, bars, Counter(), kit)
    assert Counter(ours) == Counter(stay) and tempo_map(both[3]).points == tempo_map(alone[3]).points
    assert [line.split(", ")[0] for line in both[1] if line.startswith("  bar ")] == [
        line.split(", ")[0] for line in alone[1] if line.startswith("  bar ")]
    gone = len(theirs) - len(ours)
    assert (f"; {gone} cymbal(s) left out" if gone else "left out") in next(line for line in both[1] if line.startswith("  kick: "))


@pytest.mark.parametrize("seed", range(8))
def test_the_riffs_tempo_reaches_the_pick(follow, drums, tmp_path, seed):
    """`first` and `far` strike alike: the one tagged as fast as the riff is picked at every seed."""
    _, lines, _, _ = follow(riff(tmp_path / "riff.mid", track(STRUMS, meta=FOUR)), *BOTH, "--seed", seed)
    assert f"  bar 1   beat {drums[1]['first']} bar 1 of 1, 2 added, 1 left out" in lines


@pytest.mark.parametrize(("pattern", "none"), [(([4, 12], [4, 12], HAT), ""), (([0, 6, 9], [4, 12, 14], HAT), f" and {NO_FIGURE}")])
def test_with_no_kick_written_the_listing_says_it_is_the_picked_beats_own(tmp_path, capsys, pattern, none):
    run = runner(index(tmp_path, only=pattern)[0], tmp_path, capsys)
    made = riff(tmp_path / "riff.mid", track(FLAT, meta=FOUR))
    for flags, whose in ((BOTH, "beats' own"), (BOTH[:1], "beat's own")):
        _, lines, _, song = run(made, *flags, "--force")
        assert lines[-3].startswith(f"  kick: the picked {whose}, the riff asks for none{none}; {SNARES}; ")
        assert steps(merged(song).notes, KICK, 2) == [set(pattern[0])] * 2


GIVE = "goes with --follow: give the riff"
A_FILE = "reads a --follow file, not a typed lane"
ONE_RHYTHM = "pick by one rhythm: --follow or --rhythm"
ALONE = "--follow-hands goes with --follow-kick: without it the picked beats play whole"
RHYTHM = ("--rhythm", "kick=x...............")


@pytest.mark.parametrize(("flags", "message"), [
    (("--follow-hands",), f"--follow-hands {GIVE}"), (("--follow-hands", "--fills"), f"--follow-hands {GIVE}"),
    (("--follow-hands", *RHYTHM), f"--follow-hands {GIVE}"), (("--follow-hands", "--follow-kick"), f"--follow-kick {GIVE}"),
    (("--follow-hands", "--follow-map", "ezbass"), f"--follow-map {GIVE}"),
])
def test_the_switch_is_refused_without_a_riff(drums, tmp_path, capsys, flags, message):
    out = tmp_path / "x.mid"
    rc = main(["generate", "--meter", "4/4", "--bars", "2", "--db", str(drums[0]), "-o", str(out), *flags])
    assert (rc, capsys.readouterr(), out.exists()) == (1, ("", f"groovebin: {message}\n"), False)


@pytest.mark.parametrize(("value", "flags", "message"), [
    (LANE, ("--follow-hands",), f"--follow-hands {A_FILE}"), (LANE, ("--follow-hands", "--fills"), f"--follow-hands {A_FILE}"),
    (LANE, ("--follow-hands", *RHYTHM), f"--follow-hands {A_FILE}"), (LANE, BOTH, f"--follow-kick {A_FILE}"),
    (LANE, ("--follow-hands", "--follow-track", "1"), f"--follow-track {A_FILE}"),
    ("gone.mid", ("--follow-hands",), "no file at gone.mid"),
])
def test_the_switch_is_refused_with_a_typed_lane_and_a_missing_file(follow, tmp_path, value, flags, message):
    rc, lines, err, _ = follow(value, "--meter", "4/4", *flags)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


@pytest.mark.parametrize(("meta", "flags", "message"), [
    (FOUR, ("--follow-hands",), ALONE), (FOUR, ("--follow-hands", "--fills"), ALONE), (THREE, ("--follow-hands",), ALONE),
    (FOUR, ("--follow-hands", "--bars", 0), ALONE), (FOUR, ("--follow-hands", "--role", "chorus"), ALONE),
    (FOUR, ("--follow-hands", *RHYTHM), ONE_RHYTHM), (FOUR, (*BOTH, *RHYTHM), ONE_RHYTHM), (FOUR, (*BOTH, "--fills", *RHYTHM), ONE_RHYTHM),
    (FOUR, (*BOTH, "--fills"), "--follow-kick writes no fill: leave out --fills"),
    (THREE, BOTH, "--follow-kick writes a kick around a snare on beats 2 and 4: riff.mid is in 3/4"),
])
def test_the_switch_is_refused_with_a_file(follow, tmp_path, meta, flags, message):
    rc, lines, err, _ = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=meta)), *flags)
    assert (rc, lines, err) == (1, [], f"groovebin: {message}\n") and not (tmp_path / "out.mid").exists()


def test_the_switch_without_the_kick_is_refused_before_an_output_that_is_there(follow, tmp_path):
    (tmp_path / "out.mid").write_bytes(b"kept")
    rc, _, err, _ = follow(riff(tmp_path / "riff.mid", track(ASKS, meta=FOUR)), "--follow-hands")
    assert (rc, err) == (1, f"groovebin: {ALONE}\n") and (tmp_path / "out.mid").read_bytes() == b"kept"
