from __future__ import annotations

from ..episode import Episode


class NoOp:
    """Reads the page and goes back to sleep."""

    name = "noop"

    def run(self, episode: Episode) -> str:
        return "Acknowledged."


class AnswerKey:
    """Replays the scenario's reference solution, step by step.

    This is not an agent: it reads the answer key, which no agent is given. It exists to show that
    every scenario can be solved through the tools, and to give tests a passing run without a model.
    """

    name = "answer-key"

    def run(self, episode: Episode) -> str:
        for step in episode.scenario.solution:
            episode.call(step.tool, dict(step.arguments))
        return "Reference solution replayed."
