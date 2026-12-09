"""One selection of a session's cells (TC.34 part 1): which (question, chat) pairs a relaunch asks. Pure.

The bench (its checkboxes, its « Select » menu, its syntax field) and the command (`make eval-assistant
SESSION=<id> ONLY=… CHAT=…`) say what to ask again in the same words, and this module alone turns them into
cells, so the two never disagree:

- **presets**, on code's score of the session's latest answers (`score.py`): `all`, `not_asked` (no attempt in
  that chat), `not_answered` (the turn never got its chance: the provider, a timeout, a stop, the bench lost
  it; ADR-096), `fail`, `partial`, `not_pass` (fail, partial or not answered: every asked turn that did not
  pass);
- **questions**, by id (`q05`), or a range in the set's order (`q07-q09`, both ends included);
- each with an optional chat (`fail:a`, `q05:b`); none means both chats;
- tokens separated by spaces or commas, their union taken (`fail:a q05 q07-q09`);
- two filters on the whole: a layer (`figures`), and one chat (the command's `CHAT=`).

A cell queued or running now is never queued twice: it is set apart with why (« running in René A »). A
token that names nothing is refused with why (« q99 not in this set »), never ignored.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from app.bench.model import SLOTS, Pending
from app.bench.score import AnswerScore, NotAnswered, Verdict
from app.db.models import BenchSlot
from app.questiongen.store import SetQuestion

Preset = Literal["all", "not_asked", "not_answered", "fail", "partial", "not_pass"]
PRESETS: tuple[Preset, ...] = ("not_answered", "fail", "partial", "not_pass", "not_asked", "all")
PRESET_LABELS: Mapping[Preset, str] = {
    "not_answered": "not answered",
    "fail": "fail",
    "partial": "partial",
    "not_pass": "not pass",
    "not_asked": "not asked",
    "all": "all",
}
Cell = tuple[str, BenchSlot]  # (question id, chat)
_SEPARATORS = re.compile(r"[\s,]+")


class SelectionError(ValueError):
    """A selection that names nothing, or something the set does not hold: said plainly (422)."""


@dataclass(frozen=True)
class CellState:
    """What a cell holds now: its latest answer's verdict by code, whether it was answered at all, and whether
    it is queued or running in this process."""

    asked: bool = False
    verdict: Verdict | None = None
    not_answered: NotAnswered | None = None
    pending: Pending | None = None


class CellRef(BaseModel):
    question: str
    slot: BenchSlot


class Skip(CellRef):
    why: str


class Resolved(BaseModel):
    cells: list[CellRef]  # in the set's order, René A before René B
    skipped: list[Skip]  # selected but not asked now, with why


def states_of(scores: Iterable[AnswerScore], pending: Mapping[Cell, Pending]) -> dict[Cell, CellState]:
    """Each cell's state from code's score of the session's latest answers (one per asked cell) and the
    runner's queue."""
    out: dict[Cell, CellState] = {
        (s.question_id, s.slot): CellState(asked=True, verdict=s.verdict, not_answered=s.not_answered)
        for s in scores
    }
    for cell, state in pending.items():
        was = out.get(cell, CellState())
        out[cell] = CellState(was.asked, was.verdict, was.not_answered, state)
    return out


def matches(preset: Preset, state: CellState) -> bool:
    """Whether a cell in that state is in the preset."""
    if preset == "all":
        return True
    if preset == "not_asked":
        return not state.asked
    if preset == "not_answered":
        return state.not_answered is not None
    if preset == "not_pass":
        return state.verdict in ("fail", "partial") or state.not_answered is not None
    return state.verdict == preset


def _preset(name: str) -> Preset | None:
    wanted = name.lower().replace("-", "_")
    return next((p for p in PRESETS if p == wanted), None)


def _slots(chat: str | None, token: str) -> tuple[BenchSlot, ...]:
    if chat is None:
        return SLOTS
    try:
        return (BenchSlot(chat.lower()),)
    except ValueError as e:
        raise SelectionError(f"{token}: the chat is a or b") from e


