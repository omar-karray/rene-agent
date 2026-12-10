"""The bodies of rev 2's operations (ADR-117, plan §3c), fixed by layer 1's contract before their logic.

`POST /changes` and `/changes/preview` take one typed body per operation (`ops.OperationBody`, told apart by
`operation`), so the API document lists every action with its exact fields from the start, and the parallel
builders of layer 1 share one shape for the cards, René's tools and the pages. Each model here is the `Args`
of an operation whose module does not exist yet (`ops.PENDING`): the change that builds `release` moves
`ReleaseArgs` into `ops/release.py` as its `Args`, and the API answers 501 for it until then.

The fields follow the plan, each with the lane that asked for it:
- an operation that creates a row carries the id reserved when it was proposed, as `create` does for its
  request (`create_theme`'s theme, `add_need`'s need, `split_need`'s second need), so the card, the log and
  « Annuler » name it (`TH-t`, `BES-n`) before it exists;
- the PO's choices are values the code validates (`release`'s « Plus tard » / « Sans suite »), never the
  model's;
- what code computes (centroids, vectors, user problems, run ids, the quotes joined by `merge_needs`, the
  needs' kind under `reclassify`) is never a field.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.reading.schema import MAX_QUOTES, STATEMENT_MAX, STATEMENT_MIN
from app.changes.ops.base import OperationArgs
from app.domain.changes import MAX_CHARS
from app.domain.vocabulary import BugStatus, NeedAside, NeedKind, Severity

# A need's sentence and quotes, as the reading writes them (`analysis/reading/schema.py`): the PO's own
# follow the same bounds. Each quote must also be verbatim in the feedback: the operation checks it
# (`not_verbatim`), the body cannot.
Statement = Annotated[str, Field(min_length=STATEMENT_MIN, max_length=STATEMENT_MAX)]
Quote = Annotated[str, Field(min_length=1)]
Quotes = Annotated[tuple[Quote, ...], Field(min_length=1, max_length=MAX_QUOTES)]
Note = Annotated[str, Field(min_length=1, max_length=1000)]  # the PO's reason, kept in the history


# ── Feedback (L4.3, L4.7) ──────────────────────────────────────────────────────────────────────────────


class ExcludeArgs(OperationArgs):
    """« Sors FB-n » : the whole feedback taken out of the analysis (`feedback.excluded_at`)."""

    operation: Literal["exclude"] = "exclude"
    feedback: int


class IncludeArgs(OperationArgs):
    """« Remets FB-n » : the feedback back into the analysis."""

    operation: Literal["include"] = "include"
    feedback: int


# ── Needs (L4.6, LN.2) ─────────────────────────────────────────────────────────────────────────────────


class ReleaseArgs(OperationArgs):
    """A need out of its request, open again: « Plus tard » (`later`) or « Sans suite » (`excluded`), the
    PO's choice at the click (L4.6)."""

    operation: Literal["release"] = "release"
    need: int
    choice: NeedAside


class EditNeedArgs(OperationArgs):
    """The PO's own sentence for a need (`po_statement`; René's is kept) and / or its kind (LN.2)."""

    operation: Literal["edit_need"] = "edit_need"
    need: int
    statement: Statement | None = None
    kind: NeedKind | None = None

    @model_validator(mode="after")
    def _changes_something(self) -> Self:
        if self.statement is None and self.kind is None:
            raise ValueError("edit_need changes the statement, the kind or both")
        return self


class NeedPart(BaseModel):
    """One of the two needs a split leaves: a sentence and its share of the quotes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    statement: Statement
    quotes: Quotes


class SplitNeedArgs(OperationArgs):
    """One need becomes two (LN.2): the first part stays on the need (its key), the second is a new need
    with the id reserved when it was proposed. Both keep the need's feedback and kind."""

    operation: Literal["split_need"] = "split_need"
    need: int
    new_need: int
    parts: tuple[NeedPart, NeedPart]


class MergeNeedsArgs(OperationArgs):
    """Two needs of the same feedback become one (LN.2): `absorbed` disappears, `into` keeps its key, the
    quotes joined by code under one statement."""

    operation: Literal["merge_needs"] = "merge_needs"
    absorbed: int
    into: int
    statement: Statement


class AddNeedArgs(OperationArgs):
    """A need René missed (LN.2), with its id reserved when proposed; it starts open (`origin` `po`)."""

    operation: Literal["add_need"] = "add_need"
    need: int
    feedback: int
    kind: NeedKind
    statement: Statement
    quotes: Quotes


class DeleteNeedArgs(OperationArgs):
    """« Ce besoin n'existe pas » (LN.2): the row deleted, kept whole in the log for « Annuler »."""

    operation: Literal["delete_need"] = "delete_need"
    need: int


# ── Themes (LT.1) ──────────────────────────────────────────────────────────────────────────────────────


class CreateThemeArgs(OperationArgs):
    """A new theme from the requests the PO names, never empty; its id reserved when proposed. The model
    gives the label and at most a sentence; code fills the rest."""

    operation: Literal["create_theme"] = "create_theme"
    theme: int
    label: str = Field(min_length=1, max_length=MAX_CHARS["theme"])
    summary: str | None = Field(default=None, max_length=400)  # the run's theme summary bound
    requests: tuple[int, ...] = Field(min_length=1)


class MergeThemeArgs(OperationArgs):
    """The absorbed theme's requests join the kept one; the absorbed row is deleted."""

    operation: Literal["merge_theme"] = "merge_theme"
    absorbed: int
    into: int


class DeleteThemeArgs(OperationArgs):
    """An empty theme deleted (`not_empty` otherwise: René proposes the merge)."""

    operation: Literal["delete_theme"] = "delete_theme"
    theme: int


# ── Bugs (LB.1) ────────────────────────────────────────────────────────────────────────────────────────


class BugStatusArgs(OperationArgs):
    """« À trier » · « À corriger » · « Ne sera pas corrigé », the last with her reason."""

    operation: Literal["bug_status"] = "bug_status"
    request: int
    status: BugStatus
    note: Note | None = None

    @model_validator(mode="after")
    def _reason_for_wont_fix(self) -> Self:
        if self.status == "wont_fix" and self.note is None:
            raise ValueError("« ne sera pas corrigé » takes the PO's reason (note)")
        return self


class BugSeverityArgs(OperationArgs):
    """The PO's severity over code's triage, with her note; `severity` null lifts it (code's again)."""

    operation: Literal["bug_severity"] = "bug_severity"
    request: int
    severity: Severity | None
    note: Note | None = None

    @model_validator(mode="after")
    def _note_with_severity(self) -> Self:
        if self.severity is None and self.note is not None:
            raise ValueError("a note goes with a severity (`request.po_severity_note`)")
        return self


class ReclassifyArgs(OperationArgs):
    """« Ce n'est pas un bug », or the reverse: the request's kind, its needs' kind following."""

    operation: Literal["reclassify"] = "reclassify"
    request: int
    kind: NeedKind


REV2_BODIES: tuple[type[OperationArgs], ...] = (
    ExcludeArgs,
    IncludeArgs,
    ReleaseArgs,
    EditNeedArgs,
    SplitNeedArgs,
    MergeNeedsArgs,
    AddNeedArgs,
    DeleteNeedArgs,
    CreateThemeArgs,
    MergeThemeArgs,
    DeleteThemeArgs,
    BugStatusArgs,
    BugSeverityArgs,
    ReclassifyArgs,
)
