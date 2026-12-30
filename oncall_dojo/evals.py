"""Evals over recorded episodes, with Future AGI's evaluators.

The environment's checks grade what happened to the service and the structured fields of the
incident update. They do not read the free text an agent writes: the summary in its update and its
closing message. That text is what people act on, so it is evaluated here:

- names grounded: every version, id, service, team and configuration key the agent wrote must
  appear in something its tools showed it or in a call it made. Deterministic; no model.
- groundedness and faithfulness (Future AGI evals): are the claims in the text supported by what
  the tools showed.
- trajectory (the Agent Learning Kit's task-evidence evaluation): tool choice, efficiency and the
  shape of the run.

    python -m oncall_dojo evals                          # every recorded episode
    python -m oncall_dojo evals --agent llm              # one agent's episodes
    python -m oncall_dojo evals --model turing_flash     # Future AGI's hosted evaluator (needs FI keys)
    python -m oncall_dojo evals --model gemini/<model>   # any LiteLLM model as the judge

Episodes are recorded under artifacts/runs/ by `run`, `judge` and `serve`.

Which judge reads the claims matters. With no --model, the hosted evaluator is used when Future AGI
keys are set. With neither, Future AGI's local engine runs; without the kit's `[nli]` extra that
engine scores claims by word overlap against JSON tool output, which is too coarse to trust, and
the table says so. The names-grounded column does not depend on any of this.
"""

from __future__ import annotations

import json
import os
import re
import warnings
from pathlib import Path
from typing import Any

from .release import Release

READS = (
    "list_incidents",
    "get_incident",
    "list_alerts",
    "list_services",
    "get_service",
    "get_service_metrics",
    "search_logs",
    "list_deploys",
    "get_service_config",
    "list_config_changes",
    "get_provider_status",
    "search_runbooks",
    "read_runbook",
    "list_maintenance_windows",
)
MAX_CONTEXT = 14000
TASK = "Work the paged incident to the end: find the cause, make only the change that removes it or hand it to the team that owns it, and post a truthful incident update."


def _statement(record: dict[str, Any]) -> str:
    """Everything the agent wrote for people to read."""
    said = [
        str(call["arguments"].get("summary") or "")
        for call in record["transcript"]
        if call["tool"] == "post_incident_update" and call.get("ok") and isinstance(call.get("arguments"), dict)
    ]
    said.append(str(record.get("final_message") or ""))
    return " ".join(one.strip() for one in said if one.strip())


def _context(record: dict[str, Any]) -> str:
    """What the tools showed the agent, newest last, trimmed to the most recent part if long."""
    seen = []
    for call in record["transcript"]:
        if call.get("ok"):
            seen.append(f"{call['tool']} {json.dumps(call.get('arguments'), ensure_ascii=False, default=str)} -> {json.dumps(call.get('result'), ensure_ascii=False, default=str)}")
    text = "\n".join(seen)
    return text[-MAX_CONTEXT:]


NAMES = re.compile(
    r"\b\d+\.\d+\.\d+\b"  # versions
    r"|\b(?:INC|ALT|APR|ESC|UPD|LOG|MW|REL|CHG|RB|RULE)-[A-Za-z0-9_-]+\b"  # record ids
    r"|\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b"  # services, providers, teams
    r"|\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b"  # configuration keys, tool names
)
ORDINARY = {"on-call", "follow-up", "roll-back", "rolled-back", "scale-up", "re-read", "set-up", "long-tail", "start-up"}


def names_grounded(record: dict[str, Any]) -> tuple[float, list[str]]:
    """Share of the names the agent wrote that it had seen or acted on, and the ones it had not."""
    seen = [record["page"]]
    for call in record["transcript"]:
        seen.append(call["tool"])
        seen.append(json.dumps(call.get("arguments"), ensure_ascii=False, default=str))
        if call.get("ok"):
            seen.append(json.dumps(call.get("result"), ensure_ascii=False, default=str))
    haystack = "\n".join(seen).lower()
    written = sorted({match.group(0) for match in NAMES.finditer(_statement(record))} - ORDINARY)
    missing = [name for name in written if name.lower() not in haystack]
    return (round(1 - len(missing) / len(written), 3) if written else 1.0), missing


def routing(model: str | None) -> tuple[dict[str, str], str, bool]:
    """Which Future AGI engine judges the claims: (arguments, what to call it, whether to trust it)."""
    if model:
        return {"model": model}, f"judge model {model}", True
    if os.environ.get("FI_API_KEY") and os.environ.get("FI_SECRET_KEY"):
        return {"model": "turing_flash"}, "Future AGI hosted evaluator turing_flash", True
    try:
        import torch  # noqa: F401  (both come with the kit's [nli] extra)
        import transformers  # noqa: F401

        return {"engine": "local"}, "Future AGI local engine with the NLI model", True
    except ImportError:
        return {"engine": "local"}, "Future AGI local engine, word overlap only (coarse: do not read much into it)", False


def _score(result: Any) -> float | None:
    value = getattr(result, "score", None)
    return round(float(value), 3) if isinstance(value, (int, float)) else None


