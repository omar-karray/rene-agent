"""Where some open needs belong, computed, not saved: the requests stage scoped to the needs named (P7, G8).

The guided analysis (`app/analysis/guided/`) places one feedback's needs at a time and asks the PO before any
write; the automated run (`graphs/plan_requests.py`) places every open need and saves at once. Both go through
the same pure functions, so the PO is shown exactly what the automated run would have done
(`tests/analysis/requests/test_place.py` holds the two equal on the same needs):

1. `group.attach`: a need joins the saved request of its kind that clustering would have merged it into;
2. `group.new_groups`: the needs left, grouped per kind;
3. `write.write_requests`: one model call per group, the partition checked by code; a group of flagged needs
   only makes no request (rule 11), the needs stay open.

Backlog matching is not part of a placement: a request the PO creates is saved unchecked, and the next
automated run matches it, as it does every request saved while Plane was down.
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field

from app.analysis.requests.group import ATTACH_SIMILARITY, NEED_DISTANCE, attach, new_groups
from app.analysis.requests.model import NeedGroup, OpenNeed, WrittenRequest
from app.analysis.requests.store import RequestStore, SavedRequest
from app.analysis.requests.write import Writing, write_requests
from app.core.llm import LLMRouter
from app.core.model_io import UNWATCHED, CallReport, Watch


@dataclass(frozen=True)
class Placement:
    """Where the needs go: into saved requests (`joins`), into new requests written by the model (`writing`).
    `needs`: the open needs that were placed, by id (a named need that is not open is not among them)."""

    needs: tuple[OpenNeed, ...] = ()
    joins: dict[int, tuple[int, ...]] = field(default_factory=dict)  # saved request id → need ids, by id
    writing: Writing = field(default_factory=Writing)

    @property
    def stopped(self) -> str | None:
        """The provider became unreachable while writing: the groups not written stay open."""
        return self.writing.stopped


async def placement_of(
    router: LLMRouter,
    needs: Sequence[OpenNeed],
    saved: Sequence[SavedRequest],
    *,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[NeedGroup, tuple[WrittenRequest, ...]] = UNWATCHED,
) -> Placement:
    """Attach, group what is left, write the new groups: the automated run's three steps on these needs;
    `watch` is told each group written."""
    attachment = attach(needs, saved, similarity=ATTACH_SIMILARITY)
    groups = new_groups(attachment.left, distance=NEED_DISTANCE)
    taken = [s.title for s in saved]
    writing = await write_requests(router, groups, taken_titles=taken, on_call=on_call, watch=watch)
    return Placement(needs=tuple(sorted(needs, key=lambda n: n.id)), joins=attachment.joins, writing=writing)


async def place(
    store: RequestStore,
    router: LLMRouter,
    need_ids: Collection[int],
    *,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[NeedGroup, tuple[WrittenRequest, ...]] = UNWATCHED,
) -> Placement:
    """The open needs among `need_ids`, placed against every saved request. Nothing is saved: the caller
    proposes the result to the PO (`guided/graph.py`). No id: nothing to place, no model call."""
    if not need_ids:
        return Placement()
    needs = await store.open_needs(need_ids)
    if not needs:
        return Placement()
    return await placement_of(router, needs, await store.saved_requests(), on_call=on_call, watch=watch)
