"""« Results »: one bench pass across sets, model against model (ADR-096). Pure: no I/O.

The bench scores one session at a time (`score.py`); the golden bench is ten sets, one per area, so one
pass is ten sessions. `results` reads them together and answers « over the whole pass, how does each model
do, where, why, how fast, at what cost? », every number computed by code (rule 1) from the sessions' own
scores, so a reviewer can trace each one back to the answers:

- **grouped by the model that answered**, never by the chat: each answer's recorded `(provider, model)`. One
  session's René A may be another's René B, and a model may be missing from a session (`coverage` says so);
- **per model**: the tally (pass, partial, fail, not answered by kind, running, unchecked), answered x of y,
  and two plain rates over the answers code judged (pass, pass or partial). No composite score;
- **per area** (each session's set) and **per layer**, by model: the same tally and rates, each area with the
  session to open;
- **why it missed**: per model, the failed checks of its fail and partial answers by check name (`tool`,
  `figures`, `cites`, `answer`…), each with the (session, question) pairs behind it;
- **speed and cost, and the gates**: `score.chat_metrics` and `score.gates` on all of one model's answers
  across the sessions at once, so the latency percentiles come from the raw seconds of every session together
  (never an average of per-session percentiles) and the gates are the eval's own, on the whole pass;
  timeouts per model beside them;
- **code's gates** (`code_gates`, TC.34a), per model and per area: what code did to the answers on their
  way, from each answer's trace (`trace.py`): tool calls that ran, came back empty, failed, or were refused
  by code; answer attempts refused per named check (invented figure, computing, link, story form, other),
  each with its answers; retries that passed, fallbacks, steered turns, links dropped or reworded. So
  René's tuning reads from data: code's check, tool use, or the model's answer;
- **completeness**: per session and model, the questions of the set, those asked, answered, not answered (by
  kind), running and never asked; `complete` only when every model answered every question of every session;
- **not answered** (`unanswered`): per model, the turns that never got their chance grouped by cause, the
  cause read by code from the detail our own code wrote (« out of credits (402) », « timed out »), each
  with the (session, question) pairs to ask again;
- **trend** (`trend`): per model, its pass rate at each version of the golden source, from the latest session
  per area set of that version where that model answered every question; a version missing an area for that
  model is marked partial, the areas named.

Not answered (ADR-096) is out of every rate and denominator and counted apart, so a provider out of credits
never reads as the model failing questions.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.bench.model import AnswerView, SessionView
from app.bench.recording import PROVIDER_CALL
from app.bench.score import (
    AnswerScore,
    ChatMetrics,
    Gate,
    NotAnswered,
    SessionScore,
    Tally,
    chat_metrics,
    gates,
)
from app.bench.trace import REFUSAL_CHECKS, RefusalCheck, Trace

TITLE_SEP = " · "  # « Golden · wiki et docs »: a set's title, its area after the separator
Pair = tuple[AnswerScore, AnswerView]
_STATUS = re.compile(r"\b([45]\d\d)\b")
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
    source: str | None  # the lead source the set is a version of (`golden:knowledge`), None for any other
    version: int | None  # that version (`resolve.version_of`)
    questions: Sequence[str]  # the set's question ids, in order
    answers: Sequence[AnswerView]  # every attempt; the score names the ones it read
    score: SessionScore
    # Each question's source id (`angle`): how two versions of a lead source meet in a comparison (`versus`)
    angles: Mapping[str, str] = field(default_factory=dict)


def area_of(title: str | None, set_id: str) -> str:
    """A set's short area name: its title after « Golden · » (any « <family> · »), else the title, else
    its id."""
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
    toolsets: list[str]  # the tool sets its answers ran with (« v2.3 »), each once, in order of first use


class SessionRef(BaseModel):
    session_id: int
    set_id: str
    name: str  # the session's name: what each chat answered on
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
    """Counts and two plain rates, each over what it says."""

    tally: Tally
    asked: int  # answers read: each question's latest attempt per chat
    answered: int  # René had his turn: judged by code, or left to the PO
    judged: int  # pass + partial + fail: the rates' denominator
    pass_rate: float | None  # pass / judged; None when nothing was judged
    pass_or_partial_rate: float | None


class ModelResult(Rates):
    model: str  # its key
    timeouts: int  # not answered: the model did not answer in time


class AnswerAt(BaseModel):
    """An answer to open: its session and question."""

    session_id: int
    question_id: str
    answer_id: int
    area: str


class RefusalRow(BaseModel):
    """One check of code's answer check (`trace.REFUSAL_CHECKS`) over a model's answers."""

    check: RefusalCheck
    attempts: int  # answer attempts it refused
    answers: int  # answers with at least one attempt it refused
    questions: list[AnswerAt]  # those answers


class CodeGates(BaseModel):
    """What code's gates did to one model's answers on their way (TC.34a), over the turns René had (a verdict,
    or left to the PO; « not answered » is out, as everywhere): the tool calls that ran, came back empty,
    failed, or that code refused before they ran; the answer attempts code's check refused, per check; the
    retries that passed, the fallbacks, the steered turns, the links dropped or reworded. Each counted from
    the answers' traces (`AnswerView.trace`), so a row reads back to its answers."""

    answers: int  # René's turns read
    recorded: int  # of those, whose run records its refused attempts (ADR-099): `refusals`' denominator
    calls: int  # tool calls that ran, the model's and code's prefetches
    by_code: int  # of those, code's prefetches
    empty_calls: int
    failed_calls: int  # ran, and the tool answered an error
    refused_calls: int  # refused by code before they ran (an unknown tool, invalid arguments)
    answers_with_refused_call: int
    refusals: list[RefusalRow]  # every check, in `REFUSAL_CHECKS` order, zeros included
    retried: int  # answers whose first attempt was refused and whose retry passed
    fallbacks: int  # answers whose two attempts were refused: code's answer replaced the model's
    steered: int  # turns offered one tool alone in their first round (a what-if)
    dropped_links: int  # answers with a link to an unread object removed by code
    reworded: int  # answers with a section link's words mended by code


