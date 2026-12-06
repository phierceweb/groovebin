from pathlib import Path

import pytest

from groovebin._given import given

LINE_BREAKS = "\n\v\f\r\x1c\x1d\x1e\x85\u2028\u2029"   # every character str.splitlines breaks a line at


@pytest.mark.parametrize("text", ["take 1.mid", "it's \"x\" \\ y", "café ü 日本", "", Path("a b/./x.mid")])
def test_text_that_prints_is_shown_as_str_writes_it(text):
    assert given(text) == str(text)


@pytest.mark.parametrize("brk", [*LINE_BREAKS, "\t", "\x00", "\x1b", "\u200b"])
def test_text_holding_a_character_that_does_not_print_is_shown_as_repr_writes_it(brk):
    text = f"café '{brk}\"日本.mid"
    assert (given(text), given(Path(text)), len(given(text).splitlines())) == (repr(text), repr(text), 1)
