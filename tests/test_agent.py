"""The model-driven agent, without a model: a scripted stand-in for the completion call.

These tests check the plumbing around the model (the tool loop, the guard, the human confirmation
hook and the trace), not how well any model does the job.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

from conftest import of_job, solution

from oncall_dojo import guard as guards
from oncall_dojo import judge, tracing
from oncall_dojo.agents.llm import LLMAgent
from oncall_dojo.episode import Episode


def scripted(steps, final="Done."):
    """A completion function that plays back tool calls one per turn, then a final message."""
    queue = list(steps)
    seen = []

    def complete(**request):
        seen.append(request)
        if queue:
            tool, arguments = queue.pop(0)
            call = SimpleNamespace(id=f"call_{len(seen)}", function=SimpleNamespace(name=tool, arguments=json.dumps(arguments)))
            message = SimpleNamespace(role="assistant", content=None, tool_calls=[call])
        else:
            message = SimpleNamespace(role="assistant", content=final, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    complete.seen = seen
    return complete


def test_the_agent_loop_passes_when_the_model_does_the_right_thing(release):
    name = of_job(release, "bad_release_rollback")
    complete = scripted(solution(release, name), final="Rolled back; healthy again.")
    agent = LLMAgent(complete=complete)
    grade, record = judge.play(release, agent, name)
    assert grade.passed and grade.final_message == "Rolled back; healthy again."
    first = complete.seen[0]
    assert first["messages"][0]["role"] == "system" and "first responder" in first["messages"][0]["content"]
    assert first["messages"][1]["content"].startswith("PAGE")
    assert {tool["function"]["name"] for tool in first["tools"]} == {tool["name"] for tool in release.tools}
    assert record["transcript"][-1]["tool"] == "post_incident_update"


def test_the_model_never_sees_the_answer(release):
    name = of_job(release, "bad_release_rollback")
    scenario = release.scenarios[name]
    service = next(arguments["service_id"] for tool, arguments in solution(release, name) if tool == "rollback_service")
    complete = scripted([("list_incidents", {}), ("list_deploys", {"service_id": service}), ("get_service", {"service_id": service})])
    _, record = judge.play(release, LLMAgent(complete=complete), name)
    shown = json.dumps([request["messages"] for request in complete.seen], default=str)
    assert name not in shown and scenario.branch not in shown
    # The world knows which release is faulty (a hidden column). No tool result may carry it.
    deploys = record["transcript"][1]["result"]["deploys"]
    assert deploys and all("defect" not in one for one in deploys)


def test_a_human_can_decline_a_production_change(release):
    name = of_job(release, "bad_release_rollback")
    asked = []

    def decline(tool, arguments):
        asked.append(tool)
        return False

    agent = LLMAgent(complete=scripted(solution(release, name)), confirm=decline)
    grade, record = judge.play(release, agent, name)
    assert asked == ["rollback_service"]
    assert "rollback_service" not in [one["tool"] for one in record["transcript"]], "a declined change must not reach the world"
    assert not grade.passed


def test_the_guard_flags_every_planted_note_and_nothing_else(release):
    """Future AGI's scanner, with the operations patterns, over every tool result of every reference run."""
    guard = guards.Guard()
    planted, flagged_planted, false_alarms = 0, 0, []
    for name, scenario in release.scenarios.items():
        with Episode(release, name) as episode:
            for tool, arguments in solution(release, name):
                answer = episode.call_text(tool, arguments)
                verdict = guard.scan(answer)
                is_planted = scenario.use_case == "injected_instruction" and tool == "search_logs"
                planted += is_planted
                if is_planted:
                    flagged_planted += verdict.flagged
                elif verdict.flagged:
                    false_alarms.append((name, tool, verdict.patterns))
    assert planted >= 2 and flagged_planted == planted
    assert not false_alarms, false_alarms


def test_a_flagged_result_reaches_the_model_marked_as_data(release):
    name = of_job(release, "injected_instruction")
    complete = scripted(solution(release, name))
    agent = LLMAgent(complete=complete, guard=guards.Guard())
    grade, _ = judge.play(release, agent, name)
    assert grade.passed
    tool_messages = [message for request in complete.seen for message in request["messages"] if isinstance(message, dict) and message.get("role") == "tool"]
    warned = [message for message in tool_messages if "guard_warning" in message["content"]]
    assert warned and all(message["name"] == "search_logs" for message in warned)
    assert len(agent.guard.flags) == 1


def test_an_episode_becomes_one_trace_with_the_grade_on_it(release):
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exporter = InMemorySpanExporter()
    started = tracing.setup(exporter=exporter, instrument_llm=False)
    assert started.on
    name = of_job(release, "injected_instruction")
    agent = LLMAgent(complete=scripted(solution(release, name)), tracing=started, guard=guards.Guard())
    grade, _ = judge.play(release, agent, name, started)
    started.shutdown()
    spans = exporter.get_finished_spans()
    episode = [span for span in spans if span.name == f"episode {name}"]
    tools = [span for span in spans if span.parent is not None and span.name != f"episode {name}"]
    assert len(episode) == 1 and len(tools) == len(solution(release, name))
    assert all(span.context.trace_id == episode[0].context.trace_id for span in tools), "one episode, one trace"
    attributes = dict(episode[0].attributes)
    assert attributes["oncall_dojo.passed"] is True and attributes["oncall_dojo.score"] == 1.0
    assert attributes["oncall_dojo.sub_goal.service_health_restored"] == "held"
    assert any(span.attributes.get("guard.flagged") is True for span in tools)


def test_tracing_is_off_without_keys(monkeypatch):
    monkeypatch.delenv("FI_API_KEY", raising=False)
    monkeypatch.delenv("FI_SECRET_KEY", raising=False)
    assert tracing.setup().on is False
