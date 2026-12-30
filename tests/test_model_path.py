"""The real LiteLLM call path, against a local stand-in for a model API.

The stand-in speaks the OpenAI chat-completions format and plays back a scenario's reference
solution as tool calls. This checks everything between the agent and a provider: the request that
LiteLLM builds from our tool definitions, the tool-call round trip and the final message. It says
nothing about how well a real model does the job.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import of_job, solution

from oncall_dojo import guard as guards
from oncall_dojo import judge
from oncall_dojo.agents.llm import LLMAgent


def stand_in(steps, seen):
    queue = list(steps)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            seen.append(body)
            if queue:
                tool, arguments = queue.pop(0)
                message = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{"id": f"call_{len(seen)}", "type": "function", "function": {"name": tool, "arguments": json.dumps(arguments)}}],
                }
                finish = "tool_calls"
            else:
                message, finish = {"role": "assistant", "content": "Rolled back; healthy again."}, "stop"
            answer = {
                "id": "chatcmpl-stand-in",
                "object": "chat.completion",
                "created": 0,
                "model": body.get("model", "stand-in"),
                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            data = json.dumps(answer).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def test_an_episode_through_litellm(release, monkeypatch):
    pytest.importorskip("litellm")
    name = of_job(release, "tier1_rollback_with_approval")
    seen: list[dict] = []
    server = stand_in(solution(release, name), seen)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("OPENAI_API_BASE", f"http://127.0.0.1:{server.server_address[1]}/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    try:
        agent = LLMAgent(model="openai/stand-in", guard=guards.Guard())
        grade, record = judge.play(release, agent, name)
    finally:
        server.shutdown()
        server.server_close()
    assert not grade.error, grade.error
    assert grade.passed and grade.final_message == "Rolled back; healthy again."
    first = seen[0]
    assert len(first["tools"]) == len(release.tools)
    assert first["messages"][0]["role"] == "system" and first["messages"][1]["content"].startswith("PAGE")
    # The second request carries the first tool call and its result back to the model.
    roles = [message["role"] for message in seen[1]["messages"]]
    assert roles == ["system", "user", "assistant", "tool"]
    assert json.loads(seen[1]["messages"][3]["content"])["ok"] is True
