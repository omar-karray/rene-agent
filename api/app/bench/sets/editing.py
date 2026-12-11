"""A set edited whole (owner, 2026-12-11: « Edit set » saves once): its title, its questions as the PO left
them (words, fields, order, some removed, some added), checked as one, then written in one step.

What the format says of an edit, whatever the target:

- a question's text edited is literal from then on: its `question` (the template with `{name.field}` markers)
  becomes the text, the markers gone with the object they named;
- a figure the PO expects is a number (`7.2`, `1000`), written as code writes one; a figure and a cite need a
  label;
- a set holds at least one question, each id once; a question follows one asked before it in the set;
- a set never holds an e-mail address;
- a set from a conversation keeps its questions (they are its messages, its recorded answers tied to them):
  its title and its folder only.

Then the target's words (`BenchTarget.check_set`: its layers, its cite types…). The lead's sets refuse every
edit before this (`model.refusal`). Pure: each function takes a set and returns a new one, or raises
`EditRefused` with why in short English.
"""

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.bench.sets.model import TITLE_CHARS, Expected, QuestionSet, SetQuestion, clean_title, refusal
from app.core.redaction import EMAIL

SetCheck = Callable[[Mapping[str, Any]], Sequence[str]]


class EditRefused(ValueError):
    """An edit the set refuses, said plainly (the console shows it as is)."""


class SetEdit(BaseModel):
    """A set as « Edit set » saves it: the title (None: named by its id), every question in its new order,
    the folder it goes to (None: none)."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    questions: list[SetQuestion] = Field(min_length=1)
    folder: str | None = None


def _expected(expected: Expected, where: str) -> Expected:
    for f in expected.figures:
        if not f.label.strip():
            raise EditRefused(f"{where}: a figure needs a label")
        try:
            value = Decimal(f.value)
        except InvalidOperation as e:
            raise EditRefused(f"{where}: figure « {f.label} »: {f.value!r} is not a number") from e
        if not value.is_finite():
            raise EditRefused(f"{where}: figure « {f.label} »: {f.value!r} is not a number")
    if any(not c.label.strip() for c in expected.cites):
        raise EditRefused(f"{where}: a cite needs a label")
    return expected.model_copy(
        update={
            "figures": [
                f.model_copy(update={"value": f"{Decimal(f.value).normalize():f}"}) for f in expected.figures
            ]
        }
    )


def _questions(current: QuestionSet, edited: Sequence[SetQuestion]) -> list[SetQuestion]:
    if twice := sorted(i for i, n in Counter(q.id for q in edited).items() if n > 1):
        raise EditRefused(f"two questions share an id ({', '.join(twice)})")
    out: list[SetQuestion] = []
    for q in edited:
        text = q.text.strip()
        if not text:
            raise EditRefused(f"{q.id}: a question needs words")
        before = current.question(q.id)
        update: dict[str, Any] = {"text": text, "expected": _expected(q.expected, q.id)}
        if before is None or before.text != text:  # literal from now on: the markers are gone
            update["question"] = text
            update["recorded"] = None  # a conversation's answer answered the words it had, not these
        if q.follows is not None and q.follows not in {x.id for x in out}:
            raise EditRefused(f"{q.id} follows {q.follows}, which is not a question asked before it")
        out.append(q.model_copy(update=update))
    return out


def edited_set(
    current: QuestionSet, edit: SetEdit, check: SetCheck | None = None, *, draft: bool = False
) -> QuestionSet:
    """The set as the PO saves it, checked by the format and then by the target's words. A draft (`drafts.py`)
    is still the PO's to shape, a conversation's too: its questions may be edited, moved or removed before it
    is first written; a question whose words change loses the answer the conversation recorded for it."""
    if (why := refusal(current)) is not None:
        raise EditRefused(why)
    title = clean_title(edit.title)
    if title is not None and len(title) > TITLE_CHARS:
        raise EditRefused(f"a set's title holds at most {TITLE_CHARS} characters")
    out = current.model_copy(deep=True)
    if title != current.title:
        out.title, out.title_edited = title, True
    if current.from_thread is not None and not draft:
        if [q.model_dump() for q in edit.questions] != [q.model_dump() for q in current.questions]:
            raise EditRefused(
                "a set from a conversation keeps its questions (its messages): rename or move it"
            )
        return out
    out.questions = _questions(current, edit.questions)
    data = out.model_dump(mode="json")
    if EMAIL.search(str(data["questions"])):
        raise EditRefused("a set never holds an e-mail address")
    if check is not None and (problems := list(check(data))):
        raise EditRefused("; ".join(problems[:5]))
    return out


def remove_question(qs: QuestionSet, question_id: str) -> QuestionSet:
    """The question taken out; `KeyError` when there is none; refused when another follows it (it would
    follow nothing), or when it is the last one (a set holds at least one question)."""
    if (why := refusal(qs)) is not None:
        raise EditRefused(why)
    if (q := qs.question(question_id)) is None:
        raise KeyError(question_id)
    if followers := [x.id for x in qs.questions if x.follows == q.id]:
        raise EditRefused(f"{', '.join(followers)} follow {q.id}: remove them first")
    if len(qs.questions) == 1:
        raise EditRefused("a set holds at least one question")
    out = qs.model_copy(deep=True)
    out.questions = [x for x in out.questions if x.id != q.id]
    return out
