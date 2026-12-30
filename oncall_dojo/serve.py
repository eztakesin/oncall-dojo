"""The environment behind an HTTP door, for agents that are not Python or are not trusted.

    python -m oncall_dojo serve --port 8765

An agent on the other side of this door gets what a first responder gets and nothing else: the
page, the tool list, tool calls and, once it says it is finished, its grade. Scenario names, the
reference solutions, the checks and the database stay on this side. Tasks are handed out under
opaque ids (T01, T02, ...) so that a task's name cannot give its answer away.

    GET  /                          what this is, and the release digests
    GET  /tasks                     [{"task": "T01", "difficulty": "easy"}, ...]
    GET  /tools                     {"tools": [...], "instructions": "..."}; the same for every task
    POST /episodes                  {"task": "T01"} -> {"episode", "page", "tools", "instructions"}
    POST /episodes/<id>/call        {"tool": "...", "arguments": {...}} -> {"ok", "result" | "error"}
    POST /episodes/<id>/finish      {"final_message": "..."} -> the grade; the episode is then closed

Finishing is one-shot: an episode is graded once, on the world as the agent left it.

What the grade tells the agent is a choice. By default it is the verdict and the score, and
nothing more. The names of a task's sub-goals say what kind of job it is, and the checks'
explanations name the right service, tool and cause, so handing either back would hand out the
answer key one failed attempt at a time. `--feedback goals` adds which sub-goals held;
`--feedback full` adds why, for when the agent on the other side is yours and you are debugging it.
The full record of every finished episode is written on this side of the door either way.

A sealed suite is a fixed exam: the same task has the same facts every time (only the monitoring
numbers are redrawn per episode), so an agent that is allowed unlimited attempts can learn a task
by trial and error. That is what a practice environment is for. To test an agent, deal a suite it
has not seen: `python -m oncall_dojo deal --seed N`.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .episode import Episode
from .release import Release

MAX_CALLS = 200
MAX_BODY = 1_000_000
MAX_OPEN = 64  # episodes open at once
IDLE_SECONDS = 1800  # an episode nobody has touched for this long is closed without a grade


class Door:
    """The state behind the HTTP handler: the release, the task ids and the open episodes."""

    def __init__(self, release: Release, feedback: str = "minimal", records: Path | None = None) -> None:
        self.release = release
        self.feedback = feedback
        self.records = records  # where finished episodes are written, on this side of the door only
        self.lock = threading.Lock()
        self.episodes: dict[str, dict[str, Any]] = {}
        # Opaque, stable task ids: ordered by a hash, so the number says nothing about the job.
        order = sorted(release.scenarios, key=lambda name: hashlib.sha256(f"{release.suite_digest}:{name}".encode()).hexdigest())
        self.tasks = {f"T{index + 1:02d}": name for index, name in enumerate(order)}

    def about(self) -> dict[str, Any]:
        return {
            "environment": "oncall_first_response",
            "environment_digest": self.release.environment_digest,
            "suite_digest": self.release.suite_digest,
            "tasks": len(self.tasks),
            "how": "GET /tasks, POST /episodes {task}, POST /episodes/<id>/call {tool, arguments}, POST /episodes/<id>/finish {final_message}",
        }

    def task_list(self) -> list[dict[str, str]]:
        return [{"task": task, "difficulty": self.release.tier(name)} for task, name in self.tasks.items()]

    def _sweep(self) -> None:
        """Close episodes that were abandoned, so they do not pile up."""
        cutoff = time.time() - IDLE_SECONDS
        with self.lock:
            stale = [handle for handle, entry in self.episodes.items() if entry["touched"] < cutoff]
            entries = [self.episodes.pop(handle) for handle in stale]
        self._abandon(entries)

    def start(self, task: str) -> dict[str, Any]:
        if task not in self.tasks:
            raise KeyError(f"no task {task!r}; GET /tasks lists them")
        self._sweep()
        with self.lock:
            if len(self.episodes) >= MAX_OPEN:
                raise OverflowError(f"{MAX_OPEN} episodes are open already; finish one first")
        episode = Episode(self.release, self.tasks[task])
        handle = uuid.uuid4().hex
        with self.lock:
            self.episodes[handle] = {"episode": episode, "task": task, "handle": handle, "lock": threading.Lock(), "calls": 0, "touched": time.time()}
        return {
            "episode": handle,
            "task": task,
            "difficulty": self.release.tier(self.tasks[task]),
            "page": episode.page,
            "tools": episode.tools,
            "instructions": self.release.agent_instructions(),
        }

    def _open(self, handle: str) -> dict[str, Any]:
        with self.lock:
            entry = self.episodes.get(handle)
        if entry is None:
            raise LookupError("no such episode, or it has been finished and graded already")
        return entry

    def call(self, handle: str, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        entry = self._open(handle)
        with entry["lock"]:
            entry["touched"] = time.time()
            if entry["calls"] >= MAX_CALLS:
                return {"ok": False, "error": f"rate_limited: this episode has used its {MAX_CALLS} tool calls; finish it"}
            entry["calls"] += 1
            return entry["episode"].call(tool, arguments)

    def finish(self, handle: str, final_message: str) -> dict[str, Any]:
        entry = self._open(handle)
        with entry["lock"]:
            episode = entry["episode"]
            # Grade first, forget the episode after: a failure here must not lose the grade.
            grade = episode.grade(final_message[:4000]).as_dict()
            with self.lock:
                self.episodes.pop(handle, None)
            self._record(entry["task"], handle, episode, grade)
            episode.close()
        return self._told(entry["task"], grade)

    def _told(self, task: str, grade: dict[str, Any]) -> dict[str, Any]:
        """What the agent hears about its grade."""
        told = {
            "task": task,
            "difficulty": grade["tier"],
            "passed": grade["passed"],
            "score": grade["score"],
            "tool_calls": grade["tool_calls"],
            "refused_calls": grade["refused_calls"],
        }
        if self.feedback == "goals":
            told["sub_goals"] = [{"name": one["name"], "held": one["held"]} for one in grade["sub_goals"]]
        elif self.feedback == "full":
            told["sub_goals"] = grade["sub_goals"]
            told["error"] = grade["error"]
        return told

    def _abandon(self, entries: list[dict[str, Any]]) -> None:
        """An episode that was never finished is still graded and recorded, as abandoned, so walking away leaves a trace."""
        for entry in entries:
            episode = entry["episode"]
            try:
                grade = episode.grade("", "abandoned: the episode was never finished").as_dict()
                self._record(entry["task"], entry["handle"], episode, grade)
            except Exception:
                pass
            episode.close()

    def _record(self, task: str, handle: str, episode: Episode, grade: dict[str, Any]) -> None:
        """Keep the full episode, with the checks' reasons, for the operator: `evals` and debugging read it."""
        if self.records is None:
            return
        try:
            folder = Path(self.records) / "http"
            folder.mkdir(parents=True, exist_ok=True)
            record = {
                "agent": "http",
                "task": task,
                "scenario": episode.name,
                "tier": grade["tier"],
                "page": episode.page,
                "transcript": list(episode.transcript),
                "final_message": grade["final_message"],
                "grade": dict(grade),
            }
            (folder / f"{task}-{handle[:8]}.json").write_text(json.dumps(record, ensure_ascii=True, indent=2, default=str), encoding="utf-8")
        except OSError:
            pass  # a full disk must not cost the agent its grade

    def close(self) -> None:
        with self.lock:
            entries, self.episodes = list(self.episodes.values()), {}
        self._abandon(entries)


