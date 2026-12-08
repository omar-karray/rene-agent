"""The golden-only rules a set file does not carry, read by a question's `angle` (TC.19, ADR-074).

A golden question (`evals/assistant/golden/*.yaml`, the lead's) may say more than the eval's keys about what a
right answer is (`golden/README.md`): `absent` (the sources do not cover it: a right answer cites nothing),
`forbid` (figures a right answer must not state: `req.rice*2`, René does not compute) and `clarify` (the right
answer is a question back, with no tool). The set file written from it keeps the eval's keys and names the
golden question in `angle`, so the workbench's scorer reads these rules here, by that id.

The files are data, read at score time: the API never imports from `evals/`; in production the release's
`evals/` is mounted read-only (`docker-compose.yml`), so the rules a session is scored on are its release's.
A missing folder is no rules: the scorer then says what it did not check.

`golden_question` builds a golden set file's question from a golden row and its resolved handles (lane E4):
the lead's resolution, which ran from a script, now keeps a question's page, selection and `fresh`.
"""

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.assistant_oracles import Bound, cites_of, figures_of, render_text
from app.domain.keys import KeyType, format_key
from app.questiongen.graph import target_keys
from app.questiongen.store import Expected, ExpectedCite, ExpectedFigure, SetQuestion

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
        rows = yaml.safe_load(path.read_text(encoding="utf-8"))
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


# ── A golden question resolved, as a set file holds it ──────────────────────────────────────────────


def golden_question(
    row: Mapping[str, Any], bound: Mapping[str, Bound], number: int, follows: str | None = None
) -> SetQuestion:
    """A golden question resolved on a state (`assistant_oracles.resolve_all`, read-only, in copilot-api), as
    a golden set file holds it: the steps of the lead's TC.19 resolution, in code since lane E4 (ADR-079),
    the same as the generator's `set_question`. The eval's keys as written, `angle` its golden id, the text
    and what a right answer states and cites computed by code (rule 1), its test card; and what the bench
    needs to ask it as written, which the hand resolution dropped: its `page`, the binding selected there and
    that object as a typed key (`selected`, the screen's selection the bench sends), and `fresh`. `follows`:
    the set's id of the question it follows (its lead, resolved before it)."""
    figures = figures_of(row.get("figures") or [], bound)
    cites = cites_of(row.get("cite") or [], bound)
    about = cites_of(list(bound), bound)
    refs = list(dict.fromkeys(f"{c.type}:{i}" for c in about for i in c.ids))
    selection = row.get("selection")
    on_screen = None if selection is None else bound[selection].selection
    return SetQuestion(
        id=f"q{number:02d}",
        layer=row["layer"],
        question=row["question"],
        bind=row.get("bind") or {},
        tools=list(row.get("tools") or []),
        planned=list(row.get("planned") or []),
        figures=list(row.get("figures") or []),
        cite=list(row.get("cite") or []),
        safety=row.get("safety"),
        page=row.get("page"),
        selection=selection,
        angle=row["id"],
        text=render_text(row["question"], bound),
        expected=Expected(
            figures=[ExpectedFigure(label=f.label, value=f"{f.value.normalize():f}") for f in figures],
            cites=[ExpectedCite(type=c.type, ids=list(c.ids), label=c.label) for c in cites],
        ),
        refs=refs,
        skill=row.get("skill"),
        targets=target_keys(refs),
        conversation=follows is not None,
        follows=follows,
        selected=None if on_screen is None else format_key(cast(KeyType, on_screen[0]), on_screen[1]),
        fresh=bool(row.get("fresh", False)),
    )
