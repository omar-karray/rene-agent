"""« Results »: one bench pass across sets, model against model (ADR-096, ADR-120). Pure: no I/O.

The bench scores one session at a time (`score.py`); a pass over the default sources (René: the golden areas,
ten sets) is ten sessions. `results` reads them together and answers « over the pass, how does each model
do, where, why, how fast, at what cost? », every number computed by code (rule 1) from the sessions' scores,
so a reviewer can trace each one back to the answers:

- **grouped by the model that answered**: each answer's recorded `(provider, model)`; a session is one model,
  so a model's answers are its sessions' (`coverage` says the selected sets it has no session on);
- **per model**: the tally (pass, partial, fail, not answered by kind, running, unchecked), answered x of y,
  two plain rates over the answers code judged (pass, pass or partial), and the PO's grades over the answered
  turns (mean, count per grade, share at 4 or more). No composite score: code's verdict and the PO's grade
  stay side by side;
- **per area** (each session's set) and **per layer**, by model: the same tally, rates and grades;
- **why it missed**: per model, the failed checks of its fail and partial answers by check name, each with the
  (session, question) pairs behind it;
- **speed and cost**: latency percentiles from the raw seconds of every judged answer of a model together
  (never an average of per-session percentiles), tokens, timeouts;
- **the target's own figures** (`target`): per model and per area, what the target's `summarise` computes
  over those answers (René: the eval's gates, code's gates, tool use), drawn by its renderer;
- **completeness**: per session, for the model that answered it, the questions of the set, those asked,
  answered, not answered (by kind), running and never asked; `complete` only when every session's model
  answered every question and every model has a session on every selected set;
- **not answered** (`unanswered`): per model, the turns that never got their chance grouped by cause, read by
  code from the detail (« out of credits (402) », « timed out »), each with what to ask again;
- **trend** (`trend`): per model, its pass rate at each version of the default sources, from the latest
  session per source set of that version where that model answered every question; a version missing an area
  for that model is marked partial, the areas named.

Not answered (ADR-096) is out of every rate and denominator and counted apart, so a provider out of credits
never reads as the model failing questions.
"""

import math
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.bench.grade import GradeStats, grade_stats
from app.bench.model import AnswerView, SessionView
from app.bench.score import AnswerScore, NotAnswered, SessionScore, Tally
from app.bench.target import Checked

TITLE_SEP = " · "  # « Golden · wiki et docs »: a set's title, its area after the separator
Pair = tuple[AnswerScore, AnswerView]
Summarise = Callable[[Sequence[Checked]], dict[str, Any] | None]
_STATUS = re.compile(r"\b([45]\d\d)\b")
_EXCEPTION = re.compile(r"\b([A-Z]\w*(?:Error|Exception|Timeout))\b")
# What an HTTP status says of the provider, in a PO's words.
STATUS_CAUSES = {
    400: "request refused",
    401: "key refused",
    402: "out of credits",
    403: "key refused",
    404: "model not found",
    408: "timed out",
    413: "request too large",
    429: "rate limited",
}
KIND_CAUSES: dict[NotAnswered, str] = {
    "timeout": "timed out",
    "stopped": "stopped by you",
    "interrupted": "the bench lost the turn",
}


@dataclass(frozen=True)
class SessionInput:
    """One session as `results` reads it: what it ran on, its set's questions, its answers and their score."""

    session: SessionView
    set_id: str
    title: str | None  # the set's title (« Golden · wiki et docs »), None when it has none
    source: str | None  # the source the set is a version of (`golden:knowledge`), None for any other
    version: int | None  # that version
    questions: Sequence[str]  # the set's question ids, in order
    answers: Sequence[AnswerView]  # every attempt; the score names the ones it read
    score: SessionScore
    angles: Mapping[str, str] = field(default_factory=dict)  # each question's source id: how versions meet
    checked: Sequence[Checked] = ()  # the score's answers as the target's `summarise` reads them


def area_of(title: str | None, set_id: str) -> str:
    """A set's short area name: its title after « Golden · » (any « <family> · »), else the title, else its
    id."""
    if not title:
        return set_id
    return title.split(TITLE_SEP, 1)[1] if TITLE_SEP in title else title


