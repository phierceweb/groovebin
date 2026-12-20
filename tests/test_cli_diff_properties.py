"""`groovebin diff`'s exit and its lines, each sentence beside its predicate, over generated pairs of files. Every
predicate is written from its sentence; the songs it compares are read by the test."""

import io
import json
import re
from collections import Counter, defaultdict
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction

import pytest
from diff_cases import KINDS, case
import doc_sentences

from groovebin.cli import main
from groovebin.midi import read

THE_EXIT = "`diff` exits 0 when it finds no difference, 1 when it finds one, and 2 when it could not compare them."
EVERY_LINE = ("Every line under a track is a difference, and the lines account for every note and event: the first file, less what is "
              "only in it, plus what is only in the second, with each changed note's fields set, holds the second file's "
              "notes and events.")
CASES = 1200
FIELDS = ("velocity", "length", "off_velocity")


def said(sentence):
    return doc_sentences.holds(doc_sentences.section("docs/usage.md", "### groovebin diff"), sentence)


def test_the_usage_says_the_exit_and_every_line_word_for_word():
    assert said(THE_EXIT) and said(EVERY_LINE)


def test_the_help_gives_the_exit_in_the_usages_words(capsys):
    with pytest.raises(SystemExit):
        main(["diff", "--help"])
    assert THE_EXIT.removeprefix("`diff` exits ") in " ".join(capsys.readouterr().out.split())


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pairs")
    found = []
    for seed in range(CASES):
        c = case(seed)
        a, b = folder / f"{seed}a.mid", folder / f"{seed}b.mid"
        a.write_bytes(c.first)
        b.write_bytes(c.second)
        text, record = run(["diff", str(a), str(b)]), run(["diff", str(a), str(b), "--json"])
        found.append((c, read(c.first), read(c.second), text, record))
    return found


def test_every_kind_of_edit_is_in_20_cases_alone_and_20_with_another(runs):
    alone = Counter(c.kinds[0] for c, *_ in runs if len(c.kinds) == 1)
    together = Counter(k for c, *_ in runs if len(c.kinds) > 1 for k in set(c.kinds))
    print("\nkind: alone, with another\n" + "\n".join(f"  {k}: {alone[k]}, {together[k]}" for k in KINDS))
    assert min(alone[k] for k in KINDS) >= 20 and min(together[k] for k in KINDS) >= 20
    assert sum(not c.kinds for c, *_ in runs) >= 100


def test_the_exit_is_0_exactly_when_the_two_songs_read_are_equal(runs):
    for c, first, second, (rc, _, err), (json_rc, _, _) in runs:
        assert (rc, json_rc, err) == (0 if first == second else 1, 0 if first == second else 1, ""), c.seed


def quarters(n, ppq):
    return Fraction(n["tick"], ppq), n["channel"], n["pitch"], n["velocity"], Fraction(n["length"], ppq), \
        n["off_velocity"]


def note_values(part):
    return [(Fraction(n.tick, part.ppq), n.channel, n.pitch, n.velocity, Fraction(n.length, part.ppq), n.off_velocity)
            for n in part.notes]


def event_values(part):
    return [(Fraction(e.tick, part.ppq), e.data) for e in part.events]


def at(values):
    found = defaultdict(list)
    for v in values:
        found[v[0]].append(v)
    return found


def one_out(counter, value, what, seed):
    assert counter[value] > 0, f"seed {seed}: {what} {value} is not in the first file"
    counter[value] -= 1


