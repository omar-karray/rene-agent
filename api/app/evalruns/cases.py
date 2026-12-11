"""Each step eval's cases, read-only, as the console's card lists them (TC.32): the case's id and its why.

The case files are data (YAML, JSON) in `evals/` and `seed/`, read here as files; their runners load and check
them before any call, so a case that would not load is the runner's error to report, not this list's. A file
whose cases carry no `why` is described by what it plants (the sources of a multi-need case, a gold pair's
expected verdict, an INVEST variant's broken letter). Kinds measured on the live data have no case file.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from app.core.yaml_io import safe_load
from app.evalruns.kinds import Kind


class CaseNote(BaseModel):
    id: str
    why: str
    sample: bool = False  # a first guess at the answer, not a measured one (the file says so)


class CaseList(BaseModel):
    kind: str
    file: str | None  # relative to the repository; None: measured on the live data
    cases: list[CaseNote]


Raw = Mapping[str, Any]


def _folded(text: object) -> str:
    return " ".join(str(text or "").split())


def _notes(items: object, why: Callable[[Raw], str]) -> list[CaseNote]:
    if not isinstance(items, list):
        return []
    return [
        CaseNote(id=str(c.get("id")), why=why(c), sample=bool(c.get("sample", False)))
        for c in items
        if isinstance(c, Mapping)
    ]


def _with_why(section: str) -> Callable[[Raw], list[CaseNote]]:
    return lambda raw: _notes(raw.get(section), lambda c: _folded(c.get("why")))


def _gold(raw: Raw) -> list[CaseNote]:
    return [
        CaseNote(id=str(x.get("id")), why=f"theme {x.get('theme')} · gold kind {x.get('kind')}")
        for x in raw.get("labels") or ()
        if isinstance(x, Mapping)
    ]


def _multi_need(case: Raw) -> str:
    needs = case.get("needs") or ()
    said = f"{len(needs)} need{'s' if len(needs) != 1 else ''} expected" if needs else "no need expected"
    return f"{_folded(case.get('source'))}: {said}"


def _pair(pair: Raw) -> str:
    expected = "undocumented (measures the floor)" if not pair.get("expect") else f"{pair.get('resolution')}"
    return f"{_folded(pair.get('statement'))} → {expected}"


def _invest(raw: Raw) -> list[CaseNote]:
    references = [
        CaseNote(id=str(r), why="a reference story of the canon: delivered and estimated, no ko expected")
        for r in raw.get("references") or ()
    ]
    return references + _notes(
        raw.get("variants"),
        lambda v: f"{v.get('base')} broken by hand on {', '.join(map(str, v.get('expect_ko') or ()))}",
    )


def _estimates(raw: Raw) -> list[CaseNote]:
    return [
        CaseNote(id=str(r), why="estimated from the other four reference stories, its own points hidden")
        for r in raw.get("references") or ()
    ]


READERS: Mapping[str, Callable[[Raw], list[CaseNote]]] = {
    "analysis.read": _gold,
    "analysis.cases": lambda raw: _notes(raw.get("cases"), _multi_need),
    "analysis.grounding": lambda raw: _notes(raw.get("pairs"), _pair),
    "prioritization.assess": _with_why("assess"),
    "prioritization.moscow": _with_why("moscow"),
    "prioritization.explain": _with_why("explain"),
    "stories.draft": _with_why("cases"),
    "stories.critic": _invest,
    "stories.estimate": _estimates,
    "assistant.intent": _with_why("cases"),
    "assistant.phrasing": _with_why("cases"),
}


def _load(path: Path) -> Raw:
    text = path.read_text(encoding="utf-8")
    body = json.loads(text) if path.suffix == ".json" else safe_load(text)
    return body if isinstance(body, Mapping) else {}


def case_list(kind: Kind, repo: Path) -> CaseList:
    """The kind's cases from its file; none for a kind measured on the live data."""
    if kind.cases_file is None:
        return CaseList(kind=kind.id, file=None, cases=[])
    read = READERS.get(kind.id)
    cases = read(_load(repo / kind.cases_file)) if read is not None else []
    return CaseList(kind=kind.id, file=kind.cases_file, cases=cases)


def counts(kinds: Sequence[Kind], repo: Path) -> dict[str, int | None]:
    """How many cases each kind's file holds (None: live data, or a file that cannot be read now)."""
    out: dict[str, int | None] = {}
    for kind in kinds:
        try:
            out[kind.id] = len(case_list(kind, repo).cases) if kind.cases_file else None
        except (OSError, ValueError, yaml.YAMLError):
            out[kind.id] = None
    return out
