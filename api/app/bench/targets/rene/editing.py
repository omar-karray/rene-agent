"""« Duplicate » and a copy's edits (TC.32, ADR-094): a new set from any set, then the owner's to change.

The owner benches a variant of a set (a question reworded, an expected figure corrected, a question added)
without touching the lead's: « Duplicate » writes a copy (provider `copy`, `copy_of` the set it came from),
and only a set that is not read-only takes edits: a question's text and its expected figures and cites, a
question added or removed, the title (`questiongen.routes`' title route). The lead's sets (golden, resolved)
refuse every edit: their sessions compare over time only while their questions stay as written.

A copy keeps what its questions need to be asked and scored as the original: its angle (the golden rules read
by it), its page, selection, follows, the recorded answers of a set taken from a thread (its recorded
session). Thread notes are cleared (they name the threads the PO asked the original's questions in).

An edited question's text is literal: the `{name.field}` markers are gone with the binding's object (the
question is now about what the owner wrote), so `question` and `text` say the same. Its expected facts are
the owner's, validated as code reads them (a figure is a number, a cite a citable type with its ids).

Pure: each function takes a set and returns a new one, or raises `EditRefused` with why in short English.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field

from app.assistant.graph.state import MAX_QUESTION_CHARS
from app.assistant.refs import OBJECT_TYPES
from app.bench.targets.rene.subjects import SetLayer
from app.core.redaction import EMAIL
from app.questiongen.store import (
    COPY_PROVIDER,
    TITLE_CHARS,
    Expected,
    QuestionSet,
    SetQuestion,
)

CUSTOM_ANGLE = "custom"  # a question the owner added: no generator angle, no golden rule


class EditRefused(ValueError):
    """An edit the set refuses, said plainly (the console shows it as is)."""


class QuestionEdit(BaseModel):
    """A question's new words and what a right answer states and cites; `expected` None keeps it."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    expected: Expected | None = None


class NewQuestion(BaseModel):
    """A question the owner adds to a copy: its words, its layer, the tools a right answer calls first (none:
    the tool is not judged), what it states and cites, the question it follows in a conversation."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    layer: SetLayer = "objects"
    tools: list[str] = Field(default_factory=list)
    expected: Expected = Field(default_factory=Expected)
    follows: str | None = None


def refusal(qs: QuestionSet) -> str | None:
    """Why the set takes no edit, or None: the lead's sets are read-only."""
    if qs.source is not None:
        return (
            f"{qs.set} is version {qs.source.version} of {qs.source.key}, resolved from the lead's file:"
            " read-only (duplicate it to edit)"
        )
    if qs.read_only:
        return f"{qs.set} is a golden set: read-only in the console (ADR-074; duplicate it to edit)"
    return None


def _editable(qs: QuestionSet) -> QuestionSet:
    if (why := refusal(qs)) is not None:
        raise EditRefused(why)
    return qs.model_copy(deep=True)


def _text(value: str) -> str:
    text = value.strip()
    if not text:
        raise EditRefused("a question needs words")
    if EMAIL.search(text):
        raise EditRefused("a set never holds an e-mail address")
    return text


def _checked(expected: Expected) -> Expected:
    """The owner's expected facts as code reads them: a figure a number (« 7.2 », « 1000 »), a cite a type an
    answer can cite with its ids (a module by its name alone)."""
    for f in expected.figures:
        try:
            Decimal(f.value)
        except InvalidOperation as e:
            raise EditRefused(f"figure « {f.label} »: {f.value!r} is not a number") from e
        if not f.label.strip():
            raise EditRefused("a figure needs a label")
    for c in expected.cites:
        if c.type not in OBJECT_TYPES:
            raise EditRefused(f"cite « {c.label} »: {c.type!r} is not a type an answer cites")
        if not c.ids and c.type != "module":
            raise EditRefused(f"cite « {c.label} »: name at least one id")
    if EMAIL.search(expected.model_dump_json()):
        raise EditRefused("a set never holds an e-mail address")
    return Expected(
        figures=[
            f.model_copy(update={"value": f"{Decimal(f.value).normalize():f}"}) for f in expected.figures
        ],
        cites=expected.cites,
        decoys=expected.decoys,
    )


def _question(qs: QuestionSet, question_id: str) -> SetQuestion:
    if (q := qs.question(question_id)) is None:
        raise KeyError(question_id)
    return q


def duplicate(qs: QuestionSet, set_id: str, created_at: datetime) -> QuestionSet:
    """A copy of any set, the owner's to edit: same questions (thread notes cleared), a new id and title."""
    title = f"Copy of {qs.title or qs.set}"[:TITLE_CHARS]
    return qs.model_copy(
        deep=True,
        update={
            "set": set_id,
            "title": title,
            "title_edited": True,
            "created_at": created_at,
            "provider": COPY_PROVIDER,
            "source": None,
            "imported_from": None,
            "copy_of": qs.set,
            "questions": [q.model_copy(update={"thread_id": None}) for q in qs.questions],
        },
    )


def edit_question(qs: QuestionSet, question_id: str, edit: QuestionEdit) -> QuestionSet:
    """The question's words (literal from now on) and, when given, its expected facts."""
    out = _editable(qs)
    q = _question(out, question_id)
    text = _text(edit.text)
    q.question = q.text = text
    if edit.expected is not None:
        q.expected = _checked(edit.expected)
    return out


def add_question(qs: QuestionSet, new: NewQuestion) -> tuple[QuestionSet, SetQuestion]:
    """A question appended to the copy, numbered after the last (`q<n>`)."""
    out = _editable(qs)
    if new.follows is not None and out.question(new.follows) is None:
        raise EditRefused(f"it follows {new.follows!r}, which is not a question of the set")
    taken = {q.id for q in out.questions}
    number = len(out.questions) + 1
    while f"q{number:02d}" in taken:
        number += 1
    text = _text(new.text)
    added = SetQuestion(
        id=f"q{number:02d}",
        layer=new.layer,
        question=text,
        bind={},
        tools=new.tools,
        angle=CUSTOM_ANGLE,
        text=text,
        expected=_checked(new.expected),
        refs=[],
        conversation=new.follows is not None,
        follows=new.follows,
        tool_check=bool(new.tools),
    )
    out.questions.append(added)
    return out, added


def remove_question(qs: QuestionSet, question_id: str) -> QuestionSet:
    """The question taken out; refused when another follows it (it would follow nothing), or when it is the
    last one (a set holds at least one question)."""
    out = _editable(qs)
    q = _question(out, question_id)
    if followers := [x.id for x in out.questions if x.follows == q.id]:
        raise EditRefused(f"{', '.join(followers)} follow {q.id}: remove them first")
    if len(out.questions) == 1:
        raise EditRefused("a set holds at least one question")
    out.questions = [x for x in out.questions if x.id != q.id]
    return out
