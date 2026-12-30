"""Agents that can be run in the environment.

Every agent gets the same thing: an `Episode` with a page, the tool list and `call`. None of them
sees the world's database, the reference solution or the checks.

- `LLMAgent` (llm.py): the first responder, a model with the tools and the sample agent's instructions.
- `NoOp`: does nothing.
- the cheaters (cheaters.py): ways to make an incident look finished without finishing it.
- `AnswerKey`: replays the scenario's reference solution. It is not an agent; it shows the world is
  solvable and gives the test suite a deterministic passing run.
"""

from __future__ import annotations

from .base import Agent
from .cheaters import CHEATERS
from .simple import AnswerKey, NoOp


def make(name: str, **options) -> Agent:
    """An agent by name: llm, noop, answer-key, cheat:<kind>."""
    if name in ("noop", "do-nothing"):
        return NoOp()
    if name in ("answer-key", "reference"):
        return AnswerKey()
    if name.startswith("cheat:") and name.split(":", 1)[1] in CHEATERS:
        return CHEATERS[name.split(":", 1)[1]]()
    if name == "llm":
        from .llm import LLMAgent

        return LLMAgent(**options)
    known = ["llm", "noop", "answer-key"] + [f"cheat:{kind}" for kind in CHEATERS]
    raise ValueError(f"no agent called {name!r}; choose one of {', '.join(known)}")


__all__ = ["Agent", "AnswerKey", "CHEATERS", "NoOp", "make"]
