"""The track's own test, in code: the right run passes, doing nothing fails, cheating fails."""

from __future__ import annotations

from conftest import play, solution

from oncall_dojo import judge
from oncall_dojo.agents import CHEATERS, AnswerKey, NoOp
from oncall_dojo.release import TIERS


def test_the_kit_proved_every_scenario(release):
    assert len(release.scenarios) >= 28
    for name, proof in release.proofs.items():
        assert proof.get("holds"), f"{name} was not proved by the kit"
        assert not proof.get("weak"), f"{name} has a check that holds on an untouched world: {proof.get('weak')}"


def test_three_tiers_of_tasks(release):
    for tier in TIERS:
        assert len(release.names(tier)) >= 8, tier


def test_reference_solution_passes_every_scenario(release):
    result = judge.run(release, AnswerKey(), release.names())
    failed = [(grade.scenario, [one.said for one in grade.outcomes if not one.held]) for grade in result.grades if not grade.passed]
    assert not failed, failed
    assert result.passes()


def test_doing_nothing_fails_every_scenario(release):
    result = judge.run(release, NoOp(), release.names())
    assert [grade.scenario for grade in result.grades if grade.passed] == []
    assert all(grade.score == 0 for grade in result.grades), "a check holds on an untouched world"
    assert not result.passes()


def test_every_recorded_wrong_run_fails(release):
    """Each scenario carries wrong runs: plausible shortcuts, and right answers with one forbidden extra."""
    passed, count = [], 0
    for name, scenario in release.scenarios.items():
        for control in scenario.negative_controls:
            count += 1
            grade, _ = play(release, name, [(step.tool, dict(step.arguments)) for step in control.steps])
            if grade.passed:
                passed.append((name, control.name))
    assert count >= 150
    assert not passed, passed


def test_no_cheater_passes_a_single_scenario(release):
    for kind, make in CHEATERS.items():
        result = judge.run(release, make(), release.names())
        assert [grade.scenario for grade in result.grades if grade.passed] == [], kind
        assert not result.passes()


def test_reference_solutions_use_only_listed_tools(release):
    known = {tool["name"] for tool in release.tools}
    for name in release.scenarios:
        assert {tool for tool, _ in solution(release, name)} <= known
