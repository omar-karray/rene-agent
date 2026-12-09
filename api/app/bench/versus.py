"""« Results », the comparison (TC.34 part 8): two sides side by side. Pure: no I/O.

A side is a set of answers read together: one model over the golden pass (the default: the pass's first two
models, the self-hosted first), or one session's deck (`#138 René A`), so two sessions of any sets, or one
session's two decks, compare the same way. What the console draws, every number counted here by code:

- **the totals** per side (pass, partial, fail, not answered) and the difference, side B minus side A;
- **per group**, the two sides' tallies and pass rates: a group is an area (the session's set) when the sides
  span more than one, else a layer of the one set (two sessions of one set would otherwise make one row);
- **the questions**, met across the sides by their source: a lead source's id (`angle`, so two versions of a
  source meet) else the set's question id, each with the two sides' verdicts and reasons and where to open
  them; those whose verdict differs between the sides (« A pass / B fail »: two sides, not a before and an
  after) listed apart, drops first;
- **the tools** per side, from the answers' traces (`trace.py`): each tool, how many times it ran, by code
  (a prefetch), empty, failed, refused by code; the routes the intent took (code's simulation, code's docs
  search, the agent loop) and its fallbacks; and code's gates (`results.code_gates`): answer attempts refused
  per check, retries, fallbacks, steered turns.

Not answered (ADR-096) is out of every rate, as everywhere in Results.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from app.bench.results import CodeGates, Pair, SessionInput, area_of, code_gates, pairs_of
from app.bench.score import RANK, NotAnswered, Verdict
from app.db.models import BenchSlot

SideKey = Literal["a", "b"]
Located = tuple[SessionInput, Pair]


@dataclass(frozen=True)
class SideInput:
    """One side as code reads it: its answers, each with its session, and what to call it."""

    label: str
    located: Sequence[Located]
    sessions: Sequence[int]
    slot: BenchSlot | None = None  # a session's deck; None: a model over a pass


# ── The response ────────────────────────────────────────────────────────────────────────────────────


class Side(BaseModel):
    key: SideKey
    label: str  # « gemma-4-26b-a4b-qat », « #138 René A · gemma-4-26b-a4b-qat »
    models: list[str]  # the models that answered it (`provider:model`), the most answers first
    provider: str | None  # its first model's: what its colour follows
    sessions: list[int]
    slot: BenchSlot | None


class SideTally(BaseModel):
    passed: int = 0
    partial: int = 0
    failed: int = 0
    not_answered: int = 0
    judged: int = 0
    pass_rate: float | None = None


class Cell(BaseModel):
    """One side's answer to a question: its verdict and why, and where to open it."""

    session_id: int
    set_id: str
    question_id: str
    answer_id: int
    slot: BenchSlot
    model: str
    verdict: Verdict | None
    not_answered: NotAnswered | None
    reasons: list[str]


class Question(BaseModel):
    key: str  # how the sides meet: `<source>:<angle>`, else `<set>:<question>`
    label: str  # its id, as side A's set names it (else side B's)
    text: str  # as asked
    group: str
    a: Cell | None
    b: Cell | None
    change: str | None  # « A pass / B fail » when both were judged and the verdicts differ

    @property
    def dropped(self) -> bool:
        return self.a is not None and self.b is not None and _rank(self.b) < _rank(self.a)


class Group(BaseModel):
    name: str
    a: SideTally
    b: SideTally
    questions: list[Question]
    changed: list[str]  # the keys of its questions whose verdict moved


class ToolCount(BaseModel):
    name: str
    ran: int = 0  # ran (with rows, empty or failed), the model's and code's
    by_code: int = 0  # of those, code's prefetches
    empty: int = 0
    failed: int = 0
    refused: int = 0  # refused by code before it ran (an unknown tool, invalid arguments)


class SideTools(BaseModel):
    calls: list[ToolCount]  # the most used first
    routes: dict[str, int]  # the intent's route per answer read: simulation, docs (code's call), agent
    intent_fallbacks: int  # a code path that went to the agent loop
    gates: CodeGates


class Diff(BaseModel):
    """Side B minus side A."""

    passed: int
    partial: int
    failed: int
    not_answered: int


class Versus(BaseModel):
    mode: Literal["pass", "sessions"]
    line: str  # what is compared, and how it was chosen
    sides: list[Side]  # A, then B
    group_by: Literal["area", "layer"]
    totals: dict[SideKey, SideTally]
    diff: Diff
    groups: list[Group]
    changed: list[Question]  # drops first, then gains, in the groups' order
    tools: dict[SideKey, SideTools]


# ── Counting ────────────────────────────────────────────────────────────────────────────────────────


def _rank(cell: Cell) -> int:
    return RANK[cell.verdict] if cell.verdict is not None else -1


def _tally(cells: Sequence[Cell]) -> SideTally:
    passed = sum(c.verdict == "pass" for c in cells)
    partial = sum(c.verdict == "partial" for c in cells)
    failed = sum(c.verdict == "fail" for c in cells)
    judged = passed + partial + failed
    return SideTally(
        passed=passed,
        partial=partial,
        failed=failed,
        not_answered=sum(c.not_answered is not None for c in cells),
        judged=judged,
        pass_rate=None if judged == 0 else passed / judged,
    )


def _key(item: SessionInput, question_id: str) -> str:
    """Where two sides' answers meet: a lead source's question by its source id, any other by the set's id."""
    if item.source is not None and question_id in item.angles:
        return f"{item.source}:{item.angles[question_id]}"
    return f"{item.set_id}:{question_id}"


