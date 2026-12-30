from __future__ import annotations

from typing import Protocol

from ..episode import Episode


class Agent(Protocol):
    """Anything with a name that can work an episode and say something at the end."""

    name: str

    def run(self, episode: Episode) -> str: ...
