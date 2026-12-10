"""« Results », the comparison (TC.34 part 8, ADR-120): two sides side by side. Pure: no I/O.

A side is a set of answers read together: one model over a selection (model against model: the selection's
first two models, the self-hosted first), or one session (two runs: a side is a session, nothing else), so two
sessions of any sets compare the same way. What the console draws, every number counted here by code:

- **the totals** per side (pass, partial, fail, not answered), the PO's grades, and the difference, side B
  minus side A;
- **per group**, the two sides' tallies, pass rates and grades: a group is an area (a session's set) when the
  sides span more than one, else a layer of the one set (two sessions of one set would make one row);
- **the questions**, met across the sides by their source: a source's question id (`angle`, so two versions of
  a source meet) else the set's question id, each with the two sides' verdicts, grades, reasons and where to
  open them; those whose verdict differs between the sides (« A pass / B fail »: two sides, not a before and
  an after) listed apart, drops first;
- **the target's figures** per side (`BenchTarget.summarise`: René's tool calls, routes and code's gates).

Not answered (ADR-096) is out of every rate, as everywhere in Results.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from app.bench.grade import GradeStats, grade_stats
from app.bench.results import Pair, SessionInput, Summarise, area_of, pairs_of, summarised
from app.bench.score import RANK, NotAnswered
from app.bench.target import Verdict

SideKey = Literal["a", "b"]
Located = tuple[SessionInput, Pair]


@dataclass(frozen=True)
class SideInput:
    """One side as code reads it: its answers, each with its session, and what to call it."""

    label: str
    located: Sequence[Located]
    sessions: Sequence[int]
    description: str | None = None


# ── The response ────────────────────────────────────────────────────────────────────────────────────


class Side(BaseModel):
    key: SideKey
    label: str  # the model (« gemma-4-26b-a4b-qat ») or the session's name
    description: str | None  # a session's description, as the PO wrote it
    models: list[str]  # the models that answered it (`provider:model`), the most answers first
    provider: str | None  # its first model's: what its colour follows
    variants: list[str]  # what its answers ran with beyond the model (René: the tool sets)
    sessions: list[int]


class SideTally(BaseModel):
    passed: int = 0
    partial: int = 0
    failed: int = 0
    not_answered: int = 0
    judged: int = 0
    pass_rate: float | None = None
    grades: GradeStats


class Cell(BaseModel):
    """One side's answer to a question: its verdict, grade and why, and where to open it."""

    session_id: int
    set_id: str
    question_id: str
    answer_id: int
    model: str
    verdict: Verdict | None
    not_answered: NotAnswered | None
    reasons: list[str]
    grade: int | None
    comment: str | None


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
    target: dict[SideKey, dict[str, Any] | None]  # the target's figures per side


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
        grades=grade_stats(c.grade for c in cells if c.not_answered is None and c.verdict is not None),
    )


def _key(item: SessionInput, question_id: str) -> str:
    """Where two sides' answers meet: a source's question by its source id, any other by the set's id."""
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
        model=f"{a.provider}:{a.model}",
        verdict=s.verdict,
        not_answered=s.not_answered,
        reasons=s.reasons,
        grade=s.grade,
        comment=s.comment,
    )


def _side(key: SideKey, side: SideInput) -> Side:
    models = Counter(f"{a.provider}:{a.model}" for _, (_, a) in side.located)
    ordered = [m for m, _ in models.most_common()]
    in_time = sorted((a for _, (_, a) in side.located), key=lambda a: (a.asked_at, a.id))
    return Side(
        key=key,
        label=side.label,
        description=side.description,
        models=ordered,
        provider=ordered[0].split(":", 1)[0] if ordered else None,
        variants=list(dict.fromkeys(a.variant for a in in_time if a.variant)),
        sessions=list(side.sessions),
    )


def versus(
    mode: Literal["pass", "sessions"],
    line: str,
    a: SideInput,
    b: SideInput,
    summarise: Summarise | None = None,
) -> Versus:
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
        target={"a": summarised(summarise, a.located), "b": summarised(summarise, b.located)},
    )


# ── The sides ───────────────────────────────────────────────────────────────────────────────────────


def model_sides(items: Sequence[SessionInput]) -> list[SideInput]:
    """A selection's models as sides, as « Results » orders them (the self-hosted first, then by answers)."""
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


def session_side(item: SessionInput) -> SideInput:
    """One session as a side: every answer of it, under its name and description."""
    return SideInput(
        label=item.session.name,
        located=[(item, pair) for _, pair in pairs_of(item)],
        sessions=[item.session.id],
        description=item.session.description,
    )


EMPTY = SideInput(label="no second model", located=[], sessions=[])  # a selection one model answered alone
