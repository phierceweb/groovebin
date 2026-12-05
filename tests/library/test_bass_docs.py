"""The bass section's sentences that the bass rules' tests check, pinned word for word where they stand, and the
terms the section defines, defined once."""

import re

import pytest
from bass_cases import says
from doc_sentences import BLOCKS, section

U, C, D, A = "docs/usage.md", "CHANGELOG.md", "bass_line", "docs/api.md"
A_CHANGE = "A change, in these rules, is a new bass note: `Am` to `Am7` is none, `C` to `C/E` is one."
A_REST = ("A `-` or `N.C.` in the chart, written exactly so, is a rest: it takes a chord's share of its bar (`| A5 - |` is "
          "half a bar of A5 and half a bar of rest), and no note starts or rings in it, whatever the drums play there.")
SNARE_OPEN = ("With `--map ezbass`, `--mute` puts EZbass's loud-mute keyswitch, as its own \"snare to mute\" does, on "
              "each snare the bass leaves open: one inside the chords with no note of the line, keyswitches aside, "
              "starting within a 32nd note of it.")
UNITS = ("A sixteenth is a quarter of the drum file's ticks per quarter note, an eighth half of them and a 32nd an "
         "eighth of them, each rounded down.")
SNAP = ("A note that a stroke in the chords would put within a 32nd note of any of these is played there instead: the "
        "first chord's start, a change, and where the chords come back after a rest.")
EARLY = ("A kick, or a snare with `--on kick,snare`, in a rest a 32nd note or less before the chord after it can give "
         "that chord its bass note, at that chord's start.")
CHORDS_ROW = "| `--chords CHART` | the chords, a chart that repeats when shorter than the drums; `-` or `N.C.` is a rest |"
NOT_NOTES = ("The `--mute` keyswitches are not notes in these rules: none is the note before another or the next note, "
             "and each ends by the next keyswitch, the next rest or the end of the last chord.")
