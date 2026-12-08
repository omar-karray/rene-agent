"""Overrides as the PO and René make them (V3; review D9): a thin layer over the change log, one path for the
screen, the chat and `/changes`.

An override is the change log's `reprioritize` operation (`app/changes/ops/reprioritize.py`), applied and
undone by `changes.service.Changes` like a rename: its checks, its PO `score` row and its `change_log` entry
with the inverse, in one transaction. This service adds only what needs the whole plan, and the
prioritization-shaped views:

- `apply`: the screen's « Appliquer » (`POST /changes` does the same with `{operation: "reprioritize", …}`):
  actor `po`, via `screen`. A bug, or a request that does not exist, answers `NotAFeature`.
- `undo`: the entry's inverse, as a new entry (`undoes_id`); refused when a later entry changed the request's
  override since (`UndoRefused("changed_since")`) or it was undone already, as every undo is.
- `history`: the request's override entries, newest first, each saying whether « Annuler » applies.
- `propose`: René's `propose_priority`. Code computes what the override would move in the plan
  (`ranking.compare`, nothing written) and writes a `change_proposal` with that annex (`Changes.propose`);
  the chat's thread then waits at the changes graph's `interrupt()`, and only the PO's decision
  (`POST /proposals/{id}/decision`, or a typed « oui ») applies it (hard rule 4's pattern). René's
  `override` names only what he proposes to change: its None fields keep the request's current values.
"""

from collections.abc import Sequence
from typing import Any

from app.changes.ops.reprioritize import ReprioritizeArgs
from app.changes.service import Changes, ChangeView, ProposalView
from app.domain.changes import OperationRefused, Target, TargetNotFound
from app.domain.vocabulary import ChangeVia
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.overrides.model import Override
from app.prioritization.views import ChangeInput, MoveView, OverrideEntryView, PriorityProposalView

OPERATION = "reprioritize"


class NotAFeature(ValueError):
    """The request is a bug (its lane is severity) or does not exist."""


def entry_view(view: ChangeView) -> OverrideEntryView:
    """A `reprioritize` entry as the prioritization views show it. An undo's detail tells the change it undid
    (the change log's convention): its own `before` → `after` is that change reversed."""
    detail = view.detail
    if detail.override_before is None or detail.override_after is None:
        raise ValueError(f"change {view.id} is not a reprioritize entry")
    before, after = detail.override_before, detail.override_after
    if view.undoes_id is not None:
        before, after = after, before
    return OverrideEntryView(
        id=view.id,
        at=view.at,
        actor=view.actor,
        via=view.via,
        request_id=view.target.id,
        key=view.target.key,
        before=before,
        after=after,
        proposal_id=view.proposal_id,
        thread_id=view.thread_id,
        undoes_id=view.undoes_id,
        undone_by=view.undone_by,
        undo=view.undo,
    )


def priority_proposal_view(view: ProposalView) -> PriorityProposalView:
    """René's reprioritize proposal as its card shows it: the diff, and the moves code computed when he
    proposed (the proposal's annex)."""
    detail, annex = view.detail, view.annex or {}
    if detail.override_before is None or detail.override_after is None or detail.subject is None:
        raise ValueError(f"proposal {view.id} is not a reprioritize proposal")
    return PriorityProposalView(
        id=view.id,
        status=view.status,
        request_id=view.target.id,
        key=view.target.key,
        title=detail.subject.title,
        before=detail.override_before,
        after=detail.override_after,
        note=str(annex.get("note", "")),
        moves=[MoveView.model_validate(m) for m in annex.get("moves", [])],
        cut_line_before=int(annex.get("cut_line_before", 0)),
        cut_line_after=int(annex.get("cut_line_after", 0)),
        entry_id=view.entry_id,
        thread_id=view.thread_id,
        created_at=view.created_at,
        decided_at=view.decided_at,
    )


class Overrides:
    def __init__(self, changes: Changes, context: PrioritizationContext) -> None:
        self._changes = changes
        self._context = context

    async def apply(self, request_id: int, override: Override) -> OverrideEntryView:
        """The request's new override state (the whole state: None fields are not overridden), applied at
        once and logged with its inverse (actor `po`, via `screen`). Raises `NotAFeature`, and
        `OperationRefused("same_priority")` when it is the current state."""
        try:
            view = await self._changes.apply_now(ReprioritizeArgs(request=request_id, override=override))
        except TargetNotFound as e:
            raise NotAFeature(str(e)) from e
        except OperationRefused as e:
            if e.reason == "is_bug":
                raise NotAFeature(str(e)) from e
            raise
        return entry_view(view)

    async def undo(self, entry_id: int, *, via: ChangeVia = "screen") -> OverrideEntryView:
        """The entry's inverse, as a new entry. Raises `EntryNotFound`, `UndoRefused`."""
        return entry_view(await self._changes.undo(entry_id, via=via))

    async def history(self, request_id: int) -> Sequence[OverrideEntryView]:
        """The request's override entries, newest first, each with whether it can be undone now."""
        views = await self._changes.history(Target("request", request_id))
        return [entry_view(v) for v in views if v.operation == OPERATION]

    async def propose(
        self, request_id: int, override: Override, note: str, *, thread_id: str | None = None
    ) -> PriorityProposalView:
        """René's proposal, with its code-computed moves, waiting for the PO. `override`'s None fields keep
        the request's current values; `note` (René's reason) becomes the override's note once applied.
        Raises `NotAFeature`, `OperationRefused("same_priority")`."""
        current = (await self._context.overrides.current()).get(request_id, Override())
        change = ChangeInput(
            request_id=request_id,
            impact_level=override.impact_level,
            effort_points=override.effort_points,
            moscow=override.moscow,
            sprint=override.sprint,
        )
        # validated again (a copy is not): the note keeps the column's limit
        after = Override.model_validate(ranking.merged(current, change).model_dump() | {"note": note})
        before_plan, after_plan, moves = await ranking.compare(self._context, {request_id: after})
        annex: dict[str, Any] = {
            "note": note,
            "moves": [m.model_dump(mode="json") for m in moves],
            "cut_line_before": before_plan.cut_line,
            "cut_line_after": after_plan.cut_line,
        }
        try:
            view = await self._changes.propose(
                ReprioritizeArgs(request=request_id, override=after), thread_id=thread_id, annex=annex
            )
        except TargetNotFound as e:
            raise NotAFeature(str(e)) from e
        except OperationRefused as e:
            if e.reason == "is_bug":
                raise NotAFeature(str(e)) from e
            raise
        return priority_proposal_view(view)
