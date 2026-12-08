"""The step-eval record's shapes (TC.32, ADR-095), and what is read from a run: its headline numbers, its
cases, and two runs side by side.

Everything here is a read of what the runner computed: a headline is a number of the runner's summary found
by its path (`kinds.Headline`), a case's outcome counts the rounds its kind's `case_ok` reads as passed, a
delta is after minus before. No rate is recomputed from the cases (hard rule 1: the runner's code is the one
that scores).
"""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.llm import ModelProvider
from app.db.models import EvalSource, EvalStatus
from app.evalruns.kinds import Better, Headline, Kind, Unit

INTERRUPTED = "interrupted: the process that ran it went away before the run finished"
STOPPED = "stopped from the console"
RECORD_CHARS = 2000  # an error kept on the row: the end of a runner's output, never all of it


class NewRun(BaseModel):
    """A row opened `running`: by the API before it launches the runner, or by the runner under make."""

    kind: str
    provider: ModelProvider | None = None
    model: str | None = None
    prompts: list[str] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)
    source: EvalSource
    revision: str | None = None
    export: str | None = None


class Started(BaseModel):
    """What the runner knows once it starts, written onto a row the console opened (`attach`)."""

    model: str | None
    prompts: list[str]
    revision: str | None = None
    export: str | None = None


class RunEnd(BaseModel):
    """How a run ended, and what it measured (the runner's numbers, through `kept.py`)."""

    status: EvalStatus
    summary: dict[str, Any] = Field(default_factory=dict)
    results: list[dict[str, Any]] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    model: str | None = None  # set when the run knows it better than its opening did
    prompts: list[str] | None = None

    @classmethod
    def failed(cls, error: str, status: EvalStatus = EvalStatus.FAILED) -> "RunEnd":
        return cls(status=status, error=error[-RECORD_CHARS:])


class RunRow(BaseModel):
    """The row as stored."""

    id: int
    kind: str
    provider: ModelProvider | None
    model: str | None
    prompts: list[str]
    params: dict[str, Any]
    source: EvalSource
    status: EvalStatus
    started_at: datetime
    finished_at: datetime | None
    revision: str | None
    summary: dict[str, Any]
    results: list[dict[str, Any]]
    usage: dict[str, Any]
    error: str | None
    export: str | None


class KeptRun(NewRun):
    """A finished run loaded whole (`make eval-import`)."""

    status: EvalStatus
    started_at: datetime
    finished_at: datetime | None
    summary: dict[str, Any]
    results: list[dict[str, Any]]
    usage: dict[str, Any]
    error: str | None = None


# ── Read from a run ─────────────────────────────────────────────────────────────────────────────────


class HeadlineValue(BaseModel):
    key: str
    label: str
    unit: Unit
    better: Better | None
    value: float | None  # a ratio's found / total
    pair: list[int] | None = None  # a ratio as written: [found, total]


class CaseOutcome(BaseModel):
    """One case over the run's rounds: how many its kind reads as passed, of those scored."""

    id: str
    ok: int
    of: int  # rounds scored (a failed call or an unscored case counts in none)
    rounds: int


class RunSummary(BaseModel):
    """A run in the history: what it ran on, what it cost, its headline numbers."""

    id: int
    kind: str
    provider: ModelProvider | None
    model: str | None
    prompts: list[str]
    params: dict[str, Any]
    source: EvalSource
    status: EvalStatus
    started_at: datetime
    finished_at: datetime | None
    seconds: float | None  # wall time, by the database clock
    revision: str | None
    usage: dict[str, Any]
    error: str | None
    export: str | None
    headlines: list[HeadlineValue]
    cases: int  # distinct cases in its results


class RunDetail(RunSummary):
    summary: dict[str, Any]
    results: list[dict[str, Any]]
    outcomes: list[CaseOutcome]


Change = Literal["gained", "lost", "same", "new", "gone", "unscored"]


class HeadlineDelta(BaseModel):
    key: str
    label: str
    unit: Unit
    better: Better | None
    before: float | None
    after: float | None
    delta: float | None
    reading: Literal["better", "worse", "same"] | None  # None: no direction, or a side missing


class CaseChange(BaseModel):
    id: str
    before: CaseOutcome | None
    after: CaseOutcome | None
    change: Change


class Comparison(BaseModel):
    """Two runs of one kind side by side (rule 6: a prompt change's delta is read here)."""

    kind: str
    before: RunSummary
    after: RunSummary
    prompts_changed: bool
    model_changed: bool
    headlines: list[HeadlineDelta]
    cases: list[CaseChange]


