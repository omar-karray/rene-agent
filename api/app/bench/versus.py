"""« Results », the comparison (TC.34 part 8, ADR-120): two to four sides side by side. Pure: no I/O.

A side is a set of answers read together: one model over a selection (model against model: the selection's
first four models, the self-hosted first), or one session (runs: a side is a session, nothing else), so
sessions of any sets compare the same way. Each side sits in a slot, A to D, in the order given (owner,
2026-12-11: « up to 4 sessions in comparison »); A is the baseline the others are read against. What the
console draws, every number counted here by code:

- **the totals** per side (pass, partial, fail, not answered), the PO's grades, and each other side's
  difference against A (`diffs`; `diff`, side B minus side A, kept for the two-side readers);
- **per group**, each side's tally, pass rate and grades: a group is an area (a session's set) when the
  sides span more than one, else a layer of the one set (two sessions of one set would make one row);
- **the questions**, met across the sides by their source: a source's question id (`angle`, so two versions of
  a source meet) else the set's question id, each with every side's verdict, grade, reason and where to open
  it (null for a side that was not asked it: a session of another set); those whose verdicts differ among the
  sides that judged them (« A pass / B fail / C pass »: sides, not a before and an after) listed apart, those
  where a side drops below A first;
- **the target's figures** per side (`BenchTarget.summarise`: René's tool calls, routes and code's gates).

A slot no side sits in is no key of the response (`MISSING`), never null. Not answered (ADR-096) is out of
every rate, as everywhere in Results.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import MISSING, BaseModel

from app.bench.grade import GradeStats, grade_stats
from app.bench.results import Pair, SessionInput, Summarise, area_of, pairs_of, summarised
from app.bench.score import RANK, NotAnswered
from app.bench.target import Verdict

SideKey = Literal["a", "b", "c", "d"]
SLOTS: tuple[SideKey, ...] = ("a", "b", "c", "d")  # A, the baseline, first
MIN_SIDES, MAX_SIDES = 2, len(SLOTS)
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
    """A question met across the sides: per side present its cell, null when that side was not asked it."""

    key: str  # how the sides meet: `<source>:<angle>`, else `<set>:<question>`
    label: str  # its id, as the first side that was asked it names it
    text: str  # as asked
    group: str
    a: Cell | None
    b: Cell | None
    c: Cell | MISSING | None = MISSING  # a slot no side sits in: no key
    d: Cell | MISSING | None = MISSING
    change: str | None  # « A pass / B fail » when the sides that judged it differ

    def cells(self) -> dict[SideKey, Cell | None]:
        """Each side's cell, in slot order: the sides present only."""
        return _present({"a": self.a, "b": self.b, "c": self.c, "d": self.d})

    @property
    def dropped(self) -> bool:
        """A side ranks below A on it: such a change is listed first."""
        base, *others = self.cells().values()
        return base is not None and any(c is not None and _rank(c) < _rank(base) for c in others)


class Group(BaseModel):
    name: str
    a: SideTally
    b: SideTally
    c: SideTally | MISSING = MISSING  # a slot no side sits in: no key
    d: SideTally | MISSING = MISSING
    questions: list[Question]
    changed: list[str]  # the keys of its questions whose verdict moved


class Diff(BaseModel):
    """One side minus side A."""

    passed: int
    partial: int
    failed: int
    not_answered: int


class Versus(BaseModel):
    mode: Literal["pass", "sessions"]
    line: str  # what is compared, and how it was chosen
    sides: list[Side]  # in slot order, A first
    group_by: Literal["area", "layer"]
    totals: dict[SideKey, SideTally]
    diff: Diff  # side B against A, for the two-side readers
    diffs: dict[SideKey, Diff]  # each side but A against A
    groups: list[Group]
    changed: list[Question]  # drops against A first, then the rest, in the groups' order
    target: dict[SideKey, dict[str, Any] | None]  # the target's figures per side


# ── Counting ────────────────────────────────────────────────────────────────────────────────────────


def _present[T](slots: Mapping[SideKey, T | MISSING]) -> dict[SideKey, T]:
    return {key: value for key, value in slots.items() if value is not MISSING}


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


def _tallies(questions: Sequence[Question], keys: Sequence[SideKey]) -> dict[SideKey, SideTally]:
    """Each side's tally over the questions it was asked."""
    per_side: dict[SideKey, list[Cell]] = {key: [] for key in keys}
    for q in questions:
        for key, cell in q.cells().items():
            if cell is not None:
                per_side[key].append(cell)
    return {key: _tally(cells) for key, cells in per_side.items()}


