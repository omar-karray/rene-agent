"""What the need operations share (rev 2, ADR-113, ADR-118): how the log keeps a need and a line names it, the
PO's choice for a need set aside, and the check that a quote copies the customer's words. Pure.

A helper module (its name starts with `_`): not an operation (`ops/__init__.py`).
"""

from collections.abc import Sequence
from typing import Any

from app.analysis.reading.check import grounded
from app.domain.changes import FeedbackState, NeedNamed, NeedState, OperationRefused
from app.domain.keys import format_key
from app.domain.vocabulary import NeedAside

NEED = "need"  # the key under which an entry keeps the need it changed (as `place` does)


def aside(choice: NeedAside) -> dict[str, bool]:
    """A need set aside as the PO chose, as `SetNeeds` writes it and a need's facts read it."""
    return {"excluded": choice == "excluded", "later": choice == "later"}


def kept_need(need: NeedState) -> dict[str, Any]:
    """What an entry keeps of a need: its id, its feedback, its sentence as shown then, where it was."""
    return {
        "id": need.id,
        "feedback_id": need.feedback_id,
        "statement": need.shown,
        "request": need.request_id,
        "excluded": need.excluded,
        "later": need.later,
        "kind": need.kind,
    }


def need_named(kept: dict[str, Any]) -> NeedNamed:
    """A need as a line names it, from what an entry kept."""
    return NeedNamed(
        id=int(kept["id"]),
        feedback_key=format_key("feedback", int(kept["feedback_id"])),
        statement=str(kept["statement"]),
        kind=kept.get("kind"),
    )


def verbatim(quotes: Sequence[str], feedback: FeedbackState) -> tuple[str, ...]:
    """Each quote as the customer's own span (`analysis/reading/check.grounded`: the reading's own check),
    without repeats; `not_verbatim` when one copies nothing of the feedback."""
    spans: list[str] = []
    for quote in quotes:
        span = grounded(quote, feedback.text)
        if span is None:
            raise OperationRefused("not_verbatim", f"« {quote[:60]} » is not in {feedback.key}'s words")
        spans.append(span)
    return tuple(dict.fromkeys(spans))
