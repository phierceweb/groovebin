"""Every combination of `generate`'s riff kinds, riff flags, rhythm, fills, meter and bars, against the usage page's
refusals: a combination a sentence refuses is refused with a line one of them gives and writes nothing, any other is
written. Which of two lines comes first is for the tests of each flag."""

from collections import Counter
from itertools import product

from follow_cli_fixture import KICK, LANE, NOTES, SNARE, library, meter, riff, tempo, track

from groovebin.cli import main
from groovebin.midi import read
from groovebin.song import merged

RIFF_FLAGS = {"--follow-track": ("1",), "--follow-map": ("ezbass",), "--follow-kick": (), "--follow-hands": ()}
OTHERS = {"--fills": (), "--rhythm": ("kick=x...............",)}
IN = {"four.mid": "4/4", "three.mid": "3/4"}


def refusals(kind, flags, sig, bars):
    """The line of each sentence that refuses the command."""
    if kind == "gone.mid":
        return {"no file at gone.mid"}
    given = [flag for flag in RIFF_FLAGS if flag in flags]
    read_in, lines = IN.get(kind, sig), set()
    if kind is None:
        lines |= {f"{flag} goes with --follow: give the riff" for flag in given}
        lines |= {"generate needs --bars N, which only --follow can give in its place"} if bars is None else set()
    if kind == LANE:
        lines |= {f"{flag} reads a --follow file, not a typed lane" for flag in given}
        lines |= {"bar 1 of the riff has 16 step(s): a bar of 3/4 has 12"} if sig == "3/4" else set()
    if read_in is None:
        lines.add("generate needs --meter N/D, which only a --follow file can give in its place")
    if kind is not None and "--rhythm" in flags:
        lines.add("pick by one rhythm: --follow or --rhythm")
    if "--follow-kick" in flags and "--fills" in flags:
        lines.add("--follow-kick writes no fill: leave out --fills")
    if "--follow-hands" in flags and "--follow-kick" not in flags:
        lines.add("--follow-hands goes with --follow-kick: without it the picked beats play whole")
    if kind in IN and "--follow-kick" in flags and read_in != "4/4":
        lines.add(f"--follow-kick writes a kick around a snare on beats 2 and 4: {kind} is in {read_in}")
    if kind in IN and sig not in (None, read_in):
        lines.add(f"--meter {sig}: {kind} is in {read_in}")
    if read_in == "3/4":
        lines.add("no beat bars in the index for meter 3/4")
    return lines


def test_a_command_is_refused_only_where_a_sentence_refuses_it(tmp_path, capsys, monkeypatch):
    db, out = library(tmp_path), tmp_path / "out.mid"
    monkeypatch.chdir(tmp_path)
    riff(tmp_path / "four.mid", track(NOTES, meta=[meter(4, 4), tempo(120, 0)]))
    riff(tmp_path / "three.mid", track(NOTES, meta=[meter(3, 4), tempo(120, 0)]))
    options, said, every, written = {**RIFF_FLAGS, **OTHERS}, Counter(), set(), 0
    for kind, sig, bars, on in product((None, LANE, "gone.mid", *IN), (None, "4/4", "3/4"), (None, "1"),
                                       product((False, True), repeat=len(options))):
        flags = [flag for flag, there in zip(options, on, strict=True) if there]
        argv = ["generate", "--db", str(db), "--seed", "1", "-o", "out.mid", *(a for f in flags for a in (f, *options[f]))]
        for flag, value in (("--follow", kind), ("--meter", sig), ("--bars", bars)):
            argv += [] if value is None else [flag, value]
        rc, (text, err), lines = main(argv), capsys.readouterr(), refusals(kind, flags, sig, bars)
        if lines:
            line = err.removeprefix("groovebin: ").removesuffix("\n")
            assert (rc, text, out.exists()) == (1, "", False) and line in lines, (argv, err)
            said[line] += 1
            every |= lines
            continue
        assert (rc, err, out.exists()) == (0, "", True), (argv, err)
        kicked = [ln for ln in text.splitlines() if ln.startswith("  kick: ")]
        assert len(kicked) == ("--follow-kick" in flags), argv
        if kicked:
            notes = merged(read(out.read_bytes())).notes
            struck = {pitch: {round(n.tick / 240) for n in notes if n.pitch == pitch} for pitch in (KICK, SNARE)}
            assert struck[SNARE] == {k * 16 + s for k in range(1 if bars else 2) for s in (4, 12)} and struck[KICK], argv
        out.unlink()
        written += 1
    assert written >= 40 and set(said) == every
