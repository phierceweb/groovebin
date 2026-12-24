"""What `generate --follow-kick` writes, in the sentences the usage page states it in, each beside its predicate. Every
predicate is written from its sentence, not from the code, over the notes given and the notes written."""

from collections import Counter
from dataclasses import replace
from fractions import Fraction
from math import floor

from doc_sentences import holds, section

from groovebin.maps import drum_map

OVER = ("`--follow-kick` writes the kick on the notes of a `--follow` file in 4/4, around a snare on beats 2 and 4, over the "
        "hands of one beat or, with `--follow-hands`, of the beats `--follow` alone picks.")
REFUSED = ("A typed lane, which holds no pitch and no velocity, is refused with it, and so is `--fills`; `--follow-hands` is "
           "refused without it.")
STRUM = ("The riff's notes in one eighth note of a bar are one strum: on the first one's sixteenth, with the lowest one's "
         "note and the loudest one's velocity.")
ASKED = ("The riff asks for a kick on a strum with another note than the strum before it, octaves aside; on one with no "
         "strum in the eighth before it, such as the first after a hold or a rest; and on one louder than the strum before "
         "it and, where the eighth after it has a strum, at least as loud as that.")
NOT_ASKED = "It asks for none in the eighth that beat 2 or beat 4 starts."
ROUND = "The strum before a riff's first is its last, and `--bars` repeats or cuts the kicks the whole riff asks for."
FIGURE = ("Between those go the kicks of a real beat: of the pool's beats with a snare or sidestick on beats 2 and 4 of "
          "every bar and nowhere else, the one whose kick is nearest the strums.")
COST = ("A kick or a strum without the other on its sixteenth counts one against a beat; in the eighths beats 2 and 4 "
        "start, each of its kicks counts two and a strum nothing.")
LEFT_OUT = ("That beat's kicks are left out in the eighths beats 2 and 4 start, and in an eighth with no strum right after "
            "an eighth the riff asks for a kick in, the phrase's first eighth coming after its last.")
AHEAD = "A kick of that beat just ahead of a bar line inside the phrase counts on the downbeat after."
WITHOUT = ("With no such beat the kick is the riff's alone, and with no kick from either it is that of the bars the hands "
           "are from.")
HANDS = ("Without `--follow-hands`, the hands and every other drum are one pattern's, played from its first bar in order: of "
         "the pool's beats, the one whose kick and snare, a sidestick not counted, are nearest the riff's kicks and a "
         "snare on beats 2 and 4.")
FOLLOWED = ("With `--follow-hands` they are the ones the same command and seed write without it and without `--follow-kick`, "
            "note for note, less only the cymbals left out below.")
JOINS = "So the pattern can change inside the phrase, and a longer `--bars` can pick other beats for its first bars."
LIFTED = ("With it, where the loudest snare on a beat 2 or a beat 4 is softer than velocity 64, that stroke alone takes the middle "
          "velocity, the higher of two, of the phrase's snares at 64 or more; with none that loud it stays.")
CRASHES = ("A crash, a china or a splash of the picked bars (a note whose term starts `cymbal`, so no hi-hat, ride or choke) "
           "is left out unless it is on beat 2, on beat 4 or on a sixteenth the riff asks for a kick on.")
CRASH_ON = ("Each counts on the sixteenth nearest its start once the timing has moved it, and one just ahead of the phrase's "
            "end on the downbeat of bar 1.")
KEEPS_ALL = "A phrase that would strike them on at least twice as many sixteenths as it has bars keeps every one."
THE_SNARE = "The snare is on beats 2 and 4 of every bar and nowhere else, with no sidestick."
FIRM = "No kick is softer than the middle one of the phrase's kicks at velocity 64 or more."
LEVEL = ("Of beats as near, the one the kick is from, and without `--follow-hands` the one the hands are from, is the one "
         "tagged nearest the riff's tempo by ratio, as above; those hands then go to the seed, and the beat the kick is from is "
         "the same whatever the seed.")
NOT_AHEAD = "Neither beat is chosen by a stroke played just ahead of a bar line."
PLACE = ("The kick is on the sixteenth nearest its strum, so it can be off the notes of a riff that swings or is played "
         "loose, and a bar can play more than 13.1 strokes a second once its kick is written.")
LISTING = ("The listing gives the phrase's strums and how many tracks hold the riff's notes, the kicks the riff asks for, "
           "those filled in and the beat they are from, the strokes added and left out for the kick and snare, the cymbals "
           "left out where any are, and how many of the pool's patterns are a beat, in place of the misses and the changes of "
           "pattern.")
