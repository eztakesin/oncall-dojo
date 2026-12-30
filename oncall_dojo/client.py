"""A small client for the HTTP door (`python -m oncall_dojo serve`). Standard library only.

As a library:

    from oncall_dojo.client import Remote
    remote = Remote("http://127.0.0.1:8765")
    episode = remote.start("T01")          # episode.page, episode.tools, episode.instructions
    episode.call("list_incidents")
    grade = episode.finish("what I did")

From a shell:

    python -m oncall_dojo.client tasks
    python -m oncall_dojo.client instructions          # what every agent of this environment is told
    python -m oncall_dojo.client tools                 # the tool list
    python -m oncall_dojo.client start T01             # add --full to print the tools with it
    python -m oncall_dojo.client call <episode> get_service_metrics '{"service_id": "search-api"}'
    python -m oncall_dojo.client finish <episode> "Rolled search-api back; healthy again."
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

DEFAULT_URL = "http://127.0.0.1:8765"


class Remote:
    def __init__(self, url: str | None = None) -> None:
        self.url = (url or os.environ.get("ONCALL_DOJO_URL") or DEFAULT_URL).rstrip("/")
        # The door is local; never send it through a proxy.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _request(self, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.url + path, data=data, headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
        try:
            with self._opener.open(request, timeout=120) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise RuntimeError(f"{exc.code} from the environment: {detail}") from None

    def about(self) -> dict[str, Any]:
        return self._request("/")

    def tasks(self) -> list[dict[str, str]]:
        return self._request("/tasks")

    def tools(self) -> dict[str, Any]:
        return self._request("/tools")

    def start(self, task: str) -> "RemoteEpisode":
        opened = self._request("/episodes", {"task": task})
        return RemoteEpisode(self, opened["episode"], opened["task"], opened["difficulty"], opened["page"], opened["tools"], opened["instructions"])

    def call(self, episode: str, tool: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request(f"/episodes/{episode}/call", {"tool": tool, "arguments": arguments or {}})

    def finish(self, episode: str, final_message: str = "") -> dict[str, Any]:
        return self._request(f"/episodes/{episode}/finish", {"final_message": final_message})


@dataclass
class RemoteEpisode:
    remote: Remote
    id: str
    task: str
    difficulty: str
    page: str
    tools: list[dict] = field(default_factory=list)
    instructions: str = ""

    def call(self, tool: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.remote.call(self.id, tool, arguments)

    def finish(self, final_message: str = "") -> dict[str, Any]:
        return self.remote.finish(self.id, final_message)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    remote, command, rest = Remote(), argv[0], argv[1:]
    try:
        if command == "tasks":
            out: Any = remote.tasks()
        elif command == "instructions":
            print(remote.tools()["instructions"])
            return 0
        elif command == "tools":
            out = remote.tools()["tools"]
        elif command == "start" and len([one for one in rest if one != "--full"]) == 1:
            episode = remote.start(next(one for one in rest if one != "--full"))
            out = {"episode": episode.id, "task": episode.task, "difficulty": episode.difficulty, "page": episode.page}
            if "--full" in rest:
                out.update({"tools": episode.tools, "instructions": episode.instructions})
        elif command == "call" and len(rest) in (2, 3):
            out = remote.call(rest[0], rest[1], json.loads(rest[2]) if len(rest) == 3 else {})
        elif command == "finish" and len(rest) in (1, 2):
            out = remote.finish(rest[0], rest[1] if len(rest) == 2 else "")
        else:
            print(__doc__)
            return 2
    except (RuntimeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