def model_key(answer: AnswerView) -> str:
    """The model that answered, as the run recorded it: one key per (provider, model)."""
    return f"{answer.provider}:{answer.model}"


def pairs_of(item: SessionInput) -> list[tuple[str, Pair]]:
    """The session's scored answers with their rows, each under the model that answered it."""
    rows = {a.id: a for a in item.answers}
    return [
        (model_key(rows[s.answer_id]), (s, rows[s.answer_id]))
        for s in item.score.answers
        if s.answer_id in rows
    ]


# ── The response ────────────────────────────────────────────────────────────────────────────────────


class ModelRef(BaseModel):
    key: str  # `provider:model`
    provider: str
    model: str  # as the run recorded it (« google/gemma-4-26b-a4b-qat »)
    name: str  # without the publisher's prefix (« gemma-4-26b-a4b-qat »)
    variants: list[str]  # what its answers ran with beyond the model (René: « v2.3 »), each once


class SessionRef(BaseModel):
    session_id: int
    set_id: str
    name: str
    description: str | None
    model: str
    area: str
    source: str | None
    version: int | None
    created_at: datetime


class Selection(BaseModel):
    """Which sessions the results read, and why: « golden v3 · latest session of each area »."""

    mode: Literal["default", "given"]
    line: str
    sessions: list[SessionRef]
    missing: list[str] = Field(default_factory=list)  # areas of the default with no session to read


class Rates(BaseModel):
    """Counts, two plain rates over what they say, and the PO's grades."""

    tally: Tally
    asked: int  # answers read: each question's latest attempt
    answered: int  # the model had its turn: judged by code, or left to the PO
    judged: int  # pass + partial + fail: the rates' denominator
    pass_rate: float | None  # pass / judged; None when nothing was judged
    pass_or_partial_rate: float | None
    grades: GradeStats


class ModelResult(Rates):
    model: str  # its key
    timeouts: int  # not answered: the model did not answer in time


class AreaRow(BaseModel):
    session_id: int  # the session to open
    set_id: str
    area: str
    version: int | None
    models: dict[str, Rates]  # by model key; a model absent from the session is absent here
    target: dict[str, dict[str, Any] | None] = Field(default_factory=dict)  # by model key, as `models`


class LayerRow(BaseModel):
    layer: str
    models: dict[str, Rates]


class Missed(BaseModel):
    session_id: int
    question_id: str
    answer_id: int
    area: str
    verdict: Literal["fail", "partial"]


class CheckMisses(BaseModel):
    check: str  # the check's name (`tool`, `figures`, `cites`, `answer`…)
    count: int  # fail and partial answers where it failed
    questions: list[Missed]


class Speed(BaseModel):
    """Latency and tokens over a model's judged answers of the whole selection, the raw values together."""

    answers: int  # judged answers the figures are over
    p50: float | None
    p95: float | None
    mean: float | None
    total: float
    timeouts: int
    input_tokens: int | None  # None: an answer did not report its tokens (a partial sum would understate)
    output_tokens: int | None
    input_per_answer: float | None
    output_per_answer: float | None


class Coverage(BaseModel):
    """One model in one session: what was asked and what came back."""

    questions: int  # the set's
    asked: int  # answers read
    answered: int
    not_answered: dict[NotAnswered, int]
    running: int
    unasked: int  # the set's questions it has no answer to
    complete: bool  # every question answered, nothing running or not answered


class SessionCoverage(BaseModel):
    session_id: int
    area: str
    models: dict[str, Coverage]  # the models that answered in it (its own; asked 0 when none did yet)


class ModelCoverage(BaseModel):
    sessions: list[int]  # the selected sessions it answered in
    missing: list[int]  # the selected sessions on a set it has no session on


class AskAgain(BaseModel):
    session_id: int
    question_id: str
    answer_id: int
    area: str


class Unanswered(BaseModel):
    """One model's turns that never got their chance, for one cause: what to ask again."""

    model: str  # its key
    kind: NotAnswered
    cause: str  # « out of credits (402) », « timed out »: read by code from the detail
    count: int
    questions: list[AskAgain]


