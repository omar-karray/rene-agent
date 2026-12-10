"""One selection of a session's questions (TC.34 part 1): which ones a relaunch asks again. Pure.

The session's page (its « Select » menu, its syntax field) and the command (`make eval-assistant SESSION=<id>
ONLY=…`) say what to ask again in the same words, and this module alone turns them into questions, so the two
never disagree:

- **presets**, on code's score of the session's latest answers (`score.py`): `all`, `not_asked` (no attempt),
  `not_answered` (the turn never got its chance: the provider, a timeout, a stop, the bench lost it; ADR-096),
  `fail`, `partial`, `not_pass` (fail, partial or not answered: every asked turn that did not pass);
- **questions**, by id (`q05`), or a range in the set's order (`q07-q09`, both ends included);
- tokens separated by spaces or commas, their union taken (`fail q05 q07-q09`);
- one filter on the whole: a layer (`figures`).

A question queued or running now is never queued twice: it is set apart with why. A token that names nothing
is refused with why (« q99 not in this set »), never ignored. A session is one model (ADR-120): a selection
names questions, never a chat.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from app.bench.model import Pending
from app.bench.score import AnswerScore, NotAnswered
from app.bench.target import Verdict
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
_SEPARATORS = re.compile(r"[\s,]+")


class SelectionError(ValueError):
    """A selection that names nothing, or something the set does not hold: said plainly (422)."""


@dataclass(frozen=True)
class QuestionState:
    """What a question holds now: its latest answer's verdict by code, whether it was answered at all, and
    whether it is queued or running in this process."""

    asked: bool = False
    verdict: Verdict | None = None
    not_answered: NotAnswered | None = None
    pending: Pending | None = None


class Skip(BaseModel):
    question: str
    why: str


class Resolved(BaseModel):
    questions: list[str]  # in the set's order
    skipped: list[Skip]  # selected but not asked now, with why


def states_of(scores: Iterable[AnswerScore], pending: Mapping[str, Pending]) -> dict[str, QuestionState]:
    """Each question's state from code's score of the session's latest answers and the runner's queue."""
    out = {s.question_id: QuestionState(True, s.verdict, s.not_answered) for s in scores}
    for qid, state in pending.items():
        was = out.get(qid, QuestionState())
        out[qid] = QuestionState(was.asked, was.verdict, was.not_answered, state)
    return out


def matches(preset: Preset, state: QuestionState) -> bool:
    """Whether a question in that state is in the preset."""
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


def parse(only: str, ids: Sequence[str], states: Mapping[str, QuestionState]) -> set[str]:
    """The questions `only` names: presets read on `states`, questions by id or range. Raises
    `SelectionError` for a token that names nothing."""
    tokens = [t for t in _SEPARATORS.split(only.strip()) if t]
    if not tokens:
        raise SelectionError("nothing selected: name a preset (fail, not_pass…) or questions (q01 q07-q09)")
    found: set[str] = set()
    for token in tokens:
        if (preset := _preset(token)) is not None:
            found |= {qid for qid in ids if matches(preset, states.get(qid, QuestionState()))}
        else:
            found |= set(_questions(token, ids))
    return found


def resolve(
    only: str,
    questions: Sequence[SetQuestion],
    states: Mapping[str, QuestionState],
    layer: str | None = None,
) -> Resolved:
    """`only` on the session's questions (`parse`), kept to one layer when given, in the set's order; a
    question queued or running now is set apart with why."""
    ids = [q.id for q in questions]
    if layer is not None and layer not in {q.layer for q in questions}:
        raise SelectionError(f"no layer {layer!r} in this set")
    named = parse(only, ids, states)
    kept = [q.id for q in questions if q.id in named and (layer is None or q.layer == layer)]
    chosen: list[str] = []
    skipped: list[Skip] = []
    for qid in kept:
        pending = states.get(qid, QuestionState()).pending
        if pending is not None:
            skipped.append(Skip(question=qid, why=f"{pending}: not queued twice"))
        else:
            chosen.append(qid)
    return Resolved(questions=chosen, skipped=skipped)


def with_follows(chosen: Sequence[str], questions: Sequence[SetQuestion]) -> list[str]:
    """For a replay in a new conversation: the questions the chosen ones follow (`follows`, up each chain),
    in the set's order, each once. Only the ones added are returned."""
    by_id = {q.id: q for q in questions}
    picked = set(chosen)
    added: set[str] = set()
    for qid in chosen:
        parent = by_id[qid].follows if qid in by_id else None
        while parent is not None and parent in by_id and parent not in picked | added:
            added.add(parent)
            parent = by_id[parent].follows
    return [q.id for q in questions if q.id in added]