NO_CRASH = "A `--follow-kick` phrase has no fill, so `--crash` adds nothing to it."
SENTENCES = (OVER, REFUSED, STRUM, ASKED, NOT_ASKED, ROUND, FIGURE, COST, LEFT_OUT, AHEAD, WITHOUT, HANDS, FOLLOWED, JOINS,
             LIFTED, CRASHES, CRASH_ON, KEEPS_ALL, THE_SNARE, FIRM, LEVEL, NOT_AHEAD, PLACE, LISTING, NO_CRASH)
CHANGES = ("`generate --follow-kick`: with a `--follow` file in 4/4, a kick written on the riff's notes and filled in from a "
           "real beat's, and a snare on beats 2 and 4, over the hands of one beat or, with `--follow-hands`, of the beats "
           "`--follow` alone picks.",
           "Soft kicks are raised, and with `--follow-hands` soft snares.",
           "A crash off beats 2 and 4 and off the riff's kicks is left out, unless the phrase keeps time on crashes.",
           "The listing gives the kicks the riff asks for, those filled in and the beat they are from, and the cymbals left out.")

API = ("Its `cymbals_left_out` counts the crashes, chinas and splashes of the picked bars left out for being on neither the snare "
       "nor a kick asked for, 0 where the phrase would strike them on at least twice as many sixteenths as it has bars.")
API_PICK = ("Without `pick` the hands are one beat's; pass `pick=functools.partial(riff.pick_riff, riff=bars, bpm=120.0)`, with the "
            "`RiffBar`s of the same notes, for the phrase `--follow-hands` writes.")
API_DISTANCE = "A pick's `distance` is then the one that picker gives."
API_FIRMED = "`firmed(phrase)` is the phrase with no kick softer than the middle one of its kicks at velocity 64 or more."
API_LIFTED = ("With `pick`, the loudest snare on a beat 2 or a beat 4 takes, where it is softer than velocity 64, the middle velocity "
              "of the phrase's snares at 64 or more, as `--follow-hands` writes it.")

STEPS, KIT = 16, "gm"
BACK = {4, 12}
BACK_EIGHTHS = {4, 5, 12, 13}      # the sixteenths of the eighths that beats 2 and 4 start


def unsaid():
    """The sentences the usage page's `generate` section, the library page and the changelog do not hold word for word."""
    text = section("docs/usage.md", "### groovebin generate")
    missing = [sentence for sentence in SENTENCES if not holds(text, sentence)]
    page = section("docs/api.md", "## The pattern library")
    missing += [sentence for sentence in (API, API_PICK, API_DISTANCE, API_LIFTED, API_FIRMED) if not holds(page, sentence)]
    news = section("CHANGELOG.md", "## [0.17.0]", r"\n## \[")
    return missing + [sentence for sentence in CHANGES if not holds(news, sentence)]


def word(pitch, kit=KIT):
    return (drum_map(kit).term(pitch) or "none").split()[0]


def nearest(tick, ppq):
    """The sixteenth nearest ``tick``, the later of two as near."""
    return floor(Fraction(4 * tick, ppq) + Fraction(1, 2))