SENTENCES = {   # the sentence, where it is, and a sentence it must share its paragraph or list item with
    "the rules' lead-in": ("Writes a bassline over a drum file's kicks and a chord chart, by rules measured on EZbass's "
                           "grooves and the chords they are labelled with:", (U,)),
    "a change": (A_CHANGE, (U,)),
    "a sixteenth": (UNITS, (U,), A_CHANGE),
    "a sixteenth, its docstring": ("A sixteenth is ``ppq // 4`` ticks, an eighth ``ppq // 2`` and a 32nd ``ppq // 8``.",
                                   (D,)),
    "a rest": (A_REST, (U,)),
    "a rest, the --chords row": (CHORDS_ROW, (U,)),
    "the 32nd snap": (SNAP, (U,), A_REST),
    "a stroke just before the chord after a rest": (EARLY, (U,), A_REST),
    "a stroke just before the chord after a rest, its docstring": ("A stroke in ``kicks`` or ``snare_hits`` in a rest "
                                                                   "a 32nd or less before the chord after it can give "
                                                                   "that chord its bass note, at that chord's start.", (D,)),
    "a stroke just before the chord after a rest, CHANGELOG": ("The usage page and `bass_line`'s docstring say that a "
                                                               "kick, or a snare given notes, in a rest a 32nd note or "
                                                               "less before the chord after it can give that chord its "
                                                               "bass note.", (C,)),
    "the 32nd refusal": ("The rules refuse chords that start a 32nd note or less apart, the same chord repeated "
                         "included.", (U,), A_CHANGE),
    "a PPQ below 8": ("The rules refuse a drum file with fewer than 8 ticks a quarter note, and a chart bar with more "
                      "chords and rests than ticks.", (U,), A_CHANGE),
    "a PPQ below 8, its docstring": ("It refuses a ``ppq`` below 8.", (D,)),
    "a PPQ below 8, CHANGELOG": ("`bass` by rules refuses a drum file with fewer than 8 ticks a quarter note, naming "
                                 "it.", (C,)),
    "a bar with no tick for a chord, CHANGELOG": ("`harmony.chart_spans`, and with it `bass`, `analyze` and `transform "
                                                 "--preset follow`, refuses a chart bar with more chords and rests than "
                                                 "ticks.", (C,)),
    "the 32nd refusal, its docstring": ("It refuses chords that start a 32nd note or less apart, the same chord "
                                        "repeated included.", (D,)),
    "the 32nd refusal, by rules": ("`bass` by rules refuses chords that start a 32nd note or less apart, the same "
                                   "chord repeated included.", (C,)),
    "any order": ("The chords (``spans``) may come in any order; a chord with no length, and chords that overlap, are "
                  "refused before anything else.", (D,)),
    "any order, CHANGELOG": ("`library.bass_rules.bass_line` gives the same line for its chords in any order, and "
                             "refuses a chord with no length and chords that overlap.", (C,)),
    "a keyswitch's end": ("A `bass --mute` keyswitch ends by the next rest or the end of the last chord, as the "
                          "line's notes do, and by the next keyswitch.", (C,)),
    "a snare left open": (SNARE_OPEN, (U,)),
    "keyswitches are not notes": (NOT_NOTES, (U,), SNARE_OPEN),
    "mute refused with snare notes": ("`--mute` is refused with `--on kick,snare`.", (U,), SNARE_OPEN),
    "the --mute row": ("| `--mute` | the map's loud-mute keyswitch on each snare inside the chords with no note of the "
                       "line, keyswitches aside, starting within a 32nd note of it; not with `--library` or `--on "
                       "kick,snare` |", (U,)),
    "keyswitches are not notes, its docstring": ("Keyswitches are not notes in these rules: none is the note before "
                                                 "another or the next note, and each ends by the next keyswitch, the "
                                                 "next rest or the end of the last chord.", (D,)),
    "a keyswitch on every snare": ("``mute`` is a keyswitch on every snare inside the chords with no note of the line, "
                                   "keyswitches aside, starting within a 32nd of it.", (D,)),
    "the --mute correction": ("The usage page and the `--mute` refusal no longer say that `--on kick,snare` leaves no "
                              "snare open.", (C,)),
    "the callers' push": ("`library.bass_rules.bass_line(kicks, snares, spans, ppq, seed=)` writes a line by rules — "
                          "`snare_hits=` puts notes on the snare strokes too, `root_only=True` plays the chord's bass "
                          "note in place of the chord tones drawn by rate, and `push=True` has a note in the eighth "
                          "before a change of bass note, or a 32nd ahead of that eighth, play the new one.", (A,)),
    "the callers' refusals": ("Among the inputs it refuses are a `ppq` below 8, a chord with no length, chords that "
                              "overlap and chords that start a 32nd note or less apart.", (A,)),
    "a keyswitch refused with snare notes": ("``mute`` is refused with ``snare_hits``.", (D,)),
    "nothing past the last chord": ("The rules let no note ring past the last chord either.", (U,), A_REST),
    "the chord after a rest": ("The chord after a rest gets no note of its own: the first note in it, or, if it has "
                               "none, in the chords straight after it that keep its bass note, is that bass note and is "
                               "never pushed.", (U,), A_REST),
    "the chord after a rest, its docstring": ("A gap between the chords, or before the first, is a rest: no note "
                                              "starts or rings in it, and the chord after it gets no note of its own: "
                                              "its first note is its bass note.", (D,)),
    "a stroke in the rest after a chord a 32nd long": ("In `bass` by rules, a stroke in the rest after a chord a 32nd "
                                                       "note long or less, with no other stroke within a 32nd note of "
                                                       "it, is no longer played on that chord; it can give the chord "
                                                       "after the rest its bass note.", (C,)),
}


@pytest.mark.parametrize(("sentence", "where"), [(k, w) for k, (_t, places, *_b) in SENTENCES.items() for w in places])
def test_the_sentences_these_tests_check_are_the_ones_the_docs_give(sentence, where):
    text, _places, *beside = SENTENCES[sentence]
    assert says(where, text, *beside)


SUBJECT, ASIDE = r"\b(?:(?:a|an|the|each|every|one)\s+)?", r"(?:\s+\w+)?(?:,[^,.]*,)?"
VERB = r"\s+(?:is|are|means?|equals?|counts?\s+as)\b"
TAKES = r"\b(?:count\w*|treat\w*|read\w*|tak\w*|took)\b"
AS = rf"{TAKES}[^.]*?\b(?:as|for)\s+(?:a\s+|an\s+|one\s+)?"
IS = r"\b(?:is|are)\s+(?:\w+\s+){0,2}"
DEFINED = (     # a sentence that defines a term, and what another definition of it would match
    (A_CHANGE, rf"{SUBJECT}changes?(?:\s+of\s+[^\s.]+(?:\s+[^\s.]+)?)?{ASIDE}{VERB}|(?:{AS}|{IS})changes?\b"),
    (UNITS, rf"{SUBJECT}(?:sixteenth|eighth|32nd)s?(?:\s+notes?)?{ASIDE}{VERB}|(?:{AS}|{IS})(?:sixteenth|eighth|32nd)s?\b"),
    (A_REST, rf"{SUBJECT}rests?{ASIDE}{VERB}|(?:{AS}|{IS})rests?\b"),
    (NOT_NOTES, r"\bkeyswitch(?:es)?\s+(?:is|are)\s+not\s+(?:a\s+)?notes?\b"),
)
A_NOTE = (r"\bkeyswitch(?:es)?\b(?:\s+[^\s.]+)?\s+(?:is|are|counts?|becomes?|(?:can|may|could|might|will|would)\s+be)"
          r"(?!\s+not\b)\b[^.]*?\bnotes?\b"
          rf"|{TAKES}[^.]*?\bkeyswitch(?:es)?\b[^.]*?\b(?:as|for)\s+(?:a\s+)?notes?\b")
