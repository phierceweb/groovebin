"""Sections typed as text: the defaults of each name, every setting, and what is refused."""

from __future__ import annotations

import pytest

from groovebin.library.arrange.sections import Section, parse_sections

BOTH = ((4, "small"), (8, "large"))


def test_each_name_has_its_own_defaults():
    assert parse_sections("verse 8 | pre-chorus 8 | chorus 8 | intro 4 | bridge 4 | outro 4") == (
        Section("verse", 8, "closed", 0, 0.125, None, BOTH), Section("pre-chorus", 8, "slight", 2, 0.25, None, BOTH),
        Section("chorus", 8, "ride", 0, 0.75, None, BOTH), Section("intro", 4), Section("bridge", 4), Section("outro", 4))


def test_every_setting_is_read_in_any_order_and_any_case():
    (s,) = parse_sections("  Verse   16 FILLS=8:Large,2:SMALL crash-velocity=90 crashes=1.5 opens=3 hands=Slight ")
    assert s == Section("verse", 16, "slight", 3, 1.5, 90, ((2, "small"), (8, "large")),
                        frozenset({"hands", "opens", "crashes", "crash-velocity", "fills"}))


@pytest.mark.parametrize(("text", "field", "value"), [
    ("chorus 8 fills=none", "fills", ()), ("chorus 8 fills=played", "fills", None), ("intro 8 fills=4:small", "fills", ((4, "small"),)),
    ("verse 8 crashes=played", "crashes", None), ("verse 8 crashes=0", "crashes", 0.0), ("verse 8 crashes=4", "crashes", 4.0),
    ("verse 8 crashes=.5", "crashes", 0.5), ("pre-chorus 8 hands=ride", "opens", 0), ("pre-chorus 8 hands=closed", "opens", 2),
    ("pre-chorus 1", "opens", 1), ("verse 2 opens=8", "opens", 2), ("chorus 8 opens=0", "opens", 0), ("verse 4096", "bars", 4096)])
def test_a_setting_gives(text, field, value):
    assert getattr(parse_sections(text)[0], field) == value


@pytest.mark.parametrize(("text", "words"), [
    ("", "an empty section"), ("verse 8 |", "an empty section"), ("breakdown 8", "section 'breakdown': one of intro, verse, pre-chorus"),
    ("post-chorus 8", "section 'post-chorus'"), ("verse", "verse has no length"), ("verse 0", "bars '0': a whole number, 1 to 4096"),
    ("verse 4097", "bars '4097'"), ("verse -8", "bars '-8'"), ("verse 8.5", "bars '8.5'"), ("verse ٨", "a whole number"), ("verse hands=ride", "bars 'hands=ride'"),
    ("verse 8 loud", "'loud' is not a setting: hands=, opens="), ("verse 8 toms=2", "'toms=2' is not a setting"),
    ("verse 8 opens=1 OPENS=2", "opens is given twice"), ("verse 8 hands=splash", "hands 'splash': one of closed, slight"),
    ("chorus 8 opens=2", "opens=2 opens a closed or slightly open hat: its hands are ride"), ("intro 8 opens=2", "its hands are played"),
    ("verse 8 opens=2 hands=open", "its hands are open"), ("verse 8 opens=-1", "opens '-1'"), ("verse 8 crashes=4.1", "crashes '4.1'"),
    ("verse 8 crashes=lots", "crashes 'lots'"), ("verse 8 crashes=", "crashes ''"), ("verse 8 crash-velocity=0", "crash-velocity '0': a whole number, 1 to 127"),
    ("verse 8 crash-velocity=128", "crash-velocity '128'"), ("intro 8 crash-velocity=100", "here it writes none"),
    ("verse 8 crashes=0 crash-velocity=100", "here it writes none"), ("verse 8 fills=4", "fills '4': N:small or N:large"),
    ("verse 8 fills=0:small", "fills '0:small'"), ("verse 8 fills=4:tiny", "fills '4:tiny'"), ("verse 8 fills=x4:small", "verse: fills 'x4:small'"), ("verse 8 fills=", "fills ''"),
    ("verse 8 fills=4:small,", "fills '4:small,'"), ("verse 8 fills=4:small,04:large", "gives bar 4 twice"),
    ("verse 4096 | chorus 1", "4097 bars of sections: 4096 at most")])
def test_refused(text, words):
    with pytest.raises(ValueError) as e:
        parse_sections(text)
    assert words in str(e.value)


@pytest.mark.parametrize("text", ["ver{}se 8", "verse {}8", "verse 8 {}opens=1", "verse 8 hands={}", "verse 8 opens={}", "verse 8 crashes={}",
                                  "verse 8 crash-velocity={}", "verse 8 fills={}", "verse 8 fills=4:{}small"])
@pytest.mark.parametrize("brk", ["\t", "\n", "\u2028", "\x1b", "\x7f", "\u200b"])
def test_a_refusal_shows_a_character_that_does_not_print_as_repr_writes_it(text, brk):
    with pytest.raises(ValueError) as e:
        parse_sections(text.format(f"x{brk}y"))
    assert str(e.value).isprintable() and (brk.isspace() or repr(brk)[1:-1] in str(e.value))


def test_a_refused_setting_names_its_section():
    with pytest.raises(ValueError, match="^chorus: crashes '9'"):
        parse_sections("verse 8 | chorus 8 crashes=9")
