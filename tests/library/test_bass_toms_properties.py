"""library.bass_toms over generated drum parts, charts and options: each promise of the usage page's section on
`--follow-toms`, read from its words, with those words pinned beside the checks."""

from __future__ import annotations

from itertools import pairwise

import pytest
from doc_sentences import holds, section
from tom_cases import BELL, HANDS, KICK, SNARE, TOMS, Case, case

from groovebin.harmony import chart, chart_spans, parse_key
from groovebin.library.bass_drums import bass_by_rules
from groovebin.library.bass_toms import follow_toms, tom_fills
from groovebin.maps import note_map

PAGE = {
    "fills": ("A bar has a tom fill where two tom strokes or more come after its last hi-hat, ride or cymbal stroke, from the next beat "
              "on, and the next bar does not have one too."),
    "counts": ("The hi-hat's pedal is no such stroke, strokes under 30 milliseconds apart count as one, and a stroke up to a 32nd note "
               "ahead of a beat or a bar line counts on it."),
    "run": ("From the fill's first tom to the end of its bar, the line gives way to a run: a note on each tom and kick stroke, and with "
            "`--on kick,snare` each snare stroke, 14 softer than the stroke and within 88 to 112."),
    "lands": "The run goes down the scale by step onto the bass note of the next bar's chord.",
    "own": "That is the line's own note where it has one within a 32nd note of the downbeat, else one added there.",
    "changes": ("Where the chart's bass note changes in the run, the run's next note, or one up to a 32nd note ahead of the change, is the "
                "new bass note, and the run goes on from it toward the next one, upward where the next is higher."),
    "inside": "A run stays inside `--low` to `--high`, or to G3 where `--high` is not given (G4 with `--map ezbass`).",
    "octaves": ("Where the note it lands on leaves fewer steps under the top than the run has notes, that note goes down by octaves, as "
                "far as `--low` allows, until there are enough."),
    "repeat": "Where there are still too few, notes repeat.",
    "bell": ("Where the last of them is a stroke of a ride's bell, from the bar's second beat on, and there is no other in its beat or the beat "
             "before, it is part of the fill."),
    "quick": ("Where two notes of the run would be under 75 milliseconds apart at the drum file's tempo, as in a quick fill, the run plays only "
              "the strokes within a 32nd note of one of the bar's eighth notes."),
    "left": ("The line stays as it was in a fill where that leaves fewer than two strokes, or two still under 75 milliseconds apart, and in one "
             "where the chart has a rest in the fill or on the downbeat after it."),
    "skipped": "Such a fill still counts for `2` and `3`.",
    "rests": "No note of a run starts in a rest: a stroke in one just ahead of the fill is played at the start of the chord after it.",
    "last": ("In the drums' last bar the run heads for the chord the chart gives next, or for the last chord with `--roots-from`, and no "
             "note is added after it."),
    "counted": ("A run's notes are in its count of notes, but not in its counts of notes on kicks and on snares, approach notes, pushes and "
                "mutes.")}


def test_the_page_says_what_is_checked_here():
    text = section("docs/usage.md", "`--follow-toms` has the bass run down", r"\n`--library` picks")
    assert [name for name, sentence in PAGE.items() if not holds(text, sentence)] == []


def seconds(c: Case, a: int, b: int) -> float:
    return c.tempos.seconds(b, c.meters.ppq) - c.tempos.seconds(a, c.meters.ppq)


def one_for_a_flam(c: Case, strokes):
    kept = []
    for n in strokes:
        if kept and seconds(c, kept[-1][0], n.tick) < 0.030 - 1e-9:
            kept[-1][1].append(n.velocity)
        else:
            kept.append((n.tick, [n.velocity]))
    return kept


def page_fills(c: Case, bells=True):
    """Each bar with a tom fill, from the page's words: its number, first tom, the bar's end, and whether it is whole."""
    ppq, (num, den) = c.meters.ppq, c.meters.meter_at(0)
    size, early = ppq * 4 * num // den, ppq // 8
    beat = ppq * 4 / den * (3 if den == 8 and num % 3 == 0 and num > 3 else 1)
    found = {}
    for b in range(c.bars + 1):
        mine = [n for n in c.drums if b * size <= n.tick + early < (b + 1) * size]
        beats = [round(i * beat) for i in range(int(size / beat) + 2)]
        hands = sorted((n.tick + early - b * size, n.pitch == BELL) for n in mine if n.pitch in (*HANDS, BELL))
        if bells and hands and hands[-1][1]:                                                # a last bell with none beside it nor in the beat before
            its = max(t for t in beats if t <= hands[-1][0])
            if its and not any(t >= beats[beats.index(its) - 1] for t, _ in hands[:-1]):
                hands.pop()
        start = 0 if not hands else next(t for t in beats if t > hands[-1][0])      # the first beat after the last of them
        toms = one_for_a_flam(c, [n for n in mine if n.pitch in TOMS and n.tick + early - b * size >= start])
        if start < size and len(toms) >= 2:
            found[b + 1] = (b * size + start, toms[0][0], (b + 1) * size, start == 0)
    return [(b, *f) for b, f in found.items() if b + 1 not in found]


