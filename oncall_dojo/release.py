"""The sealed release: where it is, how to build it, and what it holds."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

# The kit isolates tool handlers with Linux user namespaces by default. Where those are not
# available (macOS, most containers) it asks for process isolation instead; that is still a
# separate interpreter per world, started with `-I`.
os.environ.setdefault("ALK_HANDLER_ISOLATION", "process")

from fi.alk.harness.catalogue import Catalogue  # noqa: E402
from fi.alk.harness.folder import read_all  # noqa: E402
from fi.alk.harness.scenario import Scenario  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "oncall_first_response"
DEFAULT_RELEASE = ROOT / "build" / "release"
TIERS = ("easy", "medium", "hard")


class ReleaseMissing(RuntimeError):
    pass


@dataclass
class Release:
    """One sealed environment and its suite, as the kit wrote them."""

    root: Path
    scenarios: dict[str, Scenario]
    catalogue: Catalogue
    tools: list[dict]
    environment_digest: str
    suite_digest: str
    proofs: dict

    @property
    def world_root(self) -> Path:
        return self.root / "environment" / "world"

    def tier(self, name: str) -> str:
        return str((self.scenarios[name].fixture or {}).get("difficulty") or "")

    def names(self, tier: str | None = None) -> list[str]:
        order = {one: index for index, one in enumerate(TIERS)}
        names = [name for name in self.scenarios if tier in (None, "all", self.tier(name))]
        return sorted(names, key=lambda name: (order.get(self.tier(name), 9), name))

    def agent_instructions(self) -> str:
        return (SOURCE / "sample_agent.md").read_text(encoding="utf-8")


def build(out: Path = DEFAULT_RELEASE, source: Path = SOURCE) -> Path:
    """Seal the environment source with the kit. The kit proves every scenario while it does."""
    from fi.alk.environments.designed import main

    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    code = main(Path(source), ["--out", str(out)])
    if code != 0:
        raise RuntimeError("the kit refused to seal the environment; its reason is printed above")
    return out


def load(root: Path | str | None = None) -> Release:
    root = Path(root or os.environ.get("ONCALL_DOJO_RELEASE") or DEFAULT_RELEASE)
    if not (root / "suite" / "suite.json").is_file():
        raise ReleaseMissing(
            f"no sealed release at {root}. Build it first: python -m oncall_dojo build"
        )
    suite = root / "suite"
    scenarios = {one.name: one for one in read_all(suite)}
    catalogue = Catalogue.model_validate(json.loads((suite / "sub_goals.json").read_text(encoding="utf-8")))
    return Release(
        root=root,
        scenarios=scenarios,
        catalogue=catalogue,
        tools=json.loads((root / "environment" / "tools.json").read_text(encoding="utf-8")),
        environment_digest=json.loads((root / "environment" / "release.json").read_text(encoding="utf-8"))["digest"],
        suite_digest=json.loads((suite / "suite.json").read_text(encoding="utf-8"))["digest"],
        proofs=json.loads((suite / "proofs.json").read_text(encoding="utf-8")).get("scenarios", {}),
    )