def _difference(side: SideTally, base: SideTally) -> Diff:
    return Diff(
        passed=side.passed - base.passed,
        partial=side.partial - base.partial,
        failed=side.failed - base.failed,
        not_answered=side.not_answered - base.not_answered,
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


def _change(cells: Mapping[SideKey, Cell | None]) -> str | None:
    """« A pass / B fail / C pass » when the sides that judged the question differ; None when they agree, or
    when one side alone judged it (not answered, or not asked)."""
    judged = {key: c.verdict for key, c in cells.items() if c is not None and c.verdict is not None}
    if len(set(judged.values())) < 2:
        return None
    return " / ".join(f"{key.upper()} {verdict}" for key, verdict in judged.items())


def _question(key: str, label: str, text: str, group: str, cells: Mapping[SideKey, Cell | None]) -> Question:
    return Question(
        key=key,
        label=label,
        text=text,
        group=group,
        a=cells["a"],
        b=cells["b"],
        c=cells.get("c", MISSING),
        d=cells.get("d", MISSING),
        change=_change(cells),
    )


def _group(name: str, questions: list[Question], keys: Sequence[SideKey]) -> Group:
    tallies = _tallies(questions, keys)
    return Group(
        name=name,
        a=tallies["a"],
        b=tallies["b"],
        c=tallies.get("c", MISSING),
        d=tallies.get("d", MISSING),
        questions=questions,
        changed=[q.key for q in questions if q.change],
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


def compare(
    mode: Literal["pass", "sessions"],
    line: str,
    sides: Sequence[SideInput],
    summarise: Summarise | None = None,
) -> Versus:
    """Two to four sides compared, in slot order, A the baseline (see the module's docstring)."""
    if not MIN_SIDES <= len(sides) <= MAX_SIDES:
        raise ValueError(f"a comparison takes {MIN_SIDES} to {MAX_SIDES} sides, got {len(sides)}")
    slotted: dict[SideKey, SideInput] = dict(zip(SLOTS, sides, strict=False))
    keys = list(slotted)
    found: dict[str, dict[SideKey, Located]] = {}  # per question, its answer on each side that was asked it
    for name, side in slotted.items():
        for item, pair in side.located:
            found.setdefault(_key(item, pair[0].question_id), {})[name] = (item, pair)
    areas = {area_of(item.title, item.set_id) for side in sides for item, _ in side.located}
    group_by: Literal["area", "layer"] = "area" if len(areas) > 1 else "layer"
    groups: dict[str, list[Question]] = {}
    for key, met in found.items():
        item, (score, answer) = next(iter(met.values()))  # the first side, in slot order, that was asked it
        group = area_of(item.title, item.set_id) if group_by == "area" else score.layer
        cells = {name: _cell(*met[name]) if name in met else None for name in keys}
        groups.setdefault(group, []).append(_question(key, score.question_id, answer.question, group, cells))
    rows = [_group(name, qs, keys) for name, qs in groups.items()]
    totals = _tallies([q for g in rows for q in g.questions], keys)
    diffs = {name: _difference(totals[name], totals["a"]) for name in keys[1:]}
    changed = [q for g in rows for q in g.questions if q.change]
    return Versus(
        mode=mode,
        line=line,
        sides=[_side(name, side) for name, side in slotted.items()],
        group_by=group_by,
        totals=totals,
        diff=diffs["b"],
        diffs=diffs,
        groups=rows,
        changed=sorted(changed, key=lambda q: not q.dropped),
        target={name: summarised(summarise, side.located) for name, side in slotted.items()},
    )


def versus(
    mode: Literal["pass", "sessions"],
    line: str,
    a: SideInput,
    b: SideInput,
    summarise: Summarise | None = None,
) -> Versus:
    """Two sides compared: `compare` on A and B."""
    return compare(mode, line, [a, b], summarise)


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


def pass_sides(items: Sequence[SessionInput]) -> list[SideInput]:
    """Model against model: the selection's first four models in `model_sides`' order; a selection one model
    answered alone (or none) still gets its empty second side, which the console relies on."""
    found = model_sides(items)[:MAX_SIDES]
    return found + [EMPTY] * (MIN_SIDES - len(found))


def against_line(sides: Sequence[SideInput]) -> str:
    """« A against B », « A against B, C and D »: sessions compared, the baseline first."""
    base, *rest = [side.label for side in sides]
    others = rest[-1] if len(rest) == 1 else f"{', '.join(rest[:-1])} and {rest[-1]}"
    return f"{base} against {others}"