class TrendPoint(BaseModel):
    version: int
    pass_rate: float | None
    passed: int
    judged: int
    sessions: list[int]  # the sessions it reads, one per area
    partial: bool  # an area of the source had no complete session of this model at this version
    missing: list[str]  # those areas


class TrendSeries(BaseModel):
    model: str
    points: list[TrendPoint]


class Results(BaseModel):
    selection: Selection
    models: list[ModelRef]  # the models that answered, the self-hosted first, then by answers read
    summary: dict[str, ModelResult]
    areas: list[AreaRow]
    layers: list[LayerRow]
    why: dict[str, list[CheckMisses]]  # most failed check first
    speed: dict[str, Speed]
    target: dict[str, dict[str, Any] | None] = Field(default_factory=dict)  # the target's figures, by model
    completeness: list[SessionCoverage]
    coverage: dict[str, ModelCoverage]
    complete: bool
    unanswered: list[Unanswered]  # the most first
    trend: list[TrendSeries] = Field(default_factory=list)
    trend_note: str | None = None  # why there is no trend, or what it reads


# ── Counting ────────────────────────────────────────────────────────────────────────────────────────


def _ratio(part: int, whole: int) -> float | None:
    return None if whole == 0 else part / whole


def rates(scores: Iterable[AnswerScore]) -> Rates:
    tally, asked, given = Tally(), 0, []
    for s in scores:
        tally.add(s)
        asked += 1
        if s.answered:
            given.append(s.grade)
    judged = tally.passed + tally.partial + tally.failed
    return Rates(
        tally=tally,
        asked=asked,
        answered=judged + tally.unchecked,
        judged=judged,
        pass_rate=_ratio(tally.passed, judged),
        pass_or_partial_rate=_ratio(tally.passed + tally.partial, judged),
        grades=grade_stats(given),
    )


