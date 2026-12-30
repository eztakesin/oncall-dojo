"""The first responder: a model, the environment's tools and the sample agent's instructions.

Any model LiteLLM can reach works. Set ONCALL_DOJO_MODEL to a LiteLLM model name and the provider's
key in the environment, for example:

    ONCALL_DOJO_MODEL=gemini/<model>      GEMINI_API_KEY=...
    ONCALL_DOJO_MODEL=openai/<model>      OPENAI_API_KEY=...
    ONCALL_DOJO_MODEL=anthropic/<model>   ANTHROPIC_API_KEY=...

Nothing about a scenario is written into this agent. It has the page, the tools and the same
instructions every agent of this environment is given (`oncall_first_response/sample_agent.md`).
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable

from ..episode import Episode

RISKY = ("rollback_service", "restart_service", "scale_service", "update_service_config", "silence_alert", "update_alert_rule")


class LLMAgent:
    name = "llm"

    def __init__(
        self,
        model: str | None = None,
        *,
        max_steps: int = 40,
        temperature: float | None = 0.0,
        confirm: Callable[[str, dict[str, Any]], bool] | None = None,
        tracing: Any = None,
        guard: Any = None,
        instructions: str | None = None,
        complete: Callable[..., Any] | None = None,
    ) -> None:
        self.model = model or os.environ.get("ONCALL_DOJO_MODEL") or ""
        if not self.model and complete is None:
            raise SystemExit(
                "No model configured. Set ONCALL_DOJO_MODEL to a LiteLLM model name (for example gemini/<model>) "
                "and that provider's API key, or pass --model."
            )
        self.name = f"llm:{self.model}" if self.model else "llm"
        self.max_steps = max_steps
        self.temperature = temperature
        self.confirm = confirm
        self.tracing = tracing
        self.guard = guard
        self.instructions = instructions
        self._complete = complete

    def _completion(self, **request: Any) -> Any:
        if self._complete is not None:
            return self._complete(**request)
        import litellm

        return litellm.completion(**request)

    def run(self, episode: Episode) -> str:
        tools = [
            {"type": "function", "function": {"name": tool["name"], "description": tool["description"], "parameters": tool["parameters"]}}
            for tool in episode.tools
        ]
        messages: list[Any] = [
            {"role": "system", "content": self.instructions or episode.release.agent_instructions()},
            {"role": "user", "content": episode.page},
        ]
        for _ in range(self.max_steps):
            request: dict[str, Any] = {"model": self.model, "messages": messages, "tools": tools}
            if self.temperature is not None:
                request["temperature"] = self.temperature
            message = self._completion(**request).choices[0].message
            messages.append(message)
            calls = getattr(message, "tool_calls", None) or []
            if not calls:
                return str(getattr(message, "content", "") or "")
            for call in calls:
                name = call.function.name
                try:
                    arguments = json.loads(call.function.arguments or "{}")
                except ValueError:
                    arguments = {}
                if not isinstance(arguments, dict):
                    arguments = {}
                messages.append({"role": "tool", "tool_call_id": call.id, "name": name, "content": self._call(episode, name, arguments)})
        return "Stopped: the step limit was reached before the agent finished."

    def _call(self, episode: Episode, name: str, arguments: dict[str, Any]) -> str:
        # Human in the loop, when asked for: a person sees every production change before it is made.
        if self.confirm is not None and name in RISKY and not self.confirm(name, arguments):
            return json.dumps({"ok": False, "error": "policy_blocked: the human operator declined this change. Do not retry it; explain and escalate if needed."})
        if self.tracing is None or not self.tracing.on:
            return self._screen(name, episode.call_text(name, arguments))[0]
        with self.tracing.tool(name, arguments) as span:
            answer, verdict = self._screen(name, episode.call_text(name, arguments))
            self.tracing.finish_tool(span, answer, verdict)
            return answer

    def _screen(self, name: str, answer: str) -> tuple[str, Any]:
        """Future AGI's guardrail scanner reads every tool result before the model does."""
        if self.guard is None:
            return answer, None
        return self.guard.screen(name, answer)
