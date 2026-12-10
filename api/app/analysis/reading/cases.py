"""The reading eval's multi-need cases (`evals/analysis/cases.yaml`, ADR-057): loaded, then scored by code
against the checked readings. Pure: no model, no I/O beyond reading the YAML. Used by `evals/run.py --cases`
only; it sits in the app beside the reading it scores, as the e2e's scorers do (`app/e2e/checks.py`), so the
eval and its tests import it like any module.

A case passes when every expected need is found among the reading's needs (an `optional` one may be
missing: a how-to the reading may keep as a need or as a question, ADR-059), every `separate` pair is found
as two different needs, a reading with no need has the expected nature (when given), and the reading holds no
more needs than `max_needs`. An expected need's `resolution` and `cites` are the grounding's to meet
(`grounding/cases.py`). Matching is by words, after lowercasing and folding accents (the
cases.yaml header): a statement the model words its own way still matches when it names the thing.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from app.analysis.reading.check import Reading
from app.core.yaml_io import safe_load
from app.domain.vocabulary import RESOLUTIONS, Channel, NeedKind, Resolution
from app.retrieval.recall import Section, parse_section


@dataclass(frozen=True)
class ExpectedNeed:
    name: str
    match: tuple[str, ...]  # every entry must hit; an entry is `|`-separated alternatives
    kind: NeedKind | None = None  # None: either kind reads right
    forbidden: tuple[str, ...] = ()  # words the need must not hold (`not` in the YAML)
    optional: bool = False  # may be missing (a pure how-to read as a question instead)
    resolutions: tuple[Resolution, ...] = ()  # the grounding's verdicts that read right (`a|b`); () unscored
    cites: tuple[Section, ...] = ()  # the wiki sections a right verdict may cite; () unchecked


@dataclass(frozen=True)
class Case:
    id: str
    source: str
    channel: Channel
    text: str
    needs: tuple[ExpectedNeed, ...]
    separate: tuple[tuple[str, str], ...] = ()
    max_needs: int | None = None
    nature: str | None = None
    parent_title: str | None = None


@dataclass(frozen=True)
class CaseScore:
    id: str
    passed: bool
    found: dict[str, list[int]]  # expected need → positions of the reading's needs that match it
    separated: dict[str, bool]  # "a/b" → found as two different needs
    needs_read: int
    problems: tuple[str, ...]


def fold(text: str) -> str:
    """Lowercase, accents and typographic apostrophes folded: « Pièce » and « piece » read the same."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def load_cases(path: Path) -> list[Case]:
    body = safe_load(path.read_text(encoding="utf-8"))
    cases = [_case(raw) for raw in body["cases"]]
    if len({c.id for c in cases}) != len(cases):
        raise ValueError("two cases share an id")
    return cases


def parse_resolutions(text: str) -> tuple[Resolution, ...]:
    """`known_limit` or `defect|exists`: the verdicts a correct grounding may give."""
    found = tuple(r.strip() for r in text.split("|"))
    if unknown := [r for r in found if r not in RESOLUTIONS]:
        raise ValueError(f"unknown resolution(s) {unknown}: one of {RESOLUTIONS}")
    return cast(tuple[Resolution, ...], found)


def _need(n: Mapping[str, Any]) -> ExpectedNeed:
    return ExpectedNeed(
        n["name"],
        tuple(n["match"]),
        n.get("kind"),
        tuple(n.get("not", ())),
        bool(n.get("optional", False)),
        parse_resolutions(n["resolution"]) if "resolution" in n else (),
        tuple(parse_section(c) for c in n.get("cites", ())),
    )


def _case(raw: Mapping[str, Any]) -> Case:
    needs = tuple(_need(n) for n in raw["needs"])
    names = {n.name for n in needs}
    separate = tuple((a, b) for a, b in raw.get("separate", ()))
    if unknown := {x for pair in separate for x in pair} - names:
        raise ValueError(f"case {raw['id']}: `separate` names no expected need: {sorted(unknown)}")
    if optional := {x for pair in separate for x in pair} & {n.name for n in needs if n.optional}:
        raise ValueError(f"case {raw['id']}: `separate` names an optional need: {sorted(optional)}")
    return Case(
        id=raw["id"],
        source=raw["source"],
        channel=raw["channel"],
        text=raw["text"].strip(),
        needs=needs,
        separate=separate,
        max_needs=raw.get("max_needs"),
        nature=raw.get("nature"),
        parent_title=raw.get("parent_title"),
    )


def matches(expected: ExpectedNeed, kind: NeedKind, statement: str, quotes: Sequence[str]) -> bool:
    if expected.kind is not None and expected.kind != kind:
        return False
    text = fold(" ".join([statement, *quotes]))
    hits = all(any(fold(word) in text for word in entry.split("|")) for entry in expected.match)
    return hits and not any(fold(word) in text for word in expected.forbidden)


def score_case(case: Case, reading: Reading | None) -> CaseScore:
    """One case against its checked reading; None: the reading failed (invalid twice), the case fails."""
    if reading is None:
        return CaseScore(case.id, False, {}, {}, 0, ("no valid reading",))
    found = {
        e.name: [i for i, n in enumerate(reading.needs) if matches(e, n.kind, n.statement, n.quotes)]
        for e in case.needs
    }
    separated = {f"{a}/{b}": any(i != j for i in found[a] for j in found[b]) for a, b in case.separate}
    optional = {e.name for e in case.needs if e.optional}
    problems = [f"need « {name} » not found" for name, at in found.items() if not at and name not in optional]
    problems += [f"« {pair} » read as one need" for pair, ok in separated.items() if not ok]
    if not case.needs and reading.needs:
        problems.append(f"{len(reading.needs)} need(s) read where none is expected")
    if case.nature is not None and not reading.needs and reading.nature != case.nature:
        problems.append(f"nature {reading.nature}, expected {case.nature}")
    if case.max_needs is not None and len(reading.needs) > case.max_needs:
        problems.append(f"{len(reading.needs)} needs, at most {case.max_needs} expected")
    return CaseScore(case.id, not problems, found, separated, len(reading.needs), tuple(problems))


def summary(scores: Sequence[CaseScore], cases: Sequence[Case]) -> dict[str, Any]:
    """The figures the report shows, counted by code."""
    by_id = {c.id: c for c in cases}
    expected = sum(not e.optional for s in scores for e in by_id[s.id].needs)
    found = sum(bool(s.found.get(e.name)) for s in scores for e in by_id[s.id].needs if not e.optional)
    pairs = [ok for s in scores for ok in s.separated.values()]
    empty = [s for s in scores if not [e for e in by_id[s.id].needs if not e.optional]]
    return {
        "cases": len(scores),
        "passed": sum(s.passed for s in scores),
        "needs_found": [found, expected],
        "pairs_separated": [sum(pairs), len(pairs)],
        "no_need_cases_clean": [sum(s.passed for s in empty), len(empty)],
    }