def rebuilt_track(t, a, b, seed):
    """Track ``t`` of the record applied to the first file's track: its notes and events as counts, its end, and the
    checks that each line is a difference."""
    notes, events = Counter(note_values(a)), Counter(event_values(a))
    for n in t["only_first"]:
        one_out(notes, quarters(n, a.ppq), "a note only in the first", seed)
    for n in t["only_second"]:
        notes[quarters(n, b.ppq)] += 1
    assert not {quarters(n, a.ppq) for n in t["only_first"]} & {quarters(n, b.ppq) for n in t["only_second"]}, seed
    for c in t["changed"]:
        assert c["first"] and all(c["first"][f] != c["second"][f] or f == "length" for f in c["first"]), seed
        key = (Fraction(c["tick"], a.ppq), c["channel"], c["pitch"])
        given = {f: c[f] for f in FIELDS if f in c} | c["first"]
        fits = {v for v in notes if notes[v] and v[:3] == key and all(
            dict(zip(FIELDS, (v[3], v[4] * a.ppq, v[5]), strict=True))[f] == given[f] for f in given)}
        assert len(fits) == 1, f"seed {seed}: a changed note the record does not single out: {c}"
        [old] = fits
        one_out(notes, old, "a changed note", seed)
        new = dict(zip(FIELDS, (old[3], old[4], old[5]), strict=True)) | c["second"]
        if "length" in c["second"]:
            new["length"] = Fraction(c["second"]["length"], b.ppq)
        assert Fraction(new["length"]) != old[4] or "length" not in c["first"], seed
        notes[(*key, new["velocity"], Fraction(new["length"]), new["off_velocity"])] += 1
    for e in t["events_only_first"]:
        one_out(events, (Fraction(e["tick"], a.ppq), bytes.fromhex(e["bytes"])), "an event only in the first", seed)
    for e in t["events_only_second"]:
        events[(Fraction(e["tick"], b.ppq), bytes.fromhex(e["bytes"]))] += 1
    end = Fraction(t["end"][1], b.ppq) if t["end"] and t["end"][1] is not None else (
        None if t["end"] else (a.end and Fraction(a.end, a.ppq)))
    if t["end"]:
        assert [t["end"][0], t["end"][1]] == [a.end, b.end] and Fraction(a.end or 0, a.ppq) != Fraction(b.end or 0, b.ppq)
    return +notes, +events, end


def in_order(t, a, b, seed):
    """Where a position holds the same notes, or events, in both and the record names no order there, the order is
    the same; where it names one, the order differs."""
    for values, ticks in ((note_values, t["notes_reordered"] if t else []), (event_values, t["reordered"] if t else [])):
        first, second = at(values(a)), at(values(b))
        for where, held in first.items():
            named = where * a.ppq in ticks
            if Counter(held) == Counter(second.get(where, [])) and not named:
                assert held == second[where], f"seed {seed}: another order at {where} with no line"
            if named:
                assert held != second.get(where, []), f"seed {seed}: an order line where nothing differs"


def test_the_first_file_with_the_differences_applied_is_the_second(runs):
    for c, first, second, _, (_, out, _) in runs:
        record = json.loads(out)
        assert record["same"] == (first == second), c.seed
        for field, mine, theirs in (("format", first.format, second.format), ("ppq", first.ppq, second.ppq),
                                    ("track_count", len(first.tracks), len(second.tracks))):
            assert record[field] == ([mine, theirs] if mine != theirs else None), (c.seed, field)
        tracks = {t["track"]: t for t in record["tracks"]}
        assert record["tracks_only_first"] == list(range(len(second.tracks) + 1, len(first.tracks) + 1)), c.seed
        assert record["tracks_only_second"] == list(range(len(first.tracks) + 1, len(second.tracks) + 1)), c.seed
        for n, (a, b) in enumerate(zip(first.tracks, second.tracks, strict=False), 1):
            t = tracks.pop(n, None)
            if t is None:
                assert note_values(a) == note_values(b) and event_values(a) == event_values(b), (c.seed, n)
                assert Fraction(a.end or 0, a.ppq) == Fraction(b.end or 0, b.ppq), (c.seed, n)
                continue
            notes, events, end = rebuilt_track(t, a, b, c.seed)
            assert notes == Counter(note_values(b)) and events == Counter(event_values(b)), (c.seed, n)
            assert end == (b.end and Fraction(b.end, b.ppq)), (c.seed, n)
            in_order(t, a, b, c.seed)
            assert t["notes"] == len(a.notes) and t["name"] == a.name, (c.seed, n)
        assert not tracks, c.seed


HEAD = re.compile(r"(.+) -> (.+): (\d+) note\(s\) changed, (\d+) only in the first, (\d+) only in the second, (\d+) "
                  r"other event\(s\) differ(?:, notes in another order at (\d+) tick\(s\))?(?:, (\d+) track end\(s\) "
                  r"differ)?")