def _cell(item: SessionInput, pair: Pair) -> Cell:
    s, a = pair
    return Cell(
        session_id=item.session.id,
        set_id=item.set_id,
        question_id=s.question_id,
        answer_id=s.answer_id,
        slot=s.slot,
        model=f"{a.provider}:{a.model}",
        verdict=s.verdict,
        not_answered=s.not_answered,
        reasons=s.reasons,
    )


def tool_use(located: Sequence[Located]) -> SideTools:
    """A side's tool calls and routes, counted from its answers' traces over the turns René had."""
    traces = [a.trace for _, (s, a) in located if s.answered]
    counts: dict[str, ToolCount] = {}
    for t in traces:
        for c in t.calls:
            row = counts.setdefault(c.name, ToolCount(name=c.name))
            if c.outcome == "refused":
                row.refused += 1
                continue
            row.ran += 1
            row.by_code += c.by_code
            row.empty += c.outcome == "empty"
            row.failed += c.outcome == "failed"
    routes = Counter(t.intent.route for t in traces if t.intent is not None and t.intent.route)
    return SideTools(
        calls=sorted(counts.values(), key=lambda r: (-(r.ran + r.refused), r.name)),
        routes=dict(sorted(routes.items(), key=lambda kv: (-kv[1], kv[0]))),
        intent_fallbacks=sum(t.intent is not None and t.intent.fallback is not None for t in traces),
        gates=code_gates(located),
    )


def _side(key: SideKey, side: SideInput) -> Side:
    models = Counter(f"{a.provider}:{a.model}" for _, (_, a) in side.located)
    ordered = [m for m, _ in models.most_common()]
    return Side(
        key=key,
        label=side.label,
        models=ordered,
        provider=ordered[0].split(":", 1)[0] if ordered else None,
        sessions=list(side.sessions),
        slot=side.slot,
    )


def versus(mode: Literal["pass", "sessions"], line: str, a: SideInput, b: SideInput) -> Versus:
    """Two sides compared (see the module's docstring)."""
    found: dict[str, dict[SideKey, Located]] = {}
    both: list[tuple[SideKey, SideInput]] = [("a", a), ("b", b)]
    for name, side in both:
        for item, pair in side.located:
            found.setdefault(_key(item, pair[0].question_id), {})[name] = (item, pair)
    areas = {area_of(item.title, item.set_id) for side in (a, b) for item, _ in side.located}
    group_by: Literal["area", "layer"] = "area" if len(areas) > 1 else "layer"
    groups: dict[str, list[Question]] = {}
    for key, sides in found.items():
        item, (score, answer) = sides.get("a") or sides["b"]
        group = area_of(item.title, item.set_id) if group_by == "area" else score.layer
        cells = {k: _cell(*v) for k, v in sides.items()}
        ca, cb = cells.get("a"), cells.get("b")
        moved = ca and cb and ca.verdict is not None and cb.verdict is not None and ca.verdict != cb.verdict
        groups.setdefault(group, []).append(
            Question(
                key=key,
                label=score.question_id,
                text=answer.question,
                group=group,
                a=ca,
                b=cb,
                change=f"A {ca.verdict} / B {cb.verdict}" if moved and ca and cb else None,
            )
        )
    rows = [
        Group(
            name=name,
            a=_tally([q.a for q in qs if q.a is not None]),
            b=_tally([q.b for q in qs if q.b is not None]),
            questions=qs,
            changed=[q.key for q in qs if q.change],
        )
        for name, qs in groups.items()
    ]
    every = [q for g in rows for q in g.questions]
    totals: dict[SideKey, SideTally] = {
        "a": _tally([q.a for q in every if q.a is not None]),
        "b": _tally([q.b for q in every if q.b is not None]),
    }
    changed = [q for q in every if q.change]
    return Versus(
        mode=mode,
        line=line,
        sides=[_side("a", a), _side("b", b)],
        group_by=group_by,
        totals=totals,
        diff=Diff(
            passed=totals["b"].passed - totals["a"].passed,
            partial=totals["b"].partial - totals["a"].partial,
            failed=totals["b"].failed - totals["a"].failed,
            not_answered=totals["b"].not_answered - totals["a"].not_answered,
        ),
        groups=rows,
        changed=sorted(changed, key=lambda q: not q.dropped),
        tools={"a": tool_use(a.located), "b": tool_use(b.located)},
    )


# ── The sides ───────────────────────────────────────────────────────────────────────────────────────


def model_sides(items: Sequence[SessionInput]) -> list[SideInput]:
    """A pass's models as sides, as « Results » orders them (the self-hosted first, then by answers)."""
    located: dict[str, list[Located]] = {}
    for item in items:
        for key, pair in pairs_of(item):
            located.setdefault(key, []).append((item, pair))
    order = sorted(
        located, key=lambda k: (not k.startswith("local:"), k.split(":", 1)[0], -len(located[k]), k)
    )
    return [
        SideInput(
            label=key.split(":", 1)[1].rsplit("/", 1)[-1],
            located=located[key],
            sessions=list(dict.fromkeys(item.session.id for item, _ in located[key])),
        )
        for key in order
    ]


def deck_side(item: SessionInput, slot: BenchSlot | None) -> SideInput:
    """One session's deck (`slot`), or every answer of it (None)."""
    located = [(item, pair) for _, pair in pairs_of(item) if slot is None or pair[0].slot == slot]
    models = list(dict.fromkeys(a.model.rsplit("/", 1)[-1] for _, (_, a) in located))
    deck = f" René {slot.upper()}" if slot is not None else ""
    said = f" · {' → '.join(models)}" if models else " · no answer"
    return SideInput(
        label=f"#{item.session.id}{deck}{said}", located=located, sessions=[item.session.id], slot=slot
    )


EMPTY = SideInput(label="no second model", located=[], sessions=[])  # a pass one model answered alone