def value_at(summary: Mapping[str, Any], path: str) -> object:
    """The value at a dotted path: a key of a mapping, an index of a list; None when absent."""
    here: object = summary
    for part in path.split("."):
        if isinstance(here, Mapping):
            here = here.get(part)
        elif isinstance(here, list) and part.isdigit() and int(part) < len(here):
            here = here[int(part)]
        else:
            return None
    return here


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def headline_value(headline: Headline, summary: Mapping[str, Any]) -> HeadlineValue:
    raw = value_at(summary, headline.key)
    pair: list[int] | None = None
    if headline.unit == "ratio":
        if isinstance(raw, list) and len(raw) == 2 and all(isinstance(x, int) for x in raw):
            pair = [int(raw[0]), int(raw[1])]
        value = round(pair[0] / pair[1], 4) if pair and pair[1] else None
    else:
        value = _number(raw)
    return HeadlineValue(
        key=headline.key,
        label=headline.label,
        unit=headline.unit,
        better=headline.better,
        value=value,
        pair=pair,
    )


def headlines(kind: Kind, summary: Mapping[str, Any]) -> list[HeadlineValue]:
    return [headline_value(h, summary) for h in kind.headlines]


def case_outcomes(kind: Kind, results: Iterable[Mapping[str, Any]]) -> list[CaseOutcome]:
    """Each case once, in the order it first appears, over its rounds."""
    found: dict[str, list[bool | None]] = {}
    for row in results:
        found.setdefault(kind.case_id(row), []).append(kind.case_ok(row))
    return [
        CaseOutcome(
            id=case,
            ok=sum(1 for v in verdicts if v),
            of=sum(1 for v in verdicts if v is not None),
            rounds=len(verdicts),
        )
        for case, verdicts in found.items()
    ]


def _seconds(row: RunRow) -> float | None:
    return None if row.finished_at is None else round((row.finished_at - row.started_at).total_seconds(), 1)


def run_summary(kind: Kind, row: RunRow) -> RunSummary:
    return RunSummary(
        **row.model_dump(exclude={"summary", "results"}),
        seconds=_seconds(row),
        headlines=headlines(kind, row.summary),
        cases=len({kind.case_id(r) for r in row.results}),
    )


def run_detail(kind: Kind, row: RunRow) -> RunDetail:
    return RunDetail(
        **run_summary(kind, row).model_dump(),
        summary=row.summary,
        results=row.results,
        outcomes=case_outcomes(kind, row.results),
    )


def _reading(better: Better | None, delta: float | None) -> Literal["better", "worse", "same"] | None:
    if better is None or delta is None:
        return None
    if abs(delta) < 1e-9:
        return "same"
    return "better" if (delta > 0) == (better == "higher") else "worse"


def _rate(outcome: CaseOutcome) -> float | None:
    return outcome.ok / outcome.of if outcome.of else None


def case_change(before: CaseOutcome | None, after: CaseOutcome | None) -> Change:
    if before is None:
        return "new"
    if after is None:
        return "gone"
    was, now = _rate(before), _rate(after)
    if was is None or now is None:
        return "unscored"
    return "same" if abs(now - was) < 1e-9 else ("gained" if now > was else "lost")


def compare(kind: Kind, before: RunRow, after: RunRow) -> Comparison:
    """`after` read against `before`: each headline's delta, each case's change (cases of both, in `after`'s
    order then those only `before` had)."""
    old, new = headlines(kind, before.summary), headlines(kind, after.summary)
    deltas = []
    for b, a in zip(old, new, strict=True):
        delta = None if a.value is None or b.value is None else round(a.value - b.value, 4)
        deltas.append(
            HeadlineDelta(
                key=a.key,
                label=a.label,
                unit=a.unit,
                better=a.better,
                before=b.value,
                after=a.value,
                delta=delta,
                reading=_reading(a.better, delta),
            )
        )
    was = {c.id: c for c in case_outcomes(kind, before.results)}
    now = {c.id: c for c in case_outcomes(kind, after.results)}
    order: Sequence[str] = [*now, *(c for c in was if c not in now)]
    return Comparison(
        kind=kind.id,
        before=run_summary(kind, before),
        after=run_summary(kind, after),
        prompts_changed=before.prompts != after.prompts,
        model_changed=(before.provider, before.model) != (after.provider, after.model),
        headlines=deltas,
        cases=[
            CaseChange(id=c, before=was.get(c), after=now.get(c), change=case_change(was.get(c), now.get(c)))
            for c in order
        ],
    )