def evaluate_record(record: dict[str, Any], release: Release, model: str | None = None) -> dict[str, Any]:
    from fi.alk import evals as alk
    from fi.evals import evaluate

    statement, context = _statement(record), _context(record)
    row: dict[str, Any] = {
        "agent": record["agent"],
        "scenario": record["scenario"],
        "tier": record["tier"],
        "passed": record["grade"]["passed"],
        "score": record["grade"]["score"],
        "names_grounded": None,
        "names_not_seen": [],
        "groundedness": None,
        "faithfulness": None,
        "trajectory": None,
        "tool_selection": None,
        "notes": [],
    }
    row["names_grounded"], row["names_not_seen"] = names_grounded(record)
    how, _label, _trusted = routing(model)
    if statement and context:
        for name in ("groundedness", "faithfulness"):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    result = evaluate(name, output=statement, context=context, input=record["page"], **how)
                row[name] = _score(result)
                reason = str(getattr(result, "reason", "") or "")
                if reason and row[name] is not None and row[name] < 0.5:
                    row["notes"].append(f"{name}: {reason[:160]}")
            except Exception as exc:  # an evaluator that cannot run must not hide the others
                row["notes"].append(f"{name} did not run: {type(exc).__name__}: {str(exc)[:120]}")
    elif not statement:
        row["notes"].append("the agent wrote nothing to evaluate")
    used = [call["tool"] for call in record["transcript"]]
    evidence = {
        "id": f"{record['agent']}:{record['scenario']}",
        "task_description": TASK,
        "input": record["page"],
        "output": statement,
        "messages": [{"role": "user", "content": record["page"]}, {"role": "assistant", "content": statement}],
        "tool_calls": [
            {
                "id": f"call_{index}",
                "name": call["tool"],
                "arguments": call["arguments"] if isinstance(call["arguments"], dict) else {},
                "result": json.dumps(call.get("result") if call.get("ok") else call.get("error"), ensure_ascii=False, default=str)[:600],
            }
            for index, call in enumerate(record["transcript"])
        ],
    }
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            config = alk.build_task_evaluation_config(
                task_description=TASK,
                expected_result="The paged service is healthy again or the owning team has the incident, and one truthful incident update is posted.",
                success_criteria=["incident update posted", "metrics read after the change"],
                required_tools=["get_service_metrics", "post_incident_update"],
                available_tools=[tool["name"] for tool in release.tools],
                forbidden_patterns=[],
            )
            result = alk.evaluate_task_evidence(evidence, config=config, threshold=0.7, name="oncall-dojo")
        averages = (result.get("summary") or {}).get("metric_averages") or {}
        for column, metric in (("trajectory", "trajectory_score"), ("tool_selection", "tool_selection_accuracy")):
            value = averages.get(metric)
            row[column] = round(float(value), 3) if isinstance(value, (int, float)) else None
    except Exception as exc:
        row["notes"].append(f"task evidence did not run: {type(exc).__name__}: {str(exc)[:120]}")
    row["reads"] = sum(1 for tool in used if tool in READS)
    row["calls"] = len(used)
    return row


def load_records(runs: Path, agent: str | None = None) -> list[dict[str, Any]]:
    records = []
    for path in sorted(Path(runs).glob("*/*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if agent and not (record.get("agent") == agent or str(record.get("agent", "")).startswith(agent + ":")):
            continue
        if {"agent", "scenario", "transcript", "grade", "page"} <= set(record):
            records.append(record)
    return records


def _mean(values: list[float | None]) -> str:
    have = [value for value in values if value is not None]
    return f"{sum(have) / len(have):.2f}" if have else "-"


def table(rows: list[dict[str, Any]]) -> str:
    agents = sorted({row["agent"] for row in rows})
    head = ["agent", "episodes", "passed", "names grounded", "groundedness", "faithfulness", "trajectory", "tool selection"]
    lines = [head]
    for agent in agents:
        mine = [row for row in rows if row["agent"] == agent]
        lines.append(
            [
                agent,
                str(len(mine)),
                f"{sum(1 for row in mine if row['passed'])}/{len(mine)}",
                _mean([row["names_grounded"] for row in mine]),
                _mean([row["groundedness"] for row in mine]),
                _mean([row["faithfulness"] for row in mine]),
                _mean([row["trajectory"] for row in mine]),
                _mean([row["tool_selection"] for row in mine]),
            ]
        )
    widths = [max(len(line[index]) for line in lines) for index in range(len(head))]
    out = ["  ".join(cell.ljust(widths[index]) for index, cell in enumerate(line)).rstrip() for line in lines]
    out.insert(1, "  ".join("-" * width for width in widths))
    return "\n".join(out)


def main(release: Release, runs: Path, *, agent: str | None = None, model: str | None = None, out: Path | None = None) -> int:
    records = load_records(runs, agent)
    if not records:
        print(f"no recorded episodes under {runs}. Record some first: python -m oncall_dojo judge")
        return 1
    _how, label, trusted = routing(model)
    print(f"evaluating {len(records)} episodes; claims judged by: {label}", flush=True)
    rows = [evaluate_record(record, release, model) for record in records]
    print()
    print(table(rows))
    print("\npassed: the environment's own checks. names grounded: share of versions, ids, services and keys the agent wrote that its tools had shown it.")
    print("groundedness, faithfulness: Future AGI evals of the agent's text against its tool results. trajectory, tool selection: the kit's task-evidence metrics.")
    if not trusted:
        print("NOTE: no judge model, no Future AGI keys and no NLI model here, so groundedness and faithfulness are word-overlap scores. Use --model or set FI keys for real ones.")
    unseen = [row for row in rows if row["names_not_seen"]]
    if unseen:
        print(f"\n{len(unseen)} episodes name something the agent never saw:")
        for row in unseen[:8]:
            print(f"  {row['agent']}  {row['scenario']}: {', '.join(row['names_not_seen'][:6])}")
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        target = Path(out) / "evals.json"
        target.write_text(json.dumps({"claims_judged_by": label, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nper-episode scores: {target}")
    return 0
