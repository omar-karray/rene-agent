"""A sent bug's life, read back from Plane (plan LB.4, LB.6, ADR-123), and what it means for the plan.

- **Its life** (`domain.bugs.bug_life`, pure): `sent` while its work item is open, `fixed` once the item is in
  Plane's `completed` group, `reopened` when a customer report arrived after the fix (set by code, never
  stored: read again at each look). The item comes from the backlog mirror (`backlog/snapshot.py`, read-only,
  cached a minute); the reports are triage's own (`facts.BugFacts.reported_at`).
- **Closing the loop** (LB.6): once fixed, the reporting accounts (`facts.BugFacts.accounts`) are listed for
  the PO to tell; René drafts no reply to customers (not in rev 2).
- **The plan** (`fixed_requests`): a fixed bug leaves the plan's bug lane; a reopened one is back in it.
  Plane is read only when a sheet was sent: no sent sheet, no call; Plane unreachable, nothing leaves (a bug
  is never dropped on a guess).
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass

from app.backlog.snapshot import PLANE_WAIT_S, BacklogSnapshot, PlaneItem
from app.bugs.facts import BugFacts
from app.bugs.facts_store import FactsReader
from app.bugs.store import SentSheet, SheetStore
from app.bugs.views import LifeView
from app.domain.bugs import Life, SentItem, bug_life


def life_of(item: PlaneItem | None, facts: BugFacts | None) -> Life | None:
    """The bug's life from its work item in the mirror and its reports; None when the item is not in the
    mirror (not read yet, or deleted in Plane)."""
    if item is None:
        return None
    reported = facts.reported_at if facts is not None else ()
    return bug_life(SentItem(group=item.group, completed_at=item.completed_at), reported)


def life_view(life: Life | None, facts: BugFacts | None) -> LifeView | None:
    if life is None:
        return None
    accounts = list(facts.accounts) if facts is not None and life.stage != "sent" else []
    return LifeView(stage=life.stage, fixed_at=life.fixed_at, new_reports=life.new_reports, accounts=accounts)


def fixed_requests(
    sent: Sequence[SentSheet], items: Mapping[str, PlaneItem], facts: Mapping[int, BugFacts | None]
) -> frozenset[int]:
    """The bug requests whose sent item is fixed and not reopened: they leave the plan. Pure."""
    fixed = set()
    for s in sent:
        life = life_of(items.get(s.plane_issue_id), facts.get(s.request_id))
        if life is not None and life.stage == "fixed":
            fixed.add(s.request_id)
    return frozenset(fixed)


@dataclass(frozen=True)
class BugLives:
    """The fixed bugs, read from the sent sheets, the mirror and the facts."""

    store: SheetStore
    facts: FactsReader
    snapshot: Callable[[float], Awaitable[BacklogSnapshot | None]]  # `SnapshotCache.within`

    async def fixed(self) -> frozenset[int]:
        sent = await self.store.sent()
        if not sent:
            return frozenset()
        mirror = await self.snapshot(PLANE_WAIT_S)
        if mirror is None:
            return frozenset()
        items = {item.id: item for item in mirror.items}
        facts = {s.request_id: await self.facts.facts(s.request_id) for s in sent}
        return fixed_requests(sent, items, facts)
