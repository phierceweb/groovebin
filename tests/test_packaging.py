"""The Python versions the classifiers name are the ones CI and the publish run test."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CI = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
PUBLISH = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def jobs(workflow: str) -> dict:
    return (yaml.safe_load(workflow) or {}).get("jobs") or {}


def versions_tested(workflow: str) -> list:
    """The python-version list of the workflow's ``test`` job as YAML reads it. An empty list where the job has no such
    list, or a key that could keep a version from running whole, whatever its value: an ``include`` or ``exclude`` in
    the matrix, an ``if`` or ``continue-on-error`` on the job or any step, a setup-python step for another Python, or
    none."""
    test = jobs(workflow).get("test") or {}
    matrix = (test.get("strategy") or {}).get("matrix") or {}
    versions = matrix.get("python-version") if isinstance(matrix, dict) else None
    steps = test.get("steps") or []
    gated = any(key in part for part in (test, *steps) for key in ("if", "continue-on-error"))
    if not isinstance(versions, list) or {"include", "exclude"} & set(matrix) or gated:
        return []
    setups = [step for step in steps if str(step.get("uses", "")).startswith("actions/setup-python")]
    runs = bool(setups) and all((step.get("with") or {}).get("python-version") == "${{ matrix.python-version }}"
                                for step in setups)
    return versions if runs else []


def needs(workflow: str, name: str) -> list[str]:
    """The jobs the workflow's ``name`` job waits for."""
    found = (jobs(workflow).get(name) or {}).get("needs")
    return [] if found is None else [found] if isinstance(found, str) else list(found)


def classifier_versions(pyproject_text: str) -> list[str]:
    return re.findall(r'"Programming Language :: Python :: (\d+\.\d+)"', pyproject_text)


def test_ci_and_the_publish_run_test_every_python_the_classifiers_name():
    assert versions_tested(CI) == versions_tested(PUBLISH) == classifier_versions(PYPROJECT) == ["3.12", "3.13", "3.14"]


def test_the_upload_waits_for_the_tests():
    assert "test" in needs(PUBLISH, "publish")


def test_a_job_waits_for_the_jobs_its_needs_names_and_no_other():
    """Flow and block lists, a bare name, quotes and comments; another job's needs are not the job's."""
    jobs_text = "jobs:\n  test:\n    needs: [lint]\n  {key}\n    runs-on: ubuntu-latest\n    needs: {}\n"
    forms = {"[build, test]": ["build", "test"], "[build]": ["build"], "test": ["test"], "build": ["build"],
             "\n      - build\n      - test": ["build", "test"], "  # the tests\n      - 'test'": ["test"],
             '"test"  # waits': ["test"], "[]": []}
    for key in ("publish:", '"publish":', "publish:  # uploads"):
        assert [needs(jobs_text.format(given, key=key), "publish") for given in forms] == list(forms.values())
    assert needs("jobs:\n  publish:\n    runs-on: ubuntu-latest\n", "publish") == []
    assert needs("jobs:\n  publish:\n    runs-on: ubuntu-latest\n  test:\n    needs: [lint]\n", "publish") == []


