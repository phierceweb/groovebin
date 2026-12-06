"""How text a user gave appears in a message: as typed while it prints, else in quotes as `repr` writes it."""

import shlex


def given(text: object) -> str:
    """``text`` as ``str`` writes it (a path as ``pathlib`` writes it), or in quotes as ``repr`` writes that when a
    character in it does not print, so a line that shows it stays one line and reads one way."""
    shown = str(text)
    return shown if shown.isprintable() else repr(shown)


def shell_word(text: object, *, path: bool = False) -> str:
    """``text`` as one word a shell reads back, quoted where it must be, and with ``path`` a leading ``-`` written
    ``./-``; in quotes as `repr` writes it where a character does not print, which is to be retyped."""
    shown = str(text)
    shown = f"./{shown}" if path and shown.startswith("-") else shown
    return shlex.quote(shown) if shown.isprintable() else repr(shown)
