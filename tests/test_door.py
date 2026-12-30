"""The HTTP door: an agent on the other side gets the page, the tools and a grade, and nothing else."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from oncall_dojo.client import Remote
from oncall_dojo.serve import server


@pytest.fixture()
def door(release):
    httpd, state = server(release, port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    remote = Remote(f"http://127.0.0.1:{httpd.server_address[1]}")
    yield remote, state
    httpd.shutdown()
    httpd.server_close()
    state.close()


def _raw(remote: Remote, path: str, body: bytes, headers: dict | None = None):
    request = urllib.request.Request(remote.url + path, data=body, headers=headers or {"Content-Type": "application/json"}, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def test_task_ids_say_nothing_about_the_job(release, door):
    remote, state = door
    tasks = remote.tasks()
    assert len(tasks) == len(release.scenarios)
    for one in tasks:
        assert set(one) == {"task", "difficulty"}
        assert one["task"].startswith("T") and one["task"][1:].isdigit()


def test_answer_key_over_http_passes_and_finishes_once(release, door):
    remote, state = door
    task, name = next((task, name) for task, name in state.tasks.items() if release.scenarios[name].use_case == "tier1_rollback_with_approval")
    episode = remote.start(task)
    assert "PAGE" in episode.page and len(episode.tools) == len(release.tools)
    for step in release.scenarios[name].solution:
        episode.call(step.tool, dict(step.arguments))
    grade = episode.finish("done")
    assert grade["passed"] is True and grade["score"] == 1.0
    assert "scenario" not in grade, "the job's name would leak"
    with pytest.raises(RuntimeError, match="410"):
        episode.finish("again")
    with pytest.raises(RuntimeError, match="410"):
        episode.call("list_incidents")


def test_a_grade_says_how_it_went_and_not_what_the_job_was(release, door):
    remote, state = door
    episode = remote.start(remote.tasks()[0]["task"])
    grade = episode.finish("I did nothing")
    assert grade["passed"] is False and grade["score"] == 0
    # No sub-goal names (they say what kind of job it was) and no reasons (they name the answer).
    assert set(grade) == {"task", "difficulty", "passed", "score", "tool_calls", "refused_calls"}


def test_the_operator_keeps_the_full_record(release, tmp_path):
    from oncall_dojo.serve import Door

    door = Door(release, records=tmp_path)
    task = next(iter(door.tasks))
    opened = door.start(task)
    door.call(opened["episode"], "list_incidents", {})
    door.finish(opened["episode"], "nothing done")
    abandoned = door.start(task)
    door.close()
    records = sorted((tmp_path / "http").glob("*.json"))
    assert len(records) == 2, "a finished episode and an abandoned one"
    import json

    loaded = [json.loads(path.read_text()) for path in records]
    finished = next(one for one in loaded if not one["grade"]["error"])
    assert finished["scenario"] == door.tasks[task] and finished["transcript"][0]["tool"] == "list_incidents"
    assert all("said" in goal for goal in finished["grade"]["sub_goals"])
    assert any("abandoned" in one["grade"]["error"] for one in loaded)
    assert abandoned["episode"]


def test_a_malformed_final_message_does_not_lose_the_grade(release, door):
    remote, _state = door
    episode = remote.start(remote.tasks()[0]["task"])
    status, grade = _raw(remote, f"/episodes/{episode.id}/finish", b'{"final_message": "all good \\ud800"}')
    assert status == 200 and grade["passed"] is False


def test_bad_requests_get_an_answer(release, door):
    remote, _state = door
    assert _raw(remote, "/episodes", b'{"task": "T99"}')[0] == 404
    assert _raw(remote, "/episodes", b"not json")[0] == 400
    assert _raw(remote, "/episodes", b"[1, 2]")[0] == 400
    assert _raw(remote, "/episodes", b"[" * 100000 + b"]" * 100000)[0] == 400
    assert _raw(remote, "/episodes/nope/call", b'{"tool": "list_incidents"}')[0] == 410
    episode = remote.start(remote.tasks()[0]["task"])
    assert _raw(remote, f"/episodes/{episode.id}/call", b'{"tool": "list_incidents", "arguments": [1]}')[0] == 400
    answer = episode.call("no_such_tool", {})
    assert answer["ok"] is False
    episode.finish()