@pytest.fixture(scope="module")
def written():
    """Each case with a chord in its chart: the line, the line with the runs, and what was followed."""
    out = []
    for number in range(2000):
        c = case(number)
        given = chart(c.text, rests=True)
        spans = chart_spans(given, c.meters, max(c.meters.bar_of(n.tick) for n in c.drums))
        try:
            line = bass_by_rules(c.drums, drum_map="addictive-drums-2", meters=c.meters, chart=given, seed=number, register=c.register,
                                 snares=c.snares, bass_map=note_map("ezbass") if c.options["mute"] else None, **c.options)
        except ValueError as e:
            assert any(w in str(e) for w in ("only rests", "no notes", "32nd note or less", "a register")), (number, str(e))
            continue
        new, runs = follow_toms(line, c.drums, drum_map="addictive-drums-2", meters=c.meters, tempos=c.tempos, spans=spans, chart=given,
                                which=c.which, register=(c.register[0], c.top), snares=c.snares,
                                bass_map=note_map("ezbass") if c.options["mute"] else None)
        out.append((c, given, spans, line, new, runs))
    return out


def split(c, line, new):
    """The notes of either that are not mutes."""
    mute = note_map("ezbass").find("keyswitch repeat loud mute")
    return [[n for n in x.notes if not (c.options["mute"] and n.pitch == mute)] for x in (line, new)]


def test_the_fills_are_the_ones_the_page_describes(written):
    seen = whole = rung = 0
    for c, *_ in written:
        got = [(f.bar, f.start, f.first, f.end, f.large) for f in tom_fills(c.drums, drum_map="addictive-drums-2", meters=c.meters, tempos=c.tempos)]
        assert got == page_fills(c), c.number
        seen, whole, rung = seen + len(got), whole + sum(f[-1] for f in got), rung + (got != page_fills(c, bells=False))
    assert len(written) > 1300 and seen > 1300 and whole > 300 and rung > 40, (len(written), seen, whole, rung)


def asked_for(c):
    fills = page_fills(c)
    return [f for f in fills if f[-1]] if c.which == "large" else [f for i, f in enumerate(fills, 1) if i % c.which == 0]


