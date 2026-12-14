"""Plane at a fresh start: the seed's items stay, everything else René or a person made goes.

Kept, recognised by the seed's own handle (`external_source = cadenza-seed`) **and** an id of the dataset the
release ships (`seed/world/backlog.yaml`, `seed/data/feedback.json`):
- work items: the backlog (`BL-xx`), and a seed intake ticket someone accepted (a work item now, `FB-…`);
- intake tickets: the seed's (`FB-…`), whatever their status;
- comments under a kept item: the seed's (`FB-…`).

Deleted: every other work item (René's stories and bug sheets, `po-copilot`; the simulator's and the
generator's samples; anything made in Plane by hand), every other intake ticket, every other comment under a
kept item (the comments under a deleted item go with it). Plane soft-deletes, so a deleted item's external id
is free again (`Issue.objects` skips deleted rows in Plane v1.5.1's duplicate check): René's restarted ids
(`story-1`) push cleanly.

Refused, before anything is written: a work item to delete that is the parent of a kept one (Plane deletes the
children with their parent, so the seed's item would go too). Plane's labels, states and project stay; so do
archived and draft items (Plane's API does not list them, and ingest never reads them).

Order (`clear`): intake tickets first (a pending, declined or duplicate ticket takes its work item with it; an
accepted one leaves it, a work item then), then work items (one already gone answers 404: skipped), then the
comments. Through `PlaneClient`, which waits out Plane's rate limit.
"""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from app.connectors.plane import Comment, IntakeItem, PlaneClient, WorkItem
from app.console.fresh_start import Refused
from app.seed.load import EXTERNAL_SOURCE as SEED_SOURCE

MADE_IN_PLANE = "made in Plane"  # a work item with no external source: a person made it in Plane's UI


@dataclass(frozen=True)
class SeedRefs:
    """The external ids the seed writes, from the dataset the release ships."""

    backlog: frozenset[str]  # BL-xx
    intake: frozenset[str]  # FB-…, intake tickets
    comments: frozenset[str]  # FB-…, comments under backlog items


def is_seed_work_item(item: WorkItem, seed: SeedRefs) -> bool:
    """A backlog item, or a seed intake ticket that was accepted."""
    return item.external_source == SEED_SOURCE and item.external_id in seed.backlog | seed.intake


def is_seed_ticket(ticket: IntakeItem, seed: SeedRefs) -> bool:
    detail = ticket.issue_detail
    return detail.external_source == SEED_SOURCE and detail.external_id in seed.intake


def is_seed_comment(comment: Comment, seed: SeedRefs) -> bool:
    return comment.external_source == SEED_SOURCE and comment.external_id in seed.comments


@dataclass(frozen=True)
class PlaneState:
    """What the project holds, as the API lists it: work items, intake tickets, and the comments under every
    kept item (by the item's id). `comments` is read after the selection of items (`kept_issue_ids`)."""

    project_id: str
    work_items: Sequence[WorkItem]
    intake: Sequence[IntakeItem]
    comments: Mapping[str, Sequence[Comment]] = field(default_factory=dict)


@dataclass(frozen=True)
class PlaneSelection:
    project_id: str
    kept_items: tuple[WorkItem, ...]
    deleted_items: tuple[WorkItem, ...]
    kept_tickets: tuple[IntakeItem, ...]
    deleted_tickets: tuple[IntakeItem, ...]
    kept_comments: int
    deleted_comments: tuple[Comment, ...]
    blocked: tuple[str, ...]  # why it cannot be done safely; empty when it can

    def deleted_by_source(self) -> dict[str, int]:
        """The deleted work items by who made them (`po-copilot`, `cadenza-simulation`, made in Plane…)."""
        return dict(Counter(w.external_source or MADE_IN_PLANE for w in self.deleted_items).most_common())


def kept_issue_ids(items: Iterable[WorkItem], tickets: Iterable[IntakeItem], seed: SeedRefs) -> list[str]:
    """The work items whose comments are read: the kept work items and the kept tickets' items, once each."""
    ids = [w.id for w in items if is_seed_work_item(w, seed)]
    ids += [t.issue for t in tickets if is_seed_ticket(t, seed)]
    return list(dict.fromkeys(ids))


def select(state: PlaneState, seed: SeedRefs) -> PlaneSelection:
    """What stays and what goes. Pure."""
    kept_items = tuple(w for w in state.work_items if is_seed_work_item(w, seed))
    deleted_items = tuple(w for w in state.work_items if not is_seed_work_item(w, seed))
    kept_tickets = tuple(t for t in state.intake if is_seed_ticket(t, seed))
    deleted_tickets = tuple(t for t in state.intake if not is_seed_ticket(t, seed))
    comments = [c for item_comments in state.comments.values() for c in item_comments]
    deleted_comments = tuple(c for c in comments if not is_seed_comment(c, seed))
    return PlaneSelection(
        project_id=state.project_id,
        kept_items=kept_items,
        deleted_items=deleted_items,
        kept_tickets=kept_tickets,
        deleted_tickets=deleted_tickets,
        kept_comments=len(comments) - len(deleted_comments),
        deleted_comments=deleted_comments,
        blocked=tuple(
            _parents_of_kept(deleted_items, [*kept_items, *(t.issue_detail for t in kept_tickets)])
        ),
    )


def _parents_of_kept(deleted: Collection[WorkItem], kept: Collection[WorkItem]) -> list[str]:
    going = {w.id: w for w in deleted}
    return [
        f"{_label(going[k.parent])} is the parent of the seed's {k.external_id}: deleting it would delete "
        f"{k.external_id} with it (unlink them in Plane, then run again)"
        for k in kept
        if k.parent in going
    ]


def _label(item: WorkItem) -> str:
    ref = f"{item.external_source}/{item.external_id}" if item.external_source else MADE_IN_PLANE
    return f"work item #{item.sequence_id} « {item.name[:60]} » ({ref})"


# ── Live ────────────────────────────────────────────────────────────────────────────────────────────


async def read_state(plane: PlaneClient, project_identifier: str, seed: SeedRefs) -> PlaneState | None:
    """The project's items and the comments under the kept ones; None when the project does not exist yet
    (the seed creates it)."""
    project = next((p for p in await plane.projects() if p.identifier == project_identifier), None)
    if project is None:
        return None
    items, tickets = await plane.work_items(project.id), await plane.intake_items(project.id)
    comments = {i: await plane.comments(project.id, i) for i in kept_issue_ids(items, tickets, seed)}
    return PlaneState(project_id=project.id, work_items=items, intake=tickets, comments=comments)


@dataclass(frozen=True)
class PlaneCleared:
    tickets: int
    work_items: int
    comments: int


async def clear(plane: PlaneClient, chosen: PlaneSelection) -> PlaneCleared:
    """Deletes what the selection says goes, in the safe order. `PlaneError` when Plane refuses a call;
    `Refused` while the selection is blocked."""
    if chosen.blocked:
        raise Refused("; ".join(chosen.blocked))
    project = chosen.project_id
    tickets = [await plane.delete_intake_item(project, t.issue) for t in chosen.deleted_tickets]
    items = [await plane.delete_work_item(project, w.id) for w in chosen.deleted_items]
    comments = [await plane.delete_comment(project, c.issue, c.id) for c in chosen.deleted_comments]
    return PlaneCleared(tickets=sum(tickets), work_items=sum(items), comments=sum(comments))
