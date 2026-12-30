"""Shared fixtures. The tests run against the sealed release in build/release.

    python -m oncall_dojo build     # once, a few minutes
    python -m pytest -q
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from oncall_dojo import release as releases  # noqa: E402
from oncall_dojo.episode import Episode, Grade  # noqa: E402


@pytest.fixture(scope="session")
def release() -> releases.Release:
    try:
        return releases.load()
    except releases.ReleaseMissing as exc:
        pytest.skip(str(exc))


def solution(release: releases.Release, name: str) -> list[tuple[str, dict]]:
    return [(step.tool, dict(step.arguments)) for step in release.scenarios[name].solution]


def of_job(release: releases.Release, job: str) -> str:
    """The first scenario of a job (the template it was dealt from)."""
    return sorted(name for name, scenario in release.scenarios.items() if scenario.use_case == job)[0]


def play(release: releases.Release, name: str, steps: list[tuple[str, dict]]) -> tuple[Grade, list[dict]]:
    """Make these calls in a fresh world and grade what they left behind."""
    with Episode(release, name) as episode:
        for tool, arguments in steps:
            episode.call(tool, arguments)
        return episode.grade(), list(episode.transcript)


def held(grade: Grade) -> dict[str, bool]:
    return {one.name: one.held for one in grade.outcomes}


def said(grade: Grade, sub_goal: str) -> str:
    return next(one.said for one in grade.outcomes if one.name == sub_goal)


def first_post(steps: list[tuple[str, dict]]) -> int:
    return next(index for index, (tool, _arguments) in enumerate(steps) if tool == "post_incident_update")