def test_the_matrix_is_read_from_the_test_job_alone():
    """A test job on one Python, with a matrix another job's setup runs before or after it, in a job whose name ends
    in "test", or in the test job itself, reads as no matrix, and so does one whose setup pins a Python where another step names the
    matrix; a matrix the test job's setup runs is read whatever job follows it, past a blank line or a comment."""
    one = '      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.12"\n'
    matrix = '    strategy:\n      matrix:\n        python-version: ["3.12", "3.13"]\n'
    runs = '      - uses: actions/setup-python@v5\n        with:\n          python-version: ${{ matrix.python-version }}\n'
    other, smoke = (f"  {name}:\n    runs-on: ubuntu-latest\n{matrix}    steps:\n{runs}" for name in ("build", "smoke-test"))
    echo = '      - run: echo "$PY"\n        env:\n          python-version: ${{ matrix.python-version }}\n'
    for workflow in (f"jobs:\n{other}  test:\n    steps:\n{one}", f"jobs:\n  test:\n    steps:\n{one}{other}",
                     f"jobs:\n{smoke}  test:\n    steps:\n{one}", f"jobs:\n  test:\n{matrix}    steps:\n{one}",
                     f"jobs:\n  test:\n{matrix}    steps:\n{one}{echo}", f"jobs:\n  test:\n{matrix}    steps:\n{echo}",
                     f"jobs:\n  test:\n{matrix}    steps:\n{runs}{one}"):
        assert versions_tested(workflow) == []
    for workflow in (f"jobs:\n  test:\n\n{matrix}    steps:\n{runs}  publish:\n    needs: [test]\n",
                     f"jobs:\n  test:  # every Python\n  # the matrix\n{matrix}    steps:\n{runs}",
                     f'jobs:\n  "test":\n{matrix}    steps:\n{runs}'):
        assert versions_tested(workflow) == ["3.12", "3.13"]


def test_a_test_job_with_a_key_that_could_keep_a_version_from_running_whole_reads_as_none():
    """A string or an expression for the list, an ``include`` or ``exclude`` in the matrix, and an ``if`` or
    ``continue-on-error`` on the job or any step, whatever its value; ``fail-fast: false`` alone keeps the list."""
    runs = '      - uses: actions/setup-python@v5\n        with:\n          python-version: ${{ matrix.python-version }}\n'
    test = '      - run: pytest\n'

    def workflow(versions='["3.12", "3.13"]', matrix="", job="", setup="", step=""):
        return (f"jobs:\n  test:\n{job}    strategy:\n      fail-fast: false\n      matrix:\n"
                f"        python-version: {versions}\n{matrix}    steps:\n{runs}{setup}{test}{step}")

    assert versions_tested(workflow()) == ["3.12", "3.13"]
    for shape in (workflow('"3.12"'), workflow("${{ fromJSON(needs.setup.outputs.versions) }}"),
                  workflow(matrix='        exclude:\n          - python-version: "3.13"\n'),
                  workflow(matrix='        include:\n          - python-version: "3.11"\n'),
                  workflow(job="    if: github.event_name == 'push'\n"), workflow(job="    continue-on-error: true\n"),
                  workflow(setup="        if: matrix.python-version != '3.13'\n"),
                  workflow(setup="        continue-on-error: true\n"),
                  workflow(step="        if: false\n"), workflow(step="        continue-on-error: true\n"),
                  workflow(step="        if: success()\n"), workflow(job="    continue-on-error: false\n"),
                  workflow(matrix='        include:\n          - python-version: "3.13"\n            experimental: true\n'),
                  workflow(matrix="        include: []\n"), workflow(matrix="        exclude:\n"),
                  workflow(matrix="        exclude: []\n"), workflow(job="    if: false\n"), workflow(job="    if:\n"),
                  workflow(step="        if:\n"), workflow(step="        continue-on-error: false\n"),
                  workflow(setup="        continue-on-error: false\n"), workflow(job="    continue-on-error:\n"),
                  "jobs:\n  test:\n    strategy:\n      matrix: ${{ fromJSON(needs.setup.outputs.matrix) }}\n"
                  f"    steps:\n{runs}"):
        assert versions_tested(shape) == []


def test_a_version_yaml_reads_as_a_number_is_not_a_classifiers_version():
    """Unquoted, 3.10 is the number 3.1."""
    matrix = "    strategy:\n      matrix:\n        python-version: [3.10, 3.12]\n"
    runs = '      - uses: actions/setup-python@v5\n        with:\n          python-version: ${{ matrix.python-version }}\n'
    assert versions_tested(f"jobs:\n  test:\n{matrix}    steps:\n{runs}") != ["3.10", "3.12"]


def test_the_classifiers_are_read_without_the_bare_3():
    text = '"Programming Language :: Python :: 3",\n"Programming Language :: Python :: 3.12",\n'
    assert classifier_versions(text) == ["3.12"]
