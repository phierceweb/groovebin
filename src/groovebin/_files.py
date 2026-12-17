"""The command line's file handling: reading a MIDI file with its name on any refusal, telling a file from a
pattern id, and never writing over an input."""

from __future__ import annotations

import errno
import os
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from pw_foundation.exceptions import InvalidInputError

from ._given import given
from .midi import read
from .song import Song

T = TypeVar("T")


def read_song(path: str) -> Song:
    return named(path, read)


def is_file(text: str) -> bool:
    """Whether ``text`` names a file rather than a pattern id or a typed lane; one that looks like a path and is not
    there is refused."""
    path = Path(text)
    try:
        if path.is_file():
            return True
    except OSError as e:     # Python 3.12 and 3.13 raise it for a lane longer than a file name can be
        if e.errno != errno.ENAMETOOLONG:
            raise
    if path.suffix.lower() in (".mid", ".midi") or os.sep in text:
        raise FileNotFoundError(f"no file at {given(text)}")
    return False


def named(path: str, parse: Callable[[bytes], T]) -> T:
    """``parse`` of the file's bytes, a refusal naming the file."""
    try:
        data = Path(path).read_bytes()
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as e:
        raise FileNotFoundError(f"no file at {given(path) or repr(path)}") from e
    try:
        return parse(data)
    except ValueError as e:
        raise ValueError(f"{given(Path(path).name)}: {e}") from e


def refuse_overwrite(out: str, *inputs: str, force: bool) -> None:
    """A command never writes over its input, and needs --force to replace any other file."""
    for source in inputs:
        try:
            same = os.path.exists(out) and os.path.samefile(out, source)
        except OSError:
            same = False
        if same or os.path.realpath(out) == os.path.realpath(source):
            raise InvalidInputError(f"-o {given(out)} would overwrite the input {given(source)}; write a new file instead")
    if not force and os.path.lexists(out):
        raise InvalidInputError(f"{given(out)} already exists; pass --force to overwrite it")


def track_indices(song: Song, wanted: list[int] | None, name: str) -> list[int]:
    if wanted is None:
        return list(range(len(song.tracks)))
    for number in wanted:
        if not 1 <= number <= len(song.tracks):
            raise InvalidInputError(f"track {number} is not in {name}, which holds {len(song.tracks)} track(s)")
    return sorted({number - 1 for number in wanted})
