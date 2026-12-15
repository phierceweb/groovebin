"""`bin/run matrix`: lint and the suite on every Python the classifiers name, each in a venv of its own. The script runs
in a temporary tree against stand-in interpreters that write down what they are asked to run."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from test_packaging import PYPROJECT, ROOT, classifier_versions

STEPS = {"install": "pip install", "ruff": "ruff check src tests", "guards": "-m pw_foundation.guards", "mypy": "mypy",
         "suite": "pytest"}
LINT = ["ruff check src tests", "python -m pw_foundation.guards", "mypy"]
TOOL = """#!/bin/sh
venv="${0%/bin/*}"
ran="${venv##*/} ${0##*/} $*"
echo "$ran" >> "$MATRIX_LOG"
case "$ran" in $MATRIX_FAILING) exit 1 ;; esac
"""
INTERPRETER = """#!/bin/sh
echo "${0##*/} $*" >> "$MATRIX_LOG"
case "${0##*/} $*" in $MATRIX_FAILING) exit 1 ;; esac
for last; do :; done
mkdir -p "$last/bin"
for tool in python ruff mypy pytest; do ln -s "$MATRIX_TOOL" "$last/bin/$tool"; done
"""


@pytest.fixture(scope="module")
def stand_ins(tmp_path_factory) -> Path:
    """One file for every tool and one for every interpreter: a system may scan each new executable on its first run."""
    folder = tmp_path_factory.mktemp("stand-ins")
    for name, text in (("tool", TOOL), ("interpreter", INTERPRETER)):
        (folder / name).write_text(text)
        (folder / name).chmod(0o755)
    return folder


def classifiers(*versions: str) -> str:
    names = ["Python :: 3", *(f"Python :: {v}" for v in versions)]
    return "classifiers = [\n" + "".join(f'    "Programming Language :: {name}",\n' for name in names) + "]\n"


@pytest.fixture
def matrix(stand_ins, tmp_path):
    """`bin/run matrix` with only ``installed`` on PATH beside the shell's own tools: the finished run and what the
    stand-ins wrote down. ``failing`` is the shell pattern of the one command that fails; ``command`` is another
    `bin/run` command to run in its place."""
    def run(pyproject: str, installed: tuple[str, ...], failing: str = "none", command: str = "matrix"):
        path, log = tmp_path / "path", tmp_path / "log"
        path.mkdir()
        (tmp_path / "bin").mkdir()
        shutil.copy(ROOT / "bin" / "run", tmp_path / "bin" / "run")
        (tmp_path / "pyproject.toml").write_text(pyproject)
        for name in ("sh", "bash", "sed", "dirname", "mkdir", "ln"):
            (path / name).symlink_to(shutil.which(name))
        for version in installed:
            (path / f"python{version}").symlink_to(stand_ins / "interpreter")
        env = {**os.environ, "PATH": str(path), "MATRIX_LOG": str(log), "MATRIX_FAILING": failing,
               "MATRIX_TOOL": str(stand_ins / "tool")}
        done = subprocess.run(["bash", str(tmp_path / "bin" / "run"), command], env=env, capture_output=True, text=True)
        return done, log.read_text().splitlines() if log.exists() else []
    return run


def commands(log: list[str], version: str) -> list[str]:
    return [line.removeprefix(f"{version} ") for line in log if line.startswith(f"{version} ")]


def test_each_python_the_classifiers_name_gets_a_fresh_venv_the_dev_install_lint_and_the_suite_in_that_order(matrix, tmp_path):
    done, log = matrix(classifiers("3.98", "3.99"), ("3.97", "3.98", "3.99"))
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[-1] == "matrix: 3.98 passed, 3.99 passed"
    assert [line for line in log if line.startswith("python")] == [
        f"python{v} -m venv --clear {tmp_path}/.venv-matrix/{v}" for v in ("3.98", "3.99")]
    for version in ("3.98", "3.99"):
        assert [line.strip() for line in commands(log, version)] == [
            "python -m pip install -q --disable-pip-version-check -e .[dev]", *LINT,
            f"pytest -q -o cache_dir={tmp_path}/.venv-matrix/{version}/.pytest_cache"]
    assert not (tmp_path / ".venv").exists()


def test_a_python_that_is_not_installed_fails_the_run_by_name_before_any_venv_is_made(matrix):
    done, log = matrix(classifiers("3.96", "3.97", "3.98"), ("3.97",))
    assert (done.returncode, done.stdout, log) == (1, "", [])
    assert done.stderr == "bin/run matrix: not on PATH: python3.96 python3.98\n"


def test_the_versions_are_the_classifiers_the_packaging_test_reads(matrix):
    done, _log = matrix(PYPROJECT, ())
    assert done.stderr.split(": not on PATH: ")[1].split() == [f"python{v}" for v in classifier_versions(PYPROJECT)]


def test_classifiers_that_name_no_version_fail_the_run(matrix):
    done, log = matrix(classifiers(), ("3.98",))
    assert (done.returncode, done.stdout, log) == (1, "", [])
    assert done.stderr == "bin/run matrix: pyproject.toml's classifiers name no Python version\n"


@pytest.mark.parametrize("step", STEPS)
@pytest.mark.parametrize("version, said", [("3.97", "3.97 FAILED, 3.98 passed, 3.99 passed"),
                                           ("3.99", "3.97 passed, 3.98 passed, 3.99 FAILED")])
def test_one_step_failing_on_one_python_fails_the_run_and_the_others_still_run(matrix, step, version, said):
    done, log = matrix(classifiers("3.97", "3.98", "3.99"), ("3.97", "3.98", "3.99"),
                       failing=f"{version} *{STEPS[step]}*")
    assert (done.returncode, done.stdout.splitlines()[-1]) == (1, f"matrix: {said}")
    assert STEPS[step] in commands(log, version)[-1]
    assert all(len(commands(log, v)) == len(STEPS) for v in ("3.97", "3.98", "3.99") if v != version)


def test_a_venv_that_cannot_be_made_fails_the_run_and_nothing_runs_in_one_left_from_before(matrix, stand_ins, tmp_path):
    left = tmp_path / ".venv-matrix" / "3.98" / "bin"
    left.mkdir(parents=True)
    for tool in ("python", "ruff", "mypy", "pytest"):
        (left / tool).symlink_to(stand_ins / "tool")
    done, log = matrix(classifiers("3.98", "3.99"), ("3.98", "3.99"), failing="python3.98 *")
    assert (done.returncode, done.stdout.splitlines()[-1]) == (1, "matrix: 3.98 FAILED, 3.99 passed")
    assert (commands(log, "3.98"), len(commands(log, "3.99"))) == ([], len(STEPS))


@pytest.mark.parametrize(("failing", "status", "ran"), [("none", 0, 3), ("ruff", 1, 1), ("python", 1, 2), ("mypy", 1, 3)],
                         ids=["none fails", "ruff fails", "the guards fail", "mypy fails"])
def test_lint_runs_ruff_the_guards_and_mypy_from_the_venv_and_stops_failing_at_the_first_that_fails(
        matrix, stand_ins, tmp_path, failing, status, ran):
    tools = tmp_path / ".venv" / "bin"
    tools.mkdir(parents=True)
    for tool in ("python", "ruff", "mypy"):
        (tools / tool).symlink_to(stand_ins / "tool")
    done, log = matrix("", (), failing=f".venv {failing} *", command="lint")
    assert (done.returncode, done.stdout) == (status, "" if status else "lint OK\n")
    assert [line.removeprefix(".venv ").strip() for line in log] == LINT[:ran]