class AreaRow(BaseModel):
    session_id: int  # the session to open
    set_id: str
    area: str
    version: int | None
    models: dict[str, Rates]  # by model key; a model absent from the session is absent here
    code_gates: dict[str, CodeGates] = Field(default_factory=dict)  # by model key, as `models`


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
    timeouts: int
    input_tokens: int | None  # None: an answer did not report its tokens (a partial sum would understate)
    output_tokens: int | None
    input_per_answer: float | None
    output_per_answer: float | None


class Coverage(BaseModel):
    """One model in one session: what was asked and what came back."""

    questions: int  # the set's
    asked: int  # answers read (a model in both chats counts both)
    answered: int
    not_answered: dict[NotAnswered, int]
    running: int
    unasked: int  # the set's questions it has no answer to, in either chat
    complete: bool  # every question answered, nothing running or not answered


class SessionCoverage(BaseModel):
    session_id: int
    area: str
    models: dict[str, Coverage]  # every model of the results; one absent from the session: asked 0


class ModelCoverage(BaseModel):
    sessions: list[int]  # the selected sessions it answered in
    missing: list[int]  # the selected sessions it has no answer in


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
    gates: dict[str, list[Gate]]
    metrics: dict[str, ChatMetrics]  # what the gates and the speed are computed from
    code_gates: dict[str, CodeGates] = Field(default_factory=dict)  # what code refused on the way (TC.34a)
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
    tally, asked = Tally(), 0
    for s in scores:
        tally.add(s)
        asked += 1
    judged = tally.passed + tally.partial + tally.failed
    return Rates(
        tally=tally,
        asked=asked,
        answered=judged + tally.unchecked,
        judged=judged,
        pass_rate=_ratio(tally.passed, judged),
        pass_or_partial_rate=_ratio(tally.passed + tally.partial, judged),
    )


def _model_refs(by_model: Mapping[str, list[Pair]]) -> list[ModelRef]:
    refs = []
    for key, pairs in by_model.items():
        first = pairs[0][1]
        toolsets = list(
            dict.fromkeys(
                shown
                for _, a in sorted(pairs, key=lambda p: (p[1].asked_at, p[1].id))
                if (shown := a.toolset_revision or a.toolset)
            )
        )
        refs.append(
            ModelRef(
                key=key,
                provider=first.provider,
                model=first.model,
                name=first.model.rsplit("/", 1)[-1],
                toolsets=toolsets,
            )
        )
    # the self-hosted first (`local`), then the cloud; within a provider, the most answers first
    return sorted(refs, key=lambda r: (r.provider != "local", r.provider, -len(by_model[r.key]), r.key))


def _misses(pairs: Sequence[tuple[SessionInput, Pair]]) -> list[CheckMisses]:
    found: dict[str, list[Missed]] = {}
    for item, (s, _) in pairs:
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


def _answer_at(item: SessionInput, s: AnswerScore) -> AnswerAt:
    return AnswerAt(
        session_id=item.session.id,
        question_id=s.question_id,
        answer_id=s.answer_id,
        area=area_of(item.title, item.set_id),
    )


Traced = tuple[SessionInput, AnswerScore, Trace]


def _refusal_row(check: RefusalCheck, traced: Sequence[Traced]) -> RefusalRow:
    """One check over a model's answers: the attempts it refused and the answers they belong to."""
    hits = [(item, s, sum(check in a.checks for a in t.attempts)) for item, s, t in traced]
    hits = [(item, s, n) for item, s, n in hits if n]
    return RefusalRow(
        check=check,
        attempts=sum(n for _, _, n in hits),
        answers=len(hits),
        questions=[_answer_at(item, s) for item, s, _ in hits],
    )


