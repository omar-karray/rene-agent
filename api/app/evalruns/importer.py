"""`make eval-import` (TC.32): the JSON runs kept before the table, loaded into it once, so the console's
history starts with what exists.

The three folders the step-eval runners keep their JSON in are read; each file is mapped to its kind by its
name (the runners' naming, old and new) and, for the stories and prioritization runs, by the `kind` its body
names; then read by its kind's reader (`kept.py`), the same one a live run records through. A file already
recorded (by a make run that named it as its export, or by an earlier import) is skipped: the import is
idempotent. A file it cannot map is listed with the reason, never guessed: the whole-chain runs (`e2e-*`, a
command, not a step eval), René's assistant and baseline runs (the bench's), notes in Markdown, a body of no
known shape.
"""

import json
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.db.models import EvalSource, EvalStatus
from app.evalruns.kept import Unreadable, read_kept
from app.evalruns.model import KeptRun
from app.evalruns.store import EvalRunStore

FOLDERS = ("evals/runs", "evals/stories/runs", "evals/prioritization/runs")
# What make names a run since TC.32: `<time>_<kind>[_<provider>].json`.
NAMED = re.compile(r"^\d{8}T\d{6}Z_(?P<kind>[a-z]+\.[a-z0-9]+)(?:_[a-z]+)?\.json$")
# Before TC.32, in `evals/runs/`: a file name's start and the kind it holds (match: the variant in the body).
PREFIXES: tuple[tuple[str, str], ...] = (
    ("cases-", "analysis.cases"),
    ("grounding-", "analysis.grounding"),
    ("analysis-themes-sweep-", "analysis.sweep"),
    ("analysis-themes-", "analysis.themes"),
)
NOT_STEP_EVALS = {
    "e2e-": "a whole-chain run (`make e2e`): a command, not a step eval",
    "assistant-": "René's assistant eval: the question bench's, not a step eval",
    "baseline-": "the free-agent baseline: the question bench's, not a step eval",
}
STEP_FOLDERS = {"evals/stories/runs": "stories", "evals/prioritization/runs": "prioritization"}


class Unmapped(ValueError):
    """A kept file that is not a step eval's run this import can read."""


@dataclass
class ImportPlan:
    rows: list[KeptRun] = field(default_factory=list)
    recorded: list[str] = field(default_factory=list)  # already in the table
    unmapped: list[tuple[str, str]] = field(default_factory=list)  # (file, why)


def kind_of_file(folder: str, name: str, body: Mapping[str, Any]) -> str:
    if (named := NAMED.match(name)) is not None:
        return named["kind"]
    if folder in STEP_FOLDERS:
        step = body.get("kind")
        if not isinstance(step, str):
            raise Unmapped("a step run with no `kind`")
        return f"{STEP_FOLDERS[folder]}.{step}"
    if "_read_feedback-v" in name:
        return "analysis.read"
    for prefix, kind in PREFIXES:
        if name.startswith(prefix):
            return kind
    if name.startswith("match-"):
        meta = body.get("meta")
        variant = meta.get("variant") if isinstance(meta, Mapping) else None
        return f"match.{variant}"
    raise Unmapped("no step-eval runner writes this name")


def kept_run(export: str, kind: str, body: Mapping[str, Any]) -> KeptRun:
    kept = read_kept(kind, body)
    if kept.date is None:
        raise Unmapped("its JSON gives no date")
    wall = kept.usage.get("wall_seconds")
    finished = kept.date + timedelta(seconds=float(wall)) if isinstance(wall, int | float) else kept.date
    return KeptRun(
        kind=kind,
        provider=kept.provider,
        model=kept.model,
        prompts=list(kept.prompts),
        params=kept.params,
        source=EvalSource.IMPORT,
        revision=kept.revision,
        export=export,
        status=EvalStatus.FAILED if kept.error else EvalStatus.DONE,
        started_at=kept.date,
        finished_at=finished,
        summary=kept.summary,
        results=kept.results,
        usage=kept.usage,
        error=kept.error,
    )


def plan(repo: Path, recorded: Collection[str]) -> ImportPlan:
    """Every kept file of the three folders, sorted by name: to load, already recorded, or unmapped."""
    out = ImportPlan()
    for folder in FOLDERS:
        base = repo / folder
        if not base.is_dir():
            continue
        for path in sorted(p for p in base.iterdir() if p.is_file()):
            export = f"{folder}/{path.name}"
            if export in recorded:
                out.recorded.append(export)
                continue
            why = next((w for prefix, w in NOT_STEP_EVALS.items() if path.name.startswith(prefix)), None)
            if why is None and path.suffix != ".json":
                why = "not a JSON run"
            if why is not None:
                out.unmapped.append((export, why))
                continue
            try:
                body = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(body, Mapping):
                    raise Unmapped("its JSON is not an object")
                out.rows.append(kept_run(export, kind_of_file(folder, path.name, body), body))
            except (Unmapped, Unreadable, ValueError) as e:
                out.unmapped.append((export, str(e)))
    return out


async def import_kept(repo: Path, store: EvalRunStore) -> tuple[ImportPlan, int]:
    """Loads what is not recorded yet; returns the plan and how many rows were written."""
    found = plan(repo, await store.exports())
    return found, await store.keep(found.rows)
