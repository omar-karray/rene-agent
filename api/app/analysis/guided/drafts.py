"""A placement → the proposals the PO decides, in order, pure (no I/O, no model).

A placement says where one feedback's open needs go (`analysis/requests/place.py`). Each move it would write
becomes one proposal, so the PO decides each on its own:

- a need that joins a saved request: P6a's `place` (`changes/ops/place.py`), one per need, by request, then
  by need;
- a new request René wrote: P7's `create` (`changes/ops/create.py`), its needs together, in writing order. Its
  description and its needs' words are shown on the card (`annex`), with who wrote it (`generated_by`: the
  step's run, provider and model): the description is René's text, and the PO accepts the request with it.

A draft is JSON in the graph's state (the checkpointer keeps it across a stop), and becomes a proposal only
when its turn comes (`graph.propose_placement`): a session stopped and abandoned leaves no proposal waiting
for nothing but the one on screen.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.analysis.requests.model import OpenNeed, WrittenRequest
from app.analysis.requests.place import Placement
from app.changes.ops.place import PlaceArgs
from app.changes.service import NewRequest
from app.domain.keys import format_key
from app.screens.provenance import GeneratedBy


class Draft(BaseModel):
    """One proposal to make: a need into a saved request (`place`), or a request René wrote (`create`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    operation: Literal["place", "create"]
    place: PlaceArgs | None = None
    new: NewRequest | None = None
    annex: dict[str, Any] | None = None  # what the card shows beside the diff (a new request's description)

    @property
    def need_ids(self) -> list[int]:
        """The needs this proposal would place (« Passer » keeps them « plus tard »)."""
        if self.place is not None:
            return [self.place.need]
        return list(self.new.needs) if self.new is not None else []


def need_line(need: OpenNeed) -> dict[str, Any]:
    """A need as the card lists it: its id, the feedback it was read in (FB-382), René's words."""
    return {
        "id": need.id,
        "feedback_key": format_key("feedback", need.feedback_id),
        "statement": need.statement,
    }


def _create(request: WrittenRequest, needs: dict[int, OpenNeed], written_by: GeneratedBy) -> Draft:
    new = NewRequest(
        kind=request.kind,
        title=request.title,
        description=request.description,
        needs=request.need_ids,
        run=written_by.run_id,
    )
    annex = {
        "description": request.description,
        "needs": [need_line(needs[i]) for i in request.need_ids],
        "recovered": request.recovered,  # code completed it after the model's retry failed
        "generated_by": written_by.model_dump(mode="json"),
    }
    return Draft(operation="create", new=new, annex=annex)


def drafts_of(placement: Placement, written_by: GeneratedBy) -> list[Draft]:
    """The proposals of a placement: the joins first (by request, then by need), then the new requests
    (`written_by`: the run, provider and model that wrote them)."""
    needs = {n.id: n for n in placement.needs}
    joins = [
        Draft(operation="place", place=PlaceArgs(need=need_id, request=request_id))
        for request_id, need_ids in sorted(placement.joins.items())
        for need_id in need_ids
    ]
    return joins + [_create(r, needs, written_by) for r in placement.writing.written]
