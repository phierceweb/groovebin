"""What `generate --rhythm` writes into a phrase's bars, in the sentences the usage page states it in, each beside its
predicate. Every predicate is written from its sentence, not from the code: ``old`` is the phrase's notes as picked
(``sources`` the bar of the phrase each comes from), ``new`` what is written."""

import statistics
from collections import Counter
from functools import cache

from doc_sentences import holds, section

from groovebin.maps import drum_map

SIXTEENTH = 240      # the phrase is written at 960 PPQ
EXACT = ("Then every groove bar plays each lane typed exactly, but for a stroke a fill plays onto its downbeat: the "
         "strokes of that drum on the lane's sixteenths stay as they are, a sixteenth of the lane no stroke of the drum "
         "is on gets one, and the drum's other strokes in the bar are left out.")
SIDESTICK = "With a snare lane the groove bars' sidesticks are left out too, so the typed snare is always a snare."
COUNTED = ("A stroke counts on the sixteenth nearest its start, so one played just ahead of a bar line counts on the "
           "downbeat after it, and one just ahead of the phrase's end on the downbeat of the typed rhythm's next bar, "
           "where nothing is added.")
ADDED = ("A stroke added takes its drum's commonest note among the bar's strokes of that drum, left out or not, at "
         "their median velocity, counting only those at velocity 64 or more where there are any; a bar with no stroke "
         "of that drum takes the phrase's, and a phrase with none the map's `kick` or `snare` at velocity 100.")
REST = "A lane not typed plays as the bar does, and so do the hands and every other drum."
STILL = "With `--fills`, every fourth bar is still the fill nearest the groove bar it replaces."
FILLS = ("A fill plays as it is, and so does a stroke played onto its downbeat; a stroke a fill plays onto the next "
         "downbeat stays too, typed or not.")
LISTING = "The listing adds the strokes added and left out, and the changes of pattern."
MOVED = ("Timing moves up to 5 ticks and velocity up to 6 (a soft kick under `--follow-kick` and a soft snare under "
         "`--follow-hands` by more), and each note ends by the next note of its pitch, so a reader pairs every note-off with its "
         "own note.")
JOINS = ("With `--rhythm` and with `--follow-kick`, `--level` works on the bars before the kick and snare are played over "
         "them, and so does `--crash` with `--rhythm`.")
NO_TOM = "A groove bar that holds a tom is never picked; where every bar left holds one, the phrase is refused."
SENTENCES = (EXACT, SIDESTICK, COUNTED, ADDED, REST, STILL, FILLS, LISTING, MOVED, JOINS, NO_TOM)
CHANGE = ("`generate --rhythm` plays the typed kick and snare exactly in every groove bar, over the picked bars' hands, "
          "toms and other drums, with no sidestick where a snare lane is typed; its listing gives the strokes added and "
          "left out in place of the steps off.")


def unsaid():
    """The sentences the usage page's `generate` section, and the changelog's next release, do not hold word for word."""
    text = section("docs/usage.md", "### groovebin generate")
    missing = [sentence for sentence in SENTENCES if not holds(text, sentence)]
    return missing + [CHANGE] * (not holds(section("CHANGELOG.md", "## [0.16.0]", r"\n## \["), CHANGE))


@cache
def drum(map_name, pitch):
    """Kick, snare or sidestick, as the first word of the map's term for the note, else None."""
    word = (drum_map(map_name).term(pitch) or "").split()[:1]
    return word[0] if word and word[0] in ("kick", "snare", "sidestick") else None


