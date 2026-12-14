"""What grounding reads and writes in Postgres, behind a protocol (graph tests use an in-memory fake).

Idempotency comes from the data: only needs with `resolution IS NULL` are grounded (unless given ids are
grounded again on purpose), and a feedback's groundings and its re-derived columns are written together: a
re-run with nothing new grounds nothing and calls nothing.

- `ungrounded`: the read feedback with at least one need not grounded, oldest first, with those needs in
  reading order (`again`: the given ids' needs, all of them, but never a feedback whose reading the PO froze,
  `changes/keep.frozen_feedback`). A need grounded before keeps the reading's kind
  in `grounding.read_kind`: grounding again starts from what the customer described, not from the last
  verdict.
- `save_groundings`: each need's `resolution`, `grounding` (JSONB, `Grounding.record`), `grounded_run_id`
  and `kind` (after grounding); then each touched feedback's `kind` and `feature_requests`, re-derived by
  code from all its needs (`decide.feedback_columns_after`); one transaction.
"""

from collections import defaultdict
from collections.abc import Collection, Sequence
from typing import Protocol

from sqlalchemy import not_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.grounding.decide import GroundedNeed, feedback_columns_after
from app.analysis.grounding.model import FeedbackToGround, Grounding, NeedToGround
from app.changes.keep import frozen_feedback, in_analysis
from app.db.models import Feedback, FeedbackNeed
from app.domain.vocabulary import CHANNELS, NEED_KINDS, RESOLUTIONS, Channel, NeedKind, Resolution


class GroundingStore(Protocol):
    async def ungrounded(self, ids: Collection[int] = (), *, again: bool = False) -> list[FeedbackToGround]:
        """Read feedback with needs to ground (see the module's note); `ids` given: only those."""
        ...

    async def save_groundings(self, groundings: Sequence[Grounding], run_id: int) -> None:
        """The groundings and the touched feedback's re-derived columns, in one transaction."""
        ...


def _channel(value: str) -> Channel:
    if value not in CHANNELS:
        raise ValueError(f"unknown channel {value!r}")
    return value  # narrowed by the membership test


def _kind(value: str) -> NeedKind:
    if value not in NEED_KINDS:
        raise ValueError(f"unknown need kind {value!r}")
    return value  # narrowed by the membership test


def _resolution(value: str | None) -> Resolution | None:
    if value is None:
        return None
    if value not in RESOLUTIONS:
        raise ValueError(f"unknown resolution {value!r}")
    return value  # narrowed by the membership test


def read_kind_of(kind: str, grounding: dict[str, object] | None) -> NeedKind:
    """The reading's kind: kept in the grounding once grounded (the column then holds the corrected one)."""
    first = grounding.get("read_kind") if grounding else None
    return _kind(first if isinstance(first, str) else kind)


def need_values(g: Grounding, run_id: int) -> dict[str, object]:
    return {"resolution": g.resolution, "grounding": g.record(), "grounded_run_id": run_id, "kind": g.kind}


class SqlGroundingStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def ungrounded(self, ids: Collection[int] = (), *, again: bool = False) -> list[FeedbackToGround]:
        n, f = FeedbackNeed, Feedback
        query = (
            select(
                f.id,
                f.channel,
                f.suspicious_instruction,
                n.id,
                n.position,
                n.kind,
                n.grounding,
                n.statement,
                n.quotes,
                n.module,
            )
            .join(f, f.id == n.feedback_id)
            .where(in_analysis())
        )  # never a feedback « hors analyse »
        if not (again and ids):
            query = query.where(n.resolution.is_(None))
        else:  # grounding again never touches a reading the PO froze (ADR-065)
            query = query.where(not_(frozen_feedback()))
        if ids:
            query = query.where(f.id.in_(list(ids)))
        async with self._sessions() as session:
            rows = await session.execute(query.order_by(f.received_at, f.id, n.position))
            items: dict[int, FeedbackToGround] = {}
            needs: dict[int, list[NeedToGround]] = defaultdict(list)
            for (
                fid,
                channel,
                flagged,
                nid,
                position,
                kind,
                grounding,
                statement,
                quotes,
                module,
            ) in rows.tuples():
                items.setdefault(fid, FeedbackToGround(fid, _channel(channel), bool(flagged), ()))
                needs[fid].append(
                    NeedToGround(
                        nid, position, read_kind_of(kind, grounding), statement, tuple(quotes), module
                    )
                )
        return [FeedbackToGround(i.id, i.channel, i.suspicious, tuple(needs[i.id])) for i in items.values()]

    async def save_groundings(self, groundings: Sequence[Grounding], run_id: int) -> None:
        if not groundings:
            return
        touched = sorted({g.feedback_id for g in groundings})
        n = FeedbackNeed
        async with self._sessions() as session, session.begin():
            for g in groundings:
                await session.execute(update(n).where(n.id == g.need_id).values(need_values(g, run_id)))
            rows = await session.execute(
                select(n.feedback_id, n.kind, n.resolution, n.statement)
                .where(n.feedback_id.in_(touched))
                .order_by(n.feedback_id, n.position)
            )
            by_feedback: dict[int, list[GroundedNeed]] = defaultdict(list)
            for fid, kind, resolution, statement in rows.tuples():
                by_feedback[fid].append(GroundedNeed(_kind(kind), _resolution(resolution), statement))
            for fid, needs in by_feedback.items():
                await session.execute(
                    update(Feedback).where(Feedback.id == fid).values(feedback_columns_after(needs))
                )