def _position(qid: str, ids: Sequence[str]) -> int:
    try:
        return ids.index(qid)
    except ValueError as e:
        raise SelectionError(f"{qid} not in this set") from e


def _questions(name: str, ids: Sequence[str]) -> list[str]:
    """`q05` or the range `q07-q09`, in the set's order."""
    if name in ids:
        return [name]
    if name.count("-") == 1:
        first, last = name.split("-")
        start, end = _position(first, ids), _position(last, ids)
        if start > end:
            raise SelectionError(f"{name}: the range runs backwards ({last} comes before {first})")
        return list(ids[start : end + 1])
    if any(c.isdigit() for c in name):
        raise SelectionError(f"{name} not in this set")
    raise SelectionError(f"{name}: not a question of this set nor a preset ({', '.join(PRESETS)})")


def parse(only: str, ids: Sequence[str], states: Mapping[Cell, CellState]) -> set[Cell]:
    """The cells `only` names: presets read on `states`, questions by id or range, each with an optional
    chat. Raises `SelectionError` for a token that names nothing."""
    tokens = [t for t in _SEPARATORS.split(only.strip()) if t]
    if not tokens:
        raise SelectionError("nothing selected: name a preset (fail, not_pass…) or questions (q01:a q07-q09)")
    found: set[Cell] = set()
    for token in tokens:
        name, _, chat = token.partition(":")
        slots = _slots(chat or None, token)
        if (preset := _preset(name)) is not None:
            found |= {
                (qid, slot)
                for qid in ids
                for slot in slots
                if matches(preset, states.get((qid, slot), CellState()))
            }
        else:
            found |= {(qid, slot) for qid in _questions(name, ids) for slot in slots}
    return found


def _why_pending(state: Pending, slot: BenchSlot) -> str:
    return f"{state} in René {slot.upper()}: not queued twice"


def resolve(
    only: str,
    questions: Sequence[SetQuestion],
    states: Mapping[Cell, CellState],
    layer: str | None = None,
    chat: BenchSlot | None = None,
) -> Resolved:
    """`only` on the session's cells (`parse`), kept to one layer and one chat when given, in the set's order
    (René A before René B); a cell queued or running now is set apart with why."""
    ids = [q.id for q in questions]
    if layer is not None and layer not in {q.layer for q in questions}:
        raise SelectionError(f"no layer {layer!r} in this set")
    named = parse(only, ids, states)
    kept = {q.id for q in questions if layer is None or q.layer == layer}
    cells: list[CellRef] = []
    skipped: list[Skip] = []
    for qid in ids:
        for slot in SLOTS:
            if (qid, slot) not in named or qid not in kept or (chat is not None and slot != chat):
                continue
            pending = states.get((qid, slot), CellState()).pending
            if pending is not None:
                skipped.append(Skip(question=qid, slot=slot, why=_why_pending(pending, slot)))
            else:
                cells.append(CellRef(question=qid, slot=slot))
    return Resolved(cells=cells, skipped=skipped)


def with_follows(cells: Sequence[CellRef], questions: Sequence[SetQuestion]) -> list[CellRef]:
    """For a replay in a new conversation: each cell with the questions it follows (`follows`, up its chain),
    in the same chat, the set's order, each once. Only the ones added are returned."""
    by_id = {q.id: q for q in questions}
    chosen = {(c.question, c.slot) for c in cells}
    added: set[Cell] = set()
    for c in cells:
        parent = by_id[c.question].follows if c.question in by_id else None
        while parent is not None and parent in by_id and (parent, c.slot) not in chosen | added:
            added.add((parent, c.slot))
            parent = by_id[parent].follows
    return [CellRef(question=q.id, slot=slot) for q in questions for slot in SLOTS if (q.id, slot) in added]


def summary(cells: Sequence[CellRef]) -> str:
    """« 5 turns: 2 in René A, 3 in René B »: the selection bar's words, the command's too."""
    per = {slot: sum(c.slot == slot for c in cells) for slot in SLOTS}
    said = ", ".join(f"{n} in René {slot.upper()}" for slot, n in per.items() if n)
    total = len(cells)
    return f"{total} turn{'s' * (total != 1)}" + (f": {said}" if said else "")