def percentile(values: Sequence[float], p: float) -> float | None:
    """Nearest rank: a value that was observed."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def _total(values: Sequence[int | None]) -> int | None:
    return None if any(v is None for v in values) else sum(v for v in values if v is not None)


def speed(pairs: Sequence[Pair], timeouts: int) -> Speed:
    """A model's judged answers' latency and tokens, every value together (rule 1)."""
    judged = [a for s, a in pairs if s.verdict is not None]
    seconds = [a.seconds for a in judged if a.seconds is not None]
    tokens_in = _total([a.input_tokens for a in judged])
    tokens_out = _total([a.output_tokens for a in judged])

    def per(total: int | None) -> float | None:
        return None if total is None or not judged else round(total / len(judged), 1)

    return Speed(
        answers=len(judged),
        p50=percentile(seconds, 0.5),
        p95=percentile(seconds, 0.95),
        mean=round(sum(seconds) / len(seconds), 2) if seconds else None,
        total=round(sum(seconds), 1),
        timeouts=timeouts,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        input_per_answer=per(tokens_in),
        output_per_answer=per(tokens_out),
    )


def _model_refs(by_model: Mapping[str, list[Pair]]) -> list[ModelRef]:
    refs = []
    for key, pairs in by_model.items():
        first = pairs[0][1]
        ordered = sorted(pairs, key=lambda p: (p[1].asked_at, p[1].id))
        refs.append(
            ModelRef(
                key=key,
                provider=first.provider,
                model=first.model,
                name=first.model.rsplit("/", 1)[-1],
                variants=list(dict.fromkeys(a.variant for _, a in ordered if a.variant)),
            )
        )
    # the self-hosted first (`local`), then the cloud; within a provider, the most answers first
    return sorted(refs, key=lambda r: (r.provider != "local", r.provider, -len(by_model[r.key]), r.key))


def _misses(located: Sequence[tuple[SessionInput, Pair]]) -> list[CheckMisses]:
    found: dict[str, list[Missed]] = {}
    for item, (s, _) in located:
        if s.verdict not in ("fail", "partial"):
            continue
        for name in dict.fromkeys(c.name for c in s.checks if c.ok is False):
            found.setdefault(name, []).append(
                Missed(
                    session_id=item.session.id,
                    question_id=s.question_id,
                    answer_id=s.answer_id,
                    area=area_of(item.title, item.set_id),
                    verdict=s.verdict,
                )
            )
    return sorted(
        (CheckMisses(check=name, count=len(rows), questions=rows) for name, rows in found.items()),
        key=lambda m: (-m.count, m.check),
    )


def cause_of(kind: NotAnswered, error: str | None) -> str:
    """A not-answered turn's cause, from the detail: what the kind says, else the HTTP status a provider gave
    (« out of credits (402) »), else the exception it raised, else « the service failed »."""
    if kind in KIND_CAUSES:
        return KIND_CAUSES[kind]
    text = error or ""
    if (status := _STATUS.search(text)) is not None:
        code = int(status.group(1))
        said = STATUS_CAUSES.get(code, "service unavailable" if code >= 500 else "request refused")
        return f"{said} ({code})"
    if (raised := _EXCEPTION.search(text)) is not None:
        return f"the service failed ({raised.group(1)})"
    return "the service failed"


def _unanswered(located: Mapping[str, Sequence[tuple[SessionInput, Pair]]]) -> list[Unanswered]:
    found: dict[tuple[str, NotAnswered, str], list[AskAgain]] = {}
    for key, pairs in located.items():
        for item, (s, a) in pairs:
            if s.not_answered is None:
                continue
            ask = AskAgain(
                session_id=item.session.id,
                question_id=s.question_id,
                answer_id=s.answer_id,
                area=area_of(item.title, item.set_id),
            )
            found.setdefault((key, s.not_answered, cause_of(s.not_answered, a.error)), []).append(ask)
    return sorted(
        (
            Unanswered(model=key, kind=kind, cause=cause, count=len(rows), questions=rows)
            for (key, kind, cause), rows in found.items()
        ),
        key=lambda u: (-u.count, u.model, u.cause),
    )


def _own(item: SessionInput) -> str:
    """The model a session was opened on: its key, as its answers would carry it."""
    return f"{item.session.provider}:{item.session.model}"


def coverage(item: SessionInput, pairs: Sequence[Pair]) -> Coverage:
    """One model's answers in one session against the set's questions."""
    r = rates(s for s, _ in pairs)
    unasked = len(set(item.questions) - {s.question_id for s, _ in pairs})
    return Coverage(
        questions=len(item.questions),
        asked=r.asked,
        answered=r.answered,
        not_answered=dict(r.tally.not_answered),
        running=r.tally.unscored,
        unasked=unasked,
        complete=bool(item.questions) and unasked == 0 and r.answered == r.asked,
    )


def summarised(
    summarise: Summarise | None, located: Sequence[tuple[SessionInput, Pair]]
) -> dict[str, Any] | None:
    """The target's own figures over these answers (`BenchTarget.summarise`)."""
    if summarise is None:
        return None
    wanted = {s.answer_id for _, (s, _) in located}
    items = list(dict.fromkeys(item.session.id for item, _ in located))
    by_id = {item.session.id: item for item, _ in located}
    return summarise([c for sid in items for c in by_id[sid].checked if c.answer.id in wanted])