ALONE = re.compile(r"track (\d+)(?: '.*')?: only in the (first|second), (\d+) note\(s\), (\d+) other event\(s\)")
TRACK = re.compile(r"track (\d+)(?: '.*')?: (?:(\d+) of (\d+) note\(s\) changed \(([^)]*)\)(?:, |$))?(?:(\d+) only in "
                   r"the first(?:, |$))?(?:(\d+) only in the second(?:, |$))?(?:(\d+) other event\(s\) differ(?:, |$))?"
                   r"(?:notes in another order at (\d+) tick\(s\)(?:, |$))?(its end differs)?")
NOTE_LINE = re.compile(r"  [-+] bar +[\d.]+  ch +\d+  note +\d+  vel")
CHANGE = re.compile(r"(?<=  )(off vel|vel|len) \S+ -> ")
WORDS = {"vel": "velocity", "len": "length", "off vel": "note-off velocity"}


def sections(lines):
    found, current = [], None
    for line in lines[1:]:
        if line.startswith("track "):
            current = [line]
            found.append(current)
        elif current is not None:
            current.append(line)
    return found


def counted(section):
    """What a track's lines under its heading count, by the heading's own words."""
    marks = Counter()
    for line in section[1:]:
        if line.startswith("  ~ "):
            marks["changed"] += 1
            marks.update(WORDS[w] for w in CHANGE.findall(line))
        elif line.startswith(("  - ", "  + ")):
            side = "first" if line[2] == "-" else "second"
            marks[side if NOTE_LINE.match(line) else "events"] += 1
        elif line.endswith("other events in another order"):
            marks["events"] += 1
        elif line.endswith("notes in another order"):
            marks["order"] += 1
        elif line.startswith("  ends "):
            marks["end"] += 1
    return marks


def test_the_counts_on_the_first_line_and_each_track_line_are_the_lines_under_them(runs):
    for c, first, second, (rc, out, _), _ in runs:
        lines = [line for line in out.splitlines() if "note-off(s) in the input" not in line]
        if rc == 0:
            assert len(lines) == 1, c.seed
            continue
        head = HEAD.fullmatch(lines[0])
        assert head, (c.seed, lines[0])
        total = Counter()
        for section in sections(lines):
            if alone := ALONE.fullmatch(section[0]):
                n, side, notes, events = int(alone[1]), alone[2], int(alone[3]), int(alone[4])
                part = (first if side == "first" else second).tracks[n - 1]
                assert (notes, events, len(section)) == (len(part.notes), len(part.events), 1), c.seed
                total.update({side: notes, "events": events})
                continue
            got = TRACK.fullmatch(section[0])
            assert got and section[0] != f"track {got[1]}: ", (c.seed, section[0])
            marks = counted(section)
            fields = Counter({w: int(k) for k, w in (p.split(" ", 1) for p in got[4].split(", "))} if got[4] else {})
            assert int(got[2] or 0) == marks["changed"] and fields == Counter(
                {w: marks[w] for w in WORDS.values() if marks[w]}), (c.seed, section)
            assert not got[3] or int(got[3]) == len(first.tracks[int(got[1]) - 1].notes), c.seed
            mine = {"first": int(got[5] or 0), "second": int(got[6] or 0), "events": int(got[7] or 0),
                    "order": int(got[8] or 0), "end": int(bool(got[9]))}
            assert {k: marks[k] for k in mine} == mine, (c.seed, section)
            total.update(mine | {"changed": marks["changed"]})
        assert [int(head[i] or 0) for i in range(3, 9)] == [total[k] for k in (
            "changed", "first", "second", "events", "order", "end")], (c.seed, lines[0])


def test_no_two_lines_of_a_track_read_the_same_unless_they_stand_for_equal_notes_or_events(runs):
    for c, *_, (_, out, _), (_, record, _) in runs:
        tracks = {t["track"]: t for t in json.loads(record)["tracks"]}
        for section in sections(out.splitlines()):
            repeats = sum(k - 1 for k in Counter(section[1:]).values())
            if not repeats:
                continue
            t = tracks[int(section[0].split()[1].rstrip(":"))]
            equal = sum(k - 1 for side in ("only_first", "only_second", "events_only_first", "events_only_second")
                        for k in Counter(json.dumps(x, sort_keys=True) for x in t[side]).values())
            assert repeats <= equal, (c.seed, section)
