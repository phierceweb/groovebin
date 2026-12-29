"""The values the command line's flags take, shared by the parsers: whole numbers and decimals in ASCII digits, steps
kept in command-line order, and the index path."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from pw_foundation.utils.env import resolve_str

from .library.index import default_db as library_default_db


def default_db() -> Path:
    """The pattern library index when --db is not given: the library's own path under the user's
    cache folder, an empty ``XDG_CACHE_HOME`` read as unset."""
    return library_default_db(resolve_str(None, "XDG_CACHE_HOME"))


def whole(text: str) -> int:
    if not re.fullmatch(r"\s*[+-]?\d+\s*", text, re.ASCII):
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number in ASCII digits")
    return int(text)


def decimal(text: str) -> float:
    if not re.fullmatch(r"\s*[+-]?(\d+(\.\d*)?|\.\d+)\s*", text, re.ASCII):
        raise argparse.ArgumentTypeError(f"{text!r} is not a number in ASCII digits")
    return float(text)


def large_or_every(text: str) -> int | str:
    """``large``, or N for every Nth."""
    if text.strip().lower() == "large":
        return "large"
    if not re.fullmatch(r"\s*\d+\s*", text, re.ASCII) or not int(text):
        raise argparse.ArgumentTypeError(f"{text!r} is neither large nor a whole number, 1 or more, in ASCII digits")
    return int(text)


class Step(argparse.Action):
    """Repeatable flags kept in command-line order, as (flag, text)."""

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, [*(getattr(namespace, self.dest) or []), (option_string.lstrip("-"), values)])


def add_db(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", type=Path, help=f"the library index file (default {default_db()})")
