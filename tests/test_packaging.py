"""Packaging metadata stays consistent with CI (plan item P3-12).

``tomllib`` is missing on Python 3.10 and the project has no runtime
dependencies, so both files are read with small regular expressions.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parent.parent
PYPROJECT: str = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
CI: str = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def _classifier_versions() -> set[str]:
    return set(re.findall(r'"Programming Language :: Python :: (3\.\d+)"', PYPROJECT))


def _supported_ci_versions() -> set[str]:
    """Python versions of the test matrix, minus experimental entries."""
    listed = re.search(r"^\s+python-version: \[([^\]]*)\]", CI, re.MULTILINE)
    assert listed is not None, "ci.yml has no python-version matrix list"
    versions = set(re.findall(r'"(3\.\d+)"', listed.group(1)))
    # Each "include" entry starts with "- os:"; an entry with
    # "experimental: true" runs with continue-on-error and is not supported.
    _, _, include = CI.partition("include:")
    for entry in re.split(r"^\s+- ", include, flags=re.MULTILINE)[1:]:
        version = re.search(r'python-version: "(3\.\d+)"', entry)
        if version is None:
            continue
        if re.search(r"experimental: true", entry):
            versions.discard(version.group(1))
        else:
            versions.add(version.group(1))
    return versions


def test_classifiers_match_ci_matrix() -> None:
    assert _classifier_versions() == _supported_ci_versions()
    assert {"3.10", "3.14"} <= _classifier_versions()


def test_experimental_python_is_continue_on_error() -> None:
    assert "continue-on-error: ${{ matrix.experimental }}" in CI
    assert re.search(r'python-version: "3\.15"\s+experimental: true', CI)


def test_requires_python_matches_lowest_classifier() -> None:
    lowest = min(_classifier_versions(), key=lambda version: int(version.split(".")[1]))
    assert f'requires-python = ">={lowest}"' in PYPROJECT


def test_project_urls() -> None:
    urls = PYPROJECT.partition("[project.urls]")[2].partition("\n[")[0]
    names = set(re.findall(r"^(\w+) = \"https://", urls, re.MULTILINE))
    assert {"Homepage", "Issues", "Changelog", "Documentation"} <= names


def test_no_workflow_publishes_on_push() -> None:
    """The BRIEF forbids publishing: no workflow may upload a package."""
    for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
        text = workflow.read_text(encoding="utf-8")
        assert "pypa/gh-action-pypi-publish" not in text, workflow.name
        assert "twine upload" not in text, workflow.name