RESTATED = (CHORDS_ROW,)   # flag-table rows that restate a definition, pinned above
END = re.compile(r"\.(?=[)\"'*_]*\s+[A-Z])")
ABBREVIATIONS = re.compile(r"(?<![^\W_])(?:e\.g|i\.e)\.")


def matches(pattern, block):
    """Each match of ``pattern`` in ``block``, any case, with every full stop that ends no sentence hidden from it: one
    ends a sentence where ``END`` finds it, unless it closes ``e.g.`` or ``i.e.`` with no letter or digit before it."""
    ends = {m.start() for m in END.finditer(block)} - {m.end() - 1 for m in ABBREVIATIONS.finditer(block)}
    unstopped = "".join("\0" if c == "." and i not in ends else c for i, c in enumerate(block))
    return [block[m.start():m.end()] for m in re.finditer(pattern, unstopped, re.IGNORECASE)]


def other_definitions(whole):
    """Each defining sentence that does not stand exactly once in ``whole``, and each other match of a definition of
    its term, or of a keyswitch as a note, inside one sentence of a paragraph, list item or table row, any case."""
    text = " ".join(whole.split())
    for row in RESTATED:
        text = text.replace(row, "")
    found = [sentence for sentence, _other in DEFINED if text.count(sentence) != 1]
    blocks = [b for b in (" ".join(b.split()) for b in re.split(BLOCKS, whole)) if b not in RESTATED]
    for sentence, other in DEFINED:
        found += [m for b in blocks for m in matches(other, b.replace(sentence, ""))]
    return found + [m for b in blocks for m in matches(A_NOTE, b)]


def test_each_term_the_rules_define_is_defined_once_in_the_forms_listed():
    """The forms: "X is", "X means", "X equals" and "X counts as", and the same of Xs ("Xs are", "Xs mean", "Xs equal",
    "Xs count as"), with an article or none, then one word or none and an aside between commas or none before the
    verb, and "change of Y is" with one or two words for Y; "is X" and "are Xs", with up to two words between; a word
    starting "count", "treat", "read" or "tak", or "took", with "as X" or "for X" after it in the same sentence; a
    second "keyswitches are not notes"; a keyswitch, with one word after it or none, that "is", "are", "counts",
    "becomes" or "can", "may", "could", "might", "will" or "would" "be" a note, or that is counted, treated, read or
    taken as or for one. Each lies inside one sentence of a paragraph, list item or table row. A sentence ends at a
    full stop followed, past any `)`, `"`, `'`, `*` and `_`, by a space and a capital A to Z, unless the full stop
    closes `e.g.` or `i.e.` with no letter or digit before it; every other full stop, and every question or exclamation
    mark, is inside a sentence, so a form split across one is read as one sentence: reword it. A sentence in one of
    these forms counts whether or not it defines anything ("a note that is in a rest"): reword it. Other wordings ("we
    call a gap a rest") are not caught."""
    assert other_definitions(section(U, "### groovebin bass\n")) == []


BASS = "### groovebin bass\n"