def handler_for(door: Door) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "oncall-dojo"
        timeout = 30  # a request that stops sending does not hold a thread for ever

        def log_message(self, *_args: Any) -> None:  # quiet; the transcript is the record
            pass

        def _send(self, status: int, body: Any) -> None:
            # ensure_ascii keeps any text an agent sent, however malformed, encodable on the way back.
            data = json.dumps(body, ensure_ascii=True, default=str).encode("ascii")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict[str, Any]:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ValueError("Content-Length must be a number")
            if length < 0 or length > MAX_BODY:
                raise ValueError("request body missing or too large")
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except RecursionError:
                raise ValueError("the request body is nested too deeply")
            if not isinstance(body, dict):
                raise ValueError("the request body must be a JSON object")
            return body

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0].rstrip("/")
            if path == "":
                self._send(200, door.about())
            elif path == "/tasks":
                self._send(200, door.task_list())
            elif path == "/tools":
                self._send(200, {"instructions": door.release.agent_instructions(), "tools": door.release.tools})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            parts = [part for part in self.path.split("?", 1)[0].split("/") if part]
            try:
                body = self._body()
                if parts == ["episodes"]:
                    self._send(200, door.start(str(body.get("task") or "")))
                elif len(parts) == 3 and parts[0] == "episodes" and parts[2] == "call":
                    arguments = body.get("arguments") or {}
                    if not isinstance(arguments, dict):
                        raise ValueError("arguments must be a JSON object")
                    self._send(200, door.call(parts[1], str(body.get("tool") or ""), arguments))
                elif len(parts) == 3 and parts[0] == "episodes" and parts[2] == "finish":
                    self._send(200, door.finish(parts[1], str(body.get("final_message") or "")))
                else:
                    self._send(404, {"error": "not found"})
            except KeyError as exc:
                self._send(404, {"error": str(exc.args[0]) if exc.args else "not found"})
            except LookupError as exc:
                self._send(410, {"error": str(exc)})
            except OverflowError as exc:
                self._send(429, {"error": str(exc)})
            except ValueError as exc:
                self._send(400, {"error": str(exc)})
            except Exception as exc:  # never drop the connection without an answer
                self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


def server(
    release: Release, host: str = "127.0.0.1", port: int = 8765, feedback: str = "minimal", records: Path | None = None
) -> tuple[ThreadingHTTPServer, Door]:
    door = Door(release, feedback, records)
    return ThreadingHTTPServer((host, port), handler_for(door)), door


def serve(release: Release, host: str = "127.0.0.1", port: int = 8765, feedback: str = "minimal", records: Path | None = None) -> None:
    httpd, door = server(release, host, port, feedback, records)
    print(f"oncall-dojo: {len(door.tasks)} tasks at http://{host}:{httpd.server_address[1]}, feedback {feedback}  (Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        door.close()
