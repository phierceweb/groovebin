"""The Python versions the classifiers name are the ones CI tests."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def matrix_versions(ci_text: str) -> list[str]:
    """The test job's python-version matrix."""
    matrix = re.search(r"^\s*python-version:\s*\[(.*?)\]", ci_text, re.MULTILINE)
    return re.findall(r"\d+\.\d+", matrix.group(1)) if matrix else []


def classifier_versions(pyproject_text: str) -> list[str]:
    return re.findall(r'"Programming Language :: Python :: (\d+\.\d+)"', pyproject_text)


def test_ci_tests_every_python_the_classifiers_name():
    assert matrix_versions(CI) == classifier_versions(PYPROJECT) == ["3.12", "3.13", "3.14"]


def test_the_matrix_is_read_from_the_workflow():
    assert matrix_versions('        python-version: ["3.12", "3.13"]\n') == ["3.12", "3.13"]


def test_the_classifiers_are_read_without_the_bare_3():
    text = '"Programming Language :: Python :: 3",\n"Programming Language :: Python :: 3.12",\n'
    assert classifier_versions(text) == ["3.12"]
