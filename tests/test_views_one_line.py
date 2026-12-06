import pytest

from groovebin._views import one_line

LINE_BREAKS = "\n\v\f\r\x1c\x1d\x1e\x85\u2028\u2029"   # every character str.splitlines breaks a line at


@pytest.mark.parametrize("brk", LINE_BREAKS)
def test_each_line_break_in_a_message_is_escaped_as_repr_escapes_it(brk):
    message = f"x{brk}: bad{brk}{brk}"
    escaped = repr(brk)[1:-1]
    assert (one_line(message), len(one_line(message).splitlines())) == (f"x{escaped}: bad{escaped}{escaped}", 1)


def test_a_message_with_no_line_break_is_left_as_it_is():
    message = "'a\t\"b\" \\ c é\x00 \u200b'"
    assert one_line(message) == message