@pytest.mark.parametrize("added", [
    A_CHANGE, A_REST, UNITS, NOT_NOTES,
    "A change of chord is any new chord symbol, so `Am` to `Am7` is one.",
    "Changes are new chord symbols.",
    "The rules count `Am` to `Am7` as a change.",
    "The rules took `Am` to `Am7` for a change.",
    "Changes mean new bass notes.",
    "Changes equal new bass notes.",
    "Rests are the chart's `-` alone; `N.C.` reads as a chord.",
    "A rest, here, means any gap between chords.",
    "A rest counts as a gap between chords.",
    "Rests count as gaps.",
    "The rules read a gap as a rest.",
    "Sixteenths are counted at 960 ticks a quarter note, whatever the file.",
    "An eighth note equals 480 ticks.",
    "The rules treat each `--mute` keyswitch as a note: one can be the note before another.",
    "A keyswitch counts as a note here.",
    "Keyswitches are not notes, whatever the map says.",
    "| `--seed N` | a change is any new chord symbol here; a rest is any gap |",
    "Any new chord symbol is a change.",
    "`Am` to `Am7` is one change.",
    "The rules take `Am` to `Am7` for a change.",
    "`-`, `N.C.` and an empty bar are rests.",
    "An empty cell is also a rest.",
    "Sixteenths here are 240 ticks.",
    "Every 240 ticks is a sixteenth.",
    "A keyswitch can be the note before another.",
    "The rules take each keyswitch for a note.",
    "A held `-` is a short rest.",
    "Counting an empty bar as a rest, the rules play nothing there.",
    "Taking `Am7` after `Am` for a change, they add a note.",
    "The rules treat a `-` or `N.C.` as a rest.",
    "Rests, e.g. `N.C.`, count as gaps.",
    "A keyswitch is, e.g., a note.",
    "The rules read a gap of 0.5 beats as a rest.",
    "The rules count, e.g., a gap as a rest.",
    "The rules take `C` to `C/E`, i.e. a new bass note, as a change.",
    "The rules treat a keyswitch at `N.C.` as a note.",
    "The rules treat a gap (one beat or more.) as a rest.",
    "The rules take a new bass note, e.g. C after C/E, as a change.",
    "The rules read a gap, i.e. A to B with nothing between, as a rest.",
    "The rules count a held `-`, e.g. Am - F, as a rest.",
    "The rules count a held `-`, _e.g._ Am - F, as a rest.",
    "The rules read a gap, __i.e.__ A to B with nothing between, as a rest.",
    "The rules count a held `-`, (e.g.) Am - F, as a rest.",
    "The rules count a held `-`, \"e.g.\" Am - F, as a rest.",
    "The rules count a held `-`, 'i.e.' Am - F, as a rest.",
    "The rules count a held `-`, *i.e.* Am - F, as a rest.",
])
@pytest.mark.parametrize("placed", ["a paragraph of its own at the end", "after a full stop"])
def test_another_definition_added_to_the_section_is_found_in_its_own_words(added, placed):
    whole = section(U, BASS)
    whole = (whole + "\n\n" + added + "\n" if placed == "a paragraph of its own at the end"
             else whole.replace(A_CHANGE, A_CHANGE + " " + added))
    assert [m for m in other_definitions(whole) if m in added]


@pytest.mark.parametrize("block", [
    "The report counts the kicks. A note ends as a rest starts.",
    "The report counts (the kicks.) A note ends as a rest starts.",
    "The report counts *the kicks.* A note ends as a rest starts.",
    "The report counts \"the kicks.\" A note ends as a rest starts.",
    "The song ends on a change of key. Is that a surprise? No.",
    "A keyswitch sounds. Is a note held? No.",
    "The report counts 'the kicks.' A note ends as a rest starts.",
    "The report counts _the kicks._ A note ends as a rest starts.",
    "The report counts (*the kicks.*) A note ends as a rest starts.",
    "The report counts the kicks. Zero notes sound as a rest starts.",
    "The rules count a held `-`, xe.g. Am - F, as a rest.",
    "The rules read a gap, 2i.e. A to B, as a rest.",
    "The rules count a held `-`, éi.e. Am - F, as a rest.",
])
def test_a_match_stays_inside_one_sentence(block):
    """Each block holds a form only across a full stop that ends a sentence: one a space and a capital follow, A and Z
    among them, past each closing mark and two together, and one closing `e.g.` or `i.e.` after a letter, ASCII or
    not, or a digit."""
    assert other_definitions(section(U, BASS) + "\n\n" + block + "\n") == []


@pytest.mark.parametrize("block", [
    "The report counts the kicks. `N.C.` stands for a rest.",
    "The report counts the kicks. 2 bars of `-` stand for a rest.",
    "The report counts the chart. (A held `-` stands for a rest.)",
    "The report counts the chart. **N.C.** stands for a rest.",
    "The report counts the kicks. then a `-` stands for a rest.",
    "The report counts `the kicks.` Then a `-` stands for a rest.",
    "The report counts [the kicks.] Then a `-` stands for a rest.",
    "Does the report count the kicks? Then a `-` stands for a rest.",
    "Does the report count the kicks! Then a `-` stands for a rest.",
    "The report counts the kicks.Then a `-` stands for a rest.",
    "The report counts the kicks. Élan: a `-` stands for a rest.",
])
def test_a_form_across_a_mark_that_ends_no_sentence_is_read_as_one_sentence(block):
    """A full stop followed by a space and a backtick, digit, bracket, emphasis mark, lowercase letter or capital outside
    A to Z, one followed by a backtick, `]` or a capital with no space, and a question or exclamation mark end no
    sentence, so a form across one is caught."""
    assert other_definitions(section(U, BASS) + "\n\n" + block + "\n")


def test_a_match_stays_inside_one_list_item():
    """"counts" in one item and "as a rest" in the next are not a definition: a sentence ends where its item does."""
    assert other_definitions(section(U, BASS) + "\n\n- The report counts the kicks\n- a note as long as a rest\n") == []
