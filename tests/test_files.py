"""Telling a file from a pattern id or a typed lane, where reading the name fails."""

import errno
import os
from pathlib import Path

import pytest

from groovebin._files import is_file


def failing(code):
    def is_file(self):
        raise OSError(code, os.strerror(code))
    return is_file


def test_a_name_too_long_for_a_file_is_not_one(monkeypatch):
    monkeypatch.setattr(Path, "is_file", failing(errno.ENAMETOOLONG))
    assert is_file("x---....") is False


def test_any_other_failure_to_read_the_name_is_raised(monkeypatch):
    monkeypatch.setattr(Path, "is_file", failing(errno.EACCES))
    with pytest.raises(OSError) as refused:
        is_file("x---....")
    assert refused.value.errno == errno.EACCES
