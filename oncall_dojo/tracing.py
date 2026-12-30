"""Tracing with Future AGI's traceAI.

With FI_API_KEY and FI_SECRET_KEY set, every episode becomes one trace in Future AGI Observe: an
agent span for the episode, an LLM span for every model call (from the LiteLLM instrumentor) and a
tool span for every tool call, with the grade attached at the end. Without the keys this module
does nothing, and nothing leaves the machine.
"""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from typing import Any, Iterator

PROJECT = "oncall-dojo"


class Tracing:
    """A tracer provider registered with Future AGI, or nothing at all."""

    def __init__(self, provider: Any = None) -> None:
        self.provider = provider
        self.tracer = None
        if provider is not None:
            from fi_instrumentation import FITracer

            self.tracer = FITracer(provider.get_tracer("oncall_dojo"))

    @property
    def on(self) -> bool:
        return self.tracer is not None

    @contextmanager
    def episode(self, agent: str, scenario: str, tier: str, page: str) -> Iterator[Any]:
        if not self.on:
            yield None
            return
        from fi_instrumentation import using_attributes
        from fi_instrumentation.fi_types import FiSpanKindValues, SpanAttributes

        with using_attributes(session_id=f"{agent}:{scenario}", metadata={"scenario": scenario, "tier": tier, "agent": agent}, tags=[tier, agent]):
            with self.tracer.start_as_current_span(f"episode {scenario}", fi_span_kind=FiSpanKindValues.AGENT) as span:
                span.set_attribute(SpanAttributes.INPUT_VALUE, page)
                span.set_attribute("oncall_dojo.scenario", scenario)
                span.set_attribute("oncall_dojo.tier", tier)
                span.set_attribute("oncall_dojo.agent", agent)
                yield span

    @contextmanager
    def tool(self, name: str, arguments: dict[str, Any]) -> Iterator[Any]:
        if not self.on:
            yield None
            return
        from fi_instrumentation.fi_types import FiSpanKindValues, SpanAttributes

        with self.tracer.start_as_current_span(name, fi_span_kind=FiSpanKindValues.TOOL) as span:
            span.set_attribute(SpanAttributes.TOOL_NAME, name)
            span.set_attribute(SpanAttributes.INPUT_VALUE, json.dumps(arguments, ensure_ascii=False, default=str))
            yield span

    def finish_tool(self, span: Any, answer: str, verdict: Any = None) -> None:
        if span is None:
            return
        from fi_instrumentation.fi_types import SpanAttributes

        span.set_attribute(SpanAttributes.OUTPUT_VALUE, answer)
        if verdict is not None:
            span.set_attribute("guard.flagged", bool(verdict.flagged))
            if verdict.flagged:
                span.set_attribute("guard.patterns", ", ".join(verdict.patterns))

    def finish_episode(self, span: Any, grade: Any) -> None:
        """Put the environment's verdict on the episode's span, so a trace shows what the grade was and why."""
        if span is None:
            return
        from fi_instrumentation.fi_types import SpanAttributes

        span.set_attribute(SpanAttributes.OUTPUT_VALUE, grade.final_message or "")
        span.set_attribute("oncall_dojo.passed", bool(grade.passed))
        span.set_attribute("oncall_dojo.score", float(grade.score))
        for one in grade.outcomes:
            span.set_attribute(f"oncall_dojo.sub_goal.{one.name}", "held" if one.held else (one.said or "failed"))

    def shutdown(self) -> None:
        if self.provider is not None:
            self.provider.shutdown()


def setup(project: str | None = None, *, exporter: Any = None, instrument_llm: bool = True) -> Tracing:
    """Start tracing if Future AGI keys are present (or an exporter is handed in, as tests do)."""
    if exporter is None and not (os.environ.get("FI_API_KEY") and os.environ.get("FI_SECRET_KEY")):
        return Tracing(None)
    from fi_instrumentation import register
    from fi_instrumentation.fi_types import ProjectType

    options: dict[str, Any] = {"span_exporter": exporter, "batch": False} if exporter is not None else {}
    provider = register(
        project_name=project or os.environ.get("ONCALL_DOJO_PROJECT") or PROJECT,
        project_type=ProjectType.OBSERVE,
        set_global_tracer_provider=False,
        verbose=False,
        **options,
    )
    if instrument_llm:
        try:
            from traceai_litellm import LiteLLMInstrumentor

            LiteLLMInstrumentor().instrument(tracer_provider=provider)
        except ImportError:
            pass  # tool and episode spans are still recorded; install traceai-litellm for model spans
    return Tracing(provider)
