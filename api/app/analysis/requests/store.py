"""What the requests stage reads and writes, behind a protocol; `SqlRequestStore` is the Postgres one.

`tests/analysis/support/fakes.py` holds the in-memory fake with the same semantics, for graph tests.

Reads: the **open** needs (a vector, no request, not set aside by the PO (« Pas une demande », ADR-065), and a
grounding resolution that asks for something to build or fix: `vocabulary.REQUESTABLE`; a need not grounded
yet waits), each with what its feedback adds (flag, account, Plane comment id), all of them or only some, by
id or by feedback (`place.py`, the guided analysis); and the saved requests with their needs' vectors.
Writes, in one transaction:
the new requests (centroid, kind, backlog check), each need's `request_id`, the backlog checks of saved
requests that had none, the centroids of the requests that grew, and the `evidence` rows of every request
touched, derived from its needs (`evidence.derived_evidence`). The last two are module functions the PO's
changes reuse (`recenter_request`, `rewrite_evidence`).

Idempotency comes from the data, as for themes (ADR-022): a need is placed once (`request_id IS NULL` is both
what is read and what the update requires), so a re-run with nothing new groups, writes and matches nothing.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.requests.evidence import PlacedNeed, derived_evidence
from app.analysis.requests.match import BacklogMatch
from app.analysis.requests.model import OpenNeed, WrittenRequest, unit_mean
from app.changes.shown import request_title
from app.core.embeddings import Vector
from app.db.models import (
    Channel,
    CustomerRequest,
    Embedding,
    Evidence,
    Feedback,
    FeedbackNeed,
    RequestKind,
    RequestStatus,
)
from app.domain.vocabulary import NEED_KINDS, REQUESTABLE, NeedKind

SAVED_PREFIX = "request-"


def saved_key(request_id: int) -> str:
    """The matching key of a saved request (a new one's is its group key): `request-<id>`."""
    return f"{SAVED_PREFIX}{request_id}"


def parse_saved_key(key: str) -> int | None:
    """The saved request a matching key names; None for a new request's key."""
    rest = key.removeprefix(SAVED_PREFIX)
    return int(rest) if rest != key and rest.isdigit() else None


@dataclass(frozen=True)
class SavedRequest:
    """A request already saved, as grouping and matching read it."""

    id: int
    kind: str  # `feature` | `bug`
    title: str
    description: str
    need_vectors: tuple[Vector, ...]  # its needs' vectors: its members for `clustering.assign`
    checked: bool  # False: the backlog could not be read when it was saved, the next run matches it
    comment_refs: tuple[str | None, ...] = ()  # one per unflagged feedback behind it: the parent hint


class RequestStore(Protocol):
    async def open_needs(
        self, ids: Collection[int] = (), *, feedback_ids: Collection[int] = ()
    ) -> list[OpenNeed]:
        """Needs with a vector, no request, not set aside by the PO, and a requestable resolution, by id
        (flagged ones included: code places them). `ids`, `feedback_ids`: only these needs, only the needs of
        these feedback (the guided analysis places one feedback at a time, ADR-065); empty: no such filter."""
        ...

    async def saved_requests(self) -> list[SavedRequest]:
        """Every saved request, by id."""
        ...

    async def save_requests(
        self,
        new: Sequence[WrittenRequest],
        joins: Mapping[int, Sequence[int]],
        matches: Mapping[str, BacklogMatch],
        run_id: int,
    ) -> list[int]:
        """New requests (with their centroid and backlog check, `matches` by their key), each need's
        `request_id` (new and joined), the checks of saved requests (`matches` by `saved_key`) that had none,
        the centroid of each joined request, then `evidence` of every touched request rewritten from its needs
        (`evidence.derived_evidence`): one transaction. Returns the new request ids, in order."""
        ...


def status_of(match: BacklogMatch | None) -> RequestStatus:
    return RequestStatus.MATCHED if match is not None and match.work_item_id else RequestStatus.NEW


def placed_needs(
    new: Sequence[WrittenRequest], ids: Sequence[int], joins: Mapping[int, Sequence[int]]
) -> dict[int, list[int]]:
    """Request id → the need ids it takes in this save (new requests by their new ids, then the joins)."""
    placed: dict[int, list[int]] = defaultdict(list)
    for request, request_id in zip(new, ids, strict=True):
        placed[request_id] += request.need_ids
    for request_id, need_ids in joins.items():
        placed[request_id] += need_ids
    return {r: sorted(set(n)) for r, n in placed.items() if n}


def _need_kind(value: str) -> NeedKind:
    if value not in NEED_KINDS:
        raise ValueError(f"unknown need kind {value!r}")
    return value  # narrowed by the membership test


def _vector(value: Embedding) -> Vector:
    return [float(x) for x in value]


class SqlRequestStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def open_needs(
        self, ids: Collection[int] = (), *, feedback_ids: Collection[int] = ()
    ) -> list[OpenNeed]:
        query = (
            select(
                FeedbackNeed.id,
                FeedbackNeed.feedback_id,
                FeedbackNeed.position,
                FeedbackNeed.kind,
                func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement),  # the PO's words, if theirs
                FeedbackNeed.quotes,
                FeedbackNeed.module,
                FeedbackNeed.embedding,
                Feedback.suspicious_instruction,
                Feedback.account_id,
                Feedback.channel,
                Feedback.source_ref,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .where(
                FeedbackNeed.request_id.is_(None),
                FeedbackNeed.excluded_at.is_(None),  # « Pas une demande »: never grouped again (ADR-065)
                FeedbackNeed.embedding.is_not(None),
                FeedbackNeed.resolution.in_(sorted(REQUESTABLE)),
            )
            .order_by(FeedbackNeed.id)
        )
        if ids:
            query = query.where(FeedbackNeed.id.in_(sorted(ids)))
        if feedback_ids:
            query = query.where(FeedbackNeed.feedback_id.in_(sorted(feedback_ids)))
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            OpenNeed(
                id=i,
                feedback_id=f,
                position=p,
                kind=_need_kind(str(kind)),
                statement=statement,
                quotes=tuple(quotes),
                module=module,
                vector=_vector(vector),
                suspicious=bool(suspicious),
                account_id=account,
                comment_ref=ref if channel == Channel.COMMENT else None,
            )
            for i, f, p, kind, statement, quotes, module, vector, suspicious, account, channel, ref in rows
            if vector is not None  # the query keeps rows with one
        ]

    async def saved_requests(self) -> list[SavedRequest]:
        requests = select(
            CustomerRequest.id,
            CustomerRequest.kind,
            request_title(),  # the shown title (the PO's when set): « title already taken » and the matching
            CustomerRequest.description,
            CustomerRequest.backlog_match.is_not(None),
        ).order_by(CustomerRequest.id)
        needs = (
            select(
                FeedbackNeed.request_id,
                FeedbackNeed.embedding,
                FeedbackNeed.feedback_id,
                Feedback.suspicious_instruction,
                Feedback.channel,
                Feedback.source_ref,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .where(FeedbackNeed.request_id.is_not(None), FeedbackNeed.embedding.is_not(None))
            .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
        )
        vectors: dict[int, list[Vector]] = defaultdict(list)
        voices: dict[int, dict[int, str | None]] = defaultdict(dict)
        async with self._sessions() as session:
            for request_id, vector, feedback_id, suspicious, channel, ref in (
                await session.execute(needs)
            ).tuples():
                if request_id is None or vector is None:
                    continue
                vectors[request_id].append(_vector(vector))
                if not suspicious:
                    voices[request_id].setdefault(feedback_id, ref if channel == Channel.COMMENT else None)
            rows = (await session.execute(requests)).tuples().all()
        return [
            SavedRequest(
                id=i,
                kind=str(kind),
                title=title,
                description=description,
                need_vectors=tuple(vectors[i]),
                checked=bool(checked),
                comment_refs=tuple(voices[i].values()),
            )
            for i, kind, title, description, checked in rows
        ]

    async def save_requests(
        self,
        new: Sequence[WrittenRequest],
        joins: Mapping[int, Sequence[int]],
        matches: Mapping[str, BacklogMatch],
        run_id: int,
    ) -> list[int]:
        ids: list[int] = []
        async with self._sessions() as session, session.begin():
            for request in new:
                match = matches.get(request.key)
                row = CustomerRequest(
                    title=request.title,
                    description=request.description,
                    kind=RequestKind(request.kind),
                    centroid=list(request.centroid),
                    plane_issue_id=match.work_item_id if match else None,
                    status=status_of(match),
                    backlog_match=match.model_dump(mode="json") if match else None,
                    first_run_id=run_id,
                )
                session.add(row)
                await session.flush()
                ids.append(row.id)
            placed = placed_needs(new, ids, joins)
            for request_id, need_ids in placed.items():
                await session.execute(
                    update(FeedbackNeed)
                    .where(FeedbackNeed.id.in_(need_ids), FeedbackNeed.request_id.is_(None))
                    .values(request_id=request_id)
                )
            for key, match in matches.items():
                if (saved := parse_saved_key(key)) is not None:
                    await session.execute(
                        update(CustomerRequest)
                        .where(CustomerRequest.id == saved, CustomerRequest.backlog_match.is_(None))
                        .values(
                            plane_issue_id=match.work_item_id,
                            status=status_of(match),
                            backlog_match=match.model_dump(mode="json"),
                        )
                    )
            for request_id in joins:
                await recenter_request(session, request_id)
            await rewrite_evidence(session, sorted(placed))
        return ids


# ── Derived from the needs: shared with the PO's changes (`app/changes/store.py`) ─────────────────


async def recenter_request(session: AsyncSession, request_id: int) -> None:
    """A request whose needs changed: its centroid over all its needs now (kept when none has a vector)."""
    vectors = (
        await session.scalars(
            select(FeedbackNeed.embedding).where(
                FeedbackNeed.request_id == request_id, FeedbackNeed.embedding.is_not(None)
            )
        )
    ).all()
    if vectors:
        await session.execute(
            update(CustomerRequest)
            .where(CustomerRequest.id == request_id)
            .values(centroid=unit_mean([_vector(v) for v in vectors if v is not None]))
        )


async def rewrite_evidence(session: AsyncSession, request_ids: Sequence[int]) -> None:
    """The evidence of these requests, as their needs make it: one row per (request, feedback)."""
    if not request_ids:
        return
    needs = await session.execute(
        select(
            FeedbackNeed.request_id, FeedbackNeed.feedback_id, FeedbackNeed.position, FeedbackNeed.quotes
        ).where(FeedbackNeed.request_id.in_(request_ids))
    )
    rows = derived_evidence(
        PlacedNeed(request_id, feedback_id, position, quotes[0])
        for request_id, feedback_id, position, quotes in needs.tuples()
        if request_id is not None and quotes
    )
    await session.execute(delete(Evidence).where(Evidence.request_id.in_(request_ids)))
    if rows:
        await session.execute(
            insert(Evidence),
            [{"request_id": r.request_id, "feedback_id": r.feedback_id, "quote": r.quote} for r in rows],
        )
