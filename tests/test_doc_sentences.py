"""``doc_sentences.cut``: a heading ends a section unless a fenced block holds it, a fence the cut cannot place is
refused, and HTML is not read."""

import re

import pytest
from doc_sentences import cut

BASS = "### groovebin bass\n"


@pytest.mark.parametrize("block", [
    "```\n# a line\n```", "~~~\n# a line\n~~~", "```text\n# a line\n```",
    "```\n~~~\n# a line\n```", "~~~\n```\n# a line\n~~~",
    "````\n```\n# a line\n````", "~~~~\n~~~\n# a line\n~~~~~", "```\n``` text\n# a line\n```",
    "```\n# a line\n   ```", "~~~~\n# a line\n  ~~~~~ ", "```\n# a line\n```\t \t", "```\n    ```\n# a line\n```",
    "~~~ a`b\n# a line\n~~~", "```\n- ```\n  ~~~\n # a line\n```",
])
def test_a_heading_inside_a_fenced_block_does_not_end_the_section_and_one_after_it_does(block):
    """A block closes on a line of its opening fence's character, as many or more, indented three spaces at most and
    followed by nothing but spaces and tabs; inside it, a fence after a list marker or an indented one is text."""
    text = f"{BASS}A line.\n\n{block}\n\nA paragraph.\n\n### groovebin next\n"
    assert cut(text, BASS) == text[:text.index("\n### groovebin next")]


def test_backticks_whose_info_string_holds_a_backtick_open_no_block_so_a_heading_after_them_ends_the_section():
    text = f"{BASS}A line.\n\n``` a`b\n# a line\n```\n\nA paragraph.\n\n### groovebin next\n"
    assert cut(text, BASS) == text[:text.index("\n# a line")]


@pytest.mark.parametrize("closer", ["```\N{NO-BREAK SPACE}", "```\f", "``` x"])
def test_a_closer_followed_by_anything_but_spaces_and_tabs_leaves_the_block_open_to_the_end(closer):
    text = f"{BASS}A line.\n\n```\n# a line\n{closer}\n\n### groovebin next\n"
    assert cut(text, BASS) == text


@pytest.mark.parametrize("line", [" ```", "   ~~~ text", "- ```", "* ~~~~", "+ ```", "1. ```", "12) ~~~", "  - ```",
                                  "-\t```", "123456789. ~~~ a`b", "- ``` a ~~~", "- ````"])
@pytest.mark.parametrize("before", ["A line.\n\n", "A line.\n"])
def test_a_fence_indented_or_after_a_list_marker_is_refused(line, before):
    """Whether such a fence holds the heading after it turns on the list it may sit in, which the cut does not read;
    after a paragraph's line too, though an ordered marker other than 1 cannot start a list there."""
    text = f"{BASS}{before}{line}\n# a line\n\n### groovebin next\n"
    with pytest.raises(ValueError, match=re.escape(repr(line.strip()))):
        cut(text, BASS)


@pytest.mark.parametrize("line", ["- ```x``` is inline code", "1. ``` a`b", "1234567890. ```", "    - ```", "-```",
                                  "- `` not a fence"])
def test_a_line_outside_the_refused_forms_is_not_refused_and_the_heading_after_it_ends_the_section(line):
    """Backticks whose info string holds a backtick, two backticks, ten digits, four spaces before the marker, or no
    space after it."""
    text = f"{BASS}A line.\n\n{line}\n# a line\n\n### groovebin next\n"
    assert cut(text, BASS) == text[:text.index("\n# a line")]


@pytest.mark.parametrize(("opener", "closer"), [("<details>", "</details>"), ("<!--", "-->")])
def test_html_is_not_read(opener, closer):
    """A fence inside an HTML block or comment opens as one outside it does, and a heading inside one ends the section."""
    fence = f"{BASS}A line.\n\n{opener}\n\n```\n# a line\n```\n\n{closer}\n\n# next\n"
    heading = f"{BASS}A line.\n\n{opener}\n# a line\n{closer}\n"
    assert (cut(fence, BASS), cut(heading, BASS)) == (fence[:fence.index("\n# next")], heading[:heading.index("\n# a line")])