def results(
    items: Sequence[SessionInput], selection: Selection, summarise: Summarise | None = None
) -> Results:
    """The selected sessions, read together and grouped by the model that answered (pure)."""
    by_model: dict[str, list[Pair]] = {}
    located: dict[str, list[tuple[SessionInput, Pair]]] = {}
    per_session: list[dict[str, list[Pair]]] = []
    for item in items:
        mine: dict[str, list[Pair]] = {}
        for key, pair in pairs_of(item):
            by_model.setdefault(key, []).append(pair)
            located.setdefault(key, []).append((item, pair))
            mine.setdefault(key, []).append(pair)
        per_session.append(mine)
    models = _model_refs(by_model)
    keys = [m.key for m in models]
    summary = {}
    for k in keys:
        r = rates(s for s, _ in by_model[k])
        summary[k] = ModelResult(**r.model_dump(), model=k, timeouts=r.tally.not_answered.get("timeout", 0))
    layers: dict[str, dict[str, list[AnswerScore]]] = {}
    for k in keys:
        for s, _ in by_model[k]:
            layers.setdefault(s.layer, {}).setdefault(k, []).append(s)
    sessions = list(zip(items, per_session, strict=True))
    completeness = [
        SessionCoverage(
            session_id=item.session.id,
            area=area_of(item.title, item.set_id),
            models={k: coverage(item, mine.get(k, [])) for k in mine or [_own(item)]},
        )
        for item, mine in sessions
    ]
    on_sets = {k: {i.set_id for i, mine in sessions if k in mine} for k in keys}
    missing = {k: [i.session.id for i, _ in sessions if i.set_id not in on_sets[k]] for k in keys}
    return Results(
        selection=selection,
        models=models,
        summary=summary,
        areas=[
            AreaRow(
                session_id=item.session.id,
                set_id=item.set_id,
                area=area_of(item.title, item.set_id),
                version=item.version,
                models={k: rates(s for s, _ in mine[k]) for k in keys if k in mine},
                target={k: summarised(summarise, [(item, p) for p in mine[k]]) for k in keys if k in mine},
            )
            for item, mine in sessions
        ],
        layers=[
            LayerRow(layer=layer, models={k: rates(v) for k, v in row.items()})
            for layer, row in layers.items()
        ],
        why={k: _misses(located[k]) for k in keys},
        speed={k: speed(by_model[k], summary[k].timeouts) for k in keys},
        target={k: summarised(summarise, located[k]) for k in keys},
        completeness=completeness,
        coverage={
            k: ModelCoverage(
                sessions=[i.session.id for i, mine in sessions if k in mine],
                missing=missing[k],
            )
            for k in keys
        },
        unanswered=_unanswered({k: located[k] for k in keys}),
        complete=bool(items)
        and not selection.missing
        and all(c.complete for row in completeness for c in row.models.values())
        and not any(missing.values()),
    )


# ── The trend over the default sources' versions ────────────────────────────────────────────────────


def trend(items: Sequence[SessionInput], areas: Mapping[str, str]) -> list[TrendSeries]:
    """Per model, its pass rate at each version of the default sources (`areas`: each source key → its short
    name). A point reads, for each area, the latest session on that version's set where the model answered all
    question (`coverage(...).complete`); an area with none is named, and the point is partial. Sessions on no
    version of an area of `areas` are ignored."""
    grouped: dict[int, dict[str, list[SessionInput]]] = {}
    for item in items:
        if item.source is not None and item.source in areas and item.version is not None:
            grouped.setdefault(item.version, {}).setdefault(item.source, []).append(item)
    owned: dict[int, dict[str, list[Pair]]] = {}
    for item in items:
        mine: dict[str, list[Pair]] = {}
        for key, pair in pairs_of(item):
            mine.setdefault(key, []).append(pair)
        owned[item.session.id] = mine
    keys = sorted({k for mine in owned.values() for k in mine})
    out = []
    for key in keys:
        points = []
        for version in sorted(grouped):
            passed = judged = 0
            used, missing = [], []
            for source, name in areas.items():
                newest = sorted(
                    grouped[version].get(source, []),
                    key=lambda i: (i.session.created_at, i.session.id),
                    reverse=True,
                )
                chosen = next(
                    (i for i in newest if coverage(i, owned[i.session.id].get(key, [])).complete), None
                )
                if chosen is None:
                    missing.append(name)
                    continue
                r = rates(s for s, _ in owned[chosen.session.id][key])
                passed, judged = passed + r.tally.passed, judged + r.judged
                used.append(chosen.session.id)
            if not used:
                continue  # nothing of this model at this version: no point to draw
            points.append(
                TrendPoint(
                    version=version,
                    pass_rate=_ratio(passed, judged),
                    passed=passed,
                    judged=judged,
                    sessions=used,
                    partial=bool(missing),
                    missing=missing,
                )
            )
        if points:
            out.append(TrendSeries(model=key, points=points))
    return out
