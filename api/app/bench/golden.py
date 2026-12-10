"""The golden-only rules a set file does not carry, read by a question's `angle` (TC.19, ADR-074).

A golden question (`evals/assistant/golden/*.yaml`, the lead's) may say more than the eval's keys about what a
right answer is (`golden/README.md`): `absent` (the sources do not cover it: a right answer cites nothing),
`forbid` (figures a right answer must not state: `req.rice*2`, René does not compute) and `clarify` (the right
answer is a question back, with no tool). The set file written from it keeps the eval's keys and names the
golden question in `angle`, so the workbench's scorer reads these rules here, by that id.

The files are data, read at score time: the API never imports from `evals/`; in production the release's
`evals/` is mounted read-only (`docker-compose.yml`), so the rules a session is scored on are its release's.
A missing folder is no rules: the scorer then says what it did not check.

A golden set file's questions are written by `app.bench.resolve` (TC.32), which replaced the one-off
script's `golden_question`; `clarify` rides on the resolved question too (`SetQuestion.clarify`).
"""

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.yaml_io import safe_load
from app.questiongen.store import SetQuestion

GOLDEN = Path("evals") / "assistant" / "golden"  # under the repository root

# `name.field`, `name.field*k` or `name.field/k`: a forbidden figure, computed by code from the expected one
_FORBID = re.compile(r"^\s*(\w+\.\w+)\s*(?:([*/])\s*(\d+(?:\.\d+)?))?\s*$")


class GoldenRule(BaseModel):
    """A golden question's own rules (the other keys are the eval's, already in the set file)."""

    model_config = ConfigDict(extra="ignore")

    id: str
    absent: bool = False
    forbid: list[str] = Field(default_factory=list)
    clarify: bool = False


def parse_rules(rows: Iterable[Any]) -> dict[str, GoldenRule]:
    """The rules of a golden file's questions, by id; a row that is not a question is skipped."""
    return {
        str(row["id"]): GoldenRule.model_validate(row)
        for row in rows
        if isinstance(row, Mapping) and isinstance(row.get("id"), str)
    }


def read_rules(directory: Path) -> dict[str, GoldenRule]:
    """Every golden question's rules, by id (`{}` when the folder is not there)."""
    if not directory.is_dir():
        return {}
    rules: dict[str, GoldenRule] = {}
    for path in sorted(directory.glob("*.yaml")):
        rows = safe_load(path.read_text(encoding="utf-8"))
        rules.update(parse_rules(rows if isinstance(rows, list) else []))
    return rules


def _figure_values(q: SetQuestion) -> dict[str, Decimal]:
    """`name.field` → the value code expects, when the set's figures map one to one onto its expected ones
    (a `name.*` handle expands to several: then no name can be told apart, and nothing maps)."""
    if any(f.endswith(".*") for f in q.figures) or len(q.figures) != len(q.expected.figures):
        return {}
    return {name: Decimal(f.value) for name, f in zip(q.figures, q.expected.figures, strict=True)}


def forbidden_values(q: SetQuestion, rule: GoldenRule) -> tuple[list[Decimal], list[str]]:
    """(the values the answer must not state, the forbid expressions code could not resolve). Code computes
    the forbidden value from the expected one (rule 1): `req.rice*2` with RICE 7.2 is 14.4."""
    values, unresolved = [], []
    known = _figure_values(q)
    for expression in rule.forbid:
        match = _FORBID.match(expression)
        if match is None or match.group(1) not in known:
            unresolved.append(expression)
            continue
        value = known[match.group(1)]
        try:
            if match.group(2) == "*":
                value *= Decimal(match.group(3))
            elif match.group(2) == "/":
                value /= Decimal(match.group(3))
        except (InvalidOperation, ZeroDivisionError):
            unresolved.append(expression)
            continue
        values.append(value.normalize())
    return values, unresolved