def counted(note, steps):
    """`COUNTED`: the bar and the sixteenth of the sixteenth nearest the note's start."""
    return divmod((note.tick + SIXTEENTH // 2) // SIXTEENTH, steps)


def heard(note):
    """A note as `EXACT` keeps one "as it is": where, on what and how loud. Its end is `MOVED`'s."""
    return note.tick, note.channel, note.pitch, note.velocity


def lane(rhythm, bar, which, steps):
    """The sixteenths typed for ``which`` in the phrase's bar ``bar``, the typed bars repeating."""
    typed = rhythm[bar % len(rhythm)]
    return {s for s in range(steps) if (typed.kick if which == "kick" else typed.snare) >> s & 1}


def ended(notes):
    """`MOVED`'s second clause: no note sounds on past the next start of its channel and pitch."""
    starts = {}
    for n in notes:
        starts.setdefault((n.channel, n.pitch), []).append(n.tick)
    return all(n.tick + n.length <= min((t for t in starts[n.channel, n.pitch] if t > n.tick), default=n.tick + n.length)
               for n in notes)


def check(old, sources, new, *, fills, rhythm, voices, map_name, steps, reached):
    """Every sentence's predicate over one phrase, ``voices`` the drums typed by name. Returns the strokes added and
    those left out, per bar of the phrase, one counted past the last bar on the last."""
    bars = len(fills)
    groove = [not f for f in fills] + [True]           # past the last bar: the typed rhythm's next bar
    before, after = Counter(map(heard, old)), Counter(map(heard, new))
    gone, extra = before - after, after - before
    where = [(counted(n, steps), drum(map_name, n.pitch), sources[i]) for i, n in enumerate(old)]
    added, left = [0] * bars, [0] * bars

    should_go = Counter()           # EXACT, SIDESTICK, COUNTED, FILLS and JOINS: which picked notes stay, as picked
    for n, ((k, s), which, src) in zip(old, where, strict=True):
        out = not fills[src] and groove[k] and (which in voices and s not in lane(rhythm, k, which, steps)
                                                or which == "sidestick" and "snare" in voices)
        role = ("a fill's stroke" if fills[src] else "a stroke onto a fill's downbeat" if not groove[k]
                else f"{which} left out" if out else f"a typed {which} kept" if which in voices
                else f"{which or 'another drum'} kept")
        reached[role + (" past the last bar" if k == bars else " onto the next downbeat" if k > src else "")] += 1
        if out:
            should_go[heard(n)] += 1
            left[min(k, bars - 1)] += 1
    assert gone == should_go, (gone, should_go)
    assert all(n in new for n, (_at, which, _src) in zip(old, where, strict=True)     # REST, ends included
               if which not in voices and not (which == "sidestick" and "snare" in voices))

    for k in range(bars + 1):       # EXACT and COUNTED: each lane typed struck on its sixteenths and no others
        for which in voices:
            want = lane(rhythm, k, which, steps)
            had = {s for (b, s), w, _src in where if b == k and w == which}
            from_fill = {s for (b, s), w, src in where if b == k and w == which and fills[src]}
            got = {s for n in new if drum(map_name, n.pitch) == which for b, s in [counted(n, steps)] if b == k}
            if k == bars:
                assert got <= had and got - from_fill <= want & {0}, (k, which, got)
            elif groove[k]:
                assert got == want | from_fill, (k, which, got, want)
                reached[f"a typed {which} the fill struck"] += bool(want & from_fill)
                for s in sorted(want - had):
                    made = [n for n in new if heard(n) in extra and counted(n, steps) == (k, s)
                            and drum(map_name, n.pitch) == which]
                    assert len(made) == 1, (k, s, made)
                    added[k] += 1
                    stroke(made[0], old, where, k, s, which, map_name=map_name, steps=steps, reached=reached)
        if "snare" in voices and k < bars and groove[k]:            # SIDESTICK
            sides = {s for n in new if drum(map_name, n.pitch) == "sidestick" for b, s in [counted(n, steps)] if b == k}
            assert sides <= {s for (b, s), w, src in where if b == k and w == "sidestick" and fills[src]}, (k, sides)
    assert sum(extra.values()) == sum(added)
    assert ended(new)
    return added, left


def stroke(note, old, where, bar, step, which, *, map_name, steps, reached):
    """`ADDED` and `MOVED`'s first clause, of one stroke added on ``step`` of ``bar``."""
    assert abs(note.tick - (bar * steps + step) * SIXTEENTH) <= 5, note
    ours = [n for n, ((b, _s), w, _src) in zip(old, where, strict=True) if w == which and b == bar]
    everyone = [n for n, (_at, w, _src) in zip(old, where, strict=True) if w == which]
    for kind, strokes in (("the bar's", ours), ("the phrase's", everyone)):
        if strokes:
            loud = [n for n in strokes if n.velocity >= 64]
            reached[f"from {kind} {'loud' if loud else 'quiet'} strokes"] += 1
            counts = Counter(n.pitch for n in loud or strokes)
            assert counts[note.pitch] == max(counts.values()), (note, counts)
            assert abs(note.velocity - statistics.median(n.velocity for n in loud or strokes)) <= 6.5, note
            return
    reached["from the map"] += 1
    assert note.pitch == drum_map(map_name).find(which) and abs(note.velocity - 100) <= 6, note
