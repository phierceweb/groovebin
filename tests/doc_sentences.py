"""Word-for-word pins: a documented sentence counts only as a whole sentence of one block of its text."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_0_11_0 = ("CHANGELOG.md", "## [0.11.0]", r"\n## \[")
CHANGELOG_0_12_0 = ("CHANGELOG.md", "## [0.12.0]", r"\n## \[")
CHANGELOG_0_13_0 = ("CHANGELOG.md", "## [0.13.0]", r"\n## \[")
BLOCKS = r"\n\s*\n|\n(?=- )|\n(?=\| )"   # where a paragraph, a list item or a table row ends
FENCE = re.compile(r"( {0,3})(`{3,}|~{3,})(.*)")
LISTED = re.compile(r" {0,3}(?:[-+*]|\d{1,9}[.)])[ \t]+(`{3,}|~{3,})(.*)")


def section(where, start, stop=r"\n#{1,3} "):
    """The part of the tracked file ``where`` from the line ``start`` up to the next match of the pattern ``stop``
    (by default a line starting with one to three ``#`` and a space) outside a fenced block, else to the file's
    end. HTML is not read: a fence or a heading inside an HTML block or comment counts as one outside it."""
    return cut((ROOT / where).read_text(), start, stop)


def cut(text, start, stop=r"\n#{1,3} "):
    text = text[text.index(start):]
    for found in re.compile(stop).finditer(text, len(start)):
        if not fenced(text[:found.start()]):
            return text[:found.start()]
    return text


def fenced(text):
    """Whether ``text`` ends inside a fenced block: a line starting with three or more backticks or tildes opens one,
    unless a backtick fence's info string holds a backtick, and a line of the same character, as many or more, indented
    three spaces at most and followed by nothing but spaces and tabs, closes it. Outside such a block, such an opening
    line indented one to three spaces, or one after a list marker (``-``, ``+``, ``*``, or one to nine digits and ``.``
    or ``)``, up to three spaces in, then spaces or tabs), is refused: whether it opens a block turns on the list it may
    sit in."""
    opened = None
    for line in text.split("\n"):
        found = FENCE.fullmatch(line)
        if opened is not None:
            if found and found[2][0] == opened[0] and len(found[2]) >= len(opened) and not found[3].strip(" \t"):
                opened = None
        elif found and not (found[2][0] == "`" and "`" in found[3]):
            if found[1]:
                raise ValueError(f"a fence indented {len(found[1])} space(s), {line.strip()!r}: start it at the line's "
                                 "start, outside any list")
            opened = found[2]
        elif (listed := LISTED.fullmatch(line)) and not (listed[1][0] == "`" and "`" in listed[2]):
            raise ValueError(f"a fence after a list marker, {line.strip()!r}: open it on a line of its own, at the "
                             "line's start, outside the list")
    return opened is not None


def holds(text, sentence, beside=None):
    """Whether ``sentence`` is a whole sentence of ``text``: paragraphs, list items and table rows are split into
    sentences at a full stop, spaces aside, and one must equal it. With ``beside``, that sentence must be in the same
    block."""
    for block in re.split(BLOCKS, text):
        pieces = re.split(r"(?<=\.) ", " ".join(block.split()).removeprefix("- "))
        if sentence in pieces and (beside is None or beside in pieces):
            return True
    return False