def run_strokes(c, spans, first, end):
    voices = (KICK, *TOMS, *((SNARE,) if c.snares else ()))
    hits = one_for_a_flam(c, [n for n in c.drums if n.pitch in voices and first <= n.tick < end - c.meters.ppq // 8])
    hits = [(t if any(s.start <= t < s.end for s in spans) else min((s.start for s in spans if s.start > t), default=t), v) for t, v in hits]
    line, eighth = c.meters.bar_line(c.meters.bar_of(end - 1)), c.meters.ppq / 2
    on_eighths = [(t, v) for t, v in hits if min((t - line) % eighth, -(t - line) % eighth) <= c.meters.ppq / 8]
    return on_eighths if closest(c, hits) < 0.075 - 1e-9 and len(on_eighths) > 1 else hits


def closest(c, hits):
    return min(seconds(c, a[0], b[0]) for a, b in pairwise(hits))


def test_which_are_followed_and_which_left_alone(written):
    reasons = {"rest": 0, "close": 0, "followed": 0, "quick": 0}
    for c, _given, spans, line, new, runs in written:
        expected, left, last = [], [], c.meters.bar_of(max(n.tick for n in c.drums))
        for bar, start, first, end, _large in asked_for(c):
            hits = run_strokes(c, spans, first, end)
            in_rest = any(not any(s.start <= t < s.end for s in spans) for t in range(start, min(end, spans[-1].end) if bar == last else end))
            after = _given[last % len(_given)][0] is None if bar == last else not any(s.start <= end < s.end for s in spans)
            if in_rest or after or (bar == last and spans[-1].end < end):
                left.append((bar, None))
            elif closest(c, hits) < 0.075 - 1e-9:
                left.append((bar, int(round(closest(c, hits) * 1000, 6))))
            else:
                expected.append((bar, len(hits)))
                voices = [n for n in c.drums if first <= n.tick < end - c.meters.ppq // 8 and n.pitch in (KICK, *TOMS, *((SNARE,) if c.snares else ()))]
                reasons["quick"] += len(hits) < len(one_for_a_flam(c, voices))
        assert (runs.asked, list(runs.runs), list(runs.left)) == (len(asked_for(c)), expected, left), c.number
        reasons["rest"] += sum(gap is None for _, gap in left)
        reasons["close"] += sum(gap is not None for _, gap in left)
        reasons["followed"] += len(expected)
        if not expected:
            assert new == line, c.number
    assert min(reasons.values()) > 60, reasons


def regions(c, runs):
    return [(bar, first, end) for bar, _s, first, end, _l in page_fills(c) if bar in dict(runs.runs)]


def test_a_run_is_a_note_on_each_stroke_14_softer_and_the_rest_of_the_line_is_as_it_was(written):
    landings = {"own": 0, "added": 0}
    for c, _given, spans, line, new, runs in written:
        early, (was, now) = c.meters.ppq // 8, split(c, line, new)
        last = c.meters.bar_of(max(n.tick for n in c.drums))
        touched = set()
        for bar, first, end in regions(c, runs):
            run = [n for n in now if first - early <= n.tick < end - early]
            hits = run_strokes(c, spans, first, end)
            for before in [n for n in now if n.tick < run[0].tick][-1:]:
                kept = next(s.end for s in spans if s.start <= before.tick < s.end)
                while any(s.start == kept for s in spans) and kept < run[0].tick:
                    kept = next(s.end for s in spans if s.start == kept)
                assert before.end == min(run[0].tick, before.tick + 2 * c.meters.ppq, kept), c.number
            assert [(n.tick, n.velocity) for n in run] == [(t, min(max(max(v) - 14, 88), 112)) for t, v in hits], c.number
            touched |= {n.tick for n in (*was, *now) if first - early <= n.tick < end - early}
            by_line, landed = ([n for n in x if end - early <= n.tick <= end + early] for x in (was, now))
            if bar < last:
                chord = next(s.chord for s in spans if s.start <= end < s.end)
                assert landed[0].pitch % 12 == chord.lowest, c.number
                assert [n.tick for n in landed] == ([n.tick for n in by_line] or [end]), c.number
                landings["own" if by_line else "added"] += 1
                if not by_line:
                    assert landed[0].velocity == run[-1].velocity, c.number
                    before = [n.pitch for n in was if n.tick < first - early][-1:]
                    near = min((p for p in range(c.register[0], c.top + 1) if p % 12 == chord.lowest),
                               key=lambda p: abs(p - before[0]) if before else 0)
                    assert not before or abs(landed[0].pitch - before[0]) == abs(near - before[0]) or (
                        len(step_down(runs.key.pitch_classes, c.top, landed[0].pitch + 12, len(run))) < len(run)), c.number
                touched.add(landed[0].tick)
            else:
                assert landed == by_line, c.number
        assert [(n.tick, n.pitch, n.velocity) for n in was if n.tick not in touched] == [
            (n.tick, n.pitch, n.velocity) for n in now if n.tick not in touched], c.number
    assert landings["own"] > 150 and landings["added"] > 50, landings


def step_down(scale, top, end, count):
    """``count`` pitches by step down to ``end``, or all there are."""
    return [p for p in range(end + 1, top + 1) if p % 12 in scale][:count][::-1]


def test_a_run_goes_down_the_scale_by_step_or_repeats_and_plays_the_charts_changes(written):
    plain = changed = repeated = lowered = closing = 0
    for c, _given, spans, line, new, runs in written:
        early, (was, now), low = c.meters.ppq // 8, split(c, line, new), c.register[0]
        scale, last = runs.key.pitch_classes, c.meters.bar_of(max(n.tick for n in c.drums))
        for bar, first, end in regions(c, runs):
            run = [n for n in now if first - early <= n.tick < end - early]
            assert all(low <= n.pitch <= c.top for n in run), c.number
            changes = {}
            for before, s in zip([None, *spans], spans, strict=False):
                if s.start >= first - early and (before is None or before.chord.lowest != s.chord.lowest):
                    for i, n in enumerate(run):
                        if n.tick >= s.start - early:
                            changes[i] = s.chord.lowest
                            break
            landing = [n.pitch for n in now if end - early <= n.tick <= end + early][:1] if bar < last else []
            assert {i: run[i].pitch % 12 for i in changes} == changes, c.number
            if not changes and landing:
                pitches = [n.pitch for n in run]
                steps = step_down(scale, c.top, landing[0], len(run))
                assert pitches == steps if len(steps) == len(run) else sorted(set(pitches), reverse=True) == steps, c.number
                assert pitches == sorted(pitches, reverse=True) and max((pitches.count(p) for p in pitches), default=0) <= len(run) // max(len(steps), 1) + 1
                own = [n.pitch for n in was if end - early <= n.tick <= end + early]
                if len(steps) < len(run):
                    assert landing[0] - 12 < low, c.number
                    repeated += 1
                if own and own[0] % 12 == landing[0] % 12 and landing[0] < own[0]:
                    assert len(step_down(scale, c.top, landing[0] + 12, len(run))) < len(run), c.number
                    lowered += 1
                plain += 1
            elif not changes:                                     # the last bar: down to the chord that comes next
                pitches, after = [n.pitch for n in run], _given[last % len(_given)][0].lowest
                goals = [p for p in range(low, c.top + 1) if p % 12 == after]
                assert any(pitches == step_down(scale, c.top, p, len(run)) or sorted(set(pitches), reverse=True)
                                                   == step_down(scale, c.top, p, len(run)) for p in goals), c.number
                closing += 1
            else:
                marks = [*sorted(changes), *([len(run)] if landing else [])]
                pitches = [n.pitch for n in run] + landing
                for i, j in pairwise(marks):
                    between = pitches[i:j + 1]
                    assert between in (sorted(between), sorted(between, reverse=True)), c.number
                    way = [p for p in range(min(between) + 1, max(between)) if p % 12 in scale]
                    way = way if between[-1] > between[0] else way[::-1]
                    steps = way[len(way) - len(between) + 2:] if len(between) - 2 <= len(way) else way
                    assert [p for p, before in zip(between[1:-1], between, strict=False) if p != before] == steps, c.number
                changed += 1
    assert plain > 120 and changed > 250 and repeated > 10 and lowered > 12 and closing > 20, (plain, changed, repeated, lowered, closing)


def test_the_line_is_one_note_at_a_time_inside_the_chords_and_the_counts_leave_the_runs_out(written):
    for c, _given, spans, line, new, runs in written:
        _was, now = split(c, line, new)
        assert all(a.end <= b.tick for a, b in pairwise(now)) and all(n.length >= 1 for n in now), c.number
        assert all(n.length <= 2 * c.meters.ppq for n in now), c.number
        assert all(any(s.start <= n.tick < s.end for s in spans) for n in now), c.number
        assert not any(n.tick < s.start < n.end and (e := max((x.end for x in spans if x.end <= s.start), default=0)) < s.start and n.end > e
                       for n in now for s in spans), c.number                  # none rings into a rest
        spared = [t for t, what in new.origins]
        ticks = {what: [t for t, w in new.origins if w == what] for what in ("kick", "snare", "approach", "push", "mute")}
        assert (new.on_kicks, new.on_snares or 0, new.approaches, new.pushes or 0, new.mutes) == tuple(len(ticks[w]) for w in ticks), c.number
        early = c.meters.ppq // 8
        for _bar, first, end in regions(c, runs):
            assert not any(first - early <= t < end - early for t in spared), c.number
        followed = regions(c, runs)
        struck = [n.tick for n in now if any(first - early <= n.tick <= end + early for _b, first, end in followed)]
        assert list(new.origins) == [
            (t, what) for t, what in line.origins if not any(first - early <= t < end - early for _b, first, end in followed)
            and not (what == "mute" and any(abs(t - tick) <= early for tick in struck))], c.number


def test_a_key_given_is_the_scale(written):
    checked = 0
    for c, given, spans, line, _new, _runs in written[:300]:
        new, runs = follow_toms(line, c.drums, drum_map="addictive-drums-2", meters=c.meters, tempos=c.tempos, spans=spans, chart=given,
                                key=parse_key("F# major"), register=(c.register[0], c.top), snares=c.snares)
        lows = {s.chord.lowest for s in spans} | {ch.lowest for bar in given for ch in bar if ch}
        for bar, first, end in regions(c, runs):
            run = [n for n in split(c, line, new)[1] if first <= n.tick < end - c.meters.ppq // 8]
            assert all(n.pitch % 12 in runs.key.pitch_classes | lows for n in run), (c.number, bar)
            checked += 1
    assert checked > 60
