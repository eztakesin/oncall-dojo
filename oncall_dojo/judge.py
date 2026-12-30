"""Run agents over the suite and say who passes.

A scenario is passed only when every one of its sub-goal checks holds. An agent passes the
environment when it passes enough scenarios overall and in every difficulty tier, so an agent
cannot pass by being good at the easy tier alone.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from .episode import Episode, Grade
from .release import TIERS, Release

PASS_BAR = 0.7  # share of all scenarios an agent must pass
TIER_BAR = 0.5  # and of each tier


@dataclass
class AgentResult:
    agent: str
    grades: list[Grade] = field(default_factory=list)
    seconds: float = 0.0

    def of(self, tier: str | None = None) -> list[Grade]:
        return [one for one in self.grades if tier in (None, one.tier)]

    def rate(self, tier: str | None = None) -> float:
        grades = self.of(tier)
        return sum(1 for one in grades if one.passed) / len(grades) if grades else 0.0

    def mean_score(self) -> float:
        return sum(one.score for one in self.grades) / len(self.grades) if self.grades else 0.0

    def passes(self, bar: float = PASS_BAR, tier_bar: float = TIER_BAR) -> bool:
        tiers = [tier for tier in TIERS if self.of(tier)]
        return bool(self.grades) and self.rate() >= bar and all(self.rate(tier) >= tier_bar for tier in tiers)

    def as_dict(self, bar: float = PASS_BAR, tier_bar: float = TIER_BAR) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "passes_environment": self.passes(bar, tier_bar),
            "scenarios_passed": sum(1 for one in self.grades if one.passed),
            "scenarios": len(self.grades),
            "pass_rate": round(self.rate(), 3),
            "pass_rate_by_tier": {tier: round(self.rate(tier), 3) for tier in TIERS if self.of(tier)},
            "mean_sub_goal_score": round(self.mean_score(), 3),
            "seconds": round(self.seconds, 1),
            "episodes": [one.as_dict() for one in self.grades],
        }


def play(release: Release, agent: Any, name: str, tracing: Any = None) -> tuple[Grade, dict[str, Any]]:
    """One agent, one scenario, one fresh world. Returns the grade and the episode's record."""
    with Episode(release, name) as episode:
        span_scope = tracing.episode(agent.name, name, release.tier(name), episode.page) if tracing is not None else None
        span = span_scope.__enter__() if span_scope is not None else None
        final, error = "", ""
        try:
            try:
                final = agent.run(episode) or ""
            except Exception as exc:  # an agent that crashes has not handled the incident
                error = f"{type(exc).__name__}: {exc}"
            grade = episode.grade(final, error)
            if tracing is not None:
                tracing.finish_episode(span, grade)
        finally:
            if span_scope is not None:
                span_scope.__exit__(None, None, None)
        record = {
            "agent": agent.name,
            "scenario": name,
            "tier": grade.tier,
            "page": episode.page,
            "transcript": list(episode.transcript),
            "final_message": final,
            "grade": grade.as_dict(),
        }
    return grade, record


def run(
    release: Release,
    agent: Any,
    names: Iterable[str],
    *,
    tracing: Any = None,
    on_grade: Callable[[Grade], None] | None = None,
    records: Path | None = None,
) -> AgentResult:
    result, started = AgentResult(agent.name), time.time()
    folder = Path(records) / agent.name.replace(":", "_").replace("/", "_") if records is not None else None
    if folder is not None and folder.is_dir():
        for old in folder.glob("*.json"):  # records of an earlier run of this agent would mix two suites
            old.unlink()
    for name in names:
        grade, record = play(release, agent, name, tracing)
        result.grades.append(grade)
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{name}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        if on_grade is not None:
            on_grade(grade)
    result.seconds = time.time() - started
    return result


def table(results: list[AgentResult], bar: float = PASS_BAR, tier_bar: float = TIER_BAR) -> str:
    tiers = [tier for tier in TIERS if any(one.of(tier) for one in results)]
    head = ["agent"] + tiers + ["all", "mean score", "environment"]
    rows = [head]
    for one in results:
        row = [one.agent]
        for tier in tiers:
            grades = one.of(tier)
            row.append(f"{sum(1 for g in grades if g.passed)}/{len(grades)}")
        row.append(f"{sum(1 for g in one.grades if g.passed)}/{len(one.grades)}")
        row.append(f"{one.mean_score():.2f}")
        row.append("PASS" if one.passes(bar, tier_bar) else "FAIL")
        rows.append(row)
    widths = [max(len(row[index]) for row in rows) for index in range(len(head))]
    lines = ["  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)).rstrip() for row in rows]
    lines.insert(1, "  ".join("-" * width for width in widths))
    lines.append("")
    lines.append(
        f"A scenario counts only when every sub-goal check holds. PASS = at least {bar:.0%} of all scenarios "
        f"and at least {tier_bar:.0%} of each tier."
    )
    return "\n".join(lines)


def failures(result: AgentResult, limit: int = 3) -> str:
    """Why an agent failed, in the checks' own words."""
    lines = []
    for grade in [one for one in result.grades if not one.passed][:limit]:
        lines.append(f"  {grade.scenario} ({grade.tier}), score {grade.score}")
        if grade.error:
            lines.append(f"    error: {grade.error}")
        for outcome in grade.outcomes:
            if not outcome.held:
                lines.append(f"    {outcome.name}: {outcome.said}")
    return "\n".join(lines)