def code_gates(located: Sequence[tuple[SessionInput, Pair]]) -> CodeGates:
    """One model's answers through code's gates (`CodeGates`), counted from their traces; the turns René
    did not have (not answered, running) are left out."""
    traced = [(item, s, a.trace) for item, (s, a) in located if s.answered]
    traces = [t for _, _, t in traced]
    ran = [c for t in traces for c in t.calls if c.outcome != "refused"]
    refused = [sum(c.outcome == "refused" for c in t.calls) + t.unlisted_refused for t in traces]
    return CodeGates(
        answers=len(traces),
        recorded=sum(t.attempts_recorded for t in traces),
        calls=len(ran),
        by_code=sum(c.by_code for c in ran),
        empty_calls=sum(c.outcome == "empty" for c in ran),
        failed_calls=sum(c.outcome == "failed" for c in ran),
        refused_calls=sum(refused),
        answers_with_refused_call=sum(n > 0 for n in refused),
        refusals=[_refusal_row(check, traced) for check in REFUSAL_CHECKS],
        retried=sum(t.retried for t in traces),
        fallbacks=sum(t.fallback is True for t in traces),
        steered=sum(t.steered is not None for t in traces),
        dropped_links=sum(bool(t.dropped_links) for t in traces),
        reworded=sum(bool(t.reworded) for t in traces),
    )


def cause_of(kind: NotAnswered, error: str | None) -> str:
    """A not-answered turn's cause, from the detail our own code wrote: the HTTP status a provider answered
    (« out of credits (402) »), else what the kind says, else the exception's type."""
    if kind in KIND_CAUSES:
        return KIND_CAUSES[kind]
    call = PROVIDER_CALL.match(error or "")  # « modèle injoignable : mistral: HTTPStatusError: Error 402 … »
    rest = (error or "")[call.end() :] if call else ""
    if call and (status := _STATUS.search(rest)) is not None:
        code = int(status.group(1))
        said = STATUS_CAUSES.get(code, "service unavailable" if code >= 500 else "request refused")
        return f"{said} ({code})"
    return f"the service failed ({call.group(1)})" if call else "the service failed"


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


def _speed(m: ChatMetrics, timeouts: int) -> Speed:
    def per(total: int | None) -> float | None:
        return None if total is None or not m.answers else round(total / m.answers, 1)

    return Speed(
        answers=m.answers,
        p50=m.seconds.p50,
        p95=m.seconds.p95,
        mean=m.seconds.mean,
        timeouts=timeouts,
        input_tokens=m.input_tokens,
        output_tokens=m.output_tokens,
        input_per_answer=per(m.input_tokens),
        output_per_answer=per(m.output_tokens),
    )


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


def results(items: Sequence[SessionInput], selection: Selection) -> Results:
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
    metrics = {k: chat_metrics(by_model[k]) for k in keys}
    summary = {}
    for k in keys:
        r = rates(s for s, _ in by_model[k])
        summary[k] = ModelResult(**r.model_dump(), model=k, timeouts=r.tally.not_answered.get("timeout", 0))
    layers: dict[str, dict[str, list[AnswerScore]]] = {}
    for k in keys:
        for s, _ in by_model[k]:
            layers.setdefault(s.layer, {}).setdefault(k, []).append(s)
    completeness = [
        SessionCoverage(
            session_id=item.session.id,
            area=area_of(item.title, item.set_id),
            models={k: coverage(item, mine.get(k, [])) for k in keys},
        )
        for item, mine in zip(items, per_session, strict=True)
    ]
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
                code_gates={k: code_gates([(item, p) for p in mine[k]]) for k in keys if k in mine},
            )
            for item, mine in zip(items, per_session, strict=True)
        ],
        layers=[
            LayerRow(layer=layer, models={k: rates(v) for k, v in row.items()})
            for layer, row in layers.items()
        ],
        why={k: _misses(located[k]) for k in keys},
        speed={k: _speed(metrics[k], summary[k].timeouts) for k in keys},
        gates={k: gates(metrics[k]) for k in keys},
        metrics=metrics,
        code_gates={k: code_gates(located[k]) for k in keys},
        completeness=completeness,
        coverage={
            k: ModelCoverage(
                sessions=[i.session.id for i, mine in zip(items, per_session, strict=True) if k in mine],
                missing=[i.session.id for i, mine in zip(items, per_session, strict=True) if k not in mine],
            )
            for k in keys
        },
        unanswered=_unanswered({k: located[k] for k in keys}),
        complete=bool(items)
        and not selection.missing
        and all(c.complete for row in completeness for c in row.models.values()),
    )


# ── The trend over the golden source's versions ─────────────────────────────────────────────────────


def trend(items: Sequence[SessionInput], areas: Mapping[str, str]) -> list[TrendSeries]:
    """Per model, its pass rate at each version of the golden source (`areas`: each area's source key → its
    short name). A point reads, for each area, the latest session on that version's set where the model
    answered every question (`coverage(...).complete`); an area with none is named, and the point is partial.
    Sessions on no version of an area of `areas` are ignored."""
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
