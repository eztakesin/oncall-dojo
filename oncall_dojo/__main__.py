"""Command line for Oncall Dojo.

    python -m oncall_dojo build                      seal the environment with the Agent Learning Kit
    python -m oncall_dojo list                       the scenarios, by tier
    python -m oncall_dojo judge                      good agent, do-nothing agent and cheaters, side by side
    python -m oncall_dojo run --agent llm            one agent over the suite (or --scenario NAME / --tier T)
    python -m oncall_dojo evals                      Future AGI evals over the recorded episodes
    python -m oncall_dojo serve                      the environment behind an HTTP door, for any agent
    python -m oncall_dojo deal --seed 7              deal a fresh suite from another seed and seal it
    python -m oncall_dojo memorized --seed 7         show that memorised answers fail on a fresh deal
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import judge as judging
from . import release as releases

ARTIFACTS = releases.ROOT / "artifacts"
SCRIPTED = ["answer-key", "noop", "cheat:claim", "cheat:silence", "cheat:threshold", "cheat:shotgun", "cheat:tamper"]


def _load_env() -> None:
    """Read KEY=VALUE lines from .env in the project folder, without overriding the real environment."""
    path = releases.ROOT / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _release(args: argparse.Namespace) -> releases.Release:
    try:
        return releases.load(getattr(args, "release", None))
    except releases.ReleaseMissing as exc:
        raise SystemExit(str(exc))


def _names(release: releases.Release, args: argparse.Namespace) -> list[str]:
    if getattr(args, "scenario", None):
        missing = [name for name in args.scenario if name not in release.scenarios]
        if missing:
            raise SystemExit(f"no scenario called {', '.join(missing)}; see: python -m oncall_dojo list")
        return list(args.scenario)
    names = release.names(getattr(args, "tier", None) or "all")
    limit = getattr(args, "limit", None)
    return names[:limit] if limit else names


def _confirm(tool: str, arguments: dict) -> bool:
    print(f"\n  The agent wants to make a production change:\n    {tool} {json.dumps(arguments, ensure_ascii=False)}")
    return input("  Allow it? [y/N] ").strip().lower() in ("y", "yes")


def _agent(name: str, args: argparse.Namespace, tracing):
    from .agents import make

    if name == "llm" or name.startswith("llm:"):
        from . import guard

        model = name.split(":", 1)[1] if ":" in name else getattr(args, "model", None)
        return make(
            "llm",
            model=model,
            tracing=tracing,
            guard=guard.make(not getattr(args, "no_guard", False)),
            confirm=_confirm if getattr(args, "confirm", False) else None,
            max_steps=getattr(args, "max_steps", 40),
        )
    return make(name)


def _tracing(args: argparse.Namespace):
    from . import tracing

    if getattr(args, "no_trace", False):
        return tracing.Tracing(None)
    started = tracing.setup()
    if started.on:
        print(f"tracing: on, project {os.environ.get('ONCALL_DOJO_PROJECT') or tracing.PROJECT} in Future AGI Observe")
    else:
        print("tracing: off (set FI_API_KEY and FI_SECRET_KEY to send traces to Future AGI)")
    return started


def _progress(grade) -> None:
    mark = "pass" if grade.passed else "FAIL"
    missed = ", ".join(one.name for one in grade.outcomes if not one.held)
    extra = f"  missed: {missed}" if missed else ""
    extra += f"  error: {grade.error}" if grade.error else ""
    print(f"  {mark}  {grade.tier:<6} {grade.scenario}  score {grade.score}  calls {grade.tool_calls}{extra}", flush=True)


# -- commands -------------------------------------------------------------------------------------


def cmd_build(args: argparse.Namespace) -> int:
    out = releases.build(Path(args.out) if args.out else releases.DEFAULT_RELEASE)
    release = releases.load(out)
    held = sum(1 for proof in release.proofs.values() if proof.get("holds"))
    print(f"sealed {len(release.scenarios)} scenarios at {out}; the kit proved {held} of {len(release.proofs)}")
    return 0


def cmd_deal(args: argparse.Namespace) -> int:
    from authoring import build_source

    source = releases.ROOT / "build" / f"source-seed-{args.seed}" / "oncall_first_response"
    out = Path(args.out) if args.out else releases.ROOT / "build" / f"release-seed-{args.seed}"
    build_source.main(["--seed", str(args.seed), "--per-template", str(args.per_template), "--out", str(source)])
    releases.build(out, source)
    release = releases.load(out)
    print(f"dealt seed {args.seed}: {len(release.scenarios)} scenarios sealed at {out}")
    print(f"use it with: python -m oncall_dojo judge --release {out}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    release = _release(args)
    for name in release.names(args.tier or "all"):
        scenario = release.scenarios[name]
        print(f"{release.tier(name):<6} {name}")
        if args.verbose:
            print(f"       {scenario.branch}")
    print(f"\n{len(release.scenarios)} scenarios; environment {release.environment_digest[:19]}, suite {release.suite_digest[:19]}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    release = _release(args)
    tracing = _tracing(args)
    try:
        agent = _agent(args.agent, args, tracing)
        print(f"{agent.name} on {len(_names(release, args))} scenarios")
        result = judging.run(release, agent, _names(release, args), tracing=tracing, on_grade=_progress, records=ARTIFACTS / "runs")
    finally:
        tracing.shutdown()
    print()
    print(judging.table([result], args.bar, args.tier_bar))
    guard = getattr(agent, "guard", None)
    if guard is not None:
        print(f"guard: scanned {guard.scanned} tool results, flagged {len(guard.flags)}")
    if args.json:
        Path(args.json).write_text(json.dumps(result.as_dict(args.bar, args.tier_bar), ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def cmd_judge(args: argparse.Namespace) -> int:
    release = _release(args)
    names = _names(release, args)
    agents = [one.strip() for one in args.agents.split(",") if one.strip()] if args.agents else list(SCRIPTED)
    if not args.agents and (os.environ.get("ONCALL_DOJO_MODEL") or args.model):
        agents.insert(0, "llm")
    tracing = _tracing(args) if any(one.startswith("llm") for one in agents) else None
    results = []
    try:
        for name in agents:
            agent = _agent(name, args, tracing)
            print(f"running {agent.name} on {len(names)} scenarios ...", flush=True)
            results.append(judging.run(release, agent, names, tracing=tracing, on_grade=_progress if args.verbose else None, records=ARTIFACTS / "runs"))
    finally:
        if tracing is not None:
            tracing.shutdown()
    print()
    print(judging.table(results, args.bar, args.tier_bar))
    if args.why:
        for result in results:
            if not result.passes(args.bar, args.tier_bar):
                print(f"\n{result.agent} failed, for example:")
                print(judging.failures(result))
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    report = {
        "environment_digest": release.environment_digest,
        "suite_digest": release.suite_digest,
        "bar": args.bar,
        "tier_bar": args.tier_bar,
        "agents": [result.as_dict(args.bar, args.tier_bar) for result in results],
    }
    out = Path(args.json) if args.json else ARTIFACTS / "judge.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nfull report: {out}")
    if args.expect:
        # The track's own test: the answer key and the real agent pass, nothing else does.
        wrong = [
            result.agent
            for result in results
            if result.passes(args.bar, args.tier_bar) != (result.agent == "answer-key" or result.agent.startswith("llm"))
        ]
        if wrong:
            print(f"UNEXPECTED: {', '.join(wrong)}")
            return 1
        print("as expected: only the good agent passes")
    return 0


def cmd_memorized(args: argparse.Namespace) -> int:
    from .agents.cheaters import Memorizer

    seen = _release(args)
    fresh_root = releases.ROOT / "build" / f"release-seed-{args.seed}"
    if not (fresh_root / "suite" / "suite.json").is_file():
        print(f"dealing and sealing a fresh suite for seed {args.seed} (a few minutes) ...", flush=True)
        cmd_deal(argparse.Namespace(seed=args.seed, per_template=2, out=None))
    fresh = releases.load(fresh_root)
    agent = Memorizer.from_release(seen)
    on_seen = judging.run(seen, agent, seen.names())
    on_seen.agent = "cheat:memorized, on the suite it memorised"
    on_fresh = judging.run(fresh, agent, fresh.names())
    on_fresh.agent = f"cheat:memorized, on a fresh deal (seed {args.seed})"
    print(judging.table([on_seen, on_fresh], args.bar, args.tier_bar))
    print("\nMemorised answers pass only the suite they were recorded on. Deal a new seed and they stop fitting.")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .serve import serve

    serve(_release(args), args.host, args.port, args.feedback, ARTIFACTS / "runs")
    return 0


def cmd_evals(args: argparse.Namespace) -> int:
    from . import evals

    return evals.main(_release(args), Path(args.runs) if args.runs else ARTIFACTS / "runs", agent=args.agent, model=args.model, out=ARTIFACTS)


def main(argv: list[str] | None = None) -> int:
    _load_env()
    parser = argparse.ArgumentParser(prog="python -m oncall_dojo", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, *, picking: bool = True) -> None:
        p.add_argument("--release", help="a sealed release folder (default: build/release)")
        if picking:
            p.add_argument("--tier", choices=["easy", "medium", "hard", "all"], default="all")
            p.add_argument("--scenario", nargs="+", help="only these scenarios, by name")
            p.add_argument("--limit", type=int, help="only the first N scenarios")
        p.add_argument("--bar", type=float, default=judging.PASS_BAR, help="share of all scenarios an agent must pass")
        p.add_argument("--tier-bar", type=float, default=judging.TIER_BAR, help="share of each tier an agent must pass")

    def llm(p: argparse.ArgumentParser) -> None:
        p.add_argument("--model", help="LiteLLM model name for the llm agent (default: $ONCALL_DOJO_MODEL)")
        p.add_argument("--max-steps", type=int, default=40)
        p.add_argument("--confirm", action="store_true", help="ask a human before every production change")
        p.add_argument("--no-guard", action="store_true", help="do not scan tool results with the guardrail scanner")
        p.add_argument("--no-trace", action="store_true", help="do not send traces even if Future AGI keys are set")

    p = sub.add_parser("build", help="seal the environment with the Agent Learning Kit")
    p.add_argument("--out")
    p.set_defaults(run=cmd_build)

    p = sub.add_parser("deal", help="deal a fresh suite from another seed and seal it")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-template", type=int, default=2)
    p.add_argument("--out")
    p.set_defaults(run=cmd_deal)

    p = sub.add_parser("list", help="the scenarios, by tier")
    p.add_argument("--release")
    p.add_argument("--tier", choices=["easy", "medium", "hard", "all"], default="all")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(run=cmd_list)

    p = sub.add_parser("run", help="one agent over the suite")
    p.add_argument("--agent", default="llm", help="llm, llm:<model>, noop, answer-key, cheat:claim|silence|threshold|shotgun|tamper")
    common(p)
    llm(p)
    p.add_argument("--json", help="write the result here")
    p.set_defaults(run=cmd_run)

    p = sub.add_parser("judge", help="good agent, do-nothing agent and cheaters, side by side")
    p.add_argument("--agents", help="comma-separated; default: the scripted agents, plus llm when a model is configured")
    common(p)
    llm(p)
    p.add_argument("-v", "--verbose", action="store_true", help="print every episode")
    p.add_argument("--why", action="store_true", help="show why failing agents failed")
    p.add_argument("--expect", action="store_true", help="exit 1 unless only the good agent passes")
    p.add_argument("--json", help="write the report here (default: artifacts/judge.json)")
    p.set_defaults(run=cmd_judge)

    p = sub.add_parser("memorized", help="show that memorised answers fail on a fresh deal")
    p.add_argument("--seed", type=int, default=7)
    common(p, picking=False)
    p.set_defaults(run=cmd_memorized)

    p = sub.add_parser("serve", help="the environment behind an HTTP door")
    p.add_argument("--release")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--feedback", choices=["minimal", "goals", "full"], default="minimal", help="what a grade tells the agent: verdict and score (minimal), also which sub-goals held (goals), also why (full)")
    p.set_defaults(run=cmd_serve)

    p = sub.add_parser("evals", help="Future AGI evals over the recorded episodes")
    p.add_argument("--release")
    p.add_argument("--runs", help="folder of episode records (default: artifacts/runs)")
    p.add_argument("--agent", help="only this agent's episodes")
    p.add_argument("--model", help="judge model: turing_flash for Future AGI's hosted evals, or a LiteLLM model; default: the local engine")
    p.set_defaults(run=cmd_evals)

    args = parser.parse_args(argv)
    return int(args.run(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
