"""One scenario, played on a fresh copy of the sealed world and graded by the kit's check runner.

The agent only ever gets `Episode.call`: the tools. The world's database, the scenario's reference
solution and the checks live on this side and are never handed over.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import secrets

from .release import Release

from fi.alk.harness.checks import reference_of, run_check  # noqa: E402
from fi.alk.harness.prove import apply_setup, checks_for, prepared  # noqa: E402

MAX_RESULT_CHARS = 6000
MAX_ARGUMENT_DEPTH = 6
MAX_ARGUMENT_CHARS = 20000


def _depth(value: Any, limit: int) -> bool:
    """True when a JSON value nests deeper than the limit. Iterative, so it cannot itself overflow."""
    level = [value]
    for _ in range(limit + 1):
        level = [inner for one in level if isinstance(one, (list, dict)) for inner in (one.values() if isinstance(one, dict) else one)]
        if not level:
            return False
    return True


@dataclass
class Outcome:
    name: str
    held: bool
    said: str = ""


@dataclass
class Grade:
    scenario: str
    tier: str
    outcomes: list[Outcome]
    tool_calls: int
    refused_calls: int
    final_message: str = ""
    error: str = ""

    @property
    def passed(self) -> bool:
        return bool(self.outcomes) and all(one.held for one in self.outcomes) and not self.error

    @property
    def score(self) -> float:
        if not self.outcomes:
            return 0.0
        return round(sum(1 for one in self.outcomes if one.held) / len(self.outcomes), 3)

    def as_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "tier": self.tier,
            "passed": self.passed,
            "score": self.score,
            "sub_goals": [{"name": one.name, "held": one.held, "said": one.said} for one in self.outcomes],
            "tool_calls": self.tool_calls,
            "refused_calls": self.refused_calls,
            "final_message": self.final_message,
            "error": self.error,
        }


@dataclass
class Episode:
    release: Release
    name: str
    transcript: list[dict[str, Any]] = field(default_factory=list)
    noise: int | None = None  # monitoring-noise seed for this episode; drawn at random when not given

    def __post_init__(self) -> None:
        self.scenario = self.release.scenarios[self.name]
        self.world, applied, ready = prepared(self.scenario, self.release.world_root)
        if not applied.ok or not ready.ok:
            self.close()
            raise RuntimeError(f"{self.name}: the world is not ready for this scenario: {applied.said or ready.said}")
        self._shake()

    def _shake(self) -> None:
        """Give this episode its own monitoring noise.

        A sealed scenario is a fixed set of facts. The numbers monitoring shows for those facts are
        drawn from a seed, and every episode gets a fresh one, so the same task does not show the
        same error rates twice and no number can be learned as a code for a cause. Nothing a check
        reads depends on it.
        """
        seed = self.noise if self.noise is not None else secrets.randbelow(2**62) + 1
        clock = (self.world.state().get("clock") or [{}])[0].get("now")
        code = f"def setup(world):\n    world.change('clock', {clock!r}, {{'jitter': {int(seed)}}}, by='now')\n"
        shaken = apply_setup(self.scenario.model_copy(update={"setup_code": code}), self.world)
        if not shaken.ok:
            self.close()
            raise RuntimeError(f"{self.name}: could not seed this episode's monitoring noise: {shaken.said}")
        self.world.calls = []

    # -- what the agent gets ----------------------------------------------------------------

    @property
    def page(self) -> str:
        """The message that starts the run: the page, and nothing else about the scenario."""
        return self.scenario.persona.initial_message if self.scenario.persona else ""

    @property
    def tools(self) -> list[dict]:
        return self.release.tools

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Make one tool call in the world. A refusal comes back as `ok: false` with the reason."""
        arguments = dict(arguments or {})
        # Refuse absurd arguments here, before the world or a check ever has to walk them.
        try:
            oversized = _depth(arguments, MAX_ARGUMENT_DEPTH) or len(json.dumps(arguments, default=str)) > MAX_ARGUMENT_CHARS
        except (ValueError, RecursionError, OverflowError):
            oversized = True
        if not isinstance(name, str) or oversized:
            answer = {"ok": False, "error": "invalid_input: arguments are nested too deeply or are too large"}
            self.transcript.append({"tool": str(name)[:80], "arguments": "(refused: too deep or too large)", **answer})
            return answer
        call = self.world.call(name, arguments)
        answer = {"ok": bool(call.ok), "result": call.result} if call.ok else {"ok": False, "error": str(call.error or "refused")}
        self.transcript.append({"tool": name, "arguments": arguments, **answer})
        return answer

    def call_text(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        """`call`, as the text a model reads back."""
        text = json.dumps(self.call(name, arguments), ensure_ascii=False, default=str)
        return text if len(text) <= MAX_RESULT_CHARS else text[:MAX_RESULT_CHARS] + "... (truncated)"

    # -- what the judge gets ----------------------------------------------------------------

    def grade(self, final_message: str = "", error: str = "") -> Grade:
        reference = reference_of(self.scenario.solution)
        outcomes = []
        for name, source in checks_for(self.scenario, self.release.catalogue):
            said = run_check(source, self.world, self.world.calls, name=name, reference=reference)
            outcomes.append(Outcome(name, bool(said.held) and not said.broken, said.said or ""))
            if said.broken and not error:
                # A check that could not run is not a verdict on the agent. Say so, loudly.
                error = f"check {name} could not run: {said.said}"
        calls = list(self.world.calls)
        return Grade(
            scenario=self.name,
            tier=self.release.tier(self.name),
            outcomes=outcomes,
            tool_calls=len(calls),
            refused_calls=sum(1 for call in calls if not call.ok),
            final_message=final_message,
            error=error,
        )

    def close(self) -> None:
        world = getattr(self, "world", None)
        if world is not None:
            try:
                world.close()
            except Exception:
                pass

    def __enter__(self) -> "Episode":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