def strums(notes, ppq):
    """`STRUM`: {the eighth of the riff: (its first note's sixteenth, its lowest note's letter, its loudest velocity)}."""
    eighths = {}
    for n in notes:
        eighths.setdefault(nearest(n.tick, ppq) // 2, []).append(n)
    return {e: (min(nearest(n.tick, ppq) for n in there), min(there, key=lambda n: n.pitch).pitch % 12,
                max(n.velocity for n in there)) for e, there in sorted(eighths.items())}


def asked(struck, bars, reached):
    """`ASKED`, `NOT_ASKED` and the first half of `ROUND`: the sixteenths of the riff's ``bars`` it asks for a kick on."""
    eighths, kicks = list(struck), set()
    for i, e in enumerate(eighths):
        (at, note, loud), before = struck[e], struck[eighths[i - 1]]
        after = struck.get((e + 1) % (8 * bars))
        reasons = {"another note": note != before[1], "none before": (e - 1) % (8 * bars) not in struck,
                   "louder": loud > before[2] and (after is None or loud >= after[2])}
        if at % STEPS in BACK_EIGHTHS:
            reached["a reason in the eighth of 2 or 4"] += any(reasons.values())
            continue
        if any(reasons.values()):
            kicks.add(at)
            reached["asked for: " + " and ".join(r for r, yes in reasons.items() if yes)] += 1
        reached["louder but for the next"] += not any(reasons.values()) and loud > before[2]
        reached["another note, read round"] += i == 0 and reasons["another note"]
    return kicks


def laid(steps, own_bars, bars):
    """`ROUND`'s second half: the riff's sixteenths repeated or cut to ``bars``."""
    return {k * own_bars * STEPS + s for k in range(-(-bars // own_bars)) for s in steps
            if k * own_bars * STEPS + s < bars * STEPS}


def own(pattern, words, bars, *, ahead=False):
    """The sixteenths of the phrase a pattern strikes ``words`` on, laid from its first bar and repeated. A stroke just ahead of
    a bar line is on none (`NOT_AHEAD`), or with ``ahead`` on the next bar's downbeat (`AHEAD`)."""
    return {k * STEPS + s for k in range(bars) for n in pattern[k % len(pattern)].notes
            if word(n.pitch) in words and (s := nearest(n.tick, 960)) < (STEPS + 1 if ahead and k < bars - 1 else STEPS)}


def a_figure(pattern):
    """`FIGURE`'s beats: a snare or sidestick on beats 2 and 4 of every bar and nowhere else."""
    return all(own([bar], ("snare", "sidestick"), 1) == BACK for bar in pattern)


def cost(pattern, places, bars):
    """`COST`."""
    kicks = own(pattern, ("kick",), bars)
    return (sum(s % STEPS not in BACK_EIGHTHS for s in kicks ^ places)
            + 2 * sum(s % STEPS in BACK_EIGHTHS for s in kicks))


def between(kicks, places, asked_for, bars):
    """`LEFT_OUT`: the kicks of a figure that stay."""
    strummed, wanted = {s // 2 for s in places}, {s // 2 for s in asked_for}
    return {s for s in kicks if s % STEPS not in BACK_EIGHTHS
            and not (s // 2 not in strummed and (s // 2 - 1) % (8 * bars) in wanted)}


def off(pattern, asked_for, bars):
    """`HANDS`: the sixteenths a pattern's kick and snare differ on from the riff's kicks and a snare on 2 and 4."""
    backbeat = {k * STEPS + s for k in range(bars) for s in BACK}
    return len(own(pattern, ("kick",), bars) ^ asked_for) + len(own(pattern, ("snare",), bars) ^ backbeat)


def cymbals(strokes, asked_for, bars, reached, kit=KIT):
    """`CRASHES`, `CRASH_ON` and `KEEPS_ALL`: of a phrase's ``strokes`` as its pattern has them, those that are written."""
    struck = {n: nearest(n.tick, 960) % (bars * STEPS) for n in strokes if (drum_map(kit).term(n.pitch) or "").startswith("cymbal")}
    line, on = 2 * bars, set(struck.values())
    if len(on) >= line:
        reached["every crash kept"] += 1
        reached["every crash kept, just"] += len(on) == line
        return strokes
    reached["one sixteenth short of every crash kept"] += len(on) == line - 1
    reached["short of it with as many strokes"] += len(struck) >= line
    return [n for n in strokes if n not in struck or struck[n] % STEPS in BACK or struck[n] in asked_for]


def lifted(played, written, reached):
    """`LIFTED`, of a phrase's snares as they are ``played`` and as they are ``written``; of level strokes, either."""
    loud = sorted(n.velocity for n in played if n.velocity >= 64)
    for s in {nearest(n.tick, 960) for n in (*played, *written)}:
        was, now = ([n for n in strokes if nearest(n.tick, 960) == s] for strokes in (played, written))
        top, allowed = max((n.velocity for n in was), default=0), [was]
        if loud and top < 64 and s % STEPS in BACK:
            middle = loud[len(loud) // 2]
            allowed = [[*was[:i], replace(n, velocity=middle), *was[i + 1:]] for i, n in enumerate(was) if n.velocity == top]
            reached[f"lifted on beat {s % STEPS // 4 + 1}"] += 1
            reached["a softer stroke beside it stays"] += len(was) > len(allowed)
            reached["level strokes"] += len(allowed) > 1
            reached["two middles apart"] += len(loud) % 2 == 0 and middle != loud[len(loud) // 2 - 1]
            reached["the loudest at 63"] += top == 63
        reached["a quiet stroke beside a loud one stays"] += top >= 64 and min(n.velocity for n in was) < 64
        reached["the loudest at 64"] += top == 64
        if Counter(now) not in [Counter(strokes) for strokes in allowed]:
            return False
    reached["no snare at 64"] += not loud
    return True


def firm(velocities):
    """`FIRM`, against the higher of two middle ones, so it holds whichever of them is read."""
    loud = sorted(v for v in velocities if v >= 64)
    return not loud or min(velocities) >= loud[len(loud) // 2]
