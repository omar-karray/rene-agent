"""A bug sheet as René keeps it, from the draft to the Plane work item (plan LB.2, ADR-123). Pure.

The sheet is the payload of a `story` row of kind `bug` (0029, LB.8): the story store's table, reviewed on
the story graph's pattern. The model writes the words: the title, the impact, the steps to reproduce (each
one grounded in a customer's **exact** words, checked verbatim by code), the expected and the actual
behaviour, the module. Code writes the facts, never the model: the severity triage computed when the sheet
was drafted, the reporting accounts, and the evidence (feedback ids and the needs cited, rule 5).

The PO edits the words (`SheetEdit`): every text, the steps kept, dropped or reordered; a step's quote stays
one the draft grounded (a customer's words are never rewritten), and the facts stay code's (`with_edit`).
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from app.domain.vocabulary import Severity
from app.stories.model import NeedRef

MAX_STEPS = 6  # more steps than a team reads before trying: the sheet is too wide, or two bugs
TITLE = Field(min_length=5, max_length=120)
IMPACT = Field(min_length=5, max_length=400)
BEHAVIOUR = Field(min_length=3, max_length=300)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class BugStep(_Frozen):
    """One step to reproduce: what the user does (René's words), and the customer's words it rests on."""

    action: str = Field(min_length=3, max_length=200)
    quote: str = Field(min_length=3, max_length=400)  # verbatim, a span of one of the need's quotes
    feedback_id: int  # whose words: the cited need's feedback, by code


class BugSheet(_Frozen):
    title: str = TITLE
    impact: str = IMPACT
    steps: tuple[BugStep, ...] = Field(min_length=1, max_length=MAX_STEPS)
    expected: str = BEHAVIOUR
    actual: str = BEHAVIOUR
    module: str | None = None  # a canon module id, checked by code
    # Code's, never the model's (rule 1, rule 5):
    severity: Severity  # the triage when the sheet was drafted (`prioritization/rules/triage.py`)
    accounts: tuple[str, ...] = ()  # the reporting accounts (ACC-nn), sorted
    evidence_ids: tuple[int, ...] = Field(min_length=1)  # the feedback the steps quote, sorted
    evidence_needs: tuple[NeedRef, ...] = ()  # the needs cited, in the order cited


CODE_FIELDS = ("severity", "accounts", "evidence_ids", "evidence_needs")


class EditedStep(_Frozen):
    action: str = Field(min_length=3, max_length=200)
    quote: str = Field(min_length=3, max_length=400)
    feedback_id: int


class SheetEdit(_Frozen):
    """The PO's words, sent with « Enregistrer » or with the approval: the texts and the steps."""

    title: str = TITLE
    impact: str = IMPACT
    steps: tuple[EditedStep, ...] = Field(min_length=1, max_length=MAX_STEPS)
    expected: str = BEHAVIOUR
    actual: str = BEHAVIOUR
    module: str | None = None


class EditRefused(ValueError):
    """The PO's edit rewrites a customer's words or names a module the product does not have."""


def with_edit(sheet: BugSheet, edit: SheetEdit, modules: Sequence[str]) -> BugSheet:
    """The PO's words on code's facts. A step keeps a quote the draft grounded, with its feedback; a module is
    one of the canon's, or none. `EditRefused` otherwise (the API's 422)."""
    grounded = {(step.quote, step.feedback_id) for step in sheet.steps}
    for step in edit.steps:
        if (step.quote, step.feedback_id) not in grounded:
            raise EditRefused(
                "a step's quote is a customer's exact words, kept as drafted: drop the step rather than "
                "rewrite the quote"
            )
    if edit.module is not None and edit.module not in modules:
        raise EditRefused(f"unknown module {edit.module!r}")
    kept = {name: getattr(sheet, name) for name in CODE_FIELDS}
    steps = tuple(BugStep.model_validate(step.model_dump()) for step in edit.steps)
    return BugSheet.model_validate(edit.model_dump() | {"steps": steps} | kept)
